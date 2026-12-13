"""Backups: each is a new folder with a full tree under data/ and a manifest.

Files unchanged since the previous backup are hard-linked (after re-verifying the
old copy) where the drive supports it. Sources are only ever read.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from nexus.core.exceptions import NexusError
from nexus.engines.discovery import scan
from nexus.engines.hashing import CHUNK, sha256_file, signature


def _inside(child: Path, parent: Path) -> bool:
    # samefile also catches different spellings on case-insensitive drives.
    return any(os.path.samefile(p, parent) for p in (child, *child.parents))


def copy_verified(
    source: Path, target: Path, expected: str | None = None, replace: bool = False
) -> tuple[str, os.stat_result]:
    """Copy through a temporary file, re-read it, then give it its final name."""
    flags = os.O_RDONLY
    for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY"):
        flags |= getattr(os, name, 0)
    handle, temporary = tempfile.mkstemp(prefix=".nexus-tmp-", dir=target.parent)
    try:
        digest = hashlib.sha256()
        with os.fdopen(handle, "wb") as out, os.fdopen(os.open(source, flags), "rb") as f:
            before = os.fstat(f.fileno())
            while chunk := f.read(CHUNK):
                digest.update(chunk)
                out.write(chunk)
            if signature(before) != signature(os.fstat(f.fileno())):
                raise OSError("Source changed while being copied")
            out.flush()
            os.fsync(out.fileno())
        if sha256_file(Path(temporary))[0] != digest.hexdigest():
            raise OSError("Copy failed verification")
        if expected and digest.hexdigest() != expected:
            raise OSError("Backup copy is corrupt; not restored")
        os.utime(temporary, ns=(before.st_atime_ns, before.st_mtime_ns))
        if replace:
            os.chmod(temporary, target.stat().st_mode & 0o777)
            os.replace(temporary, target)
        else:
            try:
                os.link(temporary, target)  # fails if the name exists
            except FileExistsError:
                raise
            except OSError:  # drive without hard links
                if os.path.lexists(target):
                    raise FileExistsError(f"Already exists: {target}") from None
                os.rename(temporary, target)
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)  # our own temporary file
    return digest.hexdigest(), before


def _previous(db: sqlite3.Connection, source: Path, destination: Path) -> dict[str, Any]:
    rows = db.execute(
        "SELECT id, folder FROM backups WHERE source = ? AND status != 'running' "
        "ORDER BY id DESC",
        (os.fsencode(source),),
    ).fetchall()
    for number, folder in rows:
        old = Path(os.fsdecode(folder))
        if old.parent == destination and old.is_dir():
            try:
                files = load_manifest(db, number)[1]["files"]
            except NexusError:
                continue
            return {f["path"]: (old / "data" / f["path"], f) for f in files}
    return {}


def create(
    db: sqlite3.Connection,
    source: Path,
    destination: Path,
    exclude: Sequence[str],
    home: Path,
) -> tuple[int, dict[str, Any]]:
    if not source.is_dir() or not destination.is_dir():
        raise NexusError("Source and destination must be existing directories")
    if _inside(destination, source) or _inside(source, destination):
        raise NexusError("Source and destination must not contain each other")
    previous = _previous(db, source, destination)
    now = datetime.now(timezone.utc)
    folder = Path(
        tempfile.mkdtemp(prefix=f"nexus-{now:%Y%m%dT%H%M%SZ}-", dir=destination)
    )
    (folder / "data").mkdir()
    with db:
        number = db.execute(
            "INSERT INTO backups(source, folder, created_at, status) VALUES (?,?,?,?)",
            (os.fsencode(source), os.fsencode(folder), now.isoformat(), "running"),
        ).lastrowid
    assert number is not None
    manifest: dict[str, Any] = {
        "version": 1,
        "source": str(source),
        "created": now.isoformat(),
        "status": "interrupted",
        "directories": [],
        "files": [],
        "failures": [],
        "skipped": [],
        "linked": 0,
    }
    try:
        for entry in scan(source, exclude):
            if entry.path == home or home in entry.path.parents:
                continue
            relative = entry.path.relative_to(source).as_posix()
            target = folder / "data" / relative
            try:
                if entry.kind == "error":
                    manifest["failures"].append([relative, entry.error])
                elif entry.kind == "directory":
                    target.mkdir(parents=True, exist_ok=True)
                    manifest["directories"].append(relative)
                elif entry.kind == "file":
                    linked = False
                    if relative in previous:
                        old, record = previous[relative]
                        try:
                            digest, info = sha256_file(entry.path)
                            if digest == record["sha256"] == sha256_file(old)[0]:
                                os.link(old, target)
                                linked = True
                        except OSError:
                            pass  # fall back to a fresh copy, which reports errors
                    if not linked:
                        digest, info = copy_verified(entry.path, target)
                    manifest["linked"] += linked
                    manifest["files"].append(
                        {
                            "path": relative,
                            "size": info.st_size,
                            "sha256": digest,
                            "mtime_ns": info.st_mtime_ns,
                        }
                    )
                else:
                    manifest["skipped"].append(relative)
            except OSError as error:
                manifest["failures"].append([relative, str(error)])
        manifest["status"] = "partial" if manifest["failures"] else "complete"
    finally:
        # Runs on Ctrl+C too, so an interrupted backup is recorded as such.
        _finish(db, number, folder, manifest)
    return number, manifest


def _finish(
    db: sqlite3.Connection, number: int, folder: Path, manifest: dict[str, Any]
) -> None:
    text = json.dumps(manifest).encode("ascii")
    temporary = folder / ".manifest.tmp"
    temporary.write_bytes(text)
    os.replace(temporary, folder / "manifest.json")
    with db:
        db.execute(
            "UPDATE backups SET status = ?, manifest_sha256 = ? WHERE id = ?",
            (manifest["status"], hashlib.sha256(text).hexdigest(), number),
        )


def _safe_relative(name: object) -> bool:
    if not isinstance(name, str) or not name or "\0" in name:
        return False
    path = PurePosixPath(name)
    if os.name == "nt" and ("\\" in name or ":" in name):
        return False
    return not path.is_absolute() and ".." not in path.parts and path.as_posix() == name


def load_manifest(db: sqlite3.Connection, number: int) -> tuple[Path, dict[str, Any]]:
    """Load a manifest, treating it as untrusted input."""
    row = db.execute(
        "SELECT folder, manifest_sha256 FROM backups WHERE id = ?", (number,)
    ).fetchone()
    if row is None:
        raise NexusError(f"No backup with id {number}")
    folder = Path(os.fsdecode(row[0]))
    try:
        text = (folder / "manifest.json").read_bytes()
        if hashlib.sha256(text).hexdigest() != row[1]:
            raise NexusError("Manifest is damaged or was altered")
        data = json.loads(text)
        names = [f["path"] for f in data["files"]] + data["directories"]
        if not all(map(_safe_relative, names)):
            raise NexusError("Manifest contains an unsafe path")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise NexusError(f"Cannot read manifest of backup {number}: {error}") from error
    return folder, data


def verify(db: sqlite3.Connection, number: int) -> dict[str, Any]:
    folder, manifest = load_manifest(db, number)
    root = (folder / "data").resolve()
    bad: list[str] = []
    for record in manifest["files"]:
        path = root / record["path"]
        try:
            if path.resolve() != path:  # a link was planted inside the backup
                raise OSError("link in backup")
            if sha256_file(path)[0] != record["sha256"]:
                bad.append(record["path"])
        except OSError:
            bad.append(record["path"])
    return {
        "status": manifest["status"],
        "checked": len(manifest["files"]),
        "missing_or_corrupt": bad,
        "not_backed_up": manifest["failures"],
    }
