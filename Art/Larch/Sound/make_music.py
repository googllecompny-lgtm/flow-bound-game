#!/usr/bin/env python3
"""Composes and computes the game's music: 48 kHz stereo WAV files in Art/Export/Larch/Sound.

    python3 Art/Larch/Sound/make_music.py [--only MU_Menu,MU_Duel]

No recording, no sample and no borrowed tune. Every string, drum, piece of wood and iron is worked out
here from the way such a thing vibrates. Fixed seeds, so the files are the same every time. It is a
first score to play with; a composer should replace it. Needs numpy.

The idea is the game's own: one piece is a point, two a line, three a triangle. The plucked figure
starts as one note, becomes two (a fifth), then three (a fifth and another on top), and is called back.
All of it is centred on D, the note of the drawn cord in S_Line.

    MU_Menu        a loop of 72 s
    MU_Duel_Low    a loop of 60 s, sixteen bars of five beats (three and two): stands alone
    MU_Duel_High   the same bars and harmony, to be started together with Low and faded in over it
    MU_RoundWon, MU_RoundLost, MU_Victory, MU_Defeat    endings, played once

A loop is written on a circle: whatever sounds past the end is added to the beginning, the room too.
"""
import argparse
import functools
import os
import sys
import wave

import numpy as np

sys.dont_write_bytecode = True
from make_sounds import OUT, RATE, decay, noise, seconds, thump  # noqa: E402

BEAT = 0.75           # the duel: 80 beats a minute
BAR = 5 * BEAT
BARS = 16
CEILING = 10 ** (-1.5 / 20)
NAMES = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "Bb": 1, "B": 2}


def pitch(name):
    """'D3' or 'Bb2' to hertz."""
    return 440.0 * 2 ** (NAMES[name[:-1]] / 12 + int(name[-1]) - 4)


# ---------------------------------------------------------------- the instruments

def string(rng, frequency, force=.7, ringing=3.0, bright=1.0, place=None):
    """A plucked string: its partials are a little sharp (stiffness), the high ones die first, and it
    swings in two directions that die at different speeds, which gives the bend in its decay."""
    place = place or rng.uniform(.15, .23)
    length = min(ringing * 1.05, 7.0)
    t = seconds(length)
    slope = (-6.9 * t).astype(np.float32)
    n = np.arange(1, 41)
    f = n * frequency * np.sqrt(1 + 1.6e-4 * n ** 2)
    keep = f < 6500
    n, f = n[keep], f[keep]
    roll = (1500 + 3200 * force) * bright * rng.uniform(.9, 1.1)
    loud = np.sin(np.pi * n * place) / n * np.exp(-f / roll) * rng.uniform(.8, 1.2, len(n))
    fall = ringing / (1 + (f / 1300) ** 1.2)
    bend = .004 * force * (1 - np.exp(-t * 14)) / 14        # starts a few cents sharp
    sound = np.zeros(len(t), dtype=np.float32)
    for hertz, level, dies in zip(f.tolist(), loud.tolist(), fall.tolist()):
        used = min(len(t), int(RATE * dies * 1.1))
        turn = 2 * np.pi * hertz * (t[:used] + bend[:used])
        split = 2 * np.pi * hertz * rng.uniform(.0003, .0007)
        other = (turn + split * t[:used] + .4).astype(np.float32)
        sound[:used] += level * (.62 * np.cos(turn.astype(np.float32)) * np.exp(slope[:used] / (dies * .45))
                                 + .38 * np.cos(other) * np.exp(slope[:used] / dies))
    sound /= np.abs(sound).max() + 1e-9
    finger = noise(rng, .03, 600, 2500 + 2500 * force) * decay(.03, .002, .02)
    sound[:len(finger)] += .16 * finger
    sound[:72] *= np.linspace(0, 1, 72)
    return edge(sound) * force


def bow(rng, frequency, length, attack=2.5, release=3.0, dark=900.0, players=2, tremble=0.0):
    """A bowed string: a rough saw whose colour opens with the pressure of the bow. No vibrato; the
    pitch drifts by a few cents and every partial breathes by itself. Worked out at a third of the rate,
    which is enough for it, and then filled in."""
    count = int(RATE * length / 3)
    t = np.arange(count) * 3 / RATE
    slow = np.linspace(0, length, int(length * 200))        # the hand is worked out 200 times a second

    def drift(every, size):
        points = max(4, int(length / every) + 3)
        return np.interp(slow, np.linspace(0, length, points), rng.standard_normal(points)) * size

    swell = np.sin(np.pi / 2 * np.clip(slow / attack, 0, 1)) ** 2 * np.sin(np.pi / 2 * np.clip((length - slow) / release, 0, 1)) ** 2
    pressure = np.clip(swell * (1 + drift(.7, .10)), 0, 1.4)
    if tremble:
        pressure *= .62 + .38 * np.abs(np.sin(np.pi * slow / tremble + drift(.5, .12))) ** .8
    total = np.zeros(count, dtype=np.float32)
    for player in range(players):
        weight = .55 ** player                              # unequal, so that two never silence each other
        cents = np.interp(t, slow, rng.uniform(-3.5, 3.5) + drift(.9, 2.0))
        turn = 2 * np.pi * (np.cumsum(frequency * 2 ** (cents / 1200)) * 3 / RATE + rng.random())
        partial, before, twice = np.sin(turn).astype(np.float32), np.zeros(count, np.float32), (2 * np.cos(turn)).astype(np.float32)
        for n in range(1, 41):
            hertz = n * frequency
            if hertz > 5000:
                break
            colour = np.exp(-hertz / (dark * (.55 + .75 * pressure))) / n ** .75 * (1 + drift(.45, .22)) * pressure
            total += weight * partial * np.interp(t, slow, colour).astype(np.float32)
            partial, before = twice * partial - before, partial
    total /= np.abs(total).max() + 1e-9
    tone = np.fft.irfft(np.fft.rfft(total), count * 3) * 3
    press = np.interp(np.arange(count * 3) / RATE, slow, pressure ** 2)
    hair = noise(rng, count * 3 / RATE + .001, 350, 3000, -.5)[:count * 3]
    return (tone + .06 * hair * press).astype(np.float32)


def skin(rng, frequency, force=.7, rim=.2, fall=.5, slack=1.0):
    """A drum struck by hand. rim: 0 is the middle (round and low), 1 the edge (thin and high)."""
    length = fall * 1.15
    t = seconds(length)
    drop = t + slack * (.05 + .13 * force) * (1 - np.exp(-t * 30)) / 30
    sound = np.zeros_like(t)
    modes = ((1.0, 1.0, .05), (1.594, .15, .75), (2.136, .06, .7), (2.296, .45, .3), (2.653, .04, .5),
             (2.918, .05, .45), (3.156, .04, .35), (3.598, .20, .25), (4.06, .03, .3), (4.60, .03, .22))
    for index, (ratio, middle, edge_) in enumerate(modes):
        ratio *= rng.uniform(.992, 1.008) if index else 1.0
        level = (middle * (1 - rim) + edge_ * rim) * rng.uniform(.8, 1.2) * (.45 + .55 * force) ** (ratio - 1)
        sound += level * np.sin(2 * np.pi * frequency * ratio * drop) * np.exp(-6.9 * t * (.7 + .5 * ratio) / fall / 1.2)
    sound /= np.abs(sound).max() + 1e-9
    palm = noise(rng, .05, 200, 1300 + 3200 * force * (.5 + rim), -.3) * decay(.05, .0012, .022 + .02 * (1 - rim))
    sound[:len(palm)] += (.24 + .30 * rim) * palm[:len(sound)]
    return edge(sound) * force


def big(rng, force=.8, frequency=73.4, fall=1.0):
    """The large slack drum: a skin with weight under it. Tuned to a note of the scale, D unless told otherwise."""
    sound = skin(rng, frequency * rng.uniform(.994, 1.006), force, rng.uniform(.03, .14), fall, 1.5)
    weight = thump(fall, frequency * 1.9, frequency, fall * .7) * .45 * force
    sound[:len(weight)] += weight[:len(sound)]
    return edge(sound)


def wood(rng, frequency, force=.6, fall=.16):
    """A hung piece of timber with a hollow under it: the partials of a free bar, soon gone."""
    t = seconds(fall * 1.3)
    sound = np.zeros_like(t)
    for ratio, level, faster in ((1, 1, 1), (2.572, .5, 1.6), (4.644, .24, 2.4), (6.984, .10, 3.4)):
        hertz = frequency * ratio * rng.uniform(.994, 1.006)
        sound += level * rng.uniform(.75, 1.25) * force ** (ratio * .25) * np.sin(2 * np.pi * hertz * t) * np.exp(-6.9 * t * faster / fall)
    sound += .35 * np.sin(2 * np.pi * frequency * .5 * t) * np.exp(-6.9 * t / (fall * .6))
    knock = noise(rng, .02, 300, 4000, -.3) * decay(.02, .0008, .01)
    sound[:len(knock)] += .2 * knock
    return edge(sound / (np.abs(sound).max() + 1e-9)) * force


def iron(rng, frequency, force=.6, fall=2.2, held=0.0):
    """A bar of old iron struck with something padded. held: how much a hand on it stops the ringing."""
    fall *= 1 - .8 * held
    t = seconds(fall * 1.1)
    sound = np.zeros_like(t)
    for ratio, level, faster in ((1, .8, 1), (1.483, .55, 1.2), (1.932, .5, 1.1), (2.546, .42, 1.6), (3.392, .36, 1.8),
                                 (4.083, .28, 2.2), (5.417, .22, 2.7), (6.79, .15, 3.4), (8.61, .10, 4.2)):
        hertz = frequency * ratio
        beat = rng.uniform(.5, 1.7)
        level *= rng.uniform(.7, 1.3) * (.35 + .65 * force) ** (ratio * .5)
        sound += level * np.exp(-6.9 * t * faster / fall) * (np.sin(2 * np.pi * hertz * t) + .6 * np.sin(2 * np.pi * (hertz + beat) * t + .5))
    sound /= np.abs(sound).max() + 1e-9
    knock = noise(rng, .025, 250, 4500, -.3) * decay(.025, .0008, .015)
    sound[:len(knock)] += .25 * knock
    sound[:48] *= np.linspace(0, 1, 48)
    return edge(sound) * force


def edge(sound):
    """Lets the end of a sound go to nothing."""
    sound = np.asarray(sound, dtype=np.float32)
    count = max(16, len(sound) // 12)
    sound[-count:] *= np.linspace(1, 0, count, dtype=np.float32) ** 2
    return sound


# ---------------------------------------------------------------- the room, the scales, the mix

def room(count, seed, length=.75, fall=.55):
    """Echo of a dry, half open place: a few early returns from boards and stone, then a short dark tail."""
    rng = np.random.default_rng(seed)
    answer = np.zeros(count)
    tail = noise(rng, length, 140, 4000, -.35) * decay(length, .03, fall)
    answer[:len(tail)] += tail * .30
    for at, level in ((.0113, .5), (.0171, -.35), (.0237, .3), (.0317, .22), (.0439, -.17), (.0593, .12)):
        answer[int(RATE * at * rng.uniform(.93, 1.07))] += level * rng.uniform(.8, 1.2)
    spectrum = np.fft.rfft(answer)
    f = np.fft.rfftfreq(count, 1 / RATE)
    return spectrum / (1 + (f / 5000) ** 2) / np.sqrt(np.sum(answer ** 2))


def box(count, modes):
    """The hollow body of a string instrument: broad resonances added to the string itself."""
    f = np.maximum(np.fft.rfftfreq(count, 1 / RATE), 1.0)
    answer = np.full(len(f), 1.0, dtype=complex)
    for hertz, sharp, level in modes:
        answer += level / (1 + 1j * sharp * (f / hertz - hertz / f))
    return answer / (1 + (30 / f) ** 4)


LUTE = ((104, 5, .7), (213, 6, .22), (287, 8, .55), (415, 9, .5), (640, 7, .4), (980, 6, .25))
VIOL = ((92, 4, .7), (181, 5, .4), (262, 7, .6), (390, 7, .45), (575, 6, .35), (860, 5, .2))


@functools.lru_cache(maxsize=1)
def weighting(count):
    """The ear's weighting for loudness in broadcast (ITU-R BS.1770, 48 kHz), as a curve over frequency."""
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(count, 1 / RATE) / RATE)
    shelf = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z ** 2) / (1 - 1.69065929318241 * z + .73248077421585 * z ** 2)
    low = (1 - 2 * z + z ** 2) / (1 - 1.99004745483398 * z + .99007225036621 * z ** 2)
    return np.abs(shelf * low)


def loudness(sound):
    """Loudness in LUFS of a (2, n) sound, with the usual gates that leave silence out."""
    count = sound.shape[1]
    curve = weighting(count)
    power = sum(np.fft.irfft(np.fft.rfft(side) * curve, count) ** 2 for side in sound)
    total = np.concatenate(([0.0], np.cumsum(power)))
    size = min(int(.4 * RATE), count)
    starts = np.arange(0, count - size + 1, int(.1 * RATE))
    blocks = (total[starts + size] - total[starts]) / size
    blocks = blocks[blocks > 10 ** ((-70 + .691) / 10)]
    if not len(blocks):
        return -99.0
    loud = blocks[blocks > blocks.mean() * .1]
    return -.691 + 10 * np.log10(loud.mean())


class Score:
    """Holds one layer per instrument and writes strokes into it, round the end if it is a loop."""

    def __init__(self, length, seed, loop=True):
        self.count, self.loop = int(round(length * RATE)), loop
        self.size = self.count if loop else self.count + 2 * RATE
        self.layers = {}
        self.rng = np.random.default_rng(seed)
        self.strokes = []

    def put(self, layer, sound, at, level=1.0, side=0.0, loose=.004):
        """side: -1 left to 1 right. The far ear hears it a little later and softer."""
        if layer not in self.layers:
            self.layers[layer] = np.zeros((2, self.size), dtype=np.float32)
        at += float(np.clip(self.rng.normal(0, loose), -2 * loose, 2 * loose))
        if not self.loop:
            at = max(at, 0)
        level *= self.rng.uniform(.9, 1.1)
        self.strokes.append((layer, at))
        angle = (side + 1) * np.pi / 4
        late = int(abs(side) * 14)
        for ear, gain, wait in ((0, np.cos(angle), late if side > 0 else 0), (1, np.sin(angle), late if side < 0 else 0)):
            start, done = int(round(at * RATE)) + wait, 0
            if self.loop:
                start %= self.size
            while done < len(sound) and start < self.size:
                part = min(len(sound) - done, self.size - start)
                self.layers[layer][ear, start:start + part] += (level * gain * 1.414) * sound[done:done + part]
                done += part
                start = 0 if self.loop else self.size

    def mix(self, plan, dip=4.0):
        """plan: layer -> (loudness against the others in dB, share of the room, body, how near). Near is
        what a close ear gains above 450 Hz, in dB for each octave. Leaves a hollow of
        `dip` dB around 2.4 kHz, where the blows of the duel are heard."""
        f = np.maximum(np.fft.rfftfreq(self.size, 1 / RATE), 1.0)
        shape = 10 ** (-dip / 20 * np.exp(-(np.log2(f / 2450) / .85) ** 2)) / (1 + (28 / f) ** 6) / np.sqrt(1 + (f / 9000) ** 4)
        rooms = [room(self.size, 71 + ear) for ear in (0, 1)]
        apart = 1 / (1 + (260 / f) ** 4)         # low sound comes back the same in both ears
        rooms = [rooms[0], rooms[0] * (1 - apart) + rooms[1] * apart]
        total = np.zeros((2, self.size))
        for name, layer in self.layers.items():
            level, wet, body, near = plan[name]
            tone = shape * (1 + (np.minimum(f, 7000) / 450) ** 2) ** (near / 12.04)
            if body is not None:
                tone = tone * box(self.size, body)
            sides = np.stack([np.fft.irfft(np.fft.rfft(layer[ear]) * tone * (1 + wet * rooms[ear]), self.size) for ear in (0, 1)])
            total += sides * 10 ** ((level - loudness(sides)) / 20)
        self.layers = {}
        return total


def calm(gain, loop):
    """Turns a needed gain into one that moves smoothly and is never above it (4 ms ahead and behind)."""
    reach = int(.004 * RATE)
    if not loop:
        gain = np.concatenate((gain, np.ones(2 * reach + 2)))
    low, span = gain, 1
    while span < 2 * reach + 1:
        step = min(span, 2 * reach + 1 - span)
        low = np.minimum(low, np.roll(low, -step))
        span += step
    low = np.roll(low, reach)
    for _ in range(2):         # two running averages, together no wider than the reach
        width = reach // 2 * 2 + 1
        padded = np.cumsum(np.concatenate(([0.0], low[-(width // 2):], low, low[:width // 2])))
        low = (padded[width:] - padded[:-width]) / width
    return low[:len(gain)] if loop else low[:-(2 * reach + 2)]


def limit(sound, ceiling=CEILING, loop=True):
    need = np.minimum(1, ceiling / (np.abs(sound).max(axis=0) + 1e-9))
    return sound * calm(need, loop)


def level_to(sound, target, ceiling=CEILING, loop=True):
    for _ in range(3):
        sound = limit(sound * 10 ** ((target - loudness(sound)) / 20), ceiling, loop)
    return sound


def air(score, length, low=90, high=620):
    """The wind over the flats, far off. A noise made in one piece closes on itself."""
    for side in (-.8, .8):
        rng = score.rng
        t = seconds(length)
        breath = .6 + .25 * np.sin(2 * np.pi * (2 * t / length + rng.random())) + .15 * np.sin(2 * np.pi * (5 * t / length + rng.random()))
        score.put("air", (noise(rng, length, low, high, -.5) * breath).astype(np.float32), 0, 1, side, 0)


# ---------------------------------------------------------------- the pieces

def menu():
    length, pulse = 72.0, 1.2
    s = Score(length, 4101)
    rng = s.rng
    air(s, length)

    # Six breaths of twelve seconds. The bow changes under the figure, never with it, and lets one low note
    # go before the next: two of them close together would growl.
    for at, note, lasts, level in ((-2.0, "D2", 17, 1), (-1.0, "A2", 13, .45), (11.5, "D2", 15, .9), (13.0, "A2", 13, .5),
                                   (24.0, "D2", 11.8, 1), (25.5, "E3", 10, .16), (35.0, "C2", 12.8, 1), (36.0, "G2", 12.5, .5),
                                   (47.0, "Bb1", 13.3, 1), (48.0, "F2", 12, .6), (50.0, "D3", 9, .22), (59.0, "G2", 9, .45), (59.5, "D2", 12.5, .9)):
        s.put("bow", bow(rng, pitch(note), lasts, 4.0, 5.0, 750), at, level, {"A": .3, "E": -.35, "G": .3, "F": .3}.get(note[0], -.12), 0)

    # (pulse, note, force): one, two, three; answered from below; opened widest; called back.
    figure = ((1, "D3", .75),
              (11, "D3", .62), (12, "A3", .72),
              (21, "D3", .60), (22, "A3", .66), (23.5, "E4", .80),
              (31, "C3", .66), (32, "G3", .62), (33.5, "D4", .72), (34, "C4", .45),
              (40.5, "F3", .70), (41.5, "C4", .70), (42.5, "E4", .84), (43, "D4", .56), (45, "A3", .50),
              (50.5, "E4", .62), (51.5, "D4", .50), (52.5, "G3", .52), (54.5, "E3", .40))
    for at, note, force in figure:
        side = {"2": -.22, "3": -.12, "4": .16}[note[-1]]
        s.put("string", string(rng, pitch(note), force, 6.0 if note[-1] == "3" else 4.6, .9), at * pulse, 1, side, .028)
    for at, note, force in ((1, "D2", .5), (21, "D2", .4), (31, "C2", .5), (40.5, "Bb1", .5)):     # the thumb, just before
        s.put("string", string(rng, pitch(note), force, 6.0, .8), at * pulse - .05, .8, -.2, .012)

    for at, force, note in ((.95, .5, "D2"), (30.95, .45, "C2"), (31.7, .28, "C2"), (40.45, .55, "Bb1")):
        s.put("skin", big(rng, force, pitch(note), 1.5), at * pulse, 1, 0)
    for at, hertz, force in ((14.5, 392, .5), (25.5, 330, .5), (26, 392, .32), (36.5, 330, .45), (55.75, 392, .4), (56.25, 330, .3)):
        s.put("wood", wood(rng, hertz, force, .2), at * pulse, 1, .45, .02)
    for at, force in ((8.5, .35), (28.5, .3), (46.5, .42)):
        s.put("iron", iron(rng, 293.7 / 1.483, force, 4.0), at * pulse, 1, -.5, .03)

    sound = s.mix({"bow": (-6.5, .5, VIOL, 1.5), "string": (0, .5, LUTE, 4), "skin": (-9, .6, None, 4.5), "wood": (-13, .8, None, 3),
                   "iron": (-13, .7, None, 3), "air": (-19, 0, None, 0)}, 2.0)
    return level_to(sound, -20), s


HARMONY = ["D"] * 8 + ["Bb"] * 2 + ["C"] * 2 + ["G"] * 2 + ["A"] * 2


def duel_low():
    s = Score(BARS * BAR, 4202)
    rng = s.rng
    air(s, BARS * BAR, 90, 500)

    for bar, note, bars, level in ((0, "D2", 4, 1), (0, "A2", 4, .5), (4, "D2", 4, 1), (4, "C3", 4, .32), (6, "A2", 2, .4), (8, "Bb1", 2, 1), (8, "F2", 2, .6),
                                   (10, "C2", 2, 1), (10, "G2", 2, .42), (12, "G2", 2, .75), (12, "D3", 2, .35), (14, "A1", 2, 1), (14, "E3", 2, .3)):
        s.put("bow", bow(rng, pitch(note), bars * BAR + 1.0, 1.2, 1.4, 850), bar * BAR - .5, level, .3 if level < .7 else -.1, 0)

    # The pulse: the big drum on one and on four, as somebody circling shifts his weight. Around those
    # two, each bar says something else. (beat, force)
    pulse = [[(0, .9), (3, .6)], [(0, .8), (3, .55), (4.5, .3)], [(0, .85), (3, .6)], [(0, .75), (3, .5), (4, .35), (4.5, .45)],
             [(0, .95), (3, .6)], [(0, .8), (1.5, .28), (3, .6)], [(0, .85), (3, .55), (4.5, .3)], [(0, .75), (3, .6), (4, .45)],
             [(0, 1.0), (3, .5)], [(0, .75), (3, .65), (3.5, .3)], [(0, .9), (3, .5), (4.5, .35)], [(0, .75), (1.5, .3), (3, .6), (4.5, .4)],
             [(0, .95), (3, .65)], [(0, .8), (2.5, .3), (3, .6)], [(0, .9), (3, .6), (4, .4)], [(0, .7), (3, .4)]]
    for bar, strokes in enumerate(pulse):
        for beat, force in strokes:
            s.put("big", big(rng, force * rng.uniform(.93, 1.07), pitch("D2"), 1.05), bar * BAR + beat * BEAT, 1, rng.uniform(-.06, .06))

    # A smaller drum, far to the side, only answers. Its own bars are mostly silence.
    for bar, beat, force, rim in ((1, 2, .4, .5), (3, 2, .5, .3), (3, 2.5, .3, .6), (5, 4, .5, .5), (5, 4.5, .35, .7), (7, 1.5, .4, .4), (7, 2, .5, .4),
                                  (9, 2, .5, .5), (11, 2, .4, .6), (11, 2.25, .3, .7), (11, 2.5, .5, .3), (13, 4, .5, .4), (13, 4.5, .4, .6), (14, 2, .4, .5), (15, 1.5, .4, .4)):
        s.put("hand", skin(rng, pitch("D3"), force, rim, .34), bar * BAR + beat * BEAT, 1, .42)
    for bar, beat, hertz, force in ((2, 2, 392, .5), (4, 1.5, 330, .5), (4, 2, 392, .4), (6, 2, 392, .55), (7, 4.5, 330, .4), (8, 1.5, 392, .5), (10, 1, 330, .5),
                                    (10, 1.5, 330, .35), (10, 2.5, 392, .5), (12, 2, 392, .55), (13, 1.5, 330, .4), (14, 1.5, 392, .45), (15, 4, 330, .35)):
        s.put("wood", wood(rng, hertz, force, .17), bar * BAR + beat * BEAT, 1, -.45, .01)
    for bar, beat, force in ((0, 0, .4), (5, 1, .3), (8, 0, .5), (12, 3, .4)):
        s.put("iron", iron(rng, 293.7 / 1.483, force, 3.0), bar * BAR + beat * BEAT, 1, -.55, .01)

    # The figure again, low and short of breath: two notes, three, moved with the bass, and left open.
    for bar, beat, note, force in ((2, 0, "D3", .6), (2, 1.5, "A3", .7), (5, 0, "D3", .55), (5, 1.5, "A3", .6), (6, 0, "E4", .7), (6, 3, "C4", .42),
                                   (8, 0, "Bb2", .6), (9, 0, "F3", .6), (9, 1.5, "D4", .62), (10, 3, "G3", .42), (11, 0, "D4", .66), (11, 3, "C4", .45),
                                   (12, 0, "G2", .6), (13, 0, "D3", .5), (13, 3, "G3", .45), (14, 0, "A2", .6), (14, 1.5, "E3", .62), (14, 3, "D4", .45)):
        s.put("string", string(rng, pitch(note), force, 3.4, .85), bar * BAR + beat * BEAT, 1, .12, .012)

    sound = s.mix({"big": (-2, .45, None, 5.5), "bow": (-5, .4, VIOL, 1.5), "string": (-5, .4, LUTE, 4), "hand": (-8, .6, None, 5), "wood": (-12, .7, None, 3),
                   "iron": (-13, .6, None, 3), "air": (-21, 0, None, 0)}, 5.0)
    return level_to(sound, -20, 10 ** (-5 / 20)), s


def duel_high():
    s = Score(BARS * BAR, 4303)
    rng = s.rng
    half = BEAT / 2

    # Ten half beats to a bar, never leaned on the same way for long: 4 + 2 + 3 + 1, or 3 + 3 + 3 + 1 in the
    # bars where a stroke of Low falls there. The last half beat always pushes into the next bar.
    turn = [6 if bar in (2, 5, 6, 9, 14) else 8 for bar in range(BARS)]        # the second lean, in quarters of a beat

    # Two hands on two drums; a dot is a rest, a small letter a light stroke. L: the low drum, H: the high one.
    grids = {"a": "L.h.lhh.L.lhL.h.lhH.", "b": "L.hhl.h.L.hhL.l.hhHh", "c": "L.h.hhL.l.hhH..hl.Lh", "d": "L.hhlhL.h.lhL.hhl.Hh",
             "e": "L.......L.h.L.....H.", "f": "L.h.LhLhL.LhL.LhLhHH", "g": "L.h.lhh.L.h.L.....H."}
    for bar, name in enumerate("abcabdcbedafbacg"):
        for index, stroke in enumerate(grids[name]):
            if stroke == ".":
                continue
            low, hard = stroke in "Ll", stroke.isupper()
            force = (.85 if hard else .42) * rng.uniform(.86, 1.12) * (1.06 if index == 0 else 1) * (.91, .95, 1, 1.05)[bar % 4]
            rim = rng.uniform(.1, .3) if hard else rng.uniform(.45, .8)
            s.put("hand", skin(rng, pitch("A2" if low else "D3") * rng.uniform(.988, 1.012), force, rim, .42 if low else .3),
                  bar * BAR + index * half / 2, 1, -.35 if low else .35)
        # The big drum fills the gaps that the pulse of Low leaves, and only leans on its first beat.
        strokes = [(0, .4), (turn[bar], .9)]
        if bar not in (1, 3, 6, 10, 11):           # there Low has this one itself
            strokes.append((18, .72))
        if bar % 4 == 3:
            strokes.append((10, .5))
        for index, force in strokes:
            s.put("big", big(rng, force * rng.uniform(.92, 1.08), pitch("D2"), .6), bar * BAR + index * half / 2, 1, 0)

    # Iron: held short on the leans, let ring at the head of a phrase. Its two lowest partials are the notes
    # A and E, or G and D, when it rings; D and A, or C and G, when it is held.
    for bar in range(BARS):
        if bar % 4 == 0:
            s.put("iron", iron(rng, 220.0 if bar < 8 else 198.0, .8, 2.4), bar * BAR, 1, -.4)
        for index, force in {0: ((turn[bar], .55),), 1: ((turn[bar], .5), (18, .6)), 2: ((12, .6),), 3: ((turn[bar], .5), (12, .6), (18, .75))}[bar % 4]:
            s.put("iron", iron(rng, 264.1 if index == 18 else 296.7, force * rng.uniform(.9, 1.1), 1.8, .72), bar * BAR + index * half / 2, .8, .5)

    # The string figure, stopped with the side of the hand: the root insisted on, its neighbours tried in turn.
    steps = {"D": ("D3", "E3", "F3", "A3"), "Bb": ("Bb2", "C3", "D3", "F3"), "C": ("C3", "D3", "E3", "G3"), "G": ("G2", "A2", "Bb2", "D3"), "A": ("A2", "Bb2", "D3", "E3")}
    shapes = ((0, 0, 2, 0, 0, 1, 0, 0, 1, 3), (0, 0, 2, 0, 0, 1, 0, 2, None, 1), (0, 0, 2, 0, 0, 3, 0, 0, 2, 1), (0, None, 2, 0, 1, 2, 0, 3, 2, 1))
    for bar in range(BARS):
        notes = steps[HARMONY[bar]]
        for index, step in enumerate(shapes[(bar + bar // 8) % 4]):
            if step is None:
                continue
            leant = index in (0, turn[bar] // 2, 6, 9)
            force = (.8 if leant else .5) * rng.uniform(.88, 1.1)
            s.put("string", string(rng, pitch(notes[step]), force, 1.3 if leant else rng.uniform(.55, .8), .85), bar * BAR + index * half, 1, .1)
            if index == 0 or (index == 9 and bar % 2):
                s.put("string", string(rng, pitch(notes[step]) * 2, force * .7, 1.0, .8), bar * BAR + index * half + .012, .7, .25)

    # A bowed line that climbs one step with every phrase, trembling.
    for bar, note, bars in ((0, "A3", 4), (4, "C4", 4), (8, "D4", 2), (10, "E4", 2), (12, "F4", 2), (14, "G4", 2)):
        s.put("bow", bow(rng, pitch(note), bars * BAR + 1.2, 1.8, 1.2, 1300, 2, BEAT / 4), bar * BAR - .4, 1, -.3, 0)
        s.put("bow", bow(rng, pitch(note) / 2, bars * BAR + 1.2, 1.8, 1.2, 900, 2, BEAT / 4), bar * BAR - .4, .7, .3, 0)

    sound = s.mix({"hand": (0, .4, None, 5), "big": (-4.5, .35, None, 5.5), "string": (-3, .35, LUTE, 4), "iron": (-9, .5, None, 3), "bow": (-10, .5, VIOL, 1.5)}, 6.0)
    return level_to(sound, -18, 10 ** (-4 / 20)), s


def duel():
    """Both layers. High gives way for a moment wherever the two together would pass the ceiling."""
    low, low_score = duel_low()
    high, high_score = duel_high()
    for _ in range(2):
        spare = (CEILING - np.sign(high) * low) / (np.abs(high) + 1e-9)
        high = high * calm(np.clip(spare.min(axis=0), 0, 1), True)
    return {"MU_Duel_Low": (low, low_score), "MU_Duel_High": (high, high_score)}


def ending(name):
    """One, two or three notes, struck, and let go."""
    length, seed = {"MU_RoundWon": (2.8, 4401), "MU_RoundLost": (2.8, 4402), "MU_Victory": (7.6, 4403), "MU_Defeat": (7.6, 4404)}[name]
    s = Score(length, seed, loop=False)
    rng = s.rng
    if name == "MU_RoundWon":          # two quick steps up and a blow
        for at, note, force in ((.02, "D3", .6), (.21, "A3", .7), (.42, "D2", .7), (.42, "D3", .7), (.43, "E4", .85)):
            s.put("string", string(rng, pitch(note), force, 2.3), at, 1, .1, .004)
        for at, force in ((.02, .5), (.42, .95)):
            s.put("skin", big(rng, force, pitch("D2"), 1.0), at, 1, 0, .003)
        for at, force in ((.21, .4), (.315, .5)):
            s.put("hand", skin(rng, pitch("D3"), force, .5, .3), at, 1, .35, .003)
        s.put("iron", iron(rng, 220.0, .6, 2.1), .42, 1, -.4, .003)
        s.put("bow", bow(rng, pitch("D2"), 2.3, .4, 1.7, 900), .3, 1, -.1, 0)
        s.put("bow", bow(rng, pitch("A2"), 2.2, .4, 1.6, 900), .35, .6, .3, 0)
    elif name == "MU_RoundLost":       # the same steps down, stopped by the hand
        for at, note, force in ((.02, "E4", .6), (.30, "D4", .5), (.66, "G2", .7), (.68, "D3", .4)):
            s.put("string", string(rng, pitch(note), force, 1.1 if note[-1] == "4" else 2.2, .8), at, 1, .1, .004)
        s.put("skin", big(rng, .75, pitch("Bb1"), 1.2), .66, 1, 0, .003)
        s.put("wood", wood(rng, 330, .5, .2), 1.14, 1, -.4, .003)
        s.put("bow", bow(rng, pitch("G2"), 2.2, .5, 1.6, 650), .4, 1, 0, 0)
    elif name == "MU_Victory":         # point, line, triangle, and the whole of it let ring
        for at, note, force in ((.02, "D3", .7), (.77, "D3", .6), (1.145, "A3", .75), (1.90, "D3", .6), (2.275, "A3", .7), (2.65, "E4", .85),
                                (3.40, "D2", .75), (3.41, "D3", .7), (3.425, "A3", .7), (3.44, "D4", .85), (4.15, "E4", .4)):
            s.put("string", string(rng, pitch(note), force, 4.0), at, 1, {"2": -.2, "3": -.05, "4": .2}[note[-1]], .006)
        for at, force in ((.02, .7), (.77, .7), (1.145, .5), (1.90, .75), (2.275, .55), (2.65, .7), (3.02, .45), (3.40, 1.0)):
            s.put("skin", big(rng, force, pitch("D2"), 1.2), at, 1, 0, .004)
        for at, force in ((1.52, .35), (2.46, .4), (2.84, .45), (3.02, .55), (3.21, .6)):
            s.put("hand", skin(rng, pitch("D3"), force, .5, .32), at, 1, .35, .004)
        for at, force, fall in ((1.90, .35, 2.0), (3.40, .75, 3.8)):
            s.put("iron", iron(rng, 220.0, force, fall), at, 1, -.4, .004)
        for note, level, side in (("D2", 1, -.1), ("A2", .6, .3), ("D3", .4, -.3)):
            s.put("bow", bow(rng, pitch(note), 6.9, 3.2, 3.4, 950), .3, level, side, 0)
    else:                              # three notes called back one after another; the last does not come home
        for at, note, force in ((.02, "E4", .65), (.95, "D4", .55), (2.05, "G3", .55), (3.35, "Bb2", .6), (3.38, "F3", .4), (4.9, "A2", .42)):
            s.put("string", string(rng, pitch(note), force, 3.0 if note[-1] == "4" else 3.8, .8), at, 1, .1, .012)
        for at, force in ((.02, .5), (3.35, .75), (4.88, .35)):
            s.put("skin", big(rng, force, pitch("Bb1"), 1.5), at, 1, 0, .006)
        s.put("wood", wood(rng, 330, .4, .22), 2.6, 1, -.4, .006)
        s.put("bow", bow(rng, pitch("G2"), 3.9, 1.2, 1.6, 650), .1, .7, .1, 0)
        s.put("bow", bow(rng, pitch("Bb1"), 4.3, 1.2, 3.0, 650), 2.8, 1, -.1, 0)
    sound = s.mix({"string": (0, .5, LUTE, 4), "skin": (-1.5, .5, None, 4.5), "hand": (-6, .6, None, 5), "wood": (-10, .7, None, 3), "iron": (-9, .6, None, 3), "bow": (-7, .4, VIOL, 1.5)}, 3.0)
    sound = sound[:, :s.count]
    sound[:, :240] *= np.linspace(0, 1, 240)
    fade = int(RATE * min(1.2, length * .22))
    sound = sound * np.concatenate((np.ones(s.count - fade), np.cos(np.linspace(0, np.pi / 2, fade)) ** 2))
    return level_to(sound, -18 if name in ("MU_RoundWon", "MU_Victory") else -20, loop=False), s


def write(name, sound, score):
    rng = np.random.default_rng(9)
    grit = (rng.random(sound.shape) - rng.random(sound.shape)) / 32767       # hides the steps of 16 bits
    whole = np.clip(np.round((sound + grit) * 32767), -32767, 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(whole.T.tobytes())
    print("%-13s %6.2f s  peak %6.2f dB  average %6.1f dB  loudness %6.1f  strokes %4d" % (
        name, sound.shape[1] / RATE, 20 * np.log10(np.abs(sound).max()), 10 * np.log10(np.mean(sound ** 2)), loudness(sound), len(score.strokes)), flush=True)


def main():
    parser = argparse.ArgumentParser(description="Compute the game's music.")
    parser.add_argument("--only", help="names, separated by commas; MU_Duel makes both layers of the duel")
    args = parser.parse_args()
    wanted = args.only.split(",") if args.only else None
    os.makedirs(OUT, exist_ok=True)
    if not wanted or "MU_Menu" in wanted:
        write("MU_Menu", *menu())
    if not wanted or any(name.startswith("MU_Duel") for name in wanted):
        for name, (sound, score) in duel().items():
            write(name, sound, score)
    for name in ("MU_RoundWon", "MU_RoundLost", "MU_Victory", "MU_Defeat"):
        if not wanted or name in wanted:
            write(name, *ending(name))


if __name__ == "__main__":
    main()
