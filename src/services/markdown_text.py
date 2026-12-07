"""Markdown z katalogu modów -> czytelny w Qt.

Qt renderuje Markdown bez odstępów między blokami, więc nagłówki i akapity
zlewały się w jedną ścianę tekstu.
"""
from __future__ import annotations

import re

_GAP = "\n\n&nbsp;\n\n"
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def spaced_markdown(text: str) -> str:
    """Wstawia pusty akapit między blokami; list i bloków kodu nie rozrywa."""
    blocks: list[str] = []
    current: list[str] = []
    fenced = False
    for line in str(text or "").replace("\r\n", "\n").split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        heading = not fenced and line.startswith("#")
        if not fenced and (not line.strip() or heading):
            if current:
                blocks.append("\n".join(current))
                current = []
        if line.strip() or fenced:
            current.append(line)
        if heading:
            blocks.append("\n".join(current))
            current = []
    if current:
        blocks.append("\n".join(current))

    result = ""
    for index, block in enumerate(blocks):
        if index:
            both_lists = _LIST_ITEM.match(block) and _LIST_ITEM.match(blocks[index - 1])
            # pod nagłówkiem odstęp zwykły, nad nim - wyraźny
            under_heading = blocks[index - 1].startswith("#") and not block.startswith("#")
            result += "\n" if both_lists else "\n\n" if under_heading else _GAP
        result += block
    return result


def plain_summary(text: str) -> str:
    """Krótki opis na kartę: bez znaczników Markdown i HTML."""
    value = re.sub(r"<[^>]+>", " ", str(text or ""))
    value = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", value)
    value = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"(?m)^\s{0,3}(?:#{1,6}|>|[-*+]|\d+\.)\s+", "", value)
    value = re.sub(r"(\*\*|__|~~|`|\*)", "", value)
    value = re.sub(r"(?<!\w)#{1,6}\s+", "", value)
    return " ".join(value.split())
