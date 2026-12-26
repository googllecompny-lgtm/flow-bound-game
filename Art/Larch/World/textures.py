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

import texkit as tk  # noqa: E402
from texkit import F, clamp, mix, smooth  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(REPO, "Art", "Export", "Larch", "World", "Textures")

# How many metres one repeat of each texture covers. The meshes carry UVs in metres, so the
# material's Tiling is 1 divided by this number.
METRES = {"Clay": 5.0, "ClayFar": 40.0, "ClayMacro": 34.0, "Dust": 3.0, "Stone": 2.0, "Wood": 1.2,
          "Canvas": 1.0, "Rope": 0.1, "Iron": 0.6, "Rock": 6.0}


# ------------------------------------------------------------------ the lake bed

def clay(w, n):
    m = METRES["Clay"]
    px = m / n
    u, v = tk.coords(n)

    # Cracks never run straight: bend the plane a little before cutting it into plates.
    wx = tk.spectral(n, 11, 2.2, 2, 90) * F(0.0052) + tk.spectral(n, 13, 1.7, 40, 700) * F(0.00065)
    wy = tk.spectral(n, 12, 2.2, 2, 90) * F(0.0052) + tk.spectral(n, 14, 1.7, 40, 700) * F(0.00065)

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
    wa = F(0.0062) * (F(1) + F(0.42) * wander).clip(0.35, 2.2)
    wb = F(0.0034) * clamp(F(0.75) + F(0.6) * wander2 + (vb[..., 2] - F(0.4)), 0, 2.0)
    wc = F(0.0013) * clamp(wander3 * F(0.9) - F(0.25) + (vb[..., 3] - F(0.5)) * F(1.6), 0, 1.7)

    fibre = tk.spectral(n, 34, 1.2, 250)
    ragged = fibre * F(0.0006)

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
    dust_top = F(-0.0168) + drift * F(0.0058) + grain * F(0.00022) + tk.spectral(n, 46, 2.0, 30, 260) * F(0.0007)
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
    col = tk.lay(col, "#584636", deep * F(0.80) * (F(1) - buried * F(0.55)))
    col = tk.lay(col, "#a8967c", buried * F(0.62))
    col = tk.lay(col, "#bcac93", film * F(0.55))
    gv = tk.make_sites(170, 42, 0.8)["value"][:, 3][grit_id]
    stone = tk.ramp(gv, [(0, "#6b5d50"), (0.5, "#96897a"), (0.85, "#b7ab9b"), (1, "#7e5f4c")])
    col = tk.lay(col, stone, smooth(0.05, 0.3, grit) * F(0.85))

    rough = F(0.90) + F(0.05) * film + F(0.05) * buried - F(0.13) * core * (F(1) - film) + tk.spectral(n, 51, 1.4, 20) * F(0.018)
    rough = clamp(rough, 0.68, 0.99)
    ao = tk.ambient(h, px, 0.035, 1.05)
    w.surface("T_Clay", col, h, m, rough, ao=ao)
    lo, hi = -0.024, 0.012
    w.put("T_Clay_H", "mask", tk.pack_mask((h - F(lo)) / F(hi - lo)))


# ------------------------------------------------------------------ running

SETS = {"Clay": (clay, 4096)}


def build(out=OUT, size=4096, only=None):
    """Makes the sets and returns the manifest entries. Entries of sets that are not made this time are kept."""
    listing = os.path.join(out, "textures.json")
    known = {}
    if os.path.isfile(listing):
        with open(listing, encoding="utf-8") as f:
            known = json.load(f)
    for name, (fn, full) in SETS.items():
        if only and name not in only:
            continue
        start = time.time()
        w = tk.Writer(out)
        fn(w, max(256, full * size // 4096))
        known[name] = w.entries
        print("%s: %.0f s" % (name, time.time() - start), flush=True)
        with open(listing, "w", encoding="utf-8") as f:
            json.dump(known, f, indent=1)
    return [e for name in SETS for e in known.get(name, [])]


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
