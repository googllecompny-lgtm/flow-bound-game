"""What the crews left round the yard: windbreaks, a sledge, a hoist, crates, baskets, rope, barrels, a shelter, marker poles;
and what lies about by itself: stones, boulders, dry brush. Blender space, metres, standing on z = 0."""

from __future__ import annotations

import math

import numpy as np

import meshkit as mk
import pieces
from meshkit import TAU, beam, fbm, frame, lashing, noise, norm, pole, rng, rope, rot, tube, wrap
from meshkit import smooth as st

WOOD, CANVAS, PATCH, IRON = "MI_Wood", "MI_Canvas", "MI_CanvasPatch", "MI_Iron"


def bar(geo, path, wide, high, mat=WOOD, seed=0, square=7.0, step=0.04, up=(0, 0, 1), taper=None):
    """A squared timber that follows a curve (runners, staves, handles)."""
    path = mk.resample(path, step)
    t = np.linspace(0, 1, len(path))
    k = np.ones(len(path)) if taper is None else taper(t)
    sides = 24
    # Points round a rounded rectangle, spread evenly by angle.
    r = rng(seed, 70)
    off = r.random(3) * 20

    def radius(ang, dist):
        c, s = np.abs(np.cos(ang)) / (wide / 2), np.abs(np.sin(ang)) / (high / 2)
        base = (c ** square + s ** square) ** (-1 / square)
        a = np.broadcast_to(ang, (len(path), sides + 1)) % TAU
        d = np.broadcast_to(dist, a.shape)
        p = np.stack([np.cos(a) * 0.3, np.sin(a) * 0.3, d], -1).reshape(-1, 3) + off
        return base * k[:, None] * (1 + 0.035 * fbm(p, (4, 4, 3), seed, 3).reshape(a.shape))
    tube(geo, path, radius, sides, mat, (2 * (wide + high), 0.5), up=up, uv_off=tuple(r.random(2) * 5), sharp=50)
    return path


def peg(geo, at, seed, lean=(0.25, 0.1), high=0.34, r=0.022):
    d = norm([lean[0], lean[1], 1])
    pole(geo, np.asarray(at) - d * 0.18, np.asarray(at) + d * high, r * 1.05, r, seed, sides=10, step=0.05, knots=1)


def panel(geo, corners, size, seed, ties, wind=(0, 5, 0), cells=0.058, torn=None, patches=2, sag=1.0, mat=CANVAS, stiff=1.0, uv_turn=False, steps=240):
    """A canvas stretched between four corners (bottom left, bottom right, top right, top left) and tied along its edges.
    ties: list of (u, v, target or None); u, v 0..1 across and up. torn: a set of ties that have given way."""
    w, h = size
    cols, rows = int(round(w / cells)) + 1, int(round(h / cells)) + 1
    u, v = np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows))
    bl, br, tr, tl = (np.asarray(c, float) for c in corners)
    base = (bl * ((1 - u) * (1 - v))[..., None] + br * (u * (1 - v))[..., None] + tr * (u * v)[..., None] + tl * ((1 - u) * v)[..., None])
    # As sewn: a flat rectangle of the true size, standing where the frame is.
    ex, ey = norm((br - bl) + (tr - tl)), None
    ey = norm((tl - bl) + (tr - br))
    mid = base.mean((0, 1))
    start = mid + ((u - 0.5) * w)[..., None] * ex + ((v - 0.5) * h)[..., None] * ey
    nrm = norm(np.cross(ex, ey))
    start = start + nrm * (0.01 * fbm(start.reshape(-1, 3), 3, seed, 2).reshape(u.shape))[..., None]
    pins = {}
    r = rng(seed, 71)
    for a, b, target in ties:
        j, i = int(round(a * (cols - 1))), int(round(b * (rows - 1)))
        t = base[i, j] if target is None else np.asarray(target, float)
        pins[(i, j)] = t + (r.random(3) - 0.5) * 0.02
    p = mk.hang_cloth(rows, cols, start, pins, wind=wind, seed=seed, stiff=stiff, slack=sag, steps=steps)
    p = mk.refine(p, 1)
    mk.sheet(geo, p, (w, h), mat, uv_off=tuple(r.random(2) * 3), turn=uv_turn, hem=0.0075)
    # Patches: squares of other cloth that follow the sheet, with visible stitches.
    R, C = p.shape[:2]
    n = norm(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
    for k in range(patches):
        pw, ph = r.uniform(0.22, 0.5), r.uniform(0.2, 0.42)
        a0, b0 = r.uniform(0.08, 0.92 - pw / w), r.uniform(0.08, max(0.1, 0.92 - ph / h))
        m1, m2 = int(pw / 0.03) + 2, int(ph / 0.03) + 2
        uu, vv = np.meshgrid(np.linspace(a0, a0 + pw / w, m1), np.linspace(b0, b0 + ph / h, m2))
        lean = r.uniform(-0.12, 0.12)
        uu, vv = uu + (vv - b0) * lean, vv + (uu - a0) * lean * 0.7

        def at(field, uu, vv):
            x, y = np.clip(uu, 0, 0.999) * (C - 1), np.clip(vv, 0, 0.999) * (R - 1)
            i, j = np.floor(y).astype(int), np.floor(x).astype(int)
            fx, fy = (x - j)[..., None], (y - i)[..., None]
            return (field[i, j] * (1 - fx) + field[i, j + 1] * fx) * (1 - fy) + (field[i + 1, j] * (1 - fx) + field[i + 1, j + 1] * fx) * fy
        for side in (1, -1):
            q = at(p, uu, vv) + at(n, uu, vv) * side * 0.0042
            mk_uv = np.stack([(uu - a0) * w, (vv - b0) * h], -1).reshape(-1, 2) + r.random(2) * 0.4
            geo.add(q.reshape(-1, 3), mk.grid_faces(m2, m1, flip=side < 0), mk_uv, PATCH, 180)
            edge = []
            for t in np.arange(0.012, pw, 0.026):
                edge += [(t / pw, 0.0, 0), (t / pw, 1.0, 0)]
            for t in np.arange(0.012, ph, 0.026):
                edge += [(0.0, t / ph, 1), (1.0, t / ph, 1)]
            for eu, ev, up in edge:
                ins = 0.010
                du, dv = (0, ins if ev < 0.5 else -ins) if not up else (ins if eu < 0.5 else -ins, 0)
                pts = []
                for q_ in (-0.7, 0.25, 1.2):
                    a = a0 + eu * pw / w + du * q_ / w
                    b = b0 + ev * ph / h + dv * q_ / h
                    a, b = a + (b - b0) * lean, b + (a - a0) * lean * 0.7
                    lift = 0.0052 + 0.0022 * (q_ == 0.25)
                    pts.append(at(p, np.array(a), np.array(b)) + at(n, np.array(a), np.array(b)) * side * lift)
                tube(geo, np.array(pts), 0.0016, 4, "MI_Rope", (0.2, 8), caps=False, sharp=180)
    return p


def tie_loops(geo, p, ties, bars, seed, r=0.0055):
    """Short rope loops from the edge of a sheet round the nearest bar. bars: list of (point, direction, radius)."""
    R, C = p.shape[:2]
    g = rng(seed, 72)
    for a, b, _ in ties:
        i, j = int(round(b * (R - 1))), int(round(a * (C - 1)))
        q = p[i, j]
        best = min(bars, key=lambda c: np.linalg.norm(np.cross(q - c[0], norm(c[1]))))
        o, d, rad = np.asarray(best[0], float), norm(best[1]), best[2]
        foot = o + d * ((q - o) @ d)
        out = q - foot
        ln = np.linalg.norm(out)
        if ln < 1e-4:
            continue
        out = out / ln
        side = np.cross(d, out)
        reach = max(ln, rad + 0.012)
        pts = []
        for th in np.linspace(0, TAU, 11)[:-1]:
            c, s = math.cos(th), math.sin(th)
            x = (rad + r * 1.2) * c if c < 0.3 else (reach + 0.012) * c
            pts.append(foot + out * x + side * (rad + r * 1.2) * s * (1 if c < 0.55 else 0.55) + d * (0.010 * math.sin(th * 2 + g.random())))
        rope(geo, pts, r, sides=9, per_turn=8, closed=True)
        # The knot and its two short ends.
        k = foot + out * (reach + 0.010)
        for sgn in (-1, 1):
            e = [k, k + side * sgn * 0.012 + out * 0.008, k + side * sgn * 0.022 + np.array([0, 0, -0.022]) + out * 0.010,
                 k + side * sgn * 0.026 + np.array([0, 0, -0.055 - 0.03 * g.random()]) + out * 0.006]
            rope(geo, e, r * 0.9, sides=8, per_turn=8)


def edge_ties(nx, ny, skip=()):
    t = [(i / nx, 1.0, None) for i in range(nx + 1)] + [(i / nx, 0.0, None) for i in range(nx + 1)]
    t += [(0.0, i / ny, None) for i in range(1, ny)] + [(1.0, i / ny, None) for i in range(1, ny)]
    return [q for k, q in enumerate(t) if k not in skip]


# ------------------------------------------------------------------ windbreaks

def windbreak(kind):
    """A frame of two stout posts, two rails and a back stay, with a canvas tied into it. B has lost some ties, C is low and long."""
    geo = mk.Geo()
    seed = 600 + "ABC".index(kind) * 20
    W, H = {"A": (3.0, 2.15), "B": (2.6, 2.4), "C": (3.6, 1.35)}[kind]
    low, high = 0.22, H - 0.10
    posts = []
    for k, x in enumerate((-W / 2, W / 2)):
        g = rng(seed, k)
        top = np.array([x + g.uniform(-0.05, 0.05), g.uniform(-0.03, 0.03), H + g.uniform(0.12, 0.35)])
        pole(geo, (x, 0, -0.35), top, 0.066, 0.052, seed + k, sides=18, knots=6)
        posts.append((np.array([x, 0, 0.0]), top - [x, 0, 0], 0.058))
        # Back stay down to a peg.
        foot = np.array([x + g.uniform(-0.1, 0.1), 0.95 + 0.25 * g.random(), -0.10])
        pole(geo, foot, (x + 0.02, 0.075, H * 0.80), 0.040, 0.032, seed + 4 + k, sides=14, knots=3)
        lashing(geo, (x + 0.01, 0.045, H * 0.77), (0, 0, 1), norm([0, -0.6, 1]), 0.055, 0.034, seed + 6 + k, turns=3)
        peg(geo, foot + [0.05, 0.06, 0.10], seed + 8 + k, lean=(0.05, 0.5))
    rails = []
    for k, z in enumerate((low, high)):
        a, b = np.array([-W / 2 - 0.16, -0.085, z + 0.02]), np.array([W / 2 + 0.18, -0.085, z - 0.03 * k])
        pole(geo, a, b, 0.043, 0.036, seed + 10 + k, sides=16, knots=5)
        rails.append((a, b - a, 0.042))
        for x in (-W / 2, W / 2):
            lashing(geo, (x, -0.045, z), (1, 0, 0), (0, 0, 1), 0.042, 0.060, seed + 12 + k * 3 + int(x > 0), turns=4)
    y = -0.10
    cw, ch = W - 0.22, high - low - 0.14
    corners = [(-cw / 2, y, low + 0.07), (cw / 2, y, low + 0.07), (cw / 2, y, high - 0.07), (-cw / 2, y, high - 0.07)]
    if kind == "B":
        ties = [(0.0, 1.0, None), (0.2, 1.0, None), (0.4, 1.0, None), (0.6, 1.0, None), (0.8, 1.0, None), (0.0, 0.66, None), (0.0, 0.33, None), (0.0, 0.0, None), (0.2, 0.0, None)]
        p = panel(geo, corners, (cw, ch), seed, ties, wind=(2.0, 6.5, 0), patches=3, sag=1.0)
    else:
        ties = edge_ties(5 if kind == "A" else 6, 3 if kind == "A" else 2, () if kind == "A" else (9,))
        p = panel(geo, corners, (cw * 1.02, ch * 1.03), seed, ties, wind=(0, 7, 0), patches=3 if kind == "A" else 2)
    side_bars = [(np.array([x, -0.02, 0]), np.array([0, 0, 1.0]), 0.060) for x in (-W / 2, W / 2)]
    for a, b, t in ties:
        bars = [rails[1]] if b > 0.99 else [rails[0]] if b < 0.01 else [side_bars[0] if a < 0.5 else side_bars[1]]
        tie_loops(geo, p, [(a, b, t)], bars, seed + int(a * 50 + b * 700))
    geo.hull_box((-W / 2 - 0.1, -0.16, 0), (W / 2 + 0.1, 0.10, H))
    return geo


def hurdle():
    """A woven fence panel: springy rods in and out between stakes."""
    geo = mk.Geo()
    W, H, n = 2.4, 1.05, 9
    r = rng(650)
    xs = np.linspace(-W / 2, W / 2, n) + (r.random(n) - 0.5) * 0.03
    for k, x in enumerate(xs):
        pole(geo, (x, 0, -0.25), (x + r.uniform(-.03, .03), r.uniform(-.02, .02), H + r.uniform(0.03, 0.16)), 0.021, 0.016, 651 + k, sides=10, knots=2)
    z = 0.05
    row = 0
    while z < H - 0.02:
        rad = r.uniform(0.0085, 0.0135)
        x = np.linspace(-W / 2 - r.uniform(0.02, 0.09), W / 2 + r.uniform(0.02, 0.09), 60)
        s = 1 if row % 2 else -1
        y = s * np.cos((x + W / 2) / (W / (n - 1)) * math.pi) * (0.020 + rad)
        zz = z + 0.012 * noise(np.stack([x * 0 + row, x, x * 0], -1), 2.2, 660) + 0.02 * np.sin(x * 1.1 + row * 0.2)
        a = np.linspace(1.1, 0.72, len(x))[:: 1 if row % 3 else -1]
        tube(geo, np.stack([x, y, zz], -1), rad * a, 7, WOOD if row % 5 else "MI_Brush", (TAU * rad, 0.5), uv_off=tuple(r.random(2) * 5), sharp=80)
        z += rad * 1.95 + r.uniform(0, 0.004)
        row += 1
    geo.hull_box((-W / 2, -0.06, 0), (W / 2, 0.06, H))
    return geo


# ------------------------------------------------------------------ lumps, crates, baskets

def lump(size, seed, coal=True):
    """A dead piece as it is gathered: no glow. Uses the coal's own shape and picture."""
    geo = pieces.coal_mesh(False, 26)
    v = geo.v[0]
    v = v @ rot(rng(seed, 73).standard_normal(3), 360 * rng(seed, 74).random()).T
    v = v * (size / 0.34) * (1 + (rng(seed, 75).random(3) - 0.5) * 0.35)
    geo.v[0] = v
    geo.m[0] = ("MI_CoalDead", geo.m[0][1])
    return geo


def drop(geo, part, at, bury=0.02):
    p = part.points()
    geo.merge(part, None, np.array([at[0], at[1], at[2] - p[:, 2].min() - bury]))


def settle(geo, part, at, bury=0.012, cell=0.025):
    """Lowers a part at (x, y) until it touches what is already there. at: x, y and the lowest floor allowed."""
    p = part.points() + [at[0], at[1], 0]
    q = geo.points()
    lo = p[:, :2].min(0) - cell

    def key(a):
        k = np.floor((a[:, :2] - lo) / cell).astype(np.int64)
        return k[:, 0] * 4096 + k[:, 1], (k >= 0).all(1) & (k < 4096).all(1)
    kq, ok = key(q)
    top = {}
    order = np.argsort(q[:, 2])
    for i in order[ok[order]]:
        top[kq[i]] = q[i, 2]                                 # the highest point of every small square wins
    kp, _ = key(p)
    under = {}
    for i in np.argsort(-p[:, 2]):
        under[kp[i]] = p[i, 2]
    need = max([top.get(k, at[2]) - z for k, z in under.items()] + [at[2] - p[:, 2].min()])
    geo.merge(part, None, (at[0], at[1], need - bury))


def husk(size, seed):
    geo = mk.Geo()
    for k in range(pieces.VALVES):
        geo.merge(pieces.valve(k, 61, 0.045, True))
    geo.merge(geo_core())
    geo = pieces.fit(geo, size)
    m = rot(rng(seed, 76).standard_normal(3), 360 * rng(seed, 77).random())
    geo.v = [v @ m.T for v in geo.v]
    geo.m = [("MI_BurrDead", k) for _, k in geo.m]
    return geo


def geo_core():
    g = mk.Geo()
    v, f = mk.ball(8)
    g.add(v * 0.084 * np.array([1, 1, 1.12]), f, pieces.atlas(pieces.SHELL_ROWS, v[f][:, :, 0], v[f][:, :, 2] * 0.4 + 0.5), "MI_Burr", 70)
    return g


def crate(kind):
    """A: closed, iron at the corners. B: open, with lumps in it."""
    geo = mk.Geo()
    seed = 700 + "AB".index(kind) * 40
    r = rng(seed)
    L, W, H = (0.95, 0.62, 0.56) if kind == "A" else (0.80, 0.62, 0.44)
    t = 0.022
    k = 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            beam(geo, (sx * (L / 2 - 0.045), sy * (W / 2 - 0.045), 0.012), (sx * (L / 2 - 0.045), sy * (W / 2 - 0.045), H - 0.012), 0.05, 0.05, seed + k, step=0.05, bevel=0.005)
            k += 1
    n = 4 if kind == "A" else 3
    for i in range(n):
        z = 0.035 + (H - 0.05) * (i + 0.5) / n
        h = (H - 0.05) / n - r.uniform(0.006, 0.016)
        for sy in (-1, 1):
            j = r.uniform(-0.008, 0.008, 2)
            beam(geo, (-L / 2 + j[0], sy * (W / 2 - t / 2), z), (L / 2 + j[1], sy * (W / 2 - t / 2), z + r.uniform(-.004, .004)), t, h, seed + 10 + k, step=0.04, bevel=0.004)
            k += 1
        for sx in (-1, 1):
            beam(geo, (sx * (L / 2 - t / 2 - 0.004), -W / 2 + t, z), (sx * (L / 2 - t / 2 - 0.004), W / 2 - t, z + r.uniform(-.004, .004)), t, h, seed + 10 + k, step=0.04, bevel=0.004)
            k += 1
    for i in range(4):
        y = -W / 2 + W * (i + 0.5) / 4
        beam(geo, (-L / 2 + 0.02, y, 0.022), (L / 2 - 0.02, y, 0.022), W / 4 - 0.01, 0.022, seed + 30 + i, step=0.06, bevel=0.004)
    if kind == "A":
        for i in range(4):
            y = -W / 2 + W * (i + 0.5) / 4
            beam(geo, (-L / 2 - 0.012 + r.uniform(-.006, .006), y, H + 0.004), (L / 2 + 0.012 + r.uniform(-.006, .006), y, H + 0.004 + r.uniform(-.004, .004)), W / 4 - r.uniform(0.005, 0.012), 0.024, seed + 50 + i, step=0.04, bevel=0.004)
        for x in (-L * 0.32, L * 0.32):
            beam(geo, (x, -W / 2 - 0.004, H + 0.026), (x, W / 2 + 0.004, H + 0.026), 0.06, 0.02, seed + 60 + int(x > 0), step=0.05, bevel=0.004)
        for sx in (-1, 1):
            x = sx * L * 0.30
            for sy in (-1, 1):
                v, f, s, fl = mk.solid_box((0.042, 0.005, H * 0.92), 0.0015, (0.02, 0.01, 0.03))
                v[:, 1] += 0.0016 * noise(v + sx * 3 + sy, 9, seed)
                geo.add(v + [x, sy * (W / 2 + 0.0035), H * 0.5], f, mk.box_uv(fl, s, along=2, offset=r.random(2)), IRON, 40)
                for z in np.linspace(0.08, H - 0.08, n):
                    c = np.array([x, sy * (W / 2 + 0.004), z])
                    d = np.array([0, sy, 0.0])
                    tube(geo, np.array([c, c + d * 0.005, c + d * 0.0075, c + d * 0.008]), np.array([0.009, 0.0085, 0.005, 0.002]), 9, IRON, (0.05, 1))
        for sx in (-1, 1):                                   # rope handles
            c = np.array([sx * (L / 2 + 0.004), 0, H * 0.70])
            rope(geo, [c + [0, -0.11, 0.02], c + [sx * 0.03, -0.10, 0.0], c + [sx * 0.05, -0.05, -0.055], c + [sx * 0.05, 0.05, -0.058], c + [sx * 0.03, 0.10, 0.0], c + [0, 0.11, 0.02]], 0.010, sides=12)
        geo.hull_box((-L / 2, -W / 2, 0), (L / 2, W / 2, H + 0.03))
    else:
        for i, (x, y, z, s) in enumerate(((-0.19, 0.08, 0.035, 0.34), (0.18, -0.09, 0.035, 0.35), (0.16, 0.13, 0.035, 0.28), (-0.16, -0.14, 0.04, 0.27),
                                          (-0.02, 0.02, 0.17, 0.34), (0.21, 0.02, 0.215, 0.26), (-0.22, -0.03, 0.225, 0.25))):
            drop(geo, lump(s, 760 + i), (x, y, z), 0)
        geo.hull_box((-L / 2, -W / 2, 0), (L / 2, W / 2, H + 0.05))
    return geo


def basket(kind):
    """Woven from split rods. A is deep and holds husks, B is shallow and empty but for one."""
    geo = mk.Geo()
    seed = 800 + "AB".index(kind) * 30
    r = rng(seed)
    r0, r1, H = (0.20, 0.285, 0.42) if kind == "A" else (0.26, 0.36, 0.22)
    stakes = 26
    zz = np.linspace(0, 1, 10)

    def rad(t):
        return r0 + (r1 - r0) * np.sin(np.clip(t, 0, 1.05) * math.pi / 2) ** 0.85

    def lean(z, th):
        return 0.012 * np.sin(th + 1) * z / H
    for k in range(stakes):
        a = k / stakes * TAU
        p = np.stack([rad(zz) * math.cos(a), rad(zz) * math.sin(a), zz * H], -1)
        tube(geo, p, 0.0062, 6, "MI_Brush", (0.04, 0.5), uv_off=(r.random() * 5, r.random() * 5), sharp=90)
    th = np.linspace(0, TAU, stakes * 5, endpoint=False)
    z, row = 0.012, 0
    while z < H - 0.02:
        b = r.uniform(0.0060, 0.0080)
        phase = math.pi * (row % 2)
        q = rad(z / H) + 0.0085 * np.cos(th * stakes / 2 + phase)
        wav = 0.003 * np.sin(th * 3 + row) + lean(z, th)
        tube(geo, np.stack([q * np.cos(th), q * np.sin(th), z + wav], -1), b, 6, WOOD if row % 4 == 1 else "MI_Brush", (0.05, 0.5), closed=True, uv_off=(r.random() * 5, r.random() * 5), sharp=90)
        z += b * 1.9
        row += 1
    for k in range(3):                                      # the rolled rim
        a2 = th * 9 + k * TAU / 3
        q = r1 + 0.010 * np.cos(a2)
        tube(geo, np.stack([q * np.cos(th), q * np.sin(th), H - 0.012 + 0.010 * np.sin(a2) + lean(H, th)], -1), 0.0085, 7, "MI_Brush", (0.06, 0.5), closed=True, uv_off=(r.random() * 5, 0), sharp=90)
    bottom = np.linspace(0, TAU, 40, endpoint=False)
    disc = np.vstack([np.stack([r0 * 0.99 * np.cos(bottom), r0 * 0.99 * np.sin(bottom), bottom * 0 + 0.02], -1), [[0, 0, 0.02]]])
    geo.add(disc, np.stack([np.arange(40), (np.arange(40) + 1) % 40, np.full(40, 40)], -1), disc[:, :2], "MI_Brush", 30)
    for s in (-1, 1):
        a = np.linspace(-0.42, 0.42, 9)
        p = np.stack([s * (r1 + 0.012) * np.cos(a), (r1 + 0.012) * np.sin(a), H - 0.03 + 0.11 * np.cos(a / 0.42 * math.pi / 2)], -1)
        rope(geo, p, 0.010, sides=12)
    if kind == "A":
        for i, (x, y, h) in enumerate(((0.09, 0.05, 0.13), (-0.10, 0.06, 0.14), (0.01, -0.12, 0.13), (0.03, 0.02, 0.255))):
            drop(geo, husk(0.27, 830 + i), (x, y, h), 0)
    else:
        drop(geo, husk(0.27, 836), (0.05, 0.02, 0.03), 0)
    n = 10
    ring = np.arange(n) / n * TAU
    geo.hull_points(np.concatenate([np.stack([r0 * np.cos(ring), r0 * np.sin(ring), ring * 0], -1), np.stack([r1 * np.cos(ring), r1 * np.sin(ring), ring * 0 + H], -1)]))
    return geo


def rope_coil(kind):
    """A heavy rope laid down in rings, the last turn slipping off."""
    geo = mk.Geo()
    r = rng(850 + "AB".index(kind))
    pts = []
    size, loops, rad = (0.33, 15, 0.0165) if kind == "A" else (0.24, 9, 0.0125)
    per = 22
    layer_loops = 5
    for i in range(loops * per):
        a = i / per * TAU
        l = i / per
        layer = int(l // layer_loops)
        x = (l % layer_loops) / layer_loops
        q = size - rad * 2.05 * (x if layer % 2 == 0 else 1 - x) * layer_loops * 0.92
        wob = 0.022 * noise(np.array([[math.cos(a) * 1.2 + l * 0.35, math.sin(a) * 1.2, l * 0.21]]), 1.0, 851)[0]
        pts.append([(q + wob) * math.cos(a) * 1.06, (q + wob * 0.7) * math.sin(a), rad * (0.9 + 1.72 * layer) + 0.004 * math.sin(a * 3 + l)])
    a = loops * TAU
    end = np.array(pts[-1])
    out = np.array([math.cos(a), math.sin(a), 0])
    tang = np.array([-math.sin(a), math.cos(a), 0])
    for k in range(1, 11):
        t = k / 10
        q = end + tang * (0.10 * k) + out * (0.10 * k * t) + np.array([0, 0.03 * math.sin(k), 0])
        q[2] = max(rad * 0.85, end[2] * (1 - st(0.0, 0.42, t)))
        pts.append(q)
    rope(geo, pts, rad, sides=14, per_turn=12)
    geo.hull_box((-size, -size, 0), (size, size, rad * 6))
    return geo


def barrel(kind="A"):
    """A water barrel of sixteen staves with three hoops and a lid; the dipper hangs on its rim."""
    geo = mk.Geo()
    seed = 870
    r = rng(seed)
    H, rm, re, n = 0.86, 0.315, 0.262, 16
    z = np.linspace(0, H, 24)

    def R(z):
        return re + (rm - re) * (1 - ((z - H / 2) / (H / 2)) ** 2)
    for k in range(n):
        a = k / n * TAU
        half = math.pi / n * (1 - 0.010 - 0.012 * r.random())
        push = r.uniform(-0.003, 0.003)
        top = r.uniform(-0.006, 0.006)
        cols = 7
        x = np.linspace(-half, half, cols)
        zz = np.clip(z + top * (z / H), 0, None)
        outer = np.stack([np.outer(R(z) + push, np.cos(a + x)), np.outer(R(z) + push, np.sin(a + x)), np.repeat(zz[:, None], cols, 1)], -1)
        lipx = 1 - 0.0045 * (np.abs(np.linspace(-1, 1, cols)) > 0.95)
        outer[..., :2] *= lipx[None, :, None]
        p = outer.reshape(-1, 3)
        outer[..., :2] *= (1 + 0.006 * fbm(p + k * 3, (8, 8, 2.5), seed + k, 3)).reshape(outer.shape[:2])[..., None]
        inner = outer * [0.92, 0.92, 1]
        uv = np.stack([np.broadcast_to((x + a) * rm, (24, cols)) + k * 0.37, np.repeat(z[:, None] * 0.5, cols, 1) + r.random() * 3], -1)
        geo.add(outer.reshape(-1, 3), mk.grid_faces(24, cols), uv.reshape(-1, 2), WOOD, 45)
        geo.add(inner.reshape(-1, 3), mk.grid_faces(24, cols, flip=True), uv.reshape(-1, 2), WOOD, 45)
        ro = np.concatenate([outer[:, 0], outer[-1, 1:], outer[-2::-1, -1], outer[0, -2:0:-1]])
        ri = np.concatenate([inner[:, 0], inner[-1, 1:], inner[-2::-1, -1], inner[0, -2:0:-1]])
        m = len(ro)
        f = mk.grid_faces(2, m, wrap=True)
        geo.add(np.concatenate([ro, ri]), f, np.stack([np.tile(np.arange(m) * 0.03, 2), np.repeat([0, 0.025], m)], -1), WOOD, 45)
    for zc, w in ((0.09, 0.040), (0.30, 0.034), (H - 0.30, 0.034), (H - 0.09, 0.040)):
        th = np.linspace(0, TAU, 65)
        zs = np.array([-w / 2, -w / 2 * 0.8, w / 2 * 0.8, w / 2])
        off = np.array([0.0005, 0.0045, 0.0045, 0.0005])
        rr = (R(zc + zs) + off + 0.002)[:, None] + 0.0012 * np.sin(th * 5 + zc * 30)[None, :]
        rr[:, -1] = rr[:, 0]
        p = np.stack([rr * np.cos(th), rr * np.sin(th), np.repeat((zc + zs)[:, None], 65, 1) + 0.004 * np.sin(th + zc * 9)], -1)
        uv = np.stack([np.repeat((zs + zc)[:, None], 65, 1), np.broadcast_to(th * rm, (4, 65))], -1)
        geo.add(p.reshape(-1, 3), mk.grid_faces(4, 65), uv.reshape(-1, 2), IRON, 40)
    for k in range(4):                                       # the lid, a little askew
        w = 2 * re * 0.86 / 4
        y = -re * 0.86 + w * (k + 0.5)
        half = math.sqrt(max(0.001, (re * 0.90) ** 2 - y * y))
        beam(geo, np.array([-half, y, H - 0.030]), np.array([half, y, H - 0.026]), w - 0.006, 0.022, seed + 40 + k, step=0.05, bevel=0.004)
    beam(geo, (-0.03, -re * 0.70, H - 0.010), (0.03, re * 0.70, H - 0.010), 0.05, 0.022, seed + 50, step=0.05, bevel=0.004)
    n = 12
    ring = np.arange(n) / n * TAU
    geo.hull_points(np.concatenate([np.stack([q * np.cos(ring), q * np.sin(ring), ring * 0 + zz], -1) for q, zz in ((re, 0), (rm, H * 0.35), (rm, H * 0.65), (re, H))]))
    return geo


# ------------------------------------------------------------------ heavy gear

def sledge():
    """A hauling sledge: two runners shod with iron, a slatted deck, three lumps roped down, the hauling line on the ground."""
    geo = mk.Geo()
    seed = 900
    r = rng(seed)
    for k, y in enumerate((-0.42, 0.42)):
        path = [(-1.30, y, 0.075), (-0.7, y, 0.070), (0.0, y, 0.070), (0.7, y, 0.072), (1.05, y, 0.095), (1.32, y, 0.20), (1.50, y, 0.40), (1.56, y, 0.52)]
        bar(geo, path, 0.13, 0.075, seed=seed + k, up=(0, 0, 1))
        shoe = [(p[0] + 0.004, y, p[2] - 0.060) if i < 4 else (p[0] + 0.030 * (i - 3) / 2.2 + 0.01, y, p[2] - 0.050 + 0.007 * i) for i, p in enumerate(path[:7])]
        bar(geo, shoe, 0.012, 0.070, mat=IRON, seed=seed + 5 + k)
    for i, x in enumerate((-1.12, -0.55, 0.02, 0.60, 1.0)):
        beam(geo, (x, -0.56, 0.185), (x + r.uniform(-.02, .02), 0.56, 0.185), 0.085, 0.085, seed + 10 + i, step=0.05)
        for y in (-0.42, 0.42):
            lashing(geo, (x, y, 0.155), (1, 0, 0), (0, 1, 0), 0.050, 0.055, seed + 20 + i * 2 + int(y > 0), r=0.0075, turns=2)
    beam(geo, (1.50, -0.60, 0.50), (1.50, 0.60, 0.50), 0.075, 0.075, seed + 16, step=0.05)
    for i in range(6):
        y = -0.44 + 0.176 * i
        beam(geo, (-1.24 + r.uniform(-.04, .04), y, 0.242), (1.10 + r.uniform(-.05, .05), y, 0.242), 0.150 - r.uniform(0, 0.014), 0.028, seed + 40 + i, step=0.045, bevel=0.004)
    load = mk.Geo()
    spots = [((-0.62, 0.05, 0.255), 0.78, 911), ((0.12, -0.10, 0.255), 0.70, 912), ((0.68, 0.14, 0.255), 0.52, 913), ((-0.22, 0.24, 0.62), 0.46, 914)]
    for at, size, sd in spots[:3]:
        drop(load, lump(size, sd), at, 0.02)
    settle(load, lump(spots[3][1], spots[3][2]), (-0.27, 0.05, 0.255), 0.03)
    geo.merge(load)
    top = load.points()
    # Ropes thrown over the load: each follows the highest point below it, pulled a little straight.
    for i, (x0, x1) in enumerate(((-0.78, -0.50), (-0.30, -0.42), (0.16, 0.05), (0.70, 0.62))):
        ys = np.linspace(-0.60, 0.60, 25)
        prof = []
        for y in ys:
            x = x0 + (x1 - x0) * (y + 0.6) / 1.2
            m = (np.abs(top[:, 0] - x) < 0.05) & (np.abs(top[:, 1] - y) < 0.05)
            prof.append(max(0.262, float(top[m][:, 2].max()) + 0.012 if m.any() else 0.0))
        prof = np.array(prof)
        hull = prof.copy()
        for a in range(25):                                   # upper outline without dips
            for b in range(a + 2, 25):
                t = np.arange(a, b + 1)
                line_ = prof[a] + (prof[b] - prof[a]) * (t - a) / (b - a)
                hull[a:b + 1] = np.maximum(hull[a:b + 1], line_)
        z = hull * 0.75 + prof * 0.25
        pts = [(x0, -0.60, 0.14)] + [(x0 + (x1 - x0) * (y + 0.6) / 1.2, y, zz) for y, zz in zip(ys, z)] + [(x1, 0.60, 0.14)]
        rope(geo, pts, 0.0105, sides=12, per_turn=10)
    line_ = [(1.50, -0.30, 0.53), (1.56, -0.28, 0.50), (1.70, -0.25, 0.30), (1.90, -0.15, 0.06), (2.2, 0.0, 0.016), (2.6, 0.35, 0.016), (2.75, 0.75, 0.016), (2.45, 1.0, 0.017), (2.2, 0.7, 0.030), (2.5, 0.42, 0.036), (2.9, 0.5, 0.016), (3.3, 0.2, 0.015)]
    rope(geo, line_, 0.0125, sides=14, per_turn=12)
    line_ = [(1.50, 0.32, 0.53), (1.57, 0.31, 0.50), (1.68, 0.36, 0.25), (1.85, 0.5, 0.03), (2.05, 0.9, 0.016), (1.9, 1.35, 0.016), (1.5, 1.5, 0.015)]
    rope(geo, line_, 0.0125, sides=14, per_turn=12)
    for y in (-0.31, 0.31):
        wrap(geo, (1.50, y, 0.50), (0, 1, 0), 0.040, seed + int(y * 100), r=0.0125, turns=3)
    geo.hull_box((-1.3, -0.56, 0), (1.55, 0.56, 0.30))
    geo.hull_box((-1.0, -0.42, 0.28), (0.92, 0.42, 0.72))
    return geo


def hook(geo, at, size=0.16, seed=0):
    a = np.linspace(math.radians(95), math.radians(-215), 26)
    c = np.asarray(at) + [0, 0, -size * 1.05]
    curve = np.stack([np.cos(a) * size * 0.5, a * 0, np.sin(a) * size * 0.5], -1) + c
    path = np.vstack([[np.asarray(at) + [0, 0, 0.0], np.asarray(at) + [0, 0, -size * 0.28]], curve[2:]])
    path = mk.resample(path, 0.012)
    t = np.linspace(0, 1, len(path))
    tube(geo, path, size * (0.070 + 0.055 * np.sin(np.clip(t * 1.25, 0, 1) * math.pi)) * (1 - 0.72 * st(0.86, 1, t)), 12, IRON, (0.12, 1), sharp=60)
    ring = np.linspace(0, TAU, 20, endpoint=False)
    tube(geo, np.stack([np.cos(ring) * 0 + at[0], at[1] + np.cos(ring) * 0.032, at[2] + 0.028 + np.sin(ring) * 0.032], -1), 0.009, 9, IRON, (0.06, 1), closed=True)


def hoist():
    """Three poles lashed at the head, a block, a chain and a hook; a lump hangs in a sling a hand above the ground."""
    geo = mk.Geo()
    seed = 950
    top = np.array([0, 0, 4.35])
    feet = [np.array([1.55 * math.cos(a), 1.55 * math.sin(a), -0.12]) for a in (0.35, 0.35 + TAU / 3 + 0.1, 0.35 + 2 * TAU / 3 - 0.06)]
    for k, f in enumerate(feet):
        d = norm(top - f)
        side = norm(np.cross(d, [0, 0, 1])) * 0.060
        pole(geo, f, top + d * (0.42 + 0.12 * k) + side, 0.078, 0.055, seed + k, sides=20, knots=8, bow=0.008)
        wrap(geo, f + d * 0.55, d, 0.074, seed + 10 + k, r=0.008, turns=4)
    for k in range(3):
        wrap(geo, top + [0, 0, 0.03 + 0.075 * k], (0.12 * (k - 1), 0.1 * (k - 1), 1), 0.128 - 0.004 * k, seed + 20 + k, r=0.0125, turns=3)
    # Block: two cheeks, a sheave, an iron strap.
    c = np.array([0, 0, 3.78])
    rope(geo, [top + [0.05, 0, -0.02], top + [0.10, 0.02, -0.22], c + [0.02, 0, 0.18], c + [-0.02, 0, 0.18], top + [-0.10, -0.02, -0.22], top + [-0.05, 0, -0.02]], 0.0125, sides=12)
    for s in (-1, 1):
        v, f, sd, fl = mk.solid_box((0.16, 0.035, 0.27), 0.012, 0.015)
        k = np.abs(v[:, 2]) / 0.135
        v[:, 0] *= np.sqrt(np.clip(1.02 - 0.55 * k ** 2, 0.2, 1))
        geo.add(v + c + [0, s * 0.048, 0], f, mk.box_uv(fl, sd, along=2, offset=(s, 0.3)) * [1, 0.5], WOOD, 45)
        v, f, sd, fl = mk.solid_box((0.035, 0.008, 0.31), 0.002, 0.02)
        geo.add(v + c + [0, s * 0.070, 0.005], f, mk.box_uv(fl, sd, along=2, offset=(s, 0.1)), IRON, 40)
    tube(geo, np.array([c + [0, -0.03, 0], c + [0, -0.02, 0], c + [0, 0, 0], c + [0, 0.02, 0], c + [0, 0.03, 0]]), np.array([0.092, 0.086, 0.074, 0.086, 0.092]), 26, IRON, (0.5, 1))
    tube(geo, np.array([c + [0, -0.085, 0], c + [0, 0.085, 0]]), 0.013, 10, IRON, (0.08, 1))
    low = np.array([0.085, 0, 1.36])
    mk.chain(geo, c + [0.085, 0, 0.0], low, 0.085, 0.0095, seed=1)
    hook(geo, low + [0, 0, -0.035], 0.17)
    # The other end of the chain comes down slack to a peg.
    a = c + [-0.085, 0, 0.0]
    b = np.array([-1.30, -1.35, 0.14])
    pts = [a + (b - a) * t + np.array([0, 0, -0.55 * math.sin(t * math.pi)]) for t in np.linspace(0, 1, 9)]
    for p, q in zip(pts[:-1], pts[1:]):
        mk.chain(geo, p, q, 0.085, 0.0095, seed=int(p[2] * 10))
    peg(geo, b - [0, 0, 0.16], seed + 30, lean=(-0.35, -0.35), high=0.40, r=0.034)
    # The load.
    body = lump(0.80, 957)
    p = body.points()
    centre = np.array([0.085, 0.0, 0.62])
    geo.merge(body, None, centre - (p.max(0) + p.min(0)) / 2)
    p = p - (p.max(0) + p.min(0)) / 2
    eye = low + [0, 0, -0.27]
    for k, ang in enumerate((20, 80, 140)):
        d = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0])
        prof = []
        for t in np.linspace(-0.5 * math.pi, 1.5 * math.pi, 26)[1:-1]:
            u = d * math.cos(t) + np.array([0, 0, 1]) * math.sin(t) * 1.0
            m = (p @ u) - 0.9 * np.abs(p @ np.cross(d, [0, 0, 1]))
            prof.append((t, u * (float((p @ u)[np.argsort(-m)[:12]].max()) * 0.93 + 0.012)))
        ring_ = [centre + v for t, v in prof if math.sin(t) < 0.62]
        left = [v for v in ring_ if (v - centre) @ d < 0]
        right = [v for v in ring_ if (v - centre) @ d >= 0]
        path = sorted(left, key=lambda v: -v[2]) + sorted(right, key=lambda v: v[2])
        rope(geo, [eye] + path + [eye + [0.004, 0, 0.004]], 0.0105, sides=12, per_turn=10)
    for f in feet:
        geo.hull_points(np.concatenate([f + np.array([(x, y, 0.1) for x in (-.08, .08) for y in (-.08, .08)]), top * [1, 1, 0.5] * 1 + f * [0.5, 0.5, 0] + np.array([(x, y, 0) for x in (-.07, .07) for y in (-.07, .07)])]))
    geo.hull_box((-0.35, -0.42, 0.25), (0.50, 0.42, 1.0))
    return geo


def shelter():
    """A low open-sided shelter, 4.4 by 3.0 metres: six posts, a sagging canvas roof, a bench with tools of the trade."""
    geo = mk.Geo()
    seed = 1000
    r = rng(seed)
    L, W = 4.4, 3.0
    hf, hb = 2.25, 1.80
    posts = []
    for k, (x, y) in enumerate([(-L / 2, -W / 2), (0, -W / 2), (L / 2, -W / 2), (-L / 2, W / 2), (0, W / 2), (L / 2, W / 2)]):
        h = hf if y < 0 else hb
        pole(geo, (x, y, -0.35), (x + r.uniform(-.04, .04), y + r.uniform(-.03, .03), h + 0.16), 0.064, 0.052, seed + k, sides=18, knots=6)
        posts.append((x, y, h))
    for k, (y, h) in enumerate(((-W / 2, hf), (W / 2, hb))):
        pole(geo, (-L / 2 - 0.25, y - 0.09, h), (L / 2 + 0.28, y - 0.09, h + 0.02), 0.050, 0.043, seed + 10 + k, sides=16, knots=6)
        for x in (-L / 2, 0, L / 2):
            lashing(geo, (x, y - 0.045, h), (1, 0, 0), (0, 0, 1), 0.047, 0.058, seed + 12 + k * 3 + int(x), turns=3)
    slope = norm([0, W, hb - hf])
    for k, x in enumerate((-L / 2 + 0.10, -L / 4, 0.10, L / 4, L / 2 - 0.10)):
        pole(geo, np.array([x, -W / 2 - 0.36, hf + 0.095 + 0.05]), np.array([x, W / 2 + 0.30, hb + 0.095 - 0.045]), 0.036, 0.030, seed + 20 + k, sides=12, knots=4)
    # Roof cloth: tied front and back, sagging between the rafters.
    z0, z1 = hf + 0.19, hb + 0.13
    cw, cl = L + 0.36, math.hypot(W + 0.62, z0 - z1) * 1.01
    corners = [(-cw / 2, -W / 2 - 0.33, z0), (cw / 2, -W / 2 - 0.33, z0), (cw / 2, W / 2 + 0.29, z1), (-cw / 2, W / 2 + 0.29, z1)]
    ties = []
    for x in (-L / 2 + 0.10, -L / 4, 0.10, L / 4, L / 2 - 0.10):
        for t in np.linspace(0, 1, 6):
            ties.append(((x + cw / 2) / cw, float(t), None))
    p = panel(geo, corners, (cw * 1.03, cl * 1.01), seed + 30, ties, wind=(0, 0, 1.0), cells=0.085, patches=4)
    # A valance hangs along the front, and half a wall at the back.
    ties = [(i / 8, 1.0, None) for i in range(9)]
    corners = [(-cw / 2, -W / 2 - 0.36, z0 - 0.40), (cw / 2, -W / 2 - 0.36, z0 - 0.40), (cw / 2, -W / 2 - 0.36, z0 - 0.02), (-cw / 2, -W / 2 - 0.36, z0 - 0.02)]
    panel(geo, corners, (cw * 1.02, 0.36), seed + 31, ties, wind=(0, 1.6, 0), cells=0.06, patches=0)
    ties = [(i / 5, 1.0, None) for i in range(6)] + [(0, 0.5, None), (1, 0.5, None), (0, 0.0, None), (1, 0.0, None), (0.5, 0.0, None)]
    corners = [(-L / 2 + 0.05, W / 2 + 0.07, 0.10), (-0.05, W / 2 + 0.07, 0.10), (-0.05, W / 2 + 0.07, hb - 0.06), (-L / 2 + 0.05, W / 2 + 0.07, hb - 0.06)]
    p = panel(geo, corners, (2.12, hb - 0.12), seed + 32, ties, wind=(0, 4.0, 0), patches=2)
    # Bench: a slab on two trestles, and what lies on it.
    bz, by = 0.74, 0.62
    for k, y in enumerate((by - 0.17, by + 0.15)):
        beam(geo, (-1.15 + 0.03 * k, y, bz), (1.55, y, bz + 0.004), 0.29, 0.055, seed + 40 + k, step=0.04, wear=1.4)
    for k, x in enumerate((-0.85, 1.22)):
        beam(geo, (x, by - 0.36, bz - 0.06), (x, by + 0.34, bz - 0.06), 0.075, 0.075, seed + 44 + k)
        for s in (-1, 1):
            beam(geo, (x - 0.17, by + s * 0.27, 0.0), (x - 0.02, by + s * 0.24, bz - 0.08), 0.055, 0.055, seed + 46 + k * 4 + s)
            beam(geo, (x + 0.17, by + s * 0.27, 0.0), (x + 0.02, by + s * 0.24, bz - 0.08), 0.055, 0.055, seed + 47 + k * 4 + s)
    drop(geo, lump(0.36, 1050), (-0.62, by, bz + 0.03), 0.004)
    drop(geo, lump(0.22, 1051), (-0.22, by + 0.12, bz + 0.03), 0.004)
    drop(geo, husk(0.27, 1052), (0.72, by - 0.02, bz + 0.03), 0.015)
    # Tongs: two crossed iron bars with bent jaws.
    for s in (-1, 1):
        path = [(0.02, by + s * 0.075, bz + 0.040), (0.22, by + s * 0.030, bz + 0.040), (0.34, by, bz + 0.040 + 0.006 * s), (0.42, by - s * 0.045, bz + 0.040), (0.50, by - s * 0.050, bz + 0.040), (0.56, by - s * 0.012, bz + 0.040)]
        q = mk.resample(path, 0.012)
        tube(geo, q, 0.0085, 9, IRON, (0.05, 1), sharp=60)
    mallet = np.array([1.22, by - 0.08, bz + 0.085])
    pole(geo, mallet + [-0.07, 0.0, 0], mallet + [0.09, 0.02, 0], 0.052, 0.050, seed + 55, sides=16, step=0.02, knots=0)
    pole(geo, mallet + [0.005, 0.01, 0.0], mallet + [-0.03, 0.34, -0.030], 0.016, 0.014, seed + 56, sides=10, step=0.03, knots=0)
    # A coil hung on a post peg.
    c = np.array([L / 2 - 0.02, -W / 2 - 0.11, 1.45])
    loops = []
    for i in range(6 * 18):
        a = i / 18 * TAU
        loops.append(c + [0.13 * math.sin(a) * (1 + 0.04 * math.sin(i * 0.31)), -0.02 - 0.010 * (i // 18) * 0.8 - 0.008 * math.sin(a * 2 + i), -0.20 + 0.20 * math.cos(a) * (1 + 0.03 * math.sin(i * 0.17))])
    rope(geo, loops, 0.0095, sides=10, per_turn=10)
    tube(geo, np.array([c + [0, 0.10, 0.012], c + [0, -0.02, 0.012], c + [0, -0.085, 0.022]]), 0.011, 9, WOOD, (0.07, 0.5))
    for x, y, h in posts:
        geo.hull_box((x - 0.07, y - 0.07, 0), (x + 0.07, y + 0.07, h))
    geo.hull_box((-1.15, by - 0.35, 0), (1.55, by + 0.33, bz + 0.03))
    return geo


def stone_stack():
    """Spare kerb stones, stacked on two bearers."""
    import yard_ground as yg
    geo = mk.Geo()
    for k, x in enumerate((-0.55, 0.55)):
        beam(geo, (x, -0.62, 0.04), (x, 0.62, 0.04), 0.10, 0.09, 1100 + k)
    for k, (x, y, z, a, l) in enumerate(((0.0, -0.36, 0.28, 1.5, 1.75), (0.05, 0.02, 0.28, -2, 1.9), (-0.04, 0.40, 0.28, 1, 1.6), (0.06, -0.16, 0.665, 3, 1.7), (-0.08, 0.24, 0.66, -4, 1.2))):
        yg.hewn(geo, (l, 0.35, 0.385), 1110 + k * 3, 0.022, 0.022, chips=26, big=(0.05, 0.17), corners=2, wave=0.008, offset=(x, y, z), turn=rot([0, 0, 1], a))
    geo.hull_box((-0.95, -0.55, 0), (0.95, 0.6, 0.47))
    geo.hull_box((-0.8, -0.34, 0.47), (0.9, 0.42, 0.85))
    return geo


# ------------------------------------------------------------------ marker poles

def strip(geo, top, wide, long_, seed, mats, wind, cells=0.035, segments=None, start_dir=(1, 0, 0)):
    """A narrow cloth strip tied by its short end to a pole and blown out by the wind.
    segments: where its cloth changes, as (from, to, material) along its length; default all in mats[0]."""
    cols = max(5, int(wide / cells) + 1)
    rows = int(long_ / cells) + 1
    d = norm(np.asarray(wind) * [1, 1, 0.2] + np.array([0, 0, -1.2]))
    y = np.linspace(0, 1, rows)[:, None]
    x = np.linspace(-0.5, 0.5, cols)[None, :]
    down = np.array([0, 0, -1.0])
    p = np.asarray(top) + (y * long_)[..., None] * d + (x * wide)[..., None] * down
    pins = {}
    for j in range(cols):
        pins[(0, j)] = np.asarray(top) + down * wide * 0.55 * float(x[0, j])
    p = mk.hang_cloth(rows, cols, p, pins, wind=wind, seed=seed, steps=210, stiff=1.4, drag=0.6)
    p = mk.refine(p, 2)
    r = rng(seed, 78)
    # Frayed lower end.
    end = p[-1].copy()
    p[-1] += (p[-1] - p[-3]) * (r.random(len(end)) * 1.6 - 0.4)[:, None]
    n = p.shape[0]
    segs = segments or [(0, 1, mats[0])]
    for a, b, m in segs:
        i0, i1 = int(round(a * (n - 1))), int(round(b * (n - 1)))
        mk.sheet(geo, p[i0:i1 + 1], (wide, long_ * (b - a)), m, uv_off=(0.05 + r.random() * 0.3, r.random()), hem=0)
        if a > 0:                                             # the seam between two cloths
            q = p[i0]
            tube(geo, q, 0.004, 6, "MI_Rope", (0.05, 4), sharp=180)
    return p


def marker(side, tall=True):
    """A marker pole. Side A: one whole, unbroken orange strip and one broad band. Side B: a pair of strips, each broken
    into blue and bare pieces, and two narrow bands. The difference can be read without colour."""
    geo = mk.Geo()
    seed = 1200 + (0 if side == "A" else 30) + (0 if tall else 7)
    h = 3.4 if tall else 1.7
    pole(geo, (0, 0, -0.45), (0.05, 0.03, h), 0.046, 0.031, seed, sides=18, knots=7, bow=0.008)
    tip = np.array([0.05, 0.03, h])
    tube(geo, np.array([tip + [0, 0, -0.10], tip + [0, 0, 0.0], tip + [0, 0, 0.03], tip + [0, 0, 0.16], tip + [0.004, 0, 0.23]]), np.array([0.036, 0.036, 0.026, 0.013, 0.003]), 14, IRON, (0.2, 1), sharp=35)
    r = rng(seed)
    dye = "MI_ClothOrange" if side == "A" else "MI_ClothBlue"
    wind = np.array([8.6, 14.5, 1.5])

    def band(z0, z1):
        th = np.linspace(0, TAU, 27)
        z = np.linspace(z0, z1, max(4, int((z1 - z0) / 0.02)))
        p = np.stack([np.broadcast_to(th, (len(z), 27)), np.repeat(z[:, None], 27, 1)], -1)
        q = np.stack([np.cos(p[..., 0]), np.sin(p[..., 0]), p[..., 1] * 3], -1).reshape(-1, 3)
        rr = 0.0475 - 0.0150 * (p[..., 1] / h) + 0.0035 * np.abs(noise(q, (1.6, 1.6, 3.0), seed + 3)).reshape(p.shape[:2])
        rr[:, -1] = rr[:, 0]
        cx, cy = 0.05 * p[..., 1] / h, 0.03 * p[..., 1] / h
        pts = np.stack([cx + rr * np.cos(p[..., 0]), cy + rr * np.sin(p[..., 0]), p[..., 1]], -1)
        geo.add(pts.reshape(-1, 3), mk.grid_faces(len(z), 27), np.stack([p[..., 0] * 0.045, p[..., 1]], -1).reshape(-1, 2) + [0.05, 0], dye, 180)
        for zz in (z0 + 0.012, z1 - 0.012):
            wrap(geo, (0.05 * zz / h, 0.03 * zz / h, zz), (0.015, 0.01, 1), 0.0475 - 0.0150 * zz / h, seed + int(zz * 100), r=0.0045, turns=2)
    if side == "A":
        band(1.15, 1.60) if tall else band(0.95, 1.30)
        if tall:
            strip(geo, tip + [0.030, 0.0, -0.30], 0.26, 1.75, seed + 1, [dye], wind)
    else:
        if tall:
            band(1.15, 1.30)
            band(1.45, 1.60)
        else:
            band(0.95, 1.06)
            band(1.18, 1.29)
        if tall:
            bare = "MI_Canvas"
            for k, (z, l) in enumerate(((-0.24, 1.70), (-0.52, 1.55))):
                seg = [(0, 0.22, dye), (0.22, 0.34, bare), (0.34, 0.56, dye), (0.56, 0.68, bare), (0.68, 1.0, dye)]
                strip(geo, tip + [0.030, 0.0, z], 0.105, l, seed + 1 + k, [dye], wind * (1 - 0.08 * k), cells=0.026, segments=seg)
    if tall:
        wrap(geo, tip + [0, 0, -0.22], (0, 0, 1), 0.034, seed + 5, r=0.0055, turns=4)
        wrap(geo, tip + [0, 0, -0.40 if side == "A" else -0.52], (0, 0, 1), 0.035, seed + 6, r=0.0055, turns=4)
    # Stones wedged round the foot.
    for k in range(7):
        a = k / 7 * TAU + r.random() * 0.4
        one = mk.Geo()
        s = r.uniform(0.10, 0.19)
        mk.boulder(one, (s * 1.25, s, s * 0.8), seed + 10 + k, 7, "MI_Stone", 0.35, 9)
        geo.merge(one, None, (math.cos(a) * 0.15, math.sin(a) * 0.15, 0))
    geo.hull_box((-0.06, -0.06, 0), (0.09, 0.08, h))
    return geo


# ------------------------------------------------------------------ stones and brush

def stones(kind):
    """A handful of loose stones, from fist to thumb size, lying as they fell."""
    geo = mk.Geo()
    seed = 1300 + "ABC".index(kind) * 60
    r = rng(seed)
    count, spread, biggest = {"A": (26, 1.1, 0.20), "B": (17, 0.7, 0.13), "C": (34, 1.6, 0.30)}[kind]
    for k in range(count):
        s = biggest * (0.16 + 0.84 * r.random() ** 3.2)
        d = spread * abs(r.normal(0, 0.55))
        a = r.random() * TAU
        one = mk.Geo()
        mat = "MI_Rock" if r.random() < 0.55 else "MI_Stone"
        mk.boulder(one, (s * r.uniform(0.9, 1.5), s, s * r.uniform(0.45, 0.85)), seed + k, 9 if s > 0.09 else 5, mat, 0.38, 10)
        geo.merge(one, rot([0, 0, 1], r.random() * 360), (d * math.cos(a), d * math.sin(a), 0))
    return geo


def big_boulder(kind):
    geo = mk.Geo()
    seed = 1500 + "ABC".index(kind) * 9
    size = {"A": (2.3, 1.7, 1.25), "B": (1.35, 1.05, 0.95), "C": (3.6, 2.4, 2.1)}[kind]
    p = mk.boulder(geo, size, seed, 60, "MI_Rock", 0.30, 15, 1.0)
    # Beds show on the broken faces.
    v = geo.v[0]
    s = v[:, 2] / 0.17 + 0.5 * fbm(v, 0.9, seed + 3, 2)
    lay = mk.rand01(np.floor(s).astype(int) * 7 + seed, 5)
    out = norm(v * [1, 1, 0.15])
    v += out * ((lay - 0.5) * 0.045 * st(0, 0.15, s - np.floor(s)) * (0.4 + 0.6 * np.linalg.norm(out[:, :2], axis=1)))[:, None]
    v += norm(v) * (fbm(v, 5, seed + 4, 4) * 0.012)[:, None]
    q = v[v[:, 2] > -0.05][::23]
    geo.hull_points(q[np.random.default_rng(seed).permutation(len(q))[:60]])
    return geo


def twig(geo, start, direction, length, rad, depth, r, mat="MI_Brush"):
    n = 5 if depth else 4
    d = norm(direction)
    pts, p = [np.asarray(start, float)], np.asarray(start, float)
    for k in range(n):
        d = norm(d + (r.random(3) - 0.5) * 0.55 + np.array([0, 0, 0.05]))
        p = p + d * length / n
        pts.append(p)
    pts = np.array(pts)
    pts[:, 2] = np.maximum(pts[:, 2], 0.004)
    tube(geo, pts, np.linspace(rad, rad * 0.45, n + 1), 5 if depth > 1 else 4, mat, (max(0.02, rad * 6), 0.5), caps=False, uv_off=tuple(r.random(2) * 5), sharp=120)
    if depth > 0:
        for k in range(1, n + 1):
            for _ in range(1 + int(r.random() < 0.55)):
                e = norm(r.standard_normal(3)) * [1, 1, 0.8]
                b = norm(norm(pts[k] - pts[k - 1]) * 0.75 + e * 0.95)
                twig(geo, pts[k], b, length * r.uniform(0.42, 0.72), rad * 0.52, depth - 1, r, mat)


def scrub(kind):
    """A stretch of thin scrub and stones, 50 m across, for the flats beyond the yard."""
    geo = mk.Geo()
    seed = 1650 + "AB".index(kind) * 100
    r = rng(seed)
    for k in range(46):
        a, d = r.random() * TAU, 25 * math.sqrt(r.random())
        at = np.array([d * math.cos(a), d * math.sin(a), -0.05])
        one = mk.Geo()
        if k % 4 == 3:
            s = r.uniform(0.2, 0.75) * r.random() ** 0.6
            mk.boulder(one, (s * 1.4, s, s * 0.7), seed + k, 9, "MI_Rock", 0.45, 10)
        else:
            q = r.uniform(0.9, 2.2)
            for i in range(5):
                b = r.random() * TAU
                twig(one, (0, 0, 0), (math.cos(b), math.sin(b), 0.55), 0.38 * q, 0.012 * q, 1, r)
        geo.merge(one, None, at)
    return geo


def brush(kind):
    """Dry scrub. A: a low thorny bush; B: a flat, wind-combed one; C: a tuft of dead grass."""
    geo = mk.Geo()
    seed = 1600 + "ABC".index(kind)
    r = rng(seed)
    if kind in "AB":
        for k in range(9 if kind == "A" else 8):
            a = r.random() * TAU
            up = 0.75 if kind == "A" else 0.30
            d = np.array([math.cos(a) + (0.0 if kind == "A" else 0.9), math.sin(a), up])
            twig(geo, (0.05 * math.cos(a), 0.05 * math.sin(a), -0.02), d, r.uniform(0.26, 0.40) * (1 if kind == "A" else 1.2), 0.0085, 2, r)
    else:
        for k in range(150):
            a = r.random() * TAU
            q = 0.07 * math.sqrt(r.random())
            out = np.array([math.cos(a), math.sin(a), 0])
            h = r.uniform(0.12, 0.34)
            bend = r.uniform(0.15, 0.75)
            t = np.linspace(0, 1, 6)[:, None]
            p = out * q + out * (t ** 2 * h * bend) + np.array([0, 0, 1.0]) * (t * h * (1 - 0.35 * bend * t)) + np.array([0.05, 0.07, 0]) * t ** 2
            tube(geo, p, np.linspace(0.0022, 0.0004, 6), 3, "MI_Grass", (0.03, 0.8), caps=False, uv_off=tuple(r.random(2) * 5), sharp=180)
    return geo
