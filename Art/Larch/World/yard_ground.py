"""The lake bed as geometry: the yard floor made of real plates, the flats round it, kerb, blocks, range strips.

Blender space, metres. The yard is the rectangle x +-18, y +-13 with its corners cut off at 45 degrees.
"""

from __future__ import annotations

import math

import numpy as np

import meshkit as mk
from meshkit import TAU, fbm, noise, norm, rng
from meshkit import smooth as st

HALF_X, HALF_Y, CUT = 18.0, 13.0, 5.0
STRIPS = [-16, -12, -8, -4, 0, 4, 8, 12, 16]


def outside(x, y):
    """Distance from the yard's edge: negative inside, positive outside (metres)."""
    ax, ay = np.abs(x), np.abs(y)
    d = np.maximum(ax - HALF_X, ay - HALF_Y)
    return np.maximum(d, (ax + ay - (HALF_X + HALF_Y - CUT)) / math.sqrt(2))


def strip_limit(x):
    """How far a range strip reaches in y before it meets the kerb."""
    return min(HALF_Y, HALF_X + HALF_Y - CUT - abs(x))


def lake_height(x, y):
    """The large shape of the ground. Flat in the yard, gently uneven further out."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    p = np.stack([x, y, x * 0], -1).reshape(-1, 3)
    o = outside(x, y)
    inside = 0.0045 * fbm(p, 0.16, 301, 2).reshape(x.shape)
    far = (0.055 * fbm(p, 0.045, 302, 3) + 0.018 * fbm(p, 0.35, 303, 2)).reshape(x.shape)
    broad = 0.9 * fbm(p, 0.0045, 304, 3).reshape(x.shape) * st(40, 300, o)
    return inside + far * st(1.0, 14.0, o) + broad


# ------------------------------------------------------------------ plates

def voronoi(sites, limit, near=26):
    """The cell of each site as a list of corners, by cutting a square with the lines halfway to the neighbours."""
    n = len(sites)
    cells = []
    grid = {}
    size = 2.4
    for i, (x, y) in enumerate(sites):
        grid.setdefault((int(math.floor(x / size)), int(math.floor(y / size))), []).append(i)
    for i in range(n):
        x, y = sites[i]
        gx, gy = int(math.floor(x / size)), int(math.floor(y / size))
        cand = [j for a in (-1, 0, 1) for b in (-1, 0, 1) for j in grid.get((gx + a, gy + b), ()) if j != i]
        d = sites[cand] - sites[i]
        q = (d * d).sum(1)
        order = np.argsort(q)[:near]
        poly = np.array([[-limit, -limit], [limit, -limit], [limit, limit], [-limit, limit]]) + sites[i]
        for k in order:
            if math.sqrt(q[k]) / 2 > np.sqrt(((poly - sites[i]) ** 2).sum(1)).max():
                break
            nrm = d[k]
            c = nrm @ (sites[i] + d[k] / 2)
            s = poly @ nrm - c
            if (s <= 0).all():
                continue
            out = []
            m = len(poly)
            for a in range(m):
                b = (a + 1) % m
                if s[a] <= 0:
                    out.append(poly[a])
                if (s[a] < 0) != (s[b] < 0) and s[a] != s[b]:
                    out.append(poly[a] + (poly[b] - poly[a]) * (s[a] / (s[a] - s[b])))
            poly = np.array(out)
        cells.append(poly)
    return cells


def plate_sites():
    """Where the plates are: wide ones in the trodden yard, smaller ones round it, wide again far out."""
    r = rng(311)
    step = 0.66
    xs = np.arange(-37, 37, step)
    ys = np.arange(-32, 32, step)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    X = X + (r.random(X.shape) - 0.5) * step * 0.95
    Y = Y + (r.random(Y.shape) - 0.5) * step * 0.95
    o = outside(X, Y)
    p = np.stack([X, Y, X * 0], -1).reshape(-1, 3)
    patch = fbm(p, 0.22, 312, 2).reshape(X.shape)
    keep = 0.30 + 0.16 * patch + (0.72 + 0.35 * patch - 0.30) * st(0.0, 2.2, o) - 0.42 * st(6, 14, o)
    m = r.random(X.shape) < np.clip(keep, 0.16, 1)
    return np.stack([X[m], Y[m]], -1)


def plates():
    """The floor: every plate is its own slab with a raised, crumbled rim and open cracks round it."""
    geo = mk.Geo()
    sites = plate_sites()
    cells = voronoi(sites, 2.6)
    r = rng(313)
    verts, faces, uvs = [], [], []
    base = 0
    for i, poly in enumerate(cells):
        c = sites[i]
        o = float(outside(c[0], c[1]))
        edge_line = 13.0 + 3.2 * float(noise(np.array([[c[0], c[1], 7.0]]), 0.11, 314)[0])
        if o > edge_line or len(poly) < 3:
            continue
        step = 0.085 if o < 3.5 else 0.12 if o < 7 else 0.17
        ring = []
        for a in range(len(poly)):
            p, q = poly[a], poly[(a + 1) % len(poly)]
            k = max(1, int(round(np.linalg.norm(q - p) / step)))
            ring.append(p + (q - p) * (np.arange(k) / k)[:, None])
        ring = np.concatenate(ring)
        m = len(ring)
        if m < 5:
            continue
        mid = ring.mean(0)
        tang = np.roll(ring, -1, 0) - np.roll(ring, 1, 0)
        nout = norm(np.stack([tang[:, 1], -tang[:, 0]], -1))
        dirn = ring - mid
        dist = np.linalg.norm(dirn, axis=1, keepdims=True)
        dirn = dirn / dist
        slant = 1 / np.clip((dirn * nout).sum(1), 0.55, 1)
        verts.append((i, o, ring, mid, dirn, dist[:, 0], slant))
    # Everything that depends on the place alone is worked out in one go.
    allp = np.concatenate([v[2] for v in verts])
    q3 = np.stack([allp[:, 0], allp[:, 1], allp[:, 0] * 0], -1)
    wid = 0.5 + 0.5 * fbm(q3, 0.9, 315, 3) + 0.25 * noise(q3, 9, 316)
    oo = outside(allp[:, 0], allp[:, 1])
    grow = st(-0.6, 5.0, oo) * (1 - 0.75 * st(7.5, 13.5, oo))
    near_strip = np.min(np.stack([np.abs(allp[:, 0] - s) for s in STRIPS]), 0)
    calm = np.where(oo < 0, st(0.05, 0.55, near_strip), 1.0)
    gap_all = 0.5 * ((0.0062 + 0.0060 * np.clip(wid, 0, 1.3)) * (1 - grow) + (0.012 + 0.034 * np.clip(wid, 0, 1.4)) * grow)
    out_v, out_f, out_uv = [], [], []
    at = 0
    for i, o, ring, mid, dirn, dist, slant in verts:
        m = len(ring)
        s = slice(at, at + m)
        at += m
        g, gr, cl = gap_all[s], grow[s], calm[s]
        rr = rng(317, i)
        curl_max = (0.0016 + 0.0030 * rr.random()) * (1 - gr) + (0.004 + 0.026 * rr.random() ** 2) * gr
        curl_max = curl_max * cl
        depth = 0.017 * (1 - gr) + (0.035 + 0.030 * rr.random()) * gr
        tilt = (rr.random(2) - 0.5) * (0.004 + 0.036 * gr.mean())
        crumble = (rr.random(m) - 0.5)
        level = (rr.random() - 0.5) * (0.0018 * cl.min() + 0.010 * gr.mean())
        rings = []
        ins = lambda d: mid + dirn * np.maximum(dist - d * slant, dist * 0.12)[:, None]
        # From the bottom of the crack up over the lip and on to the middle.
        rings.append((ring, -depth))
        rings.append((ins(g * (0.80 + 0.30 * crumble)), -depth * 0.55))
        rings.append((ins(g + 0.0016 + 0.004 * gr + 0.004 * gr * crumble), curl_max * 0.80 - 0.0008 - 0.004 * gr * np.abs(crumble)))
        rings.append((ins(g + 0.010 + 0.012 * gr), curl_max))
        rings.append((ins(g + 0.040 + 0.020 * gr), curl_max * 0.52))
        rings.append((ins(g + 0.105 + 0.03 * gr), curl_max * 0.16))
        pts = np.concatenate([np.column_stack([p, np.broadcast_to(z, m)]) for p, z in rings] + [np.array([[mid[0], mid[1], -0.0006]])])
        pts[:, 2] += level + (pts[:, 0] - mid[0]) * tilt[0] + (pts[:, 1] - mid[1]) * tilt[1]
        k = len(rings)
        f4 = mk.grid_faces(k, m, wrap=True)
        j = np.arange(m)
        f3 = np.stack([(k - 1) * m + j, (k - 1) * m + (j + 1) % m, np.full(m, k * m), np.full(m, k * m)], -1)
        out_f.append((f4 + base, f3[:, :3] + base))
        out_v.append(pts)
        base += len(pts)
    v = np.concatenate(out_v)
    # Bend all lines a little, the same on both sides of every crack.
    q3 = np.stack([v[:, 0], v[:, 1], v[:, 0] * 0], -1)
    bend = mk.noise3(q3, 1.3, 318, 2)[:, :2] * 0.075 + mk.noise3(q3, 7.0, 321, 2)[:, :2] * 0.013
    v[:, :2] += bend
    v[:, 2] += lake_height(v[:, 0], v[:, 1])
    quads = np.concatenate([a for a, _ in out_f])
    tris = np.concatenate([b for _, b in out_f])
    geo.add(v, quads, v[:, :2], "MI_Clay", 42)
    geo.share(tris, v[tris][:, :, :2], "MI_Clay", 42)
    geo.hull_box((-33, -28, -0.5), (33, 28, 0.0))
    return geo


def rings_mesh(radii, segs, inner_shape=None):
    ang = np.arange(segs) / segs * TAU
    x = np.outer(radii, np.cos(ang))
    y = np.outer(radii, np.sin(ang))
    return x, y


def flats_near():
    """Dust and clay between the plates' edge and the far flats: 20 m to 130 m from the middle. It runs on
    beneath the outer plates, so that they seem to sink into it."""
    geo = mk.Geo()
    radii = np.concatenate([np.linspace(17, 40, 47), np.geomspace(40.8, 130, 40)])
    segs = 320
    x, y = rings_mesh(radii, segs)
    o = outside(x, y)
    sink = -0.055 * (1 - st(9.0, 17.0, o)) - 0.25 * (1 - st(1.0, 5.0, o))
    p = np.stack([x, y, x * 0], -1).reshape(-1, 3)
    z = lake_height(x, y) + sink + 0.012 * fbm(p, 0.9, 322, 3).reshape(x.shape) * st(8, 16, o)
    v = np.stack([x, y, z], -1).reshape(-1, 3)
    geo.add(v, mk.grid_faces(len(radii), segs, wrap=True, flip=True), v[:, :2], "MI_Clay", 180)
    return geo


def far_height(x, y):
    p = np.stack([x, y, x * 0], -1).reshape(-1, 3)
    d = np.hypot(x, y)
    a = np.arctan2(y, x)
    ring = np.stack([np.cos(a), np.sin(a), a * 0], -1).reshape(-1, 3)
    shore = 330 + 90 * fbm(ring, 1.3, 331, 3).reshape(x.shape)          # where the lake once ended
    rise = st(0, 240, d - shore)
    dunes = 1 - np.abs(noise(p * [1, 1.6, 1], 0.012, 332)).reshape(x.shape)
    dunes = dunes ** 2 * 5.5 + 2.2 * fbm(p, 0.03, 333, 3).reshape(x.shape)
    hills = 26 * np.clip(fbm(p, 0.0011, 334, 4).reshape(x.shape), -0.2, 1) * st(500, 2200, d)
    return rise * (3.0 + dunes) + hills


def ground_height(x, y):
    """The height of the ground anywhere, near or far (metres), for setting things down."""
    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    d = np.hypot(x, y)
    near = lake_height(x, y)
    return np.where(d < 126, near, far_height(x, y) + near * (1 - st(140, 420, d)))


def flats_far():
    geo = mk.Geo()
    radii = np.geomspace(118, 6200, 150)
    segs = 420
    x, y = rings_mesh(radii, segs)
    z = far_height(x, y) + lake_height(x, y) * (1 - st(140, 420, np.hypot(x, y))) - 0.12 * (1 - st(118, 135, np.hypot(x, y)))
    # The rim drops away under the horizon.
    v = np.stack([x, y, z], -1).reshape(-1, 3)
    f = mk.grid_faces(len(radii), segs, wrap=True, flip=True)
    d = np.hypot(x, y).reshape(-1)[f].mean(1)
    zz = far_height(x, y).reshape(-1)[f].mean(1)
    dust = zz > 1.2 + 0.8 * noise(v[f].mean(1) * [1, 1, 0], 0.05, 335)
    geo.add(v, f[~dust], v[:, :2], "MI_ClayFar", 180)
    geo.share(f[dust], v[:, :2][f[dust]], "MI_DustFar", 180)
    return geo


# ------------------------------------------------------------------ hewn stone

def scallop(v, centre, radius):
    """A bite with a rounded floor, as stone breaks: points inside the ball move out to its skin."""
    d = v - centre
    ln = np.linalg.norm(d, axis=1, keepdims=True)
    return np.where(ln < radius, centre + d / np.maximum(ln, 1e-9) * radius, v)


def hewn(geo, size, seed, step=0.03, bevel=0.018, chips=26, big=(0.05, 0.16), corners=1, wave=0.006, mat="MI_Stone", offset=(0, 0, 0),
         turn=None, uv_scale=1.0, keep_top=False):
    """A squared stone block with worn edges, bites out of its edges and a broken corner or two."""
    size = np.asarray(size, float)
    v, f, sides, flat = mk.solid_box(size, bevel, step)
    r = rng(seed, 61)
    uv = mk.box_uv(flat, sides, along=None, offset=r.random(2) * 9)
    half = size / 2
    away = norm(np.where(np.abs(v) > half - bevel * 1.001, np.sign(v) * (np.abs(v) - half + bevel * 1.001), 0) + v * 1e-6)
    # Lean the faces, then the slow waves of hand work.
    v = v * (1 + (r.random(3) - 0.5) * 0.02 * v[:, [1, 2, 0]] / half[[1, 2, 0]])
    n = fbm(v + r.random(3) * 30, 3.2, seed, 3) * wave + fbm(v + 11, 14, seed + 1, 3) * wave * 0.35
    v = v + away * n[:, None]
    for k in range(chips):
        axis = r.integers(3)                                   # an edge runs along this axis
        a, b = [i for i in range(3) if i != axis]
        c = np.zeros(3)
        c[axis] = (r.random() - 0.5) * size[axis]
        c[a] = half[a] * r.choice([-1, 1])
        c[b] = half[b] * r.choice([-1, 1])
        if keep_top and c[2] > 0 and r.random() < 0.5:
            continue
        w = np.zeros(3)
        w[a], w[b] = np.sign(c[a]) * r.uniform(0.3, 1), np.sign(c[b]) * r.uniform(0.3, 1)
        w[axis] = r.uniform(-0.3, 0.3)
        w = norm(w)
        rad = r.uniform(*big)
        bite = rad * r.uniform(0.10, 0.34)
        v = scallop(v, c + w * (rad - bite), rad)
    for k in range(corners):
        s = np.array([r.choice([-1, 1]) for _ in range(3)], float)
        if k == 0:
            s[2] = 1
        w = norm(s * r.uniform(0.35, 1.0, 3))
        far = float(np.abs(half) @ np.abs(w))
        depth = r.uniform(0.05, 0.15) * float(size.min()) * 1.5
        v = mk.cut(v, [(w, far - depth)], 0.02, seed + k, 9.0)
    v = v + away * (fbm(v, 42, seed + 2, 3) * 0.0011)[:, None]
    if turn is not None:
        v = v @ np.asarray(turn).T
    geo.add(v + np.asarray(offset), f, uv * uv_scale, mat, 34)
    return geo


def cramp(geo, at, along, normal, length=0.44, seed=0):
    """A forged iron staple let into the stone over a break: a flat bar, wider at its two ends, with a pin in each."""
    m = np.stack([norm(along), norm(np.cross(normal, along)), norm(normal)], -1)
    v, f, sides, flat = mk.solid_box((length, 0.052, 0.020), 0.005, 0.012)
    r = rng(seed, 62)
    x = v[:, 0] / (length / 2)
    v[:, 1] *= 0.78 + 0.75 * st(0.55, 0.92, np.abs(x)) + 0.05 * noise(v, 14, seed)
    v[:, 2] += 0.0025 * noise(v, 11, seed + 1) + 0.0010 * noise(v, 45, seed + 2)
    v[:, 1] += 0.004 * noise(v * [1, 0, 0], 6, seed + 3)
    geo.add(v @ m.T + at, f, mk.box_uv(flat, sides, along=0, offset=r.random(2)), "MI_Iron", 40)
    for s in (-1, 1):
        c = np.asarray(at) + m[:, 0] * s * length * 0.41 + m[:, 2] * 0.010
        path = np.array([c - m[:, 2] * 0.01, c + m[:, 2] * 0.003, c + m[:, 2] * 0.0075, c + m[:, 2] * 0.0085])
        mk.tube(geo, path, np.array([0.0135, 0.0135, 0.0100, 0.0045]), 12, "MI_Iron", (0.06, 1), sharp=50, uv_off=(r.random(), 0))


def block():
    """One of the two low blocks: a hewn stone, 300 x 120 x 90 cm, that once broke across and was cramped together."""
    geo = mk.Geo()
    L, W, H = 3.0, 1.2, 0.9
    gap = 0.02
    where = 0.34                                               # the break is off the middle
    parts = [(-L / 2, where - gap / 2), (where + gap / 2, L / 2)]
    for k, (a, b) in enumerate(parts):
        one = mk.Geo()
        hewn(one, (b - a, W, H + 0.12), 401 + k, step=0.021, bevel=0.016, chips=46, big=(0.05, 0.20), corners=2, wave=0.009)
        v = one.v[0]
        v[:, 0] += (a + b) / 2
        # The two broken faces follow the same jagged line.
        side = 1 if k == 0 else -1
        near = 1 - np.clip((where - v[:, 0]) * side / 0.55, 0, 1)
        jag = fbm(np.stack([v[:, 1] * 0, v[:, 1], v[:, 2]], -1), 2.4, 409, 4) * 0.075 + 0.10 * v[:, 2] + 0.05 * v[:, 1]
        v[:, 0] += jag * near ** 2
        v[:, 2] += -0.06 + H / 2
        geo.merge(one)
    top = [geo.v[i] for i in range(2)]
    pts = np.concatenate(top)

    def surface(axis, sign, at):
        """Height of the stone near a point, seen along an axis."""
        o = [i for i in range(3) if i != axis]
        d = np.hypot(pts[:, o[0]] - at[o[0]], pts[:, o[1]] - at[o[1]])
        q = pts[(d < 0.16) & (pts[:, axis] * sign > (0 if axis != 2 else 0.4))]
        return np.quantile(q[:, axis] * sign, 0.66) * sign
    for k, y in enumerate((-0.36, 0.30)):
        c = np.array([where + 0.09, y, 0.0])
        c[2] = surface(2, 1, c) + 0.004
        cramp(geo, c, (1, 0.10 * (k - 0.5), 0), (0, 0, 1), 0.46, 411 + k)
    for k, (s, z) in enumerate(((1, 0.60), (1, 0.24), (-1, 0.52))):
        c = np.array([where + 0.07 - 0.05 * s, 0.0, z])
        c[1] = surface(1, s, np.array([c[0], s * 0.6, z])) + 0.004 * s
        cramp(geo, c, (1, 0, 0.06), (0, s, 0), 0.42, 415 + k)
    p = geo.points()
    geo.v = [np.column_stack([v[:, 0], v[:, 1], v[:, 2]]) for v in geo.v]
    geo.hull_box((-L / 2, -W / 2, -0.05), (L / 2, W / 2, H))
    return geo


KERB_L, KERB_W, KERB_H, KERB_DEEP = 1.98, 0.34, 0.26, 0.14


def kerb(kind):
    """Kerb stones. A and B are nearly whole, C is broken in two, D has lost an end, S is the short one."""
    geo = mk.Geo()
    seed = 430 + "ABCDS".index(kind) * 10
    h = KERB_H + KERB_DEEP
    if kind in "AB":
        hewn(geo, (KERB_L, KERB_W, h), seed, 0.017, 0.022, chips=34, big=(0.04, 0.15), corners=1 + (kind == "B"), wave=0.008)
        length = KERB_L
    elif kind == "S":
        hewn(geo, (0.98, KERB_W, h * 0.98), seed, 0.017, 0.022, chips=18, big=(0.04, 0.14), corners=2, wave=0.008)
        length = 0.98
    elif kind == "C":
        hewn(geo, (0.84, KERB_W, h), seed, 0.017, 0.020, chips=16, big=(0.05, 0.16), corners=2, wave=0.008, offset=(-0.56, 0, 0))
        hewn(geo, (1.08, KERB_W * 0.98, h), seed + 1, 0.017, 0.020, chips=20, big=(0.05, 0.16), corners=2, wave=0.008,
             offset=(0.44, 0.022, -0.028), turn=mk.rot([0.2, 1, 0], 1.7) @ mk.rot([0, 0, 1], 2.2))
        length = KERB_L
    else:
        hewn(geo, (1.42, KERB_W, h), seed, 0.017, 0.022, chips=26, big=(0.05, 0.18), corners=3, wave=0.009, offset=(-0.27, 0, -0.01))
        r = rng(seed, 63)
        for k in range(9):
            one = mk.Geo()
            s = r.uniform(0.05, 0.16)
            mk.boulder(one, (s * 1.3, s, s * 0.8), seed + 20 + k, 6, "MI_Stone", 0.5, 9)
            geo.merge(one, mk.rot([0, 0, 1], r.random() * 360), (0.50 + 0.42 * r.random(), (r.random() - 0.5) * 0.42, KERB_DEEP - h / 2 - 0.004))
        length = KERB_L
    for i in range(len(geo.v)):
        geo.v[i] = geo.v[i] + np.array([0, 0, h / 2 - KERB_DEEP])
    if kind == "D":
        geo.hull_box((-0.98, -KERB_W / 2, -0.05), (0.44, KERB_W / 2, KERB_H))
    else:
        geo.hull_box((-length / 2, -KERB_W / 2, -0.05), (length / 2, KERB_W / 2, KERB_H))
    return geo


def kerb_corner():
    """The squat stone where the kerb turns."""
    geo = mk.Geo()
    hewn(geo, (0.52, 0.46, 0.50), 480, 0.017, 0.03, chips=20, big=(0.05, 0.17), corners=2, wave=0.009, offset=(0, 0, 0.09))
    geo.hull_box((-0.26, -0.23, -0.05), (0.26, 0.23, 0.34))
    return geo


def range_strip(kind):
    """Two metres of iron strip, flush with the ground. B is bent up at one end by a hair, C is worn thin in the middle."""
    geo = mk.Geo()
    seed = 490 + "ABC".index(kind)
    wide = 0.085
    v, f, sides, flat = mk.solid_box((1.985, wide, 0.030), 0.004, (0.03, 0.02, 0.012))
    p = v + seed
    v[:, 1] += 0.0030 * noise(p * [1, 0, 0], 1.6, seed) + np.sign(v[:, 1]) * 0.0022 * fbm(p, 8, seed + 1, 3)
    v[:, 2] += 0.0009 * noise(p, 6, seed + 2) + 0.0004 * noise(p, 26, seed + 3)
    if kind == "B":
        v[:, 2] += 0.004 * st(0.75, 1.0, v[:, 0])
    if kind == "C":
        v[:, 1] *= 1 - 0.20 * np.exp(-((v[:, 0] - 0.2) / 0.22) ** 2)
    v[:, 2] += 0.007 - 0.015
    geo.add(v, f, mk.box_uv(flat, sides, along=0, offset=rng(seed).random(2) * 3), "MI_Iron", 40)
    for x in (-0.90, -0.30, 0.30, 0.90):
        c = np.array([x, 0.004 * math.sin(seed + x * 9), 0.0])
        path = c + np.array([[0, 0, 0.004], [0, 0, 0.0085], [0, 0, 0.0108], [0, 0, 0.0115]])
        mk.tube(geo, path, np.array([0.0165, 0.0160, 0.0115, 0.0050]), 14, "MI_Iron", (0.09, 1), sharp=50, uv_off=(x, 0))
    return geo


def dust_drift(kind):
    """Blown dust: A and B lie against the kerb, P is a thin skin across the floor (never higher than 1.4 cm)."""
    geo = mk.Geo()
    seed = 500 + "ABP".index(kind)
    long_, wide, high = {"A": (3.2, 0.85, 0.105), "B": (2.2, 0.6, 0.075), "P": (2.6, 1.7, 0.0135)}[kind]
    n, m = (90, 34) if kind != "P" else (80, 56)
    X, Y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing="ij")
    p = np.stack([X * long_ / 2, Y * wide / 2, X * 0], -1).reshape(-1, 3)
    wob = fbm(p + 5, 1.6, seed, 3).reshape(X.shape)
    d = np.sqrt((X * (1 + 0.2 * wob)) ** 2 + (Y * (1 + 0.35 * wob)) ** 2)
    if kind == "P":
        z = st(1.0, 0.1, d + 0.22 * wob) * (1 + 0.05 * np.sin(Y * wide * 24 + wob * 5 + X * 3)) * high
        z = z - 0.004
    else:
        crest = st(1.0, 0.0, np.abs(X * (1 + 0.15 * wob)) ** 1.6) * np.where(Y < 0.55, st(-1.0, 0.55, Y + 0.18 * wob), 1.0)
        z = crest * high * (1 + 0.25 * wob) - 0.012
    # The steep side must look to Unreal's +y, which is -y here.
    v = np.stack([p[:, 0], -p[:, 1], z.reshape(-1)], -1)
    geo.add(v, mk.grid_faces(n, m), v[:, :2], "MI_DustSkin" if kind == "P" else "MI_Dust", 180)
    return geo
