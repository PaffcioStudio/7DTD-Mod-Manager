"""Czy dwa mody naprawdę kłócą się o to samo w pliku Config.

Mody do 7 Days to Die to łatki XPath, które gra nakłada po kolei na pliki gry. Dwa mody z plikiem
o tej samej nazwie zwykle dopisują różne rzeczy i działają razem. Kolizja jest dopiero wtedy, gdy:
oba zapisują różne wartości w to samo miejsce albo jeden usuwa lub podmienia coś, czego dotyka drugi.

To analiza statyczna: dwóch różnych zapisów XPath trafiających w ten sam węzeł nie zawsze da się
rozpoznać. Łatki w <conditional> pomijamy, bo to zwykle celowa obsługa zgodności z innymi modami.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree as ET

_NAMES_ONLY = re.compile(r"^@name\s*=\s*'[^']*'(\s+or\s+@name\s*=\s*'[^']*')*$")


class Patch(NamedTuple):
    kind: str          # add, merge, write (wartość), replace (cała zawartość), delete
    steps: tuple       # ((nazwa, warunek), ...)
    value: str


def _split(xpath: str) -> tuple:
    """Dzieli XPath na kroki, nie tnąc ukośników wewnątrz [...]. Zapis z // porównujemy tylko dosłownie."""
    text = xpath.strip().replace('"', "'")
    if "//" in text:
        return ((text, ""),)
    parts, depth, current = [], 0, ""
    for char in text.strip("/"):
        depth += (char == "[") - (char == "]")
        if char == "/" and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)
    steps = []
    for part in parts:
        name, bracket, rest = part.partition("[")
        steps.append((name.strip(), (bracket + rest).strip()[1:-1].strip() if bracket else ""))
    return tuple(steps)


def _body(node: ET.Element) -> str:
    inner = (node.text or "") + "".join(ET.tostring(child, encoding="unicode") for child in node)
    return " ".join(inner.split())


def read_patches(path: Path) -> list[Patch]:
    """Łatki z pliku. Plik nieczytelny albo bez instrukcji xpath nie daje żadnych."""
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError, ValueError, LookupError):
        return []
    found: list[Patch] = []
    stack = list(root)
    while stack:
        node = stack.pop(0)
        if not isinstance(node.tag, str) or node.tag.lower() == "conditional":
            continue
        xpath = node.attrib.get("xpath")
        if not xpath:
            stack.extend(node)
            continue
        operation, steps = node.tag.lower(), _split(xpath)
        if operation == "set":
            kind = "write" if steps[-1][0].startswith("@") else "replace"
        elif operation == "setattribute":
            kind, steps = "write", steps + (("@" + node.attrib.get("name", ""), ""),)
        elif operation in ("remove", "removeattribute"):
            kind = "delete"
        elif operation == "csv":
            kind = "merge"
        else:
            kind = "add"
        found.append(Patch(kind, steps, _body(node)))
    return found


def _names(condition: str) -> set[str] | None:
    return set(re.findall(r"'([^']*)'", condition)) if _NAMES_ONLY.match(condition) else None


def _same_node(a: tuple, b: tuple) -> bool:
    if a[0] != b[0] and "*" not in (a[0], b[0]):
        return False
    if not a[1] or not b[1] or a[1] == b[1]:
        return True
    left, right = _names(a[1]), _names(b[1])
    return bool(left and right and left & right)


def _inside(outer: tuple, inner: tuple) -> bool:
    """Czy inner wskazuje to samo co outer albo coś w jego środku."""
    return len(outer) <= len(inner) and all(_same_node(x, y) for x, y in zip(outer, inner))


def _clash(a: Patch, b: Patch) -> bool:
    if a.kind == b.kind == "delete":
        return False
    if a.kind == b.kind == "replace" and a.value == b.value:
        return False
    for destroyer, other in ((a, b), (b, a)):
        if destroyer.kind in ("delete", "replace") and _inside(destroyer.steps, other.steps):
            return True
    kinds = {a.kind, b.kind}
    if "write" in kinds and kinds <= {"write", "merge"} and len(a.steps) == len(b.steps) and _inside(a.steps, b.steps):
        return kinds == {"write", "merge"} or a.value != b.value
    return False


def patches_clash(first: list[Patch], second: list[Patch]) -> bool:
    return any(_clash(a, b) for a in first for b in second)
