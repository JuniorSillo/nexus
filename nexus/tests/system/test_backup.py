import json

import pytest

from nexus.cli.application import main


@pytest.fixture
def dirs(tmp_path):
    source, dest = tmp_path / "src", tmp_path / "dest"
    (source / "sub" / "empty").mkdir(parents=True)
    dest.mkdir()
    (source / "a").write_text("alpha")
    (source / "sub" / "b").write_text("beta")
    return source, dest


def make(source, dest):
    return main(["backup", "create", str(source), "--to", str(dest)])


def latest(dest):
    return max(dest.iterdir(), key=lambda p: (p / "manifest.json").stat().st_mtime_ns)


def test_create_verify_incremental_and_corruption(dirs):
    source, dest = dirs
    assert make(source, dest) == 0
    first = latest(dest)
    assert (first / "data" / "sub" / "empty").is_dir()
    (source / "a").write_text("changed")
    assert make(source, dest) == 0
    second = latest(dest)
    assert (first / "data" / "a").read_text() == "alpha"
    assert (second / "data" / "a").read_text() == "changed"
    assert (first / "data/sub/b").stat().st_ino == (second / "data/sub/b").stat().st_ino
    assert main(["backup", "verify", "2"]) == 0
    (second / "data" / "a").write_text("rot")
    assert main(["backup", "verify", "2"]) == 4
    assert main(["backup", "verify", "1"]) == 0


def test_refusals_and_tampering(dirs):
    source, dest = dirs
    assert make(source, source / "sub") == 1
    assert make(source / "sub", source) == 1
    assert make(source, dest / "missing") == 1
    assert make(source, dest) == 0
    path = latest(dest) / "manifest.json"
    data = json.loads(path.read_text())
    data["files"][0]["path"] = "../../x"
    path.write_text(json.dumps(data))
    assert main(["backup", "verify", "1"]) == 1


def test_failure_and_interruption(dirs, monkeypatch, capsys):
    source, dest = dirs

    def fail(*_):
        raise OSError("disk full")

    monkeypatch.setattr("nexus.engines.backup.os.fsync", fail)
    assert make(source, dest) == 4

    def stop(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("nexus.engines.backup.os.fsync", stop)
    assert make(source, dest) == 130
    assert not list(dest.rglob(".nexus-tmp-*"))
    capsys.readouterr()
    main(["backup", "list"])
    assert "interrupted" in capsys.readouterr().out
    assert (source / "a").read_text() == "alpha"
