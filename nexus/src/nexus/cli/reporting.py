"""The report and db commands."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nexus.cli.scanning import _safe, printable
from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError
from nexus.services import reporting
from nexus.storage.database import connect


def render(
    name: str, details: dict[str, Any], rows: list[dict[str, Any]], kind: str
) -> str:
    head = {
        "report": name,
        "generated": datetime.now(timezone.utc).isoformat(),
        **details,
    }
    if kind == "json":
        return json.dumps({**head, "rows": rows}, indent=2) + "\n"
    if kind == "csv":
        out = io.StringIO()
        extra = {"report": name, "generated": head["generated"]}
        writer = csv.DictWriter(out, [*extra, *(rows[0] if rows else {})])
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _safe(v) for k, v in {**extra, **row}.items()})
        return out.getvalue()
    lines = [f"{k}: {v}" for k, v in head.items()]
    lines += ["  ".join(str(v) for v in row.values()) for row in rows]
    lines.append(f"{len(rows)} rows")
    return "".join(printable(line) + "\n" for line in lines)


def run(args: argparse.Namespace, config: Configuration) -> int:
    home = config.home.resolve()
    try:
        with closing(connect(home / "nexus.db")) as db:
            if args.command == "db":
                if args.action == "check":
                    problems = [r[0] for r in db.execute("PRAGMA integrity_check")]
                    links = db.execute("PRAGMA foreign_key_check").fetchall()
                    ok = problems == ["ok"] and not links
                    print("Database OK" if ok else f"PROBLEMS: {problems} {links}")
                    return 0 if ok else 1
                target = Path(args.file).expanduser().resolve()
                target.open("xb").close()  # fails rather than overwrite
                with closing(sqlite3.connect(target)) as copy:
                    db.backup(copy)
                print(f"Database copied to {printable(str(target))}")
                return 0
            details, rows = reporting.build(db, args.type, args.targets, home)
        text = render(args.type, details, rows, args.format)
        if args.output:
            path = Path(args.output).expanduser()
            with path.open(
                "x", encoding="utf-8", errors="backslashreplace", newline=""
            ) as out:
                out.write(text)
        else:
            print(text, end="")
    except (OSError, sqlite3.Error) as error:
        raise NexusError(str(error)) from error
    return 4 if details.get("errors") else 0
