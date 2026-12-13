# NEXUS

Local-first file intelligence, integrity monitoring, backup and recovery for the
command line. Written in Python with no runtime dependencies. Works offline.

> **Status: early release (0.1.0).** Do not use it as your only backup.

## Features
- Scan folders and analyse storage use, with JSON and CSV export
- SHA-256 fingerprints and integrity snapshots that show what changed
- Duplicate file detection (reports only, never deletes)
- Verified backups; unchanged files are hard-linked where the drive supports it
- Restore that keeps differing files unless you ask to overwrite them
- Folder monitoring, scheduled jobs and reports

## Requirements
Python 3.9 or newer.

## Install
```bash
git clone https://github.com/YOUR-USERNAME/nexus.git
cd nexus
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install .
```

## Quick start
```bash
nexus analyze ~/Documents
nexus backup create ~/Documents --to /path/to/backup-folder   # folder must exist
nexus backup list
nexus backup verify 1
nexus restore 1 --to /path/to/empty-folder --dry-run
```

## Commands
| Command | Purpose |
|---|---|
| `scan DIR`, `analyze DIR` | Inventory and storage summary |
| `hash FILE` | SHA-256 of a file |
| `integrity create`, `list`, `compare` | Snapshots and change detection |
| `duplicates scan DIR` | Find identical files |
| `backup create`, `list`, `show`, `verify` | Backups |
| `restore ID --to DIR` | Restore files |
| `monitor start`, `pause`, `resume`, `events` | Watch a folder |
| `jobs add`, `list`, `start`, and more | Scheduled tasks |
| `report TYPE` | Text, JSON or CSV reports |
| `db check`, `db backup FILE` | Look after the NEXUS database |

Run `nexus COMMAND --help` for options.

## Exit codes
`0` success, `1` failure, `2` usage, `3` configuration, `4` finished with problems,
`130` interrupted.

## Configuration
Data lives in `~/.nexus` (override with `NEXUS_HOME`). `config.json` in that folder
supports `log_level`.

## Development
```bash
pip install -e ".[dev]"
pytest
ruff check . && mypy
```

## Testing status
29 tests passed on Linux (Python 3.9 and 3.12) and macOS (Python 3.15).
Not tested on Windows, with a full disk, unplugged drive or power cut.

## Limitations
- Backups are not encrypted.
- File permissions and extended attributes are not preserved.
- No progress display for backup, restore or duplicate search.
- Scheduled jobs run only while `nexus jobs start` is open.

## Documentation
[User guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Security](docs/SECURITY.md) · [Development](docs/DEVELOPMENT.md) ·
[API reference](docs/API_REFERENCE.md)

## Contributing
Open an issue describing the change. Add a test with every code change.

## Licence
No licence has been chosen yet, so all rights are reserved.
