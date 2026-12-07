"""Ukrycie instancji ze Steama: znika z list, aktywna przechodzi na inną."""
from types import SimpleNamespace

from backend.profile_manager import ProfileManager


def _instance(ident, default=False, favorite=False):
    return SimpleNamespace(instance_id=ident, is_default=default, favorite=favorite)


def test_hidden_default_leaves_lists_and_prefers_a_favorite():
    fake = SimpleNamespace(_default_hidden=True, _instances=[
        _instance("main", default=True), _instance("a"), _instance("b", favorite=True)])
    assert [i.instance_id for i in ProfileManager._visible_instances(fake)] == ["a", "b"]
    assert ProfileManager._replacement_for_default(fake) == "b"
    fake._default_hidden = False
    assert len(ProfileManager._visible_instances(fake)) == 3


def test_loading_the_registry_announces_the_hidden_state():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "src/backend/profile_manager.py").read_text()
    body = source[source.index("    def _load(self)"):source.index("    def get_instance")]
    assert "self.defaultHiddenChanged.emit()" in body
