"""Kropka przy Protonie: tylko dla nowego, nieoglądanego i niezainstalowanego wydania."""
from backend.protons import release_is_news


def test_dot_only_for_unseen_and_not_installed_release():
    assert release_is_news("GE-Proton11-12", "GE-Proton11-11", ["GE-Proton11-11"])
    assert not release_is_news("GE-Proton11-12", "GE-Proton11-12", [])
    assert not release_is_news("GE-Proton11-12", "", ["GE-Proton11-12"])
    assert not release_is_news("", "", [])
    assert not release_is_news("GE-Proton11-17", "", ["GE-Proton11-17-x86_64"])
