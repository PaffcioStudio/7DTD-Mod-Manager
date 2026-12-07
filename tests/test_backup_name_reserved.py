"""Przywrócenie kopii nie może skasować innej instancji w tym samym folderze."""
from pathlib import Path

import pytest

from backend import instances as inst_mod
from backend import modpacks


def test_deleted_instance_keeps_its_name_and_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(inst_mod, "find_game_processes", lambda: [])
    data = tmp_path / "data"
    (data / "Saves").mkdir(parents=True)
    old = inst_mod.Instance(instance_id="old", name="NordArmy", data_dir=str(data))
    inst_mod.save_instances([old])
    record = modpacks.create_backup_from_instance(old)
    # dopóki instancja istnieje, kopia niczego nie rezerwuje przed nią samą
    assert inst_mod.validate_instance_name("NordArmy", [old], current_id="old") is None
    inst_mod.delete_instance([old], "old", remove_data=True)

    assert "nameReservedByBackup" in inst_mod.validate_instance_name("nordarmy", [])
    assert "dataPathReservedByBackup" in inst_mod.validate_instance_data_dir(str(data), [])

    # instancja założona w tym folderze przed zabezpieczeniem: przywracanie odmawia
    squatter = inst_mod.Instance(instance_id="new", name="Inna", data_dir=str(data))
    inst_mod.save_instances([squatter])
    (data / "zapis-nowej").parent.mkdir(parents=True, exist_ok=True)
    (data / "zapis-nowej").write_text("x")
    with pytest.raises(ValueError, match="folderUsed"):
        modpacks.restore_backup(record)
    assert (data / "zapis-nowej").is_file()

    modpacks.delete_backup(record)
    assert inst_mod.validate_instance_name("NordArmy", [squatter]) is None
