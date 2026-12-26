"""The materials of the World track, painted by formula. Each function writes one set of maps.

    python Art/Larch/World/textures.py -- [--size N] [--only Clay,Stone] [--out FOLDER]

--size scales every map: 4096 is full size, 1024 gives a quarter of it, for quick looks.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import pieces  # noqa: E402
import texkit as tk  # noqa: E402
from texkit import F, clamp, mix, smooth  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(REPO, "Art", "Export", "Larch", "World", "Textures")

# How many metres one repeat of each texture covers. The meshes carry UVs in metres, so the
# material's Tiling is 1 divided by this number.
METRES = {"Clay": 5.0, "ClayFar": 40.0, "ClayMacro": 34.0, "Dust": 3.0, "Stone": 2.0, "Wood": 1.2,
          "Canvas": 1.0, "Rope": 0.1, "Iron": 0.6, "Rock": 6.0}


CLAY = "#a8977f"        # the average colour of the lake bed, near and far


# ------------------------------------------------------------------ the lake bed

def clay(w, n):
    m = METRES["Clay"]
    px = m / n
    u, v = tk.coords(n)

    # Cracks never run straight: bend the plane a little before cutting it into plates.
    wx = tk.spectral(n, 11, 1.9, 3, 160) * F(0.0060) + tk.spectral(n, 13, 1.7, 40, 700) * F(0.00065)
    wy = tk.spectral(n, 12, 1.9, 3, 160) * F(0.0060) + tk.spectral(n, 14, 1.7, 40, 700) * F(0.00065)

    big = tk.make_sites(9, 21, 0.92, merge=0.22)
    a = tk.cells(n, big, u + wx, v + wy)
    va = big["value"][a["id"]]
    # Each large plate is cut again on its own, so the smaller cracks stop at the larger ones.
    mid = tk.make_sites(21, 22, 0.95, merge=0.38)
    b = tk.cells(n, mid, u + wx * F(1.3) + va[..., 0], v + wy * F(1.3) + va[..., 1])
    vb = mid["value"][b["id"]]
    fine = tk.make_sites(60, 23, 0.95, merge=0.45)
    c = tk.cells(n, fine, u + wx * F(1.6) + vb[..., 0], v + wy * F(1.6) + vb[..., 1])
    ea, eb, ec = a["edge"] * F(m), b["edge"] * F(m), c["edge"] * F(m)      # metres to the crack
    a = b = c = None

    # Widths wander; some smaller cracks close up and vanish.
    wander = tk.spectral(n, 31, 1.8, 3, 60)
    wander2 = tk.spectral(n, 32, 1.8, 6, 120)
    wander3 = tk.spectral(n, 33, 1.6, 10, 200)
    wa = F(0.0078) * (F(1) + F(0.42) * wander).clip(0.35, 2.2)
    wb = F(0.0044) * clamp(F(0.75) + F(0.6) * wander2 + (vb[..., 2] - F(0.4)), 0, 2.0)
    wc = F(0.0016) * clamp(wander3 * F(0.9) - F(0.25) + (vb[..., 3] - F(0.5)) * F(1.6), 0, 1.7)

    fibre = tk.spectral(n, 34, 1.2, 250)
    ragged = fibre * F(0.00042) + tk.spectral(n, 54, 1.5, 60, 500) * F(0.0007)

    def crack(e, width, soft):
        """1 in the open crack, 0 on the plate. The lip is worn round."""
        return smooth(1.0, 0.0, (e + ragged - width) / F(soft)) * (width > F(0.0004))

    ka = crack(ea, wa, 0.0035)
    kb = crack(eb, wb, 0.0024)
    kc = crack(ec, wc, 0.0011)

    # Plates dry from the top and curl up at the rim. How far differs from plate to plate.
    curl_a = F(0.0022) + F(0.0088) * va[..., 2] ** 1.5
    curl_b = F(0.0006) + F(0.0056) * vb[..., 4] ** 2
    lift = curl_a * np.exp(-ea / F(0.034)) + curl_b * np.exp(-eb / F(0.017)) * smooth(0.0003, 0.002, wb)
    level = (va[..., 3] - F(0.5)) * F(0.0032) + (vb[..., 5] - F(0.5)) * F(0.0022)
    swell = tk.spectral(n, 35, 2.4, 1, 26) * F(0.0016)

    # The skin: silt flakes, small pits, grit.
    skin = tk.spectral(n, 36, 1.35, 60) * F(0.00032)
    creases = tk.ridged(n, 37, 4, 34)
    flake_mask = smooth(0.25, 1.1, tk.spectral(n, 38, 1.8, 5, 90) + (va[..., 4] - F(0.5)) * F(1.4))
    flakes = np.floor(tk.gauss01(tk.spectral(n, 39, 1.9, 14, 420)) * F(7)) / F(7)
    flakes = tk.blur(flakes, 0.0011 / px * 0.5) * flake_mask * F(0.0016)
    bend = (tk.spectral(n, 52, 1.6, 200, 900) * F(0.00022), tk.spectral(n, 53, 1.6, 200, 900) * F(0.00022))
    pits, pit_keep, _ = tk.speckles(n, 230, 41, 0.0011, 1.5, bend=bend)
    pits = pits * (pit_keep > F(0.80) - F(0.4) * smooth(0.3, 1.5, wander3))
    grit_area = smooth(0.3, 1.6, tk.spectral(n, 43, 1.7, 3, 60))
    grit, grit_keep, grit_id = tk.speckles(n, 170, 42, 0.0021, 5.0, 0.22, bend=bend)
    near_crack = np.exp(-ea / F(0.03))
    grit = grit * (grit_keep > F(0.93) - F(0.35) * grit_area - F(0.30) * near_crack)

    h = lift + level + swell + skin + flakes - creases * F(0.00045) - pits * F(0.0009)
    h -= kc * F(0.0026)
    h = mix(h, h * F(0.25) - F(0.011), kb)
    h = mix(h, h * F(0.0) - F(0.021), ka)

    # Dust: the wind fills the hollows first. It lies smooth and pale in the cracks.
    grain = tk.spectral(n, 44, 0.7, 300)
    drift = tk.spectral(n, 45, 2.2, 1, 22)
    dust_top = F(-0.0185) + drift * F(0.0062) + grain * F(0.00022) + tk.spectral(n, 46, 2.0, 30, 260) * F(0.0007)
    buried = smooth(-0.0012, 0.0016, dust_top - h)
    h = mix(h, dust_top, buried)
    hollow = tk.cavity(h, 0.012 / px)
    film = clamp(smooth(0.0002, 0.0032, hollow) * F(0.8) + smooth(0.3, 1.7, drift + F(0.4) * wander2) * F(0.5)) * (F(1) - buried)
    h = h + film * F(0.0004) * (F(1) + F(0.4) * grain)
    h += grit * F(0.0021) * (F(1) - F(0.4) * buried)

    # Colour. Pale silt with a slightly different tone on every plate.
    tone = (va[..., 5] - F(0.5)) * F(1.05) + (vb[..., 1] - F(0.5)) * F(0.42) * smooth(0.0, 0.02, eb)
    cloud = tk.spectral(n, 47, 1.7, 2)
    t = F(0.5) + tone * F(0.42) + cloud * F(0.10) + tk.spectral(n, 48, 1.1, 120) * F(0.055)
    col = tk.ramp(clamp(t), [(0.0, "#8a7762"), (0.3, "#9d8a72"), (0.55, "#ad9b83"), (0.8, "#baa991"), (1.0, "#c7b9a3")])
    warm = tk.spectral(n, 49, 2.0, 2, 80)
    col = tk.tint(col, [F(1) + warm * F(0.018), F(1) + warm * F(0.002), F(1) - warm * F(0.026)])
    # Damp once, dry now: a darker core on some plates, salt bloom along some rims.
    core = smooth(0.02, 0.16, ea) * smooth(0.45, 0.95, va[..., 1])
    col = tk.tint(col, F(1) - F(0.11) * core)
    rim = np.exp(-ea / F(0.016)) * (F(0.35) + F(0.65) * va[..., 2]) + F(0.6) * np.exp(-eb / F(0.009)) * vb[..., 4] * smooth(0.0003, 0.002, wb)
    salt = clamp(rim * (F(0.55) + F(0.5) * tk.gauss01(tk.spectral(n, 50, 1.5, 20))))
    col = tk.lay(col, "#d0c4b0", salt * F(0.62))
    col = tk.tint(col, F(1) - F(0.16) * flake_mask * smooth(0.0, 0.0012, -tk.cavity(flakes, 0.004 / px)))
    col = tk.tint(col, F(1) - F(0.20) * pits)
    # Inside the cracks: earth in shade, then the dust that lies in it.
    deep = clamp(smooth(-0.003, -0.016, h) + kc * F(0.75))
    col = tk.lay(col, "#4a3a2c", deep * F(0.86) * (F(1) - buried * F(0.45)))
    col = tk.lay(col, "#9c8a71", buried * F(0.50))
    col = tk.lay(col, "#bcac93", film * F(0.55))
    gv = tk.make_sites(170, 42, 0.8)["value"][:, 3][grit_id]
    stone = tk.ramp(gv, [(0, "#6b5d50"), (0.5, "#96897a"), (0.85, "#b7ab9b"), (1, "#7e5f4c")])
    col = tk.lay(col, stone, smooth(0.05, 0.3, grit) * F(0.85))

    col = tk.tint(col, F(1) - F(0.10) * smooth(0.0005, 0.004, tk.cavity(h, 0.02 / px)))
    col = tk.match_mean(col, CLAY)
    rough = F(0.90) + F(0.05) * film + F(0.05) * buried - F(0.13) * core * (F(1) - film) + tk.spectral(n, 51, 1.4, 20) * F(0.018)
    rough = clamp(rough, 0.68, 0.99)
    ao = tk.ambient(h, px, 0.035, 1.05)
    w.surface("T_Clay", col, h, m, rough, ao=ao)
    lo, hi = -0.024, 0.012
    w.put("T_Clay_H", "mask", tk.pack_mask((h - F(lo)) / F(hi - lo)))


def clay_far(w, n):
    """The lake bed from far away: plates of one to three metres, wind-blown dust, old water lines."""
    m = METRES["ClayFar"]
    px = m / n
    u, v = tk.coords(n)
    wx = tk.spectral(n, 111, 2.0, 2, 300) * F(0.0042)
    wy = tk.spectral(n, 112, 2.0, 2, 300) * F(0.0042)
    big = tk.make_sites(17, 121, 0.95, merge=0.3)
    a = tk.cells(n, big, u + wx, v + wy)
    va = big["value"][a["id"]]
    mid = tk.make_sites(46, 122, 0.95, merge=0.35)
    b = tk.cells(n, mid, u + wx + va[..., 0], v + wy + va[..., 1])
    vb = mid["value"][b["id"]]
    ea, eb = a["edge"] * F(m), b["edge"] * F(m)
    show = tk.gauss01(tk.spectral(n, 123, 2.0, 1, 40))
    ka = smooth(0.055, 0.0, ea) * (F(0.35) + F(0.65) * show)
    kb = smooth(0.032, 0.0, eb) * smooth(0.25, 0.8, show) * F(0.7)
    swell = tk.spectral(n, 124, 2.2, 1, 60)
    fine = tk.spectral(n, 125, 1.1, 80)
    rim = np.exp(-ea / F(0.10)) * va[..., 2]
    h = swell * F(0.012) + fine * F(0.0022) + (va[..., 3] - F(0.5)) * F(0.016) + rim * F(0.012) - ka * F(0.030) - kb * F(0.014)
    streak = tk.warp(tk.spectral(n, 126, 1.7, 2, None, 1.0, 5.0), wx * F(4), wy * F(4))
    dust = smooth(0.2, 1.6, streak + F(0.5) * swell)
    t = F(0.5) + (va[..., 5] - F(0.5)) * F(0.36) + (vb[..., 1] - F(0.5)) * F(0.22) + tk.spectral(n, 127, 1.6, 2) * F(0.12) + fine * F(0.05)
    col = tk.ramp(clamp(t), [(0.0, "#8a7762"), (0.3, "#9d8a72"), (0.55, "#ad9b83"), (0.8, "#baa991"), (1.0, "#c7b9a3")])
    col = tk.lay(col, "#4f3f31", ka * F(0.75) + kb * F(0.45))
    col = tk.lay(col, "#c6b8a2", dust * F(0.5))
    col = tk.match_mean(col, CLAY)
    rough = clamp(F(0.92) + dust * F(0.04) + fine * F(0.015))
    w.surface("T_ClayFar", col, h, m, rough, ao=tk.ambient(h, px, 0.15, 0.9))


def clay_macro(w, n):
    """Large soft variation laid over the clay so that its repeat disappears.
    Red: lighter or darker (0.5 is no change). Green: where loose dust lies. Blue: warmer or cooler."""
    a = tk.spectral(n, 131, 1.9, 1, 200)
    b = tk.spectral(n, 132, 1.8, 2, 300)
    wx, wy = tk.spectral(n, 133, 2.2, 1, 20) * F(0.03), tk.spectral(n, 134, 2.2, 1, 20) * F(0.03)
    c = tk.warp(b, wx, wy)
    light = clamp(F(0.5) + a * F(0.13) + c * F(0.07), 0.05, 0.95)
    streak = tk.warp(tk.spectral(n, 135, 1.7, 2, 500, 4.0, 1.0), wx, wy)
    dust = smooth(0.1, 1.9, streak + F(0.6) * a + tk.spectral(n, 136, 1.2, 60) * F(0.18))
    warm = clamp(F(0.5) + tk.spectral(n, 137, 2.0, 1, 60) * F(0.16))
    w.put("T_ClayMacro_M", "mask", tk.pack_mask(light, dust, warm))


def dust(w, n):
    """Fine blown dust with small wind ripples, for drifts and dunes."""
    m = METRES["Dust"]
    px = m / n
    u, v = tk.coords(n)
    bend = tk.spectral(n, 141, 2.3, 1, 14) * F(0.020) + tk.spectral(n, 142, 2.0, 8, 70) * F(0.0022)
    p = (v + bend) * F(26)
    p = p - np.floor(p)
    ripple = np.where(p < F(0.70), p / F(0.70), (F(1) - p) / F(0.30))
    ripple = tk.blur(ripple * ripple * (F(3) - F(2) * ripple), 0.006 / px)
    strong = tk.gauss01(tk.spectral(n, 143, 2.0, 1, 20) + F(0.3))
    grain = tk.spectral(n, 144, 0.55, 400)
    lumps = tk.spectral(n, 145, 1.7, 6, 500)
    h = ripple * strong * F(0.0085) + lumps * F(0.0011) + grain * F(0.00022)
    grit, keep, gid = tk.speckles(n, 150, 146, 0.0022, 5.0, 0.2)
    grit = grit * (keep > F(0.86))
    h = h + grit * F(0.0024)
    t = F(0.5) + (ripple - F(0.5)) * strong * F(0.28) + lumps * F(0.07) + grain * F(0.07)
    col = tk.ramp(clamp(t), [(0, "#a08d74"), (0.5, "#b9a88f"), (1, "#cdbfa9")])
    val = tk.make_sites(150, 146, 0.8)["value"][:, 3][gid]
    col = tk.lay(col, tk.ramp(val, [(0, "#6b5d50"), (0.6, "#988b7b"), (1, "#b6aa9a")]), smooth(0.05, 0.3, grit) * F(0.8))
    w.surface("T_Dust", col, h, m, clamp(F(0.95) + grain * F(0.015)), ao=tk.ambient(h, px, 0.03, 0.8))


# ------------------------------------------------------------------ stone and rock

def stone(w, n):
    """Pale grey limestone, cut long ago with a point chisel, since then pitted by sand and frost."""
    m = METRES["Stone"]
    px = m / n
    u, v = tk.coords(n)
    wx = tk.spectral(n, 211, 2.0, 2, 200) * F(0.006)
    wy = tk.spectral(n, 212, 2.0, 2, 200) * F(0.006)
    broad = tk.spectral(n, 213, 2.3, 1, 24) * F(0.0030)
    body = tk.spectral(n, 214, 1.75, 6) * F(0.00125)

    # Tool marks: rows of short slanting strokes, left only where the weather has not reached.
    d1 = (u * F(3) + v * F(2)) * F(13) + tk.spectral(n, 215, 2.0, 2, 60) * F(0.55)
    d2 = (u * F(-2) + v * F(3)) * F(5) + tk.spectral(n, 216, 2.0, 2, 60) * F(0.35)
    row = np.floor(d1)
    f1 = d1 - row
    lengthways = d2 + tk.along(tk.line(217, 0.2), row / F(65)) * F(0.8)
    f2 = lengthways - np.floor(lengthways)
    stroke = smooth(0.5, 0.05, np.abs(f1 - F(0.5))) * smooth(0.0, 0.18, f2) * smooth(1.0, 0.55, f2)
    kept = smooth(-0.1, 1.2, tk.spectral(n, 218, 1.9, 2, 90))
    tooled = stroke * kept

    # Shallow scars where thin flakes came off: a flat floor and one crisp edge.
    st = tk.make_sites(11, 221, 0.95, merge=0.35)
    c = tk.cells(n, st, u + wx * F(1.4), v + wy * F(1.4))
    val = st["value"][c["id"]]
    scar = smooth(0.0, 0.0022, c["edge"] + tk.spectral(n, 222, 1.4, 60) * F(0.0009) - F(0.004)) * (val[..., 0] > F(0.72))
    tilt = (c["edge"] * F(m)).clip(0, 0.05)
    scar_depth = scar * (F(0.0010) + F(0.045) * tilt * val[..., 1])

    # Pits in three sizes, in crowds along the old bedding.
    bedding = tk.spectral(n, 223, 1.9, 2, 200, 1.0, 1.0) * F(0.5) + tk.spectral(n, 224, 1.7, 3, 200, 5.0, 1.0) * F(0.9)
    crowd = smooth(-0.3, 1.5, bedding)
    bend = (tk.spectral(n, 225, 1.5, 90, 900) * F(0.0007), tk.spectral(n, 226, 1.5, 90, 900) * F(0.0007))
    p1, k1, _ = tk.speckles(n, 44, 227, 0.0088, 2.4, 0.2, bend=bend)
    p2, k2, _ = tk.speckles(n, 120, 228, 0.0038, 1.8, 0.2, bend=bend)
    p3, k3, _ = tk.speckles(n, 330, 229, 0.0013, 1.2, 0.3)
    p1 = p1 * (k1 < F(0.10) + F(0.42) * crowd)
    p2 = p2 * (k2 < F(0.08) + F(0.55) * crowd)
    p3 = p3 * (k3 < F(0.15) + F(0.45) * crowd)
    pits = np.maximum(np.maximum(p1 * F(0.0052), p2 * F(0.0027)), p3 * F(0.0008))

    # A few old cracks.
    cr = tk.cells(n, tk.make_sites(4, 231, 0.95, merge=0.3), u + wx * F(3.0), v + wy * F(3.0), want=("edge",))["edge"]
    open_ = smooth(0.1, 1.2, tk.spectral(n, 232, 1.8, 2, 30))
    crack = smooth(0.0009, 0.0001, cr + tk.spectral(n, 233, 1.2, 200) * F(0.00016)) * open_

    grain = tk.spectral(n, 234, 0.9, 200)
    h = broad * F(1.35) + body * F(1.25) - tooled * F(0.0024) - scar_depth - pits - crack * F(0.0035) + grain * F(0.00011)
    hollow = smooth(0.0002, 0.0024, tk.cavity(h, 0.006 / px))
    bump = smooth(0.0001, 0.0016, -tk.cavity(h, 0.010 / px))

    t = F(0.55) + tk.spectral(n, 235, 1.8, 2) * F(0.10) + grain * F(0.045) + bedding * F(0.05)
    col = tk.ramp(clamp(t), [(0, "#6f6a60"), (0.35, "#87827a"), (0.6, "#98938a"), (1, "#aea99d")])
    rusty = smooth(0.7, 2.3, tk.spectral(n, 236, 1.9, 2, 80))
    col = tk.lay(col, "#a08a6c", rusty * F(0.30))
    fresh = scar * (F(0.4) + F(0.6) * val[..., 2])
    col = tk.lay(col, "#b3ab9b", fresh * F(0.50))
    # Grey weather crust on what stands proud, dust in what lies deep.
    crust = clamp(smooth(0.1, 1.5, tk.spectral(n, 237, 1.6, 3, 400) + F(0.4) * bump) * (F(1) - fresh))
    col = tk.lay(col, "#58554e", crust * F(0.50))
    col = tk.tint(col, F(1) + F(0.10) * bump)
    dark = clamp(pits / F(0.0042))
    col = tk.lay(col, "#5a5145", dark * F(0.62) + crack * F(0.6))
    dusty = hollow * smooth(-0.8, 0.9, tk.spectral(n, 238, 1.8, 2, 60))
    col = tk.lay(col, "#b5a68e", dusty * F(0.48))
    specks = tk.speckles(n, 210, 239, 0.0016, 2.5, 0.2)
    col = tk.lay(col, "#cdc8bd", smooth(0.1, 0.5, specks[0]) * (specks[1] > F(0.72)) * F(0.5))
    rough = clamp(F(0.86) + F(0.06) * dusty - F(0.07) * bump + F(0.04) * crust + grain * F(0.015), 0.6, 0.98)
    w.surface("T_Stone", col, h, m, rough, ao=tk.ambient(h, px, 0.02, 1.1))


def strata(seed, count, n=16384):
    """Random beds down the height of the tile. Returns tables for one repeat: how far each bed stands out,
    its colour value, its number, and how near its top edge is."""
    r = tk.rng(seed, 3)
    thick = np.exp(r.normal(0, 0.75, count))
    edges = np.concatenate([[0], np.cumsum(thick) / thick.sum()])
    t = (np.arange(n) + 0.5) / n
    i = np.clip(np.searchsorted(edges, t) - 1, 0, count - 1)
    hard = r.random(count)
    hard[::2] = 0.45 + 0.55 * hard[::2]
    hard[1::2] *= 0.6
    top = t - edges[i]
    low = edges[i + 1] - t
    return {"hard": hard[i].astype(F), "tone": r.random(count)[i].astype(F), "id": i.astype(np.int32),
            "top": top.astype(F), "low": low.astype(F), "count": count}


def pick(table, t):
    n = len(table)
    return table[np.floor(t * F(n)).astype(np.int32) % n]


def rock(w, n):
    """Desert rock in beds: hard ledges, soft crumbling layers between, upright joints, dark streaks."""
    m = METRES["Rock"]
    px = m / n
    u, v = tk.coords(n)
    sag = tk.spectral(n, 311, 2.4, 1, 12) * F(0.010) + tk.spectral(n, 312, 1.8, 10, 400) * F(0.0016)
    y = v + sag
    s = strata(313, 23)
    hard, tone, bed = pick(s["hard"], y), pick(s["tone"], y), pick(s["id"], y)
    top, low = pick(s["top"], y), pick(s["low"], y)

    # Ledges: worn round at the top, undercut below.
    ledge = smooth(0.0, 0.010, top) * smooth(0.0, 0.004, low)
    out = tk.blur(hard, 0.010 / px * 0.6) * F(0.075) + (hard * ledge) * F(0.055)

    # Joints: each bed breaks into its own blocks.
    r = tk.rng(314).random((s["count"], 4)).astype(F)
    wx = tk.spectral(n, 315, 1.9, 4, 300) * F(0.0042)
    wy = tk.spectral(n, 316, 1.9, 4, 300) * F(0.0042)
    big = tk.make_sites(5, 317, 0.95, merge=0.2)
    c = tk.cells(n, big, (u + wx) * F(3) + r[:, 0][bed], (y - np.floor(y)) * F(0.6) + wy * F(0.6) + r[:, 1][bed])
    vc = big["value"][c["id"]]
    small = tk.make_sites(17, 318, 0.95, merge=0.45)
    d = tk.cells(n, small, u * F(2) + wx * F(2.2) + vc[..., 0], v + wy + vc[..., 1])
    vd = small["value"][d["id"]]
    ea, eb = c["edge"] * F(m * 0.45), d["edge"] * F(m * 0.6)
    # Not every bed is jointed, and no joint is open all the way: otherwise it would look like masonry.
    gate = clamp(r[:, 2][bed] * F(1.7) - F(0.55)) * smooth(-0.5, 0.9, tk.spectral(n, 327, 1.7, 3, 90))
    joint = smooth(0.034, 0.0, ea + tk.spectral(n, 328, 1.4, 30, 400) * F(0.006)) * hard * gate
    split = smooth(0.011, 0.0, eb) * smooth(0.0, 1.2, tk.spectral(n, 326, 1.7, 3, 60))
    blocks = (vc[..., 3] - F(0.5)) * F(0.045) * hard * gate + (vd[..., 3] - F(0.5)) * F(0.017)
    facet = ea.clip(0, 0.10) * F(0.20) * gate

    # Thin beds within the beds.
    leaf = tk.along(tk.line(319, 0.9, 20, 700), y + tk.spectral(n, 320, 1.7, 8, 300) * F(0.0012))
    body = tk.spectral(n, 321, 1.7, 5)
    rough_h = tk.spectral(n, 322, 1.15, 90)
    soft = F(1) - hard
    crumble, keep, _ = tk.speckles(n, 210, 323, 0.0052, 2.0, 0.2)
    h = out + blocks + facet * hard - joint * F(0.050) - split * F(0.016) + leaf * F(0.0055) * (F(0.5) + soft * F(0.8)) + body * F(0.017) + rough_h * F(0.0021)
    h += crumble * (keep > F(0.45)) * soft * F(0.011)

    t = F(0.18) + tone * F(0.62) + leaf * F(0.055) + body * F(0.06) + (vc[..., 4] - F(0.5)) * F(0.10) + rough_h * F(0.03)
    col = tk.ramp(clamp(t), [(0, "#75604f"), (0.25, "#8d7560"), (0.5, "#a08a73"), (0.75, "#af9c86"), (1.0, "#c0b29d")])
    hollow = smooth(0.001, 0.022, tk.cavity(h, 0.035 / px))
    col = tk.tint(col, F(1) - F(0.36) * hollow)
    # Dark mineral streaks below the ledges.
    streak = smooth(0.35, 1.7, tk.spectral(n, 324, 1.5, 5, None, 1.0, 9.0) + tk.spectral(n, 325, 1.8, 2, 40) * F(0.7)) * hard
    col = tk.lay(col, "#54443a", streak * F(0.55))
    # Dust lies on whatever faces the sky.
    _, gy = tk.grad(tk.blur(h, 0.004 / px))
    up = smooth(0.25, 1.1, gy / F(px))
    col = tk.lay(col, "#c1ab8d", up * F(0.62))
    bump = smooth(0.0, 0.012, -tk.cavity(h, 0.02 / px))
    col = tk.tint(col, F(1) + F(0.13) * bump)
    rough = clamp(F(0.90) + F(0.05) * up - F(0.10) * streak + rough_h * F(0.015), 0.6, 0.98)
    w.surface("T_Rock", col, h, m, rough, ao=tk.ambient(h, px, 0.12, 0.95))


# ------------------------------------------------------------------ what people made

def wood(w, n):
    """Old grey timber. Across the picture is across the plank (1.2 m); down is along the grain (2.4 m)."""
    m = METRES["Wood"]
    px = m / n
    u, v = tk.coords(n)
    r = tk.rng(411)

    # Grain lines: straight for long stretches, then they wander, and they flow round every knot.
    s = u + tk.spectral(n, 412, 2.6, 1, 40, 1.0, 5.0) * F(0.016) + tk.spectral(n, 413, 2.0, 6, 200, 1.0, 14.0) * F(0.0011)
    knots = [(r.random(), r.random(), r.uniform(0.008, 0.021)) for _ in range(10)]
    knot = np.zeros((n, n), F)
    knot_ring = np.zeros((n, n), F)
    for x0, y0, size in knots:
        dx = u - F(x0)
        dx = (dx - np.rint(dx)) * F(1)
        dy = v - F(y0)
        dy = (dy - np.rint(dy)) * F(2)
        s -= dx * F(0.86) * np.exp(-(dx / F(1.7 * size)) ** 2 - (dy / F(4.2 * size)) ** 2)
        e = np.sqrt(dx * dx + (dy * F(0.72)) ** 2) / F(size)
        inside = smooth(1.12, 0.86, e)
        np.maximum(knot, inside, out=knot)
        knot_ring += inside * np.sin(e * F(19) + np.arctan2(dy, dx) * F(1.0) * F(np.sign(size - 0.014)))
    ring = s * F(150) + tk.along(tk.line(414, 1.5, 2, 90), s) * F(6.0)
    p = ring - np.floor(ring)
    late = smooth(0.30, 0.86, p) * smooth(1.0, 0.93, p)
    hardness = F(0.55) + F(0.45) * tk.along(tk.line(415, 0.6, 6, 400), s)
    late = late * clamp(hardness, 0.15, 1.2)
    fibre = tk.sample(tk.spectral(n, 416, 1.0, 60, None, 1.0, 34.0), s, v)
    fibre2 = tk.sample(tk.spectral(n, 417, 0.6, 300, None, 1.0, 16.0), s, v)

    # Splits run with the grain and taper to nothing at both ends.
    split = np.zeros((n, n), F)
    for k in range(170):
        x0, y0 = r.random(), r.random()
        long_ = float(np.exp(r.uniform(np.log(0.02), np.log(0.24)))) * (1.0 if k > 26 else 1.7)
        wide = (0.00035 + 0.0019 * r.random() ** 2.5) * (1.0 if k > 26 else 1.9)
        j = (np.arange(int((y0 - long_) * n), int((y0 + long_) * n))) % n
        i = (np.arange(int((x0 - 0.05) * n), int((x0 + 0.05) * n))) % n
        jj, ii = np.ix_(j, i)
        t = (np.arange(len(j), dtype=F) / F(len(j)) * F(2) - F(1))[:, None]
        width = F(wide) * np.sqrt(clamp(F(1) - t * t)) * (F(1) + F(0.35) * np.sin(t * F(3 + 90 * long_ * r.random()) + F(k)))
        d = s[jj, ii] - F(x0)
        d = np.abs(d - np.rint(d))
        split[jj, ii] = np.maximum(split[jj, ii], clamp(F(1.25) * (F(1) - d / (width + F(1e-5)))))
    split = np.minimum(split, 1) * (F(1) - knot * F(0.7))

    cup = tk.spectral(n, 418, 2.2, 3, 30, 1.0, 4.0)
    nicks, keep, _ = tk.speckles(n, 60, 419, 0.0055, 3.0, 0.15)
    nicks = nicks * (keep > F(0.88))
    h = late * F(0.00050) * (F(1) - knot) + fibre * F(0.00016) + fibre2 * F(0.00006) + cup * F(0.0006)
    h += knot * F(0.0011) + knot_ring * F(0.00022) - split * F(0.0046) - nicks * F(0.0008)

    # Nails: a small sunk head, and the dark run the rain drew out of it.
    head = np.zeros((n, n), F)
    run = np.zeros((n, n), F)
    for _ in range(9):
        x0, y0 = r.random(), r.random()
        dx = u - F(x0)
        dx = (dx - np.rint(dx)) * F(m)
        dy = v - F(y0)
        dy = (dy - np.rint(dy)) * F(2 * m)
        np.maximum(head, smooth(0.0042, 0.0034, np.hypot(dx, dy)), out=head)
        spread = F(0.004) + F(0.018) * np.abs(dy)
        np.maximum(run, np.exp(-(dx / spread) ** 2) * np.exp(-np.abs(dy) / F(0.055 + 0.08 * r.random())) , out=run)
    h -= head * F(0.0012)

    bleach = tk.spectral(n, 421, 1.8, 2, 60, 1.0, 3.0)
    t = F(0.50) + bleach * F(0.10) + fibre * F(0.075) + (late - F(0.35)) * F(0.30) + tk.along(tk.line(422, 1.2, 2, 60), s) * F(0.07) + fibre2 * F(0.035)
    col = tk.ramp(clamp(t), [(0, "#453d34"), (0.3, "#63594c"), (0.55, "#7d7264"), (0.8, "#968b7c"), (1, "#afa595")])
    brown = smooth(0.3, 1.8, tk.spectral(n, 423, 1.8, 2, 80, 1.0, 5.0))
    col = tk.lay(col, "#6b543c", brown * F(0.55))
    ring_dark = smooth(0.0, 0.0004, tk.cavity(h, 0.0022 / px))
    col = tk.tint(col, F(1) - F(0.24) * ring_dark)
    col = tk.lay(col, "#4d4032", knot * (F(0.50) + F(0.12) * np.sin(knot_ring * F(2))))
    col = tk.lay(col, "#2f2820", smooth(0.15, 0.8, split) * F(0.84))
    col = tk.lay(col, "#3d3a38", run * F(0.72) * (F(0.75) + F(0.25) * tk.gauss01(fibre)))
    col = tk.lay(col, "#4a3527", head * F(0.9))
    dusty = smooth(0.5, 1.9, tk.spectral(n, 424, 1.6, 2, 200, 1.0, 2.0))
    col = tk.lay(col, "#a08f76", dusty * F(0.26))
    rough = clamp(F(0.84) + F(0.05) * dusty - F(0.09) * late + fibre * F(0.02) - F(0.1) * head, 0.55, 0.97)
    w.surface("T_Wood", col, h, m, rough, metal=head * F(0.4), ao=tk.ambient(h, px, 0.012, 1.0), stretch=2.0)


def canvas(w, n):
    """Heavy waxed cloth, one metre wide strips sewn together: a double row of stitches runs down the middle."""
    m = METRES["Canvas"]
    px = m / n
    u, v = tk.coords(n)
    threads = 420
    x = u + tk.spectral(n, 511, 2.2, 2, 40) * F(0.0016)
    y = v + tk.spectral(n, 512, 2.2, 2, 40) * F(0.0016)
    a, b = x * F(threads), y * F(threads)
    i, j = np.floor(a), np.floor(b)
    fa, fb = a - i, b - j
    sign = F(1) - F(2) * ((i + j) % F(2))
    thick_a = tk.along(tk.line(513, 0.35, 3, 210), i / F(threads)) * F(0.13)
    thick_b = tk.along(tk.line(514, 0.35, 3, 210), j / F(threads)) * F(0.13)
    ra = np.sqrt(clamp(F(1) - ((fa - F(0.5)) * F(2.05)) ** 2)) * (F(0.5) + F(0.5) * sign * np.sin(F(np.pi) * fb)) * (F(1) + thick_a)
    rb = np.sqrt(clamp(F(1) - ((fb - F(0.5)) * F(2.05)) ** 2)) * (F(0.5) - F(0.5) * sign * np.sin(F(np.pi) * fa)) * (F(1) + thick_b)
    weave = np.maximum(ra, rb)
    fade_from_size = min(1.0, n / 2048.0)

    creases = tk.ridged(n, 515, 4, 3, 0.5)
    folds = tk.spectral(n, 516, 2.3, 2, 40)
    slub = tk.spectral(n, 517, 1.0, 40, 700, 1.0, 9.0) + tk.spectral(n, 518, 1.0, 40, 700, 9.0, 1.0)

    # The seam: two layers, folded, a little puckered, sewn twice.
    d = (u - F(0.5)) * F(m)
    flap = smooth(-0.0105, -0.0085, d) * smooth(0.0105, 0.0085, d)
    pucker = tk.spectral(n, 519, 1.6, 8, 60, 0.35, 1.0) * np.exp(-(d / F(0.030)) ** 2)
    stitch = np.zeros((n, n), F)
    sv = v * F(150)
    fs = sv - np.floor(sv)
    for off in (-0.0062, 0.0062):
        dd = d - F(off) - (fs - F(0.5)) * F(0.0009)
        stitch = np.maximum(stitch, clamp(F(1) - (dd / F(0.00105)) ** 2) * smooth(0.10, 0.24, fs) * smooth(0.90, 0.76, fs))
    holes = np.zeros((n, n), F)
    for off in (-0.0062, 0.0062):
        holes = np.maximum(holes, smooth(0.0016, 0.0006, np.hypot(d - F(off), (np.minimum(fs, F(1) - fs)) * F(m / 150))))

    h = weave * F(0.00042 * fade_from_size) + slub * F(0.00007) + folds * F(0.0034) + creases * F(0.0030)
    h += flap * F(0.0010) + pucker * F(0.0011) + np.sqrt(stitch) * F(0.0010) - holes * F(0.0006)

    t = F(0.52) + folds * F(0.055) + slub * F(0.05) + tk.spectral(n, 521, 1.6, 2, 300) * F(0.07) + (thick_a + thick_b) * F(0.35)
    col = tk.ramp(clamp(t), [(0, "#84755a"), (0.35, "#9b8b6d"), (0.65, "#ae9f81"), (1, "#c2b599")])
    col = tk.tint(col, F(0.80) + F(0.24) * weave)
    # Wear: pale where it was folded, dark tide marks where it was wet.
    worn = smooth(0.45, 0.85, creases)
    col = tk.lay(col, "#cbbfa6", worn * F(0.45))
    wet = tk.spectral(n, 522, 2.2, 1, 40) + tk.spectral(n, 523, 1.6, 10, 200) * F(0.12)
    stain = smooth(0.55, 0.75, wet) * F(0.35) + smooth(0.10, 0.0, np.abs(wet - F(0.64))) * F(0.55)
    col = tk.lay(col, "#6d5a40", clamp(stain) * F(0.42))
    grime = smooth(0.6, 2.2, tk.spectral(n, 524, 1.7, 2, 200))
    col = tk.lay(col, "#5d5140", grime * F(0.45))
    col = tk.lay(col, "#8d7d61", flap * F(0.30))
    col = tk.lay(col, "#4f4231", clamp(stitch * F(1.4)) * F(0.75) + holes * F(0.5))
    wax = tk.gauss01(tk.spectral(n, 525, 1.8, 2, 90))
    rough = clamp(F(0.62) + F(0.16) * wax + F(0.14) * worn + (F(1) - weave) * F(0.06), 0.45, 0.95)
    w.surface("T_Canvas", col, h, m, rough, ao=tk.ambient(h, px, 0.004, 0.8))


def rope(w, n):
    """Three strands laid to the right. One tile is once round the rope and one full turn along it;
    the rope meshes are built with the same turn, so the drawn strands sit on the modelled ones."""
    m = METRES["Rope"]
    px = m / n
    u, v = tk.coords(n)
    p = (u + v) * F(3)
    p = p - np.floor(p)
    c = p * F(2) - F(1)
    strand = np.sqrt(clamp(F(1) - c * c))
    q = (u * F(17) - v * F(2)) + c * c * c * F(0.55)
    q = q - np.floor(q)
    yarn = np.sqrt(clamp(F(1) - (q * F(2) - F(1)) ** 2))
    qi = np.floor(u * F(17) - v * F(2) + c * c * c * F(0.55)) % F(17)
    f = tk.spectral(n, 611, 0.9, 20, None, 1.0, 7.0)
    hair = tk.ridged(n, 612, 3, 40, 0.6, 1.4)
    h = strand * F(0.0042) + yarn * strand * F(0.0011) + f * F(0.00018) + hair * F(0.0002)
    tone = tk.along(tk.line(613, 0.1, 1, 9), qi / F(17))
    t = F(0.50) + tone * F(0.10) + f * F(0.10) + tk.spectral(n, 614, 1.6, 1, 40) * F(0.08)
    col = tk.ramp(clamp(t), [(0, "#6f5f47"), (0.4, "#917f61"), (0.7, "#a89676"), (1, "#c2b394")])
    col = tk.tint(col, F(0.55) + F(0.45) * clamp(yarn * F(1.3)))
    col = tk.lay(col, "#3f3426", smooth(0.45, 0.05, strand) * F(0.75))
    w.surface("T_Rope", col, h, m, clamp(F(0.90) + f * F(0.02)), ao=clamp(F(0.35) + F(0.65) * smooth(0.0, 0.7, strand)) * (F(0.7) + F(0.3) * yarn))


def iron(w, n):
    """Hand-forged iron: hammer marks, black fire scale, rust that has eaten in, corners rubbed bright."""
    m = METRES["Iron"]
    px = m / n
    u, v = tk.coords(n)
    wx = tk.spectral(n, 711, 1.9, 3, 200) * F(0.008)
    wy = tk.spectral(n, 712, 1.9, 3, 200) * F(0.008)
    dents = np.zeros((n, n), F)
    for k, (grid, deep) in enumerate(((14, 0.0034), (25, 0.0016))):
        f1 = tk.cells(n, tk.make_sites(grid, 713 + k, 0.95), u + wx, v + wy, want=("f1",))["f1"] * F(grid)
        dents += clamp(f1, 0, 0.9) ** 2 * F(deep)
    dents = tk.blur(dents, 0.0010 / px)
    body = tk.spectral(n, 715, 1.7, 6)
    grain = tk.spectral(n, 716, 1.0, 120)
    eaten = smooth(-0.4, 2.6, tk.spectral(n, 717, 1.9, 2, 90) + grain * F(0.22) + tk.spectral(n, 725, 1.3, 30, 600) * F(0.35)) * F(0.85)
    pit, keep, _ = tk.speckles(n, 150, 718, 0.0036, 1.6, 0.2, bend=(wx * F(0.1), wy * F(0.1)))
    pit = pit * (keep < F(0.06) + F(0.75) * eaten)
    bubble = tk.spectral(n, 719, 1.2, 60, 700)
    h = dents + body * F(0.00016) + grain * F(0.00003) + eaten * (F(0.00010) + bubble * F(0.00013)) - pit * F(0.00085)
    proud = smooth(0.0, 0.0005, -tk.cavity(h, 0.006 / px))
    scratch = np.zeros((n, n), F)
    for k, (ax, ay) in enumerate(((1.0, 40.0), (30.0, 1.0))):
        scratch = np.maximum(scratch, smooth(2.4, 3.4, tk.warp(tk.spectral(n, 721 + k, 0.8, 100, None, ax, ay), wx, wy)))
    bare = clamp(proud * smooth(-0.4, 1.4, tk.spectral(n, 723, 1.8, 2, 80)) * F(0.9) + scratch * F(0.5)) * (F(1) - eaten)
    col = tk.ramp(clamp(F(0.5) + body * F(0.12) + grain * F(0.07)), [(0, "#35322f"), (0.5, "#474441"), (1, "#5c5854")])
    col = tk.lay(col, "#837f79", tk.blur(bare, 0.0012 / px) * F(0.5))
    rusty = tk.ramp(clamp(F(0.5) + bubble * F(0.16) + tk.spectral(n, 724, 1.5, 10) * F(0.13)), [(0, "#2e241f"), (0.4, "#403029"), (0.7, "#533e32"), (1, "#6c5140")])
    halo = smooth(-0.35, 0.5, tk.blur(eaten, 0.004 / px) * F(1.4) - F(0.35))
    col = tk.lay(col, "#46362d", halo * F(0.55))
    col = tk.lay(col, rusty, eaten * F(0.72))
    col = tk.tint(col, F(1) - pit * F(0.45))
    dusty = smooth(0.0, 0.0006, tk.cavity(h, 0.004 / px)) * F(0.45)
    col = tk.lay(col, "#a08c72", dusty * F(0.5))
    metal = clamp((F(1) - eaten) * (F(1) - halo * F(0.5)) * F(0.92) - dusty * F(0.5))
    rough = clamp(F(0.56) - bare * F(0.18) + eaten * F(0.34) + halo * F(0.12) + dusty * F(0.2) + grain * F(0.03), 0.28, 0.97)
    w.surface("T_Iron", col, h, m, rough, metal=metal, ao=tk.ambient(h, px, 0.006, 0.9))


# ------------------------------------------------------------------ running

SETS = {"Clay": (clay, 4096), "ClayFar": (clay_far, 2048), "ClayMacro": (clay_macro, 2048), "Dust": (dust, 2048),
        "Stone": (stone, 4096), "Wood": (wood, 4096), "Rock": (rock, 4096), "Canvas": (canvas, 2048),
        "Rope": (rope, 1024), "Iron": (iron, 2048), "Burr": (pieces.burr_textures, 2048),
        "Coal": (lambda w, n: pieces.coal_textures(w, n, False), 2048), "CoalLit": (lambda w, n: pieces.coal_textures(w, n, True), 2048)}


def build(out=OUT, size=4096, only=None):
    """Paints the sets and writes, beside the pictures, one small list per set for the manifest."""
    for name, (fn, full) in SETS.items():
        if only and name not in only:
            continue
        start = time.time()
        w = tk.Writer(out)
        fn(w, max(256, full * size // 4096))
        with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(w.entries, f, indent=1)
        print("%s: %.0f s" % (name, time.time() - start), flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--size", type=int, default=4096)
    p.add_argument("--only", default="")
    p.add_argument("--out", default=OUT)
    a = p.parse_args(argv)
    build(a.out, a.size, [s for s in a.only.split(",") if s])


if __name__ == "__main__":
    main()
