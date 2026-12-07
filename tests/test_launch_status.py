"""Kropka w belce: czerwona bez Steama, pomarańczowa gdy wyłączony, zielona gdy działa."""
from services.launch_status import evaluate


def test_levels():
    assert evaluate(steam_installed=False, steam_running=False) == ("error", "launchStatus.noSteam")
    assert evaluate(steam_installed=True, steam_running=False) == ("warn", "launchStatus.steamStopped")
    assert evaluate(steam_installed=True, steam_running=True) == ("ok", "launchStatus.steamRunning")
