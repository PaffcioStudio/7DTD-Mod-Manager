"""Domyślne ustawienia gry wpisywane do świeżego prefiksu Proton.

Ustawienia 7 Days to Die to Unity PlayerPrefs w rejestrze Wine (sekcja
``Software\\The Fun Pimps\\7 Days To Die``). Launcher wpisuje wybrane opcje
TYLKO przed pierwszym startem prefiksu. Prefiks, w którym sekcja gry już
istnieje, nie jest nigdy modyfikowany.

Klucze potwierdzone w grze (07.12.2026) na alpha20.7, alpha21.2, 1.4, 2.6,
3.3.0 i 3.4.0 - przestawienie opcji w menu i porównanie rejestru:

===================  ===============================  ====================
opcja                klucz                            wersje
===================  ===============================  ====================
vsync                OptionsGfxVsync                  wszystkie
temperatura (1 = C)  OptionsTempCelsius               wszystkie
czat głosowy         OptionsVoiceChatEnabled          wszystkie
limit FPS            OptionsGfxLimitFpsInGame         3.x
kąt widzenia         OptionsGfxFOV                    wszystkie
głośność ogólna      OptionsOverallAudioVolumeLevel   wszystkie
muzyka (gra, menu)   Options[Menu]MusicVolumeLevel    wszystkie
czułość myszy        OptionsMouseSensitivity          alpha20
czułość myszy        OptionsLookSensitivity           alpha21+
odwrócona oś         OptionsInvertMouse               wszystkie
napisy               OptionsSubtitlesEnabled          alpha21+
Discord              DiscordSettings (JSON)           2.x
Discord              DiscordDisabled                  3.x
===================  ===============================  ====================

Znaczniki rewizji: bez nich gra uznaje prefiks za nowy i przywraca ustawienia
domyślne (GameOptionsReset), nadpisując to, co wpisał launcher.

Wersje bez limitu FPS w grze (przed 3.0) dostają ``DXVK_FRAME_RATE``. Wartość
zapamiętuje plik znacznika w katalogu prefiksu, więc późniejsza zmiana
ustawień launchera nie dotyka instancji, które już były uruchamiane.

Starszych wersji niż alpha20 nie sprawdzono - zostają bez zmian.
Pełny opis testów i kluczy jest w lokalnych notatkach (docs/, poza GitHubem).
"""

from __future__ import annotations

import json
import logging
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

from services import filesystem_service as fs

logger = logging.getLogger(__name__)

DEFAULTS: dict[str, object] = {
    "gameVsync": "off",
    "gameFpsLimit": "60",
    "gameTemperature": "celsius",
    "gameVoiceChat": "off",
    "gameDiscord": "off",
    "gameGraphics": "high",    # działa tylko razem z wpisywanym vsync
    "gameAcceptEula": "off",   # akceptacja licencji wymaga świadomej zgody
    "gameShowFps": "off",      # nakładka DXVK, przy KAŻDYM starcie
    # te domyślnie nie ruszają niczego - gracz włącza je sam
    "gameFov": "leave",
    "gameVolume": "leave",
    "gameMusic": "leave",
    "gameMenuMusic": "leave",
    "gameMouseSensitivity": "leave",
    "gameInvertMouse": "leave",
    "gameSubtitles": "leave",
}
_PERCENT = ("leave", "0", "25", "50", "75", "100")
# "leave" = launcher nie wpisuje tej opcji, zostaje domyślna z gry
CHOICES: dict[str, tuple[str, ...]] = {
    "gameVsync": ("leave", "off", "on"),
    "gameFpsLimit": ("leave", "30", "60", "90", "120", "144"),
    "gameTemperature": ("leave", "celsius", "fahrenheit"),
    "gameVoiceChat": ("leave", "off", "on"),
    "gameDiscord": ("leave", "off"),
    "gameGraphics": ("high", "medium"),
    "gameAcceptEula": ("off", "on"),
    "gameShowFps": ("off", "on"),
    "gameFov": ("leave", "65", "70", "75", "80", "85"),
    "gameVolume": _PERCENT,
    "gameMusic": _PERCENT,
    "gameMenuMusic": _PERCENT,
    "gameMouseSensitivity": ("leave", "0.25", "0.50", "0.75", "1.00"),
    "gameInvertMouse": ("leave", "off", "on"),
    "gameSubtitles": ("leave", "off", "on"),
}
_VOLUME_KEYS = {
    "gameVolume": "OptionsOverallAudioVolumeLevel",
    "gameMusic": "OptionsMusicVolumeLevel",
    "gameMenuMusic": "OptionsMenuMusicVolumeLevel",
}

MARKER_NAME = "modmanager-first-start.json"
_REG_KEY = "HKEY_CURRENT_USER\\Software\\The Fun Pimps\\7 Days To Die"
_USER_REG_SECTION = b"[Software\\\\The Fun Pimps\\\\7 Days To Die]"
_GAME_RESET_REVISION = 13
_FPS_LIMIT_PROBE = b"\0OptionsGfxLimitFpsInGame\0"
# wersja EULA z 31.05.2025; gdy wydawca ją zmieni, gra zapyta ponownie
_EULA_VERSION = 2

# Preset "Wysoka" (3): wartości, które czysta gra sama zapisała na RTX 3060.
# Potrzebne, bo przy wpisanym vsync gra pomija własny dobór grafiki i zostaje
# na wartościach średnich.
_HIGH_GRAPHICS: dict[str, int | float] = {
    "OptionsGfxQualityPreset": 3, "OptionsGfxAA": 4,
    "OptionsGfxGrassDistance": 3, "OptionsGfxLODDistance": 0.75,
    "OptionsGfxReflectQuality": 2, "OptionsGfxSSReflections": 2,
    "OptionsGfxTexFilter": 2, "OptionsGfxTexQuality": 0,
    "OptionsGfxWaterPtlLimiter": 0.75,
}

# 2.x trzyma Discorda w jednym JSON-ie; zapis taki, jaki robi sama gra po
# wyłączeniu integracji w menu (bez tokenów konta).
_DISCORD_V2_OFF = {
    "DiscordFirstTimeInfoShown": True, "DiscordDisabled": True,
    "LastAccountType": 0, "AccessToken": None, "RefreshToken": None,
    "selectedOutputDevice": "default", "selectedInputDevice": "default",
    "outputVolume": 100, "inputVolume": 100, "voiceModePtt": False,
    "voiceVadModeAuto": True, "voiceVadThreshold": -60, "dmPrivacyMode": True,
    "autoJoinVoiceMode": 0, "SelectedOutputDevice": "default",
    "SelectedInputDevice": "default", "OutputVolume": 100, "InputVolume": 100,
    "VoiceModePtt": False, "VoiceVadModeAuto": True, "VoiceVadThreshold": -60,
    "DmPrivacyMode": True, "AutoJoinVoiceMode": 0,
}


@dataclass(frozen=True)
class GameFamily:
    line: str    # "alpha" | "v"
    major: int

    @property
    def supported(self) -> bool:
        return self.major >= (20 if self.line == "alpha" else 1)

    @property
    def gfx_reset_revision(self) -> int:
        return 3 if self.line == "alpha" else 4

    @property
    def controls_reset_revision(self) -> int:
        return 6 if self.line == "alpha" else 7

    @property
    def mouse_sensitivity_key(self) -> str:
        # Alpha 20 trzyma czułość pod starą nazwą (sprawdzone w grze)
        old = self.line == "alpha" and self.major < 21
        return "OptionsMouseSensitivity" if old else "OptionsLookSensitivity"

    @property
    def has_fps_limit(self) -> bool:
        return self.line == "v" and self.major >= 3

    @property
    def has_eula(self) -> bool:
        return self.line == "v"

    def high_graphics(self) -> dict[str, int | float]:
        if self.line == "alpha":
            if self.major < 21:
                return {}  # czysta alpha20 sama zostaje na średnich
            return {**_HIGH_GRAPHICS, "OptionsGfxAASharpness": 0.05000000074505806,
                    "OptionsGfxShadowDistance": 3, "OptionsGfxUMATexQuality": 0}
        values = {**_HIGH_GRAPHICS, "OptionsGfxAASharpness": 0.5,
                  "OptionsGfxShadowDistance": 2, "OptionsGfxShadowQuality": 3}
        if self.major >= 3:
            values["OptionsGfxSignQuality"] = 3
        return values


@dataclass
class Plan:
    values: dict[str, int | float | bytes] = field(default_factory=dict)
    dxvk_frame_rate: int = 0

    def __bool__(self) -> bool:
        return bool(self.values) or self.dxvk_frame_rate > 0


def normalize(key: str, value: object) -> str:
    text = str(value)
    return text if text in CHOICES[key] else str(DEFAULTS[key])


def load_preferences() -> dict[str, str]:
    stored = fs.read_json(fs.settings_path(), {})
    if not isinstance(stored, dict):
        stored = {}
    return {key: normalize(key, stored.get(key, default)) for key, default in DEFAULTS.items()}


def detect_family(branch: str, game_dir: Path | None = None) -> GameFamily | None:
    """Linia i numer główny wersji z nazwy gałęzi, a dla nazw bez numeru
    (public, latest_experimental, steam, własne) z plików gry."""
    name = (branch or "").strip().casefold()
    match = re.match(r"alpha[ _-]?(\d+)", name)
    if match:
        return GameFamily("alpha", int(match[1]))
    match = re.match(r"v[ _-]?(\d+)(?:\.\d+)*", name) or re.match(r"(\d+)\.\d+", name)
    if match:
        return GameFamily("v", int(match[1]))
    if game_dir is None:
        return None
    # Pewnie rozpoznajemy tylko 3.x i nowsze: tylko one mają limit FPS.
    assembly = Path(game_dir) / "7DaysToDie_Data" / "Managed" / "Assembly-CSharp.dll"
    try:
        if _FPS_LIMIT_PROBE in assembly.read_bytes():
            return GameFamily("v", 3)
    except OSError:
        pass
    return None


def key_name(name: str) -> str:
    """Nazwa wartości w rejestrze: Unity dokleja hash djb2 (wariant xor)."""
    digest = 5381
    for char in name:
        digest = ((digest * 33) ^ ord(char)) & 0xFFFFFFFF
    return f"{name}_h{digest}"


def build_plan(family: GameFamily | None, preferences: dict[str, str]) -> Plan:
    plan = Plan()
    if family is None or not family.supported:
        return plan
    chosen = {key: normalize(key, preferences.get(key, DEFAULTS[key])) for key in DEFAULTS}
    values = plan.values

    if chosen["gameVsync"] != "leave":
        values["OptionsGfxVsync"] = 1 if chosen["gameVsync"] == "on" else 0
    if chosen["gameTemperature"] != "leave":
        values["OptionsTempCelsius"] = 1 if chosen["gameTemperature"] == "celsius" else 0
    if chosen["gameVoiceChat"] != "leave":
        values["OptionsVoiceChatEnabled"] = 1 if chosen["gameVoiceChat"] == "on" else 0
    if chosen["gameFpsLimit"] != "leave":
        if family.has_fps_limit:
            values["OptionsGfxLimitFpsInGame"] = int(chosen["gameFpsLimit"])
        else:
            plan.dxvk_frame_rate = int(chosen["gameFpsLimit"])
    if chosen["gameDiscord"] == "off" and family.line == "v":
        if family.major >= 3:
            values["DiscordDisabled"] = 1
            values["DiscordFirstTimeInfoShown"] = 1
        elif family.major == 2:
            values["DiscordSettings"] = json.dumps(
                _DISCORD_V2_OFF, separators=(",", ":")).encode("utf-8") + b"\0"

    if chosen["gameAcceptEula"] == "on" and family.has_eula:
        values["EulaVersionAccepted"] = _EULA_VERSION

    if chosen["gameFov"] != "leave":
        values["OptionsGfxFOV"] = int(chosen["gameFov"])
    for preference, key in _VOLUME_KEYS.items():
        if chosen[preference] != "leave":
            values[key] = int(chosen[preference]) / 100.0
    if chosen["gameMouseSensitivity"] != "leave":
        values[family.mouse_sensitivity_key] = float(chosen["gameMouseSensitivity"])
    for preference, key in (("gameInvertMouse", "OptionsInvertMouse"),
                            ("gameSubtitles", "OptionsSubtitlesEnabled")):
        if chosen[preference] != "leave":
            values[key] = 1 if chosen[preference] == "on" else 0
    # bez znacznika grupy sterowania gra przywraca w niej wartości domyślne
    if family.mouse_sensitivity_key in values or "OptionsInvertMouse" in values:
        values["OptionsControlsResetRevision"] = family.controls_reset_revision

    if values:
        values["LastGameResetRevision"] = _GAME_RESET_REVISION
    # vsync należy do grupy grafiki: bez znacznika gra by ją zresetowała.
    # Bez vsync znacznika NIE piszemy - gra sama dobierze jakość do sprzętu.
    if "OptionsGfxVsync" in values or "OptionsGfxFOV" in values:
        values["OptionsGfxResetRevision"] = family.gfx_reset_revision
        if chosen["gameGraphics"] == "high":
            values.update(family.high_graphics())
    return plan


def render_reg(values: dict[str, int | float | bytes]) -> bytes:
    """Plik dla ``reg import`` (format 5.00, UTF-16 LE z BOM)."""
    lines = ["Windows Registry Editor Version 5.00", "", f"[{_REG_KEY}]"]
    for name in sorted(values):
        value = values[name]
        if isinstance(value, bytes):
            data = "hex:" + ",".join(f"{byte:02x}" for byte in value)
        elif isinstance(value, float):
            # Unity zapisuje ułamki jako 8-bajtowy double w typie REG_DWORD
            data = "hex(4):" + ",".join(f"{byte:02x}" for byte in struct.pack("<d", value))
        else:
            data = f"dword:{value & 0xFFFFFFFF:08x}"
        lines.append(f'"{key_name(name)}"={data}')
    lines.append("")
    return b"\xff\xfe" + "\r\n".join(lines).encode("utf-16-le")


def prefix_was_used(compat_root: Path) -> bool:
    """True, gdy w prefiksie są już ustawienia gry. Nieczytelny rejestr też
    liczymy jako użyty - w razie wątpliwości niczego nie nadpisujemy."""
    registry = compat_root / "pfx" / "user.reg"
    try:
        return _USER_REG_SECTION in registry.read_bytes()
    except FileNotFoundError:
        return False
    except OSError:
        return True


def write_marker(compat_root: Path, plan: Plan) -> None:
    fs.write_json(compat_root / MARKER_NAME, {
        "registry": sorted(plan.values),
        "dxvk_frame_rate": plan.dxvk_frame_rate,
    })


def frame_rate_env(compat_root: Path) -> dict[str, str]:
    """Zmienne środowiskowe wynikające z pierwszego startu tego prefiksu."""
    marker = fs.read_json(compat_root / MARKER_NAME, None)
    rate = marker.get("dxvk_frame_rate") if isinstance(marker, dict) else 0
    if isinstance(rate, int) and rate > 0:
        return {"DXVK_FRAME_RATE": str(rate)}
    return {}
