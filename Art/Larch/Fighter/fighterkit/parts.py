"""Building blocks for clothes and gear: bands, straps, buckles, rings, rivets, patches; and the list of parts."""

import numpy as np

from .mesh import Mesh, box, grid, join, place, transform, tube, weld
from .near import Surface

# Every part of an outfit: which texture atlas (slot) it is in and what it is made of.
PARTS = []


def part(name, slot, kind, **look):
    """Registers a part and returns its number, which is stored in Mesh.mat."""
    for i, p in enumerate(PARTS):
        if p["name"] == name and p["slot"] == slot:
            p.update(kind=kind, **look)
            return i
    PARTS.append(dict(name=name, slot=slot, kind=kind, **look))
    return len(PARTS) - 1


def mirror(mesh, rig=None):
    """The same thing on the other side of the body. Weights change sides; uvs are turned, not mirrored."""
    out = mesh.copy()
    out.v[:, 0] *= -1
    f = out.f.copy()
    quad = f[:, 3] >= 0
    f[quad] = f[quad][:, [1, 0, 3, 2]]
    f[~quad] = f[~quad][:, [1, 0, 2, 3]]
    out.f = f
    if out.uv is not None:
        uv = out.uv.copy()
        uv[quad] = uv[quad][:, [1, 0, 3, 2]]
        uv[~quad] = uv[~quad][:, [1, 0, 2, 3]]
        uv[..., 0] *= -1
        out.uv = uv
    if out.w is not None and rig is not None:
        order = [rig.index[swap(n)] for n in rig.names]
        out.w = out.w[:, order]
    return out


def swap(name):
    if name.endswith("_l"):
        return name[:-2] + "_r"
    if name.endswith("_r"):
        return name[:-2] + "_l"
    return name


def spline(points, count, closed=False):
    """Catmull-Rom through control points, evenly spaced by length."""
    p = np.asarray(points, dtype=float)
    n = len(p)
    segments = n if closed else n - 1
    fine = []
    for i in range(segments):
        if closed:
            a, b, c, d = p[(i - 1) % n], p[i], p[(i + 1) % n], p[(i + 2) % n]
        else:
            b, c = p[i], p[i + 1]
            a = p[i - 1] if i > 0 else 2 * b - c
            d = p[i + 2] if i + 2 < n else 2 * c - b
        t = np.linspace(0, 1, 24, endpoint=False)[:, None]
        fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    fine = np.concatenate(fine + ([p[-1:]] if not closed else [p[:1]]))
    step = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    want = np.linspace(0, step[-1], count, endpoint=not closed)
    return np.stack([np.interp(want, step, fine[:, k]) for k in range(p.shape[1])], axis=1)


def hull_radii(angles, radii):
    """Radii of the convex hull of a closed outline given by angle and radius, at the same angles."""
    pts = np.stack([radii * np.cos(angles), radii * np.sin(angles)], axis=1)
    order = np.lexsort((pts[:, 1], pts[:, 0]))
    def half(seq):
        out = []
        for i in seq:
            while len(out) >= 2:
                a, b = pts[out[-2]], pts[out[-1]]
                if (b[0] - a[0]) * (pts[i][1] - a[1]) - (b[1] - a[1]) * (pts[i][0] - a[0]) > 0:
                    break
                out.pop()
            out.append(i)
        return out
    lower, upper = half(order), half(order[::-1])
    hull = pts[lower[:-1] + upper[:-1]]
    result = np.zeros(len(angles))
    k = len(hull)
    for i, a in enumerate(angles):
        d = np.array([np.cos(a), np.sin(a)])
        best = 0.0
        for j in range(k):
            p, q = hull[j], hull[(j + 1) % k]
            e = q - p
            det = d[0] * -e[1] + d[1] * e[0]
            if abs(det) < 1e-12:
                continue
            t = (p[0] * -e[1] + p[1] * e[0]) / det
            s = (d[0] * p[1] - d[1] * p[0]) / det
            if t > 0 and -1e-9 <= s <= 1 + 1e-9:
                best = max(best, t)
        result[i] = best
    return result


def girdle(surfaces, centre, axis, first, heights, count=72, far=0.45, hull=True, start=0.0):
    """Measures a body or garment around an axis, from outside, as a tape measure would.

    Returns (angles, radii (len(heights), count), frame): a point is centre + axis*h + (cos a * x + sin a * y) * r."""
    axis = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    x = np.asarray(first, dtype=float)
    x = x - axis * np.dot(x, axis)
    x /= np.linalg.norm(x)
    y = np.cross(axis, x)
    angles = np.arange(count) / count * 2 * np.pi + start
    d = np.cos(angles)[:, None] * x + np.sin(angles)[:, None] * y
    rows = []
    for h in heights:
        c = np.asarray(centre) + axis * h
        best = np.zeros(count)
        for s in surfaces:
            hits, ok, _ = s.ray(c + d * far, -d, far)
            r = ((hits - c) * d).sum(axis=1)
            best = np.maximum(best, np.where(ok & (r > 0), r, 0))
        hole = best <= 0
        if hole.any() and not hole.all():
            idx = np.arange(count)
            good = idx[~hole]
            best = np.interp(idx, np.concatenate([good - count, good, good + count]), np.tile(best[~hole], 3))
        rows.append(hull_radii(angles - start, best) if hull else best)
    return angles, np.array(rows), (np.asarray(centre, dtype=float), axis, x, y)


def on_girdle(frame, angles, heights, radii):
    centre, axis, x, y = frame
    angles, heights, radii = np.broadcast_arrays(angles, heights, radii)
    return (centre + axis * heights[..., None] + (np.cos(angles)[..., None] * x + np.sin(angles)[..., None] * y) * radii[..., None])


def blur_ring(values, amount=2):
    for _ in range(amount):
        values = (np.roll(values, 1, -1) + 2 * values + np.roll(values, -1, -1)) / 4
    return values


def strap(path, out, height, thickness, mat, closed=True, bulge=0.0, across=None, segments=2):
    """A flat band along a path. out: outward direction at each point; across: the band's width direction."""
    path = np.asarray(path, dtype=float)
    out = np.broadcast_to(np.asarray(out, dtype=float), path.shape)
    if closed:
        tangent = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    else:
        tangent = np.gradient(path, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-12)
    if across is None:
        across = np.cross(out, tangent)
    else:
        across = np.broadcast_to(np.asarray(across, dtype=float), path.shape)
    across = across - tangent * (across * tangent).sum(1, keepdims=True)
    across /= np.maximum(np.linalg.norm(across, axis=1, keepdims=True), 1e-12)
    outward = np.cross(tangent, across)
    flip = np.sign((outward * out).sum(1, keepdims=True))
    outward = outward * flip
    h = np.broadcast_to(np.asarray(height, dtype=float), (len(path),))[:, None]
    t = thickness
    e = min(0.35 * t, 0.002)
    section = [(-0.5, 0.0, e)]
    section = [(0.0, -0.5, -e)]
    # (outward, across fraction, across correction)
    ring = [(0.0, -0.5, e), (t * 0.5, -0.5, 0.0), (t, -0.5, e * 1.5)]
    for k in range(1, segments):
        f = -0.5 + k / segments
        ring.append((t + bulge * (1 - (2 * f) ** 2), f, 0.0))
    ring += [(t, 0.5, -e * 1.5), (t * 0.5, 0.5, 0.0), (0.0, 0.5, -e)]
    rows = [path + outward * o + across * (h * a + c) for o, a, c in ring]
    pts = np.stack(rows)
    m = grid(pts, closed_u=closed, closed_v=True, mat=mat)
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    mean = float(np.mean(h))
    m.data["edge"] = np.repeat([mean * (0.5 - abs(a)) if o > t * 0.7 else 0.0 for o, a, c in ring], len(path))
    m.data["run"] = np.tile(length, len(ring))
    flipped = (m.face_normals() * np.tile(np.repeat(outward[:, None], 1, 1), (len(ring), 1, 1)).reshape(-1, 3)[m.f[:, 0]]).sum(1)
    k = len(path) if closed else len(path) - 1
    outer = np.arange(len(m.f)) // k == 2
    if flipped[outer].mean() < 0:
        m.f = m.f[:, ::-1]
        m.uv = m.uv[:, ::-1]
        m.uv[..., 0] *= -1
    if not closed:
        n = len(path)
        r = len(ring)
        caps, uvs = [], []
        for col, order in ((0, 1), (n - 1, -1)):
            ids = [row * n + col for row in range(r)]
            pairs = [(ids[a], ids[a + 1], ids[-2 - a], ids[-1 - a]) for a in range((r - 1) // 2)]
            for q in pairs:
                q = q if len(set(q)) == 4 else (q[0], q[1], q[3], -1)
                caps.append(q)
                p = m.v[[i for i in q if i >= 0]]
                flat = np.stack([(p - p[0]) @ across[col], (p - p[0]) @ outward[col]], -1)
                uvs.append(np.concatenate([flat, flat[-1:]])[:4])
        caps = np.array(caps)
        extra = Mesh(m.v, caps, np.array(uvs), mat)
        c = extra.face_normals()
        want = np.concatenate([-np.repeat(tangent[:1], len(caps) // 2, 0), np.repeat(tangent[-1:], len(caps) // 2, 0)])
        wrong = (c * want).sum(1) < 0
        for i in np.nonzero(wrong)[0]:
            if caps[i, 3] >= 0:
                caps[i], extra.uv[i] = caps[i][::-1].copy(), extra.uv[i][::-1].copy()
            else:
                caps[i, :3], extra.uv[i, :3] = caps[i, :3][::-1].copy(), extra.uv[i, :3][::-1].copy()
        m = Mesh(m.v, np.concatenate([m.f, caps]), np.concatenate([m.uv, extra.uv]), mat, data=m.data)
    return m


def buckle(width, height, wire, mat, sides=6):
    """A forged frame with a tongue, lying in the xy plane, front towards +z."""
    w, h, r = width / 2, height / 2, min(width, height) * 0.22
    pts = []
    for cx, cy, a0 in ((w - r, h - r, 0), (-w + r, h - r, 90), (-w + r, -h + r, 180), (w - r, -h + r, 270)):
        for a in np.radians([a0, a0 + 45, a0 + 90]):
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a), 0))
    frame = tube(pts, wire, sides, closed=True, up=(0, 0, 1), mat=mat)
    tongue = tube([(-w * 0.98, 0, wire * 0.9), (-w * 0.5, 0, wire * 1.7), (w * 0.4, 0, wire * 1.6), (w * 1.02, 0, wire * 1.3)],
                  [wire * 0.95, wire * 0.8, wire * 0.75, wire * 0.6], sides, mat=mat, caps=True)
    return join([frame, tongue])


def torus(radius, wire, mat, around=20, sides=7):
    a = np.arange(around) / around * 2 * np.pi
    return tube(np.stack([radius * np.cos(a), radius * np.sin(a), 0 * a], 1), wire, sides, closed=True, up=(0, 0, 1), mat=mat)


def rivet(radius, mat, around=8):
    a = np.arange(around) / around * 2 * np.pi
    rows = [np.stack([radius * c * np.cos(a), radius * c * np.sin(a), 0 * a + radius * h], 1)
            for c, h in ((1.0, -0.15), (0.92, 0.28), (0.55, 0.55))]
    m = grid(np.stack(rows), closed_u=True, mat=mat)
    top = len(m.v)
    v = np.concatenate([m.v, [[0, 0, radius * 0.62]]])
    ring = 2 * around + np.arange(around)
    cap = np.stack([ring, np.roll(ring, -1), np.full(around, top), np.full(around, -1)], 1)
    uv = np.zeros((around, 4, 2))
    for k, idx in enumerate((ring, np.roll(ring, -1))):
        uv[:, k] = v[idx][:, :2]
    return Mesh(v, np.concatenate([m.f, cap]), np.concatenate([m.uv, uv]), mat)


def put(mesh, origin, x, z):
    return transform(mesh, place(origin, x, z))


def rigid(mesh, weights):
    """The whole piece follows one mixture of bones."""
    mesh.w = np.repeat(np.asarray(weights, dtype=float)[None], len(mesh.v), axis=0)
    return mesh


def single(rig, **shares):
    w = np.zeros(len(rig.names))
    for name, value in shares.items():
        w[rig.index[name]] = value
    return w / w.sum()


def drop_on(mesh, surface, clearance):
    """Pushes a piece out of a surface where it dips into it."""
    mesh.v, _ = surface.push_out(mesh.v, clearance)
    return mesh


def noise(points, scale, seed=0):
    """Smooth value noise in 3D, -1..1."""
    p = np.asarray(points, dtype=float) / scale + 100.0
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    total = np.zeros(len(p))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791) ^ (seed * 2654435)
                h = (h ^ (h >> 13)) * 1274126177 & 0x7FFFFFFF
                value = (h % 10007) / 10006.0 * 2 - 1
                weight = ((f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2]))
                total += value * weight
    return total


__all__ = ["PARTS", "part", "mirror", "swap", "spline", "girdle", "on_girdle", "blur_ring", "strap", "buckle", "torus", "rivet", "put",
           "rigid", "single", "drop_on", "noise", "Surface", "Mesh", "box", "grid", "join", "tube", "weld", "place", "transform", "hull_radii"]
