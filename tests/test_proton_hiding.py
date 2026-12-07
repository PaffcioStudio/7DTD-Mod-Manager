"""Ukryty Proton: nie jest proponowany ani wybierany sam, ale nadal działa."""
import pytest

from backend import game_process, protons


@pytest.fixture
def two_protons(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(game_process, "_steam_library_roots", lambda: [])
    monkeypatch.setattr(game_process, "_find_steam_client_root", lambda: tmp_path)
    paths = []
    for name in ("GE-Proton11-1", "GE-Proton10-1"):
        script = protons.managed_root() / name / "proton"
        script.parent.mkdir(parents=True)
        script.write_text("#!/bin/sh\n")
        script.chmod(0o755)
        paths.append(str(script.resolve()))
    return paths


def test_hidden_is_skipped_by_automatic_but_still_selectable(two_protons):
    newest, older = two_protons
    assert str(game_process.find_proton()[0].resolve()) == newest
    protons.set_hidden(newest, True)
    assert str(game_process.find_proton()[0].resolve()) == older
    assert {p["path"]: p["hidden"] for p in protons.installed_protons()} == {newest: True, older: False}
    assert str(protons.resolve_proton(newest)[0]) == newest   # jawny wybór działa dalej
    protons.set_hidden(newest, False)
    assert str(game_process.find_proton()[0].resolve()) == newest


def test_hiding_everything_does_not_block_launching(two_protons):
    for path in two_protons:
        protons.set_hidden(path, True)
    assert game_process.find_proton()[0] is not None
