"""Opisy modów: odstępy w pełnym opisie, czysty tekst na kartach."""
from pathlib import Path

from services.markdown_text import plain_summary, spaced_markdown

ROOT = Path(__file__).resolve().parent.parent


def test_blocks_are_separated_but_lists_stay_together():
    out = spaced_markdown("# Tytuł\nAkapit jeden.\n\nAkapit dwa.\n## Dalej\n- a\n- b")
    assert out == ("# Tytuł\n\nAkapit jeden.\n\n&nbsp;\n\nAkapit dwa.\n\n&nbsp;\n\n"
                   "## Dalej\n\n- a\n- b")


def test_code_block_is_not_split():
    assert "&nbsp;" not in spaced_markdown("```\n# nie nagłówek\n\nx\n```")


def test_summary_has_no_markup():
    raw = "# USS NEW JERSEY (BB-62)\n**Camden, New Jersey** [strona](http://x) <br>"
    assert plain_summary(raw) == "USS NEW JERSEY (BB-62) Camden, New Jersey strona"


def test_gallery_scrolls_with_the_wheel_and_animates():
    qml = (ROOT / "qml" / "components" / "ScreenshotGallery.qml").read_text(encoding="utf-8")
    assert "onWheel:" in qml and "id: slideIn" in qml
