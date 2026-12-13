"""Persistent jobs. An OS file lock stops one job running twice at once."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from nexus.core.exceptions import NexusError
from nexus.engines import backup, integrity
from nexus.engines.analytics import Summary
from nexus.engines.discovery import scan
from nexus.engines.metadata import describe

KINDS = ("report", "integrity", "backup", "verify")


@contextmanager
def lock(path: Path) -> Iterator[bool]:
    """Yield True if acquired. The OS releases it if the process dies."""
    with open(path, "a+b") as handle:
        try:
            if sys.platform == "win32":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def add(
    db: sqlite3.Connection, kind: str, target: str, to: str | None, minutes: int
) -> int:
    if minutes < 1:
        raise NexusError("The interval must be at least 1 minute")
    if kind == "verify":
        if not target.isdigit():
            raise NexusError("A verify job needs a backup id")
    else:
        target = str(Path(target).expanduser().resolve())
        if not Path(target).is_dir():
            raise NexusError(f"Not a directory: {target}")
    if (kind == "backup") != bool(to):
        raise NexusError("--to is required for backup jobs and only for them")
    destination = str(Path(to).expanduser().resolve()) if to else None
    with db:
        number = db.execute(
            "INSERT INTO jobs(kind, target, destination, minutes, next_run) "
            "VALUES (?,?,?,?,0)",
            (kind, target, destination, minutes),
        ).lastrowid
    assert number is not None
    return number


def _execute(
    db: sqlite3.Connection, kind: str, target: str, to: str | None, home: Path
) -> tuple[str, str]:
    if kind == "integrity":
        number, bad = integrity.create(db, Path(target), [], home)
        return ("partial" if bad else "complete"), f"snapshot {number}"
    if kind == "backup":
        number, manifest = backup.create(db, Path(target), Path(str(to)), [], home)
        return manifest["status"], f"backup {number}"
    if kind == "verify":
        result = backup.verify(db, int(target))
        bad = len(result["missing_or_corrupt"])
        ok = not bad and result["status"] == "complete"
        return ("complete" if ok else "failed"), f"{bad} bad files"
    root = Path(target)
    summary = Summary(root)
    for entry in scan(root):
        if home == entry.path or home in entry.path.parents:
            continue
        if entry.kind == "file":
            summary.add(describe(entry))
        elif entry.kind == "directory":
            summary.directories += 1
        elif entry.kind == "error":
            summary.errors += 1
    now = datetime.now(timezone.utc)
    folder = home / "reports"
    folder.mkdir(exist_ok=True)
    path = folder / f"storage-{now:%Y%m%dT%H%M%S%fZ}.json"
    with path.open("x", encoding="utf-8") as out:
        json.dump({"generated": now.isoformat(), **summary.as_dict()}, out)
    return ("partial" if summary.errors else "complete"), str(path)


def run_job(db: sqlite3.Connection, number: int, home: Path) -> str:
    job = db.execute(
        "SELECT kind, target, destination, minutes FROM jobs WHERE id = ?", (number,)
    ).fetchone()
    if job is None:
        raise NexusError(f"No job with id {number}")
    with lock(home / f"job-{number}.lock") as acquired:
        if not acquired:
            return "already running"
        start = datetime.now(timezone.utc)
        with db:
            run = db.execute(
                "INSERT INTO job_runs(job_id, started_at, status) VALUES (?,?,?)",
                (number, start.isoformat(), "interrupted"),
            ).lastrowid
            db.execute(
                "UPDATE jobs SET next_run = ? WHERE id = ?",
                (start.timestamp() + job[3] * 60, number),
            )
        status, detail = "interrupted", ""
        try:
            status, detail = _execute(db, job[0], job[1], job[2], home)
        except (NexusError, OSError, sqlite3.Error) as error:
            status, detail = "failed", str(error)
        finally:
            with db:
                db.execute(
                    "UPDATE job_runs SET finished_at = ?, status = ?, detail = ? "
                    "WHERE id = ?",
                    (datetime.now(timezone.utc).isoformat(), status, detail, run),
                )
    return f"{status}: {os.fsdecode(detail)}"


def due(db: sqlite3.Connection, now: float) -> list[int]:
    rows = db.execute("SELECT id FROM jobs WHERE enabled AND next_run <= ?", (now,))
    return [row[0] for row in rows]
