#!/usr/bin/env python3
"""Lets two bots play rounds of Larch without Unreal, to see whether the game holds together.

    python3 tools/larch/duel-bench/duel.py table                      every pairing of level and element
    python3 tools/larch/duel-bench/duel.py match --a Hard --b Easy    one pairing in detail
    python3 tools/larch/duel-bench/duel.py match --verbose 1 --rounds 1   and every event of it
    ... --set Throw.Damage=22 --set Hard.GuardChance=0.5              with other numbers

It compiles the game's own source, unchanged, against a small stand-in for the engine: the bot, the
rules, what pieces and zones do, and what a hit does. The abilities' timing is written after the game's
by hand (duel.cpp). README.md says what the results are worth. Needs clang++ or g++ with C++20.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
SOURCE = os.path.join(ROOT, "Game", "Larch", "Source", "Larch")
DATA = os.path.join(ROOT, "Game", "Larch", "Content", "Data")
OUT = os.path.join(HERE, "build")

# Headers that are replaced by the stand-in.
REPLACED = """CoreMinimal.h AIController.h GameplayTagContainer.h EngineUtils.h Larch.h LarchGameplayTags.h Engine/EngineTypes.h
Engine/DataTable.h Engine/World.h Engine/NetSerialization.h GameFramework/Actor.h Components/ActorComponent.h Components/CapsuleComponent.h
GameFramework/CharacterMovementComponent.h Kismet/GameplayStatics.h Subsystems/GameInstanceSubsystem.h Math/UnrealMathUtility.h
Abilities/LarchAbilities.h Abilities/LarchAbilitySystemComponent.h Abilities/LarchAttributeSet.h Character/LarchCharacter.h Match/LarchPlayerState.h""".split()

# Functions taken word for word from the game's source: file, and the start of each function.
TAKEN = [
    ("Pieces/LarchPiece.cpp", ["ALarchPiece::" + name for name in "Init SetMove Throw KnockOut CallHome PutInHand Break TakeHit PinFor ServerNow GetStateSeconds IsPinned GetRestRadius GetSide GetElement FindHeldPlace FindPlace Tick ServerTick HurtWhoStandsNear".split()]),
    ("Pieces/LarchPieceSet.cpp", ["ULarchPieceSet::" + name for name in "GetFighter NumHeld GetLodged NumLodged FindLodgedByView SolveLanding TakeAllInHand ThrowOne KnockOneOut".split()]),
    ("Combat/LarchZone.cpp", ["ALarchZone::" + name for name in "Place SecondsUntilReal GetMiddle Covers Tick HitWhoIsInside".split()]),
    ("Combat/LarchCombat.cpp", ["\t" + name for name in ("bool CanBeHitBy", "ELarchImpact Apply", "void Burn")]),
    ("Character/LarchCharacter.cpp", ["ALarchCharacter::ClampGroundAim"]),
    ("Abilities/LarchAbilities.cpp", ["ULarchAbility_Shape::Choose"]),
]
SUPER = {"LarchPiece": "AActor", "LarchZone": "AActor", "LarchPieceSet": "UActorComponent", "LarchBotController": "AAIController"}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as handle:
        handle.write(text)


def take(text, name):
    """One function out of a source file, by its name. It ends at the first bracket as far left as it began."""
    inside = name.startswith("\t")
    found = re.search(r"^%s\(" % re.escape(name) if inside else r"^[^\s/].*[ *&]%s\(" % re.escape(name), text, re.M)
    if not found:
        sys.exit("duel-bench: %s is no longer in the game's source; correct TAKEN in duel.py" % name.strip())
    end = text.index("\n\t}\n" if inside else "\n}\n", found.start()) + (4 if inside else 3)
    return text[found.start():end]


def build():
    stub = os.path.join(OUT, "stub")
    for name in REPLACED:
        write(os.path.join(stub, name), '#include "FakeLarch.h"\n')
    for name in ("LarchTypes", "LarchMoveData", "LarchBotSkill"):
        write(os.path.join(stub, name + ".generated.h"), "")
    for name, parent in SUPER.items():
        write(os.path.join(stub, name + ".generated.h"), "#undef GENERATED_BODY\n#define GENERATED_BODY() using Super = %s;\n" % parent)
    taken = ['#include "FakeLarch.h"', '#include "Combat/LarchCombat.h"', '#include "Combat/LarchRules.h"', '#include "Combat/LarchZone.h"', '#include "Pieces/LarchPiece.h"', '#include "Pieces/LarchPieceSet.h"',
             "void DealDamage(ALarchCharacter* Attacker, ALarchCharacter* Victim, float Damage);",
             "void SendPush(ALarchCharacter* Attacker, ALarchCharacter* Victim, const FVector& Direction, float Distance, float Time, float Stun);"]
    for file, names in TAKEN:
        with open(os.path.join(SOURCE, file)) as handle:
            text = handle.read()
        for name in names:
            body = take(text, name)
            taken.append("namespace LarchCombat {\n%s\n}" % body if name.startswith("\t") else body)
    write(os.path.join(OUT, "taken.cpp"), "\n\n".join(taken) + "\n")

    yard = {}
    path = os.path.join(DATA, "Yard_01.json")
    if os.path.exists(path):
        with open(path) as handle:
            yard = json.load(handle)
    rows = [(row["X"], row["Y"], row.get("Yaw", 0), *row["Size"]) for row in yard.get("Placements", []) if row.get("Group") == "Play" and row.get("Blocks") and row.get("Size") and row["Size"][2] > 45 and abs(row["X"]) < 1700 and abs(row["Y"]) < 1200 and "Ground" not in row["Mesh"]]
    if not rows:  # the bare yard of World/LarchYard.cpp
        rows = [(420, -430, 102, 300, 120, 90), (-420, 430, 102, 300, 120, 90)]
    write(os.path.join(OUT, "yard.txt"), "%g %g\n" % (yard.get("HalfX", 1800), yard.get("HalfY", 1300)) + "".join("%g %g %g %g %g %g\n" % row for row in rows))

    compiler = os.environ.get("CXX") or shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        sys.exit("duel-bench: no C++ compiler found. Set CXX.")
    files = [os.path.join(HERE, "duel.cpp"), os.path.join(OUT, "taken.cpp")] + [os.path.join(SOURCE, *name) for name in (("Bot", "LarchBotController.cpp"), ("Bot", "LarchBotRules.cpp"), ("Combat", "LarchRules.cpp"))]
    includes = ["-I" + path for path in (stub, HERE, os.path.join(HERE, "..", "..", "bot-bench"), SOURCE)]
    subprocess.run([compiler, "-std=c++20", "-O2", "-Wall", "-Wno-format-security", "-Wno-unused-private-field", *includes, *files, "-o", os.path.join(OUT, "duel")], check=True)


def match(options):
    command = [os.path.join(OUT, "duel"), "--data", DATA, "--blocks", os.path.join(OUT, "yard.txt"), *options]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def total(options, seeds, rounds):
    """Adds up several runs of one pairing."""
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        texts = list(pool.map(lambda seed: match([*options, "--seed", str(seed), "--rounds", str(rounds)]), range(1, seeds + 1)))
    heads = [re.match(r"rounds (\d+) wins (\d+) (\d+) draws (\d+) timeouts (\d+) mean ([\d.]+) shortest ([\d.]+) longest ([\d.]+) quiet ([\d.]+) stuck (\d+) minutes ([\d.]+) empty ([\d.]+) ([\d.]+) guarding ([\d.]+) ([\d.]+)", re.search(r"^rounds .*", text, re.M).group(0)) for text in texts]
    column = lambda index: [float(head.group(index)) for head in heads]
    result = {"rounds": sum(column(1)), "a": sum(column(2)), "b": sum(column(3)), "draws": sum(column(4)), "timeouts": sum(column(5)), "mean": sum(column(6)) / seeds, "shortest": min(column(7)), "longest": max(column(8)),
              "quiet": max(column(9)), "stuck": sum(column(10)), "minutes": sum(column(11)), "empty": (sum(column(12)) / seeds, sum(column(13)) / seeds), "guarding": (sum(column(14)) / seeds, sum(column(15)) / seeds), "dealt": [{}, {}], "did": [{}, {}]}
    for text in texts:
        for side, what, amount in re.findall(r"^dealt (\d) (\S+) ([\d.]+)", text, re.M):
            result["dealt"][int(side)][what] = result["dealt"][int(side)].get(what, 0) + float(amount)
        for side, times, what in re.findall(r"^did (\d) (\d+) (.*)", text, re.M):
            result["did"][int(side)][what] = result["did"][int(side)].get(what, 0) + int(times)
    return result


def table(options):
    print("%-26s%8s%8s%8s%8s%8s%8s%8s%8s   %s" % ("A against B", "A wins", "round s", "short", "long", "clock", "quiet s", "empty %", "stuck/m", "share of all damage"))
    for a, b in (("Easy", "Easy"), ("Normal", "Normal"), ("Hard", "Hard"), ("Normal", "Easy"), ("Hard", "Normal"), ("Hard", "Easy"), ("Normal", "Dummy")):
        for one, two in ((("Burr", "Coal"), ("Burr", "Burr"), ("Coal", "Coal")) if a == b else (("Burr", "Coal"), ("Coal", "Burr"))):
            r = total(["--a", a, "--b", b, "--ea", one, "--eb", two, *options], 3, 40)
            dealt = {}
            for side in r["dealt"]:
                for what, amount in side.items():
                    dealt[what] = dealt.get(what, 0) + amount
            shares = "  ".join("%s %.0f" % (what, 100 * amount / sum(dealt.values())) for what, amount in sorted(dealt.items(), key=lambda pair: -pair[1]))
            print("%-26s%7.0f%%%8.1f%8.1f%8.1f%8.0f%8.1f%8.0f%8.2f   %s" % ("%s %s, %s %s" % (a, one, b, two), 100 * (r["a"] + r["draws"] / 2) / r["rounds"], r["mean"], r["shortest"], r["longest"], r["timeouts"], r["quiet"], 100 * sum(r["empty"]) / 2, r["stuck"] / r["minutes"], shares), flush=True)


def detail(options):
    r = total(options, 3, 40)
    print("%d rounds, A won %d, B won %d. A round lasts %.1f s on average (%.1f to %.1f), %d went to the clock." % (r["rounds"], r["a"], r["b"], r["mean"], r["shortest"], r["longest"], r["timeouts"]))
    print("Longest time without damage %.1f s. No progress in walking %.2f times a minute." % (r["quiet"], r["stuck"] / r["minutes"]))
    for side in (0, 1):
        whole = sum(r["dealt"][side].values()) or 1
        print("\n%s: hands empty %.0f %% of the time, guarding %.0f %%" % ("AB"[side], 100 * r["empty"][side], 100 * r["guarding"][side]))
        print("  damage, share:    " + "  ".join("%s %.0f %%" % (what, 100 * amount / whole) for what, amount in sorted(r["dealt"][side].items(), key=lambda pair: -pair[1])))
        print("  times a minute:   " + "  ".join("%s %.1f" % (what, times / r["minutes"]) for what, times in sorted(r["did"][side].items(), key=lambda pair: -pair[1])))


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("table", "match"):
        sys.exit(__doc__)
    build()
    if sys.argv[1] == "table":
        table(sys.argv[2:])
    elif "--verbose" in sys.argv:
        print(match(sys.argv[2:]), end="")
    else:
        detail(sys.argv[2:])
