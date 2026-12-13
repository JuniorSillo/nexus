"""The duplicates command."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nexus.cli.scanning import _safe, printable
from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError
from nexus.engines.duplicates import find


def _export(path: Path, data: dict[str, Any]) -> None:
    kind = path.suffix.lower()
    if kind not in (".json", ".csv"):
        raise NexusError("Export file must end in .json or .csv")
    try:
        with path.open(
            "x", encoding="utf-8", errors="backslashreplace", newline=""
        ) as out:
            if kind == ".json":
                json.dump(data, out, indent=2)
            else:
                writer = csv.writer(out)
                writer.writerow(["generated", "group", "sha256", "size", "path"])
                for number, group in enumerate(data["groups"], 1):
                    for name in group["paths"]:
                        row = [data["generated"], number, group["sha256"]]
                        writer.writerow([*row, group["size"], _safe(name)])
    except OSError as error:
        raise NexusError(f"Cannot write {path}: {error}") from error


def run(args: argparse.Namespace, config: Configuration) -> int:
    root = Path(args.directory).expanduser().resolve()
    under = None
    if args.under:
        under = (root / Path(args.under).expanduser()).resolve()
        if under != root and root not in under.parents:
            raise NexusError("--under must be inside the scanned directory")
        if not under.is_dir():
            raise NexusError(f"Not a directory: {under}")
    report = find(root, args.exclude, config.home.resolve())
    groups = [
        g for g in report.groups if not under or any(under in p.parents for p in g.paths)
    ]
    data = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "potential_savings": sum(g.savings for g in groups),
        "groups": [
            {
                "sha256": g.sha256,
                "size": g.size,
                "savings": g.savings,
                "paths": [str(p) for p in g.paths],
            }
            for g in groups
        ],
        "errors": report.errors,
    }
    for problem in report.errors:
        print(printable(f"warning: {problem}"), file=sys.stderr)
    if args.export:
        _export(Path(args.export).expanduser(), data)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        for number, group in enumerate(groups, 1):
            print(f"\nGroup {number}: {group.size} bytes each, saves {group.savings}")
            for path in group.paths:
                print(f"  {printable(str(path))}")
        print(f"\n{len(groups)} groups; potential savings {data['potential_savings']} B")
        print("Nothing was deleted. Review each file before removing any yourself.")
    return 4 if report.errors else 0
