"""Aktualizacja moda nie może wymagać wersji gry wyczytanej z tytułu strony."""
from pathlib import Path

SOURCE = (Path(__file__).resolve().parent.parent / "src" / "backend" / "download_manager.py").read_text(encoding="utf-8")


def test_updates_ignore_the_branch_inferred_from_titles():
    block = SOURCE[SOURCE.index("install_branch = (item.game_version if item.allow_incompatible_file"):]
    block = block[:block.index("if install_branch:")]
    assert 'if item.kind == "update":' in block and 'install_branch = ""' in block


def test_single_file_never_asks_for_a_game_version():
    assert 'item.kind != "update" and len(info.files) > 1 and len(families) > 1' in SOURCE


def test_updates_page_ignores_stale_completed_downloads():
    page = (Path(__file__).resolve().parent.parent / "qml" / "pages" / "UpdatesPage.qml").read_text(encoding="utf-8")
    assert 'state.statusKey !== "completed"' in page
    assert "page.pendingState(list[i].id) === null" in page
