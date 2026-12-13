# Requirements
The master specification (modules A-L) is the source of truth.

Boundaries: local, offline, CLI only; no web, cloud or AI; no file deletion of user data.

## Decisions on ambiguities
- Python 3.9+, no runtime dependencies. Config is JSON (no tomllib on 3.9).
- State lives in ~/.nexus (override: NEXUS_HOME).
- Creation time is recorded only where the OS provides a true birth time.
- Rename detection: report "potentially moved" only for a unique removed/added pair
  with equal size and SHA-256.
- "Background" monitoring is a foreground process first; no OS service installation.
- Scheduled jobs run only while the NEXUS scheduler is running.
- Backups are refused if the destination is inside the source, or the reverse.
- Licence: not chosen yet (owner's decision).
