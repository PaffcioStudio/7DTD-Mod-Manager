"""Każda ikona wpisana w QML z nazwy musi mieć swój plik SVG."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_named_icon_exists():
    names = set()
    for page in (ROOT / "qml").rglob("*.qml"):
        source = page.read_text(encoding="utf-8")
        names.update(re.findall(r'\bicon(?:Name)?: "([a-z0-9-]+)"', source))
        # nazwy wybierane warunkiem: name: otwarte ? "chevron-up" : "chevron-down" (też w kilku liniach)
        for expression in re.findall(r'\b(?:name|icon|iconName):([^\n{}]*\?[^\n{}]*(?:\n\s*[?:][^\n{}]*)*)', source):
            names.update(re.findall(r'[?:]\s*"([a-z][a-z0-9-]*)"', expression))
    missing = sorted(n for n in names if not (ROOT / "assets" / "icons" / f"{n}.svg").is_file())
    assert names and not missing, missing
