"""Service configuration."""
import json
from dataclasses import dataclass

DEFAULTS = {
    "host": "localhost",
    "port": 8080,
    "use_tls": False,
    "timeout": 5.0,
    "retries": 3,
    "backoff": 0.5,
    "tags": [],
}


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    use_tls: bool
    timeout: float
    retries: int
    backoff: float
    tags: tuple[str, ...]


def parse_config(raw):
    """raw: dict as read from JSON. Returns Settings with defaults filled in and checked."""
    unknown = set(raw) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown config keys: {', '.join(sorted(unknown))}")
    cfg = dict(DEFAULTS)
    cfg.update(raw)
    if not isinstance(cfg["host"], str) or not cfg["host"]:
        raise ValueError("host must be a non-empty string")
    if not isinstance(cfg["port"], int) or isinstance(cfg["port"], bool) or not 1 <= cfg["port"] <= 65535:
        raise ValueError("port must be an int between 1 and 65535")
    if not isinstance(cfg["use_tls"], bool):
        raise ValueError("use_tls must be true or false")
    timeout = float(cfg["timeout"])
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if not isinstance(cfg["retries"], int) or isinstance(cfg["retries"], bool) or cfg["retries"] < 0:
        raise ValueError("retries must be a non-negative int")
    backoff = float(cfg["backoff"])
    if backoff < 0:
        raise ValueError("backoff must not be negative")
    if not isinstance(cfg["tags"], list) or not all(isinstance(t, str) for t in cfg["tags"]):
        raise ValueError("tags must be a list of strings")
    return Settings(host=cfg["host"], port=cfg["port"], use_tls=cfg["use_tls"], timeout=timeout,
                    retries=cfg["retries"], backoff=backoff, tags=tuple(cfg["tags"]))


def load_config(path):
    with open(path, encoding="utf-8") as f:
        return parse_config(json.load(f))
