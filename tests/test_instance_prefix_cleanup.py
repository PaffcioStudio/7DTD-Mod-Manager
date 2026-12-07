"""Usuwanie instancji zabiera jej prefiksy Proton, i nic poza nimi."""
from pathlib import Path

import pytest

from backend import game_process, instances


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def make_prefix(branch: str, instance_id: str, outside: Path) -> Path:
    pfx = game_process.instance_compat_root(branch, instance_id) / "pfx"
    (pfx / "dosdevices").mkdir(parents=True)
    (pfx / "drive_c").mkdir()
    (pfx / "user.reg").write_text("x")
    (pfx / "dosdevices" / "z:").symlink_to(outside, target_is_directory=True)
    (pfx / "drive_c" / "save-link").symlink_to(outside / "save.dat")
    return pfx


def test_removes_every_branch_and_keeps_link_targets(isolated_home):
    outside = isolated_home / "data"
    outside.mkdir()
    (outside / "save.dat").write_text("save")
    make_prefix("v3.3.0", "one", outside)
    make_prefix("v3.4.0", "one", outside)
    other = make_prefix("v3.4.0", "two", outside)
    shared = make_prefix("v3.4.0", "", outside)

    instances.remove_instance_compat("one")

    assert not game_process.instance_compat_dir("one").exists()
    assert (outside / "save.dat").read_text() == "save"
    assert (other / "user.reg").is_file()
    assert (shared / "user.reg").is_file()


@pytest.mark.parametrize("instance_id", ["", instances.DEFAULT_INSTANCE_ID])
def test_default_instance_prefixes_are_kept(isolated_home, instance_id):
    shared = make_prefix("v3.4.0", "", isolated_home)
    instances.remove_instance_compat(instance_id)
    assert (shared / "user.reg").is_file()


def test_missing_prefix_is_not_an_error():
    instances.remove_instance_compat("never-launched")


def test_symlinked_prefix_directory_does_not_follow(isolated_home):
    outside = isolated_home / "elsewhere"
    outside.mkdir()
    (outside / "keep").write_text("1")
    target = game_process.instance_compat_dir("linked")
    target.parent.mkdir(parents=True)
    target.symlink_to(outside, target_is_directory=True)
    instances.remove_instance_compat("linked")
    assert not target.is_symlink()
    assert (outside / "keep").is_file()
