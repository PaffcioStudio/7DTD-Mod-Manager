"""Okno tworzenia kopii ma widzieć instancje wczytane po starcie programu."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_backup_dialog_binds_to_a_reactive_property():
    page = (ROOT / "qml" / "pages" / "BackupsPage.qml").read_text(encoding="utf-8")
    manager = (ROOT / "src" / "backend" / "profile_manager.py").read_text(encoding="utf-8")
    assert "Profiles.dataInstanceOptions" in page
    assert "Profiles.instanceOptions()" not in page
    assert 'notify=instancesChanged)\n    def dataInstanceOptions' in manager


def test_update_is_disabled_for_a_deleted_instance():
    from pathlib import Path

    page = (Path(__file__).resolve().parents[1] / "qml/pages/BackupsPage.qml").read_text(encoding="utf-8")
    assert "|| !page.instanceExists(packDelegate.instanceId)" in page


def test_backups_can_be_searched_by_name():
    from pathlib import Path

    page = (Path(__file__).resolve().parents[1] / "qml/pages/BackupsPage.qml").read_text(encoding="utf-8")
    assert "visible: page.nameMatches(packName)" in page and "SearchBar {" in page
