"""Streaming, read-only directory traversal. Symlinks are never followed."""

from __future__ import annotations

import os
import stat
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

from nexus.core.exceptions import NexusError

HIDDEN = 0x2  # Windows attribute
REPARSE = 0x400  # Windows junctions and links


@dataclass(frozen=True)
class Entry:
    path: Path
    kind: str  # file, directory, symlink, other, error
    hidden: bool = False
    info: os.stat_result | None = None
    error: str = ""


def scan(
    root: Path,
    exclude: Sequence[str] = (),
    cancelled: Callable[[], bool] = lambda: False,
) -> Iterator[Entry]:
    """Yield entries below root. Patterns match a name or a root-relative path."""
    if not root.is_dir():
        raise NexusError(f"Not a directory: {root}")
    pending = [root]
    while pending and not cancelled():
        directory = pending.pop()
        try:
            with os.scandir(directory) as children:
                for child in children:
                    if cancelled():
                        return
                    path = Path(child.path)
                    relative = path.relative_to(root).as_posix()
                    if any(
                        fnmatch(child.name, p) or fnmatch(relative, p) for p in exclude
                    ):
                        continue
                    try:
                        info = child.stat(follow_symlinks=False)
                    except OSError as error:
                        yield Entry(path, "error", error=str(error))
                        continue
                    attributes = getattr(info, "st_file_attributes", 0)
                    hidden = child.name.startswith(".") or bool(attributes & HIDDEN)
                    if (
                        stat.S_ISLNK(info.st_mode)
                        or attributes & REPARSE
                        and (stat.S_ISDIR(info.st_mode))
                    ):
                        kind = "symlink"
                    elif stat.S_ISDIR(info.st_mode):
                        kind = "directory"
                        pending.append(path)
                    elif stat.S_ISREG(info.st_mode):
                        kind = "file"
                    else:
                        kind = "other"
                    yield Entry(path, kind, hidden, info)
        except OSError as error:
            yield Entry(directory, "error", error=str(error))
