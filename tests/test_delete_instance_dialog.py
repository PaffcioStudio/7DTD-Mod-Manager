"""Usunięcie instancji kasuje wszystko, po świadomym potwierdzeniu."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_tick_unlocks_the_button_and_everything_is_removed():
    page = (ROOT / "qml/pages/ProfilesPage.qml").read_text(encoding="utf-8")
    assert "confirmDisabled: Game.isRunning || !optionChecked" in page
    assert "Profiles.remove(instanceToDelete, true)" in page
    catalog = (ROOT / "qml/i18n/translations.js").read_text(encoding="utf-8")
    assert "Mody pobrane do zakładki Mody NIE są usuwane" in catalog
