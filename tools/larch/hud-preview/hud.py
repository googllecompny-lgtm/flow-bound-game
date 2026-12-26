#!/usr/bin/env python3
"""Makes pictures of the game's interface during a duel, without Unreal.

    python3 tools/larch/hud-preview/hud.py [--size 1920x1080] [--behind picture.jpg] [--out folder]

It runs the game's own drawing code (UI/SLarchHud.cpp) with a stand-in for Slate that writes the shapes
down, and draws them with Pillow over a picture. Places, sizes and colours are the game's; the letters are
not (Unreal uses its own font). Scenes: fight, low, start, win. Needs clang++ or g++ with C++20, and Pillow.
"""
import argparse
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "duel-bench"))
import duel  # noqa: E402  its stand-in headers and its way of taking functions out of the game's source

OUT = os.path.join(HERE, "build")
SOURCE = duel.SOURCE


def build():
    duel.build()
    stub = os.path.join(OUT, "stub")
    shutil.copytree(os.path.join(duel.OUT, "stub"), stub, dirs_exist_ok=True)
    for name in """Widgets/SLeafWidget.h Fonts/FontMeasure.h Framework/Application/SlateApplication.h Match/LarchGameState.h Match/LarchPlayerController.h
            Rendering/DrawElements.h Settings/LarchUserSettings.h Styling/CoreStyle.h World/LarchAssets.h Match/LarchPlayerState.h""".split():
        duel.write(os.path.join(stub, name), '#include "FakeSlate.h"\n')
    with open(os.path.join(SOURCE, "UI", "SLarchHud.cpp")) as handle:
        code = handle.read()
    for old, new in (("World->GetGameState<ALarchGameState>()", "&HudState"), ("ALarchPlayerState", "ALarchDuellist"), ("Mine->GetPlayerState()", "&HudState.Duellists[0]"),
                     ("Player->GetPlayerState<APlayerState>()", "&HudState.Duellists[0]"), ("World->GetNetMode() == NM_Client", "bHudIsClient"), ("ULarchAttributeSet::GetMaxHealthAttribute()", "FGameplayAttribute::MaxHealth")):
        code = code.replace(old, new)
    duel.write(os.path.join(OUT, "Hud.cpp"), code)
    compiler = os.environ.get("CXX") or shutil.which("clang++") or shutil.which("g++")
    includes = ["-I" + path for path in (stub, HERE, os.path.join(HERE, "..", "duel-bench"), os.path.join(HERE, "..", "..", "bot-bench"), SOURCE)]
    files = [os.path.join(HERE, "hud.cpp"), os.path.join(OUT, "Hud.cpp"), os.path.join(duel.OUT, "taken.cpp"), os.path.join(SOURCE, "Combat", "LarchRules.cpp")]
    subprocess.run([compiler, "-std=c++20", "-O1", "-w", *includes, *files, "-o", os.path.join(OUT, "hud")], check=True)


def font(size, bold):
    for name in (("OpenSans-Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf") if bold else ("OpenSans-Regular.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def picture(scene, width, height, behind):
    text = subprocess.run([os.path.join(OUT, "hud"), scene, str(width), str(height)], check=True, capture_output=True, text=True).stdout
    zoom = 2  # drawn twice as large and shrunk, for smooth edges
    if behind:
        base = Image.open(behind).convert("RGB")
        scale = max(width / base.width, height / base.height)
        base = base.resize((round(base.width * scale), round(base.height * scale)))
        left, top = (base.width - width) // 2, (base.height - height) // 2
        base = base.crop((left, top, left + width, top + height)).resize((width * zoom, height * zoom)).convert("RGBA")
    else:
        base = Image.new("RGBA", (width * zoom, height * zoom), (150, 128, 100, 255))
    rows = [line.split(" ") for line in text.splitlines()]
    for row in sorted(rows, key=lambda one: int(one[1])):
        colour = tuple(int(value) for value in row[2:6])
        if colour[3] == 0:
            continue
        sheet = Image.new("RGBA", base.size, (0, 0, 0, 0))
        pen = ImageDraw.Draw(sheet)
        if row[0] == "text":
            x, y, size, spacing, weight = float(row[6]) * zoom, float(row[7]) * zoom, round(int(row[8]) * 4 / 3 * zoom), int(row[9]), row[10]
            letters = font(size, weight == "Bold")
            for letter in " ".join(row[11:]):
                pen.text((x, y), letter, font=letters, fill=colour)
                x += letters.getlength(letter) + size * spacing / 1000
        else:
            numbers = [float(value) * zoom for value in row[6:]]
            if row[0] == "tri":
                pen.polygon(list(zip(numbers[0::2], numbers[1::2])), fill=colour)
            else:
                pen.line(list(zip(numbers[1::2], numbers[2::2])), fill=colour, width=max(round(numbers[0]), 1), joint="curve")
        base.alpha_composite(sheet)
    return base.convert("RGB").resize((width, height), Image.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description="Pictures of the interface, drawn by the game's own code.")
    parser.add_argument("--size", default="1920x1080")
    parser.add_argument("--behind", help="a picture to put behind it")
    parser.add_argument("--scenes", default="fight,low,start,win")
    parser.add_argument("--out", default=OUT)
    args = parser.parse_args()
    build()
    width, height = (int(part) for part in args.size.split("x"))
    for scene in args.scenes.split(","):
        path = os.path.join(args.out, "hud_%s.jpg" % scene)
        picture(scene, width, height, args.behind).save(path, quality=88)
        print(path)


if __name__ == "__main__":
    main()
