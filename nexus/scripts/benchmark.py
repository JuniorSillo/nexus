"""Time the main operations on generated data in a temporary folder."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

with tempfile.TemporaryDirectory() as temporary:
    base = Path(temporary)
    data, dest = base / "data", base / "dest"
    dest.mkdir()
    for number in range(5000):
        folder = data / str(number % 50)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{number}.bin").write_bytes(os.urandom(4096))
    with (data / "large.bin").open("wb") as out:
        for _ in range(200):
            out.write(os.urandom(1024 * 1024))
    env = {**os.environ, "NEXUS_HOME": str(base / "home")}
    for label, command in [
        ("scan", ["scan", str(data)]),
        ("duplicates", ["duplicates", "scan", str(data)]),
        ("snapshot", ["integrity", "create", str(data)]),
        ("first backup", ["backup", "create", str(data), "--to", str(dest)]),
        ("second backup", ["backup", "create", str(data), "--to", str(dest)]),
        ("verify", ["backup", "verify", "2"]),
    ]:
        start = time.perf_counter()
        subprocess.run(
            [sys.executable, "-m", "nexus", *command],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        print(f"{label:<14}{time.perf_counter() - start:6.2f} s")
