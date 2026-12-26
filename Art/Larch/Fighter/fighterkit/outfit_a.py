"""Outfit A: the long work coat, wrapped shirt, padded forearm guards, throwing glove, belt with iron rings, sash, scarf, goggles."""

import numpy as np

from . import coat as coats, legs
from .drape import drape, simulate
from .reduce import reduce
from .figure import shaped, table
from .mesh import Mesh, grid, join, tube
from .unwrap import flatten
from .parts import (Surface, blur_ring, box, buckle, girdle, hull_radii, mirror, noise, on_girdle, part, put, rigid, rivet, single,
                    spline, strap, torus)

COAT = (0.033, 0.0265, 0.0205)          # oil-dark waxed canvas
SHIRT = (0.118, 0.103, 0.084)
TROUSERS = (0.026, 0.026, 0.028)
SCARF = (0.235, 0.190, 0.140)
WRAP = (0.047, 0.044, 0.043)
SASH_BAND = [0]          # number of faces of the band round the waist, set when the sash is made
UP = np.array([0.0, 0.0, 1.0])
FRONT = np.array([0.0, -1.0, 0.0])


def chain_weights(fig, points, chains, top_z, blend=0.06, hold=None):
    """Weights along hanging bones: by height down each chain, by nearness between chains.

    chains: {name: bones from top to bottom}; above top_z the cloth follows the body (hold: weights there)."""
    rig = fig.rig
    out = np.zeros((len(points), len(rig.names)))
    lines = {}
    for name, bones in chains.items():
        lines[name] = np.array([rig.heads[rig.index[b]] for b in bones] + [rig.tails[rig.index[bones[-1]]]])
    near = {}
    for name, line in lines.items():
        z = np.clip(points[:, 2], line[-1, 2], line[0, 2])
        order = np.argsort(line[:, 2])
        at = np.stack([np.interp(z, line[order, 2], line[order, k]) for k in (0, 1)], 1)
        near[name] = np.linalg.norm(points[:, :2] - at, axis=1)
    inverse = {n: 1 / np.maximum(d, 0.012) ** 3 for n, d in near.items()}
    total = sum(inverse.values())
    for name, bones in chains.items():
        share = inverse[name] / total
        line = lines[name]
        z = points[:, 2]
        for k, bone in enumerate(bones):
            hi, lo = line[k, 2], line[k + 1, 2]
            half = (hi - lo) * 0.30
            inside = np.ones(len(points))
            if k > 0:
                inside *= 1 - shaped(z, hi - half, hi + half)
            if k < len(bones) - 1:
                inside *= shaped(z, lo - half, lo + half)
            out[:, rig.index[bone]] += share * inside
    out /= np.maximum(out.sum(1, keepdims=True), 1e-9)
    if hold is not None:
        k = shaped(points[:, 2], top_z - blend, top_z + blend)[:, None]
        out = out * (1 - k) + hold * k
    return out


def shirt(fig):
    """A wrapped shirt: only what the open coat shows, with one side crossing over the other."""
    base_part = part("shirt", "Cloth", "linen", outfit="A", colour=SHIRT)
    flap_part = part("shirt flap", "Cloth", "linen", outfit="A", colour=tuple(c * 1.06 for c in SHIRT))
    t = fig.tights
    c = t.centres()
    m = t.keep_faces((c[:, 2] > 0.99) & (c[:, 2] < 1.60) & (np.abs(c[:, 0]) < 0.16) & (c[:, 1] < -0.015) |
                     ((c[:, 2] > 1.45) & (c[:, 2] < 1.60) & (np.abs(c[:, 0]) < 0.12)))
    m.offset(0.009)
    m = m.subdivide(1)
    m.uv = flatten(m, np.where(m.centres()[:, 1] > -0.02, 1, 0), m.v[:, 2], "shirt")
    border = np.zeros(len(m.v))
    for loop in m.boundary_loops():
        border[loop] = 1
    m = drape("shirt", m, [(fig.tights.v, fig.tights.f)], border, m.v.copy(), frames=26, settle=4, grow=0.09, mass=0.2, tension=15,
              compression=15, shear=6, bending=0.12, thickness=0.004, distance=0.002, quality=4, self_distance=0.003, fine=0)
    m.v, _ = fig.tights_surface.push_out(m.v, 0.0035)
    m.mat[:] = base_part
    c = m.centres()
    # the overlap runs from the wearer's left shoulder to the right hip
    line = c[:, 0] - (-0.105 + (c[:, 2] - 1.05) * 0.30)
    flap = m.keep_faces((line > 0) & (c[:, 1] < -0.02) & (c[:, 2] < 1.50))
    flap.relax_border(14)
    flap.offset(0.0042)
    flap.mat[:] = flap_part
    flap = flap.rim(0.0028, 0.012)
    out = join([m, flap])
    out.w = fig.body_weights(out.v)
    return out


def coat(fig, under):
    cloth = part("coat", "Cloth", "canvas", outfit="A", colour=COAT, waxed=True)
    m = coats.build(fig, under)
    m.mat[:] = cloth
    m.relax_border(6, loops=[l for l in m.boundary_loops()], pick=lambda p: p[:, 2] > 1.44)
    skirt = np.clip(m.data["skirt"], 0, 1)
    pattern = m.v
    hold = fig.body_weights(m.v)
    chains = {}
    for s in "lr":
        for place in ("front", "side", "back"):
            chains["%s_%s" % (place, s)] = ["coat_%s_%02d_%s" % (place, k, s) for k in (1, 2, 3)]
    tail = chain_weights(fig, m.v, chains, 0.985)
    # Each panel belongs to its own side of the body: across the front opening nothing is shared.
    left = m.data["side"] > 0
    front = (m.v[:, 1] < 0.0) | (np.abs(m.v[:, 0]) > 0.02)
    for i, name in enumerate(fig.rig.names):
        if name.startswith("coat_"):
            wrong = (left & name.endswith("_r")) | (~left & name.endswith("_l"))
            soft = shaped(np.abs(m.v[:, 0]), 0.0, 0.05) * front
            tail[:, i] *= np.where(wrong, 1 - soft, 1)
    tail /= np.maximum(tail.sum(1, keepdims=True), 1e-9)
    k = shaped(m.v[:, 2], 0.90, 1.03)[:, None]
    legs_free = hold.copy()
    # the cloth over the hips must not be pulled by the thighs
    for i, name in enumerate(fig.rig.names):
        if name.startswith("thigh"):
            legs_free[:, fig.rig.index["pelvis"]] += legs_free[:, i]
            legs_free[:, i] = 0
    m.w = tail * (1 - k) + legs_free * k
    return m


def collar(fig, coat_mesh):
    """A wide turned-down collar along the neck and the upper front edges."""
    cloth = part("collar", "Cloth", "canvas", outfit="A", colour=tuple(c * 0.82 for c in COAT), waxed=True)
    surface = Surface(coat_mesh)
    # the neck line, from the right front corner round the back to the left front corner
    a = np.radians(np.linspace(-138, 138, 44))
    centre = np.array([0.0, -0.022, 0.0])
    height = 1.502 + 0.030 * np.cos(a) - 0.006 * np.cos(2 * a)
    rx, ry = 0.082, 0.082
    base = np.stack([centre[0] - 0 + rx * np.sin(a), centre[1] + ry * np.cos(a), height], 1)
    out = np.stack([np.sin(a), np.cos(a), 0 * a], 1)
    front = shaped(np.abs(np.degrees(a)), 70, 138)
    rows = []
    # (away from the neck, up) of the section: stand, roll, fall
    for o, u in ((0.004, -0.012), (0.003, 0.012), (0.004, 0.030), (0.009, 0.041), (0.018, 0.045), (0.028, 0.040), (0.038, 0.026), (0.048, 0.008),
                 (0.057, -0.012), (0.066, -0.032), (0.074, -0.050)):
        fall = max(0.0, 0.045 - u) if o > 0.015 else 0.0
        oo = o * (1 + 0.10 * front) + 0.0
        uu = u - fall * (0.35 * front)
        lean = -0.010 * front
        rows.append(base + out * (oo + 0.0)[:, None] + UP * (uu + lean)[:, None])
    pts = np.stack(rows)
    pts[..., :] += (0.0022 * noise(pts.reshape(-1, 3), 0.05, 9)).reshape(pts.shape[:2])[..., None] * out[None]
    m = grid(pts, mat=cloth)
    if (m.face_normals()[-40:] * np.array([0, 0, 1.0])).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    m = m.subdivide(1)
    # lay the fall on the shoulders: look at the coat from above and outside
    flat = m.v[:, :2] - centre[:2]
    away = np.concatenate([flat / np.linalg.norm(flat, axis=1, keepdims=True), np.zeros((len(m.v), 1))], 1)
    look = away * 0.62 + UP * 0.78
    look /= np.linalg.norm(look, axis=1, keepdims=True)
    outer = shaped(np.linalg.norm(flat, axis=1), 0.100, 0.112)
    hits, ok, _ = surface.ray(m.v + look * 0.12, -look, 0.20)
    lift = np.where(ok, ((hits - m.v) * look).sum(1) + 0.0075, 0)
    m.v += look * (np.maximum(lift, -0.012) * outer)[:, None]
    border = np.zeros(len(m.v), bool)
    m.smooth(3, 0.45, keep_border=False)
    m = m.rim(0.0045, 0.012)
    w = fig.body_weights(m.v)
    stiff = single(fig.rig, spine_03=1.0)
    k = 0.55 * (1 - shaped(m.v[:, 2], 1.44, 1.49))[:, None] + 0.45
    neck = [i for i, n in enumerate(fig.rig.names) if n in ("neck_01", "head")]
    w[:, fig.rig.index["spine_03"]] += w[:, neck].sum(1)
    w[:, neck] = 0
    m.w = w * (1 - k * 0.4) + stiff * k * 0.4
    return m


def on_cloth(coat_mesh, surface, centre, width, height, columns, rows, lift, mat, sag=0.0, top_extra=0.0):
    """A patch that lies on a garment: a grid round a point on the surface, following it at a distance `lift`."""
    c, tri, _ = surface.nearest(np.asarray([centre]))
    normal = surface.sample(surface.vertex_normal, where=c, tri=tri)[0]
    normal[2] *= 0.3
    normal /= np.linalg.norm(normal)
    across = np.cross(UP, normal)
    across /= np.linalg.norm(across)
    down = np.cross(normal, across)
    u = np.linspace(-0.5, 0.5, columns)
    v = np.linspace(-0.5, 0.5, rows)
    uu, vv = np.meshgrid(u, v)
    p = c[0] + across * (uu * width)[..., None] + down * (vv * height)[..., None]
    flat = p.reshape(-1, 3)
    hits, ok, _ = surface.ray(flat + normal * 0.10, np.repeat(-normal[None], len(flat), 0), 0.25)
    # a stiff patch bridges the folds under it
    height_ = np.where(ok, ((hits - flat) * normal).sum(1), 0.0).reshape(rows, columns)
    height_ = np.clip(height_, np.median(height_) - 0.02, np.median(height_) + 0.03)
    top_ = height_.copy()
    for _ in range(24):
        q = np.pad(top_, 1, mode="edge")
        blur = (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4
        top_ = np.maximum(height_, blur)
    for _ in range(3):
        q = np.pad(top_, 1, mode="edge")
        top_ = (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 8 + top_ / 2
    flat = flat + normal * top_.reshape(-1, 1)
    bulge = lift * (1 + 0.0 * uu) + sag * (np.cos(uu * np.pi) * np.cos(vv * np.pi * 0.9)) ** 0.7
    pts = flat.reshape(rows, columns, 3) + normal * bulge[..., None]
    m = grid(pts, mat=mat)
    if (m.face_normals() @ normal).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    return m, normal, across, down


def pockets(fig, coat_mesh):
    cloth = part("pockets", "Cloth", "canvas", outfit="A", colour=tuple(c * 1.10 for c in COAT), waxed=True)
    iron = part("iron", "Gear", "iron", outfit="A", colour=(0.20, 0.19, 0.18))
    surface = Surface(coat_mesh)
    out = []
    for sign in (1, -1):
        spot = np.array([sign * 0.235, -0.135, 0.790])
        bag, normal, across, down = on_cloth(coat_mesh, surface, spot, 0.150, 0.180, 11, 12, 0.0045, cloth, sag=0.010)
        out.append(bag.subdivide(1).rim(0.0050, 0.0))
        flap, normal, across, down = on_cloth(coat_mesh, surface, spot + [0, 0, 0.082], 0.160, 0.062, 11, 6, 0.013, cloth, sag=0.004)
        out.append(flap.subdivide(1).rim(0.0040, 0.006))
        c, tri, _ = surface.nearest([spot + [0, 0, 0.062]])
        out.append(put(rivet(0.0068, iron), c[0] + normal * 0.0205, across, normal))
    for m in out:
        m.w = surface.sample(coat_mesh.w, m.v)
    return join(out)


def sash(fig, surfaces):
    """The side colour: a wide cloth round the waist, a knot on the left hip and two hanging ends."""
    cloth = part("sash", "Side", "sash", outfit="A", colour=(0.62, 0.59, 0.53))
    count = 96
    centre = np.array([0.0, -0.040, 1.075])
    heights = np.linspace(-0.082, 0.082, 15)
    angles, radii, frame = girdle(surfaces, centre, UP, FRONT, heights, count)
    r = np.array([blur_ring(row, 2) for row in radii]) + 0.004
    a = angles[None, :]
    k = np.linspace(-1, 1, len(heights))[:, None]
    # gathered folds that run round the body and drift up and down
    folds = 0
    for n, (freq, drift, amount, phase) in enumerate(((3.1, 1.7, 0.0042, 0.3), (5.3, -1.1, 0.0030, 2.0), (8.7, 2.3, 0.0016, 4.0))):
        wave = np.sin(freq * k * 1.9 + drift * np.sin(a + phase) + 0.9 * np.sin(2 * a + 1.3 * phase) + phase)
        folds = folds + amount * (1 - np.abs(wave)) ** 0.8
    pinch = np.exp(-((((a - 1.02 + np.pi) % (2 * np.pi)) - np.pi) / 0.35) ** 2)
    zed = heights[:, None] * (1 - 0.30 * pinch) + 0.010 * np.sin(a + 0.6) + 0.004 * np.sin(3 * a)
    body = grid(on_girdle(frame, np.broadcast_to(a, folds.shape), zed, r + folds + 0.003), closed_u=True, mat=cloth)
    if (body.face_normals() * (body.centres() - centre)).sum(1).mean() < 0:
        body.f, body.uv = body.f[:, ::-1], body.uv[:, ::-1]
    body = body.rim(0.004, 0.014)
    body.w = no_thighs(fig, fig.body_weights(body.v))
    SASH_BAND[0] = len(body.f)
    # the knot, over the left hip towards the front
    knot_angle = 1.02
    j = int(round(knot_angle / (2 * np.pi) * count)) % count
    spot = on_girdle(frame, angles[j], 0.0, r[7, j] + 0.020)
    outward = spot - centre
    outward[2] = 0
    outward /= np.linalg.norm(outward)
    side = np.cross(UP, outward)
    pieces = []
    loop = [spot + side * x + UP * z + outward * o for x, z, o in
            ((-0.030, 0.026, -0.006), (-0.004, 0.034, 0.016), (0.026, 0.012, 0.020), (0.030, -0.020, 0.010), (0.000, -0.034, 0.014),
             (-0.028, -0.014, 0.014))]
    ring = spline(loop, 30, closed=True)
    section = lambda n, f, amp: np.stack([np.cos(t := np.arange(n) / n * 2 * np.pi) * (1 + amp * np.sin(f * t)),
                                          0.62 * np.sin(t) * (1 + amp * np.sin(f * t + 1))], 1)
    pieces.append(tube(ring, 0.0165 + 0.003 * np.sin(np.arange(30) * 0.9), closed=True, up=outward, mat=cloth, profile=section(14, 5, 0.16)))
    band = spline([spot + side * -0.022 + outward * 0.006 + UP * 0.010, spot + outward * 0.034 + UP * 0.004,
                   spot + side * 0.022 + outward * 0.006 - UP * 0.010], 12)
    pieces.append(tube(band, [0.012, 0.015, 0.017, 0.018, 0.019, 0.019, 0.019, 0.019, 0.018, 0.017, 0.015, 0.012], mat=cloth, up=UP,
                       profile=section(14, 4, 0.14), caps=True))
    knot_w = single(fig.rig, pelvis=0.75, spine_01=0.25)
    for p in pieces:
        rigid(p, knot_w)
    # hanging ends
    tails = []
    for chain, start, width, lean, seed in (("sash_front", spot + side * 0.012 - UP * 0.012 + outward * 0.012, 0.105, 0.0, 1),
                                            ("sash_back", None, 0.115, 0.0, 2)):
        rig = fig.rig
        bones = ["%s_%02d" % (chain, k) for k in (1, 2, 3)]
        line = np.array([rig.head(b) for b in bones] + [rig.tails[rig.index[bones[-1]]]])
        o = rig.rest[rig.index[bones[0]], :3, 2].copy()
        o[2] = 0
        o /= np.linalg.norm(o)
        if start is None:
            top = line[0] + UP * 0.02
        else:
            top = start
        path = spline(np.concatenate([[top], line[1:]]), 26)
        across = np.cross(UP, o)
        cols = 11
        u = np.linspace(-0.5, 0.5, cols)[None, :]
        t = np.linspace(0, 1, 26)[:, None]
        spread = width * (0.34 + 0.66 * shaped(t, 0, 0.45))
        ripple = 0.010 * np.sin(u * 2 * np.pi * 1.35 + seed + 1.2 * t) * shaped(t, 0.0, 0.25) + 0.012 * (1 - shaped(t, 0, 0.3)) * np.cos(u * np.pi * 3)
        pts = path[:, None] + across * (u * spread)[..., None] + o * (ripple + 0.006 * np.sin(5 * t + seed))[..., None]
        pts[-1, :, 2] += 0.012 * np.sin(u[0] * 5 + seed)
        flat = pts.reshape(-1, 3)
        hits, ok, _ = surfaces[0].ray(flat + o * 0.16, np.repeat(-o[None], len(flat), 0), 0.30)
        need = np.where(ok, ((hits - flat) * o).sum(1) + 0.010, -1).reshape(pts.shape[:2]).max(axis=1)
        need = np.clip(need, 0, 0.09)
        for _ in range(6):
            need[1:-1] = np.maximum(need[1:-1], (need[:-2] + need[2:]) / 2)
        for _ in range(3):
            need[1:-1] = (need[:-2] + 2 * need[1:-1] + need[2:]) / 4
        pts = pts + o * need[:, None, None]
        m = grid(pts[::-1], mat=cloth)
        if (m.face_normals() @ o).mean() < 0:
            m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
        m = m.subdivide(1)
        m = m.rim(0.0032, 0.010)
        m.w = chain_weights(fig, m.v, {chain: bones}, line[0, 2] + 0.0, 0.03, hold=np.repeat(knot_w[None], len(m.v), 0))
        tails.append(m)
    return join([body] + pieces + tails), (frame, angles, r)


def no_thighs(fig, w):
    """Belts and coats hang on the pelvis: what the thighs would pull goes to the pelvis."""
    w = w.copy()
    p = fig.rig.index["pelvis"]
    for i, name in enumerate(fig.rig.names):
        if name.startswith("thigh"):
            w[:, p] += w[:, i]
            w[:, i] = 0
    return w


def belt(fig, surfaces, outfit="A", height=0.058, z=1.078, pouches=True):
    leather = part("belt", "Gear", "leather", outfit=outfit, colour=(0.036, 0.022, 0.015))
    tab_part = part("straps", "Gear", "leather", outfit=outfit, colour=(0.046, 0.030, 0.021))
    iron = part("iron", "Gear", "iron", outfit=outfit, colour=(0.20, 0.19, 0.18))
    bag_part = part("pouches", "Gear", "leather", outfit=outfit, colour=(0.030, 0.021, 0.016))
    count = 80
    centre = np.array([0.0, -0.040, z])
    angles, radii, frame = girdle(surfaces, centre, UP, FRONT, [-height * 0.4, 0, height * 0.4], count)
    r = blur_ring(radii.max(0), 3) - 0.0015
    path = on_girdle(frame, angles, 0.006 * np.sin(angles + 2.2), r)
    outward = on_girdle(frame, angles, 0 * angles, r + 0.1) - on_girdle(frame, angles, 0 * angles, r)
    outward /= np.linalg.norm(outward, axis=1, keepdims=True)
    out = [strap(path, outward, height, 0.0065, leather, bulge=0.0012, segments=4)]
    hips = single(fig.rig, pelvis=0.62, spine_01=0.38)
    out[0].w = no_thighs(fig, fig.body_weights(out[0].v))

    def at(degrees):
        x = (np.radians(degrees) % (2 * np.pi)) / (2 * np.pi) * count
        i = int(round(x)) % count
        return path[i], outward[i], np.cross(UP, outward[i])

    p, o, s = at(-4)
    b = buckle(0.074, 0.080, 0.0042, iron, 8)
    out.append(rigid(put(b, p + o * 0.011, s, o), hips))
    for k in range(3):
        p, o, s = at(-20 - 7.5 * k)
        out.append(rigid(put(torus(0.0052, 0.0014, iron, 12, 5), p + o * 0.0080, s, o), hips))
    # iron rings on leather tabs: what the crews hook their lines to
    for degrees in (-48, 78, 112):
        p, o, s = at(degrees)
        tab = [p + UP * 0.040 + o * 0.0065, p + UP * 0.030 + o * 0.0100, p + o * 0.0110, p - UP * 0.032 + o * 0.0100, p - UP * 0.046 + o * 0.0110,
               p - UP * 0.050 + o * 0.0030]
        line = spline(tab, 14)
        tangent = np.gradient(line, axis=0)
        outs = np.cross(s, tangent)
        outs *= np.sign((outs @ o).mean())
        outs[-3:] = o
        out.append(rigid(strap(line, outs, 0.026, 0.0034, tab_part, closed=False, across=s), hips))
        out.append(rigid(put(torus(0.0245, 0.0042, iron, 22, 8), p - UP * 0.066 + o * 0.0125, s, o + UP * 0.25), hips))
        for dz in (0.018, -0.016):
            out.append(rigid(put(rivet(0.0042, iron), p + UP * dz + o * 0.0140, s, o), hips))
    if pouches:
        for degrees, w, h, d in ((-104, 0.105, 0.120, 0.045), (-138, 0.080, 0.100, 0.040)):
            p, o, s = at(degrees)
            bag = box((w, h, d), 0.16, 1, bag_part)
            bag.v[:, 0] *= 1 + 0.10 * shaped(-bag.v[:, 1], -h / 2, h / 2)
            bag.v[:, 2] += 0.35 * d * 0.25 * np.cos(bag.v[:, 0] / w * np.pi) * np.cos(bag.v[:, 1] / h * np.pi)
            here = p + o * (0.010 + d / 2) - UP * (h * 0.36)
            out.append(rigid(put(bag, here, s, o), hips))
            lid = [here + UP * (h * 0.50) - o * d * 0.5, here + UP * (h * 0.535) - o * d * 0.1, here + UP * (h * 0.53) + o * d * 0.34,
                   here + UP * (h * 0.44) + o * d * 0.66, here + UP * (h * 0.22) + o * d * 0.70, here + UP * (h * 0.02) + o * d * 0.70]
            line = spline(lid, 12)
            tangent = np.gradient(line, axis=0)
            outs = np.cross(s, tangent)
            if (outs[-1] @ o) < 0:
                outs = -outs
            out.append(rigid(strap(line, outs, w * 1.10, 0.0035, bag_part, closed=False, across=s, segments=4), hips))
            out.append(rigid(put(buckle(0.022, 0.026, 0.0019, iron), here + UP * (h * 0.04) + o * (d * 0.70 + 0.0065), s, o), hips))
            tongue = spline([here + UP * (h * 0.24) + o * (d * 0.70 + 0.004), here + UP * (h * 0.02) + o * (d * 0.70 + 0.005),
                             here - UP * (h * 0.20) + o * (d * 0.60 + 0.004)], 8)
            out.append(rigid(strap(tongue, o, 0.015, 0.0026, tab_part, closed=False, across=s), hips))
    return join(out)


def guard(fig, outfit="A", start=0.34, end=0.955, ribs=11):
    """A heavy padded forearm guard over the left sleeve: quilted channels, rolled edges, three straps."""
    pad = part("guards", "Gear", "padded", outfit=outfit, colour=(0.032, 0.0235, 0.0185))
    edge = part("guard edge", "Gear", "leather", outfit=outfit, colour=(0.020, 0.015, 0.0125))
    strap_part = part("straps", "Gear", "leather", outfit=outfit, colour=(0.046, 0.030, 0.021))
    iron = part("iron", "Gear", "iron", outfit=outfit, colour=(0.20, 0.19, 0.18))
    elbow, y, x, front, length = fig.limb_frame("forearm_l")
    ts = np.linspace(start, end, 15)
    count = ribs * 8
    angles, radii, frame = girdle([fig.tights_surface], elbow, y, x, ts * length, count, far=0.12)
    r = np.array([blur_ring(row, 4) for row in radii])
    rows = []
    bend = shaped(ts, start, start + 0.05) * (1 - shaped(ts, end - 0.05, end))
    for i, t in enumerate(ts):
        channel = np.abs(np.cos(angles * ribs / 2)) ** 0.55
        thick = 0.0155 + 0.0050 * channel * bend[i] + 0.006 * shaped(1 - t, 1 - 0.55, 1 - start)
        rows.append(on_girdle(frame, angles, t * length + 0 * angles, r[i] + thick))
    m = grid(np.stack(rows), closed_u=True, mat=pad)
    if (m.face_normals() * (m.centres() - elbow - y * ((m.centres() - elbow) @ y)[:, None])).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    out = [m]
    coarse = slice(0, count, 4)
    for i, size in ((0, 0.0085), (len(ts) - 1, 0.0070)):
        ring = on_girdle(frame, angles[coarse], ts[i] * length + 0 * angles[coarse], r[i][coarse] + (0.0165 if i == 0 else 0.0125))
        out.append(tube(ring, size, 8, closed=True, up=y, mat=edge))
    hand = [0.46, 0.66, 0.86]
    for t in hand:
        i = int(np.argmin(np.abs(ts - t)))
        rr = r[i][coarse] + 0.0212 - 0.0012 * (t > 0.6)
        a = angles[coarse]
        path = on_girdle(frame, a, t * length + 0.004 * np.cos(a), rr)
        outward = on_girdle(frame, a, t * length + 0 * a, rr + 0.1) - path
        out.append(strap(path, outward, 0.021, 0.0034, strap_part))
        j = int(np.argmin(np.abs((a - np.radians(35) + np.pi) % (2 * np.pi) - np.pi)))
        o = outward[j] / np.linalg.norm(outward[j])
        tangent = path[(j + 1) % len(a)] - path[j - 1]
        out.append(put(buckle(0.028, 0.030, 0.0022, iron), path[j] + o * 0.0048, tangent, o))
        for off in (2, 3):
            k = (j + off) % len(a)
            oo = outward[k] / np.linalg.norm(outward[k])
            out.append(put(rivet(0.0032, iron), path[k] + oo * 0.0034, tangent, oo))
    m = join(out)
    along = ((m.v - elbow) @ y) / length
    k = shaped(along, 0.50, 0.92)
    m.w = np.zeros((len(m.v), len(fig.rig.names)))
    m.w[:, fig.rig.index["lowerarm_l"]] = 1 - k
    m.w[:, fig.rig.index["lowerarm_twist_01_l"]] = k
    return m


def glove(fig):
    """The throwing glove on the right hand: thick leather, a palm patch, a knuckle strap."""
    leather = part("glove", "Gear", "leather", outfit="A", colour=(0.056, 0.034, 0.021))
    patch = part("glove palm", "Gear", "suede", outfit="A", colour=(0.034, 0.024, 0.018))
    m, along = hand_skin(fig, "r", 0.86)
    palm_dir = fig.rig.rest[fig.rig.index["hand_r"], :3, 2]
    wrist = fig.rig.head("hand_r")
    fingers = fig.rig.rest[fig.rig.index["hand_r"], :3, 1]
    m.uv = flatten(m, np.where(m.face_normals() @ palm_dir > 0.0, 1, 0), (m.v - wrist) @ fingers, "glove")
    m.offset(0.0022)
    c, n = m.centres(), m.face_normals()
    reach = (c - wrist) @ fingers
    palm = m.keep_faces((n @ palm_dir > 0.35) & (reach > 0.012) & (reach < 0.125))
    m.mat[:] = leather
    palm.relax_border(8)
    palm.offset(0.0016)
    palm.mat[:] = patch
    return [m, palm]


def hand_skin(fig, s, upto):
    """The hand and the forearm down to the elbow side fraction `upto`, cut from the skin."""
    skin = fig.skin
    along, radial = fig.along("forearm_" + s, skin.centres())
    c = skin.centres()
    sign = 1 if s == "l" else -1
    m = skin.keep_faces((along > upto) & (np.sign(c[:, 0]) == sign) & (np.abs(c[:, 0]) > 0.38) & (c[:, 2] > 0.8))
    return m, along


def headwrap(fig):
    """Strips of cloth wound round the head; ends above the brows."""
    cloth = part("head wrap", "Cloth", "gauze", outfit="A", colour=WRAP)
    head = fig.rig.head("head")
    centre = np.array([0.0, -0.050, 1.735])
    tilt = np.radians(16)
    axis = np.array([0, np.sin(tilt) * 0.5, np.cos(tilt)])
    axis /= np.linalg.norm(axis)
    count, rows = 72, 26
    a = np.arange(count) / count * 2 * np.pi
    x = FRONT - axis * (FRONT @ axis)
    x /= np.linalg.norm(x)
    y = np.cross(axis, x)
    # polar angle from the crown (0) down to the lower edge, lower at the back than over the brows
    front = 0.5 + 0.5 * np.cos(a)
    lower = np.radians(93 + 27 * (1 - front) ** 1.2 - 14 * front ** 2)
    pts = np.zeros((rows, count, 3))
    k = np.linspace(0.03, 1.0, rows)
    dirs = []
    for i in range(rows):
        phi = lower * k[i]
        d = (np.sin(phi) * np.cos(a))[:, None] * x + (np.sin(phi) * np.sin(a))[:, None] * y + np.cos(phi)[:, None] * axis
        dirs.append(d)
    dirs = np.array(dirs)
    flat = dirs.reshape(-1, 3)
    hits, ok, _ = fig.skin_surface.ray(centre + flat * 0.35, -flat, 0.35)
    r = np.where(ok, ((hits - centre) * flat).sum(1), 0.1).reshape(rows, count)
    # cover the ears instead of following them
    for i in range(rows):
        r[i] = blur_ring(np.maximum(r[i] * 0.0 + hull_radii(a, r[i]) * 0.985, 0), 3)
    s = k[:, None] * 4.1
    winding = s + 0.42 * np.sin(a[None] + 0.7) + 0.20 * np.sin(2 * a[None] + 2.0) + a[None] / (2 * np.pi)
    step = (winding % 1.0)
    band = 0.0022 + 0.0042 * step ** 0.7 * (1 - shaped(step, 0.90, 1.0))
    crease = 0.0011 * np.sin(winding * 2 * np.pi * 3 + 1.4 * np.sin(3 * a)[None])
    seam = shaped(k[:, None], 0.05, 0.2)
    pts = centre + dirs * (r + 0.0045 + (band + crease) * seam)[..., None]
    m = grid(pts, closed_u=True, mat=cloth)
    top = len(m.v)
    crown = centre + axis * (r[0].mean() + 0.0055)
    ring = np.arange(count)
    cap = np.stack([ring[0::2], np.roll(ring, -1)[0::2], np.roll(ring, -2)[0::2], np.full(count // 2, top)], 1)
    uv = np.stack([(np.concatenate([m.v, [crown]])[cap] - crown) @ x, (np.concatenate([m.v, [crown]])[cap] - crown) @ y], -1)
    m = Mesh(np.concatenate([m.v, [crown]]), np.concatenate([m.f, cap]), np.concatenate([m.uv, uv]), cloth)
    n = m.face_normals()
    if (n * (m.centres() - centre)).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    m = m.rim(0.004, 0.012)
    m.w = np.repeat(single(fig.rig, head=1.0)[None], len(m.v), 0)
    return m


def goggles(fig, wrap):
    """Dust goggles pushed up on the forehead."""
    iron = part("goggle frame", "Gear", "iron", outfit="A", colour=(0.16, 0.13, 0.10))
    glass = part("goggle glass", "Gear", "glass", outfit="A", colour=(0.020, 0.022, 0.022))
    pad = part("goggle pads", "Gear", "leather", outfit="A", colour=(0.030, 0.020, 0.015))
    band_part = part("goggle strap", "Gear", "leather", outfit="A", colour=(0.026, 0.020, 0.017))
    surface = Surface(wrap)
    out = []
    middle = np.array([0.0, -0.050, 1.752])
    centres = []
    for sign in (1, -1):
        d = np.array([sign * 0.30, -1.0, 0.20])
        d /= np.linalg.norm(d)
        hits, ok, _ = surface.ray([middle + d * 0.4], [-d], 0.4)
        spot = hits[0]
        n = d * 0.8 + np.array([sign * 0.05, -0.25, 0.12])
        n /= np.linalg.norm(n)
        side = np.cross(UP, n)
        a = np.arange(28) / 28 * 2 * np.pi

        def ring(radius, depth, squash=0.88):
            return np.stack([radius * np.cos(a), radius * squash * np.sin(a), 0 * a + depth], 1)

        cup = grid(np.stack([ring(0.0335, -0.012), ring(0.0345, -0.002), ring(0.0325, 0.006), ring(0.0300, 0.008)]), closed_u=True, mat=pad)
        shell = grid(np.stack([ring(0.0305, 0.004), ring(0.0305, 0.016), ring(0.0318, 0.0175), ring(0.0318, 0.0225), ring(0.0300, 0.0240),
                               ring(0.0268, 0.0235), ring(0.0262, 0.0200)]), closed_u=True, mat=iron)
        lens = grid(np.stack([ring(0.0264, 0.0205), ring(0.0200, 0.0222), ring(0.0110, 0.0234)]), closed_u=True, mat=glass)
        top = np.concatenate([lens.v, [[0, 0, 0.0238]]])
        r = 56 + np.arange(28)
        cap = np.stack([r[0::2], np.roll(r, -1)[0::2], np.roll(r, -2)[0::2], np.full(14, 84)], 1)
        lens = Mesh(top, np.concatenate([lens.f, cap]), np.concatenate([lens.uv, top[cap][..., :2]]), glass)
        for m in (cup, shell, lens):
            outward = m.centres() - [0, 0, -0.03 if m is lens else 0.012]
            if m is not lens:
                outward[:, 2] *= 0.3
            if (m.face_normals() * outward).sum(1).mean() < 0:
                m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
            out.append(put(m, spot + n * 0.006, side, n))
        for k in range(4):
            q = np.radians(45 + 90 * k)
            local = side * 0.0318 * np.cos(q) + np.cross(n, side) * 0.028 * np.sin(q)
            out.append(put(rivet(0.0021, iron), spot + n * 0.0265 + local, side, n + 0.4 * local / 0.03))
        centres.append((spot, n, side))
    (p1, n1, s1), (p2, n2, s2) = centres
    bridge = spline([p1 - s1 * 0.029 + n1 * 0.014, (p1 + p2) / 2 + (n1 + n2) / 2 * 0.012, p2 + s2 * 0.029 + n2 * 0.014], 9)
    out.append(tube(bridge, 0.0038, 8, mat=iron, up=UP))
    # the strap round the head
    axis = np.array([0, 0.34, 0.94])
    centre = middle + np.array([0, 0.01, -0.002])
    angles, radii, frame = girdle([surface], centre, axis, FRONT, [-0.006, 0.0, 0.006], 60, far=0.3)
    r = blur_ring(radii.max(0), 2) + 0.0008
    keep = np.abs((angles + np.pi) % (2 * np.pi) - np.pi) > np.radians(31)
    path = on_girdle(frame, angles, 0 * angles, r)[keep]
    outward = path - centre
    outward -= np.outer(outward @ axis, axis) / (axis @ axis)
    path = np.concatenate([[p1 + s1 * 0.031 + n1 * 0.010], path, [p2 - s2 * 0.031 + n2 * 0.010]])
    outward = np.concatenate([[n1], outward, [n2]])
    out.append(strap(path, outward, 0.021, 0.0032, band_part, closed=False))
    m = join(out)
    m.w = np.repeat(single(fig.rig, head=1.0)[None], len(m.v), 0)
    return m


def scarf(fig, below):
    """A dust scarf pulled up over the nose, bunched round the neck, with one end down the back."""
    cloth = part("scarf", "Cloth", "gauze", outfit="A", colour=SCARF)
    count, rows = 64, 17
    a = np.arange(count) / count * 2 * np.pi
    head = np.array([0.0, -0.050, 0.0])
    front = 0.5 + 0.5 * np.cos(a)
    top = 1.640 + 0.062 * front ** 1.6 - 0.004 * np.sin(a) ** 2
    bottom = 1.492 - 0.052 * front ** 2 + 0.018 * (1 - front)
    surface = fig.skin_surface
    pts = []
    for i in range(rows):
        t = i / (rows - 1)
        z = bottom + (top - bottom) * t
        c = np.array([0.0, -0.030 - 0.030 * t, 0.0])
        d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        o = c + UP * z[:, None]
        hits, ok, _ = surface.ray(o + d * 0.30, -d, 0.30)
        r = np.where(ok, ((hits - o) * d).sum(1), 0.07)
        r = np.maximum(blur_ring(hull_radii(a, r), 2), 0.074)
        r = np.minimum(r, 0.112 + 0.012 * (1 - t))
        slack = 0.010 + 0.016 * np.sin(np.pi * min(1.0, (1 - t) * 1.25)) + 0.010 * (1 - t)
        pts.append(o + d * (r + slack)[:, None])
    m = grid(np.stack(pts), closed_u=True, mat=cloth)
    if (m.face_normals() * (m.centres() - [0, -0.05, 1.6]) * [1, 1, 0]).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    n = len(m.v)
    ring = np.arange(n) // count
    pin = np.zeros(n)
    pin[ring == rows - 1] = 1.0
    pin[ring == rows - 2] = 0.5
    gap, normal, where, _ = surface.signed(m.v)
    target = m.v.copy()
    edge = ring >= rows - 2
    target[edge] = where[edge] + normal[edge] * 0.0055
    # natural lengths: much taller than the space it has, so it falls into rolls
    rest = m.v.copy()
    rest[:, 2] = 1.5 + (rest[:, 2] - 1.5) * 2.0
    rest[:, :2] = head[:2] + (rest[:, :2] - head[:2]) * 1.10
    colliders = [(fig.skin.v, fig.skin.f)] + [(s.mesh.v, s.mesh.f) for s in below]
    v = simulate("scarf1", m, colliders, pin=pin, target=target, frames=40, settle=8, rest=rest, mass=0.2, tension=12, compression=12, shear=4,
                 bending=0.10, thickness=0.004, distance=0.003, quality=5, self_distance=0.005)
    m.v = v
    m.smooth(1, 0.5)
    m = m.subdivide(1)
    m.v, _ = surface.push_out(m.v, 0.004)
    m = m.rim(0.0030, 0.010)
    w = fig.skin_surface.sample(fig.skin.w, m.v)
    rig = fig.rig
    out = np.zeros_like(w)
    t = shaped(m.v[:, 2], 1.50, 1.60)
    up = shaped(m.v[:, 2] + 0.35 * (-m.v[:, 1] - 0.05), 1.555, 1.645)
    out[:, rig.index["spine_03"]] = 1 - t
    out[:, rig.index["neck_01"]] = t * (1 - up)
    out[:, rig.index["head"]] = t * up
    m.w = out
    # two loose turns round the neck, over the collar opening
    rolls = []
    for number, (level, dip, size, grow_, turn0) in enumerate(((1.512, 0.040, 0.029, 0.013, 0.4), (1.545, 0.020, 0.025, 0.008, 2.6))):
        n = 80
        b = np.arange(n) / n * 2 * np.pi
        c = np.array([0.0, -0.036, 0.0]) + UP * (level - dip * np.cos(b) + 0.006 * np.sin(2 * b + turn0))[:, None]
        d = np.stack([np.sin(b), -np.cos(b), 0 * b], 1)
        hits, ok, _ = Surface(m).ray(c + d * 0.25, -d, 0.25)
        r = np.where(ok, ((hits - c) * d).sum(1), 0.08)
        r = blur_ring(np.clip(hull_radii(b, np.clip(r, 0.06, 0.135)), 0.07, 0.125), 5)
        path_ = c + d * (r + grow_ * 0.5)[:, None]
        sides = 26
        w_ = np.arange(sides) / sides * 2 * np.pi
        lobes = 0.80 + 0.20 * np.abs(np.sin(w_ * 2.5 + 0.4 + number)) + 0.10 * np.sin(w_ * 3 + number)
        ring_pts = []
        for i in range(n):
            twist = 2 * b[i] + turn0
            lob = np.interp((w_ + twist) % (2 * np.pi), np.append(w_, 2 * np.pi), np.append(lobes, lobes[0]))
            bulk = size * (1 + 0.16 * np.sin(b[i] * 3 + turn0) + 0.10 * np.sin(b[i] * 7 + number))
            ring_pts.append(path_[i] + (d[i] * (np.cos(w_) * lob * 0.80)[:, None] + UP * (np.sin(w_) * lob * 1.10)[:, None]) * bulk)
        roll = grid(np.stack(ring_pts), closed_u=True, closed_v=True, mat=cloth)
        mid_ = np.repeat(path_, sides, 0)
        if (roll.normals() * (roll.v - mid_)).sum(1).mean() < 0:
            roll.f, roll.uv = roll.f[:, ::-1], roll.uv[:, ::-1]
        t = shaped(roll.v[:, 2], 1.50, 1.60)
        roll.w = np.zeros((len(roll.v), len(rig.names)))
        roll.w[:, rig.index["spine_03"]] = 1 - 0.7 * t
        roll.w[:, rig.index["neck_01"]] = 0.7 * t
        rolls.append(roll)
    # the loose end down the back
    bones = ["scarf_01", "scarf_02", "scarf_03"]
    line = np.array([rig.head(b) for b in bones] + [rig.tails[rig.index[bones[-1]]]])
    path = spline(np.concatenate([[line[0] + [0.012, -0.030, 0.035]], line]), 28)
    cols = 11
    u = np.linspace(-0.5, 0.5, cols)[None, :]
    k = np.linspace(0, 1, 28)[:, None]
    width = 0.060 + 0.050 * shaped(k, 0.1, 0.7)
    ripple = 0.009 * np.sin(u * 2 * np.pi * 1.5 + 1.1 * k + 0.6) * shaped(k, 0.0, 0.2) + 0.010 * (1 - shaped(k, 0, 0.3)) * np.cos(u * 9)
    p = path[:, None] + np.array([1.0, 0, 0]) * (u * width)[..., None] + np.array([0, 1.0, 0]) * (ripple + 0.012)[..., None]
    tail = grid(p[::-1], mat=cloth)
    if (tail.face_normals() @ np.array([0, 1.0, 0])).mean() < 0:
        tail.f, tail.uv = tail.f[:, ::-1], tail.uv[:, ::-1]
    tail = tail.subdivide(1)
    for s in below:
        tail.v, _ = s.push_out(tail.v, 0.008)
    tail = tail.rim(0.003, 0.010)
    tail.w = chain_weights(fig, tail.v, {"scarf": bones}, line[0, 2], 0.03,
                           hold=np.repeat(single(rig, spine_03=0.8, neck_01=0.2)[None], len(tail.v), 0))
    return reduce(join([m] + rolls + [tail]), 0.55)


def arm_tie(fig, coat_mesh):
    """A strip of the side colour tied round the left upper arm."""
    cloth = part("arm tie", "Side", "sash", outfit="A", colour=(0.60, 0.57, 0.51))
    surface = Surface(coat_mesh)
    shoulder, y, x, front, length = fig.limb_frame("arm_l")
    a, radii, frame = girdle([surface], shoulder, y, front, np.linspace(0.50, 0.68, 7) * length, 40, far=0.16)
    r = np.array([blur_ring(row, 2) for row in radii])
    r = r.max(0) * 0.75 + r * 0.25
    rows = []
    for i, t in enumerate(np.linspace(-1, 1, 7)):
        fold = 0.0028 * (1 - np.abs(np.sin(t * 4.1 + 0.8 * np.sin(a) + 0.5)))
        rows.append(on_girdle(frame, a, (0.59 + 0.075 * t) * length + 0.006 * np.sin(a + 1), r[i] + 0.004 + fold - 0.003 * abs(t)))
    m = grid(np.stack(rows), closed_u=True, mat=cloth)
    axis_c = shoulder + y * ((m.centres() - shoulder) @ y)[:, None]
    if (m.face_normals() * (m.centres() - axis_c)).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    m = m.subdivide(1).rim(0.0035, 0.010)
    m.w = surface.sample(coat_mesh.w, m.v)
    j = 20
    spot = rows[3][j]
    o = spot - (shoulder + y * ((spot - shoulder) @ y))
    o /= np.linalg.norm(o)
    s = np.cross(y, o)
    knot = tube(spline([spot + s * -0.016 + o * 0.004, spot + o * 0.016 + y * 0.004, spot + s * 0.016 + o * 0.004], 9),
                [0.008, 0.011, 0.013, 0.014, 0.014, 0.014, 0.013, 0.011, 0.008], 10, mat=cloth, up=y, caps=True)
    pieces = [knot]
    for k, (lean, size) in enumerate(((0.35, 0.075), (-0.25, 0.060))):
        down = np.array([0, 0, -1.0]) + s * lean
        line = spline([spot + o * 0.010, spot + o * 0.020 + down * size * 0.4, spot + o * 0.013 + down * size], 10)
        pieces.append(strap(line, o, np.linspace(0.016, 0.034, 10), 0.0025, cloth, closed=False, segments=3))
    w = surface.sample(coat_mesh.w, [spot])[0]
    for p in pieces:
        rigid(p, w)
    return join([m] + pieces)


def build(fig, log=print):
    """Returns the list of clothing meshes, each with weights and parts."""
    out = {}
    trousers = legs.trousers(fig, "A", TROUSERS, log=log)
    out["trousers"] = trousers
    strap_part = part("straps", "Gear", "leather", outfit="A", colour=(0.046, 0.030, 0.021))
    left = [legs.binding(fig, strap_part, z) for z in legs.BINDS] + [legs.boot(fig, "A")]
    left = join(left)
    out["legs"] = join([left, mirror(left, fig.rig)])
    out["shirt"] = shirt(fig)
    out["coat"] = coat(fig, fig.padded([trousers, out["shirt"]]))
    outer = Surface(out["coat"])
    inner = Surface(out["shirt"])
    trunk = Surface(out["coat"].keep_faces(out["coat"].data["sleeve"][out["coat"].f].max(axis=1) < 0.4))
    out["collar"] = collar(fig, out["coat"])
    out["pockets"] = pockets(fig, out["coat"])
    out["sash"], _ = sash(fig, [trunk, inner])
    out["belt"] = belt(fig, [Surface(out["sash"].keep_faces(np.arange(len(out["sash"].f)) < SASH_BAND[0])), trunk])
    g = guard(fig)
    out["guards"] = join([g, mirror(g, fig.rig)])
    out["scarf"] = scarf(fig, [outer, Surface(out["collar"])])
    out["wrap"] = headwrap(fig)
    out["goggles"] = goggles(fig, out["wrap"])
    out["tie"] = arm_tie(fig, out["coat"])
    for i, m in enumerate(glove(fig)):
        m.w = m.w
        out["glove%d" % i] = m
    # one coat with thickness at its open edges
    whole = out["coat"]
    whole.mark_edges()
    out["coat"] = reduce(whole, 0.40).rim(0.0042, 0.022, rows=2)
    trousers.mark_edges()
    out["trousers"] = reduce(trousers, 0.38)
    return out
