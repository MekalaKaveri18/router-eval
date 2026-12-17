"""HTTP API for the router.

POST /route   body: an Anthropic or OpenAI style request, optionally with
              "routing": {"max_tier": "A"|"B"|"C", "sticky_model": "...", "tau": 0.9}
              returns the decision as JSON. The request itself is not forwarded anywhere.
GET  /healthz
GET  /models  the models the router knows, with tier and whether they have evidence
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 20 * 1024 * 1024


def make_handler(router):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, payload):
            body = json.dumps(payload, indent=1).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/healthz":
                return self._send(200, {"ok": True})
            if self.path == "/models":
                out = []
                for m in [router.reference] + router.cfg["candidates"]:
                    if m in router.models:
                        n = sum(router.labels.evidence(m, t)[1] for t in ("bugfix", "tests", "refactor", "terminal"))
                        out.append({"model": m, "tier": router.models[m]["tier"], "measured_attempts": n})
                return self._send(200, {"reference": router.reference, "models": out})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/route":
                return self._send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length <= 0 or length > MAX_BODY:
                return self._send(400, {"error": "missing or oversized body"})
            try:
                req = json.loads(self.rfile.read(length))
            except ValueError:
                return self._send(400, {"error": "body is not valid JSON"})
            if not isinstance(req, dict):
                return self._send(400, {"error": "body must be a JSON object"})
            routing = req.pop("routing", None) or {}
            if not isinstance(routing, dict):
                return self._send(400, {"error": "routing must be a JSON object"})
            if routing.get("max_tier") not in (None, "A", "B", "C"):
                return self._send(400, {"error": "max_tier must be A, B or C"})
            tau = routing.get("tau")
            if tau is not None and (isinstance(tau, bool) or not isinstance(tau, (int, float)) or not 0 <= tau <= 1):
                return self._send(400, {"error": "tau must be a number between 0 and 1"})
            if not isinstance(req.get("messages", []), list) or not all(isinstance(m, dict) for m in req.get("messages", [])):
                return self._send(400, {"error": "messages must be a list of objects"})
            try:
                return self._send(200, router.route(req, routing))
            except Exception as e:
                return self._send(500, {"error": f"{type(e).__name__}: {e}"})

        def log_message(self, fmt, *args):
            pass

    return Handler


def serve(router, host="127.0.0.1", port=8787):
    httpd = ThreadingHTTPServer((host, port), make_handler(router))
    print(f"router listening on http://{host}:{port}  (POST /route, GET /models, GET /healthz)")
    httpd.serve_forever()
