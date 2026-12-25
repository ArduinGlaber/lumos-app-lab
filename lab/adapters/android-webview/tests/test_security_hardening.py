"""Regression tests for the Android WebView local-channel security boundary."""
from __future__ import annotations
import re, socket, sys, tempfile, unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "lab/adapters/android-webview/runtime"
sys.path.insert(0, str(RUNTIME))
sys.path.insert(0, str(ROOT / "lab/adapters/android-webview"))
import loopback_host  # noqa: E402
from security_scan import scan_text  # noqa: E402

TOKEN = "c" * 64
WRONG_TOKEN = "d" * 64

class LoopbackSecurityBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.web = Path(self.temp.name) / "web"
        self.web.mkdir()
        (self.web / "index.html").write_text("<h1>Security probe</h1>", encoding="utf-8")
        self.base = loopback_host.start_server(
            self.temp.name, TOKEN, self.web,
            lambda method, path, query, payload: (200, {"ok": True}),
        )

    def tearDown(self):
        loopback_host.stop_server(TOKEN)
        self.temp.cleanup()

    def request(self, path, token=None):
        headers = {}
        if token is not None: headers["Authorization"] = "Bearer " + token
        request = Request(self.base + path, headers=headers)
        try:
            with urlopen(request, timeout=5) as response: return response.status, response.read()
        except HTTPError as error: return error.code, error.read()

    def test_production_listener_binds_exactly_to_ipv4_loopback(self):
        self.assertEqual(loopback_host.HOST, "127.0.0.1")
        address = loopback_host._SERVER.socket.getsockname()
        self.assertEqual(address[0], "127.0.0.1")
        self.assertNotIn(address[0], ("0.0.0.0", "::"))
        self.assertEqual(self.base, "http://127.0.0.1:8765/")

    def test_api_listener_rejects_connections_to_non_loopback_interface(self):
        route_probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            route_probe.connect(("192.0.2.1", 9))
            interface_ip = route_probe.getsockname()[0]
        except OSError as error:
            self.skipTest(f"No non-loopback IPv4 route available for negative bind probe: {error}")
        finally:
            route_probe.close()
        if interface_ip.startswith("127."):
            self.skipTest("Test environment exposes no non-loopback IPv4 interface")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as outside:
            outside.settimeout(2)
            result = outside.connect_ex((interface_ip, 8765))
        self.assertNotEqual(result, 0, f"API unexpectedly accepted a connection on {interface_ip}:8765")

    def test_missing_and_wrong_bearer_credentials_receive_http_401(self):
        status, _ = self.request("/api/health")
        self.assertEqual(status, 401)
        status, _ = self.request("/api/health", WRONG_TOKEN)
        self.assertEqual(status, 401)
        status, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Security probe", body)

    def test_invalid_session_token_length_is_rejected_before_binding(self):
        with self.assertRaisesRegex(ValueError, "256-bit hexadecimal session token"):
            loopback_host.start_server(self.temp.name, "short", self.web,
                                       lambda *_args: (200, {}))

    def test_secret_scanner_detects_fixed_camel_case_session_tokens(self):
        candidate = "AbCdEf0123456789" * 2
        findings = scan_text("fixture.py", 'apiToken = "' + candidate + '"')
        self.assertTrue(findings)
        self.assertEqual(scan_text("fixture.py", 'apiToken = "short"'), [])

    def test_android_session_token_is_generated_randomly_and_not_embedded_as_literal(self):
        activity = (ROOT / "lab/adapters/android-webview/template/app/src/main/java/org/lumos/generated/MainActivity.java").read_text(encoding="utf-8")
        host = (RUNTIME / "loopback_host.py").read_text(encoding="utf-8")
        self.assertIn("new SecureRandom()", activity)
        self.assertIn("new byte[32]", activity)
        self.assertIn("hmac.compare_digest", host)
        fixed_hex = re.compile(r"(?<![A-Fa-f0-9])[A-Fa-f0-9]{64}(?![A-Fa-f0-9])")
        self.assertIsNone(fixed_hex.search(activity))
        self.assertIsNone(fixed_hex.search(host))

if __name__ == "__main__":
    unittest.main()
