"""Dashboard HTTP surface, exercised over a real loopback socket."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from lanbridge.dashboard.server import State, make_handler
from lanbridge.settings import Settings


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.state = State(Settings(), root / "out", root / "lanbridge.toml", 0)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.state))
        cls.state.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.state.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        cls.tmp.cleanup()

    def request(self, path, *, method="GET", headers=None, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                return res.status, dict(res.headers), res.read()
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, dict(exc.headers), exc.read()
            finally:
                exc.close()

    # -- health and static ------------------------------------------------
    def test_health_reports_runtime_details(self):
        status, headers, body = self.request("/api/health")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertIn("version", data)
        self.assertIn("python", data)
        self.assertIn("uptime_s", data)
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_head_health_has_no_body(self):
        status, headers, body = self.request("/api/health", method="HEAD")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")
        self.assertGreater(int(headers["Content-Length"]), 0)

    def test_index_is_revalidable(self):
        status, headers, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-cache")
        self.assertIn("Last-Modified", headers)

        req = urllib.request.Request(self.base + "/",
                                     headers={"If-Modified-Since": headers["Last-Modified"]})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req, timeout=10)
        self.assertEqual(caught.exception.code, 304)
        caught.exception.close()

    def test_security_headers_are_present(self):
        status, headers, body = self.request("/api/health")
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")

    # -- guards -----------------------------------------------------------
    def test_foreign_host_header_is_rejected(self):
        status, headers, body = self.request("/api/health", headers={"Host": "evil.example"})
        self.assertEqual(status, 400)
        self.assertIn(b"invalid host", body)

    def test_static_traversal_is_forbidden(self):
        status, headers, body = self.request("/static/../server.py")
        self.assertEqual(status, 403)

    def test_unknown_route_is_404(self):
        status, headers, body = self.request("/api/nope")
        self.assertEqual(status, 404)

    def test_invalid_settings_update_is_422(self):
        status, headers, body = self.request(
            "/api/settings", method="PUT",
            headers={"Content-Type": "application/json"},
            body={"site": {"subnet": "banana"}},
        )
        self.assertEqual(status, 422)
        self.assertIn("site.subnet", json.loads(body)["error"])
        self.assertFalse(self.state.config_path.exists())
