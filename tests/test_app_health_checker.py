"""Unit and integration tests for scripts/app_health_checker.py."""

from __future__ import annotations

import http.server
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import app_health_checker as ahc  # noqa: E402


class _TestHandler(http.server.BaseHTTPRequestHandler):
    """Configurable HTTP handler for testing status codes and timeouts."""

    status_sequence = [200]
    delay_seconds = 0.0

    def do_GET(self) -> None:  # noqa: N802
        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)
        code = self.status_sequence.pop(0) if len(self.status_sequence) > 1 else self.status_sequence[0]
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(f"status={code}".encode("utf-8"))

    def do_HEAD(self) -> None:  # noqa: N802
        self.send_response(200)
        self.end_headers()

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


class TestApplicationHealthChecker(unittest.TestCase):
    """Tests covering up/down detection, status codes, timeouts, and error cases."""

    def setUp(self) -> None:
        _TestHandler.status_sequence = [200]
        _TestHandler.delay_seconds = 0.0
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _TestHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_http_200_reports_up(self) -> None:
        result = ahc.check_application_health(f"http://127.0.0.1:{self.port}/")
        self.assertEqual(result.status, "up")
        self.assertEqual(result.http_status, 200)

    def test_http_404_and_503_report_down(self) -> None:
        _TestHandler.status_sequence = [404]
        res_404 = ahc.check_application_health(f"http://127.0.0.1:{self.port}/missing")
        self.assertEqual(res_404.status, "down")
        self.assertEqual(res_404.http_status, 404)

        _TestHandler.status_sequence = [503]
        res_503 = ahc.check_application_health(f"http://127.0.0.1:{self.port}/unavailable")
        self.assertEqual(res_503.status, "down")
        self.assertEqual(res_503.http_status, 503)

    def test_wisecow_raw_http_response_without_reason_phrase(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        raw_port = sock.getsockname()[1]

        def serve_once() -> None:
            conn, _ = sock.accept()
            with conn:
                conn.recv(1024)
                conn.sendall(b"HTTP/1.1 200\n\n\n<pre>Wisecow test</pre>\n")
            sock.close()

        t = threading.Thread(target=serve_once, daemon=True)
        t.start()

        result = ahc.check_application_health(f"http://127.0.0.1:{raw_port}/")
        self.assertEqual(result.status, "up")
        self.assertEqual(result.http_status, 200)

    def test_unreachable_port_reports_down(self) -> None:
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        unused_port = probe.getsockname()[1]
        probe.close()

        result = ahc.check_application_health(f"http://127.0.0.1:{unused_port}/", timeout=1.0)
        self.assertEqual(result.status, "down")
        self.assertIsNone(result.http_status)

    def test_timeout_reports_down(self) -> None:
        _TestHandler.delay_seconds = 0.6
        result = ahc.check_application_health(f"http://127.0.0.1:{self.port}/", timeout=0.15)
        self.assertEqual(result.status, "down")
        self.assertIsNone(result.http_status)

    def test_invalid_url_returns_exit_code_2(self) -> None:
        exit_code = ahc.main(["ftp://invalid-scheme.local"])
        self.assertEqual(exit_code, 2)

    def test_multi_check_uptime_logging(self) -> None:
        _TestHandler.status_sequence = [200, 500, 200]
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "app_health.log"
            exit_code = ahc.main(
                [
                    f"http://127.0.0.1:{self.port}/",
                    "--count",
                    "3",
                    "--interval",
                    "0.01",
                    "--log-file",
                    str(log_file),
                ]
            )
            self.assertEqual(exit_code, 1)
            log_text = log_file.read_text(encoding="utf-8")
            self.assertIn("is 'up'", log_text)
            self.assertIn("is 'down'", log_text)
            self.assertIn("2/3 checks up (66.67% uptime)", log_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
