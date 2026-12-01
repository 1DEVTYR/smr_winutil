import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen
from unittest.mock import patch

from ui.tab_network import (
    LocalRateLimiter,
    NetworkDashboardHandler,
    audit_local_web_service,
)


class NetworkSecurityTests(unittest.TestCase):
    def test_rate_limit_uses_a_thread_safe_sliding_window(self):
        limiter = LocalRateLimiter(window_seconds=10)
        first = limiter.check(("127.0.0.1", "/api/data"), 2, now=0)
        second = limiter.check(("127.0.0.1", "/api/data"), 2, now=1)
        blocked = limiter.check(("127.0.0.1", "/api/data"), 2, now=2)
        expired = limiter.check(("127.0.0.1", "/api/data"), 2, now=10)

        self.assertTrue(first["allowed"])
        self.assertEqual(second["remaining"], 0)
        self.assertFalse(blocked["allowed"])
        self.assertEqual(blocked["reset"], 8)
        self.assertTrue(expired["allowed"])

        concurrent = LocalRateLimiter(window_seconds=10)
        with ThreadPoolExecutor(max_workers=20) as executor:
            results = list(executor.map(
                lambda _: concurrent.check(("localhost", "/api/owasp"), 5, now=1),
                range(40),
            ))
        self.assertEqual(sum(result["allowed"] for result in results), 5)

    def test_audit_reads_headers_from_loopback_service(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; frame-ancestors 'none'",
                )
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Permissions-Policy", "camera=(), microphone=()")
                self.send_header("RateLimit-Limit", "10")
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, _format, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = audit_local_web_service(server.server_port, path="/")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        checks = {item["name"]: item for item in result["checks"]}
        self.assertEqual(result["http_status"], 200)
        self.assertEqual(result["target"], f"http://127.0.0.1:{server.server_port}/")
        self.assertEqual(checks["Content-Security-Policy"]["status"], "pass")
        self.assertEqual(checks["X-Content-Type-Options"]["status"], "pass")
        self.assertEqual(checks["Rate limiting"]["status"], "pass")
        self.assertEqual(checks["Transporte TLS"]["status"], "warn")

    def test_audit_rejects_non_local_targets_and_invalid_ports(self):
        with self.assertRaises(ValueError):
            audit_local_web_service(70000)
        with self.assertRaises(ValueError):
            audit_local_web_service(80, path="/admin")
        with self.assertRaises(ValueError):
            audit_local_web_service(80, scheme="ftp")

    def test_dashboard_returns_security_headers_and_enforces_http_limit(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), NetworkDashboardHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        limiter = LocalRateLimiter()
        limits = {"/api/data": 2, "/api/owasp": 2}
        try:
            with patch("ui.tab_network.RATE_LIMITS", limits), \
                    patch("ui.tab_network._NETWORK_RATE_LIMITER", limiter), \
                    patch("ui.tab_network.network_dashboard_data", return_value={"ok": True}):
                url = f"http://127.0.0.1:{server.server_port}/api/data"
                for _ in range(2):
                    with urlopen(url, timeout=2) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
                        self.assertEqual(response.headers["RateLimit-Limit"], "2")
                        self.assertIn("script-src 'sha256-", response.headers["Content-Security-Policy"])
                with self.assertRaises(HTTPError) as error:
                    urlopen(url, timeout=2)
                self.assertEqual(error.exception.code, 429)
                retry_after = int(error.exception.headers["Retry-After"])
                self.assertGreaterEqual(retry_after, 1)
                self.assertLessEqual(retry_after, 60)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
