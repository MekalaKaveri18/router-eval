"""The routing policy.

For each candidate model and task type, the evidence is measured, not assumed:
    k / n = passing attempts / attempts, counted only on tasks the reference model solved.
With a uniform Beta(1, 1) prior the posterior is Beta(1 + k, 1 + n - k). A candidate is
eligible when its lower bound (the `1 - confidence` quantile) is at least tau and it has
at least min_trials attempts. Among eligible models the router picks the lowest expected
cost; with escalation on, that cost includes paying for the reference model on the share
of requests the candidate is expected to fail:
    expected_cost = cost(m) + (1 - p_mean(m)) * cost(reference)
The reference model is always a candidate, so with no evidence everything goes there.
Hard rules run first: GDPR tier limit, context window, risk flags, unknown task type.
"""
import json
from collections import defaultdict
from pathlib import Path

from harness.stats import beta_ppf

from .features import extract

TIER_ORDER = {"A": 0, "B": 1, "C": 2}
DEFAULT_ROUTER_CONFIG = Path(__file__).resolve().parent / "config.json"


def load_router_config(path=None):
    with open(path or DEFAULT_ROUTER_CONFIG, encoding="utf-8") as f:
        return json.load(f)


class LabelStore:
    """Per (model, task type) evidence from labels.jsonl rows."""

    def __init__(self, rows):
        self.rows = list(rows)
        self._k = defaultdict(int)
        self._n = defaultdict(int)
        self._cost = defaultdict(float)
        self._cost_n = defaultdict(int)
        for r in self.rows:
            key = (r["model"], r["task_type"])
            if r.get("matches_reference") is not None:
                self._k[key] += r["pass_count"]
                self._n[key] += r["attempts"]
            self._cost[key] += sum(r["cost_per_attempt_usd"])
            self._cost_n[key] += r["attempts"]

    @classmethod
    def from_jsonl(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(json.loads(line) for line in f if line.strip())

    def without_task(self, task_id):
        return LabelStore(r for r in self.rows if r["task_id"] != task_id)

    def evidence(self, model, task_type):
        key = (model, task_type)
        return self._k[key], self._n[key]

    def mean_cost(self, model, task_type):
        key = (model, task_type)
        return self._cost[key] / self._cost_n[key] if self._cost_n[key] else None


class Router:
    def __init__(self, models_cfg, router_cfg, labels=None):
        self.models = models_cfg["models"]
        self.cfg = router_cfg
        self.reference = router_cfg.get("reference") or models_cfg["reference"]
        self.labels = labels or LabelStore([])

    def with_labels(self, labels):
        return Router({"models": self.models, "reference": self.reference}, self.cfg, labels)

    def _price_estimate(self, key, est_input_tokens):
        p = self.models[key]["price"]
        # Rough single-call estimate, used only when no measured cost exists.
        return (est_input_tokens * p["in"] + 2000 * p["out"]) / 1e6

    def _cost(self, key, task_type, feats):
        measured = self.labels.mean_cost(key, task_type)
        return (measured, "measured") if measured is not None else (
            self._price_estimate(key, feats.est_input_tokens), "list price estimate")

    def route(self, request, routing=None):
        routing = routing or {}
        feats = extract(request)
        max_tier = routing.get("max_tier", self.cfg.get("max_tier", "C"))
        tau = routing.get("tau", self.cfg["tau"])
        conf = self.cfg["confidence"]
        min_trials = self.cfg["min_trials"]
        escalation = self.cfg.get("escalation", True)

        sticky = routing.get("sticky_model")
        if feats.turn == "tool_loop" and sticky in self.models:
            return self._decision(sticky, feats, "mid-task tool loop: stay on the session's model "
                                  "(prompt cache and thinking are model-scoped)", [])

        allowed = [m for m in [self.reference] + list(self.cfg["candidates"])
                   if m in self.models
                   and TIER_ORDER[self.models[m]["tier"]] <= TIER_ORDER[max_tier]
                   and self.models[m].get("context", 0) >= feats.est_input_tokens]
        if not allowed:
            return {"model": None, "reason": f"no configured model meets tier {max_tier} and context "
                    f"{feats.est_input_tokens} tokens", "features": feats.to_dict()}

        ref_ok = self.reference in allowed
        ref_cost, _ = self._cost(self.reference, feats.task_type, feats)

        forced = [f for f in feats.risk_flags if f in self.cfg.get("force_reference_on", [])]
        forced += [f for f in feats.hard_flags]
        if feats.task_type == "other":
            forced.append("task type not recognized")
        if forced and ref_ok:
            return self._decision(self.reference, feats, "reference model forced: " + ", ".join(forced), [])

        table = []
        for m in allowed:
            k, n = self.labels.evidence(m, feats.task_type)
            p_mean = (1 + k) / (2 + n)
            p_low = beta_ppf(1 - conf, 1 + k, 1 + n - k) if n else 0.0
            cost, cost_src = self._cost(m, feats.task_type, feats)
            if m == self.reference:
                eligible, why = True, "reference"
                expected = cost
            else:
                if n < min_trials:
                    eligible, why = False, f"only {n} measured attempts (need {min_trials})"
                elif p_low < tau:
                    eligible, why = False, f"lower bound {p_low:.2f} < tau {tau}"
                else:
                    eligible, why = True, f"lower bound {p_low:.2f} >= tau {tau}"
                expected = cost + ((1 - p_mean) * ref_cost if escalation else 0.0)
            table.append({"model": m, "eligible": eligible, "why": why, "k": k, "n": n,
                          "p_mean": round(p_mean, 3), "p_lower": round(p_low, 3),
                          "cost_usd": round(cost, 6), "cost_source": cost_src,
                          "expected_cost_usd": round(expected, 6)})

        pool = [r for r in table if r["eligible"]]
        if not pool:
            # The reference is outside the tier limit and nothing else has evidence:
            # take the allowed model with the best lower bound and say so.
            best = max(table, key=lambda r: (r["p_lower"], -r["cost_usd"]))
            return self._decision(best["model"], feats, f"reference not allowed at tier {max_tier}; "
                                  "no candidate meets tau, best available by evidence", table)
        best = min(pool, key=lambda r: (r["expected_cost_usd"], r["model"] != self.reference))
        reason = (f"cheapest expected cost among eligible models for {feats.task_type}"
                  if best["model"] != self.reference else
                  "no cheaper model has enough measured evidence for this task type")
        return self._decision(best["model"], feats, reason, table)

    def _decision(self, model, feats, reason, table):
        spec = self.models[model]
        return {"model": model, "model_id": spec.get("model"), "effort": spec.get("effort"),
                "tier": spec.get("tier"), "task_type": feats.task_type, "reason": reason,
                "candidates": table, "features": feats.to_dict()}
