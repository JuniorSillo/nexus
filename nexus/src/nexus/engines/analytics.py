"""Aggregation. Memory grows with directory and extension count, not file count."""

from __future__ import annotations

import heapq
from collections import Counter
from pathlib import Path
from typing import Any

from nexus.engines.metadata import FileRecord


class Summary:
    def __init__(self, root: Path, top: int = 10) -> None:
        self.root, self.top = root, top
        self.files = self.directories = self.bytes = self.errors = self.skipped = 0
        self.categories: Counter[str] = Counter()
        self.extensions: Counter[str] = Counter()
        self.folders: Counter[str] = Counter()
        self.largest: list[tuple[int, str]] = []

    def add(self, record: FileRecord) -> None:
        self.files += 1
        self.bytes += record.size
        self.errors += bool(record.error)
        self.categories[record.category] += record.size
        self.extensions[record.extension or "(none)"] += record.size
        for parent in Path(record.path).relative_to(self.root).parents:
            self.folders[parent.as_posix()] += record.size  # "." is the root
        item = (record.size, record.path)
        if len(self.largest) < self.top:
            heapq.heappush(self.largest, item)
        else:
            heapq.heappushpop(self.largest, item)

    def as_dict(self) -> dict[str, Any]:
        folders = [(k, v) for k, v in self.folders.most_common() if k != "."]
        return {
            "files": self.files,
            "directories": self.directories,
            "bytes": self.bytes,
            "errors": self.errors,
            "skipped_links_and_special": self.skipped,
            "bytes_by_category": dict(self.categories.most_common()),
            "bytes_by_extension": dict(self.extensions.most_common()),
            "largest_files": sorted(self.largest, reverse=True),
            "largest_directories": folders[: self.top],
        }
