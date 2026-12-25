"""Compares movement_metrics.json with the numbers in the learning spike's source.

The arena tools read the character's numbers from movement_metrics.json. Those numbers were
copied from the spike (Spike/ArenaSpike). When the spike is tuned, this script shows what has
drifted, so that the metrics file can be updated by hand and the layout checked again.

It only reads. Plain Python 3, no third-party packages, no Blender.

Run from anywhere:
    python3 Art/Arena/sync_metrics.py --check      exit code 1 if any number differs or cannot be found
    python3 Art/Arena/sync_metrics.py              the same report, always exit code 0

The values are found with simple text patterns, so a rewrite of the spike's constructor can
make a value "not found". That is reported, not guessed.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
SPIKE = os.path.join(REPO, "Spike", "ArenaSpike")
METRICS_PATH = os.path.join(HERE, "movement_metrics.json")

NUMBER = r"(-?\d+(?:\.\d*)?)f?"
# (section, key, file under Spike/ArenaSpike, pattern with one group per value, which group)
SOURCE_PATTERNS = [
    ("Character", "CapsuleRadius", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"InitCapsuleSize\(\s*%s\s*,\s*%s\s*\)" % (NUMBER, NUMBER), 1),
    ("Character", "CapsuleHalfHeight", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"InitCapsuleSize\(\s*%s\s*,\s*%s\s*\)" % (NUMBER, NUMBER), 2),
    ("Character", "WalkSpeed", "Source/ArenaSpike/Abilities/SpikeAttributeSet.cpp", r"InitMoveSpeed\(\s*%s\s*\)" % NUMBER, 1),
    ("Character", "MaxAcceleration", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"->MaxAcceleration\s*=\s*%s" % NUMBER, 1),
    ("Character", "BrakingDecelerationWalking", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"->BrakingDecelerationWalking\s*=\s*%s" % NUMBER, 1),
    ("Character", "GravityScale", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"->GravityScale\s*=\s*%s" % NUMBER, 1),
    ("Character", "JumpZVelocity", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"->JumpZVelocity\s*=\s*%s" % NUMBER, 1),
    ("Character", "AirControl", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"->AirControl\s*=\s*%s" % NUMBER, 1),
    ("Character", "JumpMaxCount", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"\bJumpMaxCount\s*=\s*%s" % NUMBER, 1),
    ("Camera", "ArmLength", "Source/ArenaSpike/Character/SpikeCharacter.cpp", r"->TargetArmLength\s*=\s*%s" % NUMBER, 1),
    ("Camera", "ShoulderRight", "Source/ArenaSpike/Character/SpikeCharacter.h", r"ShoulderOffset\s*=\s*FVector\(\s*%s\s*,\s*%s\s*,\s*%s\s*\)" % (NUMBER, NUMBER, NUMBER), 2),
    ("Camera", "ShoulderUp", "Source/ArenaSpike/Character/SpikeCharacter.h", r"ShoulderOffset\s*=\s*FVector\(\s*%s\s*,\s*%s\s*,\s*%s\s*\)" % (NUMBER, NUMBER, NUMBER), 3),
    ("Energy", "Max", "Source/ArenaSpike/Abilities/SpikeAttributeSet.cpp", r"InitMaxEnergy\(\s*%s\s*\)" % NUMBER, 1),
    ("Energy", "RegenPerSecond", "Source/ArenaSpike/Abilities/SpikeGameplayEffects.cpp", r"EnergyRegenPerSecond\s*=\s*%s" % NUMBER, 1),
]
MOVES_CSV = "Content/Data/SpikeMoves.csv"


def compare(metrics: dict, spike_dir: str) -> list[tuple[str, str, object, object]]:
    """Returns (status, name, value in the metrics file, value in the spike) for every number looked at."""
    rows = []
    texts: dict[str, str | None] = {}
    for section, key, relative, pattern, group in SOURCE_PATTERNS:
        if relative not in texts:
            path = os.path.join(spike_dir, relative)
            texts[relative] = open(path, "r", encoding="utf-8").read() if os.path.exists(path) else None
        mine = metrics.get(section, {}).get(key)
        text = texts[relative]
        match = re.search(pattern, text) if text is not None else None
        if match is None:
            rows.append(("NOT FOUND", "%s.%s" % (section, key), mine, None))
            continue
        theirs = float(match.group(group))
        rows.append(("same" if mine is not None and float(mine) == theirs else "DIFFERENT", "%s.%s" % (section, key), mine, theirs))
    csv_path = os.path.join(spike_dir, MOVES_CSV)
    table = {}
    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                table[row[next(iter(row))]] = row
    for move, values in metrics.get("Moves", {}).items():
        for key, mine in values.items():
            name = "Moves.%s.%s" % (move, key)
            if move not in table or key not in table[move]:
                rows.append(("NOT FOUND", name, mine, None))
                continue
            theirs = float(table[move][key])
            rows.append(("same" if float(mine) == theirs else "DIFFERENT", name, mine, theirs))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare movement_metrics.json with the spike's source.")
    parser.add_argument("--check", action="store_true", help="exit with 1 if anything differs or is not found")
    parser.add_argument("--metrics", default=METRICS_PATH)
    parser.add_argument("--spike", default=SPIKE, help="folder of the spike project")
    args = parser.parse_args(argv)
    with open(args.metrics, "r", encoding="utf-8") as handle:
        metrics = json.load(handle)
    rows = compare(metrics, args.spike)
    bad = [r for r in rows if r[0] != "same"]
    for status, name, mine, theirs in rows:
        if status != "same":
            print("%-10s %-40s metrics file: %s   spike: %s" % (status, name, mine, theirs))
    print("%d numbers compared, %d the same, %d to look at." % (len(rows), len(rows) - len(bad), len(bad)))
    print("Not compared: EngineDefaults (engine values, not set by the spike) and ArenaRules (design limits).")
    return 1 if (bad and args.check) else 0


if __name__ == "__main__":
    sys.exit(main())
