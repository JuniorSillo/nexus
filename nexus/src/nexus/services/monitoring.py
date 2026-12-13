"""Polling monitor. State is saved, so changes made while stopped are reported."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from nexus.engines.discovery import scan


def poll(
    db: sqlite3.Connection, root: Path, skip: Path, exclude: Sequence[str] = ()
) -> list[tuple[str, str]]:
    """Return (change, path) since the last poll. The first poll is the baseline."""
    key = os.fsencode(root)
    known = db.execute("SELECT 1 FROM monitors WHERE root = ?", (key,)).fetchone()
    old = {
        os.fsdecode(path): signature
        for path, signature in db.execute(
            "SELECT path, signature FROM monitor_state WHERE root = ?", (key,)
        )
    }
    new: dict[str, str] = {}
    blocked: list[Path] = []
    for entry in scan(root, exclude):  # raises if the root has gone away
        if entry.path == skip or skip in entry.path.parents:
            continue
        if entry.kind == "error":
            blocked.append(entry.path)
        elif entry.kind == "file" and entry.info:
            name = entry.path.relative_to(root).as_posix()
            new[name] = f"{entry.info.st_size}:{entry.info.st_mtime_ns}"
    for name, value in old.items():  # unreadable is not the same as removed
        if any(b == root / name or b in (root / name).parents for b in blocked):
            new.setdefault(name, value)
    changes: list[tuple[str, str]] = []
    if known:
        changes += [("added", p) for p in sorted(new.keys() - old.keys())]
        changes += [("removed", p) for p in sorted(old.keys() - new.keys())]
        changes += [
            ("modified", p) for p in sorted(new.keys() & old.keys()) if new[p] != old[p]
        ]
    now = datetime.now(timezone.utc).isoformat()
    with db:
        db.execute("INSERT OR IGNORE INTO monitors VALUES (?)", (key,))
        db.execute("DELETE FROM monitor_state WHERE root = ?", (key,))  # own cache
        db.executemany(
            "INSERT INTO monitor_state VALUES (?,?,?)",
            [(key, os.fsencode(p), s) for p, s in new.items()],
        )
        db.executemany(
            "INSERT INTO monitor_events(root, at, change, path) VALUES (?,?,?,?)",
            [(key, now, change, os.fsencode(p)) for change, p in changes],
        )
    return changes
