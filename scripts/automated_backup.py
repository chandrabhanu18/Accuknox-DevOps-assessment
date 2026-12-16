#!/usr/bin/env python3
"""Automated Backup Solution Script (Problem Statement 2, Objective 2).

Automates backing up a specified directory to a remote server (via SSH/rsync or
scp), cloud storage (AWS S3 via aws CLI), or a local archive destination, and
produces a detailed backup status report (SUCCESS / FAILURE) to console and file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional


@dataclass(frozen=True)
class BackupReport:
    """Structured report of a backup execution."""

    timestamp: str
    source_dir: str
    destination: str
    target_type: str
    status: str  # "SUCCESS" or "FAILURE"
    files_backed_up: int
    archive_size_bytes: int
    archive_sha256: Optional[str]
    duration_seconds: float
    message: str


def _close_logger_handlers(logger: logging.Logger) -> None:
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)


def configure_logger(report_file: Optional[str]) -> logging.Logger:
    """Configure console and optional report log file logger."""
    logger = logging.getLogger("automated_backup")
    logger.setLevel(logging.INFO)
    _close_logger_handlers(logger)
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if report_file:
        path = Path(report_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup_archive(source_dir: Path, archive_path: Path) -> tuple[int, int, str]:
    """Create a gzip-compressed tar archive of source_dir and return stats."""
    file_count = 0
    archive_path.parent.mkdir(parents=True, exist_ok=True)

    with tarfile.open(archive_path, "w:gz") as tar:
        for item in sorted(source_dir.rglob("*")):
            arcname = Path(source_dir.name) / item.relative_to(source_dir)
            tar.add(item, arcname=str(arcname), recursive=False)
            if item.is_file():
                file_count += 1

    size_bytes = archive_path.stat().st_size
    checksum = _sha256_file(archive_path)
    return file_count, size_bytes, checksum


def build_remote_command(
    *,
    target_type: str,
    archive_path: Path,
    destination: str,
    ssh_port: int = 22,
    ssh_key: Optional[str] = None,
) -> list[str]:
    """Construct the CLI command used to upload the backup archive."""
    if target_type == "ssh":
        if ":" not in destination:
            raise ValueError(
                "SSH destination must use '[user@]host:/remote/path' format."
            )
        cmd = ["scp", "-P", str(ssh_port), "-o", "BatchMode=yes"]
        if ssh_key:
            cmd.extend(["-i", ssh_key])
        cmd.extend([str(archive_path), destination])
        return cmd

    if target_type == "rsync":
        if ":" not in destination:
            raise ValueError(
                "Rsync destination must use '[user@]host:/remote/path' format."
            )
        ssh_cmd = f"ssh -p {ssh_port} -o BatchMode=yes"
        if ssh_key:
            ssh_cmd += f" -i {shlex.quote(ssh_key)}"
        return ["rsync", "-az", "-e", ssh_cmd, str(archive_path), destination]

    if target_type == "s3":
        if not destination.startswith("s3://"):
            raise ValueError("S3 destination must start with 's3://'.")
        dest_uri = destination.rstrip("/") + "/" + archive_path.name
        return ["aws", "s3", "cp", str(archive_path), dest_uri]

    raise ValueError(f"Unsupported target_type: {target_type}")


def run_backup(
    *,
    source_dir: str,
    destination: str,
    target_type: str = "ssh",
    ssh_port: int = 22,
    ssh_key: Optional[str] = None,
    keep_local_archive: bool = False,
    runner: Optional[Callable[[list[str]], subprocess.CompletedProcess[str]]] = None,
) -> BackupReport:
    """Execute the backup operation and return a structured BackupReport."""
    started = time.perf_counter()
    timestamp = datetime.now(timezone.utc).isoformat()
    src_path = Path(source_dir)

    if not src_path.exists():
        return BackupReport(
            timestamp=timestamp,
            source_dir=source_dir,
            destination=destination,
            target_type=target_type,
            status="FAILURE",
            files_backed_up=0,
            archive_size_bytes=0,
            archive_sha256=None,
            duration_seconds=round(time.perf_counter() - started, 3),
            message=f"Source directory does not exist: '{source_dir}'",
        )
    if not src_path.is_dir():
        return BackupReport(
            timestamp=timestamp,
            source_dir=source_dir,
            destination=destination,
            target_type=target_type,
            status="FAILURE",
            files_backed_up=0,
            archive_size_bytes=0,
            archive_sha256=None,
            duration_seconds=round(time.perf_counter() - started, 3),
            message=f"Source path is not a directory: '{source_dir}'",
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive_name = f"{src_path.name}_backup_{stamp}.tar.gz"
    exec_runner = runner or (
        lambda cmd: subprocess.run(cmd, capture_output=True, text=True, check=False)
    )

    tmp_ctx = tempfile.TemporaryDirectory(prefix="accuknox_backup_")
    try:
        tmp_dir = Path(tmp_ctx.name)
        archive_path = tmp_dir / archive_name
        file_count, size_bytes, checksum = create_backup_archive(src_path, archive_path)

        if target_type == "local":
            dest_dir = Path(destination)
            dest_dir.mkdir(parents=True, exist_ok=True)
            final_dest = dest_dir / archive_name
            shutil.copy2(archive_path, final_dest)
            message = f"Backup archive copied to '{final_dest}' ({file_count} files, {size_bytes} bytes)."
            status = "SUCCESS"
        else:
            cmd = build_remote_command(
                target_type=target_type,
                archive_path=archive_path,
                destination=destination,
                ssh_port=ssh_port,
                ssh_key=ssh_key,
            )
            result = exec_runner(cmd)
            if result.returncode != 0:
                stderr = (result.stderr or result.stdout or "").strip()
                return BackupReport(
                    timestamp=timestamp,
                    source_dir=source_dir,
                    destination=destination,
                    target_type=target_type,
                    status="FAILURE",
                    files_backed_up=file_count,
                    archive_size_bytes=size_bytes,
                    archive_sha256=checksum,
                    duration_seconds=round(time.perf_counter() - started, 3),
                    message=(
                        f"Remote transfer command '{cmd[0]}' failed with exit code "
                        f"{result.returncode}: {stderr or 'no stderr output'}"
                    ),
                )
            message = (
                f"Backup archive '{archive_name}' uploaded via {target_type} to '{destination}' "
                f"({file_count} files, {size_bytes} bytes)."
            )
            status = "SUCCESS"

        if keep_local_archive and target_type != "local":
            saved_path = Path.cwd() / archive_name
            shutil.copy2(archive_path, saved_path)

        return BackupReport(
            timestamp=timestamp,
            source_dir=source_dir,
            destination=destination,
            target_type=target_type,
            status=status,
            files_backed_up=file_count,
            archive_size_bytes=size_bytes,
            archive_sha256=checksum,
            duration_seconds=round(time.perf_counter() - started, 3),
            message=message,
        )
    except Exception as exc:  # noqa: BLE001 - capture OS/permission/transfer errors in report
        return BackupReport(
            timestamp=timestamp,
            source_dir=source_dir,
            destination=destination,
            target_type=target_type,
            status="FAILURE",
            files_backed_up=0,
            archive_size_bytes=0,
            archive_sha256=None,
            duration_seconds=round(time.perf_counter() - started, 3),
            message=f"Backup failed ({type(exc).__name__}): {exc}",
        )
    finally:
        tmp_ctx.cleanup()


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Automate directory backup to a remote server (SSH/rsync), S3, or local archive."
    )
    parser.add_argument("source_dir", help="Directory to back up.")
    parser.add_argument(
        "destination",
        help="Target destination (e.g., user@host:/backups, s3://bucket/prefix, or local path).",
    )
    parser.add_argument(
        "--target-type",
        choices=["ssh", "rsync", "s3", "local"],
        default="ssh",
        help="Destination transfer backend (default: ssh).",
    )
    parser.add_argument(
        "--ssh-port",
        type=int,
        default=22,
        help="SSH port for ssh/rsync targets (default: 22).",
    )
    parser.add_argument(
        "--ssh-key",
        default=None,
        help="Path to SSH private key for ssh/rsync targets.",
    )
    parser.add_argument(
        "--keep-local-archive",
        action="store_true",
        help="Retain a copy of the generated .tar.gz archive in the current directory.",
    )
    parser.add_argument(
        "--report-file",
        default="backup_report.log",
        help="Path to write backup status report (default: backup_report.log).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print backup report as JSON.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entrypoint for Automated Backup Solution."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        logger = configure_logger(args.report_file)
    except OSError as exc:
        print(f"ERROR: Cannot initialize report file '{args.report_file}': {exc}", file=sys.stderr)
        return 2

    try:
        report = run_backup(
            source_dir=args.source_dir,
            destination=args.destination,
            target_type=args.target_type,
            ssh_port=args.ssh_port,
            ssh_key=args.ssh_key,
            keep_local_archive=args.keep_local_archive,
        )

        if args.json:
            print(json.dumps(asdict(report), indent=2))
        else:
            level_fn = logger.info if report.status == "SUCCESS" else logger.error
            level_fn(
                "Backup %s | Source: %s | Destination: %s (%s) | Files: %d | Size: %d bytes | "
                "SHA256: %s | Duration: %.3fs | Detail: %s",
                report.status,
                report.source_dir,
                report.destination,
                report.target_type,
                report.files_backed_up,
                report.archive_size_bytes,
                report.archive_sha256 or "N/A",
                report.duration_seconds,
                report.message,
            )

        return 0 if report.status == "SUCCESS" else 1
    finally:
        _close_logger_handlers(logger)


if __name__ == "__main__":
    sys.exit(main())
