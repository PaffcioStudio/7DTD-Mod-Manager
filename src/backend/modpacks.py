"""Kopie zapasowe instancji (etap 19) - NOWA SEMANTYKA wg decyzji
użytkownika, zastępuje stary model "modpacków" (przenoszenie danych
+ whitelista):

- Utwórz kopię: PEŁNA KOPIA katalogu danych instancji. Nic nie jest
  przenoszone ani zmieniane w instancji.
- JEDNA kopia na instancję: próba utworzenia drugiej = blokada
  (do odświeżenia kopii służy Aktualizuj, do odtworzenia Przywróć).
- Przywróć: usuwa WSZYSTKO z katalogu danych instancji (1:1, bez żadnej
  whitelist) i przywraca kopię; usunięta instancja jest odtwarzana
  1:1 z zapisanych metadanych (nazwa, katalog, flagi).
- Usunięcie instancji NIE dotyka kopii zapasowej.

Folder kopii = backups/<instance_id> (identyfikator instancji jest
kluczem - naturalnie wymusza "jedna kopia na instancję"). Starsze wersje
trzymały kopie w modpacks/<instance_id> - migrate_legacy_layout()
przenosi je przy starcie (zob. niżej).
"""
from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from backend.modinfo import find_modinfo, parse_modinfo
from services import date_format
from backend.fileops import (
    ProgressCallback,
    copy_tree_with_progress,
    count_files,
    remove_tree_with_progress,
)
from services import filesystem_service as fs
from services.i18n_message import message as i18n_message

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class BackupRecord:
    instance_id: str
    instance_name: str
    data_dir: str                 # zapisany katalog danych instancji
    flags: dict                   # {noeos, noeac, skip_news_screen, skip_intro}
    path: str = ""                # folder kopii
    description: str = ""
    game_branch: str = ""
    created_at: str = ""
    updated_at: str = ""
    item_count: int = 0
    size_bytes: int = 0
    proton_path: str = ""
    executable: str = ""
    # stan poza folderem instancji, który jej usunięcie kasuje:
    # {"favorite": bool, "included": [...], "excluded": [...]}; None = nieznany
    state: Optional[dict] = None


def instance_state(instance) -> dict:
    """Włączone mody z Biblioteki i gwiazdka instancji."""
    from backend import library

    activation = library.load_activation_state()
    return {
        "favorite": bool(getattr(instance, "favorite", False)),
        "created_at": str(getattr(instance, "created_at", "") or ""),
        "included": sorted(activation.instance_inclusions.get(instance.instance_id, set())),
        "excluded": sorted(activation.instance_exclusions.get(instance.instance_id, set())),
    }


def apply_instance_state(instance_id: str, state: Optional[dict]) -> None:
    """Bez tego przywrócona instancja traciła mody z Biblioteki przy
    najbliższym budowaniu folderu Mods."""
    from backend import library

    if not state:
        return
    activation = library.load_activation_state()
    activation.remove_instance(instance_id)
    for key, bucket in (("included", activation.instance_inclusions),
                        ("excluded", activation.instance_exclusions)):
        if state.get(key):
            bucket[instance_id] = set(state[key])
    library.save_activation_state(activation)


def backfill_instance_state() -> int:
    """Starsze kopie bez zapisanego stanu: uzupełnia go, póki instancja istnieje."""
    from backend import instances as inst_mod

    records = load_backups()
    known = inst_mod.load_instances()
    filled = 0
    for record in records:
        instance = inst_mod.find_instance(known, record.instance_id)
        if instance is None:
            continue
        changed = False
        if record.state is None:
            record.state = instance_state(instance)
            changed = True
        elif not record.state.get("created_at"):
            record.state["created_at"] = instance.created_at
            changed = True
        if not record.description and instance.description:
            record.description = instance.description
            changed = True
        from backend import game_settings_backup
        if not game_settings_backup.settings_file(instance.instance_id).is_file():
            _capture_game_settings(instance.instance_id)
        filled += changed
    if filled:
        save_backups(records)
    return filled


def _capture_game_settings(instance_id: str) -> None:
    from backend import game_settings_backup

    try:
        game_settings_backup.capture(instance_id)
    except (OSError, ValueError):
        logger.warning("Could not save game settings of %s", instance_id, exc_info=True)


def _marker_path() -> Path:
    return fs.data_dir() / "backup-in-progress.json"


def mark_operation(operation: str, instance_id: str, name: str) -> None:
    """Notatka "operacja trwa": zostaje, gdy launcher zginie w połowie."""
    fs.write_json(_marker_path(), {"operation": operation, "instance_id": instance_id, "name": name})


def clear_operation() -> None:
    _marker_path().unlink(missing_ok=True)


def recover_interrupted() -> Optional[dict]:
    """Sprząta po przerwanej operacji i zwraca {"operation", "name"} do
    komunikatu; None, gdy nic nie zostało przerwane."""
    marker = fs.read_json(_marker_path(), None)
    if not isinstance(marker, dict) or not marker.get("instance_id"):
        clear_operation()
        return None
    operation, instance_id = str(marker.get("operation", "")), str(marker["instance_id"])
    if Path(instance_id).name != instance_id or instance_id in (".", ".."):
        clear_operation()
        return None
    records = load_backups()
    record = find_backup_for_instance(records, instance_id)
    dest = Path(record.path) if record else backup_dir_for(instance_id)
    inside = _own_root() in dest.resolve(strict=False).parents

    def remove(path: Path) -> None:
        if inside and path.exists():
            remove_tree_with_progress(path)

    if operation == "create" and record is not None:
        clear_operation()           # zdążyła się zapisać - jest cała
        return None
    if operation == "create":
        remove(dest)
    elif operation == "update":
        stale = dest.with_name(dest.name + ".old")
        if not dest.exists() and stale.exists():
            stale.rename(dest)
        remove(stale)
        remove(dest.with_name(dest.name + ".new"))
    elif operation == "delete" and record is not None:
        remove(dest)                # użytkownik chciał usunąć - kończymy
        save_backups([r for r in records if r.instance_id != instance_id])
    clear_operation()
    return {"operation": operation, "name": str(marker.get("name", ""))}


def _read_payload() -> dict:
    data = fs.read_json(fs.modpacks_path(), None)
    return data if isinstance(data, dict) else {"backups": []}


def load_backups() -> list[BackupRecord]:
    items = _read_payload().get("backups", [])
    records: list[BackupRecord] = []
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict) or not item.get("instance_id"):
                continue
            records.append(BackupRecord(
                instance_id=str(item.get("instance_id", "")),
                instance_name=str(item.get("instance_name", "")),
                data_dir=str(item.get("data_dir", "")),
                flags=item.get("flags") if isinstance(item.get("flags"), dict) else {},
                path=str(item.get("path", "")),
                description=str(item.get("description", "")),
                game_branch=str(item.get("game_branch", "")),
                proton_path=str(item.get("proton_path", "")),
                executable=str(item.get("executable", "")),
                created_at=str(item.get("created_at", "")),
                updated_at=str(item.get("updated_at", "")),
                item_count=int(item.get("item_count", 0)),
                size_bytes=int(item.get("size_bytes", 0)),
                state=item.get("state") if isinstance(item.get("state"), dict) else None,
            ))
    return records


def save_backups(records: list[BackupRecord]) -> None:
    fs.write_json(fs.modpacks_path(), {
        "backups": [
            {
                "instance_id": r.instance_id,
                "instance_name": r.instance_name,
                "data_dir": r.data_dir,
                "flags": dict(r.flags),
                "path": r.path,
                "description": r.description,
                "game_branch": r.game_branch,
                "proton_path": r.proton_path,
                "executable": r.executable,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
                "item_count": r.item_count,
                "size_bytes": r.size_bytes,
                "state": r.state,
            }
            for r in records
        ]
    })


def find_backup_for_instance(records: list[BackupRecord],
                             instance_id: str) -> BackupRecord | None:
    return next((r for r in records if r.instance_id == instance_id), None)


def backup_dir_for(instance_id: str) -> Path:
    return fs.backups_root() / instance_id


def dir_size_bytes(path: str | Path) -> int:
    total = 0
    for item in Path(path).rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


def count_items(path: str | Path) -> int:
    return sum(1 for _ in Path(path).rglob("*"))


def format_size(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}" if unit != "B" else f"{num_bytes} B"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def format_when(iso_value: Optional[str]) -> str:
    """Zapis ISO jako data i godzina w formacie z Ustawień."""
    if not iso_value:
        return "-"
    try:
        return date_format.format_datetime(datetime.fromisoformat(iso_value))
    except ValueError:
        return iso_value


def _validate_data_path(path: Path) -> None:
    """Bezpiecznik ścieżki danych instancji (jak w starym projekcie)."""
    home = Path.home().resolve(strict=False)
    if path in {Path("/").resolve(strict=False), home} or len(path.parts) < 3:
        raise ValueError(i18n_message("backups.error.unsafePath", {"path": str(path)}))


def _own_root() -> Path:
    return fs.backups_root().resolve(strict=False)


def _allowed_roots() -> list[Path]:
    """Folders under which a backup may be deleted: the current root and the
    legacy one (a backup that could not be migrated stays deletable)."""
    return [_own_root(), fs.legacy_modpacks_root().resolve(strict=False)]


def create_backup_from_instance(
    instance,
    *,
    progress_cb: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
) -> BackupRecord:
    """Pełna KOPIA katalogu danych instancji do backups/<instance_id>.
    Instancja pozostaje nietknięta. Blokada: ta instancja ma już kopię."""
    data_path = instance.data_path
    if data_path is None:
        raise ValueError(i18n_message("backups.error.defaultInstance"))
    data_path = data_path.expanduser().resolve(strict=False)
    _validate_data_path(data_path)

    records = load_backups()
    if find_backup_for_instance(records, instance.instance_id):
        raise FileExistsError(i18n_message("backups.error.alreadyExists", {
            "name": instance.name
        }))

    dest = backup_dir_for(instance.instance_id)
    if dest.exists():
        # połówka po przerwanej kopii (nie ma jej w rejestrze) - zaczynamy od nowa
        remove_tree_with_progress(dest, cancel_event=cancel_event)
    dest.mkdir(parents=True, exist_ok=False)

    copy_tree_with_progress(data_path, dest, progress_cb=progress_cb,
                            cancel_event=cancel_event)
    _capture_game_settings(instance.instance_id)

    record = BackupRecord(
        instance_id=instance.instance_id,
        instance_name=instance.name,
        data_dir=instance.data_dir,
        flags={
            "noeos": instance.flag_noeos,
            "noeac": instance.flag_noeac,
            "skip_news_screen": instance.flag_skip_news_screen,
            "skip_intro": instance.flag_skip_intro,
        },
        game_branch=str(instance.game_branch or ""),
        proton_path=instance.proton_path,
        executable=instance.executable,
        state=instance_state(instance),
        # po opisie launcher rozpoznaje instancje Overhaul - musi przetrwać
        description=instance.description,
        path=str(dest),
        created_at=datetime.now().isoformat(timespec="seconds"),
        updated_at=datetime.now().isoformat(timespec="seconds"),
        item_count=count_items(dest),
        size_bytes=dir_size_bytes(dest),
    )
    records.append(record)
    save_backups(records)
    return record


def update_backup_from_instance(
    record: BackupRecord,
    instance,
    *,
    progress_cb: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
) -> BackupRecord:
    """Odświeża kopię bieżącym stanem instancji: usuwa starą zawartość
    kopii i kopiuje pełny stan katalogu danych (1:1)."""
    data_path = instance.data_path
    if data_path is None:
        raise ValueError(i18n_message("backups.error.noDataDirectory"))
    data_path = data_path.expanduser().resolve(strict=False)
    _validate_data_path(data_path)

    dest = Path(record.path)
    # najpierw nowa kopia obok: przerwana aktualizacja nie niszczy starej
    fresh = dest.with_name(dest.name + ".new")
    if fresh.exists():
        remove_tree_with_progress(fresh, cancel_event=cancel_event)
    fresh.mkdir(parents=True)
    copy_tree_with_progress(data_path, fresh, progress_cb=progress_cb,
                            cancel_event=cancel_event)
    # podmiana przez zmianę nazw: w każdej chwili istnieje jedna cała kopia
    stale = dest.with_name(dest.name + ".old")
    if stale.exists():
        remove_tree_with_progress(stale, cancel_event=cancel_event)
    if dest.exists():
        dest.rename(stale)
    fresh.rename(dest)
    if stale.exists():
        remove_tree_with_progress(stale, progress_cb=progress_cb,
                                  cancel_event=cancel_event)

    _capture_game_settings(instance.instance_id)

    records = load_backups()
    record.item_count = count_items(dest)
    record.size_bytes = dir_size_bytes(dest)
    record.state = instance_state(instance)
    record.description = instance.description
    record.updated_at = datetime.now().isoformat(timespec="seconds")
    records = [r for r in records if r.instance_id != record.instance_id]
    records.append(record)
    save_backups(records)
    return record


def restore_backup(record: BackupRecord, *,
                   progress_cb: Optional[ProgressCallback] = None,
                   cancel_event: Optional[threading.Event] = None):
    """Przywraca kopię 1:1: usuwa WSZYSTKO z katalogu danych instancji
    (bez whitelist!) i kopiuje zawartość kopii. Jeśli instancja została
    usunięta - jest ODTWARZANA 1:1 z zapisanych metadanych
    (ten sam instance_id, nazwa, katalog danych i flagi).
    Zwraca instancję docelową."""
    from backend import instances as inst_mod
    from backend.instances import Instance

    source = Path(record.path).expanduser().resolve(strict=False)
    if not source.is_dir():
        raise FileNotFoundError(i18n_message("backups.error.folderMissing", {"path": str(source)}))

    instances = inst_mod.load_instances()
    target = inst_mod.find_instance(instances, record.instance_id)

    # przywracanie czyści folder: nie wolno, gdy używa go inna instancja
    folder = inst_mod.normalize_data_dir(target.data_dir if target else record.data_dir)
    for other in instances:
        if other.instance_id != record.instance_id and folder \
                and inst_mod.normalize_data_dir(other.data_dir) == folder:
            raise ValueError(i18n_message("backups.error.folderUsed", {"name": other.name}))

    if target is None:
        # instancja usunięta - odtworzenie 1:1 z metadanych kopii
        flags = record.flags or {}
        target = Instance(
            instance_id=record.instance_id,
            name=record.instance_name,
            data_dir=record.data_dir,
            flag_noeos=bool(flags.get("noeos", True)),
            flag_skip_news_screen=bool(flags.get("skip_news_screen", True)),
            flag_skip_intro=bool(flags.get("skip_intro", True)),
            flag_noeac=bool(flags.get("noeac", False)),
            created_at=(record.state or {}).get("created_at") or record.created_at,
            description=record.description,
            game_branch=record.game_branch,
            proton_path=record.proton_path,
            executable=record.executable,
            favorite=bool((record.state or {}).get("favorite", False)),
        )
        instances.append(target)
        inst_mod.save_instances(instances)

    data_path = target.data_path
    if data_path is None:
        raise ValueError(i18n_message("backups.error.restoreNoDataDirectory"))
    data_path = data_path.expanduser().resolve(strict=False)
    _validate_data_path(data_path)
    data_path.mkdir(parents=True, exist_ok=True)

    grand_total = max(1, count_files(data_path) + count_files(source))

    def remove_cb(done: int, _t: int, label: str) -> None:
        if progress_cb:
            progress_cb(done, grand_total, i18n_message("backups.progress.cleaning", {"name": label}))

    def copy_cb(done: int, _t: int, label: str) -> None:
        if progress_cb:
            progress_cb(remove_total + done, grand_total, i18n_message("backups.progress.restoring", {"name": label}))

    remove_total = count_files(data_path)
    grand_total = max(1, remove_total + count_files(source))

    for child in sorted(data_path.iterdir(), key=lambda p: p.name.lower()):
        remove_tree_with_progress(child, progress_cb=remove_cb,
                                  cancel_event=cancel_event)

    copy_tree_with_progress(source, data_path, progress_cb=copy_cb,
                            cancel_event=cancel_event)
    # lista włączonych modów musi pasować do przywróconych dowiązań w Mods
    apply_instance_state(record.instance_id, record.state)
    from backend import game_settings_backup
    game_settings_backup.stage_restore(record.instance_id)
    if progress_cb:
        progress_cb(grand_total, grand_total, i18n_message("fileops.done"))
    return target


def _signature(root: Path) -> dict:
    """Ścieżka -> cel dowiązania albo (rozmiar, czas modyfikacji). Kopiowanie
    zachowuje czas, więc równe sygnatury to niezmienione pliki - bez czytania
    gigabajtów."""
    found: dict = {}
    for folder, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            path = os.path.join(folder, name)
            key = os.path.relpath(path, root)
            if os.path.islink(path):
                found[key] = os.readlink(path)
            elif os.path.isdir(path):
                found[key] = None
            else:
                info = os.stat(path)
                found[key] = (info.st_size, info.st_mtime_ns)
    return found


def matches_instance(record: BackupRecord, instance) -> bool:
    """Czy przywrócenie niczego by nie zmieniło."""
    if instance is None or instance.data_path is None:
        return False
    data, copy = Path(instance.data_path), Path(record.path)
    if not data.is_dir() or not copy.is_dir():
        return False
    if record.state is not None:
        current = instance_state(instance)
        if any(current[key] != sorted(record.state.get(key) or []) for key in ("included", "excluded")):
            return False
    try:
        return _signature(data) == _signature(copy)
    except OSError:
        return False


def backup_contents(record: BackupRecord) -> dict:
    """Spis zawartości kopii (tylko odczyt): mody, zapisy gry i foldery."""
    root = Path(record.path)
    if not root.is_dir():
        raise FileNotFoundError(i18n_message("backups.error.folderMissing", {"path": str(root)}))

    def children(folder: Path) -> list[Path]:
        try:
            return sorted(folder.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            return []

    mods = []
    for entry in children(root / "Mods"):
        linked = entry.is_symlink()
        if not linked and not entry.is_dir():
            continue
        info = find_modinfo(entry) if entry.is_dir() else None
        data = parse_modinfo(info) if info else {}
        mods.append({
            "name": data.get("display_name") or data.get("mod_name") or entry.name,
            "version": data.get("version", ""),
            "folder": entry.name,
            "linked": linked,
            "broken": linked and not entry.exists(),
            "size": "" if linked else format_size(dir_size_bytes(entry)),
        })

    saves = []
    for world in children(root / "Saves"):
        for game in children(world) if world.is_dir() else []:
            if not game.is_dir():
                continue
            files = [f for f in game.rglob("*") if f.is_file()]
            when = max((f.stat().st_mtime for f in files), default=game.stat().st_mtime)
            saves.append({
                "world": world.name,
                "name": game.name,
                "size": format_size(sum(f.stat().st_size for f in files)),
                "when": date_format.format_datetime(datetime.fromtimestamp(when)),
            })

    # Światy leżą w GeneratedWorlds/ (losowe) albo w Worlds/ moda; świat
    # wbudowany w grę nie jest częścią danych instancji
    found: dict[str, tuple[Path, str]] = {}
    for world in children(root / "GeneratedWorlds"):
        if world.is_dir():
            found[world.name] = (world, "")
    for entry in children(root / "Mods"):
        for world in children(entry / "Worlds") if entry.is_dir() else []:
            if world.is_dir():
                found.setdefault(world.name, (world, entry.name))
    used = {save["world"] for save in saves}
    worlds = []
    for name in sorted(used | set(found), key=lambda n: (n not in used, n.casefold())):
        path, mod = found.get(name, (None, ""))
        if path is None:
            builtin = name == "Navezgane" or name.startswith("Pregen")
            source = "game" if builtin else "missing"
        else:
            source = "mod" if mod else "generated"
        worlds.append({
            "name": name,
            "source": source,
            "mod": mod,
            "used": name in used,
            "size": format_size(dir_size_bytes(path)) if path else "",
        })

    folders = [{"name": entry.name, "size": format_size(dir_size_bytes(entry))}
               for entry in children(root) if entry.is_dir() and not entry.is_symlink()]

    return {
        "mods": mods,
        "saves": saves,
        "worlds": worlds,
        "folders": folders,
        "branch": record.game_branch,
        "proton": Path(record.proton_path).parent.name if record.proton_path else "",
    }


def delete_backup(record: BackupRecord, *,
                  progress_cb: Optional[ProgressCallback] = None,
                  cancel_event: Optional[threading.Event] = None) -> None:
    path = Path(record.path).expanduser().resolve(strict=False)
    if path.exists():
        if any(path == root for root in _allowed_roots()) or not any(
                root in path.parents for root in _allowed_roots()):
            raise ValueError(i18n_message("backups.error.outsideRoot", {"path": str(path)}))
        remove_tree_with_progress(path, progress_cb=progress_cb,
                                  cancel_event=cancel_event)
    records = [r for r in load_backups() if r.instance_id != record.instance_id]
    save_backups(records)
    from backend import game_settings_backup
    game_settings_backup.forget(record.instance_id)


def migrate_legacy_layout() -> int:
    """One-time move of backup folders from modpacks/<id> to backups/<id>.

    * every record whose folder lives in the legacy root is moved (a plain
      rename on the same filesystem - instant, no copying) and its ``path``
      is rewritten; the records file is saved after each move, so an
      interrupted run simply continues next time;
    * a folder that was already moved (record still points to the old path)
      is repointed;
    * nothing is overwritten: if backups/<id> already exists the record is
      left untouched and a warning is logged;
    * the legacy folder is removed only if it ends up empty - anything that
      is not a known backup stays where it is.

    Returns the number of folders moved. Never raises.
    """
    try:
        legacy = fs.legacy_modpacks_root()
        new_root = fs.backups_root()
        legacy_res = legacy.resolve(strict=False)
        records = load_backups()
        moved = 0
        for record in records:
            target = new_root / record.instance_id
            current = Path(record.path).expanduser() if record.path else legacy / record.instance_id
            current_res = current.resolve(strict=False)
            if current_res == target.resolve(strict=False):
                continue                                   # already migrated
            if current_res.parent != legacy_res:
                continue                                   # custom location: leave alone
            if current.is_dir():
                if target.exists():
                    logger.warning("Backup migration skipped for %s: %s already exists",
                                   record.instance_id, target)
                    continue
                new_root.mkdir(parents=True, exist_ok=True)
                try:
                    os.rename(current, target)
                except OSError as exc:
                    logger.warning("Backup migration skipped for %s: cannot move %s -> %s (%s)",
                                   record.instance_id, current, target, exc)
                    continue
                moved += 1
                logger.info("Moved backup %s -> %s", current, target)
            elif not target.is_dir():
                continue                                   # folder missing everywhere
            record.path = str(target)                      # moved now or in an earlier run
            save_backups(records)
        try:
            legacy.rmdir()                                 # succeeds only when empty
            logger.info("Removed empty legacy backup folder %s", legacy)
        except OSError:
            pass
        return moved
    except Exception:  # noqa: BLE001 - startup migration must never break the app
        logger.exception("Backup folder migration failed")
        return 0
