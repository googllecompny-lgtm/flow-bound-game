"""Mesh toolkit: noise in space, simple solids with worn edges, ropes, chains, cloth, and FBX export.

Shapes are plain numpy arrays in Blender space: metres, z up, right-handed. Unreal's x is the same,
Unreal's y is -y. Only the last part of this file needs Blender (bpy).
"""

from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

F = np.float32
TAU = 2 * math.pi


def rng(*seed):
    return np.random.default_rng([int(s) for s in seed])


def norm(a):
    a = np.asarray(a, dtype=np.float64)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ noise in space

_perm = np.random.default_rng(1).permutation(256)
_perm = np.concatenate([_perm, _perm]).astype(np.int32)
_grads = norm(np.random.default_rng(2).standard_normal((256, 3))).astype(F)
_cellpts = np.random.default_rng(3).random((256, 3)).astype(F)


def _hash(i, j, k, seed):
    return _perm[(_perm[(_perm[(i + seed * 17) & 255] + j + seed * 31) & 255] + k + seed * 7) & 255]


_pool = ThreadPoolExecutor(2)


def _chunks(fn, p, *extra, size=16384):
    """Small blocks stay in the processor cache, which makes this several times faster; two threads share them."""
    p = np.asarray(p, F).reshape(-1, 3)
    parts = list(_pool.map(lambda i: fn(p[i:i + size], *extra), range(0, max(len(p), 1), size)))
    if isinstance(parts[0], tuple):
        return tuple(np.concatenate(x) for x in zip(*parts))
    return np.concatenate(parts)


def _noise(p, seed):
    f = np.floor(p)
    d = p - f
    i, j, k = (f[:, a].astype(np.int32) for a in range(3))
    w = d * d * d * (d * (d * 6 - 15) + 10)
    out = 0
    for a in (0, 1):
        wa = w[:, 0] if a else 1 - w[:, 0]
        for b in (0, 1):
            wb = w[:, 1] if b else 1 - w[:, 1]
            for c in (0, 1):
                wc = w[:, 2] if c else 1 - w[:, 2]
                g = _grads[_hash(i + a, j + b, k + c, seed)]
                out = out + wa * wb * wc * (g[:, 0] * (d[:, 0] - a) + g[:, 1] * (d[:, 1] - b) + g[:, 2] * (d[:, 2] - c))
    return out * F(1.75)


def noise(p, freq=1.0, seed=0):
    """Smooth noise, about -1..1. freq: bumps per metre (a number, or one per axis)."""
    return _chunks(_noise, np.asarray(p) * np.asarray(freq), seed)


def fbm(p, freq=1.0, seed=0, octaves=4, gain=0.5):
    total, amp = 0, 1.0
    for o in range(octaves):
        total = total + noise(p, np.asarray(freq) * 2.0 ** o, seed + o * 13) * amp
        amp *= gain
    return total


def noise3(p, freq=1.0, seed=0, octaves=1):
    """Three noises at once, for pushing points about."""
    return np.stack([fbm(p, freq, seed + 101 * a, octaves) for a in range(3)], -1)


def _cells(p, seed):
    f = np.floor(p).astype(np.int32)
    d = p - f
    n = len(p)
    best = np.full(n, 9e9, F)
    vec = np.zeros((n, 3), F)
    cell = np.zeros(n, np.int32)
    off = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
    allv = []
    allh = []
    for a, b, c in off:
        h = _hash(f[:, 0] + a, f[:, 1] + b, f[:, 2] + c, seed)
        v = _cellpts[h] + np.array([a, b, c], F) - d
        q = (v * v).sum(-1)
        allv.append(v)
        allh.append(h)
        m = q < best
        best[m] = q[m]
        vec[m] = v[m]
        cell[m] = h[m]
    edge = np.full(n, 9e9, F)
    for v, h in zip(allv, allh):
        e = v - vec
        el = np.sqrt((e * e).sum(-1))
        q = ((v + vec) * e).sum(-1) * F(0.5) / np.maximum(el, 1e-6)
        q[el < 1e-5] = 9e9
        np.minimum(edge, q, out=edge)
    return np.sqrt(best), edge, cell, -vec


def cells(p, freq=1.0, seed=0):
    """Voronoi cells in space: distance to the own point, to the nearest wall (both in metres for a single freq),
    a number 0..255 per cell, and the vector from the cell's point."""
    f1, e, c, v = _chunks(_cells, np.asarray(p) * freq, seed)
    return f1 / freq, e / freq, c, v / freq


def rand01(ids, seed=0):
    return np.random.default_rng(1000 + seed).random(256)[np.asarray(ids) & 255]


# ------------------------------------------------------------------ collecting faces

class Geo:
    """Points, faces (three or four corners), UVs per corner and a material per face."""

    def __init__(self):
        self.v, self.f, self.uv, self.m, self.sharp, self.base = [], [], [], [], [], []
        self.count = 0
        self.hulls = []

    def add(self, verts, faces, uv, mat, sharp=40.0):
        """uv: one per point, or one per face corner. sharp: edges bent more than this stay crisp."""
        verts = np.asarray(verts, np.float64).reshape(-1, 3)
        faces = np.asarray(faces, np.int64)
        uv = np.asarray(uv, np.float64)
        if uv.ndim == 2:
            uv = uv[faces]
        self.v.append(verts)
        self.f.append(faces + self.count)
        self.uv.append(uv)
        self.m.append((mat, len(faces)))
        self.sharp.append(sharp)
        self.base.append(self.count)
        self.count += len(verts)
        return self

    def merge(self, other, matrix=None, offset=None):
        shift = self.count
        for v, f, uv, m, s, base in zip(other.v, other.f, other.uv, other.m, other.sharp, other.base):
            v = v if matrix is None else v @ np.asarray(matrix).T
            v = v if offset is None else v + np.asarray(offset)
            self.v.append(v)
            self.f.append(f + shift)
            self.uv.append(uv)
            self.m.append(m)
            self.sharp.append(s)
            self.base.append(base + shift)
            self.count += len(v)
        return self

    def share(self, faces, uv, mat, sharp=40.0):
        """More faces on points that are already there. faces: numbers in this Geo; uv: one per face corner."""
        self.v.append(np.zeros((0, 3)))
        self.f.append(np.asarray(faces, np.int64))
        self.uv.append(np.asarray(uv, np.float64))
        self.m.append((mat, len(faces)))
        self.sharp.append(sharp)
        self.base.append(0)
        return self

    def points(self):
        return np.concatenate(self.v)

    def triangles(self):
        return sum(len(f) * (f.shape[1] - 2) for f in self.f)

    def hull_box(self, lo, hi):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        self.hulls.append(np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float))

    def hull_points(self, pts):
        self.hulls.append(np.asarray(pts, float))


def frame(axis, up=(0, 0, 1)):
    """Three unit columns: side, second side, axis."""
    a = norm(axis)
    up = np.asarray(up, float)
    if abs(a @ norm(up)) > 0.98:
        up = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    s = norm(np.cross(up, a))
    return np.stack([s, np.cross(a, s), a], -1)


def rot(axis, degrees):
    a = norm(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def grid_faces(rows, cols, wrap=False, flip=False, base=0):
    """Quads between a grid of points, row by row. wrap: the last column joins the first."""
    c = cols if wrap else cols - 1
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(c), indexing="ij")
    a = i * cols + j
    b = i * cols + (j + 1) % cols
    q = np.stack([a, b, b + cols, a + cols], -1).reshape(-1, 4)
    return (q[:, ::-1] if flip else q) + base


def spaced(length, bevel, step):
    """Positions along an edge: close together in the bevel, then even."""
    b = min(bevel, length * 0.45)
    inner = max(2, int(round((length - 2 * b) / step)) + 1)
    core = np.linspace(-length / 2 + b, length / 2 - b, inner)
    t = np.array([0.0, 0.3, 0.62])
    lead = -length / 2 + b * t
    return np.concatenate([lead, core, -lead[::-1]])


def solid_box(size, bevel, step):
    """A box of small quads with round edges, centred on zero. Returns points, faces, the face side of each quad
    (0..5: +x -x +y -y +z -z) and the flat position of each corner on that side (for UVs)."""
    xs, ys, zs = (spaced(size[a], bevel, step if np.isscalar(step) else step[a]) for a in range(3))
    axes = [xs, ys, zs]
    vs, fs, sides, flat = [], [], [], []
    base = 0
    for s in range(6):
        a = s // 2
        sign = 1 if s % 2 == 0 else -1
        u, w = [(1, 2), (2, 0), (0, 1)][a]
        g, h = np.meshgrid(axes[u], axes[w], indexing="ij")
        p = np.zeros(g.shape + (3,))
        p[..., u], p[..., w], p[..., a] = g, h, sign * size[a] / 2
        f = grid_faces(len(axes[u]), len(axes[w]), flip=sign > 0)
        p = p.reshape(-1, 3)
        fs.append(f + base)
        vs.append(p)
        flat.append(p[f])
        sides.append(np.full(len(f), s))
        base += len(p)
    v = np.concatenate(vs)
    f = np.concatenate(fs)
    flat = np.concatenate(flat)
    sides = np.concatenate(sides)
    key = np.round(v * 1e6).astype(np.int64)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v = v[first]
    f = back.reshape(-1)[f]
    half = np.asarray(size) / 2
    b = np.minimum(bevel, half * 0.9)
    q = np.clip(v, -(half - b), half - b)
    d = v - q
    ln = np.linalg.norm(d / b, axis=1, keepdims=True)
    v = q + np.where(ln > 0, d / np.maximum(ln, 1e-9), 0)
    return v, f, sides, flat


def box_uv(flat, sides, along=None, offset=(0.0, 0.0)):
    """UVs in metres. along: the axis (0, 1, 2) that shall run up the picture; None picks z, or y on flat tops."""
    out = np.zeros(flat.shape[:2] + (2,))
    for s in range(6):
        a = s // 2
        rest = [k for k in range(3) if k != a]
        up = along if along in rest else (2 if a != 2 else 1)
        side = [k for k in rest if k != up][0]
        m = sides == s
        out[m, :, 0] = flat[m][:, :, side] + 0.37 * s
        out[m, :, 1] = flat[m][:, :, up]
    out += np.asarray(offset)
    return out


# ------------------------------------------------------------------ timber

def beam(geo, p0, p1, wide, high, seed, mat="MI_Wood", up=(0, 0, 1), step=0.045, bevel=0.007, wear=1.0, bow=0.006, ends=None):
    """A sawn timber from p0 to p1: a little bent and twisted, corners rubbed away, ends split."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    length = float(np.linalg.norm(p1 - p0))
    bevel = min(bevel, wide * 0.3, high * 0.3)
    v, f, sides, flat = solid_box((wide, high, length), bevel, (min(step, wide / 3), min(step, high / 3), step))
    r = rng(seed, 41)
    off = r.random(2) * 7
    uv = box_uv(flat, sides, along=2, offset=off)
    uv[..., 1] *= 0.5                                   # the wood picture is twice as long as wide
    end = np.isin(sides, (4, 5))
    uv[end] = uv[end] * [0.15, 1.0]                      # end grain: the lines run close together
    t = v[:, 2] / length + 0.5
    q = v + r.random(3) * 50
    # Worn edges: near a corner of the section the wood is pushed in by a different amount all along.
    ex = 1 - np.clip((wide / 2 - np.abs(v[:, 0])) / 0.022, 0, 1)
    ey = 1 - np.clip((high / 2 - np.abs(v[:, 1])) / 0.022, 0, 1)
    ez = 1 - np.clip((length / 2 - np.abs(v[:, 2])) / 0.03, 0, 1)
    corner = np.maximum(np.maximum(ex * ey, ex * ez), ey * ez)
    chip = smooth(0.15, 0.75, fbm(q, (9, 9, 5), seed, 3)) * 0.013 + 0.0022 + 0.002 * noise(q, 24, seed + 3)
    bite = corner * np.maximum(chip, 0) * wear * min(1.0, min(wide, high) / 0.05)      # thin boards lose less
    v[:, 0] -= np.sign(v[:, 0]) * np.minimum(bite, 0.16 * wide)
    v[:, 1] -= np.sign(v[:, 1]) * np.minimum(bite, 0.16 * high)
    v[:, 2] -= np.sign(v[:, 2]) * ez * (0.004 + 0.009 * np.abs(fbm(q, (30, 30, 1), seed + 5, 2))) * wear
    v[:, :2] += noise3(q, (5, 5, 2.0), seed + 7, 2)[:, :2] * 0.0022
    # Bow and twist of the whole piece.
    b = (r.random(2) - 0.5) * 2 * bow * length
    v[:, 0] += b[0] * (1 - (2 * t - 1) ** 2)
    v[:, 1] += b[1] * (1 - (2 * t - 1) ** 2)
    a = (r.random() - 0.5) * 0.05 * min(length, 2.5) * (t - 0.5)
    v[:, 0], v[:, 1] = v[:, 0] * np.cos(a) - v[:, 1] * np.sin(a), v[:, 0] * np.sin(a) + v[:, 1] * np.cos(a)
    m = frame(p1 - p0, up)
    geo.add(v @ m.T + (p0 + p1) / 2, f, uv, mat, 48)
    return geo


def tube(geo, path, radius, sides, mat, uv_scale=(1.0, 1.0), caps=True, up=(0, 0, 1), closed=False, shape=None, uv_off=(0, 0), sharp=60.0, v_along=None):
    """A round bar along a path. radius: a number, one per path point, or a function of (angle, distance) for a fluted one.
    U goes once round (times uv_scale[0]), V is the length in metres times uv_scale[1]."""
    path = np.asarray(path, float)
    n = len(path)
    if closed:
        tang = norm(np.roll(path, -1, 0) - np.roll(path, 1, 0))
    else:
        tang = norm(np.gradient(path, axis=0))
    # Carry the side vector along without twisting.
    side = np.zeros((n, 3))
    s = frame(tang[0], up)[:, 0]
    for i in range(n):
        s = s - tang[i] * (s @ tang[i])
        s = s / max(np.linalg.norm(s), 1e-9)
        side[i] = s
    if closed:
        end = side[-1] - tang[0] * (side[-1] @ tang[0])
        ang = math.atan2(np.cross(end, side[0]) @ tang[0], end @ side[0])
        for i in range(n):
            side[i] = rot(tang[i], math.degrees(ang) * i / n) @ side[i]
    other = np.cross(tang, side)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    dist = np.concatenate([[0], np.cumsum(seg)])
    ang = np.arange(sides + 1) / sides * TAU
    if callable(radius):
        rr = radius(ang[None, :], dist[:, None])
    else:
        rr = np.broadcast_to(np.asarray(radius, float).reshape(-1, 1), (n, sides + 1))
    cx, cy = np.cos(ang), np.sin(ang)
    if shape is not None:
        cx, cy = cx * shape[0], cy * shape[1]
    p = path[:, None] + rr[..., None] * (side[:, None] * cx[None, :, None] + other[:, None] * cy[None, :, None])
    uu = np.broadcast_to(ang[None, :] / TAU * uv_scale[0], (n, sides + 1)) + uv_off[0]
    vv = np.broadcast_to((dist if v_along is None else v_along)[:, None] * uv_scale[1], (n, sides + 1)) + uv_off[1]
    pts = p[:, :sides].reshape(-1, 3)
    rows = n if not closed else n + 1
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(sides), indexing="ij")
    i, j = i.ravel(), j.ravel()
    i2 = (i + 1) % n
    f = np.stack([i * sides + j, i * sides + (j + 1) % sides, i2 * sides + (j + 1) % sides, i2 * sides + j], -1)
    if closed:
        total = dist[-1] + np.linalg.norm(path[0] - path[-1])
        vv = np.concatenate([vv, np.full((1, sides + 1), total * uv_scale[1] + uv_off[1])])
        uu = np.concatenate([uu, uu[:1]])
    c = np.stack([np.stack([uu[i, j], vv[i, j]], -1), np.stack([uu[i, j + 1], vv[i, j + 1]], -1),
                  np.stack([uu[i + 1, j + 1], vv[i + 1, j + 1]], -1), np.stack([uu[i + 1, j], vv[i + 1, j]], -1)], 1)
    geo.add(pts, f, c, mat, sharp)
    if caps and not closed:
        for at, flip in ((0, True), (n - 1, False)):
            ring = p[at, :sides]
            mid = ring.mean(0)
            q = np.vstack([ring, mid])
            k = np.arange(sides)
            t = np.stack([k, (k + 1) % sides, np.full(sides, sides)], -1)
            if flip:
                t = t[:, ::-1]
            loc = np.stack([(q - mid) @ side[at], (q - mid) @ other[at]], -1)
            geo.add(q, t, loc * [uv_scale[0] / max(TAU * float(rr[at].mean()), 1e-6) * 1.0, uv_scale[1]] + uv_off, mat, sharp)
    return geo


def pole(geo, p0, p1, r0, r1, seed, mat="MI_Wood", sides=18, step=0.05, wobble=1.0, knots=5, bow=0.012):
    """A round trunk with the bark off: tapering, not quite straight, with the stumps of cut branches."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    length = np.linalg.norm(p1 - p0)
    n = max(6, int(length / step))
    t = np.linspace(0, 1, n)
    m = frame(p1 - p0)
    r = rng(seed, 42)
    ph = r.random(4) * 6
    side = bow * length * (np.sin(t * math.pi) * (r.random() - 0.3) + 0.35 * np.sin(t * 5 + ph[0]))[:, None] * m[:, 0]
    side = side + bow * length * (0.5 * np.sin(t * math.pi * 1.4 + ph[1]) - 0.5 * math.sin(ph[1]))[:, None] * m[:, 1]
    path = p0 + (p1 - p0) * t[:, None] + side * np.sin(t * math.pi)[:, None] ** 0.3
    kn = [(r.random() * 0.9 * length + 0.05 * length, r.random() * TAU, r.uniform(0.012, 0.024)) for _ in range(knots)]

    def radius(ang, dist):
        base = r0 + (r1 - r0) * dist / length
        a = np.broadcast_to(ang, (n, sides + 1))
        d = np.broadcast_to(dist, (n, sides + 1))
        q = np.stack([np.cos(a) * 0.35, np.sin(a) * 0.35, d], -1).reshape(-1, 3) + ph[0]
        k = base * (1 + wobble * 0.07 * fbm(q, (3, 3, 1.4), seed, 3).reshape(a.shape))
        for y, b, s in kn:
            da = np.abs((a - b + math.pi) % TAU - math.pi) * base
            k = k + 0.55 * s * np.exp(-((da ** 2 + (d - y) ** 2) / (s * 1.2) ** 2))
        lip = 1 - 0.12 * (smooth(0.012, 0, d) + smooth(length - 0.012, length, d))
        return k * lip
    around = TAU * (r0 + r1) / 2
    tube(geo, path, radius, sides, mat, (around, 0.5), uv_off=tuple(r.random(2) * 5), sharp=55)
    return path


# ------------------------------------------------------------------ rope and chain

def rope(geo, path, r, mat="MI_Rope", sides=18, per_turn=16, ends=True, closed=False, frayed=True):
    """A real three-strand rope: the strands are modelled and the picture is laid on them turn by turn."""
    path = resample(path, TAU * r * 1.15 / per_turn, closed)
    lay = TAU * r * 1.15

    def radius(ang, dist):
        p = (ang / TAU + dist / lay) * 3
        c = 2 * (p - np.floor(p)) - 1
        return r * (0.80 + 0.24 * np.sqrt(np.clip(1 - c * c, 0, 1)))
    tube(geo, path, radius, sides, mat, (1.0, -1.0 / lay), caps=ends, closed=closed, sharp=80)
    return path


def resample(path, step, closed=False):
    """Even steps along a path, smoothed between the given points (Catmull-Rom)."""
    p = np.asarray(path, float)
    if closed:
        q = np.vstack([p[-1], p, p[0], p[1]])
    else:
        q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        k = max(2, int(np.linalg.norm(c - b) / step * 1.3) + 1)
        t = np.linspace(0, 1, k, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.vstack(out + ([] if closed else [q[-2]]))
    seg = np.linalg.norm(np.diff(np.vstack([out, out[:1]]) if closed else out, axis=0), axis=1)
    dist = np.concatenate([[0], np.cumsum(seg)])
    n = max(4, int(round(dist[-1] / step)))
    want = np.linspace(0, dist[-1], n, endpoint=not closed)
    src = np.vstack([out, out[:1]]) if closed else out
    return np.stack([np.interp(want, dist, src[:, a]) for a in range(3)], -1)


def lashing(geo, at, axis_a, axis_b, ra, rb, seed, r=0.0085, turns=4):
    """Rope wound round the crossing of two bars, first over one diagonal, then over the other, with a loose end."""
    a, b = norm(axis_a), norm(axis_b)
    out = norm(np.cross(a, b))
    g = rng(seed, 43)
    pts = []
    for diag in (1, -1):
        for k in range(turns):
            shift = (k - (turns - 1) / 2) * r * 2.15
            across = norm(a * diag + b)
            along = norm(a - b * diag)
            wide = 1.08 * max(ra, rb) * 1.42
            deep = ra + rb
            for th in np.linspace(0, TAU, 14, endpoint=False) + (0 if diag > 0 else 0.3):
                c, s = math.cos(th), math.sin(th)
                e = 0.62                                    # a squarish loop
                x = wide * math.copysign(abs(c) ** e, c)
                y = (deep * 1.02 + r) * math.copysign(abs(s) ** e, s)
                pts.append(np.asarray(at) + across * x + out * y + along * (shift + r * 2.15 * th / TAU) + (g.random(3) - 0.5) * r * 0.5)
    tail = pts[-1]
    down = np.array([0, 0, -1.0])
    for k in range(1, 5):
        pts.append(tail + out * (0.016 * k) + down * (0.03 * k * k * 0.55) + (g.random(3) - 0.5) * 0.012)
    rope(geo, pts, r, sides=12, per_turn=10)
    return geo


def wrap(geo, at, axis, radius, seed, r=0.0085, turns=5, oval=(1.0, 1.0)):
    """Rope wound round a single bar."""
    m = frame(axis)
    g = rng(seed, 44)
    th = np.linspace(0, TAU * turns, turns * 14)
    x = np.cos(th) * (radius * oval[0] + r) + 0.0
    y = np.sin(th) * (radius * oval[1] + r)
    z = (th / TAU - turns / 2) * r * 2.12
    p = np.stack([x, y, z], -1) + (g.random((len(th), 3)) - 0.5) * r * 0.3
    rope(geo, p @ m.T + np.asarray(at), r, sides=12, per_turn=10)


def chain(geo, p0, p1, link=0.075, bar=0.0085, mat="MI_Iron", seed=0, sag=0.0):
    """Forged links, each turned a quarter against the last."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    length = np.linalg.norm(p1 - p0)
    pitch = link - 2 * bar * 1.15
    n = max(1, int(round(length / pitch)))
    g = rng(seed, 45)
    m = frame(p1 - p0)
    t = np.linspace(0, TAU, 20, endpoint=False)
    half, wide = link / 2, link * 0.36
    c, s = np.cos(t), np.sin(t)
    ring = np.stack([wide * np.sign(c) * np.abs(c) ** 0.8 - bar * np.sign(c) * 0.4, np.zeros(20), half * np.sign(s) * np.abs(s) ** 0.75], -1)
    for k in range(n):
        q = ring.copy()
        a = math.radians(90 * (k % 2) + (g.random() - 0.5) * 24)
        rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        at = p0 + (p1 - p0) * ((k + 0.5) / n) + np.array([0, 0, -sag * 4 * (k + .5) / n * (1 - (k + .5) / n)])
        tube(geo, (q @ rz.T) @ m.T + at, bar, 8, mat, (0.06, 1.0), closed=True, uv_off=tuple(g.random(2)))
    return geo


# ------------------------------------------------------------------ cloth

def hang_cloth(rows, cols, start, pins, steps=260, gravity=-9.8, wind=(0, 0, 0), seed=0, collide=None, stiff=1.0, slack=1.0, drag=0.0):
    """Lets a sheet of cloth settle. start: rows x cols x 3 points as sewn; pins: {(row, column): position}.
    Position-based, all springs of one kind solved together. Returns the points at rest."""
    p = np.array(start, float)
    old = p.copy()
    r = rng(seed, 46)
    p += (r.random(p.shape) - 0.5) * 0.002
    rest = {}
    links = [((0, 1), 1.0), ((1, 0), 1.0), ((1, 1), 0.55), ((1, -1), 0.55), ((0, 2), 0.22 * stiff), ((2, 0), 0.22 * stiff)]

    def ends(d):
        a = [slice(None), slice(None)]
        b = [slice(None), slice(None)]
        for ax in (0, 1):
            if d[ax] > 0:
                a[ax], b[ax] = slice(0, -d[ax]), slice(d[ax], None)
            elif d[ax] < 0:
                a[ax], b[ax] = slice(-d[ax], None), slice(0, d[ax])
        return tuple(a), tuple(b)
    for d, _ in links:
        a, b = ends(d)
        rest[d] = np.linalg.norm(np.asarray(start)[b] - np.asarray(start)[a], axis=-1, keepdims=True) * slack
    keys = list(pins)
    pi = np.array([k[0] for k in keys])
    pj = np.array([k[1] for k in keys])
    target = np.array([pins[k] for k in keys], float)
    begin = p[pi, pj].copy()
    dt = 1 / 60
    wind = np.asarray(wind, float)
    for s in range(steps):
        vel = (p - old) * 0.985
        old = p.copy()
        gust = wind * (1 + 0.35 * math.sin(s * 0.21) + 0.2 * math.sin(s * 0.53 + 1))
        tilt = np.zeros_like(p)
        du = np.gradient(p, axis=1)
        dv = np.gradient(p, axis=0)
        nrm = norm(np.cross(du, dv))
        push = (nrm @ gust)[..., None] * nrm * (1 - drag) + gust * drag
        p = p + vel + (np.array([0, 0, gravity]) + push + tilt) * dt * dt
        k = min(1.0, s / 40)
        for _ in range(14):
            for d, w in links:
                a, b = ends(d)
                e = p[b] - p[a]
                ln = np.linalg.norm(e, axis=-1, keepdims=True)
                corr = e * (0.5 * w * 0.45 * (1 - rest[d] / np.maximum(ln, 1e-9)))
                p[a] += corr
                p[b] -= corr
            p[pi, pj] = begin + (target - begin) * k
        if collide is not None:
            p = collide(p)
    return p


def refine(p, times=1):
    """Twice as many points each way, on a smooth surface through the old ones."""
    for _ in range(times):
        for ax in (0, 1):
            q = np.moveaxis(p, ax, 0)
            pad = np.concatenate([2 * q[:1] - q[1:2], q, 2 * q[-1:] - q[-2:-1]])
            mid = (-pad[:-3] + 9 * pad[1:-2] + 9 * pad[2:-1] - pad[3:]) / 16
            out = np.empty((len(q) * 2 - 1,) + q.shape[1:])
            out[::2] = q
            out[1::2] = mid
            p = np.moveaxis(out, 0, ax)
    return p


def sheet(geo, p, size, mat="MI_Canvas", uv_off=(0, 0), turn=False, thick=0.0022, hem=0.006):
    """Cloth points to faces, both sides, with a rolled hem along the edges. size: width and height in metres."""
    rows, cols = p.shape[:2]
    u, v = np.meshgrid(np.linspace(0, size[0], cols), np.linspace(0, size[1], rows))
    uv = np.stack([v, u] if turn else [u, v], -1).reshape(-1, 2) + uv_off
    n = norm(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
    front = (p + n * thick / 2).reshape(-1, 3)
    back = (p - n * thick / 2).reshape(-1, 3)
    geo.add(front, grid_faces(rows, cols), uv, mat, 180)
    geo.add(back, grid_faces(rows, cols, flip=True), uv + 0.31, mat, 180)
    if hem:
        edge = np.vstack([p[0, :-1], p[:-1, -1], p[-1, :0:-1], p[:0:-1, 0]])
        tube(geo, edge, hem, 7, mat, (0.08, 1.0), closed=True, uv_off=(0.2, 0.1), sharp=180)
    return geo


# ------------------------------------------------------------------ stone

def ball(n):
    """A sphere made from a cube with n x n quads per side: even quads, no poles. Returns directions and faces."""
    a = np.linspace(-1, 1, n + 1)
    vs, fs = [], []
    for s in range(6):
        ax = s // 2
        sign = 1 if s % 2 == 0 else -1
        u, w = [(1, 2), (2, 0), (0, 1)][ax]
        g, h = np.meshgrid(np.tan(a * math.pi / 4), np.tan(a * math.pi / 4), indexing="ij")
        p = np.zeros(g.shape + (3,))
        p[..., u], p[..., w], p[..., ax] = g, h, sign
        fs.append(grid_faces(n + 1, n + 1, flip=sign > 0) + len(vs) * (n + 1) ** 2)
        vs.append(p.reshape(-1, 3))
    v = norm(np.concatenate(vs))
    f = np.concatenate(fs)
    _, first, back = np.unique(np.round(v * 1e6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    return v[first], back.reshape(-1)[f]


def side_uv(v, f, scale=1.0, offset=(0, 0)):
    """UVs in metres, projected from the side each face looks to. z runs up the picture."""
    p = v[f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    a = np.abs(n).argmax(1)
    sg = np.sign(n[np.arange(len(n)), a])
    out = np.zeros(f.shape + (2,))
    for ax, (u, w) in enumerate([(1, 2), (0, 2), (0, 1)]):
        m = a == ax
        k = sg[m][:, None] * (1 if ax != 1 else -1)
        out[m, :, 0] = p[m][:, :, u] * k
        out[m, :, 1] = p[m][:, :, w]
        out[m] += ax * 0.41
    return out * scale + np.asarray(offset)


def cut(v, planes, rough=0.0, seed=0, freq=12.0):
    """Knocks pieces off: everything beyond a plane is pushed back onto it, leaving an uneven break."""
    for i, (n, d) in enumerate(planes):
        n = norm(n)
        over = v @ n - d
        if rough:
            over = over + rough * fbm(v, freq, seed + i * 5, 3)
        v = v - n * np.maximum(over, 0)[:, None]
    return v


def boulder(geo, size, seed, detail=26, mat="MI_Rock", flat_bottom=0.35, planes=11, rough=1.0, uv_scale=1.0, tilt=0.0):
    """A stone with broken faces and rubbed edges. size: three diameters in metres. It sits a little into the ground."""
    v, f = ball(detail)
    r = rng(seed, 47)
    half = np.asarray(size, float) / 2
    q = v * (1 + 0.16 * fbm(v, 1.1, seed, 3))[:, None]
    ps = []
    for _ in range(planes):
        n = norm(r.standard_normal(3) * [1, 1, 0.8])
        ps.append((n, r.uniform(0.62, 0.92)))
    q = cut(q, ps, 0.03 * rough, seed, 3.0)
    q *= half
    s = float(half.mean())
    q = q + v * (fbm(q, 2.2 / s, seed + 9, 4) * 0.045 * s * rough)[:, None]
    if tilt:
        q = q @ rot((r.random() - .5, r.random() - .5, 0.01), tilt).T
    lo = q[:, 2].min()
    q[:, 2] -= lo + flat_bottom * 0.5 * size[2] * 0.6
    geo.add(q, f, side_uv(q, f, uv_scale, tuple(r.random(2) * 6)), mat, 38)
    return q


# ------------------------------------------------------------------ Blender part

FBX_OPTIONS = dict(object_types={"MESH"}, global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                   bake_space_transform=True, axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
                   use_mesh_modifiers=False, use_tspace=False, use_custom_props=False, bake_anim=False, path_mode="STRIP")


def to_mesh(geo, name, materials=None):
    """Geo to a Blender mesh. Faces that touch along a sharp edge keep a crisp edge."""
    import bpy
    mesh = bpy.data.meshes.new(name)
    v = np.concatenate(geo.v)
    slots = []
    for m, _ in geo.m:
        if m not in slots:
            slots.append(m)
    counts = np.concatenate([np.full(len(f), f.shape[1]) for f in geo.f])
    loops = np.concatenate([f.ravel() for f in geo.f])
    uv = np.concatenate([u.reshape(-1, 2) for u in geo.uv])
    mats = np.concatenate([np.full(k, slots.index(m)) for m, k in geo.m])
    mesh.vertices.add(len(v))
    mesh.vertices.foreach_set("co", v.astype(F).ravel())
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set("vertex_index", loops.astype(np.int32))
    mesh.polygons.add(len(counts))
    mesh.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(np.int32))
    layer = mesh.uv_layers.new(name="UVMap")
    layer.uv.foreach_set("vector", uv.astype(F).ravel())
    mesh.polygons.foreach_set("material_index", mats.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(counts), bool))
    for s in slots:
        mat = (materials or {}).get(s) or bpy.data.materials.get(s) or bpy.data.materials.new(s)
        mesh.materials.append(mat)
    mesh.update(calc_edges=True)
    # Crisp edges, with the limit each part asked for.
    limit = np.concatenate([np.full(len(f), s) for f, s in zip(geo.f, geo.sharp)])
    if len(set(geo.sharp)) == 1:
        if geo.sharp[0] < 180:
            mesh.set_sharp_from_angle(angle=math.radians(geo.sharp[0]))
    else:
        mark_sharp(mesh, limit)
    mesh.validate()
    return mesh, slots


def mark_sharp(mesh, limit):
    n = len(mesh.polygons)
    normals = np.empty(n * 3, F)
    mesh.polygons.foreach_get("normal", normals)
    normals = normals.reshape(-1, 3)
    edge_of = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("edge_index", edge_of)
    total = np.empty(n, np.int32)
    mesh.polygons.foreach_get("loop_total", total)
    poly = np.repeat(np.arange(n), total)
    order = np.argsort(edge_of, kind="stable")
    e, p = edge_of[order], poly[order]
    same = np.nonzero(e[1:] == e[:-1])[0]
    a, b = p[same], p[same + 1]
    dot = (normals[a] * normals[b]).sum(1)
    hard = dot < np.cos(np.radians(np.minimum(limit[a], 179)))
    flags = np.zeros(len(mesh.edges), bool)
    flags[e[same][hard]] = True
    attr = mesh.attributes.get("sharp_edge") or mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    attr.data.foreach_set("value", flags)


def hull_mesh(name, pts):
    import bmesh
    import bpy
    bm = bmesh.new()
    for p in pts:
        bm.verts.new([float(x) for x in p])
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    gone = [e for e in res["geom_interior"] + res["geom_unused"] if isinstance(e, bmesh.types.BMVert)]
    if gone:
        bmesh.ops.delete(bm, geom=list(set(gone)), context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    return m


def export(geo, name, folder, materials=None):
    """Writes one FBX with the mesh and its hulls. Returns what the manifest needs, and the Blender mesh."""
    import bpy
    scene = bpy.context.scene
    mesh, slots = to_mesh(geo, name, materials)
    coll = bpy.data.collections.new("Export_" + name)
    scene.collection.children.link(coll)
    objs = [bpy.data.objects.new(name, mesh)]
    for i, h in enumerate(geo.hulls):
        label = "UCX_%s_%02d" % (name, i + 1)
        objs.append(bpy.data.objects.new(label, hull_mesh(label, h)))
    for o in objs:
        coll.objects.link(o)
    bpy.context.view_layer.update()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=path, collection=coll.name, **FBX_OPTIONS)
    p = geo.points()
    size = (p.max(0) - p.min(0)) * 100
    tris = geo.triangles()
    for o in objs[1:]:
        hm = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(hm)
    bpy.data.objects.remove(objs[0])
    bpy.data.collections.remove(coll)
    info = {"name": name, "file": "Meshes/%s.fbx" % name, "slots": slots, "collision": "hulls" if geo.hulls else "none",
            "nanite": True, "size_cm": [round(float(s), 1) for s in size], "triangles": int(tris), "hulls": len(geo.hulls),
            "mb": round(os.path.getsize(path) / 1e6, 2)}
    return info, mesh
