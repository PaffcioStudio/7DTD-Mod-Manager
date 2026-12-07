"""Usunięta i przywrócona instancja zachowuje mody z Biblioteki."""
from pathlib import Path

from backend import instances as inst_mod
from backend import library, mod_activation, modpacks


def test_deleted_instance_comes_back_with_its_library_mods(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(inst_mod, "find_game_processes", lambda: [])
    mod = tmp_path / ".7dtd_modmanager" / "library" / "ModA"
    mod.mkdir(parents=True)
    (mod / "ModInfo.xml").write_text('<xml><Name value="ModA"/></xml>')
    data = tmp_path / "data"
    (data / "Mods").mkdir(parents=True)
    (data / "Mods" / "ModA").symlink_to(mod, target_is_directory=True)
    (data / "Saves").mkdir()
    (data / "Saves" / "zapis.ttw").write_bytes(b"x")
    instance = inst_mod.Instance(instance_id="i1", name="Proba", data_dir=str(data), favorite=True,
                                 description="Overhaul Proba", created_at="2026-01-02T03:04:05")
    inst_mod.save_instances([instance])
    activation = library.load_activation_state()
    activation.instance_inclusions["i1"] = {"lib-a"}
    library.save_activation_state(activation)

    record = modpacks.create_backup_from_instance(instance)
    inst_mod.delete_instance([instance], "i1", remove_data=True)
    assert "i1" not in library.load_activation_state().instance_inclusions
    assert not data.exists() and mod.is_dir() and Path(record.path).is_dir()

    restored = modpacks.restore_backup(modpacks.load_backups()[0])
    assert restored.favorite
    assert (restored.description, restored.created_at) == ("Overhaul Proba", "2026-01-02T03:04:05")
    assert library.load_activation_state().instance_inclusions["i1"] == {"lib-a"}
    assert (data / "Mods" / "ModA").is_symlink() and (data / "Saves" / "zapis.ttw").is_file()


def test_backup_matches_instance_until_something_changes(tmp_path, monkeypatch):
    import os

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    data = tmp_path / "data"
    (data / "Saves").mkdir(parents=True)
    (data / "Saves" / "zapis").write_bytes(b"abc")
    instance = inst_mod.Instance(instance_id="i2", name="Proba", data_dir=str(data))
    inst_mod.save_instances([instance])
    record = modpacks.create_backup_from_instance(instance)
    assert modpacks.matches_instance(record, instance)
    assert not modpacks.matches_instance(record, None)
    # ten sam rozmiar, inna treść: zdradza ją czas modyfikacji
    (data / "Saves" / "zapis").write_bytes(b"xyz")
    os.utime(data / "Saves" / "zapis", ns=(10, 10))
    assert not modpacks.matches_instance(record, instance)
    modpacks.restore_backup(record)
    assert modpacks.matches_instance(record, instance)
