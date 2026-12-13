"""Duplicate detection: size, then head/tail sample, then full SHA-256.

Read-only. There is deliberately no deletion function.
"""

from __future__ import annotations

import hashlib
import os
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from nexus.engines.discovery import scan
from nexus.engines.hashing import sha256_file

SAMPLE = 64 * 1024


@dataclass(frozen=True)
class Group:
    sha256: str
    size: int
    paths: tuple[Path, ...]
    copies: int  # distinct files on disk; hard links count once
    savings: int


@dataclass
class Report:
    groups: list[Group] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _sample(path: Path, size: int) -> str:
    flags = os.O_RDONLY
    for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY"):
        flags |= getattr(os, name, 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        head = handle.read(SAMPLE)
        handle.seek(max(0, size - SAMPLE))
        return hashlib.sha256(head + handle.read(SAMPLE)).hexdigest()


def find(root: Path, exclude: Sequence[str] = (), skip: Path | None = None) -> Report:
    report = Report()
    sizes: defaultdict[int, list[Path]] = defaultdict(list)
    for entry in scan(root, exclude):
        if skip and (entry.path == skip or skip in entry.path.parents):
            continue
        if entry.kind == "error":
            report.errors.append(f"{entry.path}: {entry.error}")
        elif entry.kind == "file" and entry.info and entry.info.st_size:
            sizes[entry.info.st_size].append(entry.path)

    for size, paths in sizes.items():
        if len(paths) < 2:
            continue
        samples: defaultdict[str, list[Path]] = defaultdict(list)
        for path in paths:
            try:
                key = _sample(path, size) if size > 2 * SAMPLE else ""
                samples[key].append(path)
            except OSError as error:
                report.errors.append(f"{path}: {error}")
        for candidates in samples.values():
            if len(candidates) < 2:
                continue
            digests: defaultdict[str, list[tuple[Path, object]]] = defaultdict(list)
            for path in candidates:
                try:
                    digest, info = sha256_file(path)
                    if info.st_size != size:
                        raise OSError("File changed during the scan")
                    identity = (info.st_dev, info.st_ino) if info.st_ino else path
                    digests[digest].append((path, identity))
                except OSError as error:
                    report.errors.append(f"{path}: {error}")
            for digest, found in digests.items():
                copies = len({identity for _, identity in found})
                if copies > 1:
                    names = tuple(sorted(p for p, _ in found))
                    report.groups.append(
                        Group(digest, size, names, copies, size * (copies - 1))
                    )
    report.groups.sort(key=lambda g: (-g.savings, g.sha256))
    return report
