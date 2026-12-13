import sqlite3

from nexus.cli.application import main


def test_corrupt_and_newer_database(isolated_home, capsys):
    isolated_home.mkdir()
    path = isolated_home / "nexus.db"
    path.write_bytes(b"not a database" * 100)
    assert main(["integrity", "list"]) == 1
    path.unlink()
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version = 99")
    db.close()
    assert main(["integrity", "list"]) == 1
    assert "newer" in capsys.readouterr().err
