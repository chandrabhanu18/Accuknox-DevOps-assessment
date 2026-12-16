"""Unit and functional tests for scripts/automated_backup.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import automated_backup as ab  # noqa: E402


class TestAutomatedBackup(unittest.TestCase):
    """Tests covering local, SSH/S3 remote backup commands, reports, and error handling."""

    def test_local_backup_creates_valid_archive_and_success_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "app_data"
            (src / "sub").mkdir(parents=True)
            (src / "config.yaml").write_text("port: 4499\n", encoding="utf-8")
            (src / "sub" / "notes.txt").write_text("wisecow backup\n", encoding="utf-8")
            dest = tmp_path / "backups"
            report_file = tmp_path / "backup_report.log"

            exit_code = ab.main(
                [
                    str(src),
                    str(dest),
                    "--target-type",
                    "local",
                    "--report-file",
                    str(report_file),
                ]
            )

            self.assertEqual(exit_code, 0)
            archives = list(dest.glob("app_data_backup_*.tar.gz"))
            self.assertEqual(len(archives), 1)

            with tarfile.open(archives[0], "r:gz") as tar:
                names = tar.getnames()
            self.assertTrue(any(name.endswith("config.yaml") for name in names))
            self.assertTrue(any(name.endswith("notes.txt") for name in names))

            report_text = report_file.read_text(encoding="utf-8")
            self.assertIn("Backup SUCCESS", report_text)
            self.assertIn("Files: 2", report_text)

    def test_ssh_and_s3_command_construction_and_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "file.txt").write_text("hello", encoding="utf-8")

            captured_cmds: list[list[str]] = []

            def ok_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
                captured_cmds.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

            ssh_report = ab.run_backup(
                source_dir=str(src),
                destination="backup@10.0.0.5:/var/backups",
                target_type="ssh",
                ssh_port=2222,
                ssh_key="/home/user/.ssh/id_ed25519",
                runner=ok_runner,
            )
            self.assertEqual(ssh_report.status, "SUCCESS")
            self.assertEqual(captured_cmds[0][:5], ["scp", "-P", "2222", "-o", "BatchMode=yes"])
            self.assertIn("backup@10.0.0.5:/var/backups", captured_cmds[0])

            s3_report = ab.run_backup(
                source_dir=str(src),
                destination="s3://my-company-backups/wisecow",
                target_type="s3",
                runner=ok_runner,
            )
            self.assertEqual(s3_report.status, "SUCCESS")
            self.assertEqual(captured_cmds[1][:3], ["aws", "s3", "cp"])
            self.assertTrue(captured_cmds[1][4].startswith("s3://my-company-backups/wisecow/"))

    def test_remote_command_failure_produces_failure_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "data.bin").write_bytes(b"12345")

            def fail_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
                return subprocess.CompletedProcess(
                    cmd, 1, stdout="", stderr="ssh: connect to host 10.0.0.9 port 22: Connection timed out"
                )

            report = ab.run_backup(
                source_dir=str(src),
                destination="user@10.0.0.9:/backups",
                target_type="rsync",
                runner=fail_runner,
            )
            self.assertEqual(report.status, "FAILURE")
            self.assertIn("Connection timed out", report.message)
            self.assertIsNotNone(report.archive_sha256)

    def test_missing_source_directory_reports_failure_and_exit_code_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            missing = tmp_path / "does_not_exist"
            report_file = tmp_path / "fail.log"
            with mock.patch("builtins.print") as mock_print:
                exit_code = ab.main(
                    [
                        str(missing),
                        str(tmp_path / "dest"),
                        "--target-type",
                        "local",
                        "--report-file",
                        str(report_file),
                        "--json",
                    ]
                )
            self.assertEqual(exit_code, 1)
            payload = json.loads(mock_print.call_args[0][0])
            self.assertEqual(payload["status"], "FAILURE")
            self.assertIn("does not exist", payload["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
