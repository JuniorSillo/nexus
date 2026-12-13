"""The hash and integrity commands."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from nexus.cli.scanning import printable
from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError
from nexus.engines import hashing, integrity
from nexus.storage.database import connect


def _progress(count: int) -> None:
    if count % 200 == 0 and sys.stderr.isatty():
        print(f"\r{count} files...", end="", file=sys.stderr)


def run(args: argparse.Namespace, config: Configuration) -> int:
    try:
        with closing(connect(config.home / "nexus.db")) as db:
            if args.command == "hash":
                path = Path(args.file).expanduser().resolve()
                digest, cached = hashing.cached_sha256(db, path, args.force)
                note = "  (cached, not re-read; use --force)" if cached else ""
                print(f"{digest}  {printable(str(path))}{note}")
                return 0
            if args.action == "create":
                root = Path(args.directory).expanduser().resolve()
                number, unreadable = integrity.create(
                    db, root, args.exclude, config.home.resolve(), _progress
                )
                print(f"Snapshot {number} created; unreadable: {unreadable}")
                return 4 if unreadable else 0
            if args.action == "list":
                for number, when, place, count in integrity.listing(db):
                    print(f"{number}  {when}  {count} entries  {printable(place)}")
                return 0
            result = integrity.compare(db, args.first, args.second)
    except (OSError, sqlite3.Error) as error:
        raise NexusError(str(error)) from error
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name, items in result.items():
            print(f"{name}: {len(items)}")
            if name != "unchanged":
                for item in items:
                    text = " -> ".join(item) if isinstance(item, list) else item
                    print(f"  {printable(text)}")
    return 4 if result["inaccessible"] else 0
