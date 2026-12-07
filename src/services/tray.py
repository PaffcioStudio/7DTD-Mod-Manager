"""Ikona w zasobniku: launcher chowa się na czas gry i wraca po jej zamknięciu."""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

logger = logging.getLogger(__name__)

TEXTS = {
    "pl": ("Pokaż launcher", "Zamknij launcher"),
    "en": ("Show launcher", "Quit launcher"),
}


class TrayController(QObject):
    def __init__(self, app, window, settings, game, icon: QIcon, parent=None) -> None:
        super().__init__(parent)
        self._app = app
        self._window = window
        self._settings = settings
        self._game = game
        self._was_running = bool(game.isRunning)
        self._hidden_for_game = False
        self._restore_maximized = False
        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip(app.applicationDisplayName() or app.applicationName())
        self._menu = QMenu()
        self._show_action = QAction(self._menu)
        self._quit_action = QAction(self._menu)
        self._show_action.triggered.connect(self.restore)
        self._quit_action.triggered.connect(app.quit)
        self._menu.addAction(self._show_action)
        self._menu.addAction(self._quit_action)
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)
        game.runningChanged.connect(self._on_running_changed)

    def available(self) -> bool:
        return QSystemTrayIcon.isSystemTrayAvailable()

    def _remember_state(self) -> None:
        self._restore_maximized = self._window.visibility() == self._window.Visibility.Maximized

    def hide_to_tray(self) -> None:
        """Bez zasobnika w systemie okno jest po prostu minimalizowane."""
        if not self._window.isVisible():
            return
        self._remember_state()
        if not self.available():
            self._window.showMinimized()
            return
        show, quit_label = TEXTS.get(self._settings.language, TEXTS["en"])
        self._show_action.setText(show)
        self._quit_action.setText(quit_label)
        self._tray.show()
        self._window.hide()

    def restore(self) -> None:
        self._hidden_for_game = False
        if self._restore_maximized:
            self._window.showMaximized()
        else:
            self._window.showNormal()
        self._window.raise_()
        self._window.requestActivate()
        self._tray.hide()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore()

    def _on_running_changed(self) -> None:
        # sygnał przychodzi przy każdym skanie procesów: liczy się tylko zmiana
        running = bool(self._game.isRunning)
        if running == self._was_running:
            return
        self._was_running = running
        action = self._settings.onGameStart
        if running and action != "keep":
            logger.info("Game started - moving the launcher out of the way (%s)", action)
            self._hidden_for_game = True
            if action == "tray":
                self.hide_to_tray()
            else:
                self._remember_state()
                self._window.showMinimized()
        elif not running and self._hidden_for_game:
            logger.info("Game closed - restoring the launcher window")
            self.restore()
