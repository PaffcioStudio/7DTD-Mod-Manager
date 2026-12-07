"""Limit zapytań GitHuba: zapamiętana lista i czytelny wyjątek."""
import time

import pytest

from backend import protons


class _Response:
    def __init__(self, status, headers=None, payload=None):
        self.status_code, self.headers, self._payload = status, headers or {}, payload or []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        assert self.status_code == 200

    def json(self):
        return self._payload


def test_catalog_is_cached_and_rate_limit_is_recognised(tmp_path, monkeypatch):
    monkeypatch.setattr(protons.game_process, "_manager_data_root", lambda: tmp_path)
    release = {"tag_name": "GE-Proton11-17", "assets": [
        {"name": "GE-Proton11-17.tar.gz", "browser_download_url": "u"},
        {"name": "GE-Proton11-17.sha512sum", "browser_download_url": "c"}]}
    monkeypatch.setattr(protons.requests, "get", lambda *a, **k: _Response(200, payload=[release]))
    assert protons.fetch_catalog()[0]["name"] == "GE-Proton11-17"
    cached, checked_at = protons.cached_catalog()
    assert cached[0]["name"] == "GE-Proton11-17" and time.time() - checked_at < 60
    monkeypatch.setattr(protons.requests, "get", lambda *a, **k: _Response(
        403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "123"}))
    with pytest.raises(protons.RateLimited) as caught:
        protons.fetch_catalog()
    assert caught.value.reset == 123
    assert protons.cached_catalog()[0]


def test_transfer_text_shows_size_and_speed():
    mb = 1048576
    assert protons.transfer_text(50, 571 * mb, 42 * mb) == "286 / 571 MB · 42.0 MB/s"
    assert protons.transfer_text(0, 571 * mb, 0) == "0 / 571 MB"
    assert protons.transfer_text(10, 0, 5) == ""
