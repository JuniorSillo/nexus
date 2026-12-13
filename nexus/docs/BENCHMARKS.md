# Benchmarks
One run of scripts/benchmark.py on 13 Dec 2026: Linux sandbox, 1 CPU, Python 3.12.
Data: 5,000 files of 4 KiB plus one 200 MiB file (about 220 MiB), no duplicates.
Caches were warm, so expect real disks, especially external ones, to be slower.

| Operation | Seconds |
|---|---|
| scan | 0.70 |
| duplicates | 0.48 |
| snapshot | 0.87 |
| first backup | 2.55 |
| second backup (unchanged) | 1.22 |
| verify | 0.59 |
