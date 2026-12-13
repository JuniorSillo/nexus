import json
import os

from nexus.cli.application import main


def test_finds_only_true_duplicates(tmp_path, capsys):
    root = tmp_path / "d"
    (root / "sub").mkdir(parents=True)
    big = b"a" * 100_000 + b"MIDDLE" + b"z" * 100_000
    (root / "one").write_bytes(big)
    (root / "sub" / "two").write_bytes(big)
    # Same size and same sampled ends, different middle.
    (root / "three").write_bytes(big.replace(b"MIDDLE", b"muddle"))
    (root / "empty1").touch()
    (root / "empty2").touch()
    os.link(root / "one", root / "hardlink")
    report = tmp_path / "r.csv"
    args = ["duplicates", "scan", str(root), "--json"]
    assert main([*args, "--export", str(report)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result["groups"]) == 1
    assert len(result["groups"][0]["paths"]) == 3
    assert result["potential_savings"] == len(big)
    assert len(report.read_text().splitlines()) == 4
    assert (root / "one").exists() and (root / "sub" / "two").exists()
    assert main([*args, "--under", "sub"]) == 0
    assert len(json.loads(capsys.readouterr().out)["groups"]) == 1
    assert main([*args, "--under", str(tmp_path)]) == 1
    assert main([*args, "--export", str(report)]) == 1
