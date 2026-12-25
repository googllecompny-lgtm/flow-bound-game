"""Read the clip names the library's author publishes on quaternius.com.

What it makes: published_clips.csv in this folder, one row per animation clip
of the two "Universal Animation Library" packs, with the author's own search
tags, whether the clip is tagged as part of the free "Standard" download, and
whether a root-motion twin (a second clip ending in _RM) is listed.

Where the names come from: the author's animation viewer page,
https://quaternius.com/animviewer.html, is a small web program. Every browser
that opens the page downloads its data file, https://quaternius.com/index.pck.
That file holds a plain list "library/clip name -> search tags", which the
viewer uses for its search box. This script downloads the data file to a
temporary folder OUTSIDE the repository and reads ONLY that list of names and
tags. It does not read, extract or convert any animation or model, and it
keeps nothing but the CSV. The packs themselves are downloaded from itch.io by
a person (see README.md).

How to run, from any folder (plain Python 3.8+, standard library only):
    python3 read_published_clip_list.py
    python3 read_published_clip_list.py --pck /path/to/index.pck   (no network)
Options:
    --pck PATH   use a data file that is already on disk
    --out PATH   where the CSV goes (default: published_clips.csv here)
    --keep DIR   keep the downloaded data file in DIR instead of deleting it
                 (DIR must be outside the repository)

Re-running overwrites the CSV. The output is sorted, so the same data file
always gives the same CSV. Names only prove what the author lists; lengths,
frame rates and the skeleton can only be measured on the real files with
inventory_library.py.
"""

import argparse
import csv
import hashlib
import os
import struct
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
URL = "https://quaternius.com/index.pck"
PAGE = "https://quaternius.com/animviewer.html"
USER_AGENT = "asset-fetch/0.1"
TAG_LIST_NAME = "animtags"
LIBRARY_TITLES = {
    "UAL1_Source": "Universal Animation Library",
    "UAL2_Source": "Universal Animation Library 2",
}
HEADER = [
    "library", "library_title", "clip", "in_free_standard_download", "root_motion_clip",
    "has_root_motion_twin", "tags",
]


def _inside_repo(path):
    path = os.path.abspath(path)
    return path == REPO_ROOT or path.startswith(REPO_ROOT + os.sep)


def download(dest):
    request = urllib.request.Request(URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response, open(dest, "wb") as handle:
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            handle.write(block)
    return dest


def pck_directory(data):
    """(path, offset, size) of every file in a Godot 4 data pack (format 2)."""
    if data[:4] != b"GDPC":
        raise ValueError("not a Godot data pack (no GDPC marker)")
    version, major, minor, patch, flags = struct.unpack_from("<5I", data, 4)
    if version != 2:
        raise ValueError("data pack format %d is not the format 2 this script reads" % version)
    if flags & 1:
        raise ValueError("the data pack's file list is encrypted")
    base = struct.unpack_from("<Q", data, 24)[0]
    pos = 32 + 16 * 4
    count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    entries = []
    for _ in range(count):
        length = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        path = data[pos:pos + length].rstrip(b"\0").decode("utf-8")
        pos += length
        offset, size = struct.unpack_from("<QQ", data, pos)
        pos += 16 + 16 + 4  # offset, size, md5, flags
        entries.append((path, base + offset, size))  # offsets count from the pack's file base
    return entries, "%d.%d.%d" % (major, minor, patch)


def length_prefixed_strings(blob):
    """Texts stored as <length><bytes><zero>, in file order."""
    found = []
    pos = 0
    end = len(blob)
    while pos + 4 <= end:
        length = struct.unpack_from("<I", blob, pos)[0]
        if 2 <= length <= 200 and pos + 4 + length <= end and blob[pos + 4 + length - 1] == 0:
            body = blob[pos + 4:pos + 4 + length - 1]
            if body and all(32 <= byte < 127 for byte in body):
                found.append(body.decode("ascii"))
                pos += 4 + length
                continue
        pos += 1
    return found


def read_tag_list(pck_path):
    with open(pck_path, "rb") as handle:
        data = handle.read()
    entries, engine = pck_directory(data)
    wanted = [e for e in entries if TAG_LIST_NAME in os.path.basename(e[0]) and e[0].endswith(".res")]
    if len(wanted) != 1:
        raise ValueError("expected one tag list in the data pack, found %d" % len(wanted))
    path, offset, size = wanted[0]
    blob = data[offset:offset + size]
    if blob[:4] != b"RSRC":
        raise ValueError("the tag list is not a plain resource file (it starts with %r)" % blob[:4])
    clips = {}
    current = None
    for text in length_prefixed_strings(blob):
        library, slash, clip = text.partition("/")
        if slash and library in LIBRARY_TITLES and clip:
            current = (library, clip)
            clips.setdefault(current, [])
        elif current is not None and "/" not in text and ":" not in text:
            clips[current].append(text)
    facts = {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "engine": engine,
        "files": [e[0] for e in entries],
    }
    return clips, facts


def rows_from(clips):
    names = {}
    for library, clip in clips:
        names.setdefault(library, set()).add(clip)
    rows = []
    for (library, clip), tags in sorted(clips.items()):
        is_rm = clip.endswith("_RM") or "_RM_" in clip
        twin = clip + "_RM"
        free = "standard" in tags or "free" in tags
        shown = [t for t in tags if t not in ("standard", "free")]
        rows.append([
            library, LIBRARY_TITLES[library], clip, "yes" if free else "no",
            "yes" if is_rm else "no",
            "yes" if (not is_rm and twin in names[library]) else "no",
            " ".join(shown),
        ])
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pck", default=None)
    parser.add_argument("--out", default=os.path.join(HERE, "published_clips.csv"))
    parser.add_argument("--keep", default=None)
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    args = parser.parse_args(argv)

    if args.keep and _inside_repo(args.keep):
        parser.error("--keep must be a folder outside the repository")
    temp = None
    pck = args.pck
    if pck is None:
        folder = args.keep or tempfile.mkdtemp(prefix="animviewer_")
        temp = None if args.keep else folder
        os.makedirs(folder, exist_ok=True)
        pck = download(os.path.join(folder, "index.pck"))
    try:
        clips, facts = read_tag_list(pck)
    finally:
        if temp is not None:
            try:
                os.remove(os.path.join(temp, "index.pck"))
                os.rmdir(temp)
            except OSError:
                pass
    rows = rows_from(clips)
    with open(args.out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    print("data file: %d bytes, sha256 %s, made with Godot %s" % (facts["bytes"], facts["sha256"], facts["engine"]))
    for library in sorted(LIBRARY_TITLES):
        mine = [r for r in rows if r[0] == library]
        print("%s: %d clip names, %d tagged as in the free Standard download, %d root-motion clips"
              % (LIBRARY_TITLES[library], len(mine), sum(1 for r in mine if r[3] == "yes"),
                 sum(1 for r in mine if r[4] == "yes")))
    print("wrote %s (%d rows)" % (os.path.relpath(args.out, os.getcwd()), len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
