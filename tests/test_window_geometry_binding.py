"""Zapis geometrii nie może zmieniać rozmiaru okna (maksymalizacja "wracała")."""
import re
from pathlib import Path

MAIN = Path(__file__).resolve().parent.parent / "qml" / "Main.qml"


def test_startup_size_binding_is_broken_before_maximizing():
    source = MAIN.read_text(encoding="utf-8")
    boot = source[source.index("Component.onCompleted: {"):]
    width = re.search(r"window\.width = ", boot)
    height = re.search(r"window\.height = ", boot)
    maximize = boot.index("window.showMaximized()")
    assert width and height
    assert width.start() < maximize and height.start() < maximize
