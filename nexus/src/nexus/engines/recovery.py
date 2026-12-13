"""Controlled restore: plan first, then copy. Never writes outside the target."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nexus.core.exceptions import NexusError
from nexus.engines.backup import copy_verified, load_manifest
from nexus.engines.hashing import sha256_file


@dataclass
class Plan:
    backup_id: int
    folder: Path
    target: Path
    status: str
    directories: list[str] = field(default_factory=list)
    new: list[dict[str, Any]] = field(default_factory=list)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    identical: list[str] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)


def _contained(root: Path, relative: str) -> bool:
    """No existing part of the path may be a link or leave the target."""
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            return False
        if current.exists() and current.resolve() != root / current.relative_to(root):
            return False
    return True


def plan(
    db: sqlite3.Connection, number: int, target: Path, selection: Sequence[str] = ()
) -> Plan:
    folder, manifest = load_manifest(db, number)
    if not target.is_dir():
        raise NexusError("The restore destination must be an existing directory")
    target = target.resolve()
    if target == folder.resolve() or folder.resolve() in target.parents:
        raise NexusError("Cannot restore into the backup itself")
    wanted = [s.rstrip("/") for s in selection]

    def selected(path: str) -> bool:
        return not wanted or any(path == w or path.startswith(w + "/") for w in wanted)

    names = [f["path"] for f in manifest["files"]] + manifest["directories"]
    for item in wanted:
        if not any(n == item or n.startswith(item + "/") for n in names):
            raise NexusError(f"Not in backup: {item}")
    result = Plan(number, folder, target, manifest["status"])
    result.directories = [d for d in manifest["directories"] if selected(d)]
    for record in manifest["files"]:
        name = record["path"]
        if not selected(name):
            continue
        destination = target / name
        if not _contained(target, name):
            result.blocked.append(name)
        elif not os.path.lexists(destination):
            result.new.append(record)
        elif not destination.is_file():
            result.blocked.append(name)
        else:
            try:
                same = sha256_file(destination)[0] == record["sha256"]
            except OSError:
                result.blocked.append(name)
                continue
            if same:
                result.identical.append(name)
            else:
                result.conflicts.append(record)
    return result


def execute(
    db: sqlite3.Connection, work: Plan, overwrite: bool = False
) -> tuple[int, list[str]]:
    """Restore the planned files. Returns (restored count, failures)."""
    with db:
        history = db.execute(
            "INSERT INTO restores(backup_id, target, created_at, status) "
            "VALUES (?,?,?,?)",
            (
                work.backup_id,
                os.fsencode(work.target),
                datetime.now(timezone.utc).isoformat(),
                "interrupted",
            ),
        ).lastrowid
    restored = 0
    failures = [f"{name}: unsafe or not a regular file" for name in work.blocked]
    status = "interrupted"
    data = (work.folder / "data").resolve()
    try:
        for name in work.directories:
            try:
                if not _contained(work.target, name):
                    raise OSError("unsafe path")
                (work.target / name).mkdir(parents=True, exist_ok=True)
            except OSError as error:
                failures.append(f"{name}: {error}")
        records = work.new + (work.conflicts if overwrite else [])
        for record in records:
            name = record["path"]
            try:
                source = data / name
                if source.resolve() != source:
                    raise OSError("link inside backup")
                if not _contained(work.target, name):
                    raise OSError("unsafe path")
                destination = work.target / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                copy_verified(
                    source,
                    destination,
                    expected=record["sha256"],
                    replace=record in work.conflicts,
                )
                restored += 1
            except OSError as error:
                failures.append(f"{name}: {error}")
        status = "partial" if failures else "complete"
    finally:
        with db:
            db.execute(
                "UPDATE restores SET status = ?, restored = ?, failed = ? WHERE id = ?",
                (status, restored, len(failures), history),
            )
    return restored, failures
