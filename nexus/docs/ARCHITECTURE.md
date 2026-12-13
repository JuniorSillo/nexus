# Architecture
Layers: cli -> services -> engines -> storage/utils. Engines never import the CLI.
- core: config, logging, errors
- engines: discovery, metadata, analytics, hashing, integrity, duplicates, backup, recovery
- services: monitoring, scheduler, reporting
- storage: SQLite, migrations via PRAGMA user_version (SQL lives in engines and
  services; there is no separate repository layer)

Data flow: discovery streams records; hashing enriches them; repositories persist
in batched transactions; reporting reads repositories.

## Database
See storage/database.py for the schema: snapshots, snapshot_files, hash_cache,
backups, restores, monitors, monitor_state, monitor_events, jobs, job_runs.
Backup file lists live in each backup's manifest.json.

## Decisions
Snapshots and duplicates always read content. Backups are complete trees with
hard links for unchanged files. Monitoring polls, for portability.

## Risks
Files changing while read; symlink swaps during restore; non-UTF-8 names;
case-insensitive filesystems (macOS default); interrupted copies; SQLite locking.
