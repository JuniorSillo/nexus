import json

from nexus.cli.application import main


def test_all_reports_and_db(tmp_path, capsys):
    root, dest = tmp_path / "d", tmp_path / "dest"
    root.mkdir()
    dest.mkdir()
    (root / "a").write_text("same")
    (root / "=b").write_text("same")
    main(["integrity", "create", str(root)])
    main(["integrity", "create", str(root)])
    main(["backup", "create", str(root), "--to", str(dest)])
    cases = [
        ["inventory", str(root)],
        ["storage", str(root)],
        ["duplicates", str(root)],
        ["integrity", "1", "2"],
        ["verify", "1"],
        ["backups"],
        ["restores"],
        ["monitoring"],
    ]
    for case in cases:
        for kind in ("text", "json", "csv"):
            assert main(["report", *case, "--format", kind]) == 0, (case, kind)
    capsys.readouterr()
    assert main(["report", "duplicates", str(root), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["savings"] == 4
    out = tmp_path / "r.csv"
    args = ["report", "inventory", str(root), "--format", "csv", "--output", str(out)]
    assert main(args) == 0 and "'=b" in out.read_text()
    assert main(args) == 1
    assert main(["report", "verify"]) == 1
    assert main(["db", "check"]) == 0
    copy = tmp_path / "copy.db"
    assert main(["db", "backup", str(copy)]) == 0 and copy.stat().st_size > 0
    assert main(["db", "backup", str(copy)]) == 1
