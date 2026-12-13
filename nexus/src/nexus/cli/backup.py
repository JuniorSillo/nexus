"""The backup command."""

from __future__ import annotations

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from nexus.cli.scanning import printable
from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError
from nexus.engines import backup
from nexus.storage.database import connect


def run(args: argparse.Namespace, config: Configuration) -> int:
    try:
        with closing(connect(config.home / "nexus.db")) as db:
            if args.action == "list":
                for number, when, status, source, folder in db.execute(
                    "SELECT id, created_at, status, source, folder FROM backups"
                ):
                    print(f"{number}  {when}  {status}  {printable(os.fsdecode(source))}")
                    print(f"    {printable(os.fsdecode(folder))}")
                return 0
            if args.action == "create":
                number, manifest = backup.create(
                    db,
                    Path(args.source).expanduser().resolve(),
                    Path(args.to).expanduser().resolve(),
                    args.exclude,
                    config.home.resolve(),
                )
                for name, why in manifest["failures"]:
                    print(printable(f"FAILED {name}: {why}"))
                print(
                    f"Backup {number} {manifest['status']}: "
                    f"{len(manifest['files'])} files ({manifest['linked']} unchanged), "
                    f"{len(manifest['failures'])} failed, "
                    f"{len(manifest['skipped'])} links/special skipped"
                )
                return 0 if manifest["status"] == "complete" else 4
            if args.action == "show":
                for record in backup.load_manifest(db, args.id)[1]["files"]:
                    print(f"{record['size']:>12}  {printable(record['path'])}")
                return 0
            result = backup.verify(db, args.id)
    except (OSError, sqlite3.Error) as error:
        raise NexusError(str(error)) from error
    for name in result["missing_or_corrupt"]:
        print(printable(f"BAD {name}"))
    good = result["status"] == "complete" and not result["missing_or_corrupt"]
    print(
        f"{'OK' if good else 'PROBLEMS'}: status {result['status']}, "
        f"{result['checked']} checked, {len(result['missing_or_corrupt'])} bad"
    )
    return 0 if good else 4
