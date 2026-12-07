"""Kolejka aktualizacji gry: jedna naraz, po błędzie czyszczona."""
from types import SimpleNamespace

from backend.game_versions import GameVersionsManager


def _manager(busy=True, current="public"):
    started = []
    signal = SimpleNamespace(emit=lambda: None)
    fake = SimpleNamespace(_busy=busy, _download_branch=current, _update_queue=[], queueChanged=signal)
    fake.reinstall = lambda branch: started.append(branch) or True
    return fake, started


def test_updates_wait_for_their_turn():
    fake, started = _manager()
    for branch in ("v3.4.0", "v2.6", "v3.4.0", "public"):
        GameVersionsManager.queueUpdate(fake, branch)
    assert fake._update_queue == ["v3.4.0", "v2.6"] and started == []
    fake._busy = False
    GameVersionsManager._after_download(fake, "completed")
    assert started == ["v3.4.0"] and fake._update_queue == ["v2.6"]


def test_failure_clears_and_pause_keeps_the_queue():
    fake, started = _manager(busy=False)
    fake._update_queue = ["v2.6"]
    GameVersionsManager._after_download(fake, "paused")
    assert fake._update_queue == ["v2.6"]
    GameVersionsManager._after_download(fake, "failed")
    assert fake._update_queue == [] and started == []
