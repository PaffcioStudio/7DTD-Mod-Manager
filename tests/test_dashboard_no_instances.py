"""Bez instancji pulpit to mówi i nie uruchamia ukrytej "Głównej"."""
from types import SimpleNamespace

from backend.profile_manager import ProfileManager


def test_launch_is_refused_when_nothing_is_visible():
    launched, toasts = [], []
    fake = SimpleNamespace(noInstances=True, _active_id="main",
                           _bus=SimpleNamespace(toastKey=lambda *a: toasts.append(a)),
                           launchInstance=launched.append)
    ProfileManager.launchActive(fake)
    assert launched == [] and toasts[0][0] == "toast.instances.noneToLaunch"
    fake.noInstances = False
    ProfileManager.launchActive(fake)
    assert launched == ["main"]
