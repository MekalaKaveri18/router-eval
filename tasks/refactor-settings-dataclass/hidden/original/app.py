"""Things the service derives from its configuration."""


def build_url(cfg, path="/"):
    scheme = "https" if cfg["use_tls"] else "http"
    default_port = 443 if cfg["use_tls"] else 80
    port = "" if cfg["port"] == default_port else f":{cfg['port']}"
    if not path.startswith("/"):
        path = "/" + path
    return f"{scheme}://{cfg['host']}{port}{path}"


def retry_delays(cfg):
    """Seconds to wait before each retry: exponential backoff, capped at the timeout."""
    return [min(cfg["backoff"] * 2 ** i, cfg["timeout"]) for i in range(cfg["retries"])]


def describe(cfg):
    tags = ",".join(sorted(cfg.get("tags", []))) or "-"
    return (f"{build_url(cfg)} timeout={cfg['timeout']:g}s retries={cfg['retries']} "
            f"delays={retry_delays(cfg)} tags={tags}")
