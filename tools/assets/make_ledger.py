"""Build the asset licence ledger and check it against the manifests.

What it makes: docs/legal/asset-licence-ledger.md, one readable document merged from
the CSV files in docs/legal/ledger/*.csv. Every CSV must have exactly these columns:

    item, source_page, download_url, author, licence, licence_evidence,
    date_retrieved, sha256, restrictions, used_for, in_repository

What it checks: every item in Art/ThirdParty/manifests/*.json has a ledger row and
every ledger row has a manifest item (they are matched by sha256). If either side is
missing, the tool fails and writes nothing. Differences between a row and its item
(link, author, licence, date) are printed as warnings; --strict turns them into
failures.

Run from anywhere (Python 3.8 or newer, standard library only):

    python3 tools/assets/make_ledger.py            write the document
    python3 tools/assets/make_ledger.py --check    fail if the document on disk is out of date

The output depends only on the CSV files and the manifests, so running it twice gives
the same file. Exit code 0 on success, 1 on any failure.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402
from assetlib import Item, Manifest, Problem  # noqa: E402

REQUIRED_CELLS = ("item", "source_page", "licence", "licence_evidence", "date_retrieved", "sha256",
                  "restrictions", "used_for", "in_repository")
COMPARED = (("download_url", "url"), ("source_page", "page"), ("author", "author"), ("licence", "licence"),
            ("date_retrieved", "retrieved"), ("restrictions", "restrictions"),
            ("licence_evidence", "licence_evidence"))


def cross_check(manifests: List[Manifest], rows: List[Dict[str, str]]) -> List[Problem]:
    """Match ledger rows to manifest items by sha256 and report every mismatch."""
    problems = []  # type: List[Problem]
    items_by_hash = {}  # type: Dict[str, List[Item]]
    for manifest in manifests:
        for item in manifest.items:
            items_by_hash.setdefault(item.sha256, []).append(item)
    rows_by_hash = {}  # type: Dict[str, List[Dict[str, str]]]
    for row in rows:
        where = "%s line %s" % (row["_file"], row["_line"])
        for column in REQUIRED_CELLS:
            if not row[column]:
                problems.append(Problem("error", where, "the %s cell is empty" % column))
        digest = row["sha256"].lower()
        if digest and not assetlib.SHA256_RE.match(digest):
            problems.append(Problem("error", where, "sha256 must be 64 hexadecimal characters"))
        if row["date_retrieved"]:
            try:
                assetlib.check_iso_date(row["date_retrieved"], "date_retrieved")
            except ValueError as error:
                problems.append(Problem("error", where, str(error)))
        answer = row["in_repository"].lower()
        if answer and not (answer.startswith("no") or answer.startswith("yes")):
            problems.append(Problem("error", where, "in_repository must start with 'no' or 'yes'"))
        elif answer.startswith("yes"):
            problems.append(Problem("warning", where, "in_repository says yes, but third-party files are fetched "
                                                      "by manifest and are not meant to be committed"))
        rows_by_hash.setdefault(digest, []).append(row)

    for digest, matching in sorted(rows_by_hash.items()):
        if len(matching) > 1:
            places = ", ".join("%s line %s" % (row["_file"], row["_line"]) for row in matching)
            problems.append(Problem("error", places, "the same file (sha256 %s...) is listed more than once" % digest[:12]))
        if digest not in items_by_hash:
            for row in matching:
                problems.append(Problem("error", "%s line %s" % (row["_file"], row["_line"]),
                                        "ledger row %r has no manifest item (no item has its sha256)" % row["item"]))
    for digest, items in sorted(items_by_hash.items()):
        if digest not in rows_by_hash:
            for item in items:
                problems.append(Problem("error", "%s.json" % item.manifest_stem,
                                        "manifest item %r has no ledger row (expected in docs/legal/ledger/%s.csv)"
                                        % (item.id, item.manifest_stem)))
            continue
        row = rows_by_hash[digest][0]
        item = items[0]
        where = "%s line %s" % (row["_file"], row["_line"])
        if Path(row["_file"]).stem.lower() != item.manifest_stem.lower():
            problems.append(Problem("warning", where, "row is in %s but its item is in %s.json"
                                    % (row["_file"], item.manifest_stem)))
        for column, key in COMPARED:
            ledger_value = row[column]
            manifest_value = str(getattr(item, key))
            if ledger_value != manifest_value:
                problems.append(Problem("warning", where, "%s differs from the manifest's %s (%r against %r)"
                                        % (column, key, _short(ledger_value), _short(manifest_value))))
    return problems


def _short(text: str, limit: int = 70) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _cell(text: str) -> str:
    """Text made safe for one cell of a Markdown table."""
    return " ".join(text.replace("|", "\\|").split())


def render(manifests: List[Manifest], files: List[Path], rows: List[Dict[str, str]]) -> str:
    """The ledger document. Deterministic: no clock, no machine-specific text."""
    by_file = {}  # type: Dict[str, List[Dict[str, str]]]
    for row in rows:
        by_file.setdefault(Path(row["_file"]).stem.lower(), []).append(row)
    manifest_by_stem = dict((m.stem.lower(), m) for m in manifests)
    item_by_hash = {}  # type: Dict[str, Item]
    for manifest in manifests:
        for item in manifest.items:
            item_by_hash[item.sha256] = item
    stems = sorted(set(list(manifest_by_stem) + [path.stem.lower() for path in files]))

    out = []  # type: List[str]
    out.append("# Asset licence ledger")
    out.append("")
    out.append("**Generated file. Do not edit it by hand.** It is built by `tools/assets/make_ledger.py` from the "
               "CSV files in `docs/legal/ledger/`, and checked against the manifests in "
               "`Art/ThirdParty/manifests/`. To change it, change those files (or pin an item with "
               "`tools/assets/pin_candidates.py`) and run the tool again.")
    out.append("")
    out.append("This is the ledger the build plan's legal checklist asks for: one row for every third-party file "
               "the project uses, saying where it came from, under which licence, and where that licence was read. "
               "It is a record, not legal advice. How the sources' terms were read, and what they allow, is in "
               "[README.md](README.md).")
    out.append("")
    out.append("None of these files is stored in the repository. Each is downloaded into `Art/ThirdParty/_cache/` "
               "by `tools/assets/fetch_assets.py` and checked against the fingerprint (sha256) recorded here.")
    out.append("")
    out.append("## Summary")
    out.append("")
    out.append("| Source | Items | Download size | Licences | Last retrieved |")
    out.append("| --- | --- | --- | --- | --- |")
    total_items = 0
    total_bytes = 0
    for stem in stems:
        section_rows = by_file.get(stem, [])
        manifest = manifest_by_stem.get(stem)
        size = sum(item.bytes for item in manifest.items) if manifest else 0
        licences = sorted(set(row["licence"] for row in section_rows if row["licence"]))
        dates = sorted(row["date_retrieved"] for row in section_rows if row["date_retrieved"])
        name = "%s (%s)" % (stem, manifest.source) if manifest and manifest.source.lower() != stem else stem
        out.append("| %s | %d | %s | %s | %s |" % (
            _cell(name), len(section_rows), assetlib.human_bytes(size) if size else "none",
            _cell(", ".join(licences)) or "none", dates[-1] if dates else "none"))
        total_items += len(section_rows)
        total_bytes += size
    out.append("| **All sources** | **%d** | **%s** | | |" % (
        total_items, assetlib.human_bytes(total_bytes) if total_bytes else "none"))
    out.append("")
    out.append("What the columns below mean: **Used for** says where the file is used in the project, "
               "**In repository** says whether the file itself is committed (it should say no), and "
               "**Restrictions** lists anything the licence or the source forbids.")

    for stem in stems:
        section_rows = by_file.get(stem, [])
        manifest = manifest_by_stem.get(stem)
        out.append("")
        out.append("## %s" % (manifest.source if manifest else stem))
        out.append("")
        out.append("Ledger file: `docs/legal/ledger/%s.csv`. Manifest: `Art/ThirdParty/manifests/%s.json`." % (stem, stem))
        if manifest and manifest.notes.strip():
            out.append("")
            out.append("Note from the manifest: %s" % " ".join(manifest.notes.split()))
        out.append("")
        if not section_rows:
            out.append("No items yet.")
            continue
        out.append("| Item | Author | Licence | Retrieved | Used for | In repository | Restrictions |")
        out.append("| --- | --- | --- | --- | --- | --- | --- |")
        for row in section_rows:
            out.append("| [%s](%s) | %s | %s | %s | %s | %s | %s |" % (
                _cell(row["item"]), row["source_page"], _cell(row["author"]) or "not stated", _cell(row["licence"]),
                row["date_retrieved"], _cell(row["used_for"]), _cell(row["in_repository"]), _cell(row["restrictions"])))
        out.append("")
        out.append("### Evidence and fingerprints: %s" % (manifest.source if manifest else stem))
        out.append("")
        for row in section_rows:
            item = item_by_hash.get(row["sha256"].lower())
            out.append("- **%s**" % _cell(row["item"]))
            if item is not None:
                out.append("  - Manifest id: `%s`, %s (%d bytes), saved as `%s`%s" % (
                    item.id, assetlib.human_bytes(item.bytes), item.bytes, item.dest,
                    ", downloaded by hand" if item.manual else ""))
            out.append("  - Download link: <%s>" % row["download_url"] if row["download_url"] else "  - Download link: none recorded")
            out.append("  - sha256: `%s`" % row["sha256"].lower())
            out.append("  - Licence evidence: %s" % " ".join(row["licence_evidence"].split()))
    out.append("")
    return "\n".join(out)


def run(argv: Optional[List[str]] = None, log: Callable[[str], None] = print) -> int:
    parser = argparse.ArgumentParser(description="Build the asset licence ledger and check it against the manifests.")
    parser.add_argument("--ledger", type=Path, default=assetlib.LEDGER_DIR, help="folder of ledger CSV files")
    parser.add_argument("--manifests", type=Path, default=assetlib.MANIFEST_DIR, help="folder of manifest files")
    parser.add_argument("--out", type=Path, default=assetlib.LEDGER_DOC, help="document to write")
    parser.add_argument("--policy", type=Path, default=assetlib.POLICY_FILE, help="host rules file")
    parser.add_argument("--check", action="store_true", help="write nothing; fail if the document is out of date")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 2 if stop.code not in (0, None) else 0

    try:
        policy = assetlib.Policy.load(args.policy)
    except (OSError, ValueError) as error:
        log("ERROR: cannot read the host rules file: %s" % error)
        return 1
    manifests, problems = assetlib.load_manifests(args.manifests, policy)
    files = sorted(args.ledger.glob("*.csv"), key=lambda p: p.name.lower()) if args.ledger.is_dir() else []
    if not args.ledger.is_dir():
        problems.append(Problem("error", str(args.ledger), "the ledger folder does not exist"))
    rows = []  # type: List[Dict[str, str]]
    for path in files:
        found_rows, found = assetlib.read_ledger_csv(path)
        rows.extend(found_rows)
        problems.extend(found)
    manifest_errors = assetlib.has_errors(problems)
    if not manifest_errors:
        problems.extend(cross_check(manifests, rows))

    for problem in problems:
        log(str(problem))
    errors = sum(1 for p in problems if p.level == "error")
    warnings = len(problems) - errors
    if errors or (args.strict and warnings):
        log("Ledger NOT written: %d error(s), %d warning(s)%s." % (
            errors, warnings, " (warnings count because of --strict)" if args.strict and warnings else ""))
        return 1

    text = render(manifests, files, rows)
    items = sum(len(m.items) for m in manifests)
    if args.check:
        current = None
        if args.out.is_file():
            with open(str(args.out), "r", encoding="utf-8", newline="") as handle:
                current = handle.read().replace("\r\n", "\n")
        if current != text:
            log("The ledger document %s is out of date: run make_ledger.py and commit the result." % args.out)
            return 1
        log("Ledger is up to date: %d row(s) for %d manifest item(s), %d warning(s)." % (len(rows), items, warnings))
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(str(args.out), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    log("Wrote %s: %d row(s) for %d manifest item(s) from %d CSV file(s), %d warning(s)."
        % (args.out, len(rows), items, len(files), warnings))
    return 0


if __name__ == "__main__":
    sys.exit(run())
