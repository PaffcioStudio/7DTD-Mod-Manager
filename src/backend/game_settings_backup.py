"""Ustawienia gry instancji (sekcja rejestru w prefiksie) w kopii zapasowej.

Usunięcie instancji kasuje prefiks, więc kopia przechowuje je osobno, obok
folderu kopii. Po przywróceniu czekają na pierwszy start, który wgrywa je
zamiast ustawień domyślnych. Istniejących ustawień nigdy nie nadpisujemy."""
from __future__ import annotations

import logging
from pathlib import Path

from backend import game_prefs, game_process
from services import filesystem_service as fs

logger = logging.getLogger(__name__)

RESTORE_FILE = "modmanager-restore.reg"


def settings_file(instance_id: str) -> Path:
    if not instance_id or Path(instance_id).name != instance_id or instance_id in (".", ".."):
        raise ValueError(f"Invalid instance id: {instance_id!r}")
    return fs.backups_root() / f"{instance_id}.game-settings.json"


def read_section(user_reg: Path) -> list[str]:
    """Linie wartości z sekcji gry w user.reg (bez nagłówka i znaczników)."""
    try:
        data = user_reg.read_bytes()
    except OSError:
        return []
    start = data.find(game_prefs._USER_REG_SECTION)
    if start < 0:
        return []
    values: list[str] = []
    for line in data[start:].decode("utf-8", "replace").split("\n")[1:]:
        line = line.rstrip("\r")
        if not line or line.startswith("["):
            break
        if not line.startswith("#"):     # "#time=..." to wpisy Wine
            values.append(line)
    return values


def to_reg_file(values: list[str]) -> bytes:
    """Ten sam format, co plik ustawień domyślnych dla ``reg import``."""
    lines = ["Windows Registry Editor Version 5.00", "", f"[{game_prefs._REG_KEY}]", *values, ""]
    return b"\xff\xfe" + "\r\n".join(lines).encode("utf-16-le")


def capture(instance_id: str) -> bool:
    """Zapisuje ustawienia wszystkich wersji gry tej instancji. Gdy prefiksu
    nie ma, wcześniej zapisane zostają nietknięte."""
    root = game_process.instance_compat_dir(instance_id)
    found = {}
    for branch in sorted(root.iterdir()) if root.is_dir() else []:
        values = read_section(branch / "pfx" / "user.reg")
        if values:
            found[branch.name] = {"values": values,
                                  "marker": fs.read_json(branch / game_prefs.MARKER_NAME, None)}
    if not found:
        return False
    fs.ensure_dir(fs.backups_root())
    fs.write_json(settings_file(instance_id), found)
    return True


def stage_restore(instance_id: str) -> int:
    """Odkłada zapisane ustawienia tam, gdzie znajdzie je pierwszy start."""
    stored = fs.read_json(settings_file(instance_id), None)
    if not isinstance(stored, dict):
        return 0
    staged = 0
    for branch, item in stored.items():
        if Path(branch).name != branch or branch in (".", "..") or not item.get("values"):
            continue
        root = game_process.instance_compat_root(branch, instance_id)
        if game_prefs.prefix_was_used(root):
            continue
        fs.ensure_dir(root)
        (root / RESTORE_FILE).write_bytes(to_reg_file(item["values"]))
        if isinstance(item.get("marker"), dict):
            fs.write_json(root / game_prefs.MARKER_NAME, item["marker"])
        staged += 1
    return staged


def forget(instance_id: str) -> None:
    settings_file(instance_id).unlink(missing_ok=True)
