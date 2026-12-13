"""The scan and analyze commands."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import IO, Any

from nexus.core.exceptions import NexusError
from nexus.engines.analytics import Summary
from nexus.engines.discovery import scan
from nexus.engines.metadata import FileRecord, describe


def _safe(value: Any) -> Any:
    """Stop spreadsheet programs treating a file name as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def printable(text: str) -> str:
    """Neutralise control characters and undecodable bytes in file names."""
    return "".join(c if c.isprintable() else repr(c)[1:-1] for c in text)


class Exporter:
    """Streams records to a new .json or .csv file. Never overwrites."""

    def __init__(self, path: Path) -> None:
        self.kind = path.suffix.lower()
        if self.kind not in (".json", ".csv"):
            raise NexusError("Export file must end in .json or .csv")
        self.path = path
        try:
            self.out: IO[str] = path.open(
                "x", encoding="utf-8", errors="backslashreplace", newline=""
            )
        except OSError as error:
            raise NexusError(f"Cannot create {path}: {error}") from error
        self.count = 0
        names = [f.name for f in fields(FileRecord)]
        self.writer = csv.DictWriter(self.out, names)
        if self.kind == ".csv":
            self.writer.writeheader()
        else:
            stamp = datetime.now(timezone.utc).isoformat()
            self.out.write(f'{{"generated": "{stamp}", "files": [')

    def add(self, record: FileRecord) -> None:
        row = asdict(record)
        if self.kind == ".csv":
            self.writer.writerow({k: _safe(v) for k, v in row.items()})
        else:
            self.out.write(("," if self.count else "") + "\n" + json.dumps(row))
        self.count += 1

    def close(self, complete: bool) -> None:
        if complete and self.kind == ".json":
            self.out.write("\n]}\n")
        self.out.close()
        if not complete:
            self.path.unlink()  # our own partial file


def run(args: argparse.Namespace) -> int:
    root = Path(args.directory).expanduser().resolve()
    if not root.is_dir():
        raise NexusError(f"Not a directory: {root}")
    summary = Summary(root)
    target = Path(args.export).expanduser().resolve() if args.export else None
    exporter = Exporter(target) if target else None
    complete = False
    try:
        for entry in scan(root, args.exclude):
            if entry.path == target:
                continue
            if entry.kind == "file":
                record = describe(entry)
                summary.add(record)
                if record.error:
                    print(
                        printable(f"warning: {record.path}: {record.error}"),
                        file=sys.stderr,
                    )
                if exporter:
                    exporter.add(record)
                if summary.files % 500 == 0 and sys.stderr.isatty():
                    print(f"\r{summary.files} files...", end="", file=sys.stderr)
            elif entry.kind == "directory":
                summary.directories += 1
            elif entry.kind == "error":
                summary.errors += 1
                print(printable(f"warning: {entry.error}"), file=sys.stderr)
            else:
                summary.skipped += 1
        complete = True
    finally:
        if exporter:
            exporter.close(complete)
    result = summary.as_dict()
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key in ("files", "directories", "bytes", "errors"):
            print(f"{key}: {result[key]}")
        if args.command == "analyze":
            for title in ("bytes_by_category", "bytes_by_extension"):
                print(f"\n{title}")
                for name, size in list(result[title].items())[:10]:
                    print(f"  {size:>14}  {printable(name)}")
            print("\nlargest_files")
            for size, path in result["largest_files"]:
                print(f"  {size:>14}  {printable(path)}")
            print("\nlargest_directories")
            for name, size in result["largest_directories"]:
                print(f"  {size:>14}  {printable(name)}")
    return 4 if summary.errors else 0
