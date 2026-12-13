"""Connection handling and versioned migrations. Paths are stored as bytes."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from nexus.core.exceptions import NexusError

MIGRATIONS = (
    """
    CREATE TABLE snapshots(
        id INTEGER PRIMARY KEY, root BLOB NOT NULL, exclude TEXT NOT NULL,
        created_at TEXT NOT NULL);
    CREATE TABLE snapshot_files(
        snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
        path BLOB NOT NULL, is_dir INTEGER NOT NULL, size INTEGER, mtime_ns INTEGER,
        sha256 TEXT, error TEXT, PRIMARY KEY(snapshot_id, path));
    CREATE TABLE hash_cache(
        path BLOB PRIMARY KEY, signature TEXT NOT NULL, sha256 TEXT NOT NULL,
        hashed_at TEXT NOT NULL);
    """,
    """
    CREATE TABLE backups(
        id INTEGER PRIMARY KEY, source BLOB NOT NULL, folder BLOB NOT NULL,
        created_at TEXT NOT NULL, status TEXT NOT NULL, manifest_sha256 TEXT);
    """,
    """
    CREATE TABLE restores(
        id INTEGER PRIMARY KEY, backup_id INTEGER NOT NULL REFERENCES backups(id),
        target BLOB NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL,
        restored INTEGER, failed INTEGER);
    """,
    """
    CREATE TABLE monitors(root BLOB PRIMARY KEY);
    CREATE TABLE monitor_state(root BLOB, path BLOB, signature TEXT,
        PRIMARY KEY(root, path));
    CREATE TABLE monitor_events(
        id INTEGER PRIMARY KEY, root BLOB, at TEXT, change TEXT, path BLOB);
    CREATE TABLE jobs(
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, target TEXT NOT NULL,
        destination TEXT, minutes INTEGER NOT NULL, next_run REAL NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE job_runs(
        id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES jobs(id),
        started_at TEXT, finished_at TEXT, status TEXT, detail TEXT);
    """,
)


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise NexusError("Database was created by a newer NEXUS version")
        for number, script in enumerate(MIGRATIONS[version:], version + 1):
            db.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")
    except BaseException:
        db.close()
        raise
    return db
