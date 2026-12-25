"""Check the third-party asset manifests without touching the network.

What it checks: every file in Art/ThirdParty/manifests/*.json has the agreed shape
(source, items; each item with id, title, author, page, url, bytes, sha256, licence,
licence_evidence, restrictions, dest, unpack, retrieved), every value is usable (https
links, a 64-character sha256, a real date, a licence on the allowed list), no path can
leave the cache folder, no two items write to the same place, and each host's rule in
source_policy.json is respected.

Run from anywhere:

    python3 tools/assets/validate_manifests.py
    python3 tools/assets/validate_manifests.py --manifests some/other/folder

Exit code 0 when there are no errors (warnings are printed but do not fail), 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402


def run(argv: Optional[List[str]] = None, log: Callable[[str], None] = print) -> int:
    parser = argparse.ArgumentParser(description="Check the third-party asset manifests (no network).")
    parser.add_argument("--manifests", type=Path, default=assetlib.MANIFEST_DIR,
                        help="folder of manifest files (default: Art/ThirdParty/manifests)")
    parser.add_argument("--policy", type=Path, default=assetlib.POLICY_FILE,
                        help="host rules file (default: tools/assets/source_policy.json)")
    args = parser.parse_args(argv)

    try:
        policy = assetlib.Policy.load(args.policy)
    except (OSError, ValueError) as error:
        log("ERROR: cannot read the host rules file %s: %s" % (args.policy, error))
        return 1
    manifests, problems = assetlib.load_manifests(args.manifests, policy)
    for problem in problems:
        log(str(problem))
    errors = sum(1 for p in problems if p.level == "error")
    warnings = len(problems) - errors
    for manifest in manifests:
        total = sum(item.bytes for item in manifest.items)
        manual = sum(1 for item in manifest.items if item.manual)
        log("%-16s %3d item(s), %s%s" % (
            manifest.path.name, len(manifest.items), assetlib.human_bytes(total),
            ", %d fetched by hand" % manual if manual else ""))
    log("%d manifest(s) valid, %d error(s), %d warning(s)" % (len(manifests), errors, warnings))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(run())
