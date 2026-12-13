import hashlib
import json

from nexus.cli.application import main


def test_hash_cache_and_change(tmp_path, capsys):
    file = tmp_path / "big.bin"
    file.write_bytes(b"a" * 3_000_000)
    expected = hashlib.sha256(file.read_bytes()).hexdigest()
    assert main(["hash", str(file)]) == 0
    assert expected in capsys.readouterr().out
    assert main(["hash", str(file)]) == 0
    assert "cached" in capsys.readouterr().out
    assert main(["hash", str(tmp_path / "missing")]) == 1


def test_compare(tmp_path, capsys):
    root = tmp_path / "d"
    root.mkdir()
    for name, text in [("keep", "k"), ("edit", "1"), ("old", "move me"), ("gone", "g")]:
        (root / name).write_text(text)
    assert main(["integrity", "create", str(root)]) == 0
    (root / "edit").write_text("2")
    (root / "old").rename(root / "né w")
    (root / "gone").unlink()
    (root / "fresh").write_text("f")
    assert main(["integrity", "create", str(root)]) == 0
    capsys.readouterr()
    assert main(["integrity", "compare", "1", "2", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["added"] == ["fresh"] and result["removed"] == ["gone"]
    assert result["modified"] == ["edit"] and result["unchanged"] == ["keep"]
    assert result["potentially_moved"] == [["old", "né w"]]
    assert main(["integrity", "compare", "1", "9"]) == 1
    assert main(["integrity", "list"]) == 0


def test_unreadable_is_not_removed(tmp_path, capsys, monkeypatch):
    root = tmp_path / "d"
    root.mkdir()
    (root / "f").write_text("x")
    main(["integrity", "create", str(root)])

    def deny(path):
        raise PermissionError("denied")

    monkeypatch.setattr("nexus.engines.integrity.sha256_file", deny)
    assert main(["integrity", "create", str(root)]) == 4
    capsys.readouterr()
    assert main(["integrity", "compare", "1", "2", "--json"]) == 4
    result = json.loads(capsys.readouterr().out)
    assert result["inaccessible"] == ["f"] and not result["removed"]
