# NEXUS
Local-first file intelligence and data protection. **Early foundation: it can scan, analyse and detect changes,
and back up,
and restore.**

## Install (Python 3.9+)
    python3 -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"

## Use
    nexus --version
    nexus system-info [--json]
    nexus scan DIR [--exclude PATTERN] [--export inventory.csv] [--json]
    nexus analyze DIR
    nexus hash FILE [--force]
    nexus backup create SOURCE --to DEST [--exclude PATTERN]
    nexus backup list
    nexus backup verify ID
    nexus backup show ID
    nexus monitor start DIR [--interval SECONDS] | pause | resume | events
    nexus jobs add KIND TARGET --every MINUTES [--to DEST]
    nexus report TYPE [TARGETS] [--format text|json|csv] [--output FILE]
      TYPE: inventory DIR, storage DIR, duplicates DIR, integrity ID1 ID2,
            verify ID, backups, restores, monitoring
    nexus db check | backup FILE
    nexus jobs list | history | run ID | enable ID | disable ID | start
    nexus restore ID --to DIR [--file PATH] [--dry-run] [--overwrite] [--yes]

Unchanged files may be hard-linked between backups, so never edit inside a backup.
    nexus duplicates scan DIR [--under DIR] [--exclude PATTERN] [--export FILE] [--json]
    nexus integrity create DIR [--exclude PATTERN]
    nexus integrity list
    nexus integrity compare ID1 ID2 [--json]

Exit codes: 0 ok, 1 failure, 2 usage, 3 config, 4 unreadable items, 130 interrupted.

Settings: ~/.nexus/config.json, e.g. {"log_level": "DEBUG"}

## Test
    pytest --cov=nexus
    ruff check . && mypy

## Configuration
~/.nexus/config.json supports only log_level. NEXUS_HOME moves the data folder.

## Limitations
Tested on Linux only. No encryption; permissions and extended attributes are not
preserved. Exclusions are command-line only and not available to jobs. No progress
output for backup, duplicates or restore. Jobs need `nexus jobs start` running.

## Contributing
See docs/DEVELOPMENT.md.
