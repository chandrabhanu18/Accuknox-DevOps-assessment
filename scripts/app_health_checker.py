#!/usr/bin/env python3
"""Application Health Checker Script (Problem Statement 2, Objective 4).

Checks the availability and HTTP response status codes of a target web
application, classifies the application explicitly as 'up' or 'down',
tracks uptime percentage across checks, and logs results to console/file.
"""

from __future__ import annotations

import argparse
import json
import logging
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


DEFAULT_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True)
class HealthCheckResult:
    """Result of a single HTTP application health check."""

    timestamp: str
    url: str
    status: str  # "up" or "down"
    http_status: Optional[int]
    response_time_ms: float
    reason: str


def validate_http_url(url: str) -> str:
    """Validate that the target URL is a well-formed HTTP/HTTPS URL."""
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError(
            f"Invalid URL '{url}'. Expected an http:// or https:// URL with a valid host."
        )
    return url.strip()


def parse_expected_statuses(raw: str) -> set[int]:
    """Parse comma-separated HTTP status codes or ranges (e.g. '200-299,302')."""
    codes: set[int] = set()
    for part in raw.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-", 1)
            try:
                start = int(bounds[0].strip())
                end = int(bounds[1].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid status range '{token}'") from exc
            if start < 100 or end > 599 or start > end:
                raise ValueError(f"Status range out of bounds (100-599): '{token}'")
            codes.update(range(start, end + 1))
        else:
            try:
                code = int(token)
            except ValueError as exc:
                raise ValueError(f"Invalid HTTP status code '{token}'") from exc
            if code < 100 or code > 599:
                raise ValueError(f"HTTP status code out of bounds (100-599): {code}")
            codes.add(code)

    if not codes:
        raise ValueError("At least one expected HTTP status code must be provided.")
    return codes


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent urllib from automatically following HTTP 3xx redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_application_health(
    url: str,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    method: str = "GET",
    expected_statuses: Optional[set[int]] = None,
    insecure: bool = False,
    follow_redirects: bool = True,
) -> HealthCheckResult:
    """Probe an HTTP/HTTPS endpoint and classify it as 'up' or 'down'."""
    validated_url = validate_http_url(url)
    if timeout <= 0:
        raise ValueError("timeout must be greater than 0")

    allowed_codes = expected_statuses or set(range(200, 300))
    ssl_context: Optional[ssl.SSLContext] = None
    if validated_url.lower().startswith("https://"):
        if insecure:
            ssl_context = ssl._create_unverified_context()
        else:
            ssl_context = ssl.create_default_context()

    handlers: list[urllib.request.BaseHandler] = []
    if ssl_context is not None:
        handlers.append(urllib.request.HTTPSHandler(context=ssl_context))
    if not follow_redirects:
        handlers.append(_NoRedirectHandler())

    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(
        validated_url,
        method=method.upper(),
        headers={"User-Agent": "AccuKnox-AppHealthChecker/1.0"},
    )

    started = time.perf_counter()
    timestamp = datetime.now(timezone.utc).isoformat()

    try:
        with opener.open(request, timeout=timeout) as response:
            status_code = int(response.getcode())
            # Read a small slice to confirm the response stream is readable.
            response.read(256)
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            if status_code in allowed_codes:
                return HealthCheckResult(
                    timestamp=timestamp,
                    url=validated_url,
                    status="up",
                    http_status=status_code,
                    response_time_ms=elapsed_ms,
                    reason=f"HTTP {status_code} matched expected healthy status",
                )
            return HealthCheckResult(
                timestamp=timestamp,
                url=validated_url,
                status="down",
                http_status=status_code,
                response_time_ms=elapsed_ms,
                reason=f"HTTP {status_code} is outside expected healthy status codes",
            )
    except urllib.error.HTTPError as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        status_code = int(exc.code)
        reason = exc.reason
        exc.close()
        if status_code in allowed_codes:
            return HealthCheckResult(
                timestamp=timestamp,
                url=validated_url,
                status="up",
                http_status=status_code,
                response_time_ms=elapsed_ms,
                reason=f"HTTP {status_code} matched expected healthy status",
            )
        return HealthCheckResult(
            timestamp=timestamp,
            url=validated_url,
            status="down",
            http_status=status_code,
            response_time_ms=elapsed_ms,
            reason=f"HTTP error status {status_code}: {reason}",
        )
    except urllib.error.URLError as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return HealthCheckResult(
            timestamp=timestamp,
            url=validated_url,
            status="down",
            http_status=None,
            response_time_ms=elapsed_ms,
            reason=f"Connection/request failed: {exc.reason}",
        )
    except Exception as exc:  # noqa: BLE001 - report unexpected socket/TLS/HTTP errors cleanly
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return HealthCheckResult(
            timestamp=timestamp,
            url=validated_url,
            status="down",
            http_status=None,
            response_time_ms=elapsed_ms,
            reason=f"Request error ({type(exc).__name__}): {exc}",
        )


def _close_logger_handlers(logger: logging.Logger) -> None:
    """Flush and close all handlers attached to a logger."""
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)


def configure_logger(log_file: Optional[str]) -> logging.Logger:
    """Configure logger that writes to console and optionally to a log file."""
    logger = logging.getLogger("app_health_checker")
    logger.setLevel(logging.INFO)
    _close_logger_handlers(logger)
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Check application HTTP availability and report 'up' or 'down' status."
    )
    parser.add_argument(
        "url",
        help="Target application URL (e.g., http://localhost:4499 or https://wisecow.local).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"HTTP request timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS}).",
    )
    parser.add_argument(
        "--method",
        choices=["GET", "HEAD"],
        default="GET",
        help="HTTP method used for the health probe (default: GET).",
    )
    parser.add_argument(
        "--expected-status",
        default="200-299",
        help="Comma-separated HTTP status codes or ranges considered healthy (default: 200-299).",
    )
    parser.add_argument(
        "--no-follow-redirects",
        action="store_true",
        help="Do not follow HTTP 3xx redirects automatically.",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Skip TLS certificate verification for self-signed HTTPS endpoints.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=5.0,
        help="Seconds between checks when --count is not 1 (default: 5.0).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of checks to execute; 0 runs continuously until interrupted (default: 1).",
    )
    parser.add_argument(
        "--log-file",
        default=None,
        help="Optional log file path to record health checks.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit check results as JSON.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint for Application Health Checker."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        validated_url = validate_http_url(args.url)
        expected_codes = parse_expected_statuses(args.expected_status)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.timeout <= 0 or args.interval < 0 or args.count < 0:
        print("ERROR: --timeout must be > 0, and --interval / --count must be >= 0.", file=sys.stderr)
        return 2

    try:
        logger = configure_logger(args.log_file)
    except OSError as exc:
        print(f"ERROR: Cannot open log file '{args.log_file}': {exc}", file=sys.stderr)
        return 2

    total_checks = 0
    up_checks = 0
    last_status = "down"
    results: list[HealthCheckResult] = []

    try:
        while args.count == 0 or total_checks < args.count:
            result = check_application_health(
                url=validated_url,
                timeout=args.timeout,
                method=args.method,
                expected_statuses=expected_codes,
                insecure=args.insecure,
                follow_redirects=not args.no_follow_redirects,
            )
            total_checks += 1
            if result.status == "up":
                up_checks += 1
            last_status = result.status
            results.append(result)

            uptime_pct = round((up_checks / total_checks) * 100.0, 2)
            if args.json:
                payload = asdict(result)
                payload["uptime_percent"] = uptime_pct
                payload["checks_completed"] = total_checks
                print(json.dumps(payload))
            else:
                http_label = str(result.http_status) if result.http_status is not None else "N/A"
                message = (
                    f"Application '{result.url}' is '{result.status}' | "
                    f"HTTP Status: {http_label} | Latency: {result.response_time_ms:.2f} ms | "
                    f"Uptime: {uptime_pct:.2f}% ({up_checks}/{total_checks}) | "
                    f"Detail: {result.reason}"
                )
                if result.status == "up":
                    logger.info("%s", message)
                else:
                    logger.warning("%s", message)

            if args.count == 0 or total_checks < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        logger.info("Health checks interrupted by user.")
    finally:
        if total_checks > 1 and not args.json:
            overall_uptime = round((up_checks / total_checks) * 100.0, 2)
            logger.info(
                "Summary for '%s': %d/%d checks up (%.2f%% uptime).",
                validated_url,
                up_checks,
                total_checks,
                overall_uptime,
            )
        _close_logger_handlers(logger)

    return 0 if last_status == "up" and up_checks == total_checks else 1


if __name__ == "__main__":
    sys.exit(main())
