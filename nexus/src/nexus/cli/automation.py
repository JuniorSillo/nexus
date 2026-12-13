"""The monitor and jobs commands."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any

from nexus.cli.scanning import printable
from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError
from nexus.services import monitoring, scheduler
from nexus.storage.database import connect

log = logging.getLogger("nexus.automation")


def _terminate(*_: Any) -> None:
    raise KeyboardInterrupt


def _monitor(args: argparse.Namespace, db: sqlite3.Connection, home: Path) -> int:
    root = Path(args.directory).expanduser().resolve()
    if args.interval < 1:
        raise NexusError("--interval must be at least 1 second")
    if not root.is_dir():
        raise NexusError(f"Not a directory: {root}")
    signal.signal(signal.SIGTERM, _terminate)
    while True:
        if not (home / "monitor.paused").exists():
            try:
                for change, name in monitoring.poll(db, root, home, args.exclude):
                    print(f"{change}  {printable(name)}", flush=True)
            except (NexusError, OSError, sqlite3.Error) as error:
                log.error("monitor: %s", error)
                print(f"warning: {error}", flush=True)
                if args.once:
                    return 1
        if args.once:
            return 0
        time.sleep(args.interval)


def run(args: argparse.Namespace, config: Configuration) -> int:
    home = config.home.resolve()
    try:
        if args.command == "monitor" and args.action == "pause":
            (home / "monitor.paused").touch()
            print("Monitoring paused.")
            return 0
        if args.command == "monitor" and args.action == "resume":
            (home / "monitor.paused").unlink(missing_ok=True)  # our own flag
            print("Monitoring resumed.")
            return 0
        with closing(connect(home / "nexus.db")) as db:
            if args.command == "monitor":
                if args.action == "start":
                    return _monitor(args, db, home)
                for when, change, name in db.execute(
                    "SELECT at, change, path FROM monitor_events ORDER BY id"
                ):
                    print(f"{when}  {change}  {printable(os.fsdecode(name))}")
            elif args.action == "add":
                number = scheduler.add(db, args.kind, args.target, args.to, args.every)
                print(f"Job {number} added. It runs while 'nexus jobs start' is open.")
            elif args.action == "list":
                for row in db.execute(
                    "SELECT id, kind, target, minutes, enabled FROM jobs"
                ):
                    state = "enabled" if row[4] else "disabled"
                    print(f"{row[0]}  {row[1]}  every {row[3]} min  {state}  {row[2]}")
            elif args.action == "history":
                for row in db.execute(
                    "SELECT job_id, started_at, status, detail FROM job_runs ORDER BY id"
                ):
                    print(printable(f"job {row[0]}  {row[1]}  {row[2]}  {row[3] or ''}"))
            elif args.action in ("enable", "disable"):
                with db:
                    changed = db.execute(
                        "UPDATE jobs SET enabled = ? WHERE id = ?",
                        (args.action == "enable", args.id),
                    ).rowcount
                if not changed:
                    raise NexusError(f"No job with id {args.id}")
            elif args.action == "run":
                outcome = scheduler.run_job(db, args.id, home)
                print(outcome)
                return 0 if outcome.startswith("complete") else 4
            else:  # start
                signal.signal(signal.SIGTERM, _terminate)
                while True:
                    for number in scheduler.due(db, time.time()):
                        print(f"job {number}: {scheduler.run_job(db, number, home)}")
                    if args.once:
                        return 0
                    time.sleep(5)
    except (OSError, sqlite3.Error) as error:
        raise NexusError(str(error)) from error
    return 0
