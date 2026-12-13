"""File metadata. Content signatures take priority over extensions."""

from __future__ import annotations

import mimetypes
import os
from dataclasses import dataclass
from datetime import datetime, timezone

from nexus.engines.discovery import Entry

CATEGORIES = {
    "documents": "txt md pdf doc docx odt rtf xls xlsx ppt pptx csv pages epub",
    "images": "jpg jpeg png gif bmp tif tiff webp heic svg",
    "videos": "mp4 mov avi mkv webm m4v",
    "audio": "mp3 wav flac aac m4a ogg",
    "archives": "zip tar gz bz2 xz 7z rar",
    "executables": "exe dll so dylib app msi",
    "source code": "py js ts c h cpp java go rs rb sh html css sql",
    "databases": "db sqlite sqlite3 mdb",
}
BY_EXTENSION = {e: c for c, names in CATEGORIES.items() for e in names.split()}

SIGNATURES = (
    (b"%PDF-", "documents", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "images", "image/png"),
    (b"\xff\xd8\xff", "images", "image/jpeg"),
    (b"GIF87a", "images", "image/gif"),
    (b"GIF89a", "images", "image/gif"),
    (b"SQLite format 3\x00", "databases", "application/vnd.sqlite3"),
    (b"\x7fELF", "executables", "application/x-elf"),
    (b"\xcf\xfa\xed\xfe", "executables", "application/x-mach-binary"),
    (b"\x1f\x8b", "archives", "application/gzip"),
    (b"7z\xbc\xaf\x27\x1c", "archives", "application/x-7z-compressed"),
)


@dataclass(frozen=True)
class FileRecord:
    path: str
    name: str
    extension: str
    size: int
    category: str
    mime: str | None
    modified: str | None
    created: str | None
    discovered: str
    hidden: bool
    error: str = ""


def _iso(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    try:
        return datetime.fromtimestamp(seconds, timezone.utc).isoformat()
    except (ValueError, OverflowError, OSError):
        return None


def _header(path: str) -> bytes:
    # Guard against the file being swapped for a link or pipe after the scan.
    flags = os.O_RDONLY
    for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY"):
        flags |= getattr(os, name, 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        return handle.read(16)


def describe(entry: Entry) -> FileRecord:
    assert entry.info is not None
    extension = entry.path.suffix.lower().lstrip(".")
    category = BY_EXTENSION.get(extension, "unknown")
    mime = mimetypes.guess_type(entry.path.name)[0]
    error = ""
    try:
        head = _header(str(entry.path))
        for magic, found, found_mime in SIGNATURES:
            if head.startswith(magic):
                category, mime = found, found_mime
                break
    except OSError as problem:
        error = str(problem)
    return FileRecord(
        path=str(entry.path),
        name=entry.path.name,
        extension=extension,
        size=entry.info.st_size,
        category=category,
        mime=mime,
        modified=_iso(entry.info.st_mtime),
        created=_iso(getattr(entry.info, "st_birthtime", None)),
        discovered=datetime.now(timezone.utc).isoformat(),
        hidden=entry.hidden,
        error=error,
    )
