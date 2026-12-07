"""Aktualizacja zachowuje poprzednią wersję moda i pozwala do niej wrócić."""
from pathlib import Path

from backend import library, library_ops, library_previous


def _mod(folder: Path, version: str) -> Path:
    folder.mkdir(parents=True)
    (folder / "ModInfo.xml").write_text(
        f'<xml><Name value="Probny"/><DisplayName value="Probny"/><Version value="{version}"/></xml>')
    return folder


def test_update_keeps_previous_version_and_restore_swaps(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    library_ops.import_mod_to_library(_mod(tmp_path / "src1" / "Probny", "1.0"))
    entry = library.load_library_entries()[0]
    library_ops.update_entry_content(entry.library_id, _mod(tmp_path / "src2" / "Probny", "2.0"))
    assert library_previous.versions() == {entry.library_id: "1.0"}

    restored = library_ops.restore_previous_version(entry.library_id)
    assert restored.version == "1.0" and restored.library_id == entry.library_id
    assert 'value="1.0"' in (restored.path / "ModInfo.xml").read_text()
    assert library_previous.versions() == {entry.library_id: "2.0"}
    assert library_ops.restore_previous_version(entry.library_id).version == "2.0"

    library_ops.remove_mods_from_library([library.load_library_entries()[0]])
    assert library_previous.versions() == {}


def test_restoring_older_version_brings_the_update_back(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    from backend import update_results

    update_results.after_restore("m", "3.2.9.2", "3.2.9.4")
    assert update_results.new_version_for(update_results.load(), "m", "3.2.9.2") == "3.2.9.4"
    update_results.after_restore("m", "3.2.9.4", "3.2.9.2")
    assert update_results.load() == {}
