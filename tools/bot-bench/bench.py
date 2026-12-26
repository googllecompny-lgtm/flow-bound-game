#!/usr/bin/env python3
"""Plays matches with the practice bot's real source files and a small stand-in for Unreal Engine.

    tools/bot-bench/bench.py table                          the standard cases, 24 matches of 90 s each
    tools/bot-bench/bench.py table --seeds 60 --hz 30       more matches, at 30 ticks a second
    tools/bot-bench/bench.py match --level Hard --person bot --seed 3 --verbose 1
                                                            one match, with the bot's own log lines

Match options: --level Easy|Normal|Hard; --person still|hold|strafe|circle|bot (what the other side
does); --at X,Y,Z and --from X,Y,Z (where the person and the bot start, cm, arena space);
--floor N (no arena, only a square floor reaching N cm each way); --seconds, --seed, --hz;
--trace 1 (the bot's thoughts five times a second).

Needs clang++ or g++ with C++20. README.md says what the results prove and what they do not.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.environ.get("SPIKE", os.path.join(HERE, "..", "..", "Spike", "ArenaSpike"))
OUT = os.environ.get("BOT_BENCH_OUT", os.path.join(tempfile.gettempdir(), "bot-bench"))
SOURCE = os.path.join(SPIKE, "Source", "ArenaSpike")
DATA = os.path.join(SPIKE, "Content", "Data")

# Engine headers the bot's files ask for, and project headers the stand-in replaces.
REPLACED = """CoreMinimal.h AIController.h GameplayTagContainer.h ArenaSpike.h EngineUtils.h SpikeGameplayTags.h
Abilities/SpikeAbilitySystemComponent.h Abilities/SpikeAttributeSet.h Character/SpikeCharacter.h
Components/CapsuleComponent.h Engine/World.h Engine/DataTable.h Engine/EngineTypes.h
GameFramework/CharacterMovementComponent.h Kismet/GameplayStatics.h Player/SpikePlayerState.h
Subsystems/GameInstanceSubsystem.h""".split()

CASES = [(level, ["--person", person]) for level in ("Easy", "Normal", "Hard") for person in ("still", "strafe", "circle", "bot")] + [
    ("Normal", ["--person", "hold", "--at", "0,0,260", "--from", "0,-450,0"]),          # person on the centre slab, bot at its foot
    ("Normal", ["--person", "hold", "--at", "-200,1200,260", "--from", "-200,950,0"]),  # person on a tower, bot at its foot
    ("Normal", ["--person", "hold", "--at", "-1000,1200,80"]),                          # person on the terrace
    ("Normal", ["--person", "hold", "--at", "0,0,260"]),
]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as handle:
        handle.write(text)


def build():
    stub = os.path.join(OUT, "stub")
    for name in REPLACED:
        write(os.path.join(stub, name), '#include "FakeUnreal.h"\n')
    for name in ("SpikeMoveData", "SpikeBotSkill", "SpikeTypes"):
        write(os.path.join(stub, name + ".generated.h"), "#undef GENERATED_BODY\n#define GENERATED_BODY()\n")
    write(os.path.join(stub, "SpikeBotController.generated.h"), "#undef GENERATED_BODY\n#define GENERATED_BODY() using Super = AAIController;\n")

    with open(os.path.join(DATA, "Arena_Greybox_01.json")) as handle:
        layout = json.load(handle)
    kit = {row["Piece"]: row for row in layout["Kit"]}
    lines = []
    for place in layout["Placements"]:
        piece = kit[place["Piece"]]
        if piece["Collision"] != "None" and piece["Access"] != "Floor":
            numbers = [place["X"], place["Y"], place["Z"], place["Yaw"], piece["SizeX"], piece["SizeY"], piece["SizeZ"], int(piece["Shape"] in ("Ramp", "Steps"))]
            lines.append(" ".join(map(str, numbers)))
    write(os.path.join(OUT, "arena.txt"), "\n".join(lines) + "\n")

    compiler = os.environ.get("CXX") or shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        sys.exit("No C++ compiler found. Set CXX.")
    bot = [os.path.join(SOURCE, "Bot", name) for name in ("SpikeBotController.cpp", "SpikeBotRules.cpp")]
    subprocess.run([compiler, "-std=c++20", "-O2", "-Wall", "-Wno-format-security", "-I" + stub, "-I" + HERE, "-I" + SOURCE,
                    os.path.join(HERE, "bench.cpp"), *bot, "-o", os.path.join(OUT, "bench")], check=True)


def match(options):
    command = [os.path.join(OUT, "bench"), "--data", DATA, "--arena", os.path.join(OUT, "arena.txt"), *options]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def table(options):
    seeds = 24
    if "--seeds" in options:
        at = options.index("--seeds")
        seeds = int(options[at + 1])
        options = options[:at] + options[at + 2:]
    columns = [("seen", "first seen"), ("open", "shot open"), ("lost", "lost sight"), ("hidden", "longest hidden"), ("moves", "move changes"),
               ("turns", "about-turns"), ("fired", "fired"), ("hit", " hit"), ("given", "given"), ("taken", "taken"), ("stunned", r"\| stunned")]

    def one(job):
        text = match(["--level", job[0], *job[1], "--seed", str(job[2]), *options])
        return {key: float(re.search(label + r"\s+(-?[\d.]+)", text).group(1)) for key, label in columns}

    print("Averages over %d matches. 'worst' is the worst single match." % seeds)
    print("%-54s%7s%7s%7s%7s%8s%7s%7s%7s%6s%6s%6s%8s" % ("case", "seen s", "open %", "worst", "lost/m", "hidden", "moves/m", "turns/m", "fired", "hit %", "KO", "KO'd", "stunned"))
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        for level, person in CASES:
            rows = list(pool.map(one, [(level, person, seed) for seed in range(1, seeds + 1)]))
            mean = {key: sum(row[key] for row in rows) / seeds for key, _ in columns}
            never = sum(row["seen"] < 0 for row in rows)
            print("%-54s%7.1f%7.0f%7.0f%7.1f%8.1f%7.0f%7.0f%7.0f%6.0f%6.1f%6.1f%8.1f%s" % (
                level + " " + " ".join(person), mean["seen"], mean["open"], min(row["open"] for row in rows), mean["lost"], max(row["hidden"] for row in rows),
                mean["moves"], mean["turns"], mean["fired"], 100 * mean["hit"] / max(mean["fired"], 1), mean["given"], mean["taken"], mean["stunned"],
                "  NEVER SAW THE TARGET in %d" % never if never else ""), flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("table", "match"):
        sys.exit(__doc__)
    build()
    if sys.argv[1] == "table":
        table(sys.argv[2:])
    else:
        print(match(sys.argv[2:]), end="")
