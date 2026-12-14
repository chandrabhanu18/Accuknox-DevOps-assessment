"""Unit and functional tests for scripts/system_health_monitor.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import system_health_monitor as shm  # noqa: E402


def _create_mock_proc(
    base: Path,
    *,
    stat_samples: list[str] | None = None,
    meminfo: str | None = None,
    pids: dict[int, str] | None = None,
) -> Path:
    proc_dir = base / "proc"
    proc_dir.mkdir(parents=True, exist_ok=True)

    if stat_samples:
        (proc_dir / "stat").write_text(stat_samples[0], encoding="utf-8")

    if meminfo is not None:
        (proc_dir / "meminfo").write_text(meminfo, encoding="utf-8")

    if pids is not None:
        for pid, state in pids.items():
            pid_dir = proc_dir / str(pid)
            pid_dir.mkdir(parents=True, exist_ok=True)
            (pid_dir / "stat").write_text(
                f"{pid} (worker) {state} 1 {pid} {pid} 0 -1 0",
                encoding="utf-8",
            )

    return proc_dir


class TestSystemHealthMonitor(unittest.TestCase):
    """Tests covering normal metrics, threshold alerts, and error handling."""

    def test_healthy_system_metrics_and_no_alerts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            meminfo = (
                "MemTotal:       16000000 kB\n"
                "MemFree:         4000000 kB\n"
                "MemAvailable:   10000000 kB\n"
            )
            proc_dir = _create_mock_proc(
                tmp_path,
                stat_samples=["cpu  100 0 50 850 0 0 0 0 0 0\n"],
                meminfo=meminfo,
                pids={1: "S", 10: "R", 20: "S"},
            )

            # Second sample adds 20 busy jiffies and 80 idle jiffies -> 20% CPU.
            def fake_sleep(_interval: float) -> None:
                (proc_dir / "stat").write_text(
                    "cpu  115 0 55 930 0 0 0 0 0 0\n",
                    encoding="utf-8",
                )

            with mock.patch(
                "system_health_monitor.shutil.disk_usage",
                return_value=mock.Mock(total=1000, used=400, free=600),
            ):
                report = shm.collect_health_report(
                    thresholds=shm.ThresholdConfig(
                        cpu_percent=80.0,
                        memory_percent=80.0,
                        disk_percent=80.0,
                        max_processes=10,
                    ),
                    proc_dir=proc_dir,
                    disk_path="/",
                    sample_interval=0.01,
                    sleep_fn=fake_sleep,
                )

            self.assertAlmostEqual(report.cpu_percent, 20.0, places=2)
            self.assertAlmostEqual(report.memory.used_percent, 37.5, places=2)
            self.assertAlmostEqual(report.disk.used_percent, 40.0, places=2)
            self.assertEqual(report.processes.total_processes, 3)
            self.assertEqual(report.processes.running_processes, 1)
            self.assertTrue(report.is_healthy)
            self.assertEqual(report.alerts, [])

    def test_all_thresholds_breached_generate_alerts_and_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            meminfo = (
                "MemTotal:       1000000 kB\n"
                "MemAvailable:    100000 kB\n"
            )
            proc_dir = _create_mock_proc(
                tmp_path,
                stat_samples=["cpu  100 0 0 900 0 0 0 0 0 0\n"],
                meminfo=meminfo,
                pids={1: "R", 2: "R", 3: "S", 4: "S"},
            )
            log_file = tmp_path / "alerts.log"

            call_count = 0

            def advancing_stat(_interval: float) -> None:
                nonlocal call_count
                call_count += 1
                # +90 busy, +10 idle -> 90% CPU.
                (proc_dir / "stat").write_text(
                    "cpu  190 0 0 910 0 0 0 0 0 0\n",
                    encoding="utf-8",
                )

            with (
                mock.patch("system_health_monitor.time.sleep", side_effect=advancing_stat),
                mock.patch(
                    "system_health_monitor.shutil.disk_usage",
                    return_value=mock.Mock(total=1000, used=920, free=80),
                ),
            ):
                exit_code = shm.main(
                    [
                        "--proc-dir",
                        str(proc_dir),
                        "--disk-path",
                        "/",
                        "--cpu-threshold",
                        "80",
                        "--memory-threshold",
                        "80",
                        "--disk-threshold",
                        "85",
                        "--process-threshold",
                        "2",
                        "--sample-interval",
                        "0.01",
                        "--log-file",
                        str(log_file),
                    ]
                )

            self.assertEqual(call_count, 1)
            self.assertEqual(exit_code, 1)
            log_text = log_file.read_text(encoding="utf-8")
            self.assertIn("ALERT: CPU usage is 90.00%", log_text)
            self.assertIn("ALERT: Memory usage is 90.00%", log_text)
            self.assertIn("ALERT: Disk usage on '/' is 92.00%", log_text)
            self.assertIn("ALERT: Total processes is 4", log_text)

    def test_error_handling_missing_proc_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_proc = Path(tmp) / "nonexistent_proc"
            log_file = Path(tmp) / "err.log"
            exit_code = shm.main(
                [
                    "--proc-dir",
                    str(missing_proc),
                    "--log-file",
                    str(log_file),
                ]
            )
            self.assertEqual(exit_code, 2)
            self.assertIn("Failed to collect system health metrics", log_file.read_text(encoding="utf-8"))

    def test_error_handling_malformed_proc_stat_and_meminfo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc_dir = _create_mock_proc(
                Path(tmp),
                stat_samples=["cpu bad data\n"],
                meminfo="MemFree: 100 kB\n",
                pids={},
            )
            with self.assertRaises(shm.SystemMetricsError):
                shm.get_cpu_usage(proc_dir=proc_dir, sample_interval=0.0, sleep_fn=lambda _: None)
            with self.assertRaises(shm.SystemMetricsError):
                shm.get_memory_usage(proc_dir=proc_dir)

    def test_error_handling_invalid_disk_path(self) -> None:
        with self.assertRaises(shm.SystemMetricsError):
            shm.get_disk_usage("/definitely/nonexistent/mount/path/accuknox")

    def test_json_output_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proc_dir = _create_mock_proc(
                tmp_path,
                stat_samples=["cpu  100 0 0 900 0 0 0 0 0 0\n"],
                meminfo="MemTotal: 1000 kB\nMemAvailable: 500 kB\n",
                pids={1: "S"},
            )
            log_file = tmp_path / "json_run.log"

            def advance(_interval: float) -> None:
                (proc_dir / "stat").write_text("cpu  110 0 0 990 0 0 0 0 0 0\n", encoding="utf-8")

            with (
                mock.patch("system_health_monitor.time.sleep", side_effect=advance),
                mock.patch(
                    "system_health_monitor.shutil.disk_usage",
                    return_value=mock.Mock(total=1000, used=250, free=750),
                ),
                mock.patch("builtins.print") as mock_print,
            ):
                exit_code = shm.main(
                    [
                        "--proc-dir",
                        str(proc_dir),
                        "--sample-interval",
                        "0.01",
                        "--log-file",
                        str(log_file),
                        "--json",
                    ]
                )

            self.assertEqual(exit_code, 0)
            payload = json.loads(mock_print.call_args[0][0])
            self.assertEqual(payload["cpu_percent"], 10.0)
            self.assertEqual(payload["memory"]["used_percent"], 50.0)
            self.assertEqual(payload["disk"]["used_percent"], 25.0)
            self.assertEqual(payload["processes"]["total_processes"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
