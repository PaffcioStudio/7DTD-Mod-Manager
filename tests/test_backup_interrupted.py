"""Launcher ubity w trakcie kopii: sprzątanie i komunikat po starcie."""
from pathlib import Path

from backend import instances as inst_mod
from backend import modpacks


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    data = tmp_path / "data"
    data.mkdir()
    (data / "plik").write_text("nowy")
    instance = inst_mod.Instance(instance_id="i1", name="Proba", data_dir=str(data))
    inst_mod.save_instances([instance])
    return instance


def test_half_made_backup_is_removed_and_reported(tmp_path, monkeypatch):
    instance = _setup(tmp_path, monkeypatch)
    half = modpacks.backup_dir_for("i1")
    half.mkdir(parents=True)
    (half / "polowka").write_text("x")
    modpacks.mark_operation("create", "i1", "Proba")
    assert modpacks.recover_interrupted() == {"operation": "create", "name": "Proba"}
    assert not half.exists() and modpacks.recover_interrupted() is None
    assert Path(modpacks.create_backup_from_instance(instance).path, "plik").is_file()


def test_interrupted_update_keeps_the_old_copy(tmp_path, monkeypatch):
    instance = _setup(tmp_path, monkeypatch)
    record = modpacks.create_backup_from_instance(instance)
    dest = Path(record.path)
    # zginął między zmianą nazw: stara kopia stoi pod .old, nowej brak
    dest.rename(dest.with_name(dest.name + ".old"))
    modpacks.mark_operation("update", "i1", "Proba")
    assert modpacks.recover_interrupted()["operation"] == "update"
    assert (dest / "plik").is_file() and not dest.with_name(dest.name + ".old").exists()
    modpacks.update_backup_from_instance(modpacks.load_backups()[0], instance)
    assert (dest / "plik").is_file() and not dest.with_name(dest.name + ".new").exists()
