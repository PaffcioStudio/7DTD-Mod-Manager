"""Przeciąganie modów jest ukryte, dopóki nie wpływa na kolejność w grze."""
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "qml" / "pages" / "ModsPage.qml").read_text(encoding="utf-8")


def test_reordering_is_switched_off_but_kept():
    assert "readonly property bool reorderingEnabled: false" in PAGE
    assert "dndEnabled: reorderingEnabled && " in PAGE
    assert 'o.value !== "custom"' in PAGE
    assert "modsView.model.move(from, to)" in PAGE  # kod zostaje
