"""The distance: buttes, mesas and dunes. Blender space, metres."""

from __future__ import annotations

import math

import numpy as np

import meshkit as mk
from meshkit import TAU, fbm, noise, norm, rng
from meshkit import smooth as st


def butte(seed, radius, height, stretch=1.0, spin=0.0, talus=0.42, segs=640, notch=0.25, steps=170, top_wave=0.035, drop=0.20):
    """An eroded rock table. The cliff is cut into beds that stand out or draw back, with upright clefts between buttresses,
    above a skirt of fallen rock. The same beds run right round the rock."""
    geo = mk.Geo()
    r = rng(seed, 91)
    th = np.arange(segs) / segs * TAU
    ring = np.stack([np.cos(th), np.sin(th), th * 0], -1)
    plan = 1 + notch * fbm(ring, 1.25, seed, 3) + 0.17 * (np.abs(noise(ring, 3.4, seed + 7)) * 2 - 0.6) + 0.075 * fbm(ring, 9, seed + 8, 3)
    ex = np.cos(th - spin) * stretch
    ey = np.sin(th - spin)
    oval = 1 / np.sqrt((np.cos(th - spin) / stretch) ** 2 + np.sin(th - spin) ** 2)
    base_r = radius * plan * oval
    cliff0 = height * talus * np.clip(1 + 0.55 * fbm(ring, 1.7, seed + 9, 3), 0.45, 1.6)
    # The rim is not level: parts of the cap have fallen and left shoulders, some in two steps.
    fallen = fbm(ring, 1.9, seed + 10, 4)
    top = height * (1 + top_wave * fbm(ring, 5.0, seed + 20, 3) - drop * st(0.02, 0.10, fallen) - drop * 0.8 * st(0.34, 0.40, fallen))
    top = np.maximum(top, cliff0 + 0.10 * height)
    # Beds.
    count = 26
    thick = np.exp(r.normal(0, 0.7, count))
    edges = np.concatenate([[0], np.cumsum(thick) / thick.sum()])
    hard = r.random(count)
    hard[::2] = 0.55 + 0.45 * hard[::2]
    hard[1::2] *= 0.55
    hard[-2:] = 0.95, 1.0
    shelf = 0.10 * np.clip(0.4 + 1.6 * fbm(ring, 1.4, seed + 21, 2), 0, 1.6)      # a second, set-back storey, deeper on some sides
    # Skirt, cliff, crown.
    n_t, n_c, n_k = int(steps * 0.30), int(steps * 0.58), steps - int(steps * 0.30) - int(steps * 0.58)
    P = []
    reach = height * talus * 1.35
    for i in range(n_t):
        t = i / n_t
        z = -0.06 * height + (cliff0 + 0.06 * height) * t ** 1.0
        curve = (1 - t) ** 1.18
        gully = np.abs(noise(ring * [1, 1, 0] + [0, 0, t * 0.12], 13, seed + 11)) * 1.2
        gully2 = fbm(ring + [0, 0, t * 0.6], 34, seed + 12, 3)
        rr = base_r + reach * curve * (1 + 0.22 * fbm(ring, 2.6, seed + 13, 2)) - radius * 0.045 * (1 - gully) * math.sin(math.pi * min(1, t + 0.12)) + radius * 0.008 * gully2
        P.append(np.stack([rr * np.cos(th), rr * np.sin(th), z + height * 0.010 * gully2 * (1 - t)], -1))
    for i in range(n_c):
        t = i / (n_c - 1)
        z = cliff0 + (top - cliff0) * t
        tt = z / height + 0.012 * fbm(ring, 2.2, seed + 14, 2)
        y = np.clip((tt - talus * 0.6) / (1.08 - talus * 0.6), 0, 0.9999)
        b = np.clip(np.searchsorted(edges, y) - 1, 0, count - 1)
        inbed = (y - edges[b]) / np.maximum(edges[b + 1] - edges[b], 1e-6)
        ledge = hard[b] * (0.55 + 0.45 * st(0, 0.18, inbed) * st(1.0, 0.80, inbed))
        cleft = 1 - np.clip(np.abs(noise(ring + [0, 0, t * 0.10], 15, seed + 15)) * 3.4, 0, 1)
        cleft2 = 1 - np.clip(np.abs(noise(ring + [0, 0, t * 0.25 + 3], 38, seed + 16)) * 3.0, 0, 1)
        blocks = mk.rand01((np.floor(th / TAU * 90 + 9 * mk.rand01(b, 6)).astype(int) * 13 + b * 29) & 255, 7) - 0.5
        rough = fbm(np.stack([ring[:, 0], ring[:, 1], ring[:, 0] * 0 + z / radius], -1), 22, seed + 17, 4)
        batter = -0.07 * radius * t
        rr = base_r + batter + radius * (0.060 * (ledge - 0.5) - 0.115 * cleft ** 2 - shelf * st(0.52, 0.56, t) - 0.028 * cleft2 ** 2 + 0.012 * blocks + 0.012 * rough)
        P.append(np.stack([rr * np.cos(th), rr * np.sin(th), z], -1))
    last = P[-1]
    for i in range(1, n_k + 1):
        t = i / n_k
        k = 1 - t ** 1.0 * 0.985
        q = last * [k, k, 1]
        n = fbm(q * [1, 1, 0], 3.0 / radius, seed + 18, 4)
        q[:, 2] = last[:, 2] * (1 - t) ** 2 + (1 - (1 - t) ** 2) * height * (1.012 + 0.025 * n)
        P.append(q)
    P = np.array(P)
    rows = len(P)
    v = P.reshape(-1, 3)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([ring, ring[:1]]), axis=0), axis=1))]) * radius * max(1.0, math.sqrt(stretch))
    f = mk.grid_faces(rows, segs, wrap=True)
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(segs), indexing="ij")
    i, j = i.ravel(), j.ravel()
    z = P[..., 2]
    slide = np.cumsum(np.concatenate([[0], np.linalg.norm(np.diff(P.mean(1) * 0 + P[:, 0], axis=0), axis=1)]))
    uv = np.stack([np.stack([arc[j], z[i, j]], -1), np.stack([arc[j + 1], z[i, (j + 1) % segs]], -1),
                   np.stack([arc[j + 1], z[i + 1, (j + 1) % segs]], -1), np.stack([arc[j], z[i + 1, j]], -1)], 1)
    top_uv = v[f][:, :, :2]
    crown = i >= n_t + n_c - 1
    uv[crown] = top_uv[crown]
    skirt = (i < n_t - 1 + np.round(2.5 * noise(ring, 16, seed + 19))[j])
    uvs = uv.copy()
    uvs[..., 1] = np.stack([slide[i], slide[i], slide[i + 1], slide[i + 1]], -1)
    geo.add(v, f[~skirt & ~crown], uv[~skirt & ~crown], "MI_RockFar", 60)
    geo.share(f[skirt], uvs[skirt], "MI_Talus", 180)
    geo.share(f[crown], uv[crown], "MI_Talus", 180)
    return geo


def dune(kind):
    """A long low dune: a gentle windward back, a steeper lee, a crest that wanders."""
    geo = mk.Geo()
    seed = 1700 + "AB".index(kind)
    L, W, H = (190, 62, 6.5) if kind == "A" else (110, 40, 3.8)
    n, m = 260, 90
    X, Y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing="ij")
    p = np.stack([X * L / 2, Y * W / 2, X * 0], -1).reshape(-1, 3)
    line = 0.22 + 0.24 * fbm(np.stack([X[:, 0] * 3, X[:, 0] * 0, X[:, 0] * 0], -1), 0.8, seed, 3)[:, None]
    rel = Y - line
    prof = np.where(rel < 0, st(-1.15 - line, 0.0, rel) ** 1.15, st(0.62, 0.0, rel) ** 1.0)
    crest = (1 - np.abs(X) ** 2.6) * (0.72 + 0.35 * fbm(np.stack([X[:, 0] * 5, X[:, 0] * 0 + 4, X[:, 0] * 0], -1), 0.9, seed + 1, 3)[:, None])
    z = prof * np.clip(crest, 0, 2) * H + 0.18 * fbm(p, 0.09, seed + 2, 3).reshape(X.shape) * prof - 0.5
    v = np.stack([p[:, 0], p[:, 1], z.reshape(-1)], -1)
    geo.add(v, mk.grid_faces(n, m, flip=True), v[:, :2], "MI_DustFar", 180)
    return geo


ROCKS = {
    "SM_Far_ButteA": dict(seed=1801, radius=52, height=74, talus=0.36, notch=0.42, stretch=1.45, spin=0.5, drop=0.24),
    "SM_Far_ButteB": dict(seed=1802, radius=30, height=60, talus=0.42, notch=0.46, stretch=1.7, spin=2.1, drop=0.30),
    "SM_Far_ButteC": dict(seed=1803, radius=74, height=66, talus=0.36, notch=0.50, stretch=1.8, spin=0.7, drop=0.22),
    "SM_Far_MesaA": dict(seed=1804, radius=130, height=84, talus=0.44, notch=0.46, stretch=2.2, spin=0.3, segs=900, drop=0.18),
    "SM_Far_MesaB": dict(seed=1805, radius=170, height=66, talus=0.50, notch=0.40, stretch=2.6, spin=1.2, segs=900, drop=0.14),
}
