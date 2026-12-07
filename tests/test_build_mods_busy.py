"""Młotek: w trakcie budowania Mods przycisk jest zablokowany i pokazuje pracę."""
import threading
from pathlib import Path

from backend import profile_manager

ROOT = Path(__file__).resolve().parent.parent


class Signal:
    def __init__(self):
        self.count = 0

    def emit(self, *_args):
        self.count += 1


class Instance:
    instance_id = "one"
    name = "One"
    is_default = False


def test_second_click_is_ignored_until_the_build_ends(monkeypatch):
    started = []

    class Thread:
        def __init__(self, target, daemon):
            self.target = target

        def start(self):
            started.append(self.target)

    monkeypatch.setattr(profile_manager.threading, "Thread", Thread)
    monkeypatch.setattr(profile_manager.library_ops,
                        "is_game_modifying_library_content", lambda: False)
    manager = type("Manager", (), {})()
    manager._building_ids = set()
    manager.buildingIdsChanged = Signal()
    manager._instance = lambda _id: Instance()
    build = profile_manager.ProfileManager.buildModsFor

    build(manager, "one")
    build(manager, "one")
    assert len(started) == 1
    assert manager._building_ids == {"one"}

    manager._bus = type("Bus", (), {"toastKey": lambda *a: None})()
    profile_manager.ProfileManager._on_instance_built(manager, "one", "linked=1;copied=0")
    assert manager._building_ids == set()
    build(manager, "one")
    assert len(started) == 2


def test_card_shows_the_busy_state():
    card = (ROOT / "qml" / "components" / "ProfileCard.qml").read_text(encoding="utf-8")
    assert "disabled: root.building" in card
    assert "RotationAnimation on iconRotation" in card
    assert "!Profiles.launchInProgress && !root.building" in card
    # uruchom, edytuj, duplikuj, usuń i sam młotek są wyszarzone
    assert card.count("disabled: root.building") == 5


def test_instance_cannot_be_launched_or_removed_while_building():
    toasts = []
    manager = type("Manager", (), {})()
    manager._building_ids = {"one"}
    manager._instance = lambda _id: Instance()
    manager._bus = type("Bus", (), {"toastKey": lambda self, *a: toasts.append(a)})()
    manager._blocked_by_build = lambda pid: profile_manager.ProfileManager._blocked_by_build(manager, pid)
    profile_manager.ProfileManager.launchInstance(manager, "one")
    profile_manager.ProfileManager.remove(manager, "one", True)
    assert len(toasts) == 2
