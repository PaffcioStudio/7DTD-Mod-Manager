"""Application settings persisted to a JSON file."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from backend import game_prefs
from services import date_format
from services import filesystem_service as fs

DEFAULTS = {
    "language": "en",
    "dateFormat": date_format.DEFAULT,
    "timeFormat": date_format.DEFAULT_CLOCK,   # "24h" | "12h"
    "startMinimized": False,
    "onGameStart": "tray",           # okno na czas gry: "tray" | "minimize" | "keep"
    "gameExecutable": "",
    "gameDirectory": "",
    "modsDirectory": "",
    "downloadDirectory": "",
    "maxConcurrentDownloads": 3,
    "autoCleanDownloads": "never",   # "never" | "24h" | "7d" (D9)
    "autoCheckUpdates": False,       # etap 11: sprawdzaj przy starcie (opt-in)
    "autoUpdateMods": False,         # etap 11: instaluj aktualizacje sam (opt-in)
    "autoCheckAppUpdates": True,     # sprawdzaj nowe wydanie programu (GitHub) przy starcie
    "windowWidth": 1400,             # etap 14: geometria okna (bez pozycji -
    "windowHeight": 880,             # przywracanie X/Y potrafi trafić poza ekran)
    "windowMaximized": False,
    "discoverDefaultCategory": "",   # domyślne filtry Odkrywaj
    "discoverDefaultVersion": "",
    "discoverDefaultProvider": "web",
    "discoverDefaultCreatedAfter": "",
    "discoverDefaultSort": "",
    "discoverDefaultIncludeAdult": False,
    "accentColor": "#FF7A38",
    "themeMode": "dark",             # "dark" | "light" | "stalker" | "stalker-light"
    "uiScale": 1.0,
    "animationsEnabled": True,
    "heroRotationEnabled": True,  # okresowe losowanie tła Pulpitu
    "customWindowFrame": True,
    "browserShowHidden": False,      # przeglądarka folderów: pokazuj ukryte
    "sidebarGameExpanded": False,   # sidebar: Steam branches / Proton
    "sidebarToolsExpanded": False,  # sidebar: Profiles / Backups / Updates
    "loggingEnabled": False,
    "debugMode": False,
    **game_prefs.DEFAULTS,           # domyślne ustawienia gry dla nowych instancji
}


class SettingsService(QObject):
    """QObject exposed to QML as ``Settings``.

    Every setting is a Qt property so the QML side can bind (and write)
    directly.  Writes are persisted (debounced) to config/settings.json.
    """

    _generic_change = Signal()

    # forward declarations of per-property signals
    languageChanged = Signal()
    dateFormatChanged = Signal()
    startMinimizedChanged = Signal()
    onGameStartChanged = Signal()
    gameExecutableChanged = Signal()
    gameDirectoryChanged = Signal()
    modsDirectoryChanged = Signal()
    downloadDirectoryChanged = Signal()
    maxConcurrentDownloadsChanged = Signal()
    autoCleanDownloadsChanged = Signal()
    autoCheckUpdatesChanged = Signal()
    autoUpdateModsChanged = Signal()
    autoCheckAppUpdatesChanged = Signal()
    windowGeometryChanged = Signal()
    discoverDefaultsChanged = Signal()
    accentColorChanged = Signal()
    themeModeChanged = Signal()
    uiScaleChanged = Signal()
    animationsEnabledChanged = Signal()
    heroRotationEnabledChanged = Signal()
    customWindowFrameChanged = Signal()
    browserShowHiddenChanged = Signal()
    sidebarGroupsChanged = Signal()
    loggingEnabledChanged = Signal()
    debugModeChanged = Signal()
    gameDefaultsChanged = Signal()

    def __init__(self, parent=None, *, persist: bool = True) -> None:
        super().__init__(parent)
        # Screenshot captures read the user's settings, but do not write them.
        self._persist = bool(persist)
        self._file: Path = fs.settings_path()
        self._values: dict = dict(DEFAULTS)
        self._session_language = ""
        self._session_theme = ""
        self._session_accent = ""
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(250)
        self._save_timer.timeout.connect(self._save)
        self._load()

    # ------------------------------------------------------------------ #
    def _load(self) -> None:
        stored = fs.read_json(self._file, None)
        if stored is None:
            # first run after the location change - pick up settings written
            # by earlier builds (XDG dir) and persist them at the new path
            stored = fs.read_json(fs.legacy_settings_path(), None)
            if stored is not None:
                self._save_timer.start()
        if not isinstance(stored, dict):
            stored = {}
        for key, value in stored.items():
            if key in DEFAULTS:
                self._values[key] = value
        # UI translations currently support English and Polish.
        # New installations start in English; an explicitly saved language is preserved.
        if self._values.get("language") not in ("pl", "en"):
            self._values["language"] = "en"
            self._save_timer.start()          # persist the fix right away
        date_format.set_current(self._values.get("dateFormat", ""))
        date_format.set_clock(self._values.get("timeFormat", ""))
        # sane defaults for derived paths
        if self._values.get("autoCleanDownloads") not in ("never", "24h", "7d"):
            self._values["autoCleanDownloads"] = "never"
        # motyw: tylko znane wartości
        if self._values.get("themeMode") not in ("dark", "light", "stalker", "stalker-light"):
            self._values["themeMode"] = "dark"
        legacy_downloads = str(fs.home_dir() / ".local" / "share" / fs.LEGACY_UI_DIR_NAME / "downloads")
        # też stara ścieżka sprzed zmiany nazwy katalogu (D9)
        legacy_downloads_local = str(fs.data_dir() / "downloads")
        if not self._values.get("downloadDirectory") or \
                self._values["downloadDirectory"] in (legacy_downloads, legacy_downloads_local):
            self._values["downloadDirectory"] = str(fs.downloads_dir())
            self._save_timer.start()          # utrwal korektę od razu

        # moduł 10: leniwy import wartości ze STAREGO menedżera
        # (~/.7dtd_modmanager/settings.json, pola snake_case). Tylko pola
        # puste w nowym UI - nigdy nie nadpisujemy konfiguracji użytkownika.
        old = fs.read_json(fs.old_manager_settings_path(), None)
        if isinstance(old, dict):
            if not self._values.get("gameDirectory"):
                value = old.get("game_install_dir") or old.get("game_path") or ""
                if isinstance(value, str) and value.strip():
                    self._values["gameDirectory"] = str(
                        Path(value.strip()).expanduser().resolve(strict=False))
                    self._save_timer.start()
            if not self._values.get("modsDirectory"):
                game_data = old.get("game_data_dir") or ""
                if isinstance(game_data, str) and game_data.strip():
                    mods = Path(game_data.strip()).expanduser() / "Mods"
                    if mods.is_dir():   # tylko realnie istniejący folder Mods
                        self._values["modsDirectory"] = str(mods.resolve(strict=False))
                        self._save_timer.start()

    def _save(self) -> None:
        if self._persist:
            fs.write_json(self._file, self._values)

    @Slot()
    def flush(self) -> None:
        """Save pending settings even when the window closes during debounce."""
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save()

    def _get(self, key: str):
        return self._values.get(key, DEFAULTS.get(key))

    def _set(self, key: str, value, signal: Signal) -> None:
        if self._values.get(key) == value:
            return
        self._values[key] = value
        signal.emit()
        self._generic_change.emit()
        self._save_timer.start()

    # ------------------------------------------------------------------ #
    # properties
    # ------------------------------------------------------------------ #
    def set_session_accent(self, value: str) -> None:
        """Kolor akcentu tylko dla tego procesu (zrzuty ekranu), bez zapisu."""
        if len(value) == 7 and value.startswith("#"):
            self._session_accent = value
            self.accentColorChanged.emit()

    def set_session_theme(self, value: str) -> None:
        """Motyw tylko dla tego procesu (zrzuty ekranu), bez zapisu."""
        if value in ("dark", "light", "stalker", "stalker-light"):
            self._session_theme = value
            self.themeModeChanged.emit()

    def set_session_language(self, value: str) -> None:
        """Override language for this process without writing settings.json."""
        if value in ("en", "pl"):
            self._session_language = value
            self.languageChanged.emit()

    @Property(str, notify=languageChanged)
    def language(self) -> str:
        return self._session_language or self._get("language")

    @language.setter
    def language(self, value: str) -> None:
        value = "en" if str(value) == "en" else "pl"
        self._set("language", value, self.languageChanged)

    @Property(str, notify=dateFormatChanged)
    def dateFormat(self) -> str:
        return date_format.normalize(self._get("dateFormat"))

    @dateFormat.setter
    def dateFormat(self, value: str) -> None:
        value = date_format.normalize(str(value))
        date_format.set_current(value)      # najpierw: słuchacze sygnału formatują
        self._set("dateFormat", value, self.dateFormatChanged)

    @Property(str, notify=dateFormatChanged)
    def datePattern(self) -> str:
        return date_format.qt_pattern(self.dateFormat)

    @Property(str, notify=dateFormatChanged)
    def timeFormat(self) -> str:
        return date_format.normalize_clock(self._get("timeFormat"))

    @timeFormat.setter
    def timeFormat(self, value: str) -> None:
        value = date_format.normalize_clock(str(value))
        date_format.set_clock(value)
        self._set("timeFormat", value, self.dateFormatChanged)

    @Property(str, notify=dateFormatChanged)
    def timePattern(self) -> str:
        return date_format.qt_time_pattern(self.timeFormat)

    @Property(str, notify=onGameStartChanged)
    def onGameStart(self) -> str:
        value = self._get("onGameStart")
        return value if value in ("tray", "minimize", "keep") else "tray"

    @onGameStart.setter
    def onGameStart(self, value: str) -> None:
        if value in ("tray", "minimize", "keep"):
            self._set("onGameStart", value, self.onGameStartChanged)

    @Property(bool, notify=startMinimizedChanged)
    def startMinimized(self) -> bool:
        return bool(self._get("startMinimized"))

    @startMinimized.setter
    def startMinimized(self, value: bool) -> None:
        self._set("startMinimized", value, self.startMinimizedChanged)

    @Property(str, notify=gameExecutableChanged)
    def gameExecutable(self) -> str:
        return self._get("gameExecutable")

    @gameExecutable.setter
    def gameExecutable(self, value: str) -> None:
        self._set("gameExecutable", value, self.gameExecutableChanged)

    @Property(str, notify=gameDirectoryChanged)
    def gameDirectory(self) -> str:
        return self._get("gameDirectory")

    @gameDirectory.setter
    def gameDirectory(self, value: str) -> None:
        self._set("gameDirectory", value, self.gameDirectoryChanged)

    @Property(str, notify=modsDirectoryChanged)
    def modsDirectory(self) -> str:
        return self._get("modsDirectory")

    @modsDirectory.setter
    def modsDirectory(self, value: str) -> None:
        self._set("modsDirectory", value, self.modsDirectoryChanged)

    @Property(str, notify=downloadDirectoryChanged)
    def downloadDirectory(self) -> str:
        return self._get("downloadDirectory")

    @downloadDirectory.setter
    def downloadDirectory(self, value: str) -> None:
        self._set("downloadDirectory", value, self.downloadDirectoryChanged)

    @Property(int, notify=maxConcurrentDownloadsChanged)
    def maxConcurrentDownloads(self) -> int:
        return int(self._get("maxConcurrentDownloads"))

    @maxConcurrentDownloads.setter
    def maxConcurrentDownloads(self, value: int) -> None:
        clamped = max(1, min(5, int(value)))
        self._set("maxConcurrentDownloads", clamped, self.maxConcurrentDownloadsChanged)

    @Property(bool, notify=autoCheckUpdatesChanged)
    def autoCheckUpdates(self) -> bool:
        return bool(self._get("autoCheckUpdates"))

    @autoCheckUpdates.setter
    def autoCheckUpdates(self, value: bool) -> None:
        self._set("autoCheckUpdates", bool(value), self.autoCheckUpdatesChanged)

    @Property(bool, notify=autoCheckAppUpdatesChanged)
    def autoCheckAppUpdates(self) -> bool:
        return bool(self._get("autoCheckAppUpdates"))

    @autoCheckAppUpdates.setter
    def autoCheckAppUpdates(self, value: bool) -> None:
        self._set("autoCheckAppUpdates", bool(value), self.autoCheckAppUpdatesChanged)

    @Property(bool, notify=autoUpdateModsChanged)
    def autoUpdateMods(self) -> bool:
        return bool(self._get("autoUpdateMods"))

    @autoUpdateMods.setter
    def autoUpdateMods(self, value: bool) -> None:
        self._set("autoUpdateMods", bool(value), self.autoUpdateModsChanged)

    @Property(int, notify=windowGeometryChanged)
    def windowWidth(self) -> int:
        return int(self._get("windowWidth"))

    @windowWidth.setter
    def windowWidth(self, value: int) -> None:
        clamped = max(900, min(6000, int(value)))
        self._set("windowWidth", clamped, self.windowGeometryChanged)

    @Property(int, notify=windowGeometryChanged)
    def windowHeight(self) -> int:
        return int(self._get("windowHeight"))

    @windowHeight.setter
    def windowHeight(self, value: int) -> None:
        clamped = max(600, min(4000, int(value)))
        self._set("windowHeight", clamped, self.windowGeometryChanged)

    @Property(bool, notify=windowGeometryChanged)
    def windowMaximized(self) -> bool:
        return bool(self._get("windowMaximized"))

    @windowMaximized.setter
    def windowMaximized(self, value: bool) -> None:
        self._set("windowMaximized", bool(value), self.windowGeometryChanged)

    @Property(bool, notify=browserShowHiddenChanged)
    def browserShowHidden(self) -> bool:
        return bool(self._get("browserShowHidden"))

    @browserShowHidden.setter
    def browserShowHidden(self, value: bool) -> None:
        self._set("browserShowHidden", bool(value), self.browserShowHiddenChanged)

    @Property(bool, notify=sidebarGroupsChanged)
    def sidebarGameExpanded(self) -> bool:
        return bool(self._get("sidebarGameExpanded"))

    @sidebarGameExpanded.setter
    def sidebarGameExpanded(self, value: bool) -> None:
        self._set("sidebarGameExpanded", bool(value), self.sidebarGroupsChanged)

    @Property(bool, notify=sidebarGroupsChanged)
    def sidebarToolsExpanded(self) -> bool:
        return bool(self._get("sidebarToolsExpanded"))

    @sidebarToolsExpanded.setter
    def sidebarToolsExpanded(self, value: bool) -> None:
        self._set("sidebarToolsExpanded", bool(value), self.sidebarGroupsChanged)

    @Property(str, notify=discoverDefaultsChanged)
    def discoverDefaultCategory(self) -> str:
        return str(self._get("discoverDefaultCategory"))

    @discoverDefaultCategory.setter
    def discoverDefaultCategory(self, value: str) -> None:
        self._set("discoverDefaultCategory", str(value or ""),
                  self.discoverDefaultsChanged)

    @Property(str, notify=discoverDefaultsChanged)
    def discoverDefaultVersion(self) -> str:
        return str(self._get("discoverDefaultVersion"))

    @discoverDefaultVersion.setter
    def discoverDefaultVersion(self, value: str) -> None:
        self._set("discoverDefaultVersion", str(value or ""),
                  self.discoverDefaultsChanged)

    @Property(str, notify=discoverDefaultsChanged)
    def discoverDefaultProvider(self) -> str:
        value = str(self._get("discoverDefaultProvider") or "web")
        return value if value in ("web", "local") else "web"

    @discoverDefaultProvider.setter
    def discoverDefaultProvider(self, value: str) -> None:
        value = "local" if value == "local" else "web"
        self._set("discoverDefaultProvider", value, self.discoverDefaultsChanged)

    @Property(str, notify=discoverDefaultsChanged)
    def discoverDefaultCreatedAfter(self) -> str:
        value = str(self._get("discoverDefaultCreatedAfter") or "")
        return value if value in ("", "7d", "30d", "365d") else ""

    @discoverDefaultCreatedAfter.setter
    def discoverDefaultCreatedAfter(self, value: str) -> None:
        value = str(value or "")
        if value not in ("", "7d", "30d", "365d"):
            value = ""
        self._set("discoverDefaultCreatedAfter", value, self.discoverDefaultsChanged)

    @Property(str, notify=discoverDefaultsChanged)
    def discoverDefaultSort(self) -> str:
        value = str(self._get("discoverDefaultSort") or "")
        return value if value in ("", "featured", "trending", "updated",
                                  "likes", "downloads", "views") else ""

    @discoverDefaultSort.setter
    def discoverDefaultSort(self, value: str) -> None:
        value = str(value or "")
        if value not in ("", "featured", "trending", "updated",
                         "likes", "downloads", "views"):
            value = ""
        self._set("discoverDefaultSort", value, self.discoverDefaultsChanged)

    @Property(bool, notify=discoverDefaultsChanged)
    def discoverDefaultIncludeAdult(self) -> bool:
        return bool(self._get("discoverDefaultIncludeAdult"))

    @discoverDefaultIncludeAdult.setter
    def discoverDefaultIncludeAdult(self, value: bool) -> None:
        self._set("discoverDefaultIncludeAdult", bool(value), self.discoverDefaultsChanged)

    @Property(str, notify=autoCleanDownloadsChanged)
    def autoCleanDownloads(self) -> str:
        return self._get("autoCleanDownloads")

    @autoCleanDownloads.setter
    def autoCleanDownloads(self, value: str) -> None:
        if value in ("never", "24h", "7d"):
            self._set("autoCleanDownloads", value, self.autoCleanDownloadsChanged)

    @Property(str, notify=themeModeChanged)
    def themeMode(self) -> str:
        return self._session_theme or str(self._get("themeMode"))

    @themeMode.setter
    def themeMode(self, value: str) -> None:
        if value not in ("dark", "light", "stalker", "stalker-light"):
            value = "dark"
        self._set("themeMode", value, self.themeModeChanged)

    @Property(str, notify=accentColorChanged)
    def accentColor(self) -> str:
        return self._session_accent or self._get("accentColor")

    @accentColor.setter
    def accentColor(self, value: str) -> None:
        self._set("accentColor", value, self.accentColorChanged)

    @Property(float, notify=uiScaleChanged)
    def uiScale(self) -> float:
        return float(self._get("uiScale"))

    @uiScale.setter
    def uiScale(self, value: float) -> None:
        clamped = max(0.85, min(1.25, round(float(value), 2)))
        self._set("uiScale", clamped, self.uiScaleChanged)

    @Property(bool, notify=animationsEnabledChanged)
    def animationsEnabled(self) -> bool:
        return bool(self._get("animationsEnabled"))

    @animationsEnabled.setter
    def animationsEnabled(self, value: bool) -> None:
        self._set("animationsEnabled", value, self.animationsEnabledChanged)

    @Property(bool, notify=heroRotationEnabledChanged)
    def heroRotationEnabled(self) -> bool:
        return bool(self._get("heroRotationEnabled"))

    @heroRotationEnabled.setter
    def heroRotationEnabled(self, value: bool) -> None:
        self._set("heroRotationEnabled", bool(value), self.heroRotationEnabledChanged)

    @Property(bool, notify=customWindowFrameChanged)
    def customWindowFrame(self) -> bool:
        return bool(self._get("customWindowFrame"))

    @customWindowFrame.setter
    def customWindowFrame(self, value: bool) -> None:
        self._set("customWindowFrame", value, self.customWindowFrameChanged)

    @Property(bool, notify=loggingEnabledChanged)
    def loggingEnabled(self) -> bool:
        return bool(self._get("loggingEnabled"))

    @loggingEnabled.setter
    def loggingEnabled(self, value: bool) -> None:
        self._set("loggingEnabled", value, self.loggingEnabledChanged)

    @Property(bool, notify=debugModeChanged)
    def debugMode(self) -> bool:
        return bool(self._get("debugMode"))

    @debugMode.setter
    def debugMode(self, value: bool) -> None:
        self._set("debugMode", value, self.debugModeChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameVsync(self) -> str:
        return game_prefs.normalize("gameVsync", self._get("gameVsync"))

    @gameVsync.setter
    def gameVsync(self, value: str) -> None:
        self._set("gameVsync", game_prefs.normalize("gameVsync", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameFpsLimit(self) -> str:
        return game_prefs.normalize("gameFpsLimit", self._get("gameFpsLimit"))

    @gameFpsLimit.setter
    def gameFpsLimit(self, value: str) -> None:
        self._set("gameFpsLimit", game_prefs.normalize("gameFpsLimit", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameTemperature(self) -> str:
        return game_prefs.normalize("gameTemperature", self._get("gameTemperature"))

    @gameTemperature.setter
    def gameTemperature(self, value: str) -> None:
        self._set("gameTemperature", game_prefs.normalize("gameTemperature", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameVoiceChat(self) -> str:
        return game_prefs.normalize("gameVoiceChat", self._get("gameVoiceChat"))

    @gameVoiceChat.setter
    def gameVoiceChat(self, value: str) -> None:
        self._set("gameVoiceChat", game_prefs.normalize("gameVoiceChat", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameDiscord(self) -> str:
        return game_prefs.normalize("gameDiscord", self._get("gameDiscord"))

    @gameDiscord.setter
    def gameDiscord(self, value: str) -> None:
        self._set("gameDiscord", game_prefs.normalize("gameDiscord", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameGraphics(self) -> str:
        return game_prefs.normalize("gameGraphics", self._get("gameGraphics"))

    @gameGraphics.setter
    def gameGraphics(self, value: str) -> None:
        self._set("gameGraphics", game_prefs.normalize("gameGraphics", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameAcceptEula(self) -> str:
        return game_prefs.normalize("gameAcceptEula", self._get("gameAcceptEula"))

    @gameAcceptEula.setter
    def gameAcceptEula(self, value: str) -> None:
        self._set("gameAcceptEula", game_prefs.normalize("gameAcceptEula", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameShowFps(self) -> str:
        return game_prefs.normalize("gameShowFps", self._get("gameShowFps"))

    @gameShowFps.setter
    def gameShowFps(self, value: str) -> None:
        self._set("gameShowFps", game_prefs.normalize("gameShowFps", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameFov(self) -> str:
        return game_prefs.normalize("gameFov", self._get("gameFov"))

    @gameFov.setter
    def gameFov(self, value: str) -> None:
        self._set("gameFov", game_prefs.normalize("gameFov", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameVolume(self) -> str:
        return game_prefs.normalize("gameVolume", self._get("gameVolume"))

    @gameVolume.setter
    def gameVolume(self, value: str) -> None:
        self._set("gameVolume", game_prefs.normalize("gameVolume", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameMusic(self) -> str:
        return game_prefs.normalize("gameMusic", self._get("gameMusic"))

    @gameMusic.setter
    def gameMusic(self, value: str) -> None:
        self._set("gameMusic", game_prefs.normalize("gameMusic", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameMenuMusic(self) -> str:
        return game_prefs.normalize("gameMenuMusic", self._get("gameMenuMusic"))

    @gameMenuMusic.setter
    def gameMenuMusic(self, value: str) -> None:
        self._set("gameMenuMusic", game_prefs.normalize("gameMenuMusic", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameMouseSensitivity(self) -> str:
        return game_prefs.normalize("gameMouseSensitivity", self._get("gameMouseSensitivity"))

    @gameMouseSensitivity.setter
    def gameMouseSensitivity(self, value: str) -> None:
        self._set("gameMouseSensitivity", game_prefs.normalize("gameMouseSensitivity", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameInvertMouse(self) -> str:
        return game_prefs.normalize("gameInvertMouse", self._get("gameInvertMouse"))

    @gameInvertMouse.setter
    def gameInvertMouse(self, value: str) -> None:
        self._set("gameInvertMouse", game_prefs.normalize("gameInvertMouse", value), self.gameDefaultsChanged)

    @Property(str, notify=gameDefaultsChanged)
    def gameSubtitles(self) -> str:
        return game_prefs.normalize("gameSubtitles", self._get("gameSubtitles"))

    @gameSubtitles.setter
    def gameSubtitles(self, value: str) -> None:
        self._set("gameSubtitles", game_prefs.normalize("gameSubtitles", value), self.gameDefaultsChanged)

    # ------------------------------------------------------------------ #
    @Property(str, constant=True)
    def configPath(self) -> str:
        return str(self._file)

    def raw_values(self) -> dict:
        return dict(self._values)

    def reset_to_defaults(self) -> None:
        self._values = dict(DEFAULTS)
        self._values["downloadDirectory"] = str(fs.downloads_dir())
        for signal in (self.languageChanged, self.startMinimizedChanged,
                       self.gameExecutableChanged, self.gameDirectoryChanged,
                       self.modsDirectoryChanged, self.downloadDirectoryChanged,
                       self.maxConcurrentDownloadsChanged, self.autoCleanDownloadsChanged,
                       self.autoCheckUpdatesChanged, self.autoUpdateModsChanged,
                       self.autoCheckAppUpdatesChanged,
                       self.windowGeometryChanged,
                       self.discoverDefaultsChanged,
                       self.accentColorChanged, self.themeModeChanged,
                       self.uiScaleChanged, self.animationsEnabledChanged,
                       self.heroRotationEnabledChanged, self.customWindowFrameChanged,
                       self.loggingEnabledChanged,
                       self.debugModeChanged, self.gameDefaultsChanged):
            signal.emit()
        self._save_timer.start()

    @Slot()
    def resetToDefaults(self) -> None:
        """camelCase alias for QML callers."""
        self.reset_to_defaults()
