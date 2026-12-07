"""Po starcie launcher nie ogłasza konfliktów, które już były; nowe w trakcie pracy owszem."""
from types import SimpleNamespace

from backend.mod_manager import ModManager


def test_first_scan_is_silent_later_ones_are_not():
    seen = []
    manager = SimpleNamespace(_first_scan=True, _model=SimpleNamespace(mods=[]),
                              _refresh_conflicts=lambda initial=False: seen.append(initial))
    for _ in range(3):
        ModManager._on_library_scan_ready(manager, {}, {}, {})
    assert seen == [True, False, False]
