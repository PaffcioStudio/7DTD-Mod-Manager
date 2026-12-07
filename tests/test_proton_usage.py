"""Karty Protona: kto z której wersji korzysta."""
from types import SimpleNamespace

from backend.protons import annotate_usage


def _instance(name, proton="", branch="v1.4"):
    return SimpleNamespace(name=name, proton_path=proton, game_branch=branch)


def test_explicit_and_automatic_users(tmp_path):
    first, second = str(tmp_path / "A" / "proton"), str(tmp_path / "B" / "proton")
    instances = [_instance("jawna", first), _instance("auto"), _instance("steam", branch="")]
    result = annotate_usage([{"path": first, "hidden": True}, {"path": second}], instances, second)
    assert (result[0]["users"], result[0]["autoUsers"]) == (["jawna"], [])
    assert (result[1]["users"], result[1]["autoUsers"]) == ([], ["auto"])
