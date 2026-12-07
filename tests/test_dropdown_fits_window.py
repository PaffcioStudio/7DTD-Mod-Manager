"""Lista rozwijana przy dole okna otwiera się w górę i mieści się w oknie,
także przy PIERWSZYM otwarciu (wtedy wysokość listy nie była jeszcze znana)."""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

QML = """
import QtQuick
import QtQuick.Controls.Basic
import "%(components)s"
ApplicationWindow {
    width: 600; height: 400; visible: true
    property real top_: dd.menuTop
    property real height_: dd.menuHeight
    DropdownButton {
        id: dd; x: 50; y: %(y)d; width: 200; value: "0"
        options: Array.from({length: 8}, (_, i) => ({ value: String(i), label: "Item " + i }))
    }
}
"""

RUNNER = """
import sys
from PySide6.QtCore import Qt, QPoint, QTimer, QEventLoop
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
app = QGuiApplication(sys.argv)
e = QQmlApplicationEngine(); e.load(sys.argv[1])
w = e.rootObjects()[0]
def wait(ms):
    l = QEventLoop(); QTimer.singleShot(ms, l.quit); l.exec()
wait(400)
QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, QPoint(120, int(sys.argv[2]) + 15)); wait(500)
print(w.property("top_"), w.property("height_"))
"""


@pytest.mark.parametrize("button_y", [20, 200, 340])
def test_list_stays_inside_the_window(tmp_path, button_y):
    pytest.importorskip("PySide6.QtTest")
    qml = tmp_path / "T.qml"
    qml.write_text(QML % {"components": (ROOT / "qml" / "components").as_uri(), "y": button_y})
    runner = tmp_path / "run.py"
    runner.write_text(textwrap.dedent(RUNNER))
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run([sys.executable, str(runner), str(qml), str(button_y)],
                            env=env, capture_output=True, text=True, timeout=60)
    top, height = map(float, result.stdout.split()[-2:])
    assert height > 36, result.stderr
    assert top >= 0 and top + height <= 400, (top, height)
    if button_y == 340:
        assert top + height <= button_y  # przy dole: nad przyciskiem
