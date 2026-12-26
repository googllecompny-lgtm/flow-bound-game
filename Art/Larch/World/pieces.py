"""The four pieces: the burr (closed and split open) and the coal (whole and cracked wide), with their textures.

The burr is put together from many scales and spines that share one picture (an atlas).
The coal is one solid carved by formula; its pictures are worked out from the same formula, point for point,
so the drawn cracks lie exactly in the modelled ones.
"""

from __future__ import annotations

import math

import numpy as np

import meshkit as mk
import texkit as tk
from meshkit import TAU, F, fbm, noise, norm, rng
from meshkit import smooth as st
from texkit import clamp, mix, smooth

# ------------------------------------------------------------------ the burr's picture
#
# Rows of the atlas, from the top (v = 0) down:
#   0.00 - 0.50   four scales side by side, tip at the top, base at the bottom
#   0.50 - 0.62   spines, base on the left, tip on the right
#   0.62 - 0.80   the woody shell between the scales; repeats sideways
#   0.80 - 1.00   the inside, which glows; repeats sideways
SCALE_ROWS, SPINE_ROWS, SHELL_ROWS, GLOW_ROWS = (0.0, 0.5), (0.5, 0.62), (0.62, 0.80), (0.80, 1.0)


def atlas(rows, u, t):
    """Place in a band of the atlas as a Blender UV (v counts from the bottom there). t: 0 at the band's top row."""
    pad = 0.004
    u, t = np.broadcast_arrays(u, np.clip(t, 0, 1))
    return np.stack([u, 1 - (rows[0] + pad + (rows[1] - rows[0] - 2 * pad) * t)], -1)


def burr_textures(w, n):
    u, v = tk.coords(n)
    px = 0.30 / n                                       # about 30 cm of surface over the width of the picture
    fib_v = tk.spectral(n, 811, 1.0, 40, None, 1.0, 22.0)
    fib_u = tk.spectral(n, 812, 1.0, 40, None, 22.0, 1.0)
    cloud = tk.spectral(n, 813, 1.7, 3)
    grain = tk.spectral(n, 814, 0.8, 200)

    # Scales.
    i = np.floor(u * F(4))
    x = (u * F(4) - i) * F(2) - F(1)                     # -1..1 across one scale
    t = clamp(v / F(0.5))                                # 0 tip, 1 base
    wob = tk.spectral(n, 815, 1.8, 6, 90)
    ribs = x * (F(1.0) + F(1.4) * (F(1) - t)) * F(8.5) + wob * F(0.45) + i * F(2.3)
    rib = np.abs(ribs - np.floor(ribs) - F(0.5)) * F(2)
    rib = rib * rib * (F(3) - F(2) * rib)
    keel = np.exp(-(x / F(0.13)) ** 2)
    rings = np.sin((t * F(30) + x * x * F(7) + wob * F(0.8)) * F(2.2))
    h_s = rib * F(0.00065) + keel * F(0.0009) + rings * F(0.00014) + fib_v * F(0.00012) + cloud * F(0.0002)
    tone = F(0.42) + rib * F(0.24) + fib_v * F(0.09) + cloud * F(0.09) + keel * F(0.12) + (F(1) - t) * F(0.10)
    edge = smooth(0.72, 1.0, np.abs(x)) * F(0.55) + smooth(0.16, 0.0, t) * F(0.7)
    rub = clamp(edge * tk.gauss01(cloud * F(1.4) + fib_v * F(0.5)) + smooth(0.75, 1.0, rib) * smooth(0.0, 1.8, cloud) * F(0.5))
    # Light leaks up between the ribs from below, more on some scales.
    leak = smooth(0.66, 1.05, t + wob * F(0.05) + (F(1) - rib) * F(0.16) - F(0.10))
    glow_s = leak * leak * (F(0.30) + F(0.70) * (F(1) - rib))

    # Spines: base left, polished tip right.
    ts = u
    ring_s = np.sin(ts * F(95) + wob * F(1.2)) * smooth(0.5, 0.1, ts)
    tone_p = F(0.52) + fib_u * F(0.10) + cloud * F(0.06) - ts * F(0.12)
    h_p = fib_u * F(0.00012) + ring_s * F(0.00010)
    tip = smooth(0.55, 0.98, ts)

    # Shell.
    h_c = fib_u * F(0.00025) + tk.ridged(n, 816, 4, 10) * F(0.0009) + cloud * F(0.0003)
    tone_c = F(0.30) + fib_u * F(0.10) + cloud * F(0.10)

    # Inside: a mesh of dark fibres over a lit pith.
    c = tk.cells(n, tk.make_sites(26, 817, 0.95), u + wob * F(0.004), v * F(1.0) + fib_v * F(0.0012))
    c2 = tk.cells(n, tk.make_sites(64, 818, 0.95), u + wob * F(0.003), v)
    e1 = smooth(0.0010, 0.0060, c["edge"])
    e2 = smooth(0.0003, 0.0026, c2["edge"])
    val = tk.make_sites(26, 817, 0.95)["value"][:, 0][c["id"]]
    pith = e1 * (F(0.55) + F(0.45) * e2)
    tg = clamp((v - F(GLOW_ROWS[0])) / F(0.2))           # 0 at the lip, 1 deep inside
    threads = smooth(-0.6, 1.1, fib_u + F(0.5) * fib_v) * F(0.55) + F(0.45)
    embers = tk.gauss01(tk.spectral(n, 819, 1.7, 5, 120))
    deep = smooth(0.0, 0.95, tg + fib_u * F(0.02))
    glow_g = pith * threads * (F(0.35) + F(0.65) * val) * (F(0.45) + F(0.55) * embers) * (F(0.06) + F(0.94) * deep ** F(1.6))
    glow_g = clamp(glow_g * F(1.9))
    h_g = pith * F(0.0011) + fib_u * F(0.0002)
    tone_g = F(0.30) + pith * F(0.40)

    def band(lo, hi):
        return ((v >= F(lo)) & (v < F(hi))).astype(F)
    bs, bp, bc, bg = band(*SCALE_ROWS), band(*SPINE_ROWS), band(*SHELL_ROWS), band(0.80, 1.01)
    h = h_s * bs + h_p * bp + h_c * bc + h_g * bg
    t_all = tone * bs + tone_p * bp + tone_c * bc + tone_g * bg
    col = tk.ramp(clamp(t_all), [(0, "#150e0a"), (0.3, "#231812"), (0.55, "#34251c"), (0.8, "#4a372a"), (1, "#644c3b")])
    col = tk.lay(col, "#8a6f56", rub * bs * F(0.48))
    col = tk.lay(col, "#8d7255", tip * bp * F(0.75))
    col = tk.lay(col, "#4d3526", bg * pith * F(0.45))
    dusty = smooth(0.0002, 0.0009, tk.cavity(h, 0.0016 / px)) * smooth(-0.2, 1.4, cloud) * (F(1) - bg)
    col = tk.lay(col, "#9c8a72", dusty * F(0.38))
    rough = (F(0.74) - rub * F(0.20) + fib_v * F(0.03)) * bs + (F(0.62) - tip * F(0.26) + fib_u * F(0.03)) * bp + F(0.86) * bc + (F(0.80) - pith * F(0.15)) * bg
    rough = clamp(rough + dusty * F(0.15), 0.3, 0.97)
    ao = clamp((F(1) - smooth(0.62, 1.0, t) * F(0.55)) * bs + bp * (F(0.65) + F(0.35) * smooth(0.0, 0.2, ts)) + bc * F(0.62) + bg * (F(0.55) + F(0.45) * pith))
    w.surface("T_Burr", col, h, 0.30, rough, ao=ao * tk.ambient(h, px, 0.002, 0.5), colour_range=(0.006, 0.6))
    e = glow_s * bs * F(0.30) + glow_g * bg
    w.put("T_Burr_E", "emissive", grey_srgb(e))


def grey_srgb(e):
    return tk.pack_colour([e, e, e], 0.0, 1.0)


# ------------------------------------------------------------------ the burr's shape (metres)

VALVES = 5
R_SIDE, R_TOP = 0.098, 0.118


def body(theta, phi, inset=0.0):
    """A point on the seed case. theta 0 is the tip, pi the stalk. Five soft lobes, a drawn-out tip, a flat foot."""
    s, c = np.sin(theta), np.cos(theta)
    lobe = 1 + 0.075 * np.cos(VALVES * phi) * s ** 1.5
    r = R_SIDE * lobe
    z = np.where(c > 0, R_TOP * np.sign(c) * np.abs(c) ** 0.86, R_TOP * 0.80 * c)
    k = 1 - inset / R_SIDE
    return np.stack([r * s ** 0.92 * np.cos(phi) * k, r * s ** 0.92 * np.sin(phi) * k, z * k], -1)


def body_frame(theta, phi):
    e = 1e-3
    p = body(theta, phi)
    dt = norm(body(theta - e, phi) - body(theta + e, phi))      # towards the tip
    dp = norm(body(theta, phi + e) - body(theta, phi - e))
    n = norm(np.cross(dp, dt))
    return p, np.cross(dt, n), dt, n


def scale_and_spine(geo, theta, phi, wide, long_, lift, seed, spine=0.062, hook=1.0, coarse=False):
    """One woody scale lying on the case, with its hooked spine."""
    r = rng(seed, 51)
    p, b, t, n = body_frame(np.float64(theta), np.float64(phi))
    turn = mk.rot(n, (r.random() - 0.5) * 16)
    b, t = turn @ b, turn @ t
    rows, cols = (5, 5) if coarse else (9, 9)
    y = np.linspace(0, 1, rows)[:, None]
    x = np.linspace(-1, 1, cols)[None, :]
    half = wide / 2 * np.sin(math.pi * (0.20 + 0.80 * y ** 1.25)) ** 0.75 * (1 + 0.10 * (1 - y))
    half = np.maximum(half, wide * 0.035)
    jag = 1 + 0.10 * (r.random((rows, 1)) - 0.5) + 0.06 * np.sign(x) * (r.random((rows, 1)) - 0.5)
    X = x * half * jag
    Y = np.broadcast_to(y * long_, X.shape)
    keel = np.exp(-(x / 0.2) ** 2)
    curve = X ** 2 / (2 * R_SIDE * 0.75) + (y * long_) ** 2 / (2 * R_TOP * 1.2) * 0.75     # hug the case
    Z = 0.0022 + lift * y ** 1.7 + (1 - x ** 2) * 0.0028 + keel * 0.0018 * (0.4 + y) - curve
    Z = Z + 0.0009 * noise(np.stack([X, Y, X * 0], -1).reshape(-1, 3) + r.random(3) * 9, 90, seed).reshape(X.shape)
    top = p + X[..., None] * b + Y[..., None] * t + Z[..., None] * n
    thick = 0.0030 * (1 - 0.55 * np.abs(x) ** 3) * (1 - 0.45 * y)
    under = top - thick[..., None] * n + 0
    column = r.integers(4)
    uu = (column + 0.5 + x * 0.46) / 4 + 0 * y
    uv = atlas(SCALE_ROWS, uu, 1 - y + 0 * x)
    geo.add(top.reshape(-1, 3), mk.grid_faces(rows, cols, flip=False), uv.reshape(-1, 2), "MI_Burr", 55)
    geo.add(under.reshape(-1, 3), mk.grid_faces(rows, cols, flip=True), atlas(SHELL_ROWS, uu * 2, 0.4 * y + 0.1 + 0 * x).reshape(-1, 2), "MI_Burr", 55)
    # Sides that join top and underside.
    ring_t = np.concatenate([top[:, 0], top[-1, 1:], top[-2::-1, -1]])
    ring_u = np.concatenate([under[:, 0], under[-1, 1:], under[-2::-1, -1]])
    ru = np.concatenate([uv[:, 0], uv[-1, 1:], uv[-2::-1, -1]])
    k = len(ring_t)
    geo.add(np.concatenate([ring_t, ring_u]), mk.grid_faces(2, k), np.concatenate([ru, ru]), "MI_Burr", 55)

    # The spine grows out of the keel, sweeps up and ends in a small hook.
    m = 7 if coarse else 13
    s = np.linspace(0, 1, m)
    start = p + t * long_ * 0.70 + n * (0.004 + lift * 0.55 - (0.70 * long_) ** 2 / (2 * R_TOP * 1.2) * 0.75)
    out = norm(n * 0.86 + t * 0.52 + b * (r.random() - 0.5) * 0.45)
    side = norm(np.cross(b, out))
    path = [start]
    d = out
    lean = r.uniform(-0.12, 0.10)
    for q in s[1:]:
        bend = lean * 0.06 + hook * 0.62 * st(0.70, 1.0, q)
        d = norm(d + side * bend * 1.0)
        path.append(path[-1] + d * spine / (m - 1))
    rad = 0.0040 * (1 - s) ** 0.8 + 0.00042
    rad[0] *= 1.35
    tube_atlas(geo, np.array(path), rad, 4 if coarse else 6, s)


def tube_atlas(geo, path, rad, sides, s, rows=SPINE_ROWS, mat="MI_Burr", lo=0.0, hi=1.0):
    tmp = mk.Geo()
    mk.tube(tmp, path, rad, sides, mat, (1, 1), caps=True, v_along=np.asarray(s))
    for v, f, uv, base in zip(tmp.v, tmp.f, tmp.uv, tmp.base):
        around = uv[..., 0] % 1.0001 if uv.shape[1] == 4 else np.full(uv.shape[:2], 0.5)
        run = uv[..., 1] if uv.shape[1] == 4 else np.full(uv.shape[:2], 0.98)
        geo.add(v, f - base, atlas(rows, lo + (hi - lo) * np.clip(run, 0.01, 0.99), np.abs(2 * around - 1)), mat, 70)


def valve(k, seed, spine, coarse=False):
    """One fifth of the seed case as its own piece of geometry: shell, lips, lining, scales, spines."""
    geo = mk.Geo()
    r = rng(seed, 52, k)
    mid = k * TAU / VALVES
    half = math.pi / VALVES
    rows, cols = (16, 9) if coarse else (30, 15)
    th = np.linspace(0.10, math.pi - 0.16, rows)[:, None]
    # The seam wanders, and it is widest at the waist.
    gap_l = 0.068 + 0.050 * np.sin(th) + 0.030 * fbm(np.stack([th * 0 + k, th, th * 0], -1).reshape(-1, 3), 3.1, 5, 3).reshape(-1, 1)
    gap_r = 0.068 + 0.050 * np.sin(th) + 0.030 * fbm(np.stack([th * 0 + (k + 1) % VALVES + 20, th, th * 0], -1).reshape(-1, 3), 3.1, 5, 3).reshape(-1, 1)
    grow = 1 / np.maximum(np.sin(th), 0.25) ** 0.6
    a = mid - half + np.clip(gap_l, 0.025, 0.16) * grow
    b = mid + half - np.clip(gap_r, 0.025, 0.16) * grow
    x = np.linspace(0, 1, cols)[None, :]
    ph = a + (b - a) * x
    thb = np.broadcast_to(th, ph.shape)
    lip = np.exp(-(np.minimum(x, 1 - x) / 0.085) ** 2)
    n = body_frame(thb, ph)[3]
    bump = 0.0012 * noise(np.stack([ph * 9, thb * 9, ph * 0], -1).reshape(-1, 3), 1.0, seed).reshape(ph.shape)
    outer = body(thb, ph) + n * (lip * 0.0060 * np.sin(thb) ** 0.5 + bump)[..., None]
    inner = body(thb, ph, 0.0130) - n * (lip * -0.002)[..., None]
    uo = ph / TAU * 3 + 0
    geo.add(outer.reshape(-1, 3), mk.grid_faces(rows, cols, flip=True), atlas(GLOW_ROWS, uo, np.clip(0.10 + 0.34 * (1 - lip), 0, 1)).reshape(-1, 2), "MI_Burr", 60)
    geo.add(inner.reshape(-1, 3), mk.grid_faces(rows, cols), atlas(GLOW_ROWS, uo, 0.12 + (1 - lip) * (0.22 + 0.62 * st(0.5, 2.7, thb))).reshape(-1, 2), "MI_Burr", 60)
    # The broken rim between outside and inside: dark at the lip, lit further in.
    ro = np.concatenate([outer[:, 0], outer[-1, 1:], outer[-2::-1, -1], outer[0, -2:0:-1]])
    ri = np.concatenate([inner[:, 0], inner[-1, 1:], inner[-2::-1, -1], inner[0, -2:0:-1]])
    c = len(ro)
    rg = rng(seed, 53, k).random((3, c, 3)) - 0.5
    mids = [ro * (1 - q) + ri * q + rg[i] * 0.0016 for i, q in enumerate((0.33, 0.66))]
    band = np.stack([ro, *mids, ri])
    along = np.arange(c + 1) / c * 5
    f = mk.grid_faces(4, c, wrap=True, flip=False)
    i, j = np.meshgrid(np.arange(3), np.arange(c), indexing="ij")
    i, j = i.ravel(), j.ravel()
    q = np.array([0.0, 0.10, 0.22, 0.34])
    uv = np.stack([atlas(GLOW_ROWS, along[j], q[i]), atlas(GLOW_ROWS, along[j + 1], q[i]),
                   atlas(GLOW_ROWS, along[j + 1], q[i + 1]), atlas(GLOW_ROWS, along[j], q[i + 1])], 1)
    geo.add(band.reshape(-1, 3), f[:, ::-1], uv[:, ::-1], "MI_Burr", 50)      # reversed, so that the rim faces outward

    # Scales in rows from the stalk to the tip, like tiles on a roof.
    row_th = np.linspace(math.pi - 0.50, 0.42, 9)
    for i, t0 in enumerate(row_th):
        round_ = math.sin(t0) ** 0.8
        count = max(1, int(round(3.4 * round_ + (0.45 if i % 2 else -0.05))))
        width = (2 * half - 0.13) * round_ * R_SIDE / count
        for j in range(count):
            f0 = (j + 0.5) / count
            if count > 1 and i % 2:
                f0 += (0.5 - f0) * 0.06
            ph0 = mid - half + 0.075 + (2 * half - 0.15) * f0 + (r.random() - 0.5) * 0.03
            size = 1 + 0.16 * (r.random() - 0.5)
            sp = spine * (0.80 + 0.40 * r.random()) * (0.72 + 0.28 * round_)
            scale_and_spine(geo, t0 + (r.random() - 0.5) * 0.05, ph0, min(width * 1.36, 0.060) * size, 0.050 * size * (0.80 + 0.2 * round_),
                            0.0075 + 0.005 * r.random(), seed * 100 + k * 1000 + i * 20 + j, sp, coarse=coarse)
    return geo


def core(geo, seed, radius, seeds, glow_from=0.42):
    """What lies inside: a cluster of plump seeds pressed together, lit from between."""
    v, f = mk.ball(16)
    p = v * radius * (0.90 if seeds else 1.0) * np.array([1, 1, 1.12]) * (1 + 0.05 * fbm(v, 2.0, seed, 3))[:, None]
    ang = np.arctan2(v[:, 1], v[:, 0]) / TAU
    fu = ang[f]
    fu = np.where(fu - fu[:, :1] > 0.5, fu - 1, np.where(fu - fu[:, :1] < -0.5, fu + 1, fu)) * 3
    geo.add(p, f, atlas(GLOW_ROWS, fu, 0.99 - (0.35 if seeds else 0.15) * (v[:, 2][f] * 0.5 + 0.5)), "MI_Burr", 70)
    gold = math.pi * (3 - math.sqrt(5))
    r = rng(seed, 54)
    dv, df = mk.ball(5)
    for k in range(seeds):
        z = 1 - 2 * (k + 0.5) / seeds
        a = k * gold + r.random() * 0.2
        d = np.array([math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z])
        m = mk.frame(norm(d + (r.random(3) - 0.5) * 0.35))
        size = radius * 0.40 * (0.80 + 0.45 * r.random())
        q = dv.copy()
        taper = 1 - 0.30 * np.clip(q[:, 2], -0.2, 1)
        q = q * np.stack([taper * 0.72, taper * 0.60, np.full(len(q), 0.95)], -1)
        q[:, 2] += 0.05 * np.sign(q[:, 2]) * np.abs(q[:, 2]) ** 6
        q *= (1 + 0.07 * np.cos(5 * np.arctan2(dv[:, 1], dv[:, 0])) * (1 - dv[:, 2] ** 2))[:, None]
        t = dv[:, 2] * 0.5 + 0.5
        ang = np.arctan2(dv[:, 1], dv[:, 0]) / TAU
        fu = ang[df]
        fu = np.where(fu - fu[:, :1] > 0.5, fu - 1, np.where(fu - fu[:, :1] < -0.5, fu + 1, fu))
        uv = atlas(SCALE_ROWS, (r.integers(4) + 0.5 + np.clip(fu * 0.9, -0.48, 0.48)) / 4, np.clip(1.02 - t[df] * 1.0, 0.02, 0.98))
        geo.add(q * size @ m.T + d * radius * np.array([1, 1, 1.12]) * 0.86, df, uv, "MI_Burr", 60)


def stalk(geo, seed):
    path = np.array([[0, 0, -0.080], [0.001, 0, -0.094], [0.005, 0.002, -0.110], [0.012, 0.004, -0.124], [0.021, 0.005, -0.134]])
    path = mk.resample(path, 0.005)
    s = np.linspace(0, 1, len(path))
    tube_atlas(geo, path, 0.0125 - 0.0045 * s + 0.0045 * st(0.75, 1, s), 12, s, SPINE_ROWS, lo=0.0, hi=0.3)


def burr_closed():
    geo = mk.Geo()
    for k in range(VALVES):
        geo.merge(valve(k, 61, 0.060))
    core(geo, 62, 0.089, 0)
    stalk(geo, 63)
    return fit(geo, 0.34)


def burr_open():
    geo = mk.Geo()
    r = rng(64)
    for k in range(VALVES):
        part = valve(k, 61, 0.098)
        mid = k * TAU / VALVES
        out = np.array([math.cos(mid), math.sin(mid), 0])
        hinge = out * 0.034 + np.array([0, 0, -0.086])
        side = np.cross([0, 0, 1], out)
        angle = 66 + r.uniform(-9, 9)
        m = mk.rot(side, angle) @ mk.rot([0, 0, 1], r.uniform(-7, 7))
        shifted = mk.Geo()
        shifted.merge(part, None, -hinge)
        # The valve also flattens as it dries: points far from the hinge bend back a little more.
        for i, v in enumerate(shifted.v):
            far = np.linalg.norm(v, axis=1)
            a = np.radians(9.0 * st(0.05, 0.24, far))
            x, z = v @ out, v[:, 2]
            y = v @ side
            x, z = x * np.cos(a) + z * np.sin(a), z * np.cos(a) - x * np.sin(a)
            shifted.v[i] = x[:, None] * out + y[:, None] * side + z[:, None] * np.array([0, 0, 1])
        geo.merge(shifted, m, hinge)
    inner = mk.Geo()
    core(inner, 62, 0.054, 46)
    geo.merge(inner, None, (0, 0, -0.030))
    stalk(geo, 63)
    return fit(geo, 0.70)


def fit(geo, across):
    """Pivot to the middle, size so that the widest horizontal measure is as given."""
    p = geo.points()
    lo, hi = p.min(0), p.max(0)
    k = across / max(hi[0] - lo[0], hi[1] - lo[1])
    c = (lo + hi) / 2
    geo.v = [(v - c) * k for v in geo.v]
    return geo


# ------------------------------------------------------------------ the coal

BED = norm([0.16, 0.10, 0.98])


_planes = None


def coal_planes():
    """The lump is what is left between many planes: a dozen give the wedge, the rest are breaks on its edges."""
    global _planes
    if _planes is None:
        r = rng(71)
        ps = [((0.32, 0.02, 0.95), 0.080), ((0.27, 0.10, -0.96), 0.076), ((-0.96, 0.12, 0.22), 0.128), ((-0.80, -0.50, -0.30), 0.138),
              ((0.18, 0.97, 0.12), 0.098), ((0.05, -0.98, -0.10), 0.104), ((0.93, 0.33, 0.12), 0.176), ((0.90, -0.42, -0.08), 0.170),
              ((-0.30, 0.55, 0.78), 0.105), ((-0.35, -0.45, 0.82), 0.108), ((0.35, 0.62, -0.70), 0.108), ((-0.45, 0.60, -0.66), 0.122)]
        ps = [(norm(n), h) for n, h in ps]
        around, _ = mk.ball(24)
        for k in range(58):
            N, H = np.array([p[0] for p in ps]), np.array([p[1] for p in ps])
            c = around @ N.T
            pts = around * np.where(c > 0.05, H / np.maximum(c, 0.05), 9.0).min(1)[:, None]
            n = norm(r.standard_normal(3))
            bite = r.uniform(0.009, 0.028) if k < 18 else r.uniform(0.0020, 0.0085)
            ps.append((n, float((pts @ n).max()) - bite))
        _planes = np.array([p[0] for p in ps]), np.array([p[1] for p in ps])
    return _planes


def coal_shape(d, lit, fine=True):
    """The surface of the lump in direction d (unit vectors). Returns the points and what the texture needs to know."""
    d = np.asarray(d, np.float64)
    N, H = coal_planes()
    p = np.empty_like(d)
    out_dir = np.empty_like(d)
    gap = np.empty(len(d))
    for s in range(0, len(d), 40000):
        q = slice(s, s + 40000)
        c = d[q] @ N.T
        t = np.where(c > 0.03, H / np.maximum(c, 0.03), 9.0)
        near = np.partition(t, 1, axis=1)[:, :2]
        gap[q] = near[:, 1] - near[:, 0]
        p[q] = d[q] * near[:, :1]
        weight = np.exp(-(t - near[:, :1]) / 0.0022)          # over an edge the outward direction turns smoothly
        out_dir[q] = norm(weight @ N)
    # Small conchoidal chips: every cell leans its own way, a little.
    lean = norm(rng(72).standard_normal((256, 3)))
    q = p + mk.noise3(p, 14, 73, 2) * 0.006
    _, e1, c1, v1 = mk.cells(q, 22, 74)
    _, e2, c2, v2 = mk.cells(q, 60, 75)
    lip1, lip2 = st(0.0, 0.0030, e1), st(0.0, 0.0012, e2)
    chip = (v1 * lean[c1]).sum(-1) * 0.085 * lip1 + (v2 * lean[c2]).sum(-1) * 0.10 * lip2
    # Thin beds, stepped where the lump broke across them.
    level = (p @ BED + 0.0035 * fbm(p, 9, 76, 2)) / 0.0150
    layer = np.floor(level)
    part = level - layer
    along = np.abs((out_dir * BED).sum(-1))
    across = np.clip(1.25 - 1.5 * along, 0, 1)
    here, below = mk.rand01(layer.astype(int) * 37 + 5, 2), mk.rand01((layer.astype(int) - 1) * 37 + 5, 2)
    step = (below + (here - below) * st(0.0, 0.22, part) - 0.5) * 0.0095 * across
    groove = np.exp(-(np.minimum(part, 1 - part) / 0.075) ** 2) * across
    disp = chip + step - groove * 0.0011 + 0.0016 * fbm(p, 14, 70, 3)
    if fine:
        disp = disp + 0.0008 * fbm(p, 70, 77, 4)
    edge = np.clip(1 - gap / 0.0035, 0, 1)
    # Cracks: one coarse net, one finer that joins it in places.
    w = p + mk.noise3(p, 10, 78, 2) * 0.011 + mk.noise3(p, 60, 79, 2) * 0.0016
    _, k1, id1, _ = mk.cells(w, 10.5, 80)
    _, k2, id2, _ = mk.cells(w + 3.1, 21, 81)
    vary = 0.5 + 0.5 * fbm(p, 9, 82, 3)
    if lit:
        w1 = 0.0016 + 0.0026 * np.clip(vary, 0, 1)
        w2 = 0.0014 * np.clip(vary * 2.4 - 0.60, 0, 1.3)
        apart = 0.0075
    else:
        w1 = 0.0011 * np.clip(vary * 1.9 - 0.20, 0.12, 1.35)
        w2 = 0.0008 * np.clip(vary * 2.6 - 1.05, 0, 1.1)
        apart = 0.0
    open1 = 1 - st(0.55, 1.75, k1 / np.maximum(w1, 1e-5))
    open2 = (1 - st(0.5, 1.7, k2 / np.maximum(w2, 1e-5))) * (w2 > 2e-4)
    crack = np.maximum(open1, open2)
    depth = np.maximum(open1 * (0.011 if lit else 0.0065) * np.clip(w1 / 0.0022, 0, 1) ** 1.5,
                       open2 * (0.006 if lit else 0.003) * np.clip(w2 / 0.0022, 0, 1) ** 1.5)
    round_ = np.exp(-(k1 / (0.0075 if lit else 0.005)) ** 2) * 0.0018
    out = p + out_dir * (disp - depth - round_)[:, None]
    if apart:
        # The blocks between the cracks have moved outward, each by its own amount.
        move = (lean[id1] * 0.30 + out_dir * 0.70) * (0.35 + 0.65 * mk.rand01(id1, 3))[:, None] * apart
        out = out + move * st(0.0, 0.006, k1)[:, None]
    return out, {"crack": crack, "k1": k1, "k2": k2, "w1": w1, "w2": w2, "open1": open1, "open2": open2, "layer": layer, "part": part,
                 "e1": e1, "e2": e2, "edge": edge, "along": along, "p": p, "groove": groove}


CHARTS = [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)]
GUTTER = 0.006


def cube_dir(side, a, b):
    """Direction for a place on one side of a cube; a and b run -1..1 (a little beyond is allowed)."""
    ax = side // 2
    sign = 1 if side % 2 == 0 else -1
    u, w = [(1, 2), (2, 0), (0, 1)][ax]
    p = np.zeros(np.shape(a) + (3,))
    p[..., u], p[..., w], p[..., ax] = np.tan(a * math.pi / 4) * sign, np.tan(b * math.pi / 4), sign
    return norm(p)


def chart_uv(side, a, b):
    """a, b in -1..1 to a Blender UV: six charts, three across and two down."""
    i, j = CHARTS[side]
    wide, high = 1 / 3, 1 / 2
    return np.stack([(i + 0.5 + a * (0.5 - GUTTER * 3)) * wide, 1 - (j + 0.5 - b * (0.5 - GUTTER * 2)) * high], -1)


def coal_scale(lit):
    """Size and centre, taken from a coarse look at the shape, so that mesh and texture agree."""
    v, _ = mk.ball(40)
    p, _ = coal_shape(v, lit, False)
    lo, hi = p.min(0), p.max(0)
    return 0.34 * (1.05 if lit else 1.0) / (hi - lo).max(), (lo + hi) / 2


def coal_grid(lit, n):
    """The mesh of the lump, side by side: points and smooth normals, shape [6, n + 1, n + 1, 3]."""
    k, c = coal_scale(lit)
    t = np.linspace(-1, 1, n + 1)
    pts = []
    for s in range(6):
        a, b = np.meshgrid(t, t, indexing="ij")
        p, _ = coal_shape(cube_dir(s, a, b).reshape(-1, 3), lit, False)
        pts.append(((p - c) * k).reshape(n + 1, n + 1, 3))
    pts = np.stack(pts)
    flat = pts.reshape(-1, 3)
    f = np.concatenate([mk.grid_faces(n + 1, n + 1, flip=True) + s * (n + 1) ** 2 for s in range(6)])
    fn = np.cross(flat[f[:, 2]] - flat[f[:, 0]], flat[f[:, 3]] - flat[f[:, 1]])
    vn = np.zeros_like(flat)
    for q in range(4):
        np.add.at(vn, f[:, q], fn)
    # Points on the seams between sides exist twice or three times: give them one normal.
    key = np.round(flat * 1e6).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    total = np.zeros((inv.max() + 1, 3))
    np.add.at(total, inv, vn)
    return pts, norm(total[inv]).reshape(pts.shape), f


def coal_mesh(lit, n=80):
    pts, nrm, f = coal_grid(lit, n)
    t = np.linspace(-1, 1, n + 1)
    a, b = np.meshgrid(t, t, indexing="ij")
    uv = np.concatenate([chart_uv(s, a, b).reshape(-1, 2) for s in range(6)])
    flat = pts.reshape(-1, 3)
    # Join the doubled seam points, keep a UV for each corner.
    _, first, inv = np.unique(np.round(flat * 1e6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    geo = mk.Geo()
    geo.add(flat[first], inv.reshape(-1)[f], uv[f], "MI_CoalLit" if lit else "MI_Coal", 180)
    return geo


def coal_textures(w, n, lit, mesh_n=80):
    """Colour, normal, packed map and glow, worked out for every point of the six charts."""
    name = "T_CoalLit" if lit else "T_Coal"
    k, c = coal_scale(lit)
    pts, nrm, _ = coal_grid(lit, mesh_n)
    col = np.zeros((n, n, 3), F)
    out = {q: np.zeros((n, n), F) for q in ("rough", "ao", "e")}
    normal = np.zeros((n, n, 3), F)
    normal[..., 2] = 1
    for s in range(6):
        i, j = CHARTS[s]
        x0, x1 = int(round(i * n / 3)), int(round((i + 1) * n / 3))
        y0, y1 = int(round(j * n / 2)), int(round((j + 1) * n / 2))
        # One extra texel on every side for the slopes.
        px = (np.arange(x0 - 1, x1 + 1) + 0.5) / n
        py = (np.arange(y0 - 1, y1 + 1) + 0.5) / n
        a = (px * 3 - i - 0.5) / (0.5 - GUTTER * 3)
        b = -(py * 2 - j - 0.5) / (0.5 - GUTTER * 2)
        A, B = np.meshgrid(a, b)
        shape = A.shape
        P, info = coal_shape(cube_dir(s, A, B).reshape(-1, 3), lit, True)
        P = ((P - c) * k).reshape(shape + (3,))
        q = {key: val.reshape(shape + val.shape[1:]) for key, val in info.items()}
        du = (P[1:-1, 2:] - P[1:-1, :-2]) * 0.5
        dv = (P[:-2, 1:-1] - P[2:, 1:-1]) * 0.5                # up the picture
        hi = norm(np.cross(du, dv))
        # The mesh as Unreal sees it: smooth normals, and the direction of growing U, in between its points.
        ga = np.clip((A[1:-1, 1:-1] + 1) / 2 * mesh_n, 0, mesh_n - 1e-4)
        gb = np.clip((B[1:-1, 1:-1] + 1) / 2 * mesh_n, 0, mesh_n - 1e-4)
        ia, ib = ga.astype(int), gb.astype(int)
        fa, fb = (ga - ia)[..., None], (gb - ib)[..., None]

        def between(g):
            return (g[ia, ib] * (1 - fa) + g[ia + 1, ib] * fa) * (1 - fb) + (g[ia, ib + 1] * (1 - fa) + g[ia + 1, ib + 1] * fa) * fb
        N = norm(between(nrm[s]))
        T = between(np.gradient(pts[s], axis=0))
        T = norm(T - N * (T * N).sum(-1, keepdims=True))
        S = np.cross(N, T)
        x, y, z = (hi * T).sum(-1), (hi * S).sum(-1), (hi * N).sum(-1)
        z = np.maximum(z, 0.12)
        ln = np.sqrt(x * x + y * y + z * z)
        region = (slice(y0, y1), slice(x0, x1))
        normal[region] = np.stack([x / ln, -y / ln, z / ln], -1)

        m = (slice(1, -1), slice(1, -1))
        g = {key: val[m] for key, val in q.items()}
        pp = g["p"].reshape(-1, 3)
        sh = g["crack"].shape
        fine = fbm(pp, 150, 91, 4).reshape(sh)
        mott = fbm(pp, 22, 92, 4).reshape(sh)
        band = mk.rand01(g["layer"].astype(int) * 37 + 5, 4)
        thin = fbm(pp @ np.stack([BED * 8, BED * 0.1, [0.2, 0.2, 0]], 0).T, 38, 93, 3).reshape(sh)
        bright = np.clip(st(0.45, 0.8, band + 0.25 * thin), 0, 1)                    # glossy beds against dull ones
        value = 0.034 + 0.012 * mott + 0.008 * fine - 0.012 * bright + 0.012 * thin
        base = np.stack([value * 1.03, value, value * 0.98], -1)
        ash = st(0.35, 1.2, mott + 0.7 * g["groove"] + 0.4 * fine) * (0.55 if not lit else 0.75)
        near = np.exp(-(np.minimum(g["k1"] / np.maximum(g["w1"], 1e-5), g["k2"] / np.maximum(g["w2"], 1e-5) + 0.8) / 2.6) ** 2)
        ash = np.clip(ash + near * (0.5 if lit else 0.25) * st(-0.4, 0.6, mott), 0, 1)
        base = base + (np.array([0.150, 0.136, 0.122]) - base) * (ash * 0.55)[..., None]
        rim = np.clip(1 - np.minimum(g["e1"] / 0.0012, g["e2"] / 0.0008 + 0.4), 0, 1)
        base = base * (1 + 0.25 * rim[..., None])
        base = base + (np.array([0.115, 0.108, 0.102]) - base) * (g["edge"] * st(-0.5, 0.7, fine + mott) * 0.55)[..., None]
        inside = g["crack"]
        base = base + (np.array([0.045, 0.028, 0.020]) - base) * inside[..., None]
        col[region] = base
        out["rough"][region] = np.clip(0.62 - 0.30 * bright + 0.32 * ash + 0.05 * fine + 0.2 * inside, 0.24, 0.96)
        out["ao"][region] = np.clip(1 - 0.55 * inside - 0.25 * g["groove"] - 0.12 * np.exp(-(g["k1"] / 0.006) ** 2), 0.2, 1)
        # Glow: hottest at the bottom of the crack, crusted over in spots, a little light on the walls.
        t1 = np.clip(1 - g["k1"] / np.maximum(g["w1"] * 1.15, 1e-5), 0, 1)
        t2 = np.clip(1 - g["k2"] / np.maximum(g["w2"] * 1.15, 1e-5), 0, 1) * (g["w2"] > 2e-4)
        hot = np.maximum(st(0.0, 0.95, t1) ** 1.3, 0.85 * st(0.0, 0.95, t2) ** 1.3)
        crust = st(-0.05, 0.45, fbm(pp, 95, 94, 3).reshape(sh) + (0.32 if lit else 0.10))
        wall = near ** 2 * (0.022 if lit else 0.008)
        out["e"][region] = np.clip(hot * (0.30 + 0.70 * crust) + wall, 0, 1)
        del P, info, q, g
    w.put(name + "_D", "color", tk.pack_colour([col[..., i] for i in range(3)], 0.012, 0.6))
    w.put(name + "_N", "normal", np.rint(normal * 127.5 + 127.5).clip(0, 255).astype(np.uint8))
    w.put(name + "_ORM", "orm", tk.pack_mask(out["ao"], out["rough"], np.zeros((n, n), F)))
    w.put(name + "_E", "emissive", grey_srgb(out["e"]))


MESHES = {"SM_Piece_Burr": burr_closed, "SM_Piece_BurrOpen": burr_open,
          "SM_Piece_Coal": lambda: coal_mesh(False), "SM_Piece_CoalLit": lambda: coal_mesh(True)}
