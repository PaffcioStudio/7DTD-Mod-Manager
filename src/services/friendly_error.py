"""Surowe komunikaty wyjątków sieci i dysku -> zrozumiałe, tłumaczone teksty."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from services.i18n_message import PREFIX, message

_HTTP = re.compile(r"\b(\d{3}) (?:Client|Server) Error\b.*?(?:for url: (\S+))?$", re.S)


def friendly_error(text: str) -> str:
    """Zwraca kopertę i18n dla znanych błędów; resztę zostawia bez zmian."""
    raw = str(text or "")
    if not raw or raw.startswith(PREFIX):
        return raw
    match = _HTTP.search(raw)
    if match:
        code = int(match[1])
        host = urlsplit(match[2] or "").hostname or "?"
        key = ("download.error.notFound" if code in (404, 410)
               else "download.error.denied" if code in (401, 403)
               else "download.error.rateLimit" if code == 429
               else "download.error.server" if code >= 500
               else "download.error.http")
        return message(key, {"host": host, "code": code})
    lowered = raw.lower()
    if "no space left" in lowered or "errno 28" in lowered:
        return message("download.error.diskFull")
    if "timed out" in lowered or "readtimeout" in lowered:
        return message("download.error.timeout")
    if any(mark in lowered for mark in ("max retries exceeded", "failed to establish",
                                        "name resolution", "name or service not known",
                                        "connection aborted", "connection reset")):
        return message("download.error.network")
    return raw
