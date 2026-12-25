"""Shared code for the two preview tools: working out what each cached third-party file is.

What it holds: the rules that turn the files of one manifest item (or of several items
that share a folder, as Poly Haven's one-file-per-map downloads do) into a "group" with a
kind: a surface (a set of PBR maps), a sky (an HDR panorama), flat textures, or sounds.
It is a library, not a command:

    render_surface_previews.py   Blender script: renders surfaces and skies as tiles
    make_contact_sheets.py       lays the tiles and the flat textures out as labelled sheets

Standard library only, so it also loads inside Blender's own Python.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402

WORK_DIR = assetlib.TOOLS_DIR / "_work"            # ignored by Git
TILE_DIR = WORK_DIR / "previews"
SELFTEST_DIR = WORK_DIR / "selftest"
PREVIEW_DIR = assetlib.REPO_ROOT / "docs" / "art" / "previews" / "assets"
TILE_INDEX = "tiles.json"
REPEAT_M = 1.6   # in the surface tiles, the texture repeats about this often (metres)

IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png")
SKY_SUFFIXES = (".hdr", ".exr")
SOUND_SUFFIXES = (".ogg", ".wav", ".flac", ".mp3")

# Map names as ambientCG ("_Color", "_NormalGL") and Poly Haven ("_diff", "_nor_gl") write them.
# An optional resolution part ("_1k") may follow, as in "asphalt_02_diff_1k.jpg".
_TAIL = r"(?:[_-]\d+k)?\.(?:jpe?g|png)$"
MAP_PATTERNS = (
    ("colour", re.compile(r"[_-](?:color|colour|diff|diffuse|albedo|basecolor)" + _TAIL, re.I)),
    ("normal_gl", re.compile(r"[_-](?:normalgl|nor_gl)" + _TAIL, re.I)),
    ("normal_dx", re.compile(r"[_-](?:normaldx|nor_dx)" + _TAIL, re.I)),
    ("roughness", re.compile(r"[_-](?:roughness|rough)" + _TAIL, re.I)),
    ("metallic", re.compile(r"[_-](?:metalness|metallic|metal)" + _TAIL, re.I)),
    ("occlusion", re.compile(r"[_-](?:ambientocclusion|ao)" + _TAIL, re.I)),
    ("arm", re.compile(r"[_-](?:arm|orm)" + _TAIL, re.I)),
    ("height", re.compile(r"[_-](?:displacement|disp|height)" + _TAIL, re.I)),
)


def map_kind(name: str) -> Optional[str]:
    """Which PBR map a file name says it is, or None."""
    for kind, pattern in MAP_PATTERNS:
        if pattern.search(name):
            return kind
    return None


class Group(object):
    """The files of one asset, as the preview tools see it."""

    def __init__(self, source: str, label: str, title: str, retrieved: str) -> None:
        self.source = source          # manifest file name without .json
        self.label = label            # the asset id printed under its tile
        self.title = title
        self.retrieved = retrieved
        self.files = []  # type: List[Path]
        self.kind = "other"           # surface | sky | flat | sounds | other
        self.maps = {}  # type: Dict[str, Path]
        self.sky = None  # type: Optional[Path]
        self.images = []  # type: List[Path]
        self.sounds = []  # type: List[Path]

    def classify(self) -> None:
        self.files.sort(key=lambda p: p.as_posix().lower())
        for path in self.files:
            lower = path.name.lower()
            if lower.endswith(SKY_SUFFIXES):
                if self.sky is None:
                    self.sky = path
            elif lower.endswith(SOUND_SUFFIXES):
                self.sounds.append(path)
            elif lower.endswith(IMAGE_SUFFIXES):
                kind = map_kind(path.name)
                if kind is not None and kind not in self.maps:
                    self.maps[kind] = path
                self.images.append(path)
        if "colour" in self.maps:
            self.kind = "surface"
        elif self.sky is not None:
            self.kind = "sky"
        elif self.images:
            self.kind = "flat"
        elif self.sounds:
            self.kind = "sounds"


def collect_groups(manifests: List[assetlib.Manifest], cache: Path) -> List[Group]:
    """Every asset whose files are in the cache, in manifest order.

    An unpacked archive is one group, named after its item. Single files that sit together
    in a sub-folder of their source's folder (polyhaven/asphalt_02/...) form one group named
    after that folder. A single file directly in the source's folder is a group of its own.
    Items whose files are not in the cache are left out.
    """
    groups = []  # type: List[Group]
    by_folder = {}  # type: Dict[str, Group]
    for manifest in manifests:
        for item in manifest.items:
            target = cache.joinpath(*item.dest.parts)
            if item.unpack_dir is not None:
                folder = cache.joinpath(*item.unpack_dir.parts)
                if not folder.is_dir():
                    continue
                group = Group(manifest.stem, item.id, item.title, item.retrieved)
                group.files = [p for p in folder.rglob("*") if p.is_file() and p.name != assetlib.UNPACK_MARKER]
                groups.append(group)
                continue
            if not target.is_file():
                continue
            if len(item.dest.parts) > 2:
                key = "/".join(item.dest.parts[:-1]).lower()
                if key not in by_folder:
                    by_folder[key] = Group(manifest.stem, item.dest.parts[-2], item.title, item.retrieved)
                    groups.append(by_folder[key])
                by_folder[key].files.append(target)
            else:
                group = Group(manifest.stem, item.id, item.title, item.retrieved)
                group.files = [target]
                groups.append(group)
    for group in groups:
        group.classify()
    return groups


def safe_name(text: str) -> str:
    """A file name made from an id: letters, digits, dot, dash and underscore only."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("._") or "item"


def read_tile_index(tile_dir: Path) -> List[Dict[str, Any]]:
    path = tile_dir / TILE_INDEX
    if not path.is_file():
        return []
    with open(str(path), "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data.get("tiles", []) if isinstance(data, dict) else []


def split_cli(argv: List[str]) -> List[str]:
    """The arguments meant for a script.

    Under Blender ('blender --background --python script.py -- args') and under the bpy
    module ('python script.py -- args') they follow the '--' marker. Without a marker,
    everything after the script name is used, unless Blender itself is the program.
    """
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    program = Path(argv[0]).name.lower() if argv else ""
    return [] if program.startswith("blender") else argv[1:]


def write_png(path: Path, rows: Any) -> None:
    """Write an 8-bit RGB PNG from a height x width x 3 array of 0..255 values (top row first).

    Standard library only (plus the array's own tobytes), so it works inside Blender, which
    has numpy but no imaging package.
    """
    import struct
    import zlib

    height, width = int(rows.shape[0]), int(rows.shape[1])
    data = rows.astype("uint8")
    raw = b"".join(b"\x00" + data[y].tobytes() for y in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n")
        handle.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        handle.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        handle.write(chunk(b"IEND", b""))
