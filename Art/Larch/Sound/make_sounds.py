#!/usr/bin/env python3
"""Computes the game's sounds and writes them as 48 kHz WAV files to Art/Export/Larch/Sound.

    python3 Art/Larch/Sound/make_sounds.py [--only S_Land,S_Throw]

No recording and no sample is used: every sound is built here from noise and decaying tones, the way
struck wood, stone, cloth and air behave. Fixed seeds, so the files are the same every time. They are
a first set to play with; a sound designer should replace them. Needs numpy.

The names are the ones the code asks for (Game/Larch/Source/Larch/Fx/LarchBurst.cpp).
"""
import argparse
import os
import wave

import numpy as np

RATE = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Export", "Larch", "Sound")


def seconds(length):
    return np.arange(int(RATE * length)) / RATE


def noise(rng, length, low, high, tilt=0.0):
    """Noise between two frequencies with soft edges. tilt < 0 makes it darker."""
    count = int(RATE * length)
    spectrum = np.fft.rfft(rng.standard_normal(count))
    f = np.maximum(np.fft.rfftfreq(count, 1 / RATE), 1.0)
    shape = 1 / (1 + (low / f) ** 4) / (1 + (f / high) ** 4) * (f / 1000.0) ** tilt
    sound = np.fft.irfft(spectrum * shape, count)
    return sound / (np.abs(sound).max() + 1e-9)


def decay(length, attack, fall):
    """Rises in `attack` seconds, then falls by 60 dB in `fall` seconds."""
    t = seconds(length)
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-6.9 * np.maximum(t - attack, 0) / fall)


def ring(length, tones, fall, glide=0.0):
    """Decaying tones: (frequency, loudness, how much faster than `fall` it dies)."""
    t = seconds(length)
    sound = np.zeros_like(t)
    for frequency, loudness, faster in tones:
        phase = 2 * np.pi * frequency * (t + glide * (1 - np.exp(-t * 30)) / 30)
        sound += loudness * np.sin(phase) * np.exp(-6.9 * t * faster / fall)
    return sound


def thump(length, start, end, fall):
    """A low blow: a tone that drops quickly."""
    t = seconds(length)
    frequency = end + (start - end) * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(frequency) / RATE) * np.exp(-6.9 * t / fall)


def put(target, sound, at=0.0, loudness=1.0):
    start = int(at * RATE)
    count = min(len(sound), len(target) - start)
    if count > 0:
        target[start:start + count] += loudness * sound[:count]
    return target


def grains(rng, length, count, spread, low, high, fall):
    """Many small knocks: gravel, splinters, dust falling back."""
    total = np.zeros(int(RATE * length))
    for _ in range(count):
        at = min(rng.exponential(spread), length * 0.9)
        size = rng.uniform(0.2, 1.0)
        put(total, noise(rng, fall * 1.4, low * rng.uniform(0.7, 1.5), high * rng.uniform(0.7, 1.3)) * decay(fall * 1.4, 0.0005, fall), at, size * np.exp(-at / length * 2))
    return total


def swish(rng, length, low, high, peak, loudness=1.0):
    """Air: noise whose colour and loudness swell to `peak` and fall away."""
    t = seconds(length)
    envelope = np.exp(-((t - peak) / (length * 0.22)) ** 2)
    dark = noise(rng, length, low * 0.5, low * 1.8)
    bright = noise(rng, length, low * 1.5, high)
    return loudness * envelope * (dark * (1 - 0.7 * envelope) + bright * 0.8 * envelope)


def finish(sound, loudest=0.89, drive=1.0):
    sound = np.tanh(sound * drive / (np.abs(sound).max() + 1e-9)) / np.tanh(drive)
    fade = min(len(sound) // 8, int(0.02 * RATE))
    sound[-fade:] *= np.linspace(1, 0, fade)
    return sound / (np.abs(sound).max() + 1e-9) * loudest


def blank(length):
    return np.zeros(int(RATE * length))


def make(rng):
    wood = [(410, 1, 1), (930, .55, 1.6), (1510, .3, 2.2), (2380, .16, 3)]
    stone = [(720, .7, 1.4), (1850, .6, 2), (3120, .35, 2.6), (4900, .2, 3.4)]
    sounds = {}

    s = blank(0.35)
    put(s, noise(rng, .08, 700, 6500) * decay(.08, .0005, .05), 0, .8)
    put(s, thump(.2, 260, 110, .12), 0, .9)
    put(s, ring(.2, wood, .1), 0, .25)
    sounds["S_HitLight"] = finish(s, .75, 1.6)

    s = blank(1.1)
    put(s, noise(rng, .05, 1200, 9000) * decay(.05, .0004, .035), 0, .9)
    put(s, thump(.8, 190, 46, .55), 0, 1.5)
    put(s, noise(rng, .5, 90, 900, -.4) * decay(.5, .001, .3), 0, .8)
    put(s, ring(.4, wood, .22), .002, .35)
    put(s, grains(rng, .9, 26, .16, 1200, 5000, .03), .04, .30)
    sounds["S_HitHeavy"] = finish(s, .92, 2.2)

    s = blank(0.45)
    put(s, ring(.4, wood, .2), 0, .8)
    put(s, noise(rng, .05, 1500, 7000) * decay(.05, .0004, .03), 0, .5)
    sounds["S_Guard"] = finish(s, .7, 1.4)

    s = blank(0.9)
    put(s, ring(.7, wood, .36), 0, .9)
    put(s, ring(.5, stone, .25), .006, .4)
    put(s, thump(.5, 170, 62, .35), 0, 1.1)
    put(s, grains(rng, .6, 12, .1, 1500, 6000, .03), .03, .25)
    sounds["S_GuardHeavy"] = finish(s, .88, 2.0)

    s = blank(1.3)
    put(s, noise(rng, .12, 900, 9000) * decay(.12, .0004, .08), 0, 1)
    put(s, thump(.8, 210, 50, .5), 0, 1.3)
    put(s, ring(.7, stone, .4), .004, .6)
    put(s, grains(rng, 1.1, 50, .2, 1300, 6500, .04), .02, .5)
    sounds["S_GuardBreak"] = finish(s, .92, 2.2)

    sounds["S_Dodge"] = finish(swish(rng, .32, 500, 5200, .1), .6)
    sounds["S_Throw"] = finish(put(swish(rng, .6, 260, 3400, .24), swish(rng, .35, 900, 6500, .16), .1, .5), .75)

    s = blank(0.4)
    put(s, noise(rng, .35, 2200, 9000) * decay(.35, .01, .25), 0, .8)
    put(s, grains(rng, .35, 14, .08, 2500, 9000, .012), 0, .6)
    sounds["S_Burn"] = finish(s, .5)

    s = blank(1.2)
    put(s, thump(.9, 150, 40, .6), 0, 1.6)
    put(s, noise(rng, .5, 120, 1500, -.5) * decay(.5, .001, .32), 0, .9)
    put(s, ring(.3, stone, .14), .001, .3)
    put(s, grains(rng, 1.0, 46, .22, 900, 5200, .03), .03, .35)
    sounds["S_Land"] = finish(s, .9, 2.0)

    s = blank(1.1)
    put(s, noise(rng, .09, 1500, 11000) * decay(.09, .0003, .06), 0, 1)
    put(s, ring(.5, stone, .28), 0, .8)
    put(s, thump(.4, 240, 80, .25), 0, .8)
    put(s, grains(rng, 1.0, 60, .2, 1600, 8000, .025), .01, .5)
    sounds["S_PieceBreak"] = finish(s, .85, 1.8)

    s = blank(0.3)
    put(s, noise(rng, .06, 1200, 8000) * decay(.06, .0004, .04), 0, 1)
    put(s, grains(rng, .28, 8, .05, 1500, 7000, .015), .01, .4)
    sounds["S_ShotWall"] = finish(s, .55)

    s = blank(1.4)
    put(s, thump(1.1, 230, 38, .8), 0, 1.7)
    put(s, noise(rng, .7, 200, 5200, -.3) * decay(.7, .001, .45), 0, 1)
    put(s, ring(.9, [(98, 1, 1), (196, .6, 1.4), (311, .5, 1.8)], .7), 0, .6)
    put(s, grains(rng, 1.2, 40, .25, 1000, 6000, .03), .05, .3)
    sounds["S_Point"] = finish(s, .92, 2.4)

    s = blank(1.5)     # a cord drawn tight, then plucked
    put(s, ring(1.4, [(147, 1, 1), (294, .7, 1.3), (441, .5, 1.6), (735, .3, 2.2), (1470, .15, 3)], 1.1, .5), 0, 1)
    put(s, noise(rng, .06, 900, 7000) * decay(.06, .0004, .04), 0, .6)
    put(s, thump(.6, 160, 60, .4), 0, .7)
    sounds["S_Line"] = finish(s, .85, 1.6)

    s = blank(2.6)     # three blows that become one, the loudest thing in the game
    for index, at in enumerate((0, .035, .07)):
        put(s, thump(2.2, 220 - 20 * index, 30, 1.6), at, 1.6)
        put(s, noise(rng, .09, 700, 9000) * decay(.09, .0004, .06), at, .8)
    put(s, noise(rng, 2.0, 60, 2200, -.6) * decay(2.0, .004, 1.5), .05, 1.1)
    put(s, ring(2.2, [(65, 1, 1), (98, .8, 1.1), (130, .6, 1.4), (196, .5, 1.8)], 2.0), .05, .8)
    put(s, grains(rng, 2.3, 110, .5, 700, 5000, .04), .1, .35)
    sounds["S_Triangle"] = finish(s, .97, 2.8)

    s = blank(0.9)     # something heavy dragged off the ground and through the air
    t = seconds(.9)
    put(s, noise(rng, .9, 90, 700, -.3) * np.minimum(t / .08, 1) * np.exp(-t * 2.5), 0, .8)
    put(s, swish(rng, .8, 300, 3000, .5), .1, .8)
    sounds["S_Call"] = finish(s, .75, 1.4)

    s = blank(0.5)
    put(s, thump(.4, 95, 60, .3), 0, .8)
    put(s, ring(.4, [(523, 1, 1), (1046, .3, 1.6)], .4), 0, .35)
    sounds["S_Tick"] = finish(s, .6)

    # Wind over the flats, a loop of twelve seconds. Its ends are folded over each other, so it has no seam.
    length, overlap = 12.0, 2.0
    raw = noise(rng, length + overlap, 60, 900, -.7)
    t = seconds(length + overlap)
    slow = sum(np.sin(2 * np.pi * k * t / length + p) for k, p in ((1, .3), (2, 1.9), (3, 4.1))) / 3
    raw *= .55 + .35 * slow
    whistle = noise(rng, length + overlap, 500, 900) * np.maximum(slow, 0) ** 2 * .18
    raw += whistle
    keep, fold = int(length * RATE), int(overlap * RATE)
    up = np.sin(np.linspace(0, np.pi / 2, fold))
    loop = raw[:keep].copy()
    loop[:fold] = raw[:fold] * up + raw[keep:keep + fold] * np.cos(np.linspace(0, np.pi / 2, fold))
    sounds["S_Wind"] = loop / np.abs(loop).max() * .5
    return sounds


def main():
    parser = argparse.ArgumentParser(description="Compute the game's sounds.")
    parser.add_argument("--only", help="names, separated by commas")
    args = parser.parse_args()
    os.makedirs(OUT, exist_ok=True)
    wanted = args.only.split(",") if args.only else None
    for name, sound in make(np.random.default_rng(20261226)).items():
        if wanted and name not in wanted:
            continue
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(RATE)
            handle.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
        loud = 20 * np.log10(np.sqrt(np.mean(sound ** 2)) + 1e-9)
        spectrum = np.abs(np.fft.rfft(sound)) ** 2
        centre = float((np.fft.rfftfreq(len(sound), 1 / RATE) * spectrum).sum() / spectrum.sum())
        print("%-14s %5.2f s  peak %.2f  average %6.1f dB  centre %5.0f Hz" % (name, len(sound) / RATE, np.abs(sound).max(), loud, centre))


if __name__ == "__main__":
    main()
