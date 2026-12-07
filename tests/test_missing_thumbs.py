"""Brak ikony jest zapamiętywany, brak sieci - nie."""
from unittest.mock import Mock

import pytest
import requests

from backend import mod_thumbs


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))


def test_missing_list_is_kept_until_forced():
    mod_thumbs.mark_missing("a", "1.0")
    assert mod_thumbs.load_missing() == {"a": "1.0"}
    mod_thumbs.forget_missing()
    assert mod_thumbs.load_missing() == {}


@pytest.mark.parametrize("failure", [
    Mock(side_effect=requests.ConnectionError("down")),
    Mock(return_value={"offline": True, "items": []}),
])
def test_network_trouble_is_not_reported_as_no_icon(monkeypatch, failure):
    monkeypatch.setattr(mod_thumbs.discover, "fetch_catalog", failure)
    with pytest.raises(requests.ConnectionError):
        mod_thumbs.search_thumb_url("Mod")


def test_no_match_is_a_real_miss(monkeypatch):
    monkeypatch.setattr(mod_thumbs.discover, "fetch_catalog",
                        Mock(return_value={"offline": False, "items": []}))
    assert mod_thumbs.search_thumb_url("Mod") is None
