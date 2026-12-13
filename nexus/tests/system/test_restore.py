import os

import pytest

from nexus.cli.application import main


@pytest.fixture
def backed_up(tmp_path):
    source, dest, out = tmp_path / "src", tmp_path / "dest", tmp_path / "out"
    (source / "sub").mkdir(parents=True)
    dest.mkdir()
    out.mkdir()
    (source / "a").write_text("alpha")
    (source / "sub" / "b").write_text("beta")
    assert main(["backup", "create", str(source), "--to", str(dest)]) == 0
    return next(dest.iterdir()), out


def restore(out, *extra):
    return main(["restore", "1", "--to", str(out), *extra])


def test_restore_selection_and_conflicts(backed_up, monkeypatch):
    _, out = backed_up
    assert restore(out, "--dry-run") == 0 and not list(out.iterdir())
    assert restore(out, "--file", "sub") == 0
    assert (out / "sub" / "b").read_text() == "beta" and not (out / "a").exists()
    (out / "a").write_text("mine")
    assert restore(out) == 4
    assert (out / "a").read_text() == "mine"
    monkeypatch.setattr("builtins.input", lambda _: "no")
    assert restore(out, "--overwrite") == 1
    assert (out / "a").read_text() == "mine"
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert restore(out, "--overwrite") == 0
    assert (out / "a").read_text() == "alpha"
    assert restore(out, "--file", "../x") == 1


def test_corrupt_backup_not_restored(backed_up):
    folder, out = backed_up
    (folder / "data" / "a").write_text("rot")
    (out / "a").write_text("mine")
    assert restore(out, "--overwrite", "--yes") == 4
    assert (out / "a").read_text() == "mine"
    assert not list(out.rglob(".nexus-tmp-*"))


@pytest.mark.skipif(os.name == "nt", reason="symlinks")
def test_links_in_target_are_not_followed(backed_up, tmp_path):
    _, out = backed_up
    outside = tmp_path / "outside"
    outside.mkdir()
    (out / "sub").symlink_to(outside, target_is_directory=True)
    assert restore(out) == 4
    assert not list(outside.iterdir())
