"""The restore command."""

from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from nexus.cli.scanning import printable
from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError
from nexus.engines import recovery
from nexus.storage.database import connect


def run(args: argparse.Namespace, config: Configuration) -> int:
    try:
        with closing(connect(config.home / "nexus.db")) as db:
            work = recovery.plan(
                db, args.id, Path(args.to).expanduser().resolve(), args.file
            )
            if work.status != "complete":
                print(f"warning: this backup is {work.status}; files may be missing")
            print(
                f"{len(work.new)} new, {len(work.conflicts)} conflicting, "
                f"{len(work.identical)} already identical, {len(work.blocked)} blocked"
            )
            for record in work.conflicts:
                print(printable(f"  conflict: {record['path']}"))
            if args.dry_run:
                return 0
            if args.overwrite and work.conflicts and not args.yes:
                print("Current contents of the conflicting files will be lost.")
                try:
                    answer = input("Type yes to overwrite them: ")
                except EOFError:
                    answer = ""
                if answer.strip() != "yes":
                    print("Cancelled; nothing was changed.")
                    return 1
            restored, failures = recovery.execute(db, work, args.overwrite)
    except (OSError, sqlite3.Error) as error:
        raise NexusError(str(error)) from error
    for failure in failures:
        print(printable(f"FAILED {failure}"))
    kept = 0 if args.overwrite else len(work.conflicts)
    print(f"Restored {restored}; kept {kept} existing; failed {len(failures)}")
    return 4 if failures or kept else 0
