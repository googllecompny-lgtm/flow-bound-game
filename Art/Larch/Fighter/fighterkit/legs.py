"""Trousers and boots, worn by both outfits."""

import numpy as np

from .drape import drape
from .figure import shaped, table
from .mesh import Mesh, grid, join, tube
from .unwrap import flatten
from .parts import (Surface, blur_ring, box, buckle, girdle, hull_radii, mirror, noise, on_girdle, part, put, rigid, rivet, single,
                    spline, strap)

WAIST_Z = 1.09
BINDS = (0.452, 0.395)


def trousers(fig, outfit, colour, top=WAIST_Z, bottom=0.255, log=print):
    """Loose canvas trousers, tied below the knee and tucked into the boots."""
    t = fig.tights
    c = t.centres()
    arm = np.zeros(len(c), dtype=bool)
    for s in "lr":
        along, radial = fig.along("forearm_" + s, c)
        arm |= (np.sign(c[:, 0]) == (1 if s == "l" else -1)) & (np.abs(c[:, 0]) > 0.30)
    m = t.keep_faces((c[:, 2] < top) & (c[:, 2] > bottom) & ~arm)
    z = m.v[:, 2]
    room = table(z, [(0.20, 0.010), (0.32, 0.017), (0.52, 0.022), (0.72, 0.020), (0.90, 0.014), (1.02, 0.008), (1.12, 0.006)])
    m.offset(room)
    m = m.subdivide(1)
    surface = fig.tights_surface
    m.v, _ = surface.push_out(m.v, 0.004)
    z = m.v[:, 2]
    c = m.centres()
    m.data.update(px=m.v[:, 0].copy(), py=m.v[:, 1].copy())
    m.uv = flatten(m, np.where(c[:, 0] > 0, 0, 1) + np.where(c[:, 1] > -0.03, 2, 0), z, "trousers")
    _gap, normal, where, _ = surface.signed(m.v)
    target = m.v.copy()
    pin = shaped(z, 1.00, 1.05)
    low = 1 - shaped(z, 0.285, 0.31)
    target = np.where(low[:, None] > 0, where + normal * 0.006, target)
    for bind in BINDS:
        ring = 1 - shaped(np.abs(z - bind), 0.008, 0.016)
        target = np.where(ring[:, None] > 0, where + normal * 0.007, target)
        low = np.maximum(low, ring)
    pin = np.maximum(pin, low)
    m = drape("trousers", m, [(fig.tights.v, fig.tights.f)], pin, target, frames=42, settle=14, grow=0.10, mass=0.3,
              tension=20, compression=20, shear=8, bending=0.30, thickness=0.004, distance=0.003, quality=4, self_distance=0.004, log=log)
    m.v, _ = surface.push_out(m.v, 0.0035)
    for bind in BINDS:                                  # the straps press the cloth flat
        for sign in (1, -1):
            for turn in range(2):
                _path, frame, radius = strap_line(fig, bind, turn)
                p = m.v * [sign, 1, 1]
                centre, axis, x, y = frame
                d = p - centre
                h = d @ axis
                a, r = np.arctan2(d @ y, d @ x), np.hypot(d @ x, d @ y)
                here = (r < 0.13) & (np.abs(h) < 0.05) & (m.v[:, 0] * sign > 0)
                limit = np.interp(a % (2 * np.pi), np.append(radius[0], 2 * np.pi), np.append(radius[1], radius[1][0])) - 0.0012
                tilt = np.interp(a % (2 * np.pi), np.append(radius[0], 2 * np.pi), np.append(radius[2], radius[2][0]))
                press = here * (1 - shaped(np.abs(h - tilt), 0.010, 0.021))
                new = np.where(r > limit, r + (limit - r) * press, r)
                k = (new / np.maximum(r, 1e-6))[:, None]
                p = centre + axis * h[:, None] + (d - axis * h[:, None]) * k
                m.v = np.where(here[:, None], p * [sign, 1, 1], m.v)
    near = np.max([1 - shaped(np.abs(m.v[:, 2] - bind - 0.02), 0.012, 0.035) for bind in BINDS], axis=0)
    m.smooth(3, 0.5, mask=near)
    m.v, _ = surface.push_out(m.v, 0.0030)
    m.mark_seam(0, m.data["py"] + 0.03, m.v[:, 2])
    m.mark_seam(1, m.data["px"], m.v[:, 2] + m.v[:, 1], m.v[:, 2] > 0.89)
    m.w = fig.body_weights(m.v)
    m.mat[:] = part("trousers", "Cloth", "canvas", outfit=outfit, colour=colour)
    return m


def strap_line(fig, z, turn, slope=0.011, count=36):
    """Where a strap runs round the left leg: tight on the leg, over one layer of cloth."""
    _hip, y, _x, front, length = fig.limb_frame("calf_l")
    top, end = fig.limb["calf_l"]
    centre = top + y * length * (top[2] - z) / (top[2] - end[2])
    angles, radii, frame = girdle([fig.tights_surface], centre, -y, front, [-0.008, 0.0, 0.008], count, far=0.14)
    r = blur_ring(radii.max(axis=0), 1) + 0.0078 + turn * 0.0030
    tilt = slope * (1 if turn % 2 == 0 else -1) * np.cos(angles + 0.7 * turn) + turn * 0.004
    path = on_girdle(frame, angles, tilt, r)
    return path, frame, (angles, r, tilt)


def binding(fig, mat, z, height=0.020, thickness=0.0036, turns=2):
    """A strap wound round the leg over the trousers."""
    out = []
    for turn in range(turns):
        path, frame, (angles, r, tilt) = strap_line(fig, z, turn)
        outward = on_girdle(frame, angles, tilt, r + 0.1) - path
        out.append(strap(path, outward, height, thickness, mat, bulge=0.0008))
    m = join(out)
    m.w = fig.body_weights(m.v)
    return m


def boot(fig, outfit, height=0.300, look="dark"):
    """The left boot: leather upper with toe cap, heel piece, straps and a thick lugged sole."""
    leather = part("boot leather", "Gear", "leather", outfit=outfit, colour=(0.029, 0.021, 0.0165))
    patch = part("boot patches", "Gear", "leather", outfit=outfit, colour=(0.020, 0.015, 0.0125))
    sole_part = part("boot sole", "Gear", "rubber", outfit=outfit, colour=(0.022, 0.020, 0.019))
    iron = part("iron", "Gear", "iron", outfit=outfit, colour=(0.20, 0.19, 0.18))
    felt = part("boot cuff", "Gear", "felt", outfit=outfit, colour=(0.062, 0.050, 0.039))
    strap_part = part("straps", "Gear", "leather", outfit=outfit, colour=(0.046, 0.030, 0.021))

    t = fig.tights
    c = t.centres()
    m = t.keep_faces((c[:, 2] < height) & (c[:, 0] > 0))
    ankle, ball = fig.rig.head("foot_l"), fig.rig.head("ball_l")
    forward = ball - ankle
    forward[2] = 0
    forward /= np.linalg.norm(forward)
    side = np.array([-forward[1], forward[0], 0.0])
    z = m.v[:, 2]
    f = (m.v - ankle) @ forward
    thick = 0.0085 + 0.0045 * shaped(z, 0.12, 0.30) + 0.004 * shaped(f, 0.10, 0.17) * (1 - shaped(z, 0.05, 0.09))
    m.offset(thick)
    m = m.subdivide(1)
    # creases over the instep and round the ankle
    f, z = (m.v - ankle) @ forward, m.v[:, 2]
    n = m.normals()
    crease = np.exp(-((z - 0.105 - 0.25 * (f - 0.03)) / 0.042) ** 2) * shaped(f, -0.09, 0.03)
    wave = np.sin((z - 0.35 * f) * 2 * np.pi / 0.0205 + 2.2 * noise(m.v, 0.045, 3))
    m.v += n * (0.0021 * crease * wave)[:, None]
    m.v += n * (0.0016 * shaped(z, 0.10, 0.2) * noise(m.v * [1, 1, 0.5], 0.035, 5))[:, None]
    m.v[:, 2] = np.maximum(m.v[:, 2], 0.0235)
    m.mat[:] = leather
    c = m.centres()
    m.uv = flatten(m, np.where((c - ankle) @ side > 0.004, 0, 1), m.v[:, 2] - 0.6 * ((m.v - ankle) @ forward), "boot")
    m.mark_seam(0, (m.v - ankle) @ side - 0.004, m.v[:, 2] - (m.v - ankle) @ forward)
    upper = m
    # the outline of the sole
    count = 60
    low = upper.v[upper.v[:, 2] < 0.052]
    centre = np.array([*(ankle[:2] + forward[:2] * 0.045), 0.0])
    p = low - centre
    ang = np.arctan2(p @ side, p @ forward)
    rad = np.hypot(p @ side, p @ forward)
    angles = np.arange(count) / count * 2 * np.pi - np.pi
    r = np.zeros(count)
    for i, a in enumerate(angles):
        d = np.abs((ang - a + np.pi) % (2 * np.pi) - np.pi)
        near = d < 0.10
        r[i] = rad[near].max() if near.any() else 0
    r[r == 0] = np.interp(angles[r == 0], angles[r > 0], r[r > 0])
    r = blur_ring(np.maximum(r, hull_radii(angles, r) * 0.955), 3)
    direction = np.cos(angles)[:, None] * forward + np.sin(angles)[:, None] * side
    fwd = np.cos(angles) * r

    def ring(extra, level):
        q = centre + direction * (r + extra)[:, None]
        q[:, 2] = level
        return q

    toe_spring = 0.010 * shaped(fwd, 0.10, 0.19)
    arch = 0.0065 * np.exp(-((fwd - 0.0) / 0.026) ** 2)
    lug = np.where(np.arange(count) % 2 == 0, 0.0, -0.0032)
    rows = [ring(0.0035, 0.0315 + toe_spring * 0.5), ring(0.0078, 0.0300 + toe_spring * 0.5), ring(0.0082, 0.0225 + toe_spring * 0.6),
            ring(0.0058, 0.0205 + toe_spring * 0.6), ring(0.0066 + lug * 0.3, 0.0175 + toe_spring * 0.8),
            ring(0.0072 + lug, 0.0030 + toe_spring + arch), ring(0.0040 + lug, 0.0000 + toe_spring + arch),
            ring(-0.012, 0.0000 + toe_spring + arch)]
    sole = grid(np.stack(rows[::-1]), closed_u=True, mat=sole_part)
    if (sole.face_normals() * (sole.centres() - centre)).sum(1)[count * 5:count * 6].mean() < 0:
        sole.f, sole.uv = sole.f[:, ::-1], sole.uv[:, ::-1]
    bottom = np.arange(count)
    half = count // 2
    # close the underside with a strip of quads across the foot
    caps = np.array([(bottom[k], bottom[k + 1], bottom[(count - k - 1) % count], bottom[(count - k) % count]) for k in range(1, half - 1)]
                    + [(bottom[0], bottom[1], bottom[count - 1], -1), (bottom[half - 1], bottom[half], bottom[half + 1], -1)])
    uv = np.zeros((len(caps), 4, 2))
    flat = np.stack([(sole.v - centre) @ side, (sole.v - centre) @ forward], 1)
    uv[:] = flat[np.maximum(caps, 0)]
    under = Mesh(sole.v, caps, uv, sole_part)
    if under.face_normals()[:, 2].mean() > 0:
        q = under.f[:, 3] >= 0
        under.f[q], under.uv[q] = under.f[q][:, ::-1], under.uv[q][:, ::-1]
        under.f[~q, :3], under.uv[~q, :3] = under.f[~q, :3][:, ::-1], under.uv[~q, :3][:, ::-1]
    sole = Mesh(sole.v, np.concatenate([sole.f, under.f]), np.concatenate([sole.uv, under.uv]), sole_part)

    # toe cap, heel piece: a second layer of leather with a cut edge
    layers = []
    c = upper.centres()
    fc = (c - ankle) @ forward
    toe = upper.keep_faces((fc > 0.128 - 0.02 * shaped(c[:, 2], 0.03, 0.07)) & (c[:, 2] < 0.12))
    heel = upper.keep_faces((fc < -0.012 - 0.35 * (c[:, 2] - 0.05)) & (c[:, 2] < 0.150))
    for piece in (toe, heel):
        ground = lambda p: p[:, 2] > 0.032
        piece.relax_border(10, pick=ground)
        piece.v, _ = Surface(upper).push_out(piece.v, 0.0)
        piece.offset(0.0026)
        piece.mat[:] = patch
        layers.append(piece.rim(0.003, 0.0))
    upper_surface = Surface(upper)

    # straps over the instep, the ankle and the shaft, each with a buckle on the outside
    extra = []
    y = np.array([0, 0, 1.0])
    for level, tilt, width, reach in ((0.085, 0.62, 0.019, None), (0.150, 0.22, 0.021, None), (0.235, 0.0, 0.024, None)):
        middle = ankle + forward * (0.035 if level < 0.1 else 0.005)
        middle = np.array([middle[0], middle[1], level])
        axis = y * np.cos(tilt) - forward * np.sin(tilt)
        a, radii, frame = girdle([upper_surface], middle, axis, forward, [-width * 0.35, 0, width * 0.35], 40, far=0.18)
        rr = blur_ring(radii.max(axis=0), 1) - 0.0005
        path = on_girdle(frame, a, 0 * a, rr)
        outward = on_girdle(frame, a, 0 * a, rr + 0.1) - path
        if level < 0.1:                                   # goes over the instep only, down to the sole
            keep = path[:, 2] > 0.040
            start = np.nonzero(~keep)[0]
            k = (start[-1] + 1) % len(a)
            order = (np.arange(len(a)) + k) % len(a)
            order = order[keep[order]]
            extra.append(strap(path[order], outward[order], width, 0.0032, strap_part, closed=False))
        else:
            extra.append(strap(path, outward, width, 0.0032, strap_part))
        spot = np.argmin(np.abs((a - np.radians(-62 if level < 0.2 else -80) + np.pi) % (2 * np.pi) - np.pi))
        if np.dot(outward[spot], [1, 0, 0]) < 0:
            spot = np.argmin(np.abs((a - np.radians(62 if level < 0.2 else 80) + np.pi) % (2 * np.pi) - np.pi))
        o = outward[spot] / np.linalg.norm(outward[spot])
        tangent = path[(spot + 1) % len(a)] - path[spot - 1]
        extra.append(put(buckle(width * 1.35, width * 1.45, 0.0021, iron), path[spot] + o * 0.0045, tangent, o))
        for off in (5, 8):
            j = (spot + off) % len(a)
            oo = outward[j] / np.linalg.norm(outward[j])
            extra.append(put(rivet(0.0032, iron), path[j] + oo * 0.0032, tangent, oo))
    # the cuff: a felt roll that sticks out of the top
    a, radii, frame = girdle([upper_surface], np.array([*(ankle[:2] + forward[:2] * -0.004), height - 0.004]), y, forward, [-0.012, 0.0], 40,
                             far=0.18)
    rr = blur_ring(radii[0], 2) + 0.001
    roll = on_girdle(frame, a, 0.003 * np.sin(3 * a) + 0.004, rr)
    extra.append(tube(roll, 0.0088 + 0.0012 * np.sin(a * 7), 8, closed=True, up=y, mat=felt, squash=1.15))
    # weights: the upper follows foot and calf like the body below it, the sole is stiff except at the ball
    w = fig.body_weights(upper.v)
    upper.w = w
    parts = [upper.rim(0.004, 0.012)] + layers
    for item in layers:
        item.w = fig.body_weights(item.v)
    for item in extra:
        item.w = fig.body_weights(item.v)
    fs = (sole.v - ball) @ forward
    toes = shaped(fs, -0.030, 0.030)
    sole.w = np.zeros((len(sole.v), len(fig.rig.names)))
    sole.w[:, fig.rig.index["ball_l"]] = toes
    sole.w[:, fig.rig.index["foot_l"]] = 1 - toes
    # near the ground the upper bends exactly as the sole does
    for item in parts:
        fs = shaped((item.v - ball) @ forward, -0.030, 0.030)
        low = 1 - shaped(item.v[:, 2], 0.045, 0.085)
        stiff = np.zeros_like(item.w)
        stiff[:, fig.rig.index["ball_l"]] = fs
        stiff[:, fig.rig.index["foot_l"]] = 1 - fs
        item.w = item.w * (1 - low[:, None]) + stiff * low[:, None]
    return join(parts + [sole] + extra)
