"""Ustawienia gry przetrwają usunięcie instancji razem z prefiksem."""
from pathlib import Path

from backend import game_prefs, game_process, game_settings_backup

SECTION = [
    '"OptionsGfxVsync_h2209865437"=dword:00000000',
    '"Controls_h123"=hex:51,6b,6c,\\',
    '  4f,52,41',
    '"OptionsMusicVolumeLevel_h1"=hex(4):00,00,00,00,00,00,e0,3f',
]


def _prefix(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    root = game_process.instance_compat_root("v3.4.0", "i1")
    (root / "pfx").mkdir(parents=True)
    (root / "pfx" / "user.reg").write_text(
        "WINE REGISTRY\n\n[Software\\\\The Fun Pimps\\\\7 Days To Die] 17\n#time=1\n"
        + "\n".join(SECTION) + "\n\n[Software\\\\Inne] 1\n\"x\"=dword:1\n", encoding="utf-8")
    return root


def test_whole_section_survives_deleting_the_prefix(tmp_path, monkeypatch):
    root = _prefix(tmp_path, monkeypatch)
    game_prefs.write_marker(root, game_prefs.Plan({}, 60))
    assert game_settings_backup.capture("i1")
    game_process.instance_compat_dir("i1").rename(tmp_path / "skasowany")
    assert not game_settings_backup.capture("i1")           # brak prefiksu nie kasuje zapisu
    assert game_settings_backup.stage_restore("i1") == 1
    staged = (root / game_settings_backup.RESTORE_FILE).read_bytes()
    assert staged == game_settings_backup.to_reg_file(SECTION)
    assert game_prefs.frame_rate_env(root) == {"DXVK_FRAME_RATE": "60"}
    game_settings_backup.forget("i1")
    assert game_settings_backup.stage_restore("i1") == 0


def test_existing_game_settings_are_never_overwritten(tmp_path, monkeypatch):
    root = _prefix(tmp_path, monkeypatch)
    game_settings_backup.capture("i1")
    assert game_settings_backup.stage_restore("i1") == 0
    assert not (root / game_settings_backup.RESTORE_FILE).exists()


def test_defaults_are_not_written_over_restored_settings(tmp_path, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    root = game_process.instance_compat_root("v3.4.0", "i1")
    root.mkdir(parents=True)
    (root / game_settings_backup.RESTORE_FILE).write_bytes(game_settings_backup.to_reg_file(SECTION))
    imported = []
    # Wine nie zdążył zapisać user.reg: po imporcie prefiks nadal wygląda na świeży
    monkeypatch.setattr(game_process.subprocess, "run",
                        lambda cmd, **kw: imported.append(cmd[-1]) or SimpleNamespace(returncode=0))
    game_process._apply_first_start_preferences(
        root, "v3.4.0", tmp_path, tmp_path / "proton", {})
    assert len(imported) == 1 and imported[0].endswith(game_settings_backup.RESTORE_FILE)
    assert not (root / game_settings_backup.RESTORE_FILE).exists()
