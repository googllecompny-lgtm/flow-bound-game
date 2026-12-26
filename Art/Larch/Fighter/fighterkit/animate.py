"""Turns keyed poses into sampled motion: smooth curves without overshoot, overlap between body parts, loops.

A clip is a list of keys (time in seconds, pose). Every channel has its own curve; groups of
channels are shifted in time against each other, so that hips lead, the chest follows and the
arms, wrists and fingers drag behind. The first and the last key of a clip that does not loop
are never shifted, so a clip starts and ends exactly on its poses.
"""

import math

import numpy as np

from .control import CENTRE, CHANNELS, DEFAULTS

FPS = 30


def groups():
    table = {}
    for name in CHANNELS:
        if name in CENTRE:
            table[name] = {"p": "hips", "c": "chest", "h": "head"}[name[0]]
        else:
            c = name[1:]
            if c in ("ff", "fr", "fu", "fy", "fp", "fo", "tp", "kn"):
                table[name] = "legs"
            elif c in ("tw", "fl", "dv"):
                table[name] = "wrist"
            elif c in ("cu", "sp", "th"):
                table[name] = "fingers"
            else:
                table[name] = "arms"
    return table


GROUP = groups()

# Time shifts in seconds. "blow": the arm lands on the key time, the body leads it. "drag": everything trails the hips.
BLOW = {"hips": -0.040, "legs": -0.030, "chest": -0.020, "head": -0.015, "arms": 0.0, "wrist": 0.008, "fingers": 0.012}
DRAG = {"hips": 0.0, "legs": 0.0, "chest": 0.020, "head": 0.045, "arms": 0.045, "wrist": 0.075, "fingers": 0.085}
NONE = {}


class Clip:
    def __init__(self, name, length, loop=False, key=None, keys=None, shift=NONE, layer=None, about="", contacts=None,
                 through=()):
        self.name = name
        self.length = length                    # what the contract asks for, seconds
        self.loop = loop
        self.key = key                          # moment of effect, seconds
        self.frames = int(math.floor(length * FPS + 0.5 + 1e-9))        # whole frames; halves are rounded up
        self.keys = keys or []
        self.shift = shift
        self.layer = layer                      # function(time, channels, clip) -> None, changes channels in place
        self.about = about
        self.contacts = contacts or []          # [(side, start frame, end frame)] feet that must not slide
        self.through = set(through)
        self._curves = None

    @property
    def duration(self):
        return self.frames / FPS

    def times(self):
        return [f / FPS for f in range(self.frames + 1)]

    def _build(self):
        self._curves = {}
        if not self.keys:
            return
        keys = sorted(self.keys, key=lambda item: item[0])
        length = self.duration
        for name in CHANNELS:
            shift = self.shift.get(GROUP[name], 0.0)
            points = []
            for index, (time, pose) in enumerate(keys):
                move = shift
                if not self.loop:
                    room = min(time - keys[0][0], keys[-1][0] - time)
                    move = shift * min(1.0, max(0.0, room) / 0.08)
                points.append((time + move, pose[name]))
            for i in range(1, len(points)):       # shifts never change the order
                if points[i][0] <= points[i - 1][0] + 1e-4:
                    points[i] = (points[i - 1][0] + 1e-3, points[i][1])
            self._curves[name] = Curve(points, length if self.loop else None)

    def channels(self, time):
        if self._curves is None:
            self._build()
        values = {name: curve(time) for name, curve in self._curves.items()} if self.keys else dict(DEFAULTS)
        if self.layer:
            self.layer(time, values, self)
        return values


class Curve:
    """Monotone cubic through the points: flat at turning points, no overshoot; periodic when a period is given."""

    def __init__(self, points, period=None):
        t = np.array([p[0] for p in points], dtype=float)
        v = np.array([p[1] for p in points], dtype=float)
        if period is not None:
            t0 = t % period
            order = np.argsort(t0, kind="stable")
            t, v = t0[order], v[order]
            keep = np.concatenate([[True], np.diff(t) > 1e-6])
            t, v = t[keep], v[keep]
            t = np.concatenate([t - period, t, t + period])
            v = np.concatenate([v, v, v])
        self.period = period
        self.t, self.v = t, v
        n = len(t)
        self.m = np.zeros(n)
        if n > 1:
            h = np.diff(t)
            d = np.diff(v) / h
            for i in range(1, n - 1):
                if d[i - 1] * d[i] > 0:
                    w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                    self.m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def __call__(self, time):
        t, v, m = self.t, self.v, self.m
        if self.period is not None:
            time = time % self.period
        if time <= t[0]:
            return float(v[0])
        if time >= t[-1]:
            return float(v[-1])
        i = int(np.searchsorted(t, time, side="right")) - 1
        h = t[i + 1] - t[i]
        s = (time - t[i]) / h
        s2, s3 = s * s, s * s * s
        return float((2 * s3 - 3 * s2 + 1) * v[i] + (s3 - 2 * s2 + s) * h * m[i] + (-2 * s3 + 3 * s2) * v[i + 1]
                     + (s3 - s2) * h * m[i + 1])


def pose(base=None, **changes):
    out = dict(DEFAULTS if base is None else base)
    for name, value in changes.items():
        if name not in DEFAULTS:
            raise KeyError("unknown control " + name)
        out[name] = float(value)
    return out


def mix(a, b, share, only=None):
    out = dict(a)
    for name in a:
        if only is None or GROUP[name] in only:
            out[name] = a[name] * (1 - share) + b[name] * share
    return out


def mirror(source):
    """The same pose with left and right exchanged."""
    out = dict(source)
    for name in CHANNELS:
        if name in CENTRE:
            if name in ("pr", "pyaw", "proll", "cyaw", "croll", "hyaw", "hroll"):
                out[name] = -source[name]
        else:
            other = ("r" if name[0] == "l" else "l") + name[1:]
            sign = -1.0 if name[1:] in ("fr", "fy", "fo") else 1.0
            out[name] = sign * source[other]
    return out
