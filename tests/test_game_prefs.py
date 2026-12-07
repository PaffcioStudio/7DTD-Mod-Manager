"""Domyślne ustawienia gry: klucze jak w prawdziwych prefiksach i zasada
"tylko przed pierwszym startem"."""
from pathlib import Path

import pytest

from backend import game_prefs, game_process


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def plan_for(branch, **overrides):
    return game_prefs.build_plan(game_prefs.detect_family(branch),
                                 {**game_prefs.DEFAULTS, **overrides})


@pytest.mark.parametrize("name, expected", [
    # hashe odczytane z rejestru gry
    ("OptionsGfxVsync", "OptionsGfxVsync_h2209865437"),
    ("OptionsGfxLimitFpsInGame", "OptionsGfxLimitFpsInGame_h2206560629"),
    ("OptionsTempCelsius", "OptionsTempCelsius_h888255503"),
    ("OptionsVoiceChatEnabled", "OptionsVoiceChatEnabled_h771384600"),
    ("DiscordDisabled", "DiscordDisabled_h2080590481"),
    ("DiscordSettings", "DiscordSettings_h1795906148"),
    ("LastGameResetRevision", "LastGameResetRevision_h327795943"),
    ("OptionsGfxResetRevision", "OptionsGfxResetRevision_h1319860874"),
])
def test_registry_names(name, expected):
    assert game_prefs.key_name(name) == expected


@pytest.mark.parametrize("branch", ["alpha20.7", "alpha21.2"])
def test_alpha_has_no_ingame_limit_or_discord(branch):
    plan = plan_for(branch)
    assert {k: v for k, v in plan.values.items() if k not in game_prefs._HIGH_GRAPHICS
            and k not in ("OptionsGfxAASharpness", "OptionsGfxShadowDistance",
                          "OptionsGfxUMATexQuality")} == {
        "OptionsGfxVsync": 0, "OptionsTempCelsius": 1, "OptionsVoiceChatEnabled": 0,
        "LastGameResetRevision": 13, "OptionsGfxResetRevision": 3,
    }
    assert plan.dxvk_frame_rate == 60


def test_versions_1_and_2():
    one, two = plan_for("v1.4"), plan_for("v2.6")
    assert not any(k.startswith("Discord") for k in one.values)
    assert b'"DiscordDisabled":true' in two.values["DiscordSettings"]
    assert two.values["DiscordSettings"].endswith(b"\0")
    for plan in (one, two):
        assert plan.dxvk_frame_rate == 60
        assert plan.values["OptionsGfxResetRevision"] == 4
        assert "OptionsGfxLimitFpsInGame" not in plan.values


@pytest.mark.parametrize("branch", ["v3.3.0", "v3.4.0"])
def test_version_3_uses_the_ingame_limit(branch):
    plan = plan_for(branch)
    assert plan.values["OptionsGfxLimitFpsInGame"] == 60
    assert plan.values["DiscordDisabled"] == 1
    assert plan.values["DiscordFirstTimeInfoShown"] == 1
    assert plan.dxvk_frame_rate == 0


@pytest.mark.parametrize("branch", ["alpha5.0", "alpha17.4", "alpha19.6", "my-import"])
def test_untested_versions_are_left_alone(branch):
    assert not plan_for(branch)


def test_leave_everything_writes_nothing():
    assert not plan_for("v3.4.0", **{key: "leave" for key in game_prefs.DEFAULTS})


@pytest.mark.parametrize("branch", ["public", "latest_experimental", "steam"])
def test_unnumbered_branch_is_recognised_by_game_files(tmp_path, branch):
    assert game_prefs.detect_family(branch, tmp_path) is None
    assembly = tmp_path / "7DaysToDie_Data" / "Managed" / "Assembly-CSharp.dll"
    assembly.parent.mkdir(parents=True)
    assembly.write_bytes(b"x\0OptionsGfxLimitFpsInGame\0x")
    assert game_prefs.detect_family(branch, tmp_path) == game_prefs.GameFamily("v", 3)


def test_reg_file_format():
    raw = game_prefs.render_reg({"OptionsGfxVsync": 0, "DiscordSettings": b"{}\0"})
    assert raw.startswith(b"\xff\xfe")
    text = raw[2:].decode("utf-16-le")
    assert "[HKEY_CURRENT_USER\\Software\\The Fun Pimps\\7 Days To Die]\r\n" in text
    assert '"OptionsGfxVsync_h2209865437"=dword:00000000\r\n' in text
    assert '"DiscordSettings_h1795906148"=hex:7b,7d,00\r\n' in text


class Runner:
    def __init__(self, returncode=0):
        self.calls, self.returncode = [], returncode

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs))
        return type("Result", (), {"returncode": self.returncode})()


def apply(compat, branch="v3.4.0"):
    return game_process._apply_first_start_preferences(
        compat, branch, compat, Path("/proton"), {"WINEPREFIX": str(compat / "pfx")})


def mark_used(compat):
    (compat / "pfx").mkdir(parents=True, exist_ok=True)
    (compat / "pfx" / "user.reg").write_bytes(
        b"WINE REGISTRY Version 2\n[Software\\\\The Fun Pimps\\\\7 Days To Die] 1\n")


def test_used_prefix_is_never_touched(tmp_path, monkeypatch):
    runner = Runner()
    monkeypatch.setattr(game_process.subprocess, "run", runner)
    mark_used(tmp_path)
    before = (tmp_path / "pfx" / "user.reg").read_bytes()
    assert apply(tmp_path) == {}
    assert runner.calls == []
    assert (tmp_path / "pfx" / "user.reg").read_bytes() == before
    assert not (tmp_path / game_prefs.MARKER_NAME).exists()


def test_fresh_prefix_gets_one_import(tmp_path, monkeypatch):
    runner = Runner()
    monkeypatch.setattr(game_process.subprocess, "run", runner)
    assert apply(tmp_path) == {}
    command, kwargs = runner.calls[0]
    assert command[:4] == ["/proton", "run", "reg", "import"]
    assert command[4].startswith("Z:")
    assert kwargs["env"]["PROTON_LOG"] == "0"
    mark_used(tmp_path)
    apply(tmp_path)
    assert len(runner.calls) == 1


def test_old_version_keeps_its_frame_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(game_process.subprocess, "run", Runner())
    assert apply(tmp_path, "v1.4") == {"DXVK_FRAME_RATE": "60"}
    mark_used(tmp_path)
    # późniejsza zmiana ustawień launchera nie dotyka użytej instancji
    monkeypatch.setattr(game_prefs, "load_preferences",
                        lambda: {**game_prefs.DEFAULTS, "gameFpsLimit": "144"})
    assert apply(tmp_path, "v1.4") == {"DXVK_FRAME_RATE": "60"}


def test_failed_import_warns_and_leaves_no_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(game_process.subprocess, "run", Runner(returncode=1))
    assert apply(tmp_path) == {}
    assert not (tmp_path / game_prefs.MARKER_NAME).exists()
    assert "1" in game_process.consume_launch_warning()
    assert game_process.consume_launch_warning() == ""


def test_graphics_follow_what_the_clean_game_picks():
    assert "OptionsGfxQualityPreset" not in plan_for("alpha20.7").values
    assert plan_for("alpha21.2").values["OptionsGfxShadowDistance"] == 3
    assert "OptionsGfxShadowQuality" not in plan_for("alpha21.2").values
    assert "OptionsGfxSignQuality" not in plan_for("v2.6").values
    assert plan_for("v3.4.0").values["OptionsGfxSignQuality"] == 3
    assert "OptionsGfxQualityPreset" not in plan_for("v3.4.0", gameGraphics="medium").values


def test_without_vsync_the_game_still_picks_graphics_itself():
    values = plan_for("v3.4.0", gameVsync="leave").values
    assert values["LastGameResetRevision"] == 13
    assert "OptionsGfxResetRevision" not in values
    assert "OptionsGfxQualityPreset" not in values


def test_eula_is_opt_in():
    assert "EulaVersionAccepted" not in plan_for("v3.4.0").values
    assert plan_for("v3.4.0", gameAcceptEula="on").values["EulaVersionAccepted"] == 2
    assert "EulaVersionAccepted" not in plan_for("alpha21.2", gameAcceptEula="on").values


def test_floats_are_written_as_unity_doubles():
    text = game_prefs.render_reg({"OptionsGfxLODDistance": 0.75})[2:].decode("utf-16-le")
    assert "=hex(4):00,00,00,00,00,00,e8,3f" in text


def test_fps_counter_alone_writes_nothing():
    leave = {key: "leave" for key in game_prefs.DEFAULTS}
    assert not plan_for("v3.4.0", **{**leave, "gameShowFps": "on"})


def test_new_users_start_with_voice_chat_and_discord_off():
    assert game_prefs.DEFAULTS["gameVoiceChat"] == "off"
    assert game_prefs.DEFAULTS["gameDiscord"] == "off"
    assert game_prefs.DEFAULTS["gameAcceptEula"] == "off"
    assert game_prefs.DEFAULTS["gameShowFps"] == "off"


def test_extra_settings_are_untouched_by_default():
    values = plan_for("v3.4.0").values
    assert not {"OptionsGfxFOV", "OptionsMusicVolumeLevel", "OptionsLookSensitivity",
                "OptionsControlsResetRevision", "OptionsSubtitlesEnabled"} & set(values)


def test_audio_controls_and_fov_are_written_with_their_markers():
    values = plan_for("v2.6", gameFov="80", gameVolume="50", gameMusic="0",
                      gameMenuMusic="25", gameMouseSensitivity="0.75",
                      gameInvertMouse="on", gameSubtitles="off", gameVsync="leave").values
    assert values["OptionsGfxFOV"] == 80
    assert (values["OptionsOverallAudioVolumeLevel"], values["OptionsMusicVolumeLevel"],
            values["OptionsMenuMusicVolumeLevel"]) == (0.5, 0.0, 0.25)
    assert values["OptionsLookSensitivity"] == 0.75 and values["OptionsInvertMouse"] == 1
    assert values["OptionsSubtitlesEnabled"] == 0
    # bez tych znaczników gra przywróciłaby własne wartości
    assert values["OptionsControlsResetRevision"] == 7 and values["OptionsGfxResetRevision"] == 4


def test_alpha_uses_its_own_controls_marker():
    # z siódemką Alpha 21.2 zerowała czułość i oś myszy (sprawdzone w grze)
    assert plan_for("alpha21.2", gameInvertMouse="on").values["OptionsControlsResetRevision"] == 6
    assert plan_for("v3.4.0", gameInvertMouse="on").values["OptionsControlsResetRevision"] == 7


def test_alpha20_keeps_mouse_sensitivity_under_the_old_name():
    old = plan_for("alpha20.7", gameMouseSensitivity="0.75").values
    assert old["OptionsMouseSensitivity"] == 0.75 and "OptionsLookSensitivity" not in old
    assert old["OptionsControlsResetRevision"] == 6
    assert plan_for("alpha21.2", gameMouseSensitivity="0.75").values["OptionsLookSensitivity"] == 0.75
