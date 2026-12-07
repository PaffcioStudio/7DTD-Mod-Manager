"""Zaznaczona opcja "usuń też dane" nie może przejść na kolejne usuwanie."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_every_question_starts_with_the_option_unchecked():
    source = (ROOT / "qml" / "components" / "ConfirmModal.qml").read_text(encoding="utf-8")
    ask = source[source.index("function ask("):source.index("function askWithStatusItems(")]
    assert "root.optionChecked = false" in ask
    assert ask.index("root.optionChecked = false") < ask.index("open()")


def test_instance_delete_opens_through_ask():
    page = (ROOT / "qml" / "pages" / "ProfilesPage.qml").read_text(encoding="utf-8")
    assert "deleteInstanceModal.ask(" in page
    assert "deleteInstanceModal.open()" not in page
