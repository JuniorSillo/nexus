"""Every report is (details, rows) so one renderer serves all formats."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Any

from nexus.core.exceptions import NexusError
from nexus.engines import backup, duplicates, integrity
from nexus.engines.analytics import Summary
from nexus.engines.discovery import scan
from nexus.engines.metadata import describe

Report = tuple[dict[str, Any], list[dict[str, Any]]]

QUERIES = {
    "backups": "SELECT id, created_at, status, source, folder FROM backups ORDER BY id",
    "restores": "SELECT id, backup_id, created_at, status, restored, failed, target "
    "FROM restores ORDER BY id",
    "monitoring": "SELECT at, change, root, path FROM monitor_events ORDER BY id",
}
# How many targets each report takes.
TARGETS = {"inventory": 1, "storage": 1, "duplicates": 1, "integrity": 2, "verify": 1}


def history(db: sqlite3.Connection, name: str) -> Report:
    cursor = db.execute(QUERIES[name])
    columns = [c[0] for c in cursor.description]
    rows = [
        {k: os.fsdecode(v) if isinstance(v, bytes) else v for k, v in zip(columns, row)}
        for row in cursor
    ]
    return {}, rows


def build(db: sqlite3.Connection, name: str, targets: list[str], home: Path) -> Report:
    if len(targets) != TARGETS.get(name, 0):
        raise NexusError(f"'{name}' takes {TARGETS.get(name, 0)} argument(s)")
    if name in QUERIES:
        return history(db, name)
    if name in ("integrity", "verify"):
        if not all(t.isdigit() for t in targets):
            raise NexusError("IDs must be whole numbers")
        if name == "integrity":
            result = integrity.compare(db, int(targets[0]), int(targets[1]))
            rows = [
                {
                    "change": change,
                    "path": item[0] if isinstance(item, list) else item,
                    "new_path": item[1] if isinstance(item, list) else "",
                }
                for change, items in result.items()
                for item in items
            ]
            return {"snapshots": targets}, rows
        result = backup.verify(db, int(targets[0]))
        rows = [{"problem": "bad", "path": p} for p in result["missing_or_corrupt"]]
        rows += [
            {"problem": "not backed up", "path": p} for p, _ in result["not_backed_up"]
        ]
        details = {k: result[k] for k in ("status", "checked")}
        return {"backup": targets[0], **details}, rows

    root = Path(targets[0]).expanduser().resolve()
    if not root.is_dir():
        raise NexusError(f"Not a directory: {root}")
    if name == "duplicates":
        found = duplicates.find(root, skip=home)
        rows = [
            {"group": n, "sha256": g.sha256, "size": g.size, "path": str(p)}
            for n, g in enumerate(found.groups, 1)
            for p in g.paths
        ]
        savings = sum(g.savings for g in found.groups)
        return {"root": str(root), "savings": savings, "errors": found.errors}, rows
    summary = Summary(root)
    rows = []
    for entry in scan(root):
        if entry.path == home or home in entry.path.parents:
            continue
        if entry.kind == "file":
            record = describe(entry)
            summary.add(record)
            if name == "inventory":
                rows.append(asdict(record))
        elif entry.kind == "directory":
            summary.directories += 1
        elif entry.kind == "error":
            summary.errors += 1
    totals = summary.as_dict()
    details = {
        "root": str(root),
        **{k: totals[k] for k in ("files", "directories", "bytes", "errors")},
    }
    if name == "storage":
        for section in ("bytes_by_category", "bytes_by_extension"):
            rows += [
                {"section": section, "name": k, "bytes": v}
                for k, v in totals[section].items()
            ]
        rows += [
            {"section": "largest_files", "name": p, "bytes": s}
            for s, p in totals["largest_files"]
        ]
        rows += [
            {"section": "largest_directories", "name": k, "bytes": v}
            for k, v in totals["largest_directories"]
        ]
    return details, rows
