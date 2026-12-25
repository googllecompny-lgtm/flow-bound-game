"""Turn proposed third-party items into pinned manifest items.

Why it exists: a manifest item must carry the exact size and sha256 fingerprint of its
file, and those are only known once the file has been downloaded. The shortlist is
therefore kept as "candidates" (tools/assets/candidates/<source>.json): everything about
an item except its size, fingerprint and retrieval date. Pinning downloads a candidate
once (or takes a file a person downloaded by hand), measures it, and writes

    the item          into Art/ThirdParty/manifests/<source>.json
    the ledger row    into docs/legal/ledger/<source>.csv
    the file          into Art/ThirdParty/_cache/ (never committed)

After that, fetch_assets.py can fetch and verify the file on any machine.

Run from anywhere (Python 3.8 or newer, standard library only):

    python3 tools/assets/pin_candidates.py --list
    python3 tools/assets/pin_candidates.py --source ambientcg
    python3 tools/assets/pin_candidates.py --source ambientcg --id Concrete015_1K-JPG
    python3 tools/assets/pin_candidates.py --source kenney --id prototype-textures \
        --file ~/Downloads/kenney_prototype-textures.zip \
        --evidence "Read on 2027-01-05 on the pack's page: '<the licence sentence>'"

It never downloads anything that is not in a candidates file, obeys the host rules in
source_policy.json, and refuses to pin an item that has no licence evidence.
Then run make_ledger.py and commit the manifest, the CSV and the ledger document.
Exit code 0 when every selected candidate is pinned, 1 otherwise, 2 for a usage mistake.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402

CANDIDATE_REQUIRED = ("id", "title", "author", "page", "licence", "restrictions", "dest", "unpack", "why")
CANDIDATE_OPTIONAL = ("url", "licence_evidence", "manual", "used_for", "kind", "approx_size", "notes")
DEFAULT_USED_FOR = "shortlist only; not yet in any build"


def load_candidates(path: Path, policy: assetlib.Policy) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Read one candidates file and check it. Returns (data, errors)."""
    errors = []  # type: List[str]
    try:
        with open(str(path), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        return None, ["%s cannot be read as JSON: %s" % (path.name, error)]
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list) or not isinstance(data.get("source"), str):
        return None, ["%s must be an object with 'source' (text) and 'candidates' (a list)" % path.name]
    stem = data.get("manifest", path.stem)
    seen = set()
    for index, candidate in enumerate(data["candidates"]):
        where = "%s candidate %d" % (path.name, index + 1)
        if not isinstance(candidate, dict):
            errors.append("%s must be an object" % where)
            continue
        where = "%s (%s)" % (where, candidate.get("id", "?"))
        missing = [key for key in CANDIDATE_REQUIRED if key not in candidate]
        if missing:
            errors.append("%s is missing: %s" % (where, ", ".join(missing)))
            continue
        for key in candidate:
            if key not in CANDIDATE_REQUIRED and key not in CANDIDATE_OPTIONAL:
                errors.append("%s has unknown key %r" % (where, key))
        if candidate["id"] in seen:
            errors.append("%s repeats an id" % where)
        seen.add(candidate["id"])
        if not isinstance(candidate["why"], str) or not candidate["why"].strip():
            errors.append("%s needs a one-line reason in 'why'" % where)
        # Reuse the manifest rules by checking the item this candidate would become.
        trial = provisional_item(candidate, size=1, sha256="0" * 64, retrieved="2000-01-01",
                                 evidence=candidate.get("licence_evidence") or "placeholder evidence text, 2000",
                                 url=candidate.get("url") or candidate["page"],
                                 manual=bool(candidate.get("manual")) or not candidate.get("url"))
        _, problems = assetlib.validate_item(trial, where, stem, policy)
        errors.extend("%s: %s" % (where, problem.message) for problem in problems if problem.level == "error")
    return (data if not errors else None), errors


def provisional_item(candidate: Dict[str, Any], size: int, sha256: str, retrieved: str, evidence: str,
                     url: str, manual: bool) -> Dict[str, Any]:
    """The manifest item a candidate becomes, keys in the agreed order."""
    item = {
        "id": candidate["id"],
        "title": candidate["title"],
        "author": candidate["author"],
        "page": candidate["page"],
        "url": url,
        "bytes": size,
        "sha256": sha256,
        "licence": candidate["licence"],
        "licence_evidence": evidence,
        "restrictions": candidate["restrictions"],
        "dest": candidate["dest"],
        "unpack": candidate["unpack"],
        "retrieved": retrieved,
    }  # type: Dict[str, Any]
    if manual:
        item["manual"] = True
    return item


def candidate_state(candidate: Dict[str, Any], pinned_ids: List[str], policy: assetlib.Policy, user_agent: str) -> str:
    if candidate["id"] in pinned_ids:
        return "pinned"
    url = candidate.get("url")
    if candidate.get("manual") or not url:
        return "by hand"
    try:
        assetlib.check_download_allowed(url, policy, user_agent)
    except assetlib.PolicyError:
        mode, _ = policy.rule_for(urllib.parse.urlsplit(url).hostname)
        return "by hand" if mode == "manual" else "needs the project's User-Agent"
    return "ready to pin"


def run(argv: Optional[List[str]] = None, log: Callable[[str], None] = print,
        sleep: Callable[[float], None] = time.sleep) -> int:
    parser = argparse.ArgumentParser(description="Pin proposed third-party items into the manifests and the ledger.")
    parser.add_argument("--source", help="candidates file to work on (its name without .json)")
    parser.add_argument("--id", action="append", dest="ids", metavar="ID", help="pin only this candidate; repeatable")
    parser.add_argument("--list", action="store_true", help="show every candidate and its state; change nothing")
    parser.add_argument("--file", type=Path, help="a file a person downloaded by hand (needs exactly one --id)")
    parser.add_argument("--url", help="with --file: the direct link the file came from, if known")
    parser.add_argument("--evidence", help="where and when the licence was read, with the sentence relied on "
                                           "(needed when the candidate has none)")
    parser.add_argument("--date", default=None, help="retrieval date to record, YYYY-MM-DD (default: today, UTC)")
    parser.add_argument("--dry-run", action="store_true", help="say what would be pinned; no network, no writes")
    parser.add_argument("--candidates", type=Path, default=assetlib.CANDIDATE_DIR)
    parser.add_argument("--manifests", type=Path, default=assetlib.MANIFEST_DIR)
    parser.add_argument("--cache", type=Path, default=assetlib.CACHE_DIR)
    parser.add_argument("--ledger", type=Path, default=assetlib.LEDGER_DIR)
    parser.add_argument("--policy", type=Path, default=assetlib.POLICY_FILE)
    parser.add_argument("--user-agent", default=None)
    parser.add_argument("--retries", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--backoff", type=float, default=2.0)
    parser.add_argument("--max-mb", type=float, default=200.0, help="refuse a single file larger than this (default 200)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 2 if stop.code not in (0, None) else 0

    try:
        policy = assetlib.Policy.load(args.policy)
        user_agent = assetlib.resolve_user_agent(args.user_agent)
        retrieved = assetlib.check_iso_date(args.date or assetlib.today_iso(), "--date")
    except (OSError, ValueError) as error:
        log("ERROR: %s" % error)
        return 2

    if not args.candidates.is_dir():
        log("ERROR: no candidates folder at %s" % args.candidates)
        return 2
    files = sorted(args.candidates.glob("*.json"), key=lambda p: p.name.lower())
    if args.source:
        files = [p for p in files if p.stem.lower() == args.source.lower()]
        if not files:
            log("ERROR: no candidates file called %s.json in %s" % (args.source, args.candidates))
            return 2
    elif not args.list:
        log("ERROR: say which candidates file to pin with --source, or use --list")
        return 2
    if args.file is not None and (not args.ids or len(args.ids) != 1):
        log("ERROR: --file needs exactly one --id")
        return 2

    exit_code = 0
    for path in files:
        data, errors = load_candidates(path, policy)
        if data is None:
            for line in errors:
                log("ERROR: %s" % line)
            exit_code = 1
            continue
        stem = data.get("manifest", path.stem)
        manifest_path = args.manifests / (stem + ".json")
        if manifest_path.exists():
            manifest, problems = assetlib.load_manifest_file(manifest_path, policy)
            if manifest is None:
                for problem in problems:
                    log(str(problem))
                log("ERROR: fix %s before pinning into it" % manifest_path.name)
                exit_code = 1
                continue
            with open(str(manifest_path), "r", encoding="utf-8") as handle:
                manifest_raw = json.load(handle)
        else:
            manifest_raw = {"source": data["source"], "items": []}
        pinned_ids = [item.get("id") for item in manifest_raw["items"]]

        if args.list:
            log("%s (%s): %d candidate(s)" % (path.name, data["source"], len(data["candidates"])))
            for candidate in data["candidates"]:
                log("  %-28s %-32s %8s  %s" % (
                    candidate["id"], candidate_state(candidate, pinned_ids, policy, user_agent),
                    candidate.get("approx_size", ""), candidate["why"]))
            continue

        selected = data["candidates"]
        if args.ids:
            known = [c["id"] for c in data["candidates"]]
            unknown = [wanted for wanted in args.ids if wanted not in known]
            if unknown:
                log("ERROR: %s has no candidate called %s" % (path.name, ", ".join(unknown)))
                return 2
            selected = [c for c in data["candidates"] if c["id"] in args.ids]

        ledger_path = args.ledger / (stem + ".csv")
        ledger_rows = []  # type: List[Dict[str, str]]
        if ledger_path.exists():
            ledger_rows, problems = assetlib.read_ledger_csv(ledger_path)
            if problems:
                for problem in problems:
                    log(str(problem))
                log("ERROR: fix %s before pinning into it" % ledger_path.name)
                exit_code = 1
                continue

        need_pause = False
        for candidate in selected:
            label = "%s/%s" % (stem, candidate["id"])
            if candidate["id"] in pinned_ids:
                log("  already pinned: %s" % label)
                continue
            evidence = (candidate.get("licence_evidence") or args.evidence or "").strip()
            url = candidate.get("url")
            state = candidate_state(candidate, pinned_ids, policy, user_agent)
            by_hand = args.file is not None or state == "by hand"
            if by_hand and args.file is None:
                log("  NOT PINNED %s: this one is downloaded by hand. Get it in a web browser from %s, then run:"
                    % (label, candidate["page"]))
                log("      python3 tools/assets/pin_candidates.py --source %s --id %s --file <the downloaded file>%s"
                    % (path.stem, candidate["id"],
                       "" if len(evidence) >= 20 else " --evidence \"where and when you read the licence, with the sentence\""))
                exit_code = 1
                continue
            if len(evidence) < 20:
                log("  NOT PINNED %s: no licence evidence. Read the licence on %s and pass --evidence "
                    "\"where and when you read it, with the sentence\"" % (label, candidate["page"]))
                exit_code = 1
                continue
            try:
                dest = assetlib.normalise_dest(candidate["dest"])
                target = assetlib.inside(args.cache, dest)
            except ValueError as error:
                log("  NOT PINNED %s: %s" % (label, error))
                exit_code = 1
                continue
            if state == "needs the project's User-Agent" and args.file is None:
                try:
                    assetlib.check_download_allowed(url, policy, user_agent)
                except assetlib.PolicyError as error:
                    log("  NOT PINNED %s: %s" % (label, error))
                exit_code = 1
                continue
            if args.dry_run:
                log("  would pin %s from %s" % (label, args.file if by_hand else url))
                continue

            if by_hand:
                source_file = args.file.expanduser()
                if not source_file.is_file():
                    log("  NOT PINNED %s: %s is not a file" % (label, source_file))
                    exit_code = 1
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                if source_file.resolve() != target.resolve():
                    part = target.with_name(target.name + assetlib.PART_SUFFIX)
                    shutil.copyfile(str(source_file), str(part))
                    part.replace(target)
                size = target.stat().st_size
                digest = assetlib.sha256_file(target)
                item_url = args.url or url or candidate["page"]
            else:
                if need_pause and args.delay > 0:
                    sleep(args.delay)
                need_pause = True
                log("  downloading %s from %s" % (label, urllib.parse.urlsplit(url).hostname))
                try:
                    result = assetlib.download(
                        url, target, user_agent=user_agent, policy=policy, timeout=args.timeout,
                        retries=args.retries, backoff=args.backoff, max_bytes=int(args.max_mb * 1024 * 1024),
                        sleep=sleep, log=log)
                except (assetlib.DownloadError, assetlib.PolicyError, OSError) as error:
                    log("  NOT PINNED %s: %s" % (label, error))
                    exit_code = 1
                    continue
                size, digest, item_url = result.size, result.sha256, url

            item = provisional_item(candidate, size, digest, retrieved, evidence, item_url, manual=by_hand)
            _, problems = assetlib.validate_item(item, label, stem, policy)
            if assetlib.has_errors(problems):
                for problem in problems:
                    log("  %s" % problem)
                log("  NOT PINNED %s: the item would not be a valid manifest item" % label)
                exit_code = 1
                continue
            if candidate["unpack"]:
                try:
                    unpacked = assetlib.safe_unpack(target, assetlib.inside(args.cache, assetlib.unpack_dir_for(dest)), digest)
                except (assetlib.UnpackError, OSError, ValueError) as error:
                    log("  NOT PINNED %s: the file arrived but cannot be unpacked safely: %s" % (label, error))
                    exit_code = 1
                    continue
                log("    unpacked %d file(s)" % len(unpacked))

            manifest_raw["items"].append(item)
            pinned_ids.append(candidate["id"])
            assetlib.write_json(manifest_path, manifest_raw)
            ledger_rows.append(assetlib.ledger_row_for(item, candidate.get("used_for") or DEFAULT_USED_FOR))
            assetlib.write_ledger_csv(ledger_path, ledger_rows)
            log("  pinned %s: %s, sha256 %s" % (label, assetlib.human_bytes(size), digest))

    if not args.list and not args.dry_run:
        log("Next: python3 tools/assets/make_ledger.py   (then commit the manifest, the CSV and the ledger document)")
    return exit_code


if __name__ == "__main__":
    sys.exit(run())
