"""Chunked SHA-256, with an optional metadata-keyed cache.

A cache hit means "metadata looks unchanged", never "content is verified".
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import stat
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from nexus.core.exceptions import NexusError

CHUNK = 1024 * 1024


def signature(info: os.stat_result) -> str:
    return f"{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}:{info.st_ino}"


def sha256_file(
    path: Path, cancelled: Callable[[], bool] = lambda: False
) -> tuple[str, os.stat_result]:
    """Hash a regular file. Fails if it changes while being read."""
    flags = os.O_RDONLY
    for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY"):
        flags |= getattr(os, name, 0)
    digest = hashlib.sha256()
    with os.fdopen(os.open(path, flags), "rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise OSError(f"Not a regular file: {path}")
        while chunk := handle.read(CHUNK):
            if cancelled():
                raise NexusError("Hashing cancelled")
            digest.update(chunk)
        after = os.fstat(handle.fileno())
    if signature(before) != signature(after):
        raise OSError(f"File changed while being read: {path}")
    return digest.hexdigest(), after


def cached_sha256(
    db: sqlite3.Connection, path: Path, force: bool = False
) -> tuple[str, bool]:
    """Return (digest, came_from_cache)."""
    key = os.fsencode(path)
    if not force:
        row = db.execute(
            "SELECT signature, sha256 FROM hash_cache WHERE path = ?", (key,)
        ).fetchone()
        if row and row[0] == signature(path.stat()):
            return str(row[1]), True
    digest, info = sha256_file(path)
    with db:
        db.execute(
            "INSERT OR REPLACE INTO hash_cache VALUES (?, ?, ?, ?)",
            (key, signature(info), digest, datetime.now(timezone.utc).isoformat()),
        )
    return digest, False
