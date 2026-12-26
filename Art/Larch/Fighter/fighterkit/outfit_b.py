"""Outfit B: short leather jerkin over a quilted layer, one big padded shoulder guard, taped arms, a side-colour cloth from the
shoulder, knee guards, a woven half-mask, cropped hair."""

import numpy as np

from . import legs
from .drape import drape, simulate
from .reduce import reduce
from .figure import shaped, table
from .mesh import Mesh, grid, join, tube
from .unwrap import flatten
from .outfit_a import FRONT, UP, SASH_BAND, belt, chain_weights, hand_skin, no_thighs
from .parts import (Surface, blur_ring, box, buckle, girdle, hull_radii, mirror, noise, on_girdle, part, put, rigid, rivet, single, spline,
                    strap, torus)

LEATHER = (0.034, 0.0205, 0.0140)
QUILT = (0.060, 0.056, 0.052)
TROUSERS = (0.024, 0.0245, 0.027)
TAPE = (0.290, 0.245, 0.185)
MASK = (0.062, 0.051, 0.041)


def torso(fig, low, high, neck_radius, arm_limit, low_z, room):
    t = fig.tights
    c = t.centres()
    arm = fig.arm_share(t.w)[t.f].mean(axis=1)
    keep = (c[:, 2] > low) & (c[:, 2] < high) & (arm < arm_limit)
    keep &= ~((c[:, 2] > 1.49) & (np.linalg.norm(c[:, :2] - [0.0, -0.030], axis=1) < neck_radius))
    keep &= np.abs(c[:, 0]) < 0.32
    m = t.keep_faces(keep)
    m.data["arm"] = fig.arm_share(m.w)
    m.offset(room(m.v[:, 2]) if callable(room) else room)
    return m


def quilted(fig, under):
    """The padded layer: a standing collar, short caps over the shoulders, a skirt that shows under the jerkin."""
    cloth = part("quilt", "Cloth", "quilt", outfit="B", colour=QUILT)
    m = torso(fig, 0.995, 1.70, 0.082, 0.62, 0.985, lambda z: table(z, [(0.98, 0.022), (1.15, 0.018), (1.45, 0.012), (1.6, 0.010)]))
    loops = sorted(m.boundary_loops(), key=lambda l: m.v[l][:, 2].mean())
    hem = loops[0]
    m.relax_border(4, loops=loops[1:])
    m.v[hem, 2] = 0.985
    ring = m.v[hem].copy()
    centre = np.array([0.0, ring[:, 1].mean()])
    rows = 6
    verts, faces = [m.v], [m.f]
    previous, base = np.array(hem), len(m.v)
    for r in range(1, rows + 1):
        k = r / rows
        out = ring[:, :2] - centre
        p = ring.copy()
        p[:, :2] = centre + out * (1 + 0.15 * k) + out / np.linalg.norm(out, axis=1, keepdims=True) * 0.006 * k
        p[:, 2] = 0.985 - 0.185 * k
        current = base + np.arange(len(hem))
        base += len(hem)
        verts.append(p)
        faces.append(np.stack([np.roll(previous, -1), previous, current, np.roll(current, -1)], 1))
        previous = current
    skirt = np.concatenate([np.zeros(len(m.v)), np.repeat(np.arange(1, rows + 1) / rows, len(hem))])
    m = Mesh(np.concatenate(verts), np.concatenate(faces), data={"skirt": skirt})
    from .coat import normals_ok, slit
    normals_ok(m)
    m = slit(m, lambda p: (np.abs(p[:, 0]) < 1e-3) & (p[:, 1] < -0.02) & (p[:, 2] < 0.925))
    m = slit(m, lambda p: (np.abs(p[:, 0]) < 1e-3) & (p[:, 1] > 0.02) & (p[:, 2] < 0.93))
    m = m.subdivide(1)
    s = Surface(under)
    m.v, _ = s.push_out(m.v, 0.008)
    panels, grain = fig.panels(m)
    m.uv = flatten(m, panels, grain, "quilt")
    m.data.update(px=m.v[:, 0].copy(), py=m.v[:, 1].copy())
    pin = shaped(m.v[:, 2], 1.02, 1.06)
    v = simulate("quilt1", m, [(under.v, under.f)], pin=pin, target=m.v.copy(), frames=30, settle=2, grow=0.03, mass=0.5, tension=25,
                 compression=25, shear=12, bending=2.0, thickness=0.004, distance=0.003, quality=4, self_collision=False)
    m.v = v
    m = m.subdivide(1)
    m.mat[:] = cloth
    m.mark_seam(0, m.data["py"] + 0.028, m.v[:, 2] + np.abs(m.v[:, 0]))
    chains = {}
    for side in "lr":
        for place in ("front", "side", "back"):
            chains["%s_%s" % (place, side)] = ["coat_%s_%02d_%s" % (place, k, side) for k in (1, 2)]
    tail = chain_weights(fig, m.v, chains, 0.985)
    hold = no_thighs(fig, fig.body_weights(m.v))
    k = shaped(m.v[:, 2], 0.93, 1.02)[:, None]
    m.w = tail * (1 - k) + hold * k
    # the standing collar
    a = np.radians(np.linspace(-152, 152, 46))
    rows = []
    for u, o in ((-0.020, 0.0085), (0.0, 0.004), (0.016, 0.004), (0.032, 0.006), (0.046, 0.009)):
        z = 1.512 + 0.028 * np.cos(a) + u
        d = np.stack([np.sin(a), np.cos(a), 0 * a], 1)
        c = np.array([0.0, -0.034, 0.0]) + UP * z[:, None] + np.array([0, -0.25, 0]) * max(0.0, u)
        hits, ok, _ = fig.skin_surface.ray(c + d * 0.3, -d, 0.3)
        r = np.where(ok, ((hits - c) * d).sum(1), 0.07)
        r = np.minimum(r, 0.105)
        for _ in range(6):
            r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
        rows.append(c + d * (r + 0.007 + o)[:, None])
    c = grid(np.stack(rows), mat=cloth)
    if (c.face_normals() * (c.centres() - [0, -0.04, 1.5]) * [1, 1, 0]).sum(1).mean() < 0:
        c.f, c.uv = c.f[:, ::-1], c.uv[:, ::-1]
    c = c.subdivide(1).rim(0.0075, 0.012)
    w = fig.body_weights(c.v)
    rig = fig.rig
    keep = np.zeros_like(w)
    t = shaped(c.v[:, 2], 1.50, 1.60)
    keep[:, rig.index["spine_03"]] = 1 - 0.55 * t
    keep[:, rig.index["neck_01"]] = 0.55 * t
    c.w = keep
    return m, c


def jerkin(fig, under):
    """Heavy leather, sleeveless, closed over the chest with straps, ending at the hip."""
    leather = part("jerkin", "Gear", "leather", outfit="B", colour=LEATHER, scale="body")
    m = torso(fig, 0.945, 1.70, 0.100, 0.24, 0.945, lambda z: table(z, [(0.94, 0.036), (1.08, 0.034), (1.25, 0.030), (1.45, 0.022), (1.6, 0.018)]))
    m.smooth(4, 0.5, mask=shaped(m.v[:, 1], -0.02, 0.03) * (1 - np.clip(m.data["arm"] * 3, 0, 1)))
    loops = sorted(m.boundary_loops(), key=lambda l: m.v[l][:, 2].mean())
    m.v[loops[0], 2] = 0.938 + 0.012 * np.cos(np.arctan2(m.v[loops[0], 0], -m.v[loops[0], 1]) * 2)
    m.relax_border(8, loops=loops[1:])
    m = m.subdivide(1)
    s = Surface(under)
    m.v, _ = s.push_out(m.v, 0.009)
    panels, grain = fig.panels(m)
    m.uv = flatten(m, panels, grain, "jerkin")
    m.data.update(px=m.v[:, 0].copy(), py=m.v[:, 1].copy())
    z = m.v[:, 2]
    gap, normal, where, _ = s.signed(m.v)
    waist = 1 - shaped(np.abs(z - 1.078), 0.018, 0.034)
    target = np.where(waist[:, None] > 0, where + normal * 0.0085, m.v)
    pin = np.maximum(waist, shaped(z, 1.44, 1.49))
    m = drape("jerkin", m, [(under.v, under.f)], pin, target, frames=34, settle=12, grow=0.04, mass=0.8, tension=40, compression=40,
              shear=25, bending=6.0, thickness=0.005, distance=0.003, quality=4, self_collision=False, fine=10)
    m.mat[:] = leather
    # leather does not crumple at a cut edge: even out the armholes
    holes = np.zeros(len(m.v))
    for loop in m.boundary_loops():
        if m.v[loop][:, 2].mean() > 1.05:
            holes[loop] = 1
    edges, degree = m.neighbours()
    for _ in range(9):
        spread = holes.copy()
        np.maximum.at(spread, edges[:, 0], holes[edges[:, 1]] * 0.93)
        np.maximum.at(spread, edges[:, 1], holes[edges[:, 0]] * 0.93)
        holes = spread
    m.relax_border(8, loops=[l for l in m.boundary_loops() if m.v[l][:, 2].mean() > 1.05])
    m.smooth(8, 0.5, mask=shaped(holes, 0.45, 0.85))
    m.v, _ = s.push_out(m.v, 0.006)
    m.mark_seam(0, m.data["py"] + 0.028, m.v[:, 2] + np.abs(m.v[:, 0]))
    m.mark_seam(1, m.data["px"], m.v[:, 2], m.data["py"] > 0.0)
    w = no_thighs(fig, fig.body_weights(m.v))
    m.w = w
    return m


def jerkin_details(fig, m):
    """The overlapping front edge with its straps, and a panel over each shoulder."""
    panel = part("jerkin panels", "Gear", "leather", outfit="B", colour=(0.024, 0.015, 0.011))
    strap_part = part("straps", "Gear", "leather", outfit="B", colour=(0.046, 0.030, 0.021))
    iron = part("iron", "Gear", "iron", outfit="B", colour=(0.20, 0.19, 0.18))
    surface = Surface(m)
    c = m.centres()
    over = m.keep_faces((c[:, 0] > -0.125) & (c[:, 0] < 0.035 + 0.03 * (c[:, 2] - 1.1)) & (c[:, 1] < -0.03) & (c[:, 2] > 1.065) & (c[:, 2] < 1.455))
    over.relax_border(16)
    over.v, _ = surface.push_out(over.v, 0.0)
    over.offset(0.0045)
    over.mat[:] = panel
    out = [over.rim(0.0036, 0.0)]
    top = Surface(join([Mesh(m.v, m.f, np.zeros((len(m.f), 4, 2)), m.mat), Mesh(over.v, over.f, np.zeros((len(over.f), 4, 2)), over.mat)]))
    for z in (1.155, 1.235, 1.315, 1.390):
        xs = np.linspace(-0.045, 0.098, 13)
        o = np.stack([xs, 0 * xs - 0.45, z + 0.006 * np.sin(xs * 20)], 1)
        hits, ok, _ = top.ray(o, np.repeat(-FRONT[None], len(o), 0), 1.0)
        line = hits[ok]
        n = top.sample(top.vertex_normal, line)
        for _ in range(3):
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        line = line + n * 0.0022
        out.append(strap(line, n, 0.022, 0.0034, strap_part, closed=False))
        i = 8
        t = line[i + 1] - line[i - 1]
        out.append(put(buckle(0.030, 0.032, 0.0023, iron), line[i] + n[i] * 0.0045, t, n[i]))
        for j in (1, 2, 11):
            out.append(put(rivet(0.0036, iron), line[j] + n[j] * 0.0034, t, n[j]))
    for item in out:
        item.w = no_thighs(fig, fig.body_weights(item.v))
    return join(out)


def shoulder_guard(fig, under):
    """Three padded plates over the left shoulder, held by a strap across the chest."""
    pad = part("shoulder guard", "Gear", "padded", outfit="B", colour=(0.028, 0.0185, 0.0135))
    edge = part("guard edge", "Gear", "leather", outfit="B", colour=(0.018, 0.013, 0.011))
    strap_part = part("straps", "Gear", "leather", outfit="B", colour=(0.046, 0.030, 0.021))
    iron = part("iron", "Gear", "iron", outfit="B", colour=(0.20, 0.19, 0.18))
    surfaces = [Surface(u) for u in under] + [fig.tights_surface]
    shoulder, y, x, front, length = fig.limb_frame("arm_l")
    # axis of the plates: along the arm, a little flatter than the arm itself
    axis = y * 0.90 + np.array([0.45, 0, 0.0])
    axis /= np.linalg.norm(axis)
    up = UP - axis * (UP @ axis)
    up /= np.linalg.norm(up)
    count = 60
    centre = shoulder - UP * 0.020
    hs = np.linspace(-0.075, 0.190, 16)
    angles, radii, frame = girdle(surfaces, centre, axis, up, hs, count, far=0.24, hull=False)
    d = (angles + np.pi) % (2 * np.pi) - np.pi
    order = np.argsort(d)
    d, radii = d[order], radii[:, order]
    keep = np.abs(d) < np.radians(112)
    d, radii = d[keep], radii[:, keep]
    base = np.array([np.clip(row, 0.055, 0.115) for row in radii])
    for _ in range(5):
        base[:, 1:-1] = (base[:, :-2] + 2 * base[:, 1:-1] + base[:, 2:]) / 4
        base[1:-1] = (base[:-2] + 2 * base[1:-1] + base[2:]) / 4
    out = []
    rig = fig.rig
    clav = single(rig, clavicle_l=0.8, spine_03=0.2)
    mid = single(rig, clavicle_l=0.45, upperarm_twist_01_l=0.55)
    low = single(rig, upperarm_twist_01_l=0.7, upperarm_l=0.3)
    for number, (h0, h1, lift, spread, w0, w1) in enumerate(((0.092, 0.185, 0.013, 84, mid, low), (0.022, 0.118, 0.020, 98, clav, mid),
                                                             (-0.062, 0.048, 0.027, 84, clav, clav))):
        rows = 12
        t = np.linspace(0, 1, rows)
        cols = 40
        a = np.radians(np.linspace(-spread, spread, cols))
        pts = np.zeros((rows, cols, 3))
        for i in range(rows):
            h = h0 + (h1 - h0) * t[i]
            r = np.array([np.interp(aa, d, np.array([np.interp(h, hs, base[:, j]) for j in range(len(d))])) for aa in a])
            pad_h = 0.0065 * np.abs(np.sin(np.pi * (t[i] * 3))) ** 0.6 * (1 - 0.6 * np.abs(a) / np.radians(spread))
            crown = 0.010 * np.cos(a / np.radians(spread) * np.pi / 2) * np.sin(np.pi * (0.15 + 0.7 * t[i]))
            hh = h + 0.012 * (np.abs(a) / np.radians(spread)) ** 2 * (1 if number else 0.5)
            pts[i] = on_girdle(frame, a, hh + 0 * a, r + lift + pad_h + crown)
        m = grid(pts, mat=pad)
        c0 = centre + axis * ((m.centres() - centre) @ axis)[:, None]
        if (m.face_normals() * (m.centres() - c0)).sum(1).mean() < 0:
            m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
        border = np.concatenate([pts[0], pts[1:, -1], pts[-1, ::-1][1:], pts[1:-1, 0][::-1]])
        plate = m.subdivide(1).rim(0.0085, 0.0)
        roll = tube(spline(border, 90, closed=True), 0.0056, 7, closed=True, up=UP, mat=edge)
        for item in (plate, roll):
            k = shaped(((item.v - centre) @ axis - h0) / (h1 - h0), 0.1, 0.9)[:, None]
            item.w = w0 * (1 - k) + w1 * k
            out.append(item)
        for aa in (-0.62, 0.62):
            i = rows - 2 if number < 2 else rows - 3
            j = int((aa + 1) / 2 * (cols - 1))
            p = pts[i, j]
            o = p - (centre + axis * ((p - centre) @ axis))
            o /= np.linalg.norm(o)
            out.append(rigid(put(rivet(0.0068, iron, 10), p + o * 0.0010, axis, o), w1 if number else low))
    return join(out)


def chest_strap(fig, trunk):
    """The strap that holds the shoulder guard: over the left shoulder, under the right arm."""
    strap_part = part("straps", "Gear", "leather", outfit="B", colour=(0.046, 0.030, 0.021))
    iron = part("iron", "Gear", "iron", outfit="B", colour=(0.20, 0.19, 0.18))
    axis = np.array([-0.62, 0.0, 0.55])
    axis /= np.linalg.norm(axis)
    centre = np.array([-0.010, -0.035, 1.335])
    count = 90
    angles, radii, frame = girdle([trunk], centre, axis, FRONT, [-0.014, 0, 0.014], count, far=0.5)
    r = blur_ring(radii.max(0), 3) - 0.0005
    path = on_girdle(frame, angles, 0 * angles, r)
    outward = path - centre
    outward -= np.outer(outward @ axis, axis)
    outward /= np.linalg.norm(outward, axis=1, keepdims=True)
    out = [strap(path, outward, 0.036, 0.0044, strap_part, segments=3, bulge=0.0008)]
    out[0].w = no_thighs(fig, fig.body_weights(out[0].v))
    front = np.argmax(path @ FRONT - np.abs(path[:, 2] - 1.31) * 0.6)
    for i, kind in ((front, "ring"), (front + 5, "buckle")):
        i %= count
        o = outward[i]
        t = path[(i + 1) % count] - path[i - 1]
        w = fig.body_weights(path[i][None])[0]
        if kind == "ring":
            out.append(rigid(put(torus(0.0265, 0.0044, iron, 24, 8), path[i] + o * 0.0075, t, o), w))
        else:
            out.append(rigid(put(buckle(0.046, 0.050, 0.0030, iron), path[i] + o * 0.0062, t, o), w))
    return join(out)


def cape(fig, under):
    """The side colour: a strip of cloth from the left shoulder down the back to the thigh."""
    cloth = part("cape", "Side", "sash", outfit="B", colour=(0.62, 0.59, 0.53))
    rows, cols = 44, 21
    surface = Surface(under)
    u = np.linspace(0, 1, cols)
    v = np.linspace(0, 1, rows)
    pts = np.zeros((rows, cols, 3))
    for i, t in enumerate(v):
        z = 1.468 - 0.80 * t
        x0 = 0.015 + 0.015 * t
        x1 = 0.175 + 0.085 * shaped(t, 0, 0.6)
        x = x0 + (x1 - x0) * u
        y = 0.10 + 0.10 * shaped(t, 0.0, 0.5) + 0.010 * np.cos(u * np.pi * 4)
        pts[i] = np.stack([x, y, z + 0.018 * (1 - t) * np.sin(u * np.pi)], 1)
    m = grid(pts[::-1], mat=cloth)
    if (m.face_normals()[:, 1]).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    row = rows - 1 - np.arange(len(m.v)) // cols
    m.v, _ = surface.push_out(m.v, 0.010)
    # at the top it is gathered under the guard
    target = m.v.copy()
    top = row <= 1
    ux = np.tile(u, rows)
    gather = target.copy()
    gather[:, 0] = 0.050 + 0.105 * ux + 0.004 * np.sin(ux * 31)
    gather[:, 1] += 0.008 * np.cos(ux * 2 * np.pi * 4.5)
    target[top] = gather[top]
    target[top], _ = surface.push_out(target[top], 0.009)
    pin = np.where(row == 0, 1.0, np.where(row == 1, 0.8, 0.0))
    stop = box((0.16, 0.16, 0.42), 0.2, 1)               # fills the gap between the legs, so the cloth is not caught there
    stop.v += [0.0, 0.010, 0.72]
    v2 = simulate("cape1", m, [(under.v, under.f), (stop.v, stop.f)], pin=pin, target=target, frames=46, settle=14, mass=0.25, tension=15, compression=15, shear=6,
                  bending=0.15, thickness=0.006, distance=0.003, quality=5, self_distance=0.005, grow=0.03)
    m.v = v2
    m = m.subdivide(1)
    m.v, _ = surface.push_out(m.v, 0.006)
    # a worn, uneven lower edge
    low = shaped(-m.v[:, 2], -0.72, -0.66)
    m.v[:, 2] += low * 0.012 * noise(m.v * [1, 1, 0.0], 0.02, 11)
    m = m.rim(0.0030, 0.012)
    bones = {"outer": ["cape_outer_%02d" % k for k in (1, 2, 3, 4)], "inner": ["cape_inner_%02d" % k for k in (1, 2, 3, 4)]}
    hold = np.repeat(single(fig.rig, spine_03=0.75, clavicle_l=0.25)[None], len(m.v), 0)
    m.w = chain_weights(fig, m.v, bones, 1.42, 0.05, hold=hold)
    return m


def waistcloth(fig, surfaces):
    """A narrow band of the side colour under the belt."""
    cloth = part("waist cloth", "Side", "sash", outfit="B", colour=(0.60, 0.57, 0.51))
    count = 96
    centre = np.array([0.0, -0.040, 1.078])
    heights = np.linspace(-0.055, 0.055, 11)
    angles, radii, frame = girdle(surfaces, centre, UP, FRONT, heights, count)
    r = np.array([blur_ring(row, 2) for row in radii]) + 0.0055
    a = angles[None]
    k = np.linspace(-1, 1, len(heights))[:, None]
    folds = 0
    for freq, drift, amount, phase in ((3.4, -1.5, 0.0036, 1.3), (6.1, 1.2, 0.0026, 0.4), (9.4, -2.1, 0.0014, 3.0)):
        folds = folds + amount * (1 - np.abs(np.sin(freq * k * 1.8 + drift * np.sin(a + phase) + 0.8 * np.sin(2 * a + phase) + phase))) ** 0.8
    zed = heights[:, None] + 0.006 * np.sin(a + 2.0) + 0.003 * np.sin(4 * a)
    m = grid(on_girdle(frame, np.broadcast_to(a, folds.shape), zed, r + folds + 0.002), closed_u=True, mat=cloth)
    if (m.face_normals() * (m.centres() - centre)).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    m = m.subdivide(1).rim(0.0035, 0.012)
    m.w = no_thighs(fig, fig.body_weights(m.v))
    return m


def taped(fig):
    """Cloth tape round the left forearm and palm."""
    tape = part("tape", "Cloth", "tape", outfit="B", colour=TAPE)
    elbow, y, x, front, length = fig.limb_frame("forearm_l")
    count, rows = 40, 46
    ts = np.linspace(0.30, 1.03, rows)
    angles, radii, frame = girdle([fig.skin_surface], elbow, y, x, ts * length, count, far=0.10)
    r = np.array([blur_ring(row, 1) for row in radii])
    turns = 10.5
    k = np.linspace(0, 1, rows)[:, None]
    winding = k * turns + angles[None] / (2 * np.pi) + 0.10 * np.sin(angles[None] * 1.0 + 1) + 0.05 * np.sin(k * 40)
    step = winding % 1.0
    h = 0.0022 + 0.0024 * step * (1 - shaped(step, 0.88, 1.0)) + 0.0006 * np.sin(5 * angles[None] + 3 * np.floor(winding))
    m = grid(on_girdle(frame, np.broadcast_to(angles[None], h.shape), ts[:, None] * length, r + h), closed_u=True, mat=tape)
    c0 = elbow + y * ((m.centres() - elbow) @ y)[:, None]
    if (m.face_normals() * (m.centres() - c0)).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    m = m.rim(0.0025, 0.006)
    m.w = fig.skin_surface.sample(fig.skin.w, m.v)
    out = [m]
    # round the palm
    rig = fig.rig
    wrist = rig.head("hand_l")
    hand = rig.rest[rig.index["hand_l"]]
    fingers, palm = hand[:3, 1], hand[:3, 2]
    for reach, lean, width in ((0.062, 0.10, 0.020), (0.076, -0.10, 0.019), (0.045, 0.34, 0.019)):
        axis = fingers + np.cross(palm, fingers) * lean
        axis /= np.linalg.norm(axis)
        centre = wrist + fingers * reach
        a, rr, fr = girdle([fig.skin_surface], centre, axis, palm, [-width * 0.35, 0, width * 0.35], 30, far=0.075)
        q = blur_ring(rr.max(0), 1)
        q = np.minimum(q, 0.055) + 0.0012
        path = on_girdle(fr, a, 0 * a, q)
        outward = path - centre
        band = strap(path, outward, width, 0.0020, tape)
        band.w = fig.skin_surface.sample(fig.skin.w, band.v)
        fingers_i = [i for i, n in enumerate(rig.names) if n[:-2].endswith(("_01", "_02", "_03")) and n.split("_")[0] in ("index", "middle", "ring", "pinky", "thumb")]
        band.w[:, rig.index["hand_l"]] += band.w[:, fingers_i].sum(1)
        band.w[:, fingers_i] = 0
        out.append(band)
    return join(out)


def knee_guard(fig, over):
    """A stiff padded cup on the left knee with two straps."""
    pad = part("knee guard", "Gear", "padded", outfit="B", colour=(0.028, 0.020, 0.0155))
    plate_part = part("knee plate", "Gear", "leather", outfit="B", colour=(0.019, 0.014, 0.0115))
    strap_part = part("straps", "Gear", "leather", outfit="B", colour=(0.046, 0.030, 0.021))
    iron = part("iron", "Gear", "iron", outfit="B", colour=(0.20, 0.19, 0.18))
    knee = fig.rig.head("calf_l")
    axis = np.array([0.06, 0.0, 1.0])
    axis /= np.linalg.norm(axis)
    hs = np.linspace(-0.085, 0.092, 15)
    # as a tape measure sees the knee: the bare leg plus one layer of cloth pressed under the cup
    angles, radii, frame = girdle([fig.tights_surface], knee, axis, FRONT, hs, 48, far=0.14)
    d = (angles + np.pi) % (2 * np.pi) - np.pi
    order = np.argsort(d)
    d, radii = d[order], np.array([blur_ring(r, 2) for r in radii])[:, order]
    cols = 25
    spread = np.radians(86)
    a = np.linspace(-spread, spread, cols)
    rows = []
    for i, h in enumerate(hs):
        t = (h - hs[0]) / (hs[-1] - hs[0])
        r = np.interp(a, d, radii[i])
        q = a / spread
        dome = 0.020 * np.cos(q * np.pi / 2) ** 0.8 * np.sin(np.pi * np.clip(t * 0.9 + 0.05, 0, 1)) ** 0.7
        ridge = 0.0045 * np.abs(np.sin(np.pi * t * 4)) ** 0.6
        narrow = 1 - 0.22 * (2 * t - 1) ** 2
        rows.append(on_girdle(frame, a * narrow, h + 0 * a, r + 0.017 + dome + ridge))
    pts = np.stack(rows)
    m = grid(pts, mat=pad)
    c0 = knee + axis * ((m.centres() - knee) @ axis)[:, None]
    if (m.face_normals() * (m.centres() - c0)).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    border = np.concatenate([pts[0], pts[1:, -1], pts[-1, ::-1][1:], pts[1:-1, 0][::-1]])
    out = [m.subdivide(1).rim(0.0075, 0.0), tube(spline(border, 64, closed=True), 0.0050, 7, closed=True, up=UP, mat=plate_part)]
    cap = m.keep_faces((np.arange(len(m.f)) // (cols - 1) > 3) & (np.arange(len(m.f)) // (cols - 1) < 11) &
                       (np.abs(np.arange(len(m.f)) % (cols - 1) - (cols - 2) / 2) < 7))
    cap = cap.copy()
    cap.relax_border(5)
    cap.smooth(3, 0.5)
    cap.offset(0.0070)
    cap.mat[:] = plate_part
    out.append(cap.subdivide(1).rim(0.0040, 0.0))
    for h in (-0.052, 0.058):
        i = int(np.argmin(np.abs(hs - h)))
        back = np.concatenate([np.linspace(spread * 0.80, np.pi, 11), np.linspace(-np.pi, -spread * 0.80, 11)[1:]])
        base = np.interp((back + np.pi) % (2 * np.pi) - np.pi, d, radii[i], period=2 * np.pi) + 0.0175
        path = on_girdle(frame, back, h + 0 * back, base)
        outward = path - (knee + axis * h)
        out.append(strap(path, outward, 0.022, 0.0034, strap_part, closed=False))
        o = outward[3] / np.linalg.norm(outward[3])
        out.append(put(buckle(0.029, 0.031, 0.0022, iron), path[3] + o * 0.0048, path[4] - path[2], o))
    m = join(out)
    k = shaped((m.v - knee) @ axis, -0.07, 0.08)[:, None]
    front = shaped((m.v - knee) @ FRONT, -0.01, 0.05)[:, None]
    cup = single(fig.rig, calf_l=0.55, thigh_l=0.45)
    m.w = cup * front + (single(fig.rig, calf_l=1.0) * (1 - k) + single(fig.rig, thigh_l=1.0) * k) * (1 - front)
    return m


def press_knees(fig, trousers):
    """The cups and their straps hold the trousers flat against the knee."""
    knee = fig.rig.head("calf_l")
    axis = np.array([0.06, 0.0, 1.0]) / np.linalg.norm([0.06, 0.0, 1.0])
    hs = np.linspace(-0.12, 0.13, 12)
    angles, radii, frame = girdle([fig.tights_surface], knee, axis, FRONT, hs, 48, far=0.14)
    radii = np.array([blur_ring(r, 2) for r in radii])
    centre, axis, x, y = frame
    for sign in (1, -1):
        p = trousers.v * [sign, 1, 1]
        d = p - centre
        h = d @ axis
        a, r = np.arctan2(d @ y, d @ x), np.hypot(d @ x, d @ y)
        here = (np.abs(h) < 0.13) & (r < 0.16) & (trousers.v[:, 0] * sign > 0)
        ih = np.clip((h - hs[0]) / (hs[1] - hs[0]), 0, len(hs) - 1.001)
        ia = (a % (2 * np.pi)) / (2 * np.pi) * 48
        i0, j0 = ih.astype(int), ia.astype(int) % 48
        fi, fj = ih - i0, ia - np.floor(ia)
        base = ((radii[i0, j0] * (1 - fj) + radii[i0, (j0 + 1) % 48] * fj) * (1 - fi)
                + (radii[i0 + 1, j0] * (1 - fj) + radii[i0 + 1, (j0 + 1) % 48] * fj) * fi)
        limit = base + 0.0125
        front = 1 - shaped(np.abs(a), np.radians(82), np.radians(118))
        cup = (1 - shaped(np.abs(h - 0.003), 0.088, 0.118)) * front
        band = np.maximum(1 - shaped(np.abs(h + 0.052), 0.010, 0.026), 1 - shaped(np.abs(h - 0.058), 0.010, 0.026))
        press = np.maximum(cup, band) * here
        new = np.where(r > limit, r + (limit - r) * press, r)
        q = centre + axis * h[:, None] + (d - axis * h[:, None]) * (new / np.maximum(r, 1e-6))[:, None]
        trousers.v = np.where(here[:, None], q * [sign, 1, 1], trousers.v)
    trousers.v, _ = fig.tights_surface.push_out(trousers.v, 0.0030)


def half_mask(fig):
    """Coarse woven cloth over nose and mouth, stiff with dust, tied behind the head."""
    cloth = part("mask", "Cloth", "woven", outfit="B", colour=MASK)
    cord = part("mask edge", "Gear", "leather", outfit="B", colour=(0.022, 0.016, 0.0135))
    centre = np.array([0.0, -0.062, 0.0])
    cols, rows = 41, 21
    spread = np.radians(88)
    a = np.linspace(-spread, spread, cols)
    q = a / spread
    top = 1.7000 - 0.0075 * np.abs(q) ** 0.5 - 0.020 * q ** 2 - 0.006 * np.exp(-((np.abs(q) - 0.26) / 0.12) ** 2)
    low = 1.597 + 0.030 * q ** 2
    surface = fig.skin_surface
    pts = np.zeros((rows, cols, 3))
    d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
    for i in range(rows):
        t = i / (rows - 1)
        z = low + (top - low) * t
        o = centre + UP * z[:, None]
        hits, ok, _ = surface.ray(o + d * 0.25, -d, 0.25)
        r = np.where(ok, ((hits - o) * d).sum(1), 0.05)
        pts[i, :, 0] = r
        pts[i, :, 2] = z
    r = pts[:, :, 0]
    # stiff cloth: it spans the hollows of the face and tucks in under the chin
    for i in range(rows):
        full = hull_radii(np.concatenate([a, [np.pi - 0.3, np.pi + 0.3]]), np.concatenate([r[i], [0.04, 0.04]]))[:cols]
        r[i] = np.maximum(0.90 * full + 0.10 * r[i], r[i])
    hull = r.copy()
    for _ in range(30):
        mean = hull.copy()
        mean[1:-1] = (hull[:-2] + hull[2:]) / 2
        hull = np.maximum(r, mean)
    r = np.maximum(r, hull * 0.92 + r * 0.08)
    for _ in range(4):
        r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
        r[:, 1:-1] = (r[:, :-2] + 2 * r[:, 1:-1] + r[:, 2:]) / 4
    pts = np.stack([centre + UP * pts[i, :, 2][:, None] + d * (r[i] + 0.0048)[:, None] for i in range(rows)])
    crease = 0.0016 * np.sin(pts[..., 2] * 2 * np.pi / 0.031 + 2.5 * np.abs(q)[None] * 2) * shaped(np.abs(q), 0.25, 0.7)[None]
    pts += (d[None] * crease[..., None])
    m = grid(pts, mat=cloth)
    if (m.face_normals() * (m.centres() - [0, -0.06, 1.64]) * [1, 1, 0]).sum(1).mean() < 0:
        m.f, m.uv = m.f[:, ::-1], m.uv[:, ::-1]
    m = m.subdivide(1)
    m.v, _ = surface.push_out(m.v, 0.0036)
    edge_top = m.v[[v for v in range(len(m.v))]]
    border = np.concatenate([pts[0], pts[1:, -1], pts[-1, ::-1][1:], pts[1:-1, 0][::-1]])
    border, _ = surface.push_out(border, 0.0045)
    out = [m.rim(0.0032, 0.010), tube(spline(border, 90, closed=True), 0.0024, 6, closed=True, up=UP, mat=cord)]
    # two cords round the back of the head, one over and one under the ears
    for z, tilt, fr in ((1.688, 0.10, 0.9), (1.632, -0.05, 0.15)):
        c = np.array([0.0, -0.045, z])
        axis = np.array([0, -tilt, 1.0])
        axis /= np.linalg.norm(axis)
        angles, radii, frame = girdle([surface], c, axis, FRONT, [-0.004, 0.004], 64, far=0.2)
        rr = blur_ring(radii.max(0), 2) + 0.0012
        keep = np.abs((angles + np.pi) % (2 * np.pi) - np.pi) > np.radians(80)
        path = on_girdle(frame, angles, 0 * angles, rr)[keep]
        out.append(strap(path, path - c, 0.0105, 0.0022, cord, closed=False))
    m = join(out)
    m.w = np.repeat(single(fig.rig, head=1.0)[None], len(m.v), 0)
    low_ = (1 - shaped(m.v[:, 2], 1.585, 1.615))[:, None] * 0.35
    m.w = m.w * (1 - low_) + single(fig.rig, neck_01=1.0) * low_
    return m


def build(fig, log=print):
    out = {}
    trousers = legs.trousers(fig, "B", TROUSERS, log=log)
    out["trousers"] = trousers
    strap_part = part("straps", "Gear", "leather", outfit="B", colour=(0.046, 0.030, 0.021))
    press_knees(fig, trousers)
    left = join([legs.binding(fig, strap_part, legs.BINDS[1]), legs.boot(fig, "B"), knee_guard(fig, trousers)])
    out["legs"] = join([left, mirror(left, fig.rig)])
    quilt, collar = quilted(fig, fig.padded([trousers]))
    out["quilt"], out["collar"] = quilt, collar
    trunk_under = fig.padded([trousers, quilt.keep_faces(quilt.centres()[:, 2] > 0.93)])
    out["jerkin"] = jerkin(fig, trunk_under)
    out["front"] = jerkin_details(fig, out["jerkin"])
    body = Surface(out["jerkin"])
    out["waist"] = waistcloth(fig, [body])
    out["belt"] = belt(fig, [Surface(out["waist"])], "B", height=0.050)
    trunk = Surface(join([Mesh(m.v, m.f, np.zeros((len(m.f), 4, 2)), m.mat) for m in (out["jerkin"], out["front"])]))
    out["guard"] = shoulder_guard(fig, [quilt, out["jerkin"]])
    out["strap"] = chest_strap(fig, trunk)
    under = fig.padded([trousers, quilt, out["jerkin"], out["belt"].keep_faces(np.arange(len(out["belt"].f)) < 700)])
    out["cape"] = cape(fig, under)
    t = taped(fig)
    out["tape"] = join([t, mirror(t, fig.rig)])
    out["mask"] = half_mask(fig)
    for m in (quilt, out["jerkin"], trousers):
        m.mark_edges()
    out["quilt"] = reduce(quilt, 0.35).rim(0.0060, 0.014)
    out["jerkin"] = reduce(out["jerkin"], 0.60).rim(0.0048, 0.018)
    out["trousers"] = reduce(trousers, 0.55)
    return out
