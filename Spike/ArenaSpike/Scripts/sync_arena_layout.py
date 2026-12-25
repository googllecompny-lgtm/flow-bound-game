#!/usr/bin/env python3
"""Copy the arena layout from the art folder into the Unreal project.

The art side owns the layout: Art/Arena/layouts/<name>.json is generated there and checked
there. The Unreal project reads its own copy, Spike/ArenaSpike/Content/Data/<name>.json,
because Content/Data is the folder that is staged into packaged builds as loose files.
This script is the only thing that should write that copy.

    python3 Spike/ArenaSpike/Scripts/sync_arena_layout.py            copy the layout
    python3 Spike/ArenaSpike/Scripts/sync_arena_layout.py --check    change nothing; exit 1 if the two differ

Options:
    --name NAME    layout name without .json (default: Arena_Greybox_01)

Exit codes: 0 the copy is up to date (or was just written), 1 the copy differs or is
missing (--check only), 2 the source file is missing or is not valid JSON.

Plain Python 3, no packages. The files are compared and copied byte for byte.
"""

import argparse
import json
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent  # Spike/ArenaSpike
REPO_ROOT = PROJECT_DIR.parent.parent
SOURCE_DIR = REPO_ROOT / "Art" / "Arena" / "layouts"
TARGET_DIR = PROJECT_DIR / "Content" / "Data"


def shown(path: Path) -> str:
    """A path as a person would type it from the repository root."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy the arena layout into the Unreal project.")
    parser.add_argument("--check", action="store_true", help="change nothing; exit 1 if the two files differ")
    parser.add_argument("--name", default="Arena_Greybox_01", help="layout name without .json")
    args = parser.parse_args()

    source = SOURCE_DIR / f"{args.name}.json"
    target = TARGET_DIR / f"{args.name}.json"

    if not source.is_file():
        print(f"error: the source layout {shown(source)} does not exist", file=sys.stderr)
        return 2

    source_bytes = source.read_bytes()

    # Refuse to copy something the game could not read anyway.
    try:
        layout = json.loads(source_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as problem:
        print(f"error: {shown(source)} is not valid JSON: {problem}", file=sys.stderr)
        return 2
    if not isinstance(layout, dict) or layout.get("Schema") != "arena-layout":
        print(f"error: {shown(source)} is not an arena layout (its Schema field is not \"arena-layout\")", file=sys.stderr)
        return 2

    target_bytes = target.read_bytes() if target.is_file() else None
    same = target_bytes == source_bytes
    summary = (
        f"version {layout.get('Version')}, {len(layout.get('Kit', []))} piece types, "
        f"{len(layout.get('Placements', []))} placements, {len(layout.get('Spawns', []))} spawns"
    )

    if args.check:
        if same:
            print(f"ok: {shown(target)} is the same as {shown(source)} ({summary})")
            return 0
        if target_bytes is None:
            print(f"DIFFERENT: {shown(target)} does not exist")
        else:
            print(f"DIFFERENT: {shown(target)} is not the same as {shown(source)}")
        print("Run this script without --check to copy the layout.")
        return 1

    if same:
        print(f"unchanged: {shown(target)} already matches {shown(source)} ({summary})")
        return 0

    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source_bytes)
    print(f"copied {shown(source)} to {shown(target)} ({summary})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
