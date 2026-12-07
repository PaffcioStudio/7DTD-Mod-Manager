"""Ulubione mody Biblioteki (osobny plik, żeby nie ruszać schematu biblioteki)."""
from __future__ import annotations

from services import filesystem_service as fs


def _path():
    return fs.data_dir() / "mod-favorites.json"


def load() -> set[str]:
    data = fs.read_json(_path(), {})
    items = data.get("ids") if isinstance(data, dict) else None
    return {str(i) for i in items} if isinstance(items, list) else set()


def toggle(library_id: str) -> bool:
    """Przełącza ulubiony; zwraca nowy stan."""
    ids = load()
    favorite = library_id not in ids
    ids.symmetric_difference_update({library_id})
    fs.write_json(_path(), {"ids": sorted(ids)})
    return favorite
