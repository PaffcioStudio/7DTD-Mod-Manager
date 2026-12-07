"""Ile faktycznie pobierze aktualizacja gry: porównanie dwóch manifestów zapisanych przez DepotDownloader.

Manifest to nagłówek (magic, długość) i protobuf SteamKit: lista plików, a w każdym lista kawałków
z rozmiarem po kompresji. Pobierane są tylko kawałki, których stara wersja nie miała.
"""

from __future__ import annotations

import struct
from pathlib import Path

PAYLOAD_MAGIC = 0x71F617D0
FILE_MAPPING, CHUNKS, SHA, COMPRESSED = 1, 6, 1, 5


def _varint(data: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[i]
        i += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, i
        shift += 7


def _fields(data: bytes):
    i = 0
    while i < len(data):
        key, i = _varint(data, i)
        number, wire = key >> 3, key & 7
        if wire == 0:
            value, i = _varint(data, i)
        elif wire in (1, 2, 5):
            if wire == 2:
                size, i = _varint(data, i)
            else:
                size = 8 if wire == 1 else 4
            value, i = data[i:i + size], i + size
        else:
            raise ValueError(f"nieznany typ pola {wire}")
        yield number, value


def chunk_sizes(path: Path) -> dict[bytes, int]:
    """sha kawałka -> rozmiar do pobrania. ValueError, gdy to nie jest czytelny manifest."""
    raw = Path(path).read_bytes()
    try:
        magic, length = struct.unpack_from("<II", raw)
        if magic != PAYLOAD_MAGIC or length > len(raw) - 8:
            raise ValueError("to nie jest manifest depotu")
        found: dict[bytes, int] = {}
        for number, mapping in _fields(raw[8:8 + length]):
            if number != FILE_MAPPING:
                continue
            for field, value in _fields(mapping):
                if field == CHUNKS:
                    chunk = dict(_fields(value))
                    found[chunk[SHA]] = chunk.get(COMPRESSED, 0)
    except (struct.error, IndexError, KeyError, TypeError) as exc:
        raise ValueError(f"uszkodzony manifest: {exc}") from exc
    return found


def update_download_bytes(old_manifest: Path, staging: Path) -> int | None:
    """Rozmiar pobierania, gdy w folderze roboczym jest już nowy manifest. Inaczej None."""
    newer = [p for p in (Path(staging) / ".DepotDownloader").glob("*.manifest") if p.name != old_manifest.name]
    if not newer or not old_manifest.is_file():
        return None
    try:
        old = chunk_sizes(old_manifest)
        new = chunk_sizes(max(newer, key=lambda p: p.stat().st_mtime))
    except (OSError, ValueError):
        return None
    return sum(size for sha, size in new.items() if sha not in old)
