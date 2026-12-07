"""Przed startem gry folder Mods instancji odpowiada temu, co pokazuje launcher."""
from backend import instances as inst
from backend.library import ActivationState, LibraryModEntry


def library(tmp_path, *names):
    entries = []
    for name in names:
        folder = tmp_path / "library" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "ModInfo.xml").write_text("<xml/>")
        entry = LibraryModEntry.__new__(LibraryModEntry)
        for key, value in (("library_id", name), ("folder_name", name)):
            object.__setattr__(entry, key, value)
        entries.append(entry)
    return entries


def setup(tmp_path, monkeypatch, *names):
    entries = library(tmp_path, *names)
    monkeypatch.setattr(LibraryModEntry, "path", property(lambda self: tmp_path / "library" / self.folder_name))
    instance = inst.Instance(instance_id="i1", name="t", data_dir=str(tmp_path / "data"))
    state = ActivationState()
    for entry in entries:
        state.set_global_enabled(entry.library_id, True)
    return instance, entries, state


def names(instance):
    return sorted(p.name for p in instance.mods_dir.iterdir() if not p.name.startswith("."))


def test_new_instance_gets_its_mods_and_second_launch_changes_nothing(tmp_path, monkeypatch):
    instance, entries, state = setup(tmp_path, monkeypatch, "A", "B")
    assert inst.sync_mods_before_launch(instance, entries, state)
    assert names(instance) == ["A", "B"]
    assert not inst.sync_mods_before_launch(instance, entries, state)


def test_disabled_and_removed_mods_disappear_manual_folder_stays(tmp_path, monkeypatch):
    instance, entries, state = setup(tmp_path, monkeypatch, "A", "B", "C")
    inst.sync_mods_before_launch(instance, entries, state)
    (instance.mods_dir / "Reczny").mkdir()
    state.set_global_enabled("B", False)
    import shutil
    shutil.rmtree(tmp_path / "library" / "C")                 # odinstalowany: zostaje zerwane dowiązanie
    remaining = [e for e in entries if e.folder_name != "C"]
    assert inst.sync_mods_before_launch(instance, remaining, state)
    assert names(instance) == ["A", "Reczny"]


def test_real_copy_of_a_mod_missing_from_library_is_kept(tmp_path, monkeypatch):
    instance, entries, state = setup(tmp_path, monkeypatch, "A", "B")
    inst.sync_mods_before_launch(instance, entries, state)
    copy = instance.mods_dir / "B"
    copy.unlink()
    copy.mkdir()                                              # jak po przywróceniu kopii zapasowej
    (copy / "ModInfo.xml").write_text("<xml/>")
    state.set_global_enabled("A", False)
    assert inst.sync_mods_before_launch(instance, entries[:1], state)
    assert names(instance) == ["B"] and (copy / "ModInfo.xml").is_file()
