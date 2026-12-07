"""Panel modów instancji: folder paczki o nazwie jak w Bibliotece to nadal paczka."""
from backend import library, profile_manager


class Entry:
    def __init__(self, library_id, folder):
        self.library_id, self.folder_name = library_id, folder
        self.display_name, self.version, self.description = folder, "1", ""
        self.source, self.path = "import", None


def test_pack_folder_is_not_reported_as_added(tmp_path, monkeypatch):
    mods = tmp_path / "Mods"
    (mods / "Quartz").mkdir(parents=True)                     # z paczki
    (tmp_path / "lib" / "Horns").mkdir(parents=True)
    (mods / "Horns").symlink_to(tmp_path / "lib" / "Horns")    # dodany przez launcher
    entries = [Entry("q", "Quartz"), Entry("h", "Horns")]
    monkeypatch.setattr(library, "load_library_entries", lambda: entries)
    monkeypatch.setattr(library, "load_activation_state",
                        lambda: type("S", (), {"is_enabled_for": lambda self, mod, i: mod == "h"})())
    monkeypatch.setattr(profile_manager.mod_favorites, "load", lambda: set())

    manager = type("M", (), {})()
    manager._instance = lambda _i: type("I", (), {"mods_dir": mods})()
    manager._mods = type("Mods", (), {
        "all_mods": lambda self: [type("Mod", (), {"id": "q"})()],
        "thumbnail_url": lambda self, _i: "",
        "_dependency_records": lambda self, *_a: [],
    })()
    result = {m["name"]: m for m in profile_manager.ProfileManager.instanceModStates(manager, "x")}

    assert set(result) == {"Quartz", "Horns"}          # Quartz nie dubluje się w Bibliotece
    assert result["Quartz"]["managed"] is False
    assert result["Horns"]["managed"] is True
