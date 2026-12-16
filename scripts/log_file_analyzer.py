#!/usr/bin/env python3
"""Web Server Log File Analyzer Script (Problem Statement 2, Objective 3).

Analyzes Apache/Nginx access logs for common patterns including 404 errors,
most requested pages, top client IP addresses, HTTP status distribution, and
total bytes transferred, outputting a summarized report to console/file/JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


LOG_LINE_PATTERN = re.compile(
    r'^(?P<ip>\S+)\s+\S+\s+\S+\s+\[(?P<timestamp>[^\]]+)\]\s+'
    r'"(?P<request>[^"]*)"\s+(?P<status>\d{3})\s+(?P<bytes>\S+)'
)


class LogAnalyzerError(RuntimeError):
    """Raised when the log file cannot be read."""


@dataclass(frozen=True)
class LogSummaryReport:
    """Summarized metrics extracted from a web server access log."""

    log_file: str
    total_lines: int
    parsed_requests: int
    malformed_lines: int
    total_bytes_transferred: int
    error_404_count: int
    status_counts: dict[str, int]
    status_class_counts: dict[str, int]
    top_requested_pages: list[dict[str, object]]
    top_client_ips: list[dict[str, object]]
    top_404_pages: list[dict[str, object]]
    http_methods: dict[str, int]


def _extract_method_and_path(request: str) -> tuple[str, str]:
    parts = request.strip().split()
    if len(parts) >= 2:
        return parts[0].upper(), parts[1]
    if len(parts) == 1:
        return parts[0].upper(), "/"
    return "UNKNOWN", "/"


def analyze_log_file(log_path: Path, top_n: int = 5) -> LogSummaryReport:
    """Parse an Apache/Nginx access log and return a summarized report."""
    if top_n <= 0:
        raise ValueError("top_n must be greater than 0")
    if not log_path.exists():
        raise LogAnalyzerError(f"Log file not found: '{log_path}'")
    if not log_path.is_file():
        raise LogAnalyzerError(f"Log path is not a file: '{log_path}'")

    total_lines = 0
    parsed_requests = 0
    malformed_lines = 0
    total_bytes = 0
    error_404_count = 0

    status_counts: Counter[str] = Counter()
    status_class_counts: Counter[str] = Counter()
    page_counts: Counter[str] = Counter()
    ip_counts: Counter[str] = Counter()
    not_found_pages: Counter[str] = Counter()
    method_counts: Counter[str] = Counter()

    try:
        with log_path.open("r", encoding="utf-8", errors="replace") as handle:
            for raw_line in handle:
                stripped = raw_line.strip()
                if not stripped:
                    continue
                total_lines += 1

                match = LOG_LINE_PATTERN.match(stripped)
                if not match:
                    malformed_lines += 1
                    continue

                parsed_requests += 1
                ip = match.group("ip")
                status_str = match.group("status")
                status_code = int(status_str)
                raw_bytes = match.group("bytes")
                byte_count = int(raw_bytes) if raw_bytes.isdigit() else 0

                method, path = _extract_method_and_path(match.group("request"))

                total_bytes += byte_count
                ip_counts[ip] += 1
                page_counts[path] += 1
                method_counts[method] += 1
                status_counts[status_str] += 1
                status_class_counts[f"{status_code // 100}xx"] += 1

                if status_code == 404:
                    error_404_count += 1
                    not_found_pages[path] += 1
    except OSError as exc:
        raise LogAnalyzerError(f"Unable to read log file '{log_path}': {exc}") from exc

    return LogSummaryReport(
        log_file=str(log_path),
        total_lines=total_lines,
        parsed_requests=parsed_requests,
        malformed_lines=malformed_lines,
        total_bytes_transferred=total_bytes,
        error_404_count=error_404_count,
        status_counts=dict(sorted(status_counts.items())),
        status_class_counts=dict(sorted(status_class_counts.items())),
        top_requested_pages=[
            {"path": path, "count": count} for path, count in page_counts.most_common(top_n)
        ],
        top_client_ips=[
            {"ip": ip, "count": count} for ip, count in ip_counts.most_common(top_n)
        ],
        top_404_pages=[
            {"path": path, "count": count} for path, count in not_found_pages.most_common(top_n)
        ],
        http_methods=dict(sorted(method_counts.items())),
    )


def format_summary_text(report: LogSummaryReport) -> str:
    """Format a human-readable summary report."""
    lines = [
        "=== Web Server Log Analysis Summary ===",
        f"Log File               : {report.log_file}",
        f"Total Non-Empty Lines  : {report.total_lines}",
        f"Parsed Requests        : {report.parsed_requests}",
        f"Malformed Lines        : {report.malformed_lines}",
        f"Total Bytes Transferred: {report.total_bytes_transferred}",
        f"Total 404 Errors       : {report.error_404_count}",
        f"Status Class Breakdown : {report.status_class_counts}",
        f"HTTP Status Counts     : {report.status_counts}",
        f"HTTP Methods           : {report.http_methods}",
        "",
        "Top Requested Pages:",
    ]
    if report.top_requested_pages:
        for idx, entry in enumerate(report.top_requested_pages, start=1):
            lines.append(f"  {idx}. {entry['path']} ({entry['count']} requests)")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append("Top Client IP Addresses:")
    if report.top_client_ips:
        for idx, entry in enumerate(report.top_client_ips, start=1):
            lines.append(f"  {idx}. {entry['ip']} ({entry['count']} requests)")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append("Top 404 Not Found Paths:")
    if report.top_404_pages:
        for idx, entry in enumerate(report.top_404_pages, start=1):
            lines.append(f"  {idx}. {entry['path']} ({entry['count']} errors)")
    else:
        lines.append("  (none)")

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Analyze Apache/Nginx web server logs for 404 errors, top pages, and top IPs."
    )
    parser.add_argument("log_file", help="Path to the Apache/Nginx access log file.")
    parser.add_argument(
        "--top",
        type=int,
        default=5,
        help="Number of top requested pages, IPs, and 404 paths to display (default: 5).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to save the summarized report.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Format the summarized report as JSON.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint for Web Server Log File Analyzer."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        report = analyze_log_file(Path(args.log_file), top_n=args.top)
    except (LogAnalyzerError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    rendered = (
        json.dumps(asdict(report), indent=2)
        if args.json
        else format_summary_text(report)
    )
    print(rendered)

    if args.output:
        try:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: Failed to write report file '{args.output}': {exc}", file=sys.stderr)
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
