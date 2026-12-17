import unittest

from svc.app import build_url, describe, retry_delays
from svc.config import parse_config


class TestApp(unittest.TestCase):
    def test_defaults(self):
        cfg = parse_config({})
        self.assertEqual(cfg["port"], 8080)
        self.assertEqual(build_url(cfg, "health"), "http://localhost:8080/health")

    def test_tls_default_port(self):
        cfg = parse_config({"use_tls": True, "port": 443, "host": "api.example.eu"})
        self.assertEqual(build_url(cfg), "https://api.example.eu/")

    def test_retry_delays_capped(self):
        cfg = parse_config({"retries": 5, "backoff": 1, "timeout": 3})
        self.assertEqual(retry_delays(cfg), [1.0, 2.0, 3.0, 3.0, 3.0])

    def test_describe(self):
        cfg = parse_config({"tags": ["b", "a"]})
        self.assertIn("tags=a,b", describe(cfg))

    def test_bad_port(self):
        with self.assertRaises(ValueError):
            parse_config({"port": 0})


if __name__ == "__main__":
    unittest.main()
