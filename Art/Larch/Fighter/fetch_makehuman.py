"""Fetch the CC0 data of MakeHuman that the fighter is made from.

Makes a sparse clone (only the folders named below) of MakeHuman's own repository at one
pinned commit, in Art/ThirdParty/_cache/makehuman/, which Git ignores. Does nothing when
that commit is already there. Only data files are fetched and read. MakeHuman's Python code
is AGPL: it is not checked out, copied, imported or run.

    python3 Art/Larch/Fighter/fetch_makehuman.py
"""

import os
import subprocess
import sys

URL = "https://github.com/makehumancommunity/makehuman.git"
COMMIT = "a8bc2d54ff0ac92e78ff71431b1023eda42bf482"
FOLDERS = ["makehuman/data/3dobjs", "makehuman/data/rigs", "makehuman/data/eyes", "makehuman/data/targets"]
NEEDED = ["makehuman/data/3dobjs/base.obj", "makehuman/data/rigs/default.mhskel",
          "makehuman/data/rigs/default_weights.mhw", "makehuman/data/eyes/high-poly/high-poly.obj",
          "makehuman/data/targets/macrodetails/caucasian-male-young.target"]

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CACHE = os.path.join(REPO, "Art", "ThirdParty", "_cache", "makehuman")


def _git(*args, cwd=CACHE):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def is_present():
    if not all(os.path.exists(os.path.join(CACHE, name)) for name in NEEDED):
        return False
    try:
        return _git("rev-parse", "HEAD") == COMMIT
    except (subprocess.CalledProcessError, OSError):
        return False


def fetch():
    """Returns the folder of the clone. Raises when Git fails."""
    if is_present():
        return CACHE
    os.makedirs(CACHE, exist_ok=True)
    if not os.path.isdir(os.path.join(CACHE, ".git")):
        _git("init", "--quiet")
        _git("remote", "add", "origin", URL)
    _git("config", "remote.origin.promisor", "true")
    _git("config", "remote.origin.partialclonefilter", "blob:none")
    _git("sparse-checkout", "set", *FOLDERS)
    _git("fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", COMMIT)
    _git("checkout", "--quiet", "--detach", COMMIT)
    if not is_present():
        raise RuntimeError("the clone is incomplete: %s" % CACHE)
    return CACHE


if __name__ == "__main__":
    already = is_present()
    try:
        fetch()
    except subprocess.CalledProcessError as error:
        sys.exit("Git failed: %s\n%s" % (" ".join(error.cmd), error.stderr))
    print("MakeHuman data at %s: %s" % (COMMIT[:12], "already here" if already else "fetched"))
