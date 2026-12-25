"""Download the third-party files listed in the manifests, verify them and unpack them.

What it does: reads every manifest in Art/ThirdParty/manifests/*.json, and for each
item makes sure the listed file is in Art/ThirdParty/_cache/ with exactly the listed
size and sha256 fingerprint. Missing files are downloaded, one at a time, to a
temporary name and renamed into place only after both checks pass. Archives marked
"unpack": true are unpacked into a folder beside them; no member of an archive can
be written outside that folder. Nothing that is not listed in a manifest is ever
requested. Items marked "manual": true, and items on a host that source_policy.json
marks as download-by-hand, are never requested: the tool only checks and unpacks a
file a person has put in place.

Run from anywhere (Python 3.8 or newer, standard library only):

    python3 tools/assets/fetch_assets.py                  fetch everything that is missing
    python3 tools/assets/fetch_assets.py --only ambientcg only that manifest (repeatable)
    python3 tools/assets/fetch_assets.py --dry-run        say what would happen; no network, no writes
    python3 tools/assets/fetch_assets.py --verify         check what is on disk; no network, no writes

Safe to run again at any time: files that already pass their checks are left alone.
Exit code 0 when every selected item is in place, 1 when something is missing, changed
or failed, 2 for a mistake on the command line.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Callable, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402
from assetlib import Item  # noqa: E402


def cached_state(target: Path, item: Item) -> Tuple[str, str]:
    """('ok' | 'missing' | 'changed', explanation) for the file an item should be."""
    if not target.is_file():
        return "missing", "not in the cache"
    size = target.stat().st_size
    if size != item.bytes:
        return "changed", "is %d bytes, the manifest lists %d" % (size, item.bytes)
    digest = assetlib.sha256_file(target)
    if digest != item.sha256:
        return "changed", "has sha256 %s, the manifest lists %s" % (digest, item.sha256)
    return "ok", "%s, sha256 matches" % assetlib.human_bytes(size)


def by_hand_text(item: Item, cache: Path) -> str:
    return ("download it in a web browser from %s and save it as %s"
            % (item.page, cache.joinpath(*item.dest.parts)))


def stray_files(cache: Path, manifests: List[assetlib.Manifest]) -> List[str]:
    """Files in the cache that no manifest accounts for."""
    listed = set()  # type: Set[str]
    unpack_dirs = []  # type: List[str]
    for manifest in manifests:
        for item in manifest.items:
            listed.add(str(item.dest).lower())
            if item.unpack_dir is not None:
                unpack_dirs.append(str(item.unpack_dir).lower() + "/")
    strays = []  # type: List[str]
    if not cache.is_dir():
        return strays
    for folder, _, names in os.walk(str(cache)):
        for name in names:
            relative = Path(folder, name).relative_to(cache).as_posix()
            lower = relative.lower()
            if lower in listed or any(lower.startswith(prefix) for prefix in unpack_dirs):
                continue
            strays.append(relative)
    return sorted(strays)


def tracked_by_git(cache: Path) -> List[str]:
    """Cache files that Git tracks (there should be none). Best effort: no Git, no answer."""
    try:
        result = subprocess.run(["git", "-C", str(cache), "ls-files", "--", "."],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.decode("utf-8", "replace").splitlines() if line.strip()]


def run(argv: Optional[List[str]] = None, log: Callable[[str], None] = print,
        sleep: Callable[[float], None] = time.sleep) -> int:
    parser = argparse.ArgumentParser(
        description="Download, verify and unpack the third-party files listed in the manifests.")
    parser.add_argument("--only", action="append", metavar="SOURCE",
                        help="work on this manifest only (its file name without .json, or its source text); repeatable")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="say what would be done; no network, no writes")
    mode.add_argument("--verify", action="store_true", help="check the files on disk; no network, no writes")
    parser.add_argument("--manifests", type=Path, default=assetlib.MANIFEST_DIR,
                        help="folder of manifest files (default: Art/ThirdParty/manifests)")
    parser.add_argument("--cache", type=Path, default=assetlib.CACHE_DIR,
                        help="download folder (default: Art/ThirdParty/_cache)")
    parser.add_argument("--policy", type=Path, default=assetlib.POLICY_FILE,
                        help="host rules file (default: tools/assets/source_policy.json)")
    parser.add_argument("--user-agent", default=None,
                        help="name sent to servers (default: ASSET_FETCH_USER_AGENT, then fetch_config.json, then %s)"
                        % assetlib.DEFAULT_USER_AGENT)
    parser.add_argument("--retries", type=int, default=4, help="extra attempts after a transient failure (default 4)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds to wait for a server (default 60)")
    parser.add_argument("--delay", type=float, default=1.0, help="pause in seconds between two downloads (default 1)")
    parser.add_argument("--backoff", type=float, default=2.0,
                        help="first pause in seconds before a retry; it doubles each time (default 2)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 2 if stop.code not in (0, None) else 0

    try:
        policy = assetlib.Policy.load(args.policy)
        user_agent = assetlib.resolve_user_agent(args.user_agent)
    except (OSError, ValueError) as error:
        log("ERROR: %s" % error)
        return 2

    manifests, problems = assetlib.load_manifests(args.manifests, policy)
    for problem in problems:
        log(str(problem))
    if assetlib.has_errors(problems):
        log("Nothing was done: fix the manifest errors above first.")
        return 1
    chosen, unknown = assetlib.select_manifests(manifests, args.only)
    if unknown:
        log("ERROR: no manifest is called %s (there are: %s)" % (
            ", ".join(unknown), ", ".join(m.stem for m in manifests) or "none"))
        return 2

    cache = args.cache
    read_only = args.dry_run or args.verify
    heading = "Dry run: nothing is downloaded or written." if args.dry_run else (
        "Verify: checking files on disk, no network." if args.verify else
        "Fetching as %r, one file at a time." % user_agent)
    log(heading)

    in_place = 0
    downloaded = 0
    downloaded_bytes = 0
    would_download = 0
    would_download_bytes = 0
    by_hand = []  # type: List[str]
    failures = []  # type: List[str]
    need_pause = False

    for manifest in chosen:
        log("%s (%s): %d item(s)" % (manifest.path.name, manifest.source, len(manifest.items)))
        for item in manifest.items:
            try:
                target = assetlib.inside(cache, item.dest)
                unpack_dir = assetlib.inside(cache, item.unpack_dir) if item.unpack_dir is not None else None
            except ValueError as error:
                failures.append("%s: %s" % (item.label, error))
                log("  FAILED  %s: %s" % (item.id, error))
                continue
            state, detail = cached_state(target, item)
            host = urllib.parse.urlsplit(item.url).hostname or "?"

            if state != "ok":
                blocked = None  # type: Optional[str]
                if item.manual:
                    blocked = "by hand"
                else:
                    try:
                        assetlib.check_download_allowed(item.url, policy, user_agent)
                    except assetlib.PolicyError as error:
                        blocked = str(error)

                if blocked == "by hand":
                    reason = "file %s" % detail
                    by_hand.append("%s: %s (%s)" % (item.label, by_hand_text(item, cache), reason))
                    log("  BY HAND %s: %s; %s" % (item.id, reason, by_hand_text(item, cache)))
                    continue
                if blocked is not None:
                    failures.append("%s: not downloaded: %s" % (item.label, blocked))
                    log("  BLOCKED %s: %s" % (item.id, blocked))
                    continue
                if args.verify:
                    failures.append("%s: file %s" % (item.label, detail))
                    log("  FAILED  %s: file %s" % (item.id, detail))
                    continue
                if args.dry_run:
                    would_download += 1
                    would_download_bytes += item.bytes
                    log("  would download %s: %s from %s (file %s)%s" % (
                        item.id, assetlib.human_bytes(item.bytes), host, detail,
                        ", then unpack" if item.unpack else ""))
                    continue

                if need_pause and args.delay > 0:
                    sleep(args.delay)
                need_pause = True
                log("  downloading %s: %s from %s" % (item.id, assetlib.human_bytes(item.bytes), host))
                started = time.time()
                try:
                    result = assetlib.download(
                        item.url, target, expected_bytes=item.bytes, expected_sha256=item.sha256,
                        user_agent=user_agent, policy=policy, timeout=args.timeout, retries=args.retries,
                        backoff=args.backoff, sleep=sleep, log=log)
                except (assetlib.DownloadError, assetlib.PolicyError, OSError) as error:
                    failures.append("%s: download failed: %s" % (item.label, error))
                    log("  FAILED  %s: %s" % (item.id, error))
                    continue
                downloaded += 1
                downloaded_bytes += result.size
                log("    saved and verified in %.1f s (%d attempt%s)" % (
                    time.time() - started, result.attempts, "" if result.attempts == 1 else "s"))

            # The file is present and matches the manifest. Unpack it if asked.
            if unpack_dir is not None:
                complete, why = assetlib.unpack_state(unpack_dir, item.sha256)
                if not complete:
                    if args.verify:
                        failures.append("%s: file is fine but %s (run without --verify to unpack)" % (item.label, why))
                        log("  FAILED  %s: file is fine but %s" % (item.id, why))
                        continue
                    if args.dry_run:
                        log("  would unpack %s (%s)" % (item.id, why))
                        in_place += 1
                        continue
                    try:
                        files = assetlib.safe_unpack(target, unpack_dir, item.sha256)
                    except (assetlib.UnpackError, OSError, ValueError) as error:
                        failures.append("%s: could not unpack: %s" % (item.label, error))
                        log("  FAILED  %s: could not unpack: %s" % (item.id, error))
                        continue
                    log("    unpacked %d file(s) into %s" % (len(files), item.unpack_dir))
            in_place += 1
            if state == "ok":
                log("  ok      %s (%s)" % (item.id, detail))

    if args.verify and not args.only:
        for relative in stray_files(cache, manifests):
            if relative.endswith(assetlib.PART_SUFFIX):
                log("  note: unfinished download left in the cache: %s" % relative)
            else:
                log("  note: file in the cache that no manifest lists: %s" % relative)
        tracked = tracked_by_git(cache) if cache.is_dir() else []
        if tracked:
            failures.append("%d file(s) in the cache are tracked by Git; third-party files must not be committed"
                            % len(tracked))
            for name in tracked[:10]:
                log("  FAILED  tracked by Git: %s" % name)

    total = sum(len(m.items) for m in chosen)
    log("")
    log("%d of %d item(s) in place%s." % (in_place, total, " (as far as a dry run can tell)" if args.dry_run else ""))
    if downloaded:
        log("Downloaded %d file(s), %s." % (downloaded, assetlib.human_bytes(downloaded_bytes)))
    if would_download:
        log("Would download %d file(s), %s." % (would_download, assetlib.human_bytes(would_download_bytes)))
    if by_hand:
        log("%d item(s) need a person, because their source does not accept automatic downloads:" % len(by_hand))
        for line in by_hand:
            log("  - %s" % line)
    if failures:
        log("%d problem(s):" % len(failures))
        for line in failures:
            log("  - %s" % line)
    if read_only and args.dry_run:
        return 1 if failures else 0
    return 1 if (failures or by_hand) else 0


if __name__ == "__main__":
    sys.exit(run())
