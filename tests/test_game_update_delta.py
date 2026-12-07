"""Aktualizacja gry zaczyna od kopii obecnej wersji (pobierane są różnice)."""
import threading

import pytest

from backend import game_versions
from backend.fileops import OperationCancelled


def test_stage_is_a_real_copy_without_download_leftovers(tmp_path):
    installed = tmp_path / "public"
    (installed / ".DepotDownloader" / "staging").mkdir(parents=True)
    (installed / ".DepotDownloader" / "251576_1.manifest").write_text("m")
    (installed / ".DepotDownloader" / "staging" / "smiec").write_text("x")
    (installed / "gra.bin").write_text("stara")
    stage = tmp_path / ".public.reinstall"
    stage.mkdir()
    (stage / "polowka").write_text("x")
    game_versions.seed_update_stage(installed, stage)
    assert (stage / ".DepotDownloader" / "251576_1.manifest").is_file()
    assert not (stage / "polowka").exists() and not (stage / ".DepotDownloader" / "staging").exists()
    (stage / "gra.bin").write_text("nowa")
    assert (installed / "gra.bin").read_text() == "stara"


def test_copying_can_be_cancelled(tmp_path):
    installed = tmp_path / "public"
    installed.mkdir()
    (installed / "gra.bin").write_text("x")
    cancel = threading.Event()
    cancel.set()
    with pytest.raises((OperationCancelled, Exception)):
        game_versions.seed_update_stage(installed, tmp_path / ".public.reinstall", cancel)
