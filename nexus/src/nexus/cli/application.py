"""Argument parsing and dispatch.

Exit codes: 0 ok, 1 failure, 2 usage, 3 configuration, 4 finished with unreadable items,
130 interrupted.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from collections.abc import Sequence

from nexus import __version__
from nexus.cli import (
    automation,
    backup,
    duplicates,
    integrity,
    reporting,
    restore,
    scanning,
)
from nexus.core.configuration import Configuration, load_configuration
from nexus.core.exceptions import NexusError
from nexus.core.logging_setup import configure_logging


def system_info(config: Configuration, as_json: bool) -> None:
    info = {
        "nexus": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "home": str(config.home),
    }
    if as_json:
        print(json.dumps(info, indent=2))
    else:
        for key, value in info.items():
            print(f"{key:<9}{value}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nexus", description="Local file intelligence.")
    parser.add_argument("--version", action="version", version=f"nexus {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    info = commands.add_parser("system-info", help="show environment details")
    info.add_argument("--json", action="store_true", help="output JSON")
    for name, text in (("scan", "list and count files"), ("analyze", "storage report")):
        sub = commands.add_parser(name, help=text)
        sub.add_argument("directory")
        sub.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
        sub.add_argument("--export", metavar="FILE", help="new .json or .csv inventory")
        sub.add_argument("--json", action="store_true", help="print summary as JSON")
    hasher = commands.add_parser("hash", help="SHA-256 of a file")
    hasher.add_argument("file")
    hasher.add_argument("--force", action="store_true", help="ignore the cache")
    group = commands.add_parser("integrity", help="snapshots and change detection")
    actions = group.add_subparsers(dest="action", required=True)
    create = actions.add_parser("create", help="take a snapshot")
    create.add_argument("directory")
    create.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
    actions.add_parser("list", help="list snapshots")
    compare = actions.add_parser("compare", help="compare two snapshots")
    compare.add_argument("first", type=int)
    compare.add_argument("second", type=int)
    compare.add_argument("--json", action="store_true")
    dup = commands.add_parser("duplicates", help="find identical files")
    dup_actions = dup.add_subparsers(dest="action", required=True)
    find = dup_actions.add_parser("scan", help="report duplicates; deletes nothing")
    find.add_argument("directory")
    find.add_argument("--under", metavar="DIR", help="only groups with a file in DIR")
    find.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
    find.add_argument("--export", metavar="FILE", help="new .json or .csv report")
    find.add_argument("--json", action="store_true")
    group = commands.add_parser("backup", help="create and verify backups")
    actions = group.add_subparsers(dest="action", required=True)
    make = actions.add_parser("create", help="back up a directory")
    make.add_argument("source")
    make.add_argument("--to", required=True, help="existing destination directory")
    make.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
    actions.add_parser("list", help="list backups")
    check = actions.add_parser("verify", help="re-read and check a backup")
    check.add_argument("id", type=int)
    show = actions.add_parser("show", help="list files in a backup")
    show.add_argument("id", type=int)
    back = commands.add_parser("restore", help="restore files from a backup")
    back.add_argument("id", type=int)
    back.add_argument("--to", required=True, help="existing destination directory")
    back.add_argument("--file", action="append", default=[], metavar="PATH")
    back.add_argument("--dry-run", action="store_true", help="only show the plan")
    back.add_argument("--overwrite", action="store_true", help="replace conflicts")
    back.add_argument("--yes", action="store_true", help="skip the confirmation")
    watch = commands.add_parser("monitor", help="watch a directory")
    actions = watch.add_subparsers(dest="action", required=True)
    start = actions.add_parser("start", help="poll until Ctrl+C")
    start.add_argument("directory")
    start.add_argument("--interval", type=int, default=30, help="seconds")
    start.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
    start.add_argument("--once", action="store_true", help="poll once and exit")
    for name in ("pause", "resume", "events"):
        actions.add_parser(name)
    jobs = commands.add_parser("jobs", help="scheduled operations")
    actions = jobs.add_subparsers(dest="action", required=True)
    new = actions.add_parser("add", help="define a job")
    new.add_argument("kind", choices=("report", "integrity", "backup", "verify"))
    new.add_argument("target", help="directory, or backup id for verify")
    new.add_argument("--every", type=int, required=True, help="minutes")
    new.add_argument("--to", help="backup destination")
    actions.add_parser("list")
    actions.add_parser("history")
    for name in ("run", "enable", "disable"):
        actions.add_parser(name).add_argument("id", type=int)
    loop = actions.add_parser("start", help="run due jobs until Ctrl+C")
    loop.add_argument("--once", action="store_true")
    report = commands.add_parser("report", help="generate a report")
    report.add_argument(
        "type",
        choices=(
            "inventory storage duplicates integrity verify backups restores monitoring"
        ).split(),
    )
    report.add_argument("targets", nargs="*", help="directory or id(s)")
    report.add_argument("--format", choices=("text", "json", "csv"), default="text")
    report.add_argument("--output", metavar="FILE", help="new file; never overwrites")
    database = commands.add_parser("db", help="check or copy the NEXUS database")
    actions = database.add_subparsers(dest="action", required=True)
    actions.add_parser("check")
    actions.add_parser("backup").add_argument("file")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    try:
        config = load_configuration()
        logger = configure_logging(config)
        logger.info("command=%s", args.command)
        if args.command in ("report", "db"):
            return reporting.run(args, config)
        if args.command in ("monitor", "jobs"):
            return automation.run(args, config)
        if args.command == "restore":
            return restore.run(args, config)
        if args.command == "backup":
            return backup.run(args, config)
        if args.command == "duplicates":
            return duplicates.run(args, config)
        if args.command in ("hash", "integrity"):
            return integrity.run(args, config)
        if args.command != "system-info":
            return scanning.run(args)
        system_info(config, args.json)
    except NexusError as error:
        print(scanning.printable(f"nexus: error: {error}"), file=sys.stderr)
        return error.exit_code
    except KeyboardInterrupt:
        print("nexus: interrupted", file=sys.stderr)
        return 130
    return 0
