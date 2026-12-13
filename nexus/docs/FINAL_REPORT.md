# Final engineering report: 0.1.0
## Implemented and tested
Scan, analysis, hashing, snapshots, duplicates, backup, verify, restore, polling
monitor, scheduled jobs, reports, database check and copy.

## Results (Linux only)
29 tests pass on Python 3.12 and 3.9; 89% statement coverage (whole package,
measured on 3.12); ruff and mypy clean. Wheel builds; clean install ran
`--version` and `db check`.

## Security review (self-review, not independent)
Fixed: error messages now neutralise control characters. Open limits: SECURITY.md.

## Not verified
macOS, Windows, external/exFAT drives, disk full, power loss, sleep/wake,
very large trees, long-running monitor, real concurrent writers.

## Gaps against the specification
- No repository layer; SQL is in engines and services.
- No configurable exclusions in config; jobs take none.
- No progress output for backup, duplicates, restore.
- Hash cache is used only by `hash`.
- Creation time only where the OS provides it.
- Restore does not preserve permissions or extended attributes.
- LICENSE not chosen; package not published.

## Install
`pip install nexus_files-0.1.0-py3-none-any.whl` (inside a virtual environment).
Commands: see README.md.
