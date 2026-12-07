"""Installed Proton discovery and cancellable GE-Proton downloads."""
from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import tarfile
import tempfile
import threading
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import requests
from PySide6.QtCore import QObject, Property, Signal, Slot

from services import date_format
from services import filesystem_service as fs
from services.friendly_error import friendly_error
from backend import game_process
from services.i18n_message import message

logger = logging.getLogger(__name__)

# Refreshing QML bindings on every 1 MiB received can overwhelm the Qt event
# queue on fast downloads. Show new transfer progress at most ~8 times/sec.
PROGRESS_INTERVAL_SECONDS = 0.125
EXTRACT_POLL_SECONDS = 0.1


class ProgressLimiter:
    """Worker-only callback adapter: never queue unbounded GUI progress events."""

    def __init__(self, callback, interval: float = PROGRESS_INTERVAL_SECONDS, clock=None):
        self._callback = callback
        self._interval = interval
        self._clock = clock or time.monotonic
        self._last = None
        self._last_value = None

    def __call__(self, percent: float) -> None:
        now = self._clock()
        value = max(0.0, min(100.0, float(percent)))
        if (self._last is None or now - self._last >= self._interval
                or (value >= 100.0 and value != self._last_value)):
            if value == self._last_value:
                return
            self._last = now
            self._last_value = value
            self._callback(value)


def extract_in_process(archive: Path, destination: Path, cancel: threading.Event) -> None:
    """Run safe extraction in an isolated Python process, interruptible by Cancel."""
    if cancel.is_set():
        raise Cancelled()
    helper = Path(__file__).with_name('proton_extract_worker.py')
    proc = subprocess.Popen(
        [sys.executable, str(helper), str(archive), str(destination)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        while True:
            if cancel.is_set():
                raise Cancelled()
            try:
                exit_code = proc.wait(timeout=EXTRACT_POLL_SECONDS)
                break
            except subprocess.TimeoutExpired:
                continue
        if cancel.is_set():
            raise Cancelled()
        stderr = proc.communicate()[1].decode('utf-8', 'replace').strip()
        if exit_code != 0:
            reason = stderr.splitlines()[-1][:400] if stderr else 'Proton archive extraction failed'
            if 'FilterError:' in reason or 'OutsideDestinationError:' in reason:
                raise tarfile.FilterError(reason)
            raise ValueError(reason)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if proc.stderr:
            proc.stderr.close()

RELEASES_URL = 'https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases'


def managed_root() -> Path:
    return game_process._manager_data_root() / 'protons'


def _hidden_file() -> Path:
    return game_process._manager_data_root() / 'proton-hidden.json'


def hidden_paths() -> set[str]:
    """Wersje ukryte przez użytkownika: bez propozycji, ale nadal działające
    w instancjach, które mają je jawnie wybrane. Niczego nie usuwa z dysku."""
    data = fs.read_json(_hidden_file(), {})
    items = data.get('paths') if isinstance(data, dict) else None
    return {str(p) for p in items} if isinstance(items, list) else set()


def set_hidden(path: str, hidden: bool) -> None:
    paths = hidden_paths()
    paths.add(path) if hidden else paths.discard(path)
    fs.write_json(_hidden_file(), {'paths': sorted(paths)})


def _seen_file() -> Path:
    return game_process._manager_data_root() / 'proton-seen.json'


def seen_release() -> str:
    """Najnowsze wydanie, które użytkownik widział w zakładce Proton."""
    data = fs.read_json(_seen_file(), {})
    return str(data.get('latest') or '') if isinstance(data, dict) else ''


def release_is_news(latest: str, seen: str, installed_names) -> bool:
    # foldery nowszych wydań mają dopisek architektury, tagi na GitHubie nie
    installed = {name.removesuffix('-x86_64') for name in installed_names}
    return bool(latest) and latest != seen and latest not in installed


CATALOG_TTL = 6 * 3600   # GitHub bez logowania daje 60 zapytań na godzinę


def _catalog_file() -> Path:
    return game_process._manager_data_root() / 'proton-catalog.json'


def cached_catalog() -> tuple[list, float]:
    """Ostatnia pobrana lista wydań i chwila jej pobrania."""
    data = fs.read_json(_catalog_file(), {})
    if not isinstance(data, dict) or not isinstance(data.get('releases'), list):
        return [], 0.0
    return data['releases'], float(data.get('checked_at') or 0)


def fetch_catalog() -> list:
    """Pełna lista wydań z GitHuba; udany wynik zostaje na dysku."""
    with requests.get(RELEASES_URL, params={'per_page': 100}, timeout=(15, 30)) as response:
        if response.status_code in (403, 429) and response.headers.get('X-RateLimit-Remaining') == '0':
            raise RateLimited(float(response.headers.get('X-RateLimit-Reset') or 0))
        response.raise_for_status()
        catalog = release_catalog(response.json())
    if catalog:
        fs.write_json(_catalog_file(), {'checked_at': time.time(), 'releases': catalog})
    return catalog


def transfer_text(percent: float, total: int, speed: float) -> str:
    """"284 MB z 571 MB · 42.0 MB/s" (bez prędkości, gdy jeszcze nieznana)."""
    if total <= 0:
        return ''
    mb = 1048576
    text = f"{percent * total / 100 / mb:.0f} / {total / mb:.0f} MB"
    return f"{text} · {speed / mb:.1f} MB/s" if speed > 0 else text


def installed_protons() -> list[dict]:
    entries = []
    seen = set()
    for root in game_process._steam_library_roots():
        for directory, custom in ((root / 'steamapps' / 'common', False), (root / 'compatibilitytools.d', True)):
            if not directory.is_dir():
                continue
            for child in sorted(directory.iterdir()):
                if not custom and not child.name.casefold().startswith('proton'):
                    continue
                entries.append((child, root, False))
    root = managed_root()
    if root.is_dir():
        entries.extend((child, None, True) for child in sorted(root.iterdir()) if not child.name.startswith('.'))
    result = []
    hidden = hidden_paths()
    for child, library, managed in entries:
        proton = child / 'proton'
        if not proton.is_file() or not os.access(proton, os.X_OK):
            continue
        path = str(proton.resolve())
        if path in seen:
            continue
        seen.add(path)
        result.append({'name': child.name, 'path': path, 'library': str(library) if library else '',
                       'managed': managed, 'hidden': path in hidden})
    return sorted(result, key=lambda item: item['name'].casefold())


def annotate_usage(versions: list[dict], instances=None, automatic=None) -> list[dict]:
    """Dopisuje, które instancje korzystają z każdej wersji: jawnie ('users')
    i przez "Automatycznie" ('autoUsers'). Instancje bez wersji gry startują
    przez Steam, więc Protonem zarządza dla nich klient Steam."""
    if instances is None:
        from backend.instances import load_instances
        instances = load_instances()
    if automatic is None:
        found = game_process.find_proton()[0]
        automatic = str(found.resolve()) if found else ''
    for item in versions:
        item['users'] = [i.name for i in instances
                         if i.proton_path and str(Path(i.proton_path).expanduser().resolve()) == item['path']]
        item['autoUsers'] = ([i.name for i in instances if not i.proton_path and i.game_branch]
                             if item['path'] == automatic else [])
    return versions


def resolve_proton(selection: str = '') -> tuple[Path | None, Path | None]:
    if not selection:
        return game_process.find_proton()
    for item in installed_protons():
        if item['path'] == str(Path(selection).expanduser().resolve()):
            library = Path(item['library']) if item['library'] else game_process._find_steam_client_root()
            return Path(item['path']), library
    return None, None  # explicit selection must never silently fall back


def release_catalog(payload: list) -> list[dict]:
    result = []
    for release in payload:
        if release.get('draft'):
            continue
        assets = release.get('assets', [])
        archive = next((a for a in assets if a['name'].endswith('.tar.gz') and 'aarch64' not in a['name'] and 'arm64' not in a['name']), None)
        if not archive:
            continue
        checksum = next((a for a in assets if a['name'] == archive['name'].removesuffix('.tar.gz') + '.sha512sum'), None)
        if not checksum:
            continue
        result.append({'name': release['tag_name'], 'filename': archive['name'], 'url': archive['browser_download_url'],
                       'checksum': checksum['browser_download_url'], 'size': archive.get('size', 0), 'published': release.get('published_at', '')})
    return result


class Cancelled(Exception):
    pass


class RateLimited(Exception):
    def __init__(self, reset: float = 0.0):
        super().__init__('GitHub rate limit')
        self.reset = reset


def install_release(release: dict, cancel: threading.Event, progress, phase, session=None) -> Path:
    """Verify SHA-512, extract into staging with data filter, publish atomically."""
    session = session or requests.Session()
    root = managed_root()
    root.mkdir(parents=True, exist_ok=True)
    name = release['filename'].removesuffix('.tar.gz')
    if not re.fullmatch(r'GE-Proton[a-zA-Z0-9._-]+', name):
        raise ValueError('Invalid release name')
    destination = root / name
    if destination.exists():
        raise FileExistsError(str(destination))
    def check():
        if cancel.is_set():
            raise Cancelled()
    with tempfile.TemporaryDirectory(prefix='.download-', dir=root) as temporary:
        staging = Path(temporary)
        archive = staging / 'download.tar.gz'
        phase('protons.downloading')
        digest = hashlib.sha512()
        received = 0
        with session.get(release['url'], stream=True, timeout=(15, 30)) as response:
            response.raise_for_status()
            total = int(response.headers.get('Content-Length', release['size']) or 0)
            with archive.open('wb') as output:
                for chunk in response.iter_content(1024 * 1024):
                    check()
                    if chunk:
                        output.write(chunk)
                        digest.update(chunk)
                        received += len(chunk)
                        progress(min(100, received * 100 / total) if total else 0)
        check()
        phase('protons.verifying')
        with session.get(release['checksum'], timeout=(15, 30)) as response:
            response.raise_for_status()
            expected = response.text.split()[0].lower()
        if not re.fullmatch('[0-9a-f]{128}', expected) or digest.hexdigest() != expected:
            raise ValueError('SHA-512 checksum mismatch')
        check()
        phase('protons.extracting')
        extracted = staging / 'unpacked'
        extracted.mkdir()
        # An isolated process handles decompression and filesystem operations.
        # A Python thread here still competes with Qt for the interpreter GIL.
        extract_in_process(archive, extracted, cancel)
        children = list(extracted.iterdir())
        if len(children) != 1 or not children[0].is_dir() or children[0].is_symlink():
            raise ValueError('Invalid Proton archive layout')
        candidate = children[0]
        executable = candidate / 'proton'
        if executable.is_symlink() or not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError('Missing executable Proton launcher')
        check()
        if destination.exists():
            raise FileExistsError(str(destination))
        candidate.rename(destination)
    return destination


class ProtonManager(QObject):
    changed = Signal()
    progressChanged = Signal()
    statusChanged = Signal()
    _event = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._installed = []
        self._available = []
        self._busy = False
        self._progress = 0.0
        self._status = ''
        self._active_name = ''
        self._cancel = threading.Event()
        self._worker = None
        self._event.connect(self._receive)
        self._refresh_serial = 0
        self._latest_release = ''
        self._transfer = ''
        self._total_bytes = 0
        self._speed_mark = None        # (czas, bajty) do liczenia prędkości
        self._speed = 0.0
        self.refreshInstalled()

    @Property('QVariantList', notify=changed)
    def installed(self): return self._installed

    @Property('QVariantList', notify=changed)
    def available(self): return self._available

    @Property(bool, notify=changed)
    def busy(self): return self._busy

    @Property(bool, notify=changed)
    def hasNews(self):
        """Pomarańczowa kropka: nowe wydanie, którego użytkownik nie widział."""
        return release_is_news(self._latest_release, seen_release(),
                               (item['name'] for item in self._installed))

    @Slot()
    def markNewsSeen(self):
        if self._latest_release and self._latest_release != seen_release():
            fs.write_json(_seen_file(), {'latest': self._latest_release})
            self.changed.emit()

    @Slot()
    def checkForNews(self):
        """Cicha kontrola przy starcie: bez paska postępu i komunikatów."""
        def fetch():
            catalog, checked_at = cached_catalog()
            if time.time() - checked_at >= CATALOG_TTL:
                try:
                    catalog = fetch_catalog() or catalog
                except Exception as exc:  # noqa: BLE001 - brak sieci to nie błąd
                    logger.info('Proton release check skipped: %s', exc)
            if catalog:
                self._event.emit('latest', catalog[0]['name'])
        threading.Thread(target=fetch, daemon=True, name='ProtonNews').start()

    @Property(float, notify=progressChanged)
    def progress(self): return self._progress

    @Property(str, notify=progressChanged)
    def transfer(self): return self._transfer

    def _update_transfer(self):
        """Pobrane / całość i prędkość, tylko w trakcie samego pobierania."""
        if not self._total_bytes or self._progress >= 100:
            self._transfer = ''
            return
        now, received = time.monotonic(), self._progress * self._total_bytes / 100
        if self._speed_mark is None:
            self._speed_mark = (now, received)
        elif now - self._speed_mark[0] >= 0.8:
            self._speed = max(0.0, (received - self._speed_mark[1]) / (now - self._speed_mark[0]))
            self._speed_mark = (now, received)
        self._transfer = transfer_text(self._progress, self._total_bytes, self._speed)

    @Property(str, notify=statusChanged)
    def status(self): return self._status

    @Property(str, notify=changed)
    def activeName(self): return self._active_name

    @Slot(str, object)
    def _receive(self, kind, value):
        if kind == 'progress':
            if value != self._progress:
                self._progress = value
                self._update_transfer()
                self.progressChanged.emit()
            return
        if kind == 'notice':
            self._status = message(value[0], value[1])
            self.statusChanged.emit()
            return
        if kind in ('status', 'error'):
            if kind == 'status':
                new_status = message(value)
            else:
                # znane błędy sieci i dysku mają gotowy polski opis
                explained = friendly_error(str(value))
                new_status = (explained if explained != str(value)
                              else message('protons.error', {'error': str(value)}))
            if new_status != self._status:
                self._status = new_status
                self.statusChanged.emit()
            return
        if kind == 'installed':
            serial, versions = value
            if serial != self._refresh_serial:
                return  # an older scan must not override a finished installation
            self._installed = versions
        elif kind == 'catalog':
            self._available = value
            if value:
                self._latest_release = value[0]['name']
        elif kind == 'latest':
            self._latest_release = value
        elif kind == 'done':
            self._busy = False
            self._active_name = ''
            self._total_bytes, self._transfer = 0, ''
            self.progressChanged.emit()
            # Results were collected in the worker, not on Qt's GUI thread.
            self._refresh_serial += 1
            if value is not None:
                self._installed = value
        else:
            return
        self.changed.emit()

    def _start(self, operation, name=""):
        if self._busy:
            return
        self._cancel.clear()
        self._busy = True
        self._active_name = name
        self._progress = 0
        self._status = ''
        self.changed.emit()
        self.progressChanged.emit()
        self.statusChanged.emit()
        def work():
            try:
                operation()
            except Cancelled:
                self._event.emit('status', 'protons.cancelled')
            except Exception as exc:
                logger.exception('Proton operation failed')
                self._event.emit('error', str(exc))
            finally:
                try:
                    versions = annotate_usage(installed_protons())
                except Exception:
                    logger.exception('Could not refresh installed Proton versions')
                    versions = None
                self._event.emit('done', versions)
        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    @Slot()
    def refreshInstalled(self):
        self._refresh_serial += 1
        serial = self._refresh_serial
        def scan():
            try:
                versions = annotate_usage(installed_protons())
            except Exception:
                logger.exception('Could not scan installed Proton versions')
                return
            self._event.emit('installed', (serial, versions))
        threading.Thread(target=scan, daemon=True, name='ProtonScan').start()

    @Slot()
    def refreshAvailable(self):
        def fetch():
            self._event.emit('status', 'protons.loading')
            try:
                catalog = fetch_catalog()
            except (RateLimited, requests.RequestException) as exc:
                cached, checked_at = cached_catalog()
                if cached:
                    self._event.emit('catalog', cached)
                limited = isinstance(exc, RateLimited)
                key = ('protons.rateLimited' if limited else 'protons.offline')
                values = {'time': date_format.format_datetime(
                    datetime.fromtimestamp(exc.reset)) if limited and exc.reset else '?'}
                if cached:
                    values['cached'] = date_format.format_datetime(datetime.fromtimestamp(checked_at))
                    key += '.cached'
                logger.warning('Proton release list not refreshed: %s', exc)
                self._event.emit('notice', (key, values))
                return
            if self._cancel.is_set(): raise Cancelled()
            self._event.emit('catalog', catalog)
            self._event.emit('status', 'protons.ready')
        self._start(fetch)

    @Slot(str)
    def download(self, name):
        release = next((item for item in self._available if item['name'] == name), None)
        if release:
            if not self._busy:
                self._total_bytes = int(release.get('size') or 0)
                self._speed, self._speed_mark, self._transfer = 0.0, None, ''
            def install():
                smooth_progress = ProgressLimiter(lambda p: self._event.emit('progress', p))
                install_release(release, self._cancel, smooth_progress,
                                lambda key: self._event.emit('status', key))
                self._event.emit('status', 'protons.installedSuccess')
            self._start(install, name)

    @Slot(str, bool)
    def setHidden(self, path, hidden):
        set_hidden(path, hidden)
        self.refreshInstalled()

    @Slot()
    def cancel(self): self._cancel.set()

    @Slot(str)
    def remove(self, path):
        if self._busy or game_process.is_game_running():
            self._status = message('protons.removeBlocked')
            self.statusChanged.emit()
            return
        item = next((p for p in self._installed if p['path'] == path and p['managed']), None)
        if not item: return
        from backend.instances import load_instances
        if any(i.proton_path == path for i in load_instances()):
            self._status = message('protons.inUse')
            self.statusChanged.emit()
            return
        target = Path(path).parent
        if target.parent.resolve() != managed_root().resolve() or target.is_symlink(): return
        # Removing a GE-Proton tree may delete thousands of files. Do it in
        # the worker, never in the Qt callback handling the button click.
        self._start(lambda: shutil.rmtree(target))

    def shutdown(self):
        self._cancel.set()
        if self._worker:
            self._worker.join(timeout=35)
