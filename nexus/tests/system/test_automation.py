from nexus.cli.application import main
from nexus.services.scheduler import lock


def test_monitor_pause_and_restart(tmp_path, capsys):
    root = tmp_path / "d"
    root.mkdir()
    (root / "a").write_text("1")
    once = ["monitor", "start", str(root), "--once"]
    assert main(once) == 0
    assert capsys.readouterr().out == ""
    (root / "a").write_text("22")
    (root / "b").write_text("new")
    assert main(["monitor", "pause"]) == 0 and main(once) == 0
    assert "added" not in capsys.readouterr().out
    assert main(["monitor", "resume"]) == 0 and main(once) == 0
    out = capsys.readouterr().out
    assert "added  b" in out and "modified  a" in out
    (root / "b").unlink()
    assert main(once) == 0
    assert "removed  b" in capsys.readouterr().out


def test_jobs(tmp_path, isolated_home, capsys):
    root, dest = tmp_path / "d", tmp_path / "dest"
    root.mkdir()
    dest.mkdir()
    (root / "a").write_text("1")
    for kind, extra in [
        ("report", []),
        ("integrity", []),
        ("backup", ["--to", str(dest)]),
    ]:
        assert main(["jobs", "add", kind, str(root), "--every", "60", *extra]) == 0
    assert main(["jobs", "add", "verify", "1", "--every", "60"]) == 0
    assert main(["jobs", "start", "--once"]) == 0
    assert capsys.readouterr().out.count("complete") == 4
    assert main(["jobs", "start", "--once"]) == 0
    assert capsys.readouterr().out == ""  # nothing due yet
    with lock(isolated_home / "job-1.lock") as held:
        assert held
        assert main(["jobs", "run", "1"]) == 4
    assert "already running" in capsys.readouterr().out
    assert main(["jobs", "add", "backup", str(root), "--every", "5"]) == 1
    assert main(["jobs", "disable", "99"]) == 1
