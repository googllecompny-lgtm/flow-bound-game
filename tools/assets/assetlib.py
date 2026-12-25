"""Shared code for the third-party asset tools.

What it holds: the manifest rules (one place decides what a valid manifest is), safe
path handling for the download cache, the polite downloader, and safe unpacking of
archives. It is a library, not a command: the tools beside it import it.

    fetch_assets.py         download and verify what the manifests list
    validate_manifests.py   check the manifests without touching the network
    pin_candidates.py       turn a proposed item into a pinned manifest item
    make_ledger.py          build the asset licence ledger from the CSV files
    render_surface_previews.py  Blender script: render cached surfaces and skies as tiles
    make_contact_sheets.py  lay out preview sheets from the tiles and the cached files

Standard library only, Python 3.8 or newer. No absolute paths: every default location
is worked out from where this file sits in the repository.
"""

from __future__ import annotations

import datetime
import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import stat
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

# --------------------------------------------------------------------------- locations

TOOL_NAME = "asset-fetch"
TOOL_VERSION = "0.1"
DEFAULT_USER_AGENT = "%s/%s" % (TOOL_NAME, TOOL_VERSION)

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent.parent
MANIFEST_DIR = REPO_ROOT / "Art" / "ThirdParty" / "manifests"
CACHE_DIR = REPO_ROOT / "Art" / "ThirdParty" / "_cache"
LEDGER_DIR = REPO_ROOT / "docs" / "legal" / "ledger"
LEDGER_DOC = REPO_ROOT / "docs" / "legal" / "asset-licence-ledger.md"
CANDIDATE_DIR = TOOLS_DIR / "candidates"
POLICY_FILE = TOOLS_DIR / "source_policy.json"
CONFIG_FILE = TOOLS_DIR / "fetch_config.json"

CACHE_PREFIX = "Art/ThirdParty/_cache/"
PART_SUFFIX = ".part"
UNPACK_MARKER = ".unpacked.json"

# --------------------------------------------------------------------------- manifest rules

ITEM_REQUIRED = (
    "id", "title", "author", "page", "url", "bytes", "sha256", "licence",
    "licence_evidence", "restrictions", "dest", "unpack", "retrieved",
)
# Optional keys this project's tools understand. Anything else is reported as a warning.
ITEM_OPTIONAL = ("manual", "notes")
TOP_REQUIRED = ("source", "items")
TOP_OPTIONAL = ("notes",)

ARCHIVE_SUFFIXES = (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tbz2", ".txz", ".tar", ".zip")

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_WINDOWS_BAD_CHARS = set('<>:"|?*')
_WINDOWS_RESERVED = {
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
}

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


class Problem(object):
    """One finding of the validator. level is 'error' or 'warning'."""

    def __init__(self, level: str, where: str, message: str) -> None:
        self.level = level
        self.where = where
        self.message = message

    def __str__(self) -> str:
        return "%s: %s: %s" % (self.level.upper(), self.where, self.message)

    def __repr__(self) -> str:  # helps test failure messages
        return "Problem(%r, %r, %r)" % (self.level, self.where, self.message)


class Item(object):
    """One manifest item, after validation. Paths are relative to the cache folder."""

    def __init__(self, manifest_stem: str, source: str, raw: Dict[str, Any], dest: PurePosixPath) -> None:
        self.manifest_stem = manifest_stem
        self.source = source
        self.raw = raw
        self.id = raw["id"]  # type: str
        self.title = raw["title"]  # type: str
        self.author = raw["author"]  # type: str
        self.page = raw["page"]  # type: str
        self.url = raw["url"]  # type: str
        self.bytes = raw["bytes"]  # type: int
        self.sha256 = raw["sha256"].lower()  # type: str
        self.licence = raw["licence"]  # type: str
        self.licence_evidence = raw["licence_evidence"]  # type: str
        self.restrictions = raw["restrictions"]  # type: str
        self.dest = dest
        self.unpack = raw["unpack"]  # type: bool
        self.retrieved = raw["retrieved"]  # type: str
        self.manual = bool(raw.get("manual", False))

    @property
    def label(self) -> str:
        return "%s/%s" % (self.manifest_stem, self.id)

    @property
    def unpack_dir(self) -> Optional[PurePosixPath]:
        return unpack_dir_for(self.dest) if self.unpack else None


class Manifest(object):
    def __init__(self, path: Path, source: str, items: List[Item], notes: str = "") -> None:
        self.path = path
        self.stem = path.stem
        self.source = source
        self.items = items
        self.notes = notes


# --------------------------------------------------------------------------- small helpers

def is_loopback(host: Optional[str]) -> bool:
    return (host or "").lower() in LOOPBACK_HOSTS


def archive_suffix(name: str) -> Optional[str]:
    lower = name.lower()
    for suffix in ARCHIVE_SUFFIXES:
        if lower.endswith(suffix):
            return suffix
    return None


def unpack_dir_for(dest: PurePosixPath) -> PurePosixPath:
    """Folder an archive is unpacked into: the archive's path without its extension."""
    suffix = archive_suffix(dest.name)
    if suffix is None:
        raise ValueError("%s is not a supported archive (%s)" % (dest, ", ".join(ARCHIVE_SUFFIXES)))
    return dest.with_name(dest.name[: -len(suffix)])


def check_relative_path(text: str, what: str) -> PurePosixPath:
    """Return text as a safe relative POSIX path, or raise ValueError saying what is wrong.

    Safe means: it cannot leave the folder it is joined to, and it can be created on
    Windows, macOS and Linux alike.
    """
    if not isinstance(text, str) or not text:
        raise ValueError("%s is empty" % what)
    if _CONTROL_RE.search(text):
        raise ValueError("%s contains a control character" % what)
    if "\\" in text:
        raise ValueError("%s uses a backslash; use forward slashes" % what)
    if text.startswith("/") or text.startswith("~"):
        raise ValueError("%s must be a relative path, not %r" % (what, text))
    if re.match(r"^[A-Za-z]:", text):
        raise ValueError("%s must not start with a drive letter" % what)
    parts = text.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise ValueError("%s has an empty, '.' or '..' part: %r" % (what, text))
        if part != part.strip() or part.endswith("."):
            raise ValueError("%s has a part with leading or trailing spaces or a trailing dot: %r" % (what, part))
        if any(ch in _WINDOWS_BAD_CHARS for ch in part):
            raise ValueError("%s has a character Windows does not allow in file names: %r" % (what, part))
        if part.split(".")[0].lower() in _WINDOWS_RESERVED:
            raise ValueError("%s uses a name Windows reserves: %r" % (what, part))
    return PurePosixPath(*parts)


def normalise_dest(dest: str) -> PurePosixPath:
    """A manifest 'dest' as a path relative to the cache folder.

    Both spellings are accepted: 'ambientcg/File.zip' and
    'Art/ThirdParty/_cache/ambientcg/File.zip'.
    """
    if isinstance(dest, str) and dest.startswith(CACHE_PREFIX):
        dest = dest[len(CACHE_PREFIX):]
    path = check_relative_path(dest, "dest")
    if path.name.endswith(PART_SUFFIX):
        raise ValueError("dest must not end with %s (that suffix is used for unfinished downloads)" % PART_SUFFIX)
    if path.name == UNPACK_MARKER:
        raise ValueError("dest must not be named %s" % UNPACK_MARKER)
    if len(path.parts) < 2:
        raise ValueError("dest must sit in a folder named after its source, for example 'ambientcg/%s'" % path.name)
    return path


def inside(root: Path, relative: PurePosixPath) -> Path:
    """Join relative onto root and make sure the result really is inside root.

    Symbolic links are resolved first, so a link planted in the cache cannot redirect a
    write to somewhere else on the disk.
    """
    root_resolved = root.resolve()
    target = root_resolved.joinpath(*relative.parts)
    resolved = target.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError:
        raise ValueError("%s would be written outside %s" % (relative, root))
    return target


def sha256_file(path: Path, chunk: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def human_bytes(count: float) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if abs(count) < 1024.0 or unit == "GB":
            return ("%d %s" % (count, unit)) if unit == "bytes" else ("%.1f %s" % (count, unit))
        count /= 1024.0
    return "%d bytes" % count


def today_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def check_iso_date(text: Any, what: str = "date") -> str:
    """Return text if it is a real calendar date written as YYYY-MM-DD, else raise ValueError."""
    if not isinstance(text, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        raise ValueError("%s must be a date written as YYYY-MM-DD" % what)
    try:
        datetime.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        raise ValueError("%s must be a date written as YYYY-MM-DD" % what)
    return text


# --------------------------------------------------------------------------- source policy

GENERIC_AGENT_NAMES = (
    # Names that say nothing about who is calling. The first two entries and several of the
    # others are the examples Poly Haven gives of names that do not meet its API terms.
    "asset-fetch", "myapp", "curl", "wget", "node", "python-requests", "python-urllib",
    "python", "mozilla", "okhttp", "java", "go-http-client", "libwww-perl", "axios",
)


def user_agent_is_generic(user_agent: str) -> bool:
    product = re.split(r"[/\s(]", user_agent.strip(), maxsplit=1)[0].lower()
    return product in GENERIC_AGENT_NAMES or not product


def check_user_agent(user_agent: str) -> None:
    if not user_agent or len(user_agent) > 200 or not re.match(r"^[\x20-\x7e]+$", user_agent):
        raise ValueError("the User-Agent must be 1 to 200 plain ASCII characters on one line")


class Policy(object):
    """Rules found when each source's terms were read. See docs/legal/README.md.

    mode 'auto'      the tools may download with their default User-Agent
    mode 'identify'  the tools download only with a User-Agent that names the project
    mode 'manual'    the tools never download; a person fetches the file in a browser
    """

    def __init__(self, hosts: Optional[Dict[str, Dict[str, str]]] = None,
                 allowed_licences: Optional[Iterable[str]] = None) -> None:
        self.hosts = {}  # type: Dict[str, Dict[str, str]]
        for host, rule in (hosts or {}).items():
            mode = rule.get("mode")
            if mode not in ("auto", "identify", "manual"):
                raise ValueError("source policy: host %s has unknown mode %r" % (host, mode))
            self.hosts[host.lower().strip(".")] = {"mode": mode, "reason": rule.get("reason", "")}
        self.allowed_licences = tuple(allowed_licences) if allowed_licences is not None else ("CC0-1.0",)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Policy":
        path = POLICY_FILE if path is None else path
        if not path.exists():
            return cls()
        with open(str(path), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return cls(hosts=data.get("hosts", {}), allowed_licences=data.get("allowed_licences"))

    def rule_for(self, host: Optional[str]) -> Tuple[str, str]:
        """(mode, reason) for a host. A rule for example.org also covers www.example.org."""
        host = (host or "").lower().strip(".")
        best = None  # type: Optional[str]
        for known in self.hosts:
            if host == known or host.endswith("." + known):
                if best is None or len(known) > len(best):
                    best = known
        if best is None:
            return "auto", ""
        return self.hosts[best]["mode"], self.hosts[best]["reason"]


class PolicyError(Exception):
    """A download was refused by this project's own rules, before any request was sent."""


def check_url(url: str, what: str = "url") -> urllib.parse.SplitResult:
    """Parse a download or page URL and refuse anything that is not plain https."""
    if not isinstance(url, str) or not url:
        raise ValueError("%s is empty" % what)
    if _CONTROL_RE.search(url) or " " in url:
        raise ValueError("%s contains a space or a control character" % what)
    parts = urllib.parse.urlsplit(url)
    if not parts.hostname:
        raise ValueError("%s has no host name: %r" % (what, url))
    if parts.username or parts.password:
        raise ValueError("%s must not contain a user name or password" % what)
    if parts.scheme == "https":
        return parts
    if parts.scheme == "http" and is_loopback(parts.hostname):
        return parts  # plain http is accepted for this machine only, which is what the tests use
    raise ValueError("%s must start with https:// (got %r)" % (what, url))


def check_download_allowed(url: str, policy: Policy, user_agent: str) -> None:
    """Raise PolicyError if this project's rules say the tools must not request url."""
    try:
        parts = check_url(url)
    except ValueError as error:
        raise PolicyError(str(error))
    mode, reason = policy.rule_for(parts.hostname)
    if mode == "manual":
        raise PolicyError(
            "%s is a download-by-hand source: %s" % (parts.hostname, reason or "see docs/legal/README.md"))
    if mode == "identify" and user_agent_is_generic(user_agent):
        raise PolicyError(
            "%s asks every client to name itself, and %r is a generic name. Set the project's own "
            "User-Agent (see tools/assets/README.md). Reason on record: %s"
            % (parts.hostname, user_agent, reason or "see docs/legal/README.md"))


def resolve_user_agent(cli_value: Optional[str] = None, config_file: Optional[Path] = None,
                       environ: Optional[Dict[str, str]] = None) -> str:
    """The User-Agent to send: command line first, then the environment, then the config file."""
    environ = os.environ if environ is None else environ
    config_file = CONFIG_FILE if config_file is None else config_file
    value = cli_value or environ.get("ASSET_FETCH_USER_AGENT") or ""
    if not value and config_file.exists():
        with open(str(config_file), "r", encoding="utf-8") as handle:
            value = (json.load(handle).get("user_agent") or "")
    value = value.strip() or DEFAULT_USER_AGENT
    check_user_agent(value)
    return value


# --------------------------------------------------------------------------- validation

def _is_text(value: Any, minimum: int = 1) -> bool:
    return isinstance(value, str) and len(value.strip()) >= minimum and not _CONTROL_RE.search(value)


def validate_item(raw: Any, where: str, manifest_stem: str, policy: Policy) -> Tuple[Optional[PurePosixPath], List[Problem]]:
    """Check one item. Returns its normalised dest (or None) and the problems found."""
    problems = []  # type: List[Problem]

    def error(message: str) -> None:
        problems.append(Problem("error", where, message))

    def warning(message: str) -> None:
        problems.append(Problem("warning", where, message))

    if not isinstance(raw, dict):
        error("an item must be a JSON object")
        return None, problems
    missing = [key for key in ITEM_REQUIRED if key not in raw]
    if missing:
        error("missing key(s): %s" % ", ".join(missing))
    for key in raw:
        if key not in ITEM_REQUIRED and key not in ITEM_OPTIONAL:
            warning("unknown key %r is ignored by the tools" % key)

    for key in ("id", "title", "author", "licence", "restrictions"):
        if key in raw and not _is_text(raw[key]):
            error("%s must be a non-empty line of text" % key)
    if "id" in raw and _is_text(raw["id"]) and raw["id"] != raw["id"].strip():
        error("id has leading or trailing spaces")

    for key in ("page", "url"):
        if key in raw:
            try:
                check_url(raw[key], key)
            except ValueError as problem:
                error(str(problem))

    if "bytes" in raw:
        if isinstance(raw["bytes"], bool) or not isinstance(raw["bytes"], int) or raw["bytes"] <= 0:
            error("bytes must be a whole number greater than 0 (the exact size of the file)")
    if "sha256" in raw:
        if not isinstance(raw["sha256"], str) or not SHA256_RE.match(raw["sha256"].lower()):
            error("sha256 must be 64 hexadecimal characters")
        elif raw["sha256"] != raw["sha256"].lower():
            warning("sha256 is written in upper case; lower case is the convention")
    if "licence" in raw and _is_text(raw["licence"]) and raw["licence"] not in policy.allowed_licences:
        error("licence %r is not on the allowed list (%s); see tools/assets/source_policy.json"
              % (raw["licence"], ", ".join(policy.allowed_licences)))
    if "licence_evidence" in raw:
        if not isinstance(raw["licence_evidence"], str) or len(raw["licence_evidence"].strip()) < 20:
            error("licence_evidence must say where and when the licence was read, with the sentence relied on")
        elif not re.search(r"\b20\d\d\b", raw["licence_evidence"]):
            warning("licence_evidence does not seem to say when the licence was read")
    if "unpack" in raw and not isinstance(raw["unpack"], bool):
        error("unpack must be true or false")
    if "manual" in raw and not isinstance(raw["manual"], bool):
        error("manual must be true or false")
    if "notes" in raw and not isinstance(raw["notes"], str):
        error("notes must be text")
    if "retrieved" in raw:
        try:
            check_iso_date(raw["retrieved"], "retrieved")
        except ValueError as problem:
            error(str(problem))

    dest = None  # type: Optional[PurePosixPath]
    if "dest" in raw:
        try:
            dest = normalise_dest(raw["dest"])
        except ValueError as problem:
            error(str(problem))
    if dest is not None:
        if dest.parts[0] != manifest_stem:
            warning("dest is in folder %r, but the convention is a folder named after the manifest (%r)"
                    % (dest.parts[0], manifest_stem))
        if raw.get("unpack") is True and archive_suffix(dest.name) is None:
            error("unpack is true but dest is not an archive this tool can open (%s)" % ", ".join(ARCHIVE_SUFFIXES))

    if "url" in raw and isinstance(raw["url"], str):
        try:
            host = check_url(raw["url"]).hostname
        except ValueError:
            host = None
        if host is not None:
            mode, reason = policy.rule_for(host)
            if mode == "manual" and raw.get("manual") is not True:
                error("%s is a download-by-hand source (%s); the item needs \"manual\": true" % (host, reason))
    return dest, problems


def load_manifest_file(path: Path, policy: Policy) -> Tuple[Optional[Manifest], List[Problem]]:
    """Read and check one manifest file."""
    problems = []  # type: List[Problem]
    where = path.name
    try:
        with open(str(path), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        return None, [Problem("error", where, "cannot be read as JSON: %s" % error)]
    if not isinstance(data, dict):
        return None, [Problem("error", where, "the top level must be a JSON object")]
    for key in TOP_REQUIRED:
        if key not in data:
            problems.append(Problem("error", where, "missing top-level key %r" % key))
    for key in data:
        if key not in TOP_REQUIRED and key not in TOP_OPTIONAL:
            problems.append(Problem("warning", where, "unknown top-level key %r is ignored by the tools" % key))
    if "source" in data and not _is_text(data["source"]):
        problems.append(Problem("error", where, "source must be a non-empty line of text"))
    if "notes" in data and not isinstance(data["notes"], str):
        problems.append(Problem("error", where, "notes must be text"))
    raw_items = data.get("items")
    if "items" in data and not isinstance(raw_items, list):
        problems.append(Problem("error", where, "items must be a list"))
        raw_items = None
    try:
        check_relative_path(path.stem, "manifest file name")
    except ValueError as error:
        problems.append(Problem("error", where, str(error)))

    items = []  # type: List[Item]
    seen_ids = {}  # type: Dict[str, int]
    for index, raw in enumerate(raw_items or []):
        label = raw.get("id") if isinstance(raw, dict) and isinstance(raw.get("id"), str) else None
        item_where = "%s item %d%s" % (where, index + 1, " (%s)" % label if label else "")
        dest, found = validate_item(raw, item_where, path.stem, policy)
        problems.extend(found)
        if label is not None:
            if label in seen_ids:
                problems.append(Problem("error", item_where, "id %r is already used by item %d" % (label, seen_ids[label])))
            seen_ids[label] = index + 1
        if dest is not None and not any(p.level == "error" for p in found):
            items.append(Item(path.stem, data.get("source", ""), raw, dest))
    if any(p.level == "error" for p in problems):
        return None, problems
    return Manifest(path, data["source"], items, data.get("notes", "")), problems


def load_manifests(manifest_dir: Optional[Path] = None, policy: Optional[Policy] = None) -> Tuple[List[Manifest], List[Problem]]:
    """Read every *.json in the manifest folder, in name order, and check them as a set."""
    manifest_dir = MANIFEST_DIR if manifest_dir is None else manifest_dir
    policy = Policy.load() if policy is None else policy
    manifests = []  # type: List[Manifest]
    problems = []  # type: List[Problem]
    if not manifest_dir.is_dir():
        return manifests, [Problem("error", str(manifest_dir), "the manifest folder does not exist")]
    for path in sorted(manifest_dir.glob("*.json"), key=lambda p: p.name.lower()):
        manifest, found = load_manifest_file(path, policy)
        problems.extend(found)
        if manifest is not None:
            manifests.append(manifest)

    # Checks across all manifests: no two items may write to the same place.
    claimed = {}  # type: Dict[str, str]
    hashes = {}  # type: Dict[str, str]
    for manifest in manifests:
        for item in manifest.items:
            for path_claimed in (item.dest, item.unpack_dir):
                if path_claimed is None:
                    continue
                key = str(path_claimed).lower()
                if key in claimed:
                    problems.append(Problem("error", item.label, "%s is already used by %s" % (path_claimed, claimed[key])))
                claimed[key] = item.label
            if item.sha256 in hashes:
                problems.append(Problem("warning", item.label, "same file (sha256) as %s" % hashes[item.sha256]))
            hashes[item.sha256] = item.label
    for manifest in manifests:
        for item in manifest.items:
            for other_key, other_label in claimed.items():
                if other_label == item.label:
                    continue
                if str(item.dest).lower().startswith(other_key + "/"):
                    problems.append(Problem("error", item.label, "dest %s is inside a path used by %s" % (item.dest, other_label)))
    return manifests, problems


def has_errors(problems: Iterable[Problem]) -> bool:
    return any(problem.level == "error" for problem in problems)


def select_manifests(manifests: List[Manifest], only: Optional[List[str]]) -> Tuple[List[Manifest], List[str]]:
    """Apply --only. A name matches a manifest's file name (without .json) or its source text."""
    if not only:
        return manifests, []
    wanted = [name.strip().lower() for chunk in only for name in chunk.split(",") if name.strip()]
    chosen = [m for m in manifests if m.stem.lower() in wanted or m.source.lower() in wanted]
    known = set()
    for manifest in manifests:
        known.add(manifest.stem.lower())
        known.add(manifest.source.lower())
    unknown = [name for name in wanted if name not in known]
    return chosen, unknown


# --------------------------------------------------------------------------- downloading

class DownloadError(Exception):
    """A download failed. transient says whether trying again could help."""

    def __init__(self, message: str, transient: bool = False, retry_after: Optional[float] = None) -> None:
        Exception.__init__(self, message)
        self.transient = transient
        self.retry_after = retry_after


class DownloadResult(object):
    def __init__(self, size: int, sha256: str, final_url: str, attempts: int) -> None:
        self.size = size
        self.sha256 = sha256
        self.final_url = final_url
        self.attempts = attempts


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    """Follow redirects, but apply the same rules to every hop as to the listed URL."""

    max_redirections = 5

    def __init__(self, policy: Policy, user_agent: str) -> None:
        self._policy = policy
        self._user_agent = user_agent
        self.last_target = None  # type: Optional[str]

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        try:
            check_download_allowed(newurl, self._policy, self._user_agent)
        except PolicyError as error:
            raise DownloadError("redirect refused: %s" % error, transient=False)
        self.last_target = newurl
        return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)


TRANSIENT_STATUS = (408, 425, 429, 500, 502, 503, 504)

# What Python reports when a proxy between this machine and the internet refuses to connect
# to a host (an office firewall, or a cloud session's list of allowed hosts). Trying again
# cannot help, so this is not treated as a passing fault.
_PROXY_REFUSAL_RE = re.compile(r"Tunnel connection failed: (401|403|407)\b")


def proxy_refusal(error: BaseException) -> Optional[str]:
    """The status a proxy refused a connection with, or None if the error is something else."""
    match = _PROXY_REFUSAL_RE.search(str(error))
    return match.group(1) if match else None


def _retry_after_seconds(headers: Any, ceiling: float) -> Optional[float]:
    value = headers.get("Retry-After") if headers is not None else None
    if value and str(value).strip().isdigit():
        return min(float(str(value).strip()), ceiling)
    return None


def _download_once(url: str, part_path: Path, expected_bytes: Optional[int], max_bytes: int,
                   user_agent: str, policy: Policy, timeout: float) -> Tuple[int, str, str]:
    """One attempt. Returns (size, sha256, final URL). Raises DownloadError."""
    host = urllib.parse.urlsplit(url).hostname
    redirects = _CheckedRedirects(policy, user_agent)
    handlers = [redirects]  # type: List[Any]
    if is_loopback(host):
        handlers.append(urllib.request.ProxyHandler({}))  # never send local test traffic to a proxy
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={
        "User-Agent": user_agent,
        "Accept": "*/*",
        "Accept-Encoding": "identity",  # the listed size and sha256 are of the file as stored
    })
    limit = expected_bytes if expected_bytes is not None else max_bytes
    digest = hashlib.sha256()
    size = 0
    try:
        response = opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        raise DownloadError("the server answered %d %s" % (error.code, error.reason),
                            transient=error.code in TRANSIENT_STATUS,
                            retry_after=_retry_after_seconds(error.headers, 120.0))
    except DownloadError:
        raise
    except (urllib.error.URLError, socket.timeout, ConnectionError, http.client.HTTPException, OSError) as error:
        status = proxy_refusal(error)
        if status is not None:
            blocked = urllib.parse.urlsplit(redirects.last_target or url).hostname
            raise DownloadError(
                "this machine's network does not allow connections to %s%s (its proxy answered %s). Allow that "
                "host in the network settings, or run this on a machine that can reach it"
                % (blocked, " (the listed address forwards there)" if redirects.last_target else "", status),
                transient=False)
        raise DownloadError("could not connect: %s" % error, transient=True)
    try:
        final_url = response.geturl()
        declared = response.headers.get("Content-Length")
        if declared is not None and declared.strip().isdigit():
            declared_size = int(declared.strip())
            if expected_bytes is not None and declared_size != expected_bytes:
                raise DownloadError(
                    "the server offers %d bytes but the manifest lists %d; the file upstream has changed"
                    % (declared_size, expected_bytes), transient=False)
            if declared_size > max_bytes:
                raise DownloadError("the file is %s, above the %s limit" % (
                    human_bytes(declared_size), human_bytes(max_bytes)), transient=False)
        with open(str(part_path), "wb") as handle:
            while True:
                try:
                    block = response.read(256 * 1024)
                except (socket.timeout, ConnectionError, http.client.HTTPException, OSError) as error:
                    raise DownloadError("the transfer was cut off after %d bytes: %s" % (size, error), transient=True)
                if not block:
                    break
                size += len(block)
                if size > limit:
                    raise DownloadError("the server sent more than the %d bytes expected" % limit, transient=False)
                digest.update(block)
                handle.write(block)
    finally:
        response.close()
    if expected_bytes is not None and size < expected_bytes:
        raise DownloadError("only %d of %d bytes arrived" % (size, expected_bytes), transient=True)
    return size, digest.hexdigest(), final_url


def download(url: str, target: Path, expected_bytes: Optional[int] = None, expected_sha256: Optional[str] = None,
             user_agent: str = DEFAULT_USER_AGENT, policy: Optional[Policy] = None, timeout: float = 60.0,
             retries: int = 4, backoff: float = 2.0, max_bytes: int = 512 * 1024 * 1024,
             sleep: Callable[[float], None] = time.sleep, log: Callable[[str], None] = print) -> DownloadResult:
    """Download url to target, one request at a time, and keep the file only if it checks out.

    The data goes to 'target.part' first and is renamed into place after the size and
    the sha256 match, so a file under its final name has always passed its checks.
    Transient failures (timeouts, dropped connections, 408/425/429/5xx) are retried
    with a growing pause; anything else fails at once.
    With no expected size or sha256 (pinning), the measured values are returned.
    """
    policy = Policy() if policy is None else policy
    check_user_agent(user_agent)
    check_download_allowed(url, policy, user_agent)
    target.parent.mkdir(parents=True, exist_ok=True)
    part_path = target.with_name(target.name + PART_SUFFIX)
    attempts = 0
    last_error = None  # type: Optional[DownloadError]
    while attempts <= retries:
        attempts += 1
        try:
            size, digest, final_url = _download_once(
                url, part_path, expected_bytes, max_bytes, user_agent, policy, timeout)
            if expected_sha256 is not None and digest != expected_sha256.lower():
                raise DownloadError(
                    "sha256 is %s but the manifest lists %s; the file is not the one that was checked"
                    % (digest, expected_sha256.lower()), transient=False)
            os.replace(str(part_path), str(target))
            return DownloadResult(size, digest, final_url, attempts)
        except DownloadError as error:
            last_error = error
            if part_path.exists():
                part_path.unlink()
            if not error.transient or attempts > retries:
                break
            pause = error.retry_after if error.retry_after is not None else min(backoff * (2 ** (attempts - 1)), 60.0)
            log("    attempt %d failed (%s); waiting %.0f s before trying again" % (attempts, error, pause))
            sleep(pause)
    assert last_error is not None
    raise DownloadError("%s (after %d attempt%s)" % (last_error, attempts, "" if attempts == 1 else "s"),
                        transient=last_error.transient)


# --------------------------------------------------------------------------- unpacking

class UnpackError(Exception):
    pass


class UnpackLimits(object):
    def __init__(self, max_files: int = 20000, max_total_bytes: int = 4 * 1024 ** 3,
                 max_file_bytes: int = 2 * 1024 ** 3) -> None:
        self.max_files = max_files
        self.max_total_bytes = max_total_bytes
        self.max_file_bytes = max_file_bytes


def _member_path(name: str) -> PurePosixPath:
    """A safe relative path for an archive member, or UnpackError."""
    cleaned = name.replace("\\", "/")
    while cleaned.endswith("/"):
        cleaned = cleaned[:-1]
    try:
        return check_relative_path(cleaned, "archive member")
    except ValueError as error:
        raise UnpackError("unsafe or unusable name in the archive: %r (%s)" % (name, error))


def _copy_limited(source: Any, target: Path, declared: int, limits: UnpackLimits, budget: List[int]) -> int:
    written = 0
    with open(str(target), "wb") as handle:
        while True:
            block = source.read(256 * 1024)
            if not block:
                break
            written += len(block)
            budget[0] += len(block)
            if written > limits.max_file_bytes or written > max(declared, 0) + 1024:
                raise UnpackError("a file in the archive is larger than it declares or than the limit")
            if budget[0] > limits.max_total_bytes:
                raise UnpackError("the archive unpacks to more than the %s limit" % human_bytes(limits.max_total_bytes))
            handle.write(block)
    return written


def _unpack_zip(archive: Path, staging: Path, limits: UnpackLimits) -> List[Tuple[str, int]]:
    files = []  # type: List[Tuple[str, int]]
    budget = [0]
    with zipfile.ZipFile(str(archive)) as bundle:
        infos = bundle.infolist()
        if len(infos) > limits.max_files:
            raise UnpackError("the archive holds %d entries, above the limit of %d" % (len(infos), limits.max_files))
        if sum(info.file_size for info in infos) > limits.max_total_bytes:
            raise UnpackError("the archive unpacks to more than the %s limit" % human_bytes(limits.max_total_bytes))
        seen = set()
        for info in infos:
            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise UnpackError("the archive contains a symbolic link (%r); refusing to unpack" % info.filename)
            if info.is_dir():
                _member_path(info.filename)  # still has to be a safe name
                continue
            relative = _member_path(info.filename)
            key = str(relative).lower()
            if key in seen:
                raise UnpackError("the archive contains %r twice (or names that differ only in case)" % str(relative))
            seen.add(key)
            if info.flag_bits & 0x1:
                raise UnpackError("the archive is password-protected")
            target = inside(staging, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(info) as source:
                written = _copy_limited(source, target, info.file_size, limits, budget)
            files.append((str(relative), written))
    return files


def _unpack_tar(archive: Path, staging: Path, limits: UnpackLimits) -> List[Tuple[str, int]]:
    files = []  # type: List[Tuple[str, int]]
    budget = [0]
    seen = set()
    count = 0
    with tarfile.open(str(archive), "r:*") as bundle:
        for member in bundle:
            count += 1
            if count > limits.max_files:
                raise UnpackError("the archive holds more than %d entries" % limits.max_files)
            if member.isdir():
                _member_path(member.name)
                continue
            if not member.isreg():
                raise UnpackError("the archive contains a link or special file (%r); refusing to unpack" % member.name)
            relative = _member_path(member.name)
            key = str(relative).lower()
            if key in seen:
                raise UnpackError("the archive contains %r twice (or names that differ only in case)" % str(relative))
            seen.add(key)
            source = bundle.extractfile(member)
            if source is None:
                raise UnpackError("cannot read %r from the archive" % member.name)
            target = inside(staging, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            with source:
                written = _copy_limited(source, target, member.size, limits, budget)
            files.append((str(relative), written))
    return files


def read_marker(unpack_dir: Path) -> Optional[Dict[str, Any]]:
    marker = unpack_dir / UNPACK_MARKER
    if not marker.is_file():
        return None
    try:
        with open(str(marker), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def unpack_state(unpack_dir: Path, archive_sha256: str) -> Tuple[bool, str]:
    """(complete, explanation) for an unpacked folder, judged without reading the archive."""
    marker = read_marker(unpack_dir)
    if marker is None:
        return False, "not unpacked yet" if not unpack_dir.exists() else "unpacked folder has no record file"
    if marker.get("archive_sha256") != archive_sha256:
        return False, "unpacked from a different archive"
    for name, size in marker.get("files", []):
        path = unpack_dir.joinpath(*PurePosixPath(name).parts)
        if not path.is_file():
            return False, "unpacked file %s is missing" % name
        if path.stat().st_size != size:
            return False, "unpacked file %s has changed size" % name
    return True, "%d file(s)" % len(marker.get("files", []))


def safe_unpack(archive: Path, unpack_dir: Path, archive_sha256: str,
                limits: Optional[UnpackLimits] = None) -> List[Tuple[str, int]]:
    """Unpack archive into unpack_dir, replacing what was there, without trusting the archive.

    Every member name is checked before anything is written; links, special files,
    absolute paths, '..' parts and duplicate names are refused. The files are written
    to a staging folder beside the target and moved into place only when the whole
    archive has unpacked cleanly, so a refused archive leaves nothing behind.
    """
    limits = UnpackLimits() if limits is None else limits
    suffix = archive_suffix(archive.name)
    if suffix is None:
        raise UnpackError("%s is not an archive this tool can open" % archive.name)
    staging = unpack_dir.with_name(unpack_dir.name + ".unpacking")
    if staging.exists():
        shutil.rmtree(str(staging))
    staging.mkdir(parents=True)
    try:
        try:
            if suffix == ".zip":
                files = _unpack_zip(archive, staging, limits)
            else:
                files = _unpack_tar(archive, staging, limits)
        except (zipfile.BadZipFile, tarfile.TarError, EOFError, ValueError, RuntimeError, NotImplementedError) as error:
            raise UnpackError("the archive could not be read: %s" % error)
        files.sort()
        with open(str(staging / UNPACK_MARKER), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"archive_sha256": archive_sha256, "tool": DEFAULT_USER_AGENT,
                       "files": [[name, size] for name, size in files]}, handle, indent=1)
            handle.write("\n")
        if unpack_dir.exists():
            shutil.rmtree(str(unpack_dir))
        os.replace(str(staging), str(unpack_dir))
    finally:
        if staging.exists():
            shutil.rmtree(str(staging), ignore_errors=True)
    return files


# --------------------------------------------------------------------------- ledger files

LEDGER_COLUMNS = (
    "item", "source_page", "download_url", "author", "licence", "licence_evidence",
    "date_retrieved", "sha256", "restrictions", "used_for", "in_repository",
)


def read_ledger_csv(path: Path) -> Tuple[List[Dict[str, str]], List[Problem]]:
    """Read one ledger CSV. The header must be exactly LEDGER_COLUMNS, in that order."""
    import csv
    problems = []  # type: List[Problem]
    rows = []  # type: List[Dict[str, str]]
    try:
        with open(str(path), "r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            table = [row for row in reader]
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        return rows, [Problem("error", path.name, "cannot be read as a UTF-8 CSV file: %s" % error)]
    if not table:
        return rows, [Problem("error", path.name, "is empty; the first line must name the columns")]
    header = [cell.strip() for cell in table[0]]
    if tuple(header) != LEDGER_COLUMNS:
        return rows, [Problem("error", path.name, "the first line must be exactly: %s" % ",".join(LEDGER_COLUMNS))]
    for number, cells in enumerate(table[1:], start=2):
        if not any(cell.strip() for cell in cells):
            continue  # blank line
        if len(cells) != len(LEDGER_COLUMNS):
            problems.append(Problem("error", "%s line %d" % (path.name, number),
                                    "has %d cells, expected %d" % (len(cells), len(LEDGER_COLUMNS))))
            continue
        row = dict((column, cell.strip()) for column, cell in zip(LEDGER_COLUMNS, cells))
        row["_file"] = path.name
        row["_line"] = str(number)
        rows.append(row)
    return rows, problems


def write_ledger_csv(path: Path, rows: List[Dict[str, str]]) -> None:
    import csv
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(LEDGER_COLUMNS)
        for row in rows:
            writer.writerow([row.get(column, "") for column in LEDGER_COLUMNS])


def ledger_row_for(item_raw: Dict[str, Any], used_for: str, in_repository: str = "no") -> Dict[str, str]:
    """The ledger row that goes with a manifest item."""
    return {
        "item": item_raw["title"],
        "source_page": item_raw["page"],
        "download_url": item_raw["url"],
        "author": item_raw["author"],
        "licence": item_raw["licence"],
        "licence_evidence": item_raw["licence_evidence"],
        "date_retrieved": item_raw["retrieved"],
        "sha256": item_raw["sha256"],
        "restrictions": item_raw["restrictions"],
        "used_for": used_for,
        "in_repository": in_repository,
    }


def write_json(path: Path, data: Any) -> None:
    """Write JSON the way the manifests are kept: two-space indent, UTF-8, one trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with open(str(temporary), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(str(temporary), str(path))
