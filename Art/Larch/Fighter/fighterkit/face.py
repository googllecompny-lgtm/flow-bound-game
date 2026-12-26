"""Skin, eyes, lashes, brows and cropped hair."""

import numpy as np

from .figure import shaped
from .mesh import Mesh, grid, join
from .near import Surface
from .parts import noise, part, rigid, single
from .unwrap import flatten

SKIN = (0.375, 0.205, 0.135)
HAIR = (0.030, 0.022, 0.017)


def eyeball(fig, side):
    """One surface: white, iris and a slightly raised cornea. The uv is a disc seen from the front."""
    mat = part("eye", "Eye", "eye", outfit="both", colour=(0.8, 0.8, 0.8))
    helper = fig.group("helper-l-eye")
    low, high = helper.v.min(0), helper.v.max(0)
    radius = (high[0] - low[0]) / 2
    centre = np.array([(low[0] + high[0]) / 2, high[1] - radius, (low[2] + high[2]) / 2])
    around, rings = 36, 20
    a = np.arange(around) / around * 2 * np.pi
    theta = np.radians(np.concatenate([np.linspace(2.5, 26, 11), np.linspace(32, 118, rings - 11)]))
    bulge = 0.00105 * (1 - shaped(np.degrees(theta), 15, 25))
    r = radius + bulge
    rows = [centre + np.stack([np.sin(t) * np.cos(a) * k, 0 * a - np.cos(t) * k, np.sin(t) * np.sin(a) * k], 1) for t, k in zip(theta, r)]
    m = grid(np.stack(rows), closed_u=True, mat=mat)
    reach = theta / np.radians(125) * 0.5
    ring = np.arange(len(m.f)) // around
    col = np.arange(len(m.f)) % around
    for k, (dr, dc) in enumerate(((0, 0), (0, 1), (1, 1), (1, 0))):
        q, ang = reach[ring + dr], (col + dc) * 2 * np.pi / around
        m.uv[:, k] = np.stack([0.5 + q * np.cos(ang), 0.5 + q * np.sin(ang)], 1)
    tip = len(m.v)
    top = centre - [0, radius + 0.00105, 0]
    ids = np.arange(around)
    cap = np.stack([ids[0::2], np.roll(ids, -1)[0::2], np.roll(ids, -2)[0::2], np.full(around // 2, tip)], 1)
    uv = np.zeros((len(cap), 4, 2)) + 0.5
    for k in range(3):
        ang = cap[:, k] * 2 * np.pi / around
        uv[:, k] = 0.5 + np.stack([np.cos(ang), np.sin(ang)], 1) * reach[0]
    m = Mesh(np.concatenate([m.v, [top]]), np.concatenate([m.f, cap]), np.concatenate([m.uv, uv]), mat)
    if (m.face_normals() * (m.centres() - centre)).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    if side == "r":
        m.v[:, 0] *= -1
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
        m.uv[..., 0] = 1 - m.uv[..., 0]
    return rigid(m, single(fig.rig, head=1.0))


def iris_height(q):
    return q


def _uv_lookup(mesh):
    """A function from uv to a point on a small patch."""
    tris, source, corners = mesh.triangles()
    uv = np.stack([mesh.uv[source, corners[:, k]] for k in range(3)], 1)
    v = mesh.v[tris]

    def at(u, w):
        p = np.array([u, w])
        a, b, c = uv[:, 0], uv[:, 1], uv[:, 2]
        det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        w1 = ((p[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (p[1] - a[:, 1])) / det
        w2 = ((b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (p[0] - a[:, 0]) * (b[:, 1] - a[:, 1])) / det
        w0 = 1 - w1 - w2
        best = np.argmax(np.minimum(np.minimum(w0, w1), w2))
        return w0[best] * v[best, 0] + w1[best] * v[best, 1] + w2[best] * v[best, 2]
    return at


def strand(points, width, out, mat, taper=0.15):
    """A single flat hair along a few points; its uv lies on the solid patch of the hair texture."""
    p = np.asarray(points)
    t = np.gradient(p, axis=0)
    side = np.cross(t, out)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    k = np.linspace(0, 1, len(p))
    w = width * (1 - (1 - taper) * k ** 1.5)
    left, right = p - side * w[:, None] / 2, p + side * w[:, None] / 2
    n = len(p)
    v = np.empty((2 * n, 3))
    v[0::2], v[1::2] = left, right
    f = np.array([(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 1)])
    uv = np.zeros((n - 1, 4, 2))
    uv[:] = [[0.90, 0.02], [0.97, 0.02], [0.97, 0.08], [0.90, 0.08]]
    return Mesh(v, f, uv, mat)


def lashes(fig):
    mat = part("hair", "Hair", "hair", outfit="both", colour=HAIR)
    out = []
    rng = np.random.default_rng(3)
    centre = np.array([0.0313, -0.1348, 1.706])
    for name, count, width in (("helper-l-eyelashes-2", 58, 0.00034), ("helper-l-eyelashes-1", 34, 0.00026)):
        patch = fig.group(name)
        at = _uv_lookup(patch)
        lo, hi = patch.uv[patch.f >= 0].min(0), patch.uv[patch.f >= 0].max(0)
        # which way does the patch run from the lid outwards?
        corners = [at(lo[0] + 0.5 * (hi[0] - lo[0]), w) for w in (lo[1], hi[1])]
        flip = np.linalg.norm(corners[0] - centre) > np.linalg.norm(corners[1] - centre)
        for i in range(count):
            u = lo[0] + (hi[0] - lo[0]) * (0.02 + 0.96 * (i + rng.uniform(-0.3, 0.3)) / (count - 1))
            u = min(max(u, lo[0] + 1e-5), hi[0] - 1e-5)
            u2 = min(max(u + (hi[0] - lo[0]) * rng.uniform(-0.03, 0.03), lo[0] + 1e-5), hi[0] - 1e-5)
            length = rng.uniform(0.70, 1.0)
            pts = []
            for k in (0.0, 0.35, 0.7, 1.0):
                w = k * length
                w = lo[1] + (hi[1] - lo[1]) * (1 - w if flip else w)
                pts.append(at(u + (u2 - u) * k, min(max(w, lo[1] + 1e-6), hi[1] - 1e-6)))
            out.append(strand(pts, width, np.array([0.1, -0.5, 1.0]), mat, 0.12))
    m = join(out)
    return m


def brows(fig):
    mat = part("hair", "Hair", "hair", outfit="both", colour=HAIR)
    rng = np.random.default_rng(8)
    out = []
    surface = fig.skin_surface
    line_x = np.array([0.0125, 0.022, 0.034, 0.045, 0.0545])
    line_z = np.array([1.7225, 1.7262, 1.7290, 1.7272, 1.7215]) + BROW_LIFT
    half = np.array([0.0036, 0.0042, 0.0038, 0.0026, 0.0012])
    count = 330
    for i in range(count):
        s = rng.uniform(0, 1) ** 0.9
        x = 0.0125 + s * 0.042
        z = np.interp(x, line_x, line_z)
        spread = np.interp(x, line_x, half)
        t = rng.uniform(-1, 1)
        z0 = z + t * spread
        lean = np.radians(np.interp(s, [0, 0.18, 0.5, 1.0], [72, 38, 14, -20]) - t * 16 + rng.uniform(-9, 9))
        length = np.interp(s, [0, 0.3, 0.8, 1.0], [0.0055, 0.0085, 0.0085, 0.0060]) * rng.uniform(0.75, 1.1)
        d = np.array([np.cos(lean), np.sin(lean)])
        pts2 = np.array([[x, z0] + d * length * k + np.array([0, -0.0010 * k * k]) for k in (0, 0.33, 0.66, 1.0)])
        origins = np.column_stack([pts2[:, 0], np.full(4, -0.30), pts2[:, 1]])
        hits, ok, tri = surface.ray(origins, np.tile([0, 1.0, 0], (4, 1)), 0.4)
        if not ok.all():
            continue
        n = surface.sample(surface.vertex_normal, where=hits, tri=tri)
        lift = np.array([-0.0002, 0.0006, 0.0010, 0.0007])
        out.append(strand(hits + n * lift[:, None], rng.uniform(0.00030, 0.00046), n.mean(0), mat, 0.18))
    return join(out)


BROW_LIFT = 0.0


def both_sides(m):
    from .parts import mirror
    return join([m, mirror(m)])


def scalp_amount(points):
    """0..1: how much hair grows here: a natural hair line over the forehead, round the ears and down to the nape."""
    x, y, z = np.abs(points[:, 0]), points[:, 1], points[:, 2]
    line = 1.7760 - 0.16 * np.clip(x - 0.030, 0, 1) - 3.0 * np.clip(x - 0.052, 0, 1) * 0.35       # over the forehead
    back = np.clip((y + 0.105) / 0.10, 0, 1)                                                 # 0 at the temple, 1 behind the ear
    line = line * (1 - back) + (1.662 - 0.030 * np.clip((y + 0.02) / 0.05, 0, 1)) * back
    return shaped(z - line, -0.005, 0.009)


def hair(fig):
    """Cropped hair: thousands of short cards that lie back along the skull."""
    mat = part("hair", "Hair", "hair", outfit="both", colour=HAIR)
    rng = np.random.default_rng(21)
    skin = fig.skin
    c = skin.centres()
    n = skin.face_normals()
    area = np.linalg.norm(skin.face_normals(False), axis=1)
    grow = scalp_amount(c)
    ear = (np.abs(c[:, 0]) > 0.0725) & (c[:, 1] > -0.085) & (c[:, 1] < -0.020) & (c[:, 2] < 1.735) & (c[:, 2] > 1.66)
    chance = area * grow * (c[:, 2] > 1.6) * ~ear
    crown = np.array([0.0, -0.010, 1.815])
    count = 3600
    picks = rng.choice(len(c), count, p=chance / chance.sum())
    corner = rng.dirichlet([1, 1, 1, 1], count)
    f = np.where(skin.f < 0, skin.f[:, [0]], skin.f)[picks]
    root = (skin.v[f] * corner[..., None]).sum(1)
    normal = n[picks]
    # combed: forwards and to the side in front, down at the back and the sides
    away = root - crown
    flow = away - normal * (away * normal).sum(1, keepdims=True)
    flow /= np.maximum(np.linalg.norm(flow, axis=1, keepdims=True), 1e-6)
    top = shaped(root[:, 2], 1.755, 1.80)[:, None]
    flow = flow + top * np.array([0.35, -0.45, 0.0])
    flow += rng.normal(0, 0.22, flow.shape)
    flow -= normal * (flow * normal).sum(1, keepdims=True)
    flow /= np.linalg.norm(flow, axis=1, keepdims=True)
    height = shaped(root[:, 2], 1.68, 1.79)
    length = (0.007 + 0.017 * height) * rng.uniform(0.75, 1.2, count)
    lift = (0.18 + 0.40 * height) * rng.uniform(0.7, 1.3, count)
    width = 0.0062 * rng.uniform(0.8, 1.2, count)
    side = np.cross(normal, flow)
    rows = []
    for k, bend in ((0.0, 0.0), (0.5, 0.36), (1.0, 0.55)):
        p = root + flow * (length * k)[:, None] + normal * (length * lift * bend * 1.6 + 0.0008 * (k > 0) - 0.0006 * (k == 0))[:, None]
        w = width * (1.0 if k < 1 else 0.85)
        rows.append((p - side * w[:, None] / 2, p + side * w[:, None] / 2))
    v = np.stack([rows[0][0], rows[0][1], rows[1][0], rows[1][1], rows[2][0], rows[2][1]], 1).reshape(-1, 3)
    base = np.arange(count)[:, None] * 6
    faces = np.concatenate([base + [0, 1, 3, 2], base + [2, 3, 5, 4]])
    which = rng.integers(0, 8, count)
    u0, u1 = which / 8 * 0.86 + 0.004, (which + 1) / 8 * 0.86 - 0.004
    uv = np.zeros((2 * count, 4, 2))
    for half, (a, b) in enumerate(((0.03, 0.5), (0.5, 0.97))):
        uv[half * count:(half + 1) * count] = np.stack([np.stack([u0, 0 * u0 + a], 1), np.stack([u1, 0 * u0 + a], 1),
                                                        np.stack([u1, 0 * u0 + b], 1), np.stack([u0, 0 * u0 + b], 1)], 1)
    m = Mesh(v, faces, uv, mat)
    # shading like a soft volume, not like loose cards: stored for the custom normals
    m.data["soft"] = np.ones(len(m.v))
    m.w = fig.skin_surface.sample(skin.w, m.v)
    return m


def covered(points, normals, surfaces, reach=0.05):
    """True where something lies over the skin."""
    out = np.zeros(len(points), dtype=bool)
    for s in surfaces:
        _hits, ok, _ = s.ray(points + normals * 0.0003, normals, reach)
        out |= ok
    return out


def visible_skin(fig, clothes, zones, margin=4):
    """The part of the skin that shows, with some rings of faces under the clothes' edges."""
    skin = fig.skin
    n = skin.normals()
    surfaces = [Surface(m) for m in clothes]
    hidden = covered(skin.v, n, surfaces)
    keep = ~hidden & zones(skin.v)
    edges, _ = skin.neighbours()
    for _ in range(margin):
        grown = keep.copy()
        grown[edges[keep[edges[:, 0]], 1]] = True
        grown[edges[keep[edges[:, 1]], 0]] = True
        keep = grown
    return keep & zones(skin.v)


def skin_layout(fig):
    """One texture layout for the skin of both outfits: head, neck, arms and hands, the face larger than the rest."""
    skin = fig.skin
    c, n = skin.centres(), skin.face_normals()
    head = (c[:, 2] > 1.50) & (np.abs(c[:, 0]) < 0.12)
    share = fig.arm_share(skin.w) + sum(skin.w[:, i] for i, name in enumerate(fig.rig.names)
                                        if name.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky"))
    arm = share[skin.f].mean(1) > 0.35
    label = np.full(len(c), -1)
    grain = skin.v[:, 2].copy()
    label[head] = np.where(c[head, 1] > -0.045, 2, 0)                       # back of the head, face
    neck = head & (c[:, 2] < 1.60) & ~((c[:, 1] < -0.06) & (c[:, 2] > 1.585))
    label[neck] = np.where(c[neck, 1] > -0.03, 4, 3)
    ear = head & (np.abs(c[:, 0]) > 0.0735) & (c[:, 1] > -0.09) & (c[:, 1] < -0.015) & (c[:, 2] > 1.655) & (c[:, 2] < 1.745)
    label[ear] = np.where(c[ear, 0] > 0, 5, 6)
    for s, sign, base in (("l", 1, 10), ("r", -1, 20)):
        mine = arm & (np.sign(c[:, 0]) == sign) & ~head
        a, y, x, front, _length = fig.limb_frame("arm_" + s)
        palm = fig.rig.rest[fig.rig.index["hand_" + s], :3, 2]
        wrist = fig.rig.head("hand_" + s)
        fingers = fig.rig.rest[fig.rig.index["hand_" + s], :3, 1]
        on_hand = mine & ((c - wrist) @ fingers > -0.012)
        up = np.array([0, 0, 1.0]) - y * y[2]
        label[mine] = base + np.where(n[mine] @ up > 0.0, 0, 1)
        label[on_hand] = base + np.where(n[on_hand] @ palm > 0.05, 3, 2)
        v = (np.sign(skin.v[:, 0]) == sign) & (share > 0.35)
        grain[v] = -((skin.v[v] - a) @ y)
    use = label >= 0
    m = skin.keep_faces(use)
    m.data["origin_local"] = np.nonzero(np.isin(np.arange(len(skin.v)), np.unique(skin.f[use][skin.f[use] >= 0])))[0].astype(float)
    m.uv = flatten(m, label[use], grain[np.unique(skin.f[use][skin.f[use] >= 0])], "skin")
    size = {0: 2.1, 2: 0.8, 3: 1.0, 4: 0.8, 5: 1.3, 6: 1.3, 12: 1.15, 13: 1.0, 22: 1.15, 23: 1.0}
    factor = np.array([size.get(int(k), 0.85) for k in label[use]])
    m.uv = m.uv * factor[:, None, None]
    m.mat[:] = part("skin", "Skin", "skin", outfit="both", colour=SKIN)
    m.face_label = label[use]
    m.face_factor = factor
    return m, np.nonzero(use)[0]
