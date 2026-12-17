import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODELS = ROOT / "config" / "models.json"
DEFAULT_TASKS = ROOT / "tasks"


def load_dotenv(path=ROOT / ".env"):
    """Read KEY=value lines from .env into the environment. Variables already set win.

    Small on purpose (no extra dependency): blank lines and # comments are skipped,
    optional surrounding quotes are removed, `export ` prefixes are allowed."""
    if not Path(path).exists():
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.removeprefix("export ").partition("=")
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if key and value and key not in os.environ:
                os.environ[key] = value


load_dotenv()


def load_models(path=None):
    with open(path or DEFAULT_MODELS, encoding="utf-8") as f:
        cfg = json.load(f)
    if cfg["reference"] not in cfg["models"]:
        raise ValueError(f"reference model {cfg['reference']!r} is not in the model list")
    return cfg


def cost_usd(spec, usage):
    """Dollar cost of one model call.

    usage keys: input (uncached input), output, cache_read, cache_write, prompt_total.
    """
    price = spec["price"]
    in_rate, out_rate = price["in"], price["out"]
    long_ctx = price.get("long_context")
    if long_ctx and usage.get("prompt_total", 0) > long_ctx["threshold"]:
        in_rate, out_rate = long_ctx["in"], long_ctx["out"]
    cache_read_rate = price.get("cache_read", in_rate)
    cache_write_rate = price.get("cache_write", in_rate)
    dollars = (usage.get("input", 0) * in_rate
               + usage.get("output", 0) * out_rate
               + usage.get("cache_read", 0) * cache_read_rate
               + usage.get("cache_write", 0) * cache_write_rate) / 1e6
    return dollars * spec.get("eur_to_usd", 1.0)


def api_key(spec):
    env = spec.get("key_env")
    return os.environ.get(env) if env else None
