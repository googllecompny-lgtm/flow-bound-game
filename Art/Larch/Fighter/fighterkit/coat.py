"""Outfit A's long work coat."""

import numpy as np

from .drape import drape
from .figure import shaped, table
from .mesh import Mesh
from .near import Surface
from .unwrap import flatten

BELT_Z = 1.075
HEM_Z = 0.430


def cut(fig):
    """The coat's pattern on the body: tights torso and arms, a skirt, open down the front."""
    t = fig.tights
    c = t.centres()
    keep = c[:, 2] > 0.995
    for s in "lr":
        along, radial = fig.along("forearm_" + s, c)
        keep &= ~((along > 0.60) & (radial < 0.12) & (np.sign(c[:, 0]) == (1 if s == "l" else -1)))
    neck = np.array([0.0, -0.030, 1.53])
    keep &= ~((c[:, 2] > 1.505) & (np.linalg.norm(c[:, :2] - neck[:2], axis=1) < 0.098))
    m = t.keep_faces(keep)
    loops = sorted(m.boundary_loops(), key=lambda l: m.v[l][:, 2].mean())
    hem = loops[0]
    arm = shaped(fig.arm_share(m.w), 0.15, 0.85)
    # room between body and cloth, bridging the hollow of the spine
    torso = table(m.v[:, 2], [(0.98, 0.036), (1.10, 0.046), (1.28, 0.036), (1.42, 0.022), (1.54, 0.015)])
    m.offset(torso * (1 - arm) + 0.020 * arm)
    m.smooth(6, 0.5, mask=(1 - arm) * shaped(m.v[:, 1], -0.03, 0.02))
    # straighten the cut above the hips, then hang the skirt from it, wider towards the hem
    m.v[hem, 2] = 0.985
    ring = m.v[hem].copy()
    centre = np.array([0.0, ring[:, 1].mean() + 0.005])
    rows = 13
    verts, faces, uv = [m.v], [m.f], None
    previous = np.array(hem)
    base = len(m.v)
    angle = np.arctan2(ring[:, 0], -(ring[:, 1] - centre[1]))               # 0 at the front, +-pi at the back
    order = 1 if np.sum(np.diff(np.unwrap(angle))) > 0 else -1
    for r in range(1, rows + 1):
        k = r / rows
        z = 0.985 + (HEM_Z - 0.985) * k
        flare = 1.0 + 0.52 * k + 0.06 * k * k
        reach = 0.030 * k
        p = ring.copy()
        out = ring[:, :2] - centre
        out_unit = out / np.linalg.norm(out, axis=1, keepdims=True)
        p[:, :2] = centre + out * (1 + (flare - 1) * np.array([0.92, 1.0])) + out_unit * reach
        p[:, 2] = z
        current = base + np.arange(len(hem))
        base += len(hem)
        verts.append(p)
        a, b = previous, np.roll(previous, -1)
        c2, d = np.roll(current, -1), current
        faces.append(np.stack([b, a, d, c2], axis=1))
        previous = current
    skirt = np.concatenate([np.zeros(len(m.v)), np.repeat(np.arange(1, rows + 1) / rows, len(hem))])
    arm = np.concatenate([arm, np.zeros(rows * len(hem))])
    m = Mesh(np.concatenate(verts), np.concatenate(faces), data={"skirt": skirt, "sleeve": arm})
    normals_ok(m)
    # cut down the front (and a short vent at the back)
    m = slit(m, lambda p: (np.abs(p[:, 0]) < 1e-3) & (p[:, 1] < -0.02))
    m = slit(m, lambda p: (np.abs(p[:, 0]) < 1e-3) & (p[:, 1] > 0.02) & (p[:, 2] < 0.80))
    return m


def normals_ok(m):
    c = m.centres()
    n = m.face_normals()
    i = (m.data["skirt"][m.f[:, 0]] > 0.1)
    if ((c[i, :2] * n[i, :2]).sum(axis=1)).mean() < 0:
        bad = i | (m.data["skirt"][m.f[:, 2]] > 0)
        m.f[bad] = m.f[bad][:, ::-1]


def slit(m, where):
    """Splits the mesh along the vertices picked by `where`: faces on the -x side get their own copies."""
    pick = where(m.v)
    edges, corner = m.edges()
    c = m.centres()
    right = c[:, 0] < 0
    on = np.nonzero(pick)[0]
    # an end vertex of the slit inside the cloth stays in one piece
    border = {v for loop in m.boundary_loops() for v in loop}
    deg = {v: 0 for v in on}
    for a, b in edges:
        if pick[a] and pick[b]:
            deg[a] += 1
            deg[b] += 1
    split = [v for v in on if deg[v] == 2 or v in border]
    table_ = np.arange(len(m.v))
    table_[split] = len(m.v) + np.arange(len(split))
    f = m.f.copy()
    f[right] = np.where(f[right] >= 0, table_[f[right]], -1)
    out = Mesh(np.concatenate([m.v, m.v[split]]), f, m.uv, m.mat,
               None if m.w is None else np.concatenate([m.w, m.w[split]]),
               {k: np.concatenate([d, d[split]]) for k, d in m.data.items()})
    out.data["edge"] = np.concatenate([out.data.get("edge", np.zeros(len(m.v))), np.zeros(0)]) if False else np.zeros(len(out.v))
    return out


def front_side(m):
    """-1 for the wearer's right panel, +1 for the left one, by the faces around each vertex."""
    c = m.centres()[:, 0]
    total = np.zeros(len(m.v))
    for k in range(4):
        ok = m.f[:, k] >= 0
        np.add.at(total, m.f[ok, k], c[ok])
    return np.sign(total)


def build(fig, under, log=print):
    """under: the body with everything worn beneath the coat, as one closed mesh."""
    m = cut(fig)
    side = front_side(m)
    # open the front: the panels slide apart round the body
    gap = table(m.v[:, 2], [(0.40, 0.085), (0.75, 0.070), (0.98, 0.036), (1.08, 0.030), (1.25, 0.050), (1.42, 0.066), (1.56, 0.058)])
    front = shaped(-m.v[:, 1], -0.01, 0.06)
    x = np.abs(m.v[:, 0])
    reach = 0.17
    x2 = np.where(x < reach, gap + x * (reach - gap) / reach, x)
    m.v[:, 0] = np.where(front > 0, side * (x * (1 - front) + x2 * front), m.v[:, 0])
    # the back vent opens a little towards the hem
    back = (m.v[:, 1] > 0.02) & (m.v[:, 2] < 0.80)
    m.v[back, 0] += side[back] * 0.012 * (0.80 - m.v[back, 2]) / 0.4 * shaped(0.06 - np.abs(m.v[back, 0]), 0, 0.06)
    m = m.subdivide(1)
    surface = Surface(under)
    m.v, _ = surface.push_out(m.v, 0.012)

    panels, grain = fig.panels(m, m.data["sleeve"])
    m.uv = flatten(m, panels, grain, "coat")
    m.data.update(px=m.v[:, 0].copy(), py=m.v[:, 1].copy())
    # What holds the coat: the neck, the cuffs under the guards, and the belt that pulls it in.
    z = m.v[:, 2]
    neck = np.array([0.0, -0.030])
    pin = 1 - shaped(np.linalg.norm(m.v[:, :2] - neck, axis=1), 0.105, 0.135)
    pin[z < 1.46] = 0
    cuff = np.zeros(len(m.v))
    sleeve = m.data["sleeve"]
    for s in "lr":
        along, radial = fig.along("forearm_" + s, m.v)
        mine = (radial < 0.12) & (np.sign(m.v[:, 0]) == (1 if s == "l" else -1))
        cuff = np.maximum(cuff, np.where(mine, shaped(along, 0.48, 0.56), 0))
    skirt = m.data["skirt"]
    belt = np.where((sleeve < 0.3) & (skirt <= 0), 1 - shaped(np.abs(z - BELT_Z), 0.018, 0.032), 0)
    target = m.v.copy()
    gap_, normal, where, _ = surface.signed(m.v)
    target = np.where((belt > 0)[:, None], where + normal * 0.0135, target)
    target = np.where((cuff > 0)[:, None], where + normal * 0.012, target)
    pin = np.maximum.reduce([pin, cuff, belt])
    m.data.update(belt=belt, cuff=cuff)
    m = drape("coat", m, [(under.v, under.f)], pin, target, frames=44, settle=16, grow=0.055, mass=0.5, tension=25, compression=25, shear=10,
              bending=0.7, thickness=0.007, distance=0.003, quality=4, self_distance=0.004, log=log)
    m.data["side"] = front_side(m)
    d = m.data
    trunk = d["sleeve"] < 0.55
    m.mark_seam(0, d["py"] + 0.028, m.v[:, 2] + np.abs(m.v[:, 0]) * trunk * 0.0, trunk & (np.abs(d["px"]) > 0.09))
    m.mark_seam(1, d["px"], m.v[:, 2], trunk & (d["py"] > 0.0))
    around = np.arctan2(m.v[:, 1] + 0.025, m.v[:, 2] - 1.44)
    m.mark_seam(2, d["sleeve"] - 0.45, around * 0.09)
    return m
