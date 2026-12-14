#!/usr/bin/env python3
"""Linux System Health Monitoring Script (Problem Statement 2, Objective 1).

Monitors CPU usage, memory usage, disk space usage, and running processes on a
Linux system by reading kernel interfaces (/proc/stat, /proc/meminfo, /proc)
and filesystem statistics. Emits alerts to the console and a log file whenever
any metric exceeds its configured threshold.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional


DEFAULT_CPU_THRESHOLD = 80.0
DEFAULT_MEMORY_THRESHOLD = 80.0
DEFAULT_DISK_THRESHOLD = 80.0
DEFAULT_PROCESS_THRESHOLD = 300
DEFAULT_SAMPLE_INTERVAL = 0.5


class SystemMetricsError(RuntimeError):
    """Raised when Linux system health metrics cannot be collected."""


@dataclass(frozen=True)
class ThresholdConfig:
    """Threshold configuration for system health alerts."""

    cpu_percent: float = DEFAULT_CPU_THRESHOLD
    memory_percent: float = DEFAULT_MEMORY_THRESHOLD
    disk_percent: float = DEFAULT_DISK_THRESHOLD
    max_processes: int = DEFAULT_PROCESS_THRESHOLD


@dataclass(frozen=True)
class ProcessSummary:
    """Process count statistics from /proc."""

    total_processes: int
    running_processes: int


@dataclass(frozen=True)
class DiskSummary:
    """Disk usage statistics for a mounted path."""

    path: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    used_percent: float


@dataclass(frozen=True)
class MemorySummary:
    """Memory usage statistics from /proc/meminfo."""

    total_kb: int
    available_kb: int
    used_kb: int
    used_percent: float


@dataclass(frozen=True)
class HealthReport:
    """Complete snapshot of Linux system health and threshold alerts."""

    timestamp: str
    cpu_percent: float
    memory: MemorySummary
    disk: DiskSummary
    processes: ProcessSummary
    alerts: list[str]

    @property
    def is_healthy(self) -> bool:
        """Return True when no threshold alerts were triggered."""
        return len(self.alerts) == 0


def _read_proc_stat_cpu(proc_dir: Path) -> tuple[int, int]:
    """Read aggregate CPU busy and total jiffies from /proc/stat."""
    stat_file = proc_dir / "stat"
    try:
        lines = stat_file.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise SystemMetricsError(f"Unable to read {stat_file}: {exc}") from exc

    for line in lines:
        if line.startswith("cpu "):
            parts = line.split()
            if len(parts) < 5:
                raise SystemMetricsError(f"Malformed cpu line in {stat_file}: {line!r}")
            try:
                values = [int(value) for value in parts[1:]]
            except ValueError as exc:
                raise SystemMetricsError(f"Non-integer CPU counters in {stat_file}: {line!r}") from exc
            idle = values[3] + (values[4] if len(values) > 4 else 0)
            total = sum(values)
            if total <= 0:
                raise SystemMetricsError(f"Invalid total CPU time ({total}) in {stat_file}")
            return total - idle, total

    raise SystemMetricsError(f"Missing aggregate 'cpu ' entry in {stat_file}")


def get_cpu_usage(
    proc_dir: Path = Path("/proc"),
    sample_interval: float = DEFAULT_SAMPLE_INTERVAL,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> float:
    """Calculate CPU utilization percentage over a short sampling interval."""
    if sample_interval < 0:
        raise ValueError("sample_interval must be non-negative")

    sleep_impl = sleep_fn or time.sleep
    busy_1, total_1 = _read_proc_stat_cpu(proc_dir)
    sleep_impl(sample_interval)
    busy_2, total_2 = _read_proc_stat_cpu(proc_dir)

    delta_total = total_2 - total_1
    delta_busy = busy_2 - busy_1
    if delta_total <= 0:
        raise SystemMetricsError("CPU counter did not advance between samples")

    usage = (delta_busy / delta_total) * 100.0
    return round(max(0.0, min(100.0, usage)), 2)


def get_memory_usage(proc_dir: Path = Path("/proc")) -> MemorySummary:
    """Parse memory utilization from /proc/meminfo."""
    meminfo_file = proc_dir / "meminfo"
    try:
        lines = meminfo_file.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise SystemMetricsError(f"Unable to read {meminfo_file}: {exc}") from exc

    metrics: dict[str, int] = {}
    for line in lines:
        if ":" not in line:
            continue
        key, raw_value = line.split(":", 1)
        tokens = raw_value.strip().split()
        if not tokens:
            continue
        try:
            metrics[key.strip()] = int(tokens[0])
        except ValueError as exc:
            raise SystemMetricsError(f"Invalid value for {key} in {meminfo_file}: {raw_value!r}") from exc

    total_kb = metrics.get("MemTotal")
    if total_kb is None or total_kb <= 0:
        raise SystemMetricsError(f"Missing or invalid MemTotal in {meminfo_file}")

    if "MemAvailable" in metrics:
        available_kb = metrics["MemAvailable"]
    elif "MemFree" in metrics:
        available_kb = metrics["MemFree"] + metrics.get("Buffers", 0) + metrics.get("Cached", 0)
    else:
        raise SystemMetricsError(f"Missing MemAvailable and MemFree in {meminfo_file}")

    available_kb = max(0, min(total_kb, available_kb))
    used_kb = total_kb - available_kb
    used_percent = round((used_kb / total_kb) * 100.0, 2)
    return MemorySummary(
        total_kb=total_kb,
        available_kb=available_kb,
        used_kb=used_kb,
        used_percent=used_percent,
    )


def get_disk_usage(path: str = "/") -> DiskSummary:
    """Collect disk utilization for the specified filesystem path."""
    try:
        usage = shutil.disk_usage(path)
    except OSError as exc:
        raise SystemMetricsError(f"Unable to inspect disk usage for '{path}': {exc}") from exc

    if usage.total <= 0:
        raise SystemMetricsError(f"Reported total disk space is zero for '{path}'")

    used_percent = round((usage.used / usage.total) * 100.0, 2)
    return DiskSummary(
        path=path,
        total_bytes=usage.total,
        used_bytes=usage.used,
        free_bytes=usage.free,
        used_percent=used_percent,
    )


def get_process_summary(proc_dir: Path = Path("/proc")) -> ProcessSummary:
    """Count total processes and actively running ('R') processes in /proc."""
    try:
        entries = list(proc_dir.iterdir())
    except OSError as exc:
        raise SystemMetricsError(f"Unable to list processes in {proc_dir}: {exc}") from exc

    total_processes = 0
    running_processes = 0
    for entry in entries:
        if not entry.name.isdigit():
            continue
        total_processes += 1
        stat_path = entry / "stat"
        try:
            stat_content = stat_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            # A short-lived process can exit between directory listing and reading stat.
            continue
        rparen = stat_content.rfind(")")
        if rparen != -1:
            after = stat_content[rparen + 1 :].lstrip()
            if after and after[0] == "R":
                running_processes += 1

    return ProcessSummary(
        total_processes=total_processes,
        running_processes=running_processes,
    )


def evaluate_thresholds(
    cpu_percent: float,
    memory: MemorySummary,
    disk: DiskSummary,
    processes: ProcessSummary,
    thresholds: ThresholdConfig,
) -> list[str]:
    """Compare system metrics against thresholds and return alert messages."""
    alerts: list[str] = []
    if cpu_percent > thresholds.cpu_percent:
        alerts.append(
            f"ALERT: CPU usage is {cpu_percent:.2f}% (threshold: > {thresholds.cpu_percent:.2f}%)"
        )
    if memory.used_percent > thresholds.memory_percent:
        alerts.append(
            f"ALERT: Memory usage is {memory.used_percent:.2f}% "
            f"(threshold: > {thresholds.memory_percent:.2f}%)"
        )
    if disk.used_percent > thresholds.disk_percent:
        alerts.append(
            f"ALERT: Disk usage on '{disk.path}' is {disk.used_percent:.2f}% "
            f"(threshold: > {thresholds.disk_percent:.2f}%)"
        )
    if processes.total_processes > thresholds.max_processes:
        alerts.append(
            f"ALERT: Total processes is {processes.total_processes} "
            f"(threshold: > {thresholds.max_processes})"
        )
    return alerts


def collect_health_report(
    thresholds: ThresholdConfig,
    proc_dir: Path = Path("/proc"),
    disk_path: str = "/",
    sample_interval: float = DEFAULT_SAMPLE_INTERVAL,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> HealthReport:
    """Collect all Linux health metrics and evaluate threshold alerts."""
    if not proc_dir.exists() or not proc_dir.is_dir():
        raise SystemMetricsError(
            f"Linux procfs directory '{proc_dir}' not found. "
            "This script monitors a Linux system with /proc mounted."
        )

    cpu_percent = get_cpu_usage(
        proc_dir=proc_dir,
        sample_interval=sample_interval,
        sleep_fn=sleep_fn,
    )
    memory = get_memory_usage(proc_dir=proc_dir)
    disk = get_disk_usage(path=disk_path)
    processes = get_process_summary(proc_dir=proc_dir)
    alerts = evaluate_thresholds(cpu_percent, memory, disk, processes, thresholds)

    return HealthReport(
        timestamp=datetime.now(timezone.utc).isoformat(),
        cpu_percent=cpu_percent,
        memory=memory,
        disk=disk,
        processes=processes,
        alerts=alerts,
    )


def _close_logger_handlers(logger: logging.Logger) -> None:
    """Flush and close all handlers attached to a logger."""
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)


def configure_logger(log_file: Optional[str]) -> logging.Logger:
    """Configure logger that writes to console and optionally to a log file."""
    logger = logging.getLogger("system_health_monitor")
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


def format_report_lines(report: HealthReport) -> list[str]:
    """Format a human-readable summary of the system health report."""
    gib = 1024 ** 3
    mem_used_gb = report.memory.used_kb / (1024 ** 2)
    mem_total_gb = report.memory.total_kb / (1024 ** 2)
    lines = [
        (
            f"System Health Snapshot | CPU: {report.cpu_percent:.2f}% | "
            f"Memory: {report.memory.used_percent:.2f}% ({mem_used_gb:.2f}/{mem_total_gb:.2f} GiB) | "
            f"Disk ({report.disk.path}): {report.disk.used_percent:.2f}% "
            f"({report.disk.used_bytes / gib:.2f}/{report.disk.total_bytes / gib:.2f} GiB) | "
            f"Processes: {report.processes.total_processes} total "
            f"({report.processes.running_processes} running)"
        )
    ]
    return lines


def _validate_positive_float(value: str) -> float:
    parsed = float(value)
    if parsed < 0 or parsed > 100:
        raise argparse.ArgumentTypeError("Threshold percentage must be between 0 and 100.")
    return parsed


def _validate_non_negative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("Value must be non-negative.")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Monitor Linux CPU, memory, disk space, and running processes."
    )
    parser.add_argument(
        "--cpu-threshold",
        type=_validate_positive_float,
        default=DEFAULT_CPU_THRESHOLD,
        help=f"Alert when CPU usage exceeds this percentage (default: {DEFAULT_CPU_THRESHOLD}).",
    )
    parser.add_argument(
        "--memory-threshold",
        type=_validate_positive_float,
        default=DEFAULT_MEMORY_THRESHOLD,
        help=f"Alert when memory usage exceeds this percentage (default: {DEFAULT_MEMORY_THRESHOLD}).",
    )
    parser.add_argument(
        "--disk-threshold",
        type=_validate_positive_float,
        default=DEFAULT_DISK_THRESHOLD,
        help=f"Alert when disk usage exceeds this percentage (default: {DEFAULT_DISK_THRESHOLD}).",
    )
    parser.add_argument(
        "--process-threshold",
        type=_validate_non_negative_int,
        default=DEFAULT_PROCESS_THRESHOLD,
        help=f"Alert when total running processes exceed this count (default: {DEFAULT_PROCESS_THRESHOLD}).",
    )
    parser.add_argument(
        "--disk-path",
        default="/",
        help="Filesystem mount path to monitor for disk space (default: '/').",
    )
    parser.add_argument(
        "--proc-dir",
        default="/proc",
        help="Path to Linux proc filesystem (default: '/proc').",
    )
    parser.add_argument(
        "--sample-interval",
        type=float,
        default=DEFAULT_SAMPLE_INTERVAL,
        help=f"CPU sampling interval in seconds (default: {DEFAULT_SAMPLE_INTERVAL}).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=5.0,
        help="Seconds between checks when --count is not 1 (default: 5.0).",
    )
    parser.add_argument(
        "--count",
        type=_validate_non_negative_int,
        default=1,
        help="Number of monitoring cycles to run; 0 means run continuously (default: 1).",
    )
    parser.add_argument(
        "--log-file",
        default="system_health_monitor.log",
        help="Path to log file for metrics and alerts (default: system_health_monitor.log).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output each check report as JSON to stdout in addition to logging.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint for Linux System Health Monitor."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.sample_interval < 0 or args.interval < 0:
        parser.error("--sample-interval and --interval must be non-negative.")

    try:
        logger = configure_logger(args.log_file)
    except OSError as exc:
        print(f"ERROR: Cannot initialize log file '{args.log_file}': {exc}", file=sys.stderr)
        return 2

    thresholds = ThresholdConfig(
        cpu_percent=args.cpu_threshold,
        memory_percent=args.memory_threshold,
        disk_percent=args.disk_threshold,
        max_processes=args.process_threshold,
    )

    iteration = 0
    any_alert = False

    try:
        while args.count == 0 or iteration < args.count:
            iteration += 1
            try:
                report = collect_health_report(
                    thresholds=thresholds,
                    proc_dir=Path(args.proc_dir),
                    disk_path=args.disk_path,
                    sample_interval=args.sample_interval,
                )
            except (SystemMetricsError, ValueError) as exc:
                logger.error("Failed to collect system health metrics: %s", exc)
                return 2

            if args.json:
                print(json.dumps(asdict(report), indent=2))
            else:
                for line in format_report_lines(report):
                    logger.info("%s", line)

            if report.alerts:
                any_alert = True
                for alert in report.alerts:
                    logger.warning("%s", alert)
            else:
                logger.info("STATUS: OK — All system metrics are within defined thresholds.")

            if args.count == 0 or iteration < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        logger.info("Monitoring interrupted by user.")
    finally:
        _close_logger_handlers(logger)

    return 1 if any_alert else 0


if __name__ == "__main__":
    sys.exit(main())
