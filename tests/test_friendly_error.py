"""Błędy pobierania mają być zrozumiałe, a nie surowym tekstem z biblioteki."""
import pytest

from services.friendly_error import friendly_error

DRIVE_404 = ("404 Client Error: Not Found for url: "
             "https://drive.google.com/file/d/1fGuR0a0e7/view?usp=sharing")


def test_removed_file_names_the_host_but_not_the_whole_link():
    result = friendly_error(DRIVE_404)
    assert result.startswith("__I18N__:download.error.notFound|")
    assert "drive.google.com" in result and "usp=sharing" not in result


@pytest.mark.parametrize("raw, key", [
    ("403 Client Error: Forbidden for url: https://a.b/c", "denied"),
    ("429 Client Error: Too Many Requests for url: https://a.b/c", "rateLimit"),
    ("503 Server Error: Unavailable for url: https://a.b/c", "server"),
    ("[Errno 28] No space left on device", "diskFull"),
    ("HTTPSConnectionPool(host='x'): Max retries exceeded with url: /", "network"),
    ("HTTPSConnectionPool(host='x'): Read timed out.", "timeout"),
])
def test_known_errors_are_translated(raw, key):
    assert friendly_error(raw).startswith(f"__I18N__:download.error.{key}|")


def test_translated_and_unknown_messages_are_left_alone():
    for raw in ("__I18N__:download.mod.noCompatibleFile|{}", "coś zupełnie innego", ""):
        assert friendly_error(raw) == raw
