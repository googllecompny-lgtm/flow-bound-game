"""Helpers shared by the asset-tool tests: a throwaway local web server and manifest builders.

Everything here runs on this machine only (127.0.0.1). No test touches the internet.
"""

from __future__ import annotations

import hashlib
import io
import json
import stat
import sys
import tarfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOLS = Path(__file__).resolve().parent.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

EVIDENCE = "Read on 2026-12-25 on the test page: 'This test file is released under CC0.'"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Route(object):
    """What the test server answers for one path."""

    def __init__(self, body: bytes = b"", status: int = 200, fail_first: int = 0, fail_status: int = 503,
                 retry_after: Optional[str] = None, redirect: Optional[str] = None, truncate_first: int = 0,
                 declare_length: Optional[int] = None, send_length: bool = True, delay: float = 0.0) -> None:
        self.body = body
        self.status = status
        self.fail_first = fail_first          # answer fail_status this many times, then behave normally
        self.fail_status = fail_status
        self.retry_after = retry_after
        self.redirect = redirect              # answer 302 to this address
        self.truncate_first = truncate_first  # this many times, promise the full length but send half
        self.declare_length = declare_length  # lie about Content-Length
        self.send_length = send_length
        self.delay = delay
        self.hits = 0


class LocalServer(object):
    """A local HTTP server whose answers are set per path, and which records every request."""

    def __init__(self) -> None:
        self.routes = {}  # type: Dict[str, Route]
        self.requests = []  # type: List[Tuple[str, str]]
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *args: Any) -> None:  # keep test output quiet
                pass

            def do_GET(self) -> None:  # noqa: N802 (name fixed by the base class)
                with outer._lock:
                    outer.requests.append((self.path, self.headers.get("User-Agent", "")))
                    outer.active += 1
                    outer.max_active = max(outer.max_active, outer.active)
                try:
                    self._answer()
                finally:
                    with outer._lock:
                        outer.active -= 1

            def _answer(self) -> None:
                route = outer.routes.get(self.path)
                if route is None:
                    self.send_error(404)
                    return
                route.hits += 1
                if route.delay:
                    time.sleep(route.delay)
                if route.hits <= route.fail_first:
                    self.send_response(route.fail_status)
                    if route.retry_after is not None:
                        self.send_header("Retry-After", route.retry_after)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if route.redirect is not None:
                    self.send_response(302)
                    self.send_header("Location", route.redirect)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if route.status != 200:
                    self.send_error(route.status)
                    return
                body = route.body
                self.send_response(200)
                if route.send_length:
                    length = len(body) if route.declare_length is None else route.declare_length
                    self.send_header("Content-Length", str(length))
                self.send_header("Content-Type", "application/octet-stream")
                self.end_headers()
                if route.hits - route.fail_first <= route.truncate_first:
                    body = body[: len(body) // 2]
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05})
        self._thread.daemon = True
        self._thread.start()

    def url(self, path: str) -> str:
        return "http://127.0.0.1:%d%s" % (self.port, path)

    def paths(self) -> List[str]:
        return [path for path, _ in self.requests]

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def make_zip(files: Dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, files[name])
    return buffer.getvalue()


def make_zip_with_symlink(name: str, points_to: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        bundle.writestr(info, points_to)
        bundle.writestr(zipfile.ZipInfo("ok.txt", date_time=(2026, 1, 1, 0, 0, 0)), b"fine")
    return buffer.getvalue()


def make_tar(files: Dict[str, bytes], mode: str = "w:gz", links: Optional[Dict[str, Tuple[bytes, str]]] = None) -> bytes:
    """A tar archive. links maps a member name to (type, target), type being tarfile.SYMTYPE or LNKTYPE."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode=mode) as bundle:
        for name in sorted(files):
            info = tarfile.TarInfo(name)
            info.size = len(files[name])
            info.mtime = 0
            bundle.addfile(info, io.BytesIO(files[name]))
        for name, (kind, target) in sorted((links or {}).items()):
            info = tarfile.TarInfo(name)
            info.type = kind
            info.linkname = target
            info.mtime = 0
            bundle.addfile(info)
    return buffer.getvalue()


def item(item_id: str, url: str, data: bytes, dest: str, unpack: bool = False, **extra: Any) -> Dict[str, Any]:
    """A valid manifest item for the bytes in data."""
    entry = {
        "id": item_id,
        "title": "Test item %s" % item_id,
        "author": "Test Author",
        "page": "https://example.org/page/%s" % item_id,
        "url": url,
        "bytes": len(data),
        "sha256": sha256(data),
        "licence": "CC0-1.0",
        "licence_evidence": EVIDENCE,
        "restrictions": "none",
        "dest": dest,
        "unpack": unpack,
        "retrieved": "2026-12-25",
    }  # type: Dict[str, Any]
    entry.update(extra)
    return entry


def write_manifest(folder: Path, stem: str, items: List[Dict[str, Any]], source: Optional[str] = None, **extra: Any) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    data = {"source": source or (stem + ".example"), "items": items}  # type: Dict[str, Any]
    data.update(extra)
    path = folder / (stem + ".json")
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def write_policy(folder: Path, hosts: Optional[Dict[str, Dict[str, str]]] = None,
                 allowed_licences: Optional[List[str]] = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "policy.json"
    path.write_text(json.dumps({"hosts": hosts or {}, "allowed_licences": allowed_licences or ["CC0-1.0"]}),
                    encoding="utf-8")
    return path


class Lines(object):
    """Collects what a tool prints, so tests can read it."""

    def __init__(self) -> None:
        self.lines = []  # type: List[str]

    def __call__(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


class Sleeps(object):
    """Stands in for time.sleep: records the pauses instead of waiting."""

    def __init__(self) -> None:
        self.calls = []  # type: List[float]

    def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)
