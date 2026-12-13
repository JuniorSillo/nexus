"""Snapshots and comparison. Snapshots always read content; the cache is not used."""

from __future__ import annotations

import json
import os
import sqlite3
from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nexus.core.exceptions import NexusError
from nexus.engines.discovery import scan
from nexus.engines.hashing import sha256_file

Row = tuple[int, "int | None", "str | None", "str | None"]  # is_dir, size, sha, error


def create(
    db: sqlite3.Connection,
    root: Path,
    exclude: Sequence[str],
    skip: Path,
    progress: Callable[[int], None] = lambda _: None,
) -> tuple[int, int]:
    """Store a snapshot in one transaction. Returns (id, unreadable count)."""
    unreadable = count = 0
    with db:
        cursor = db.execute(
            "INSERT INTO snapshots(root, exclude, created_at) VALUES (?, ?, ?)",
            (
                os.fsencode(root),
                json.dumps(sorted(exclude)),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        number = cursor.lastrowid
        assert number is not None
        for entry in scan(root, exclude):
            if entry.path == skip or skip in entry.path.parents:
                continue  # NEXUS's own database and log
            if entry.kind not in ("file", "error"):
                continue
            size = mtime = digest = None
            error = entry.error or None
            is_dir = entry.kind == "error" and entry.path.is_dir()
            if entry.kind == "file":
                try:
                    digest, info = sha256_file(entry.path)
                    size, mtime = info.st_size, info.st_mtime_ns
                except OSError as problem:
                    error = str(problem)
            unreadable += error is not None
            count += 1
            progress(count)
            relative = os.fsencode(entry.path.relative_to(root).as_posix())
            db.execute(
                "INSERT OR REPLACE INTO snapshot_files VALUES (?,?,?,?,?,?,?)",
                (number, relative, is_dir, size, mtime, digest, error),
            )
    return number, unreadable


def listing(db: sqlite3.Connection) -> list[tuple[int, str, str, int]]:
    rows = db.execute(
        "SELECT s.id, s.created_at, s.root, COUNT(f.path) FROM snapshots s "
        "LEFT JOIN snapshot_files f ON f.snapshot_id = s.id GROUP BY s.id"
    )
    return [(i, when, os.fsdecode(root), n) for i, when, root, n in rows]


def _load(db: sqlite3.Connection, number: int) -> tuple[bytes, str, dict[str, Row]]:
    head = db.execute(
        "SELECT root, exclude FROM snapshots WHERE id = ?", (number,)
    ).fetchone()
    if head is None:
        raise NexusError(f"No snapshot with id {number}")
    rows = db.execute(
        "SELECT path, is_dir, size, sha256, error FROM snapshot_files "
        "WHERE snapshot_id = ?",
        (number,),
    )
    return head[0], head[1], {os.fsdecode(p): (d, s, h, e) for p, d, s, h, e in rows}


def compare(db: sqlite3.Connection, first: int, second: int) -> dict[str, Any]:
    root_a, rules_a, old = _load(db, first)
    root_b, rules_b, new = _load(db, second)
    if (root_a, rules_a) != (root_b, rules_b):
        raise NexusError("Snapshots cover different directories or exclusions")
    blocked = {p for s in (old, new) for p, r in s.items() if r[0] and r[3]}

    def hidden(path: str) -> bool:
        return any(b == "." or path == b or path.startswith(b + "/") for b in blocked)

    result: dict[str, Any] = {
        "added": [],
        "removed": [],
        "modified": [],
        "unchanged": [],
        "potentially_moved": [],
        "inaccessible": sorted(blocked),
    }
    for path in sorted(old.keys() | new.keys()):
        a, b = old.get(path), new.get(path)
        if (a and a[3]) or (b and b[3]) or hidden(path):
            if path not in blocked:
                result["inaccessible"].append(path)
        elif a is None:
            result["added"].append(path)
        elif b is None:
            result["removed"].append(path)
        else:
            result["unchanged" if a[2] == b[2] else "modified"].append(path)

    # Report a move only for an unambiguous one-to-one, non-empty content match.
    matches: defaultdict[str, tuple[list[str], list[str]]] = defaultdict(lambda: ([], []))
    for side, (key, snapshot) in enumerate((("removed", old), ("added", new))):
        for path in result[key]:
            row = snapshot[path]
            if row[1]:
                matches[str(row[2])][side].append(path)
    for gone, came in matches.values():
        if len(gone) == len(came) == 1:
            result["removed"].remove(gone[0])
            result["added"].remove(came[0])
            result["potentially_moved"].append([gone[0], came[0]])
    return result
