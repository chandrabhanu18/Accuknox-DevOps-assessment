"""Unit and functional tests for scripts/log_file_analyzer.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import log_file_analyzer as lfa  # noqa: E402


SAMPLE_ACCESS_LOG = """192.168.1.10 - - [14/Dec/2026:10:00:01 +0000] "GET / HTTP/1.1" 200 512 "-" "curl/8.5"
192.168.1.10 - - [14/Dec/2026:10:00:02 +0000] "GET /wisdom HTTP/1.1" 200 1024 "-" "Mozilla/5.0"
10.0.0.5 - - [14/Dec/2026:10:00:03 +0000] "GET /missing-page HTTP/1.1" 404 196 "-" "curl/8.5"
192.168.1.10 - - [14/Dec/2026:10:00:04 +0000] "GET / HTTP/1.1" 200 512 "-" "curl/8.5"
203.0.113.42 - - [14/Dec/2026:10:00:05 +0000] "GET /admin HTTP/1.1" 404 196 "-" "Scanner/1.0"
203.0.113.42 - - [14/Dec/2026:10:00:06 +0000] "GET /admin HTTP/1.1" 404 196 "-" "Scanner/1.0"
10.0.0.5 - - [14/Dec/2026:10:00:07 +0000] "POST /api/health HTTP/1.1" 500 64 "-" "kube-probe/1.31"
corrupted log line without expected apache/nginx format
"""


class TestLogFileAnalyzer(unittest.TestCase):
    """Tests covering Apache/Nginx parsing, 404 counts, top pages/IPs, and errors."""

    def test_analyzes_404_errors_top_pages_and_top_ips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "access.log"
            log_path.write_text(SAMPLE_ACCESS_LOG, encoding="utf-8")

            report = lfa.analyze_log_file(log_path, top_n=2)

            self.assertEqual(report.total_lines, 8)
            self.assertEqual(report.parsed_requests, 7)
            self.assertEqual(report.malformed_lines, 1)
            self.assertEqual(report.error_404_count, 3)
            self.assertEqual(report.total_bytes_transferred, 512 + 1024 + 196 + 512 + 196 + 196 + 64)
            self.assertEqual(report.status_counts, {"200": 3, "404": 3, "500": 1})
            self.assertEqual(report.top_requested_pages[0], {"path": "/", "count": 2})
            self.assertEqual(report.top_client_ips[0], {"ip": "192.168.1.10", "count": 3})
            self.assertEqual(report.top_404_pages[0], {"path": "/admin", "count": 2})

    def test_cli_json_and_output_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log_path = tmp_path / "nginx.log"
            out_path = tmp_path / "summary.json"
            log_path.write_text(SAMPLE_ACCESS_LOG, encoding="utf-8")

            with mock.patch("builtins.print") as mock_print:
                exit_code = lfa.main(
                    [str(log_path), "--top", "3", "--json", "--output", str(out_path)]
                )

            self.assertEqual(exit_code, 0)
            printed_payload = json.loads(mock_print.call_args[0][0])
            file_payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(printed_payload["error_404_count"], 3)
            self.assertEqual(file_payload, printed_payload)

    def test_missing_log_file_returns_exit_code_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.log"
            exit_code = lfa.main([str(missing)])
            self.assertEqual(exit_code, 2)

    def test_empty_log_file_returns_zero_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_log = Path(tmp) / "empty.log"
            empty_log.write_text("", encoding="utf-8")
            report = lfa.analyze_log_file(empty_log)
            self.assertEqual(report.parsed_requests, 0)
            self.assertEqual(report.error_404_count, 0)
            self.assertEqual(report.top_requested_pages, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
