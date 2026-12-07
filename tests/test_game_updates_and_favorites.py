"""Nowsza kompilacja na Steamie i ulubione w selektorze pulpitu."""
from pathlib import Path

import pytest

from backend import game_versions, profile_manager


@pytest.fixture
def versions(tmp_path, monkeypatch):
    monkeypatch.setattr(game_versions, "versions_root", lambda: tmp_path)

    def make(branch, manifest):
        folder = tmp_path / branch / ".DepotDownloader"
        folder.mkdir(parents=True)
        (folder / f"251576_{manifest}.manifest").write_bytes(b"x")
    return make


REMOTE = [{"branch": "public", "manifest": "222"}, {"branch": "v1.4", "manifest": "111"}]


def check(branch, **extra):
    return game_versions.update_available({"branch": branch, **extra}, REMOTE)


def test_only_a_different_manifest_is_an_update(versions):
    versions("public", "111")
    versions("v1.4", "111")
    assert check("public")
    assert not check("v1.4")


def test_unknown_or_imported_copies_are_never_reported(versions, tmp_path):
    versions("public", "111")
    assert not check("public", origin="imported")
    assert not check("latest_experimental")          # nie ma na liście Steam
    assert not game_versions.update_available({"branch": "public"}, [])  # brak sieci
    (tmp_path / "v1.4").mkdir()                      # brak manifestu na dysku
    assert not check("v1.4")


def test_favourites_come_first_with_a_star():
    manager = type("Manager", (), {})()
    manager._instances = [type("I", (), {"instance_id": k, "favorite": f})()
                          for k, f in (("a", False), ("b", True), ("c", False), ("d", True))]
    manager.allInstanceOptions = lambda: [{"value": k, "label": k} for k in "abcd"]
    options = profile_manager.ProfileManager.activeInstanceOptions.fget(manager)
    assert [o["value"] for o in options] == ["b", "d", "a", "c"]
    assert [o.get("icon") for o in options] == ["star-filled", "star-filled", None, None]


ROOT = Path(__file__).resolve().parent.parent


def test_download_button_never_spins_the_checkmark():
    page = (ROOT / "qml" / "pages" / "SteamReleasesPage.qml").read_text(encoding="utf-8")
    assert 'icon: branchRow.downloading ? "refresh-cw"' in page


def test_update_notice_stays_long_enough_to_read():
    main = (ROOT / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert '"warning", "", 20000)' in main


def test_release_page_shows_transfer_and_cancels_through_the_queue():
    from backend import download_manager
    cancelled = []
    item = type("Item", (), {"kind": "game", "ref_id": "public", "status": "downloading",
                             "id": "7", "total_bytes": 2 * 1024 ** 3, "downloaded": 1024 ** 3,
                             "speed": 0.0, "speed_text": "-"})()
    manager = type("Manager", (), {})()
    manager._model = type("Model", (), {"items": [item]})()
    manager.cancelAt = cancelled.append

    info = download_manager.DownloadManager.gameTransfer.fget(manager)
    assert info["branch"] == "public"
    assert "/" in info["text"] and "/s" not in info["text"]   # bez prędkości, póki jej nie znamy

    download_manager.DownloadManager.cancelGameVersion(manager, "public")
    assert cancelled == ["7"]
