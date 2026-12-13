# API reference (internal; may change before 1.0)
- discovery.scan(root, exclude, cancelled) -> iterator of Entry
- metadata.describe(entry) -> FileRecord
- analytics.Summary(root).add(record); .as_dict()
- hashing.sha256_file(path, cancelled) -> (digest, stat)
- hashing.cached_sha256(db, path, force) -> (digest, from_cache)
- integrity.create(db, root, exclude, skip, progress) -> (id, unreadable)
- integrity.listing(db); integrity.compare(db, a, b) -> dict
- duplicates.find(root, exclude, skip) -> Report
- backup.create(db, source, destination, exclude, home) -> (id, manifest)
- backup.verify(db, id) -> dict; backup.load_manifest(db, id)
- recovery.plan(db, id, target, selection) -> Plan
- recovery.execute(db, plan, overwrite) -> (restored, failures)
- monitoring.poll(db, root, skip, exclude) -> changes
- scheduler.add / run_job / due
- reporting.build(db, name, targets, home) -> (details, rows)
- storage.database.connect(path) -> sqlite3.Connection
Errors derive from core.exceptions.NexusError, which carries the exit code.
