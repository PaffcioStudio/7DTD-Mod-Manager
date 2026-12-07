"""Kopia zapasowa zgłasza postęp: zawsze początek i koniec, środek dławiony."""
from backend.modpack_manager import ModpackManager


class _Signal:
    def __init__(self):
        self.calls = []

    def emit(self, *args):
        self.calls.append(args)


def test_progress_is_throttled_but_keeps_first_and_last_step():
    fake = type("Fake", (), {})()
    fake._progressed = _Signal()
    report = ModpackManager._progress_callback(fake)
    report(0, 1000, "__I18N__:fileops.preparing|{}")
    for done in range(1, 1001):
        report(done, 1000, f"plik{done}")
    assert fake._progressed.calls[0] == (0, 1000, "")
    assert fake._progressed.calls[-1] == (1000, 1000, "plik1000")
    assert len(fake._progressed.calls) < 100


def test_copy_keeps_directory_links(tmp_path):
    from backend import fileops

    library = tmp_path / "lib" / "ModA"
    library.mkdir(parents=True)
    (library / "ModInfo.xml").write_text("x")
    mods = tmp_path / "src" / "Mods"
    mods.mkdir(parents=True)
    (mods / "ModA").symlink_to(library, target_is_directory=True)
    steps = []
    fileops.copy_tree_with_progress(tmp_path / "src", tmp_path / "dst",
                                    progress_cb=lambda *a: steps.append(a))
    copied = tmp_path / "dst" / "Mods" / "ModA"
    assert copied.is_symlink() and copied.resolve() == library.resolve()
    assert steps[-1][0] == steps[-1][1] == 1
    # sprzątnięcie kopii nie rusza zawartości Biblioteki
    fileops.remove_tree_with_progress(tmp_path / "dst")
    assert (library / "ModInfo.xml").is_file()


def test_backup_dates_are_day_month_year():
    from backend import modpacks

    assert modpacks.format_when("2026-12-07T14:20:58") == "07.12.2026 14:20"


def test_backup_contents_lists_mods_saves_and_links(tmp_path):
    from backend import modpacks

    mod = tmp_path / "backup" / "Mods" / "ModA"
    mod.mkdir(parents=True)
    (mod / "ModInfo.xml").write_text(
        '<xml><Name value="ModA"/><DisplayName value="Mod A"/><Version value="1.2"/></xml>')
    (tmp_path / "backup" / "Mods" / "Gone").symlink_to(tmp_path / "nowhere")
    save = tmp_path / "backup" / "Saves" / "Navezgane" / "MojaGra"
    save.mkdir(parents=True)
    (save / "main.ttw").write_bytes(b"abc")
    record = type("R", (), {"path": str(tmp_path / "backup"), "game_branch": "v1.4", "proton_path": ""})()
    contents = modpacks.backup_contents(record)
    assert [(m["name"], m["linked"], m["broken"]) for m in contents["mods"]] == [
        ("Gone", True, True), ("Mod A", False, False)]
    assert contents["saves"][0]["name"] == "MojaGra" and contents["saves"][0]["world"] == "Navezgane"
    assert {f["name"] for f in contents["folders"]} == {"Mods", "Saves"}
    assert contents["worlds"] == [{"name": "Navezgane", "source": "game", "mod": "", "used": True, "size": ""}]


def test_update_all_refreshes_only_changed_backups(tmp_path, monkeypatch):
    import threading
    from pathlib import Path
    from types import SimpleNamespace

    from backend import instances as inst_mod
    from backend import modpack_manager, modpacks

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(modpack_manager, "is_game_running", lambda: False)
    made = []
    for ident in ("a", "b"):
        data = tmp_path / ident
        data.mkdir()
        (data / "plik").write_text("stare")
        made.append(inst_mod.Instance(instance_id=ident, name=ident.upper(), data_dir=str(data)))
        inst_mod.save_instances(made)
        modpacks.create_backup_from_instance(made[-1])
    (tmp_path / "b" / "nowy").write_text("x")

    class _Now:
        def __init__(self, target, daemon=True):
            self.start = target

    monkeypatch.setattr(threading, "Thread", _Now)
    finished = []
    profiles = SimpleNamespace(get_instance=lambda i: inst_mod.find_instance(made, i))
    manager = modpack_manager.ModpackManager(profiles, SimpleNamespace(toastKey=lambda *a: None))
    manager.operationFinished.connect(lambda _i, summary: finished.append(summary))
    manager.updateAllBackups()
    assert finished and '"count": 1' in finished[0]
    records = {r.instance_id: r for r in modpacks.load_backups()}
    assert Path(records["b"].path, "nowy").is_file()
    assert all(modpacks.matches_instance(records[i.instance_id], i) for i in made)
