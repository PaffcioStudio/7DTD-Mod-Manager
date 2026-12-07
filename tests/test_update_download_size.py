"""Rozmiar aktualizacji gry z manifestów i brak zmyślonych bajtów przy pobieraniu różnic."""
import os
import struct
from types import SimpleNamespace

from backend.download_manager import DownloadItem, DownloadManager
from services.depot_manifest import update_download_bytes


def varint(value):
    out = b""
    while True:
        byte, value = value & 0x7F, value >> 7
        out += bytes([byte | (0x80 if value else 0)])
        if not value:
            return out


def field(number, value):
    if isinstance(value, int):
        return varint(number << 3) + varint(value)
    return varint(number << 3 | 2) + varint(len(value)) + value


def manifest(path, chunks):
    mapping = field(1, b"data.bin") + b"".join(field(6, field(1, sha) + field(5, size)) for sha, size in chunks)
    payload = field(1, mapping)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<II", 0x71F617D0, len(payload)) + payload)
    return path


def test_only_chunks_the_old_version_did_not_have_are_counted(tmp_path):
    old = manifest(tmp_path / "game" / ".DepotDownloader" / "251576_1.manifest", [(b"a", 100), (b"b", 200)])
    staging = tmp_path / "stage"
    manifest(staging / ".DepotDownloader" / "251576_1.manifest", [(b"a", 100), (b"b", 200)])
    assert update_download_bytes(old, staging) is None          # nowego manifestu jeszcze nie ma
    new = manifest(staging / ".DepotDownloader" / "251576_2.manifest", [(b"a", 100), (b"c", 4000), (b"d", 50)])
    assert update_download_bytes(old, staging) == 4050
    os.truncate(new, 10)                                        # zapisany do połowy
    assert update_download_bytes(old, staging) is None


def test_update_card_shows_download_size_instead_of_fake_progress_bytes():
    item = DownloadItem(kind="game", ref_id="exp", title="t", subtitle="s", total_bytes=20_000_000_000,
                        status="downloading", real=True, flavor="game")
    manager = SimpleNamespace(
        _model=SimpleNamespace(items=[item], touch=lambda row: None, row_of=lambda _id: 0),
        gameTransferChanged=SimpleNamespace(emit=lambda: None), _emit_counts=lambda: None)
    DownloadManager.setGameVersionDelta(manager, "exp", 218_000_000)
    assert item.total_bytes == 0 and item.downloaded == 0 and item.speed == 0
    assert item.delta_bytes == 218_000_000 and item.eta_seconds == 0
