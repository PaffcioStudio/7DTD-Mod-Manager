"""Kropka w belce: stan klienta Steam, bez którego gra nie wystartuje."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from backend import game_process

logger = logging.getLogger(__name__)


def evaluate(*, steam_installed: bool, steam_running: bool) -> tuple[str, str]:
    """(poziom, klucz tekstu): error = brak Steama, warn = wyłączony, ok."""
    if not steam_installed:
        return "error", "launchStatus.noSteam"
    if not steam_running:
        return "warn", "launchStatus.steamStopped"
    return "ok", "launchStatus.steamRunning"


def steam_process_running() -> bool:
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if (proc / "comm").read_text(errors="ignore").strip() == "steam":
                return True
        except OSError:
            continue
    return False


class LaunchStatus(QObject):
    changed = Signal()

    def __init__(self, game, parent=None) -> None:
        super().__init__(parent)
        self._state = ("", "launchStatus.steamRunning")
        self._timer = QTimer(self)
        self._timer.setInterval(5000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        # start gry sam włącza Steam: odśwież bez czekania na zegar
        game.runningChanged.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        try:
            running = steam_process_running()
            state = evaluate(
                steam_installed=running or game_process._find_steam_binary() is not None,
                steam_running=running)
        except Exception:  # noqa: BLE001 - wskaźnik nie może psuć aplikacji
            logger.exception("Steam status check failed")
            return
        if state != self._state:
            self._state = state
            self.changed.emit()

    @Property(str, notify=changed)
    def level(self) -> str:
        return self._state[0]

    @Property(str, notify=changed)
    def messageKey(self) -> str:
        return self._state[1]
