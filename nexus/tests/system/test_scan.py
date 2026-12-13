import csv
import json
import os

import pytest

from nexus.cli.application import main
from nexus.engines.discovery import scan


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "data"
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "photo.txt").write_bytes(b"\x89PNG\r\n\x1a\n1234")
    (root / "=né.py").write_text("x")
    (root / ".empty").touch()
    return root


def test_summary_and_sniffing(tree, capsys):
    assert main(["analyze", str(tree), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["files"], result["directories"], result["bytes"]) == (3, 1, 13)
    assert result["bytes_by_category"]["images"] == 12
    assert result["largest_directories"] == [["sub", 12]]


def test_exports_and_no_overwrite(tree, tmp_path):
    out_json, out_csv = tmp_path / "a.json", tmp_path / "a.csv"
    assert main(["scan", str(tree), "--export", str(out_json)]) == 0
    assert len(json.loads(out_json.read_text("utf-8"))["files"]) == 3
    assert main(["scan", str(tree), "--export", str(out_csv)]) == 0
    with out_csv.open(encoding="utf-8", newline="") as handle:
        assert "'=né.py" in {row["name"] for row in csv.DictReader(handle)}
    before = out_json.read_bytes()
    assert main(["scan", str(tree), "--export", str(out_json)]) == 1
    assert out_json.read_bytes() == before


def test_exclude_cancel_missing(tree):
    assert {e.path.name for e in scan(tree, ["sub"])} == {"=né.py", ".empty"}
    assert list(scan(tree, cancelled=lambda: True)) == []
    assert main(["scan", str(tree / "nope")]) == 1


@pytest.mark.skipif(not hasattr(os, "symlink") or os.name == "nt", reason="symlinks")
def test_links_not_followed(tree):
    (tree / "loop").symlink_to(tree, target_is_directory=True)
    entries = list(scan(tree))
    assert [e.kind for e in entries if e.path.name == "loop"] == ["symlink"]
    assert len(entries) == 5


def test_unreadable_directory(tree, monkeypatch):
    real = os.scandir

    def deny(path):
        if str(path).endswith("sub"):
            raise PermissionError("denied")
        return real(path)

    monkeypatch.setattr(os, "scandir", deny)
    assert main(["scan", str(tree)]) == 4
