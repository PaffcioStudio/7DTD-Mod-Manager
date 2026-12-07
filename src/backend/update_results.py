"""Ostatni wynik sprawdzania aktualizacji modów, żeby przetrwał restart."""
from __future__ import annotations

from backend import mod_updates
from services import filesystem_service as fs


def _path():
    return fs.data_dir() / "update-results.json"


def load() -> dict[str, dict]:
    data = fs.read_json(_path(), {})
    return data if isinstance(data, dict) else {}


def new_version_for(stored: dict, mod_id: str, local_version: str) -> str:
    """Zapamiętana nowsza wersja - tylko dopóki lokalna się nie zmieniła."""
    item = stored.get(mod_id)
    if not isinstance(item, dict) or item.get("local") != local_version:
        return ""
    return str(item.get("new") or "")


def after_restore(mod_id: str, restored: str, replaced: str) -> None:
    """Po powrocie do starszej wersji ta zastąpiona znów jest aktualizacją;
    po powrocie do nowszej wpis znika. Bez ponownego sprawdzania strony."""
    newer = mod_updates.is_newer(replaced, restored)
    save({mod_id: (restored, replaced if newer else "")})


def save(checked: dict[str, tuple[str, str]]) -> None:
    """checked: mod_id -> (wersja lokalna, nowsza albo "").

    Mody, których tym razem nie dało się sprawdzić, zachowują poprzedni wynik."""
    stored = load()
    for mod_id, (local, new) in checked.items():
        if new:
            stored[mod_id] = {"local": local, "new": new}
        else:
            stored.pop(mod_id, None)
    fs.write_json(_path(), stored)
