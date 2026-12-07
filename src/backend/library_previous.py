"""Poprzednia wersja moda sprzed aktualizacji - po jednej na wpis Biblioteki.

Leży poza library/, żeby skan Biblioteki nie widział jej jako osobnego moda."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from services import filesystem_service as fs

logger = logging.getLogger(__name__)


def root() -> Path:
    return fs.data_dir() / "library-previous"


def folder(library_id: str) -> Path:
    if not library_id or Path(library_id).name != library_id or library_id in (".", ".."):
        raise ValueError(f"Invalid library id: {library_id!r}")
    return root() / library_id


def files(library_id: str) -> Path:
    return folder(library_id) / "files"


def store(library_id: str, old_folder: Path, version: str) -> None:
    """Przenosi starą zawartość moda; poprzednio zachowana zostaje zastąpiona."""
    forget(library_id)
    folder(library_id).mkdir(parents=True, exist_ok=True)
    shutil.move(str(old_folder), str(files(library_id)))
    fs.write_json(folder(library_id) / "meta.json", {"version": version})


def forget(library_id: str) -> None:
    shutil.rmtree(folder(library_id), ignore_errors=True)


def versions() -> dict[str, str]:
    """library_id -> numer zachowanej wersji."""
    base = root()
    if not base.is_dir():
        return {}
    result = {}
    for child in base.iterdir():
        if (child / "files").is_dir():
            meta = fs.read_json(child / "meta.json", {})
            result[child.name] = str(meta.get("version") or "?") if isinstance(meta, dict) else "?"
    return result
