"""Geometry library for the effects (VFX) starter kit: effect meshes as plain data.

What it makes
    The shapes an effects artist stacks, scales and scrolls textures over:
    ring, disc, tube, dome, cone, trail ribbons, helix, arc, burst planes,
    a sphere and six debris chunks. Each mesh is returned as numbers only
    (points, faces, UVs, vertex colours, normals), so it can be unit-tested
    without Blender. ``make_meshes.py`` turns the data into Blender objects
    and FBX files.

How to use it
    This file is a library and writes nothing by itself.

        python3 Art/VFX/tests/test_meshes.py          # checks
        <blender python> Art/VFX/make_meshes.py       # builds and exports

Conventions (the same in every mesh)
    * Authored in Unreal Engine space: centimetres, +X forward, +Y right,
      +Z up. ``MeshData.to_blender()`` converts to Blender metres with
      (x, y, z) cm -> (x/100, -y/100, z/100) m, which is what the FBX
      round trip into Unreal undoes.
    * U runs along the direction of flow, from 0 to 1 over the whole mesh.
      V runs across the flow (or around the axis), also 0 to 1.
    * V here is Unreal's V: 0 is the TOP row of the texture picture.
      (Blender counts V from the bottom; the conversion flips it.)
    * Vertex colour alpha is a fade mask: 1 = solid, 0 = faded out. Vertex
      colour RGB is white, except on debris where it holds a grey per facet.
    * The pivot (the mesh's own origin) is the point an effect is placed by.
    * Everything is deterministic: fixed seeds, no clock.

Needs only numpy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

UNIT_RADIUS = 50.0   # cm. Round meshes are 100 cm across, like Unreal's basic shapes.
UNIT_LENGTH = 100.0  # cm. Long meshes are 100 cm long.

WHITE = (1.0, 1.0, 1.0)


def smoothstep(edge0, edge1, x):
    t = min(max((x - edge0) / (edge1 - edge0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


@dataclass
class MeshData:
    """One effect mesh in Unreal space (centimetres, X forward, Y right, Z up)."""

    name: str
    purpose: str
    flow: str        # where U = 0 and U = 1 are, in plain words
    across: str      # what V does, in plain words
    pivot: str       # where the origin is
    fade: str        # what the vertex-colour alpha does
    closed_v: bool   # True when V wraps once around the mesh (seam at V = 0 / 1)
    smooth: bool     # True for smooth shading, False for flat facets
    verts: list = field(default_factory=list)      # [(x, y, z)]
    faces: list = field(default_factory=list)      # [[vertex index, ...]] 3 or 4 corners
    uvs: list = field(default_factory=list)        # per face: [(u, v)] per corner, Unreal V
    colors: list = field(default_factory=list)     # per face: [(r, g, b, a)] per corner
    normals: list = field(default_factory=list)    # per face: [(x, y, z)] per corner, unit length
    flow_path: list = field(default_factory=list)  # a few points tracing U = 0 -> 1, for drawings
    v_segments: int = 0                            # faces around the axis, for closed meshes

    # -- building ------------------------------------------------------
    def add_vert(self, p):
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.verts) - 1

    def add_face(self, idx, uv, alpha, normal, rgb=WHITE):
        """idx: vertex indices; uv, alpha, normal: one entry per corner
        (a single normal or alpha is repeated for every corner)."""
        n = len(idx)
        if np.ndim(alpha) == 0:
            alpha = [alpha] * n
        if np.ndim(normal) == 1:
            normal = [normal] * n
        self.faces.append([int(i) for i in idx])
        self.uvs.append([(float(u), float(v)) for u, v in uv])
        self.colors.append([(float(rgb[0]), float(rgb[1]), float(rgb[2]), float(a)) for a in alpha])
        self.normals.append([tuple(float(c) for c in _unit(nv)) for nv in normal])

    # -- facts ---------------------------------------------------------
    @property
    def triangle_count(self):
        return sum(len(f) - 2 for f in self.faces)

    @property
    def vertex_count(self):
        return len(self.verts)

    def bounds(self):
        v = np.asarray(self.verts)
        return v.min(axis=0), v.max(axis=0)

    def triangles(self):
        """Yield (corner positions, corner uvs) for every triangle (quads are split)."""
        v = np.asarray(self.verts)
        for f, uv in zip(self.faces, self.uvs):
            for k in range(1, len(f) - 1):
                yield (v[f[0]], v[f[k]], v[f[k + 1]]), (uv[0], uv[k], uv[k + 1])

    def uv_scale(self):
        """How many centimetres one whole texture repeat covers, along U and along V.

        Area-weighted average over the mesh of |dP/du| and |dP/dv|.
        """
        along = across = weight = 0.0
        for (p0, p1, p2), (t0, t1, t2) in self.triangles():
            e1, e2 = p1 - p0, p2 - p0
            du1, dv1 = t1[0] - t0[0], t1[1] - t0[1]
            du2, dv2 = t2[0] - t0[0], t2[1] - t0[1]
            det = du1 * dv2 - du2 * dv1
            area = 0.5 * float(np.linalg.norm(np.cross(e1, e2)))
            if abs(det) < 1e-12 or area <= 0:
                continue
            dpdu = (e1 * dv2 - e2 * dv1) / det
            dpdv = (e2 * du1 - e1 * du2) / det
            along += area * float(np.linalg.norm(dpdu))
            across += area * float(np.linalg.norm(dpdv))
            weight += area
        if weight == 0:
            return 0.0, 0.0
        return along / weight, across / weight

    # -- conversion ------------------------------------------------------
    def to_blender(self):
        """Convert to Blender conventions.

        Returns a dict with
          verts    [(x, y, z)] in metres, Y mirrored
          faces    [[index, ...]] wound so Blender's face normal matches ``normals``
          uvs      per face corner (u, v) with V counted from the bottom
          colors   per face corner (r, g, b, a)
          normals  per face corner (x, y, z), Y mirrored
        Mirroring Y turns every face inside out, so faces are re-wound where needed.
        """
        verts = [(x / 100.0, -y / 100.0, z / 100.0) for x, y, z in self.verts]
        vb = np.asarray(verts)
        faces, uvs, colors, normals = [], [], [], []
        for f, uv, col, nrm in zip(self.faces, self.uvs, self.colors, self.normals):
            f = list(f)
            uv = [(u, 1.0 - v) for u, v in uv]
            col = list(col)
            nrm = [(nx, -ny, nz) for nx, ny, nz in nrm]
            pts = vb[f]
            geo = np.zeros(3)
            for k in range(len(f)):  # Newell's method: works for triangles and quads
                a, b = pts[k], pts[(k + 1) % len(f)]
                geo += np.cross(a, b)
            if float(np.dot(geo, np.sum(np.asarray(nrm), axis=0))) < 0.0:
                f.reverse(); uv.reverse(); col.reverse(); nrm.reverse()
            faces.append(f); uvs.append(uv); colors.append(col); normals.append(nrm)
        return {"verts": verts, "faces": faces, "uvs": uvs, "colors": colors, "normals": normals}


# --------------------------------------------------------------------------
# Helpers for surfaces that go once around an axis
# --------------------------------------------------------------------------
def _ring_points(n):
    """Angles 0 .. 2*pi in n steps (the last step returns to the first point)."""
    return [2.0 * math.pi * j / n for j in range(n)]


def _lathe(mesh, rows, segments, point, normal):
    """Fill ``mesh`` with a surface of revolution.

    rows      list of (u, alpha, is_pole). A pole row is a single point.
    point     function (row index, angle) -> (x, y, z)
    normal    function (row index, angle) -> (x, y, z)
    V runs 0..1 around; the seam is at angle 0.
    """
    angles = _ring_points(segments)
    index = []
    for i, (u, alpha, is_pole) in enumerate(rows):
        if is_pole:
            index.append([mesh.add_vert(point(i, 0.0))] * segments)
        else:
            index.append([mesh.add_vert(point(i, a)) for a in angles])
    step = 2.0 * math.pi / segments
    for i in range(len(rows) - 1):
        u0, a0, pole0 = rows[i]
        u1, a1, pole1 = rows[i + 1]
        for j in range(segments):
            j1 = (j + 1) % segments
            v0, v1 = j / segments, (j + 1) / segments
            ang0, ang1 = j * step, (j + 1) * step
            mid = 0.5 * (ang0 + ang1)
            if pole0:
                mesh.add_face([index[i][j], index[i + 1][j], index[i + 1][j1]],
                              [(u0, 0.5 * (v0 + v1)), (u1, v0), (u1, v1)],
                              [a0, a1, a1],
                              [normal(i, mid), normal(i + 1, ang0), normal(i + 1, ang1)])
            elif pole1:
                mesh.add_face([index[i][j], index[i + 1][j], index[i][j1]],
                              [(u0, v0), (u1, 0.5 * (v0 + v1)), (u0, v1)],
                              [a0, a1, a0],
                              [normal(i, ang0), normal(i + 1, mid), normal(i, ang1)])
            else:
                mesh.add_face([index[i][j], index[i + 1][j], index[i + 1][j1], index[i][j1]],
                              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                              [a0, a1, a1, a0],
                              [normal(i, ang0), normal(i + 1, ang0), normal(i + 1, ang1), normal(i, ang1)])
    mesh.v_segments = segments


def _around_z(radius, angle, z):
    """Point on a circle around the Z axis; angle 0 is +X (forward), growing towards +Y (right)."""
    return (radius * math.cos(angle), radius * math.sin(angle), z)


def _around_x(x, radius, angle):
    """Point on a circle around the X axis; angle 0 is straight down (-Z), growing towards +Y (right)."""
    return (x, radius * math.sin(angle), -radius * math.cos(angle))


# --------------------------------------------------------------------------
# The meshes
# --------------------------------------------------------------------------
def ring():
    r_in, r_out, segments = 0.6 * UNIT_RADIUS, UNIT_RADIUS, 48
    m = MeshData(
        "SM_VFX_Ring",
        "Flat ring lying on the ground. Shockwave rings, ground pulses, the rim of a ground marker.",
        "U = 0 at the inner edge, U = 1 at the outer edge (flow runs outward).",
        "V runs once around the ring, starting straight ahead (+X) and turning towards the right (+Y).",
        "Centre of the ring, on the ground plane.",
        "Alpha 0 at the inner edge, 1 from the middle of the band to the outer edge (soft inside, crisp outside).",
        closed_v=True, smooth=True)
    radii = [r_in, 0.5 * (r_in + r_out), r_out]
    rows = [(0.0, 0.0, False), (0.5, 1.0, False), (1.0, 1.0, False)]
    _lathe(m, rows, segments,
           lambda i, a: _around_z(radii[i], a, 0.0),
           lambda i, a: (0.0, 0.0, 1.0))
    ang = math.radians(135.0)
    m.flow_path = [_around_z(r_in, ang, 0.0), _around_z(r_out, ang, 0.0)]
    return m


def disc():
    segments = 48
    m = MeshData(
        "SM_VFX_Disc",
        "Flat filled disc lying on the ground, with UVs that run out from the centre. Ground markers, floor flashes, filled pulses.",
        "U = 0 at the centre, U = 1 at the rim (flow runs outward).",
        "V runs once around the disc, starting straight ahead (+X) and turning towards the right (+Y).",
        "Centre of the disc, on the ground plane.",
        "None (alpha 1 everywhere).",
        closed_v=True, smooth=True)
    radii = [0.0, 0.5 * UNIT_RADIUS, UNIT_RADIUS]
    rows = [(0.0, 1.0, True), (0.5, 1.0, False), (1.0, 1.0, False)]
    _lathe(m, rows, segments,
           lambda i, a: _around_z(radii[i], a, 0.0),
           lambda i, a: (0.0, 0.0, 1.0))
    ang = math.radians(135.0)
    m.flow_path = [(0.0, 0.0, 0.0), _around_z(UNIT_RADIUS, ang, 0.0)]
    return m


def tube():
    segments = 32
    m = MeshData(
        "SM_VFX_Tube",
        "Open cylinder wall standing on the ground. Rising columns around a character, beams (turned on its side), charge-up shells.",
        "U = 0 at the bottom rim, U = 1 at the top rim (flow runs upward).",
        "V runs once around the tube, starting straight ahead (+X) and turning towards the right (+Y).",
        "Centre of the bottom rim, on the ground plane.",
        "Alpha 0 at both rims, 1 over the middle 60 % (soft at both ends).",
        closed_v=True, smooth=True)
    rows = [(0.0, 0.0, False), (0.2, 1.0, False), (0.8, 1.0, False), (1.0, 0.0, False)]
    _lathe(m, rows, segments,
           lambda i, a: _around_z(UNIT_RADIUS, a, rows[i][0] * UNIT_LENGTH),
           lambda i, a: (math.cos(a), math.sin(a), 0.0))
    ang = math.radians(150.0)
    m.flow_path = [_around_z(UNIT_RADIUS, ang, 0.0), _around_z(UNIT_RADIUS, ang, UNIT_LENGTH)]
    return m


def dome():
    segments, bands = 32, 6
    m = MeshData(
        "SM_VFX_Dome",
        "Half-sphere shell sitting on the ground. Blast shells, expanding shockwave domes, protective bubbles.",
        "U = 0 at the top of the dome, U = 1 at the rim on the ground (flow runs outward and down).",
        "V runs once around the dome, starting straight ahead (+X) and turning towards the right (+Y).",
        "Centre of the rim circle, on the ground plane.",
        "Alpha 1 everywhere except the rim on the ground, which is 0 (the last band fades into the floor).",
        closed_v=True, smooth=True)
    rows = [(i / bands, 0.0 if i == bands else 1.0, i == 0) for i in range(bands + 1)]

    def point(i, a):
        phi = 0.5 * math.pi * rows[i][0]
        return _around_z(UNIT_RADIUS * math.sin(phi), a, UNIT_RADIUS * math.cos(phi))

    def normal(i, a):
        phi = 0.5 * math.pi * rows[i][0]
        return (math.sin(phi) * math.cos(a), math.sin(phi) * math.sin(a), math.cos(phi))

    _lathe(m, rows, segments, point, normal)
    ang = math.radians(150.0)
    m.flow_path = [_around_z(UNIT_RADIUS * math.sin(0.5 * math.pi * k / 8), ang,
                             UNIT_RADIUS * math.cos(0.5 * math.pi * k / 8)) for k in range(9)]
    return m


def cone():
    segments = 24
    length, radius = UNIT_LENGTH, UNIT_RADIUS
    m = MeshData(
        "SM_VFX_Cone",
        "Open cone that starts at a point and widens forward. Cast bursts, impact sprays, and (turned around) the tail of a shot.",
        "U = 0 at the tip, U = 1 at the wide open end (flow runs forward, +X).",
        "V runs once around the cone, starting underneath (-Z) and turning towards the right (+Y).",
        "The tip of the cone.",
        "Alpha 1 from the tip to halfway, then falling to 0 at the wide end (soft open end).",
        closed_v=True, smooth=True)
    us = [0.0, 0.25, 0.5, 0.75, 1.0]
    alphas = [1.0, 1.0, 1.0, 0.5, 0.0]
    rows = [(u, a, u == 0.0) for u, a in zip(us, alphas)]
    half_angle = math.atan2(radius, length)

    def normal(i, a):
        ca, sa = math.cos(half_angle), math.sin(half_angle)
        return (-sa, ca * math.sin(a), -ca * math.cos(a))

    _lathe(m, rows, segments,
           lambda i, a: _around_x(us[i] * length, us[i] * radius, a),
           normal)
    ang = math.radians(125.0)
    m.flow_path = [(0.0, 0.0, 0.0), _around_x(length, radius, ang)]
    return m


def sphere_core():
    segments, bands = 20, 10
    m = MeshData(
        "SM_VFX_SphereCore",
        "Low-poly ball with a clean wrap-around UV. The solid core of a shot or an orb; sized to the hit radius.",
        "U = 0 at the front pole (+X), U = 1 at the back pole (-X) (flow runs front to back over the surface).",
        "V runs once around the forward axis, starting underneath (-Z) and turning towards the right (+Y).",
        "Centre of the ball.",
        "None (alpha 1 everywhere).",
        closed_v=True, smooth=True)
    rows = [(i / bands, 1.0, i in (0, bands)) for i in range(bands + 1)]

    def point(i, a):
        phi = math.pi * rows[i][0]
        return _around_x(UNIT_RADIUS * math.cos(phi), UNIT_RADIUS * math.sin(phi), a)

    def normal(i, a):
        phi = math.pi * rows[i][0]
        return (math.cos(phi), math.sin(phi) * math.sin(a), -math.sin(phi) * math.cos(a))

    _lathe(m, rows, segments, point, normal)
    ang = math.radians(140.0)
    m.flow_path = [_around_x(UNIT_RADIUS * math.cos(math.pi * k / 12), UNIT_RADIUS * math.sin(math.pi * k / 12), ang)
                   for k in range(13)]
    return m


# -- strips ----------------------------------------------------------------
TRAIL_WIDTH = 20.0


def _trail_half_width(s):
    return 0.5 * TRAIL_WIDTH * (1.0 - s ** 1.5)


def _trail_alpha(s):
    return min(max((1.0 - s) / 0.7, 0.0), 1.0)


def _add_trail_blade(m, side_axis, normal, steps=8):
    """One tapered blade from the origin back along -X. side_axis is the width direction."""
    side = np.asarray(side_axis, dtype=np.float64)
    rows = []
    for k in range(steps + 1):
        s = k / steps
        centre = np.array([-UNIT_LENGTH * s, 0.0, 0.0])
        hw = _trail_half_width(s)
        if k == steps:
            rows.append((s, [m.add_vert(centre)], [0.5]))
        else:
            lo = m.add_vert(centre - hw * side)
            hi = m.add_vert(centre + hw * side)
            # V = 0 on the +side edge so that, for the upright blade, the top of the picture is up.
            rows.append((s, [lo, hi], [0.5 + hw / TRAIL_WIDTH, 0.5 - hw / TRAIL_WIDTH]))
    for k in range(steps):
        s0, idx0, v0 = rows[k]
        s1, idx1, v1 = rows[k + 1]
        a0, a1 = _trail_alpha(s0), _trail_alpha(s1)
        if len(idx1) == 1:
            m.add_face([idx0[0], idx1[0], idx0[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s0, v0[1])], [a0, a1, a0], normal)
        else:
            m.add_face([idx0[0], idx1[0], idx1[1], idx0[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s1, v1[1]), (s0, v0[1])], [a0, a1, a1, a0], normal)


def trail_ribbon():
    m = MeshData(
        "SM_VFX_TrailRibbon",
        "Flat tapered blade that starts full width and narrows to a point behind. A trail seen from above or from the side of its flat face.",
        "U = 0 at the wide head (the pivot), U = 1 at the pointed tail 100 cm behind (flow runs backward, -X).",
        "V runs across the width: 0 on the left edge (-Y), 1 on the right edge (+Y) at the head. The taper trims the picture; it does not squeeze it.",
        "Middle of the wide head end.",
        "Alpha 1 for the first 30 % of the length, then falling evenly to 0 at the tail tip.",
        closed_v=False, smooth=True)
    _add_trail_blade(m, (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
    m.flow_path = [(0.0, 0.0, 0.0), (-UNIT_LENGTH, 0.0, 0.0)]
    return m


def trail_cross():
    m = MeshData(
        "SM_VFX_TrailCross",
        "Two tapered blades crossed at right angles along the same line, so the trail shows from the side and from above.",
        "U = 0 at the wide head (the pivot), U = 1 at the pointed tail 100 cm behind (flow runs backward, -X).",
        "V runs across each blade. Both blades use the same UVs. On the upright blade V = 0 is the top edge.",
        "Middle of the wide head end.",
        "Alpha 1 for the first 30 % of the length, then falling evenly to 0 at the tail tip.",
        closed_v=False, smooth=True)
    _add_trail_blade(m, (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))   # flat blade
    _add_trail_blade(m, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))    # upright blade
    m.flow_path = [(0.0, 0.0, 0.0), (-UNIT_LENGTH, 0.0, 0.0)]
    return m


HELIX_TURNS = 2.0
HELIX_WIDTH = 14.0


def helix():
    steps = 48
    radius, height = UNIT_RADIUS, UNIT_LENGTH
    m = MeshData(
        "SM_VFX_Helix",
        "Ribbon that winds twice around a column while it climbs. Spiral wind-ups around a character, swirls around a beam.",
        "U = 0 at the bottom end, U = 1 at the top end, measured along the ribbon (flow climbs the spiral).",
        "V runs across the ribbon: 0 on the upper edge, 1 on the lower edge at full width. The pointed ends trim the picture.",
        "On the axis of the spiral, level with the bottom end.",
        "Alpha 0 at both pointed ends, rising to 1 within the first and last 15 % of the length.",
        closed_v=False, smooth=True)
    k = radius * 2.0 * math.pi * HELIX_TURNS  # sideways travel per unit of s
    rows = []
    path = []
    for i in range(steps + 1):
        s = i / steps
        theta = 2.0 * math.pi * HELIX_TURNS * s
        centre = np.array([radius * math.cos(theta), radius * math.sin(theta), height * s])
        outward = np.array([math.cos(theta), math.sin(theta), 0.0])
        tangent = _unit([-k * math.sin(theta), k * math.cos(theta), height])
        up_edge = _unit(np.cross(outward, tangent))  # across the ribbon, pointing mostly up
        taper = math.sin(0.5 * math.pi * min(s / 0.2, 1.0)) * math.sin(0.5 * math.pi * min((1.0 - s) / 0.2, 1.0))
        hw = 0.5 * HELIX_WIDTH * taper
        alpha = smoothstep(0.0, 0.15, s) * smoothstep(0.0, 0.15, 1.0 - s)
        if i in (0, steps):
            rows.append((s, [m.add_vert(centre)], [0.5], alpha, outward))
        else:
            hi = m.add_vert(centre + hw * up_edge)
            lo = m.add_vert(centre - hw * up_edge)
            rows.append((s, [hi, lo], [0.5 - hw / HELIX_WIDTH, 0.5 + hw / HELIX_WIDTH], alpha, outward))
        if i % 4 == 0:
            path.append(tuple(centre))
    for i in range(steps):
        s0, idx0, v0, a0, n0 = rows[i]
        s1, idx1, v1, a1, n1 = rows[i + 1]
        if len(idx0) == 1:
            m.add_face([idx0[0], idx1[0], idx1[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s1, v1[1])], [a0, a1, a1], [n0, n1, n1])
        elif len(idx1) == 1:
            m.add_face([idx0[0], idx1[0], idx0[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s0, v0[1])], [a0, a1, a0], [n0, n1, n0])
        else:
            m.add_face([idx0[0], idx1[0], idx1[1], idx0[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s1, v1[1]), (s0, v0[1])],
                       [a0, a1, a1, a0], [n0, n1, n1, n0])
    m.flow_path = path
    return m


ARC_SPAN_DEG = 150.0
ARC_WIDTH = 18.0


def arc():
    steps = 24
    radius = UNIT_RADIUS
    m = MeshData(
        "SM_VFX_Arc",
        "Flat crescent that sweeps around the pivot, from the left of forward to the right of forward. Swing arcs, curved wave fronts.",
        "U = 0 at the left tip, U = 1 at the right tip, measured along the curve (flow follows a left-to-right sweep).",
        "V runs across the crescent: 0 on the outer edge, growing inward. The pointed tips trim the picture.",
        "The centre the arc curves around (where the swinging character stands).",
        "Alpha 0 at the left tip (the start of the sweep), rising smoothly to 1 by 60 % of the length; the leading tip is solid.",
        closed_v=False, smooth=True)
    up = (0.0, 0.0, 1.0)
    rows = []
    path = []
    for i in range(steps + 1):
        s = i / steps
        ang = math.radians(-0.5 * ARC_SPAN_DEG + ARC_SPAN_DEG * s)
        width = ARC_WIDTH * math.sin(math.pi * s) ** 0.7 if 0 < i < steps else 0.0
        alpha = smoothstep(0.0, 0.6, s)
        outer = _around_z(radius, ang, 0.0)
        if i in (0, steps):
            rows.append((s, [m.add_vert(outer)], [0.0], alpha))
        else:
            inner = _around_z(radius - width, ang, 0.0)
            rows.append((s, [m.add_vert(outer), m.add_vert(inner)], [0.0, width / ARC_WIDTH], alpha))
        if i % 3 == 0:
            path.append(_around_z(radius - 0.5 * width, ang, 0.0))
    for i in range(steps):
        s0, idx0, v0, a0 = rows[i]
        s1, idx1, v1, a1 = rows[i + 1]
        if len(idx0) == 1:
            m.add_face([idx0[0], idx1[0], idx1[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s1, v1[1])], [a0, a1, a1], up)
        elif len(idx1) == 1:
            m.add_face([idx0[0], idx1[0], idx0[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s0, v0[1])], [a0, a1, a0], up)
        else:
            m.add_face([idx0[0], idx1[0], idx1[1], idx0[1]],
                       [(s0, v0[0]), (s1, v1[0]), (s1, v1[1]), (s0, v0[1])], [a0, a1, a1, a0], up)
    m.flow_path = path
    return m


BURST_WIDTH = 50.0
BURST_PLANES = 3


def _burst_half_width(s):
    peak = 0.4
    if s <= peak:
        return 0.5 * BURST_WIDTH * (0.35 + 0.65 * smoothstep(0.0, peak, s))
    return 0.5 * BURST_WIDTH * (1.0 - ((s - peak) / (1.0 - peak)) ** 1.6)


def burst_cross():
    steps = 5
    m = MeshData(
        "SM_VFX_BurstCross",
        "Three leaf-shaped cards that cross along one line and point forward. Directional bursts and flashes that read from any side.",
        "U = 0 at the base (the pivot), U = 1 at the pointed far end 100 cm ahead (flow runs forward, +X).",
        "V runs across each card, 0.5 on the centre line. All three cards use the same UVs. The leaf outline trims the picture.",
        "Middle of the base, where the three cards cross.",
        "Alpha 1 from the base to 40 % of the length, then falling smoothly to 0 at the far tip.",
        closed_v=False, smooth=True)
    for plane in range(BURST_PLANES):
        gamma = math.radians(60.0 * plane)
        side = np.array([0.0, math.sin(gamma), math.cos(gamma)])   # plane 0 stands upright
        normal = (0.0, -math.cos(gamma), math.sin(gamma))
        rows = []
        for k in range(steps + 1):
            s = k / steps
            centre = np.array([UNIT_LENGTH * s, 0.0, 0.0])
            hw = _burst_half_width(s)
            alpha = 1.0 - smoothstep(0.4, 1.0, s)
            if k == steps:
                rows.append((s, [m.add_vert(centre)], [0.5], alpha))
            else:
                hi = m.add_vert(centre + hw * side)
                lo = m.add_vert(centre - hw * side)
                rows.append((s, [hi, lo], [0.5 - hw / BURST_WIDTH, 0.5 + hw / BURST_WIDTH], alpha))
        for k in range(steps):
            s0, idx0, v0, a0 = rows[k]
            s1, idx1, v1, a1 = rows[k + 1]
            if len(idx1) == 1:
                m.add_face([idx0[0], idx1[0], idx0[1]],
                           [(s0, v0[0]), (s1, v1[0]), (s0, v0[1])], [a0, a1, a0], normal)
            else:
                m.add_face([idx0[0], idx1[0], idx1[1], idx0[1]],
                           [(s0, v0[0]), (s1, v1[0]), (s1, v1[1]), (s0, v0[1])], [a0, a1, a1, a0], normal)
    m.flow_path = [(0.0, 0.0, 0.0), (UNIT_LENGTH, 0.0, 0.0)]
    return m


# -- debris ----------------------------------------------------------------
def convex_hull(points, eps=1e-9):
    """Triangles of the convex hull of a small point set, wound to face outward.

    Brute force: a triple of points is a hull face when every other point lies
    on one side of its plane. Fine for the dozen points used here. Returns a list
    of (i, j, k) index triples; points that are not hull corners are simply unused.

    When more than three points lie in one hull plane (the side of a box, for
    example) that side is found once and split into a fan of triangles, so no
    two triangles overlap. A point lying on the straight edge between two
    corners of such a side is left out.
    """
    pts = np.asarray(points, dtype=np.float64)
    n = len(pts)
    tris = []
    done_planes = set()
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                normal = np.cross(pts[j] - pts[i], pts[k] - pts[i])
                length = float(np.linalg.norm(normal))
                if length < eps:
                    continue
                normal = normal / length
                dist = (pts - pts[i]) @ normal
                if np.all(dist >= -eps):
                    normal, dist = -normal, -dist   # make the normal point away from the other points
                    tri = (i, k, j)
                elif np.all(dist <= eps):
                    tri = (i, j, k)
                else:
                    continue
                on_plane = [int(q) for q in np.nonzero(np.abs(dist) <= eps)[0]]
                if len(on_plane) == 3:
                    tris.append(tri)
                    continue
                key = frozenset(on_plane)
                if key in done_planes:
                    continue
                done_planes.add(key)
                tris.extend(_planar_fan(pts, on_plane, normal, eps))
    return tris


def _planar_fan(pts, indices, normal, eps):
    """Fan of triangles over the convex outline of coplanar points, facing ``normal``."""
    centre = pts[indices].mean(axis=0)
    axis_a = _unit(pts[indices[0]] - centre)
    axis_b = np.cross(normal, axis_a)
    ordered = sorted(indices, key=lambda q: math.atan2(float(np.dot(pts[q] - centre, axis_b)),
                                                       float(np.dot(pts[q] - centre, axis_a))))
    # Keep only true corners: drop points inside the outline or on a straight edge.
    changed = True
    while changed and len(ordered) > 3:
        changed = False
        for c in range(len(ordered)):
            prev_p, here, next_p = (pts[ordered[c - 1]], pts[ordered[c]],
                                    pts[ordered[(c + 1) % len(ordered)]])
            turn = float(np.dot(np.cross(here - prev_p, next_p - here), normal))
            if turn <= eps:
                del ordered[c]
                changed = True
                break
    return [(ordered[0], ordered[c], ordered[c + 1]) for c in range(1, len(ordered) - 1)]


# name suffix, seed, number of scattered points, squash (x, y, z), longest side in cm, short description
DEBRIS_SPECS = [
    ("01", 4101, 12, (1.00, 0.85, 0.70), 24.0, "blocky chunk"),
    ("02", 4202, 10, (1.00, 0.90, 0.80), 16.0, "small blocky chunk"),
    ("03", 4303, 12, (1.00, 0.70, 0.32), 26.0, "thick slab"),
    ("04", 4404, 10, (1.00, 0.58, 0.24), 20.0, "thin flake"),
    ("05", 4505, 10, (1.00, 0.36, 0.30), 30.0, "long shard"),
    ("06", 4606, 11, (1.00, 0.62, 0.46), 22.0, "wedge"),
]
DEBRIS_LIGHT = _unit((0.30, -0.40, 0.86))  # fixed direction used to tint the facets


def debris(spec):
    suffix, seed, count, squash, size, kind = spec
    rng = np.random.default_rng(seed)
    # Points scattered on a bumpy ball, then squashed. Rejection keeps them apart
    # so no facet is a sliver.
    pts = []
    while len(pts) < count:
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        if all(float(np.dot(d, q)) < 0.80 for q in pts):
            pts.append(d)
    pts = np.asarray(pts) * rng.uniform(0.80, 1.0, size=(count, 1)) * np.asarray(squash)
    tris = convex_hull(pts)
    used = sorted({i for t in tris for i in t})
    remap = {old: new for new, old in enumerate(used)}
    pts = pts[used]
    tris = [tuple(remap[i] for i in t) for t in tris]

    # Scale so the longest side of the bounding box has the requested length.
    extent = pts.max(axis=0) - pts.min(axis=0)
    pts = pts * (size / float(extent.max()))
    # Pivot at the centre of volume so the chunk tumbles naturally.
    volume = 0.0
    centroid = np.zeros(3)
    for i, j, k in tris:
        v = float(np.dot(pts[i], np.cross(pts[j], pts[k]))) / 6.0
        volume += v
        centroid += v * (pts[i] + pts[j] + pts[k]) / 4.0
    pts = pts - centroid / volume

    m = MeshData(
        f"SM_VFX_Debris{suffix}",
        f"Convex low-poly debris piece ({kind}, about {size:.0f} cm long). Thrown out by impacts and breaks as mesh particles.",
        "No flow direction. UVs are a simple box projection for noise or a flat tone.",
        "Not applicable.",
        "Centre of volume, so the piece tumbles naturally.",
        "None (alpha 1). Vertex colour RGB holds one grey per facet (0.55 to 1.0) so an unlit piece still shows its facets.",
        closed_v=False, smooth=False)
    for p in pts:
        m.add_vert(p)
    lo = pts.min(axis=0)
    span = float((pts.max(axis=0) - lo).max())
    for i, j, k in tris:
        normal = _unit(np.cross(pts[j] - pts[i], pts[k] - pts[i]))
        axis = int(np.argmax(np.abs(normal)))
        a, b = [c for c in range(3) if c != axis]
        uv = [((pts[c][a] - lo[a]) / span, (pts[c][b] - lo[b]) / span) for c in (i, j, k)]
        shade = 0.55 + 0.45 * (0.5 + 0.5 * float(np.dot(normal, DEBRIS_LIGHT)))
        m.add_face([i, j, k], uv, 1.0, normal, rgb=(shade, shade, shade))
    return m


# --------------------------------------------------------------------------
# The whole kit
# --------------------------------------------------------------------------
def build_all():
    """Every mesh of the kit, in a fixed order. Returns {name: MeshData}."""
    meshes = [ring(), disc(), tube(), dome(), cone(), sphere_core(),
              trail_ribbon(), trail_cross(), helix(), arc(), burst_cross()]
    meshes += [debris(spec) for spec in DEBRIS_SPECS]
    return {m.name: m for m in meshes}


def summary(mesh):
    """Facts about one mesh for reports and documents (sizes in centimetres)."""
    lo, hi = mesh.bounds()
    along, across = mesh.uv_scale()
    alphas = [c[3] for face in mesh.colors for c in face]
    return {
        "name": mesh.name,
        "purpose": mesh.purpose,
        "triangles": mesh.triangle_count,
        "vertices": mesh.vertex_count,
        "bounds_min_cm": [round(float(v), 3) for v in lo],
        "bounds_max_cm": [round(float(v), 3) for v in hi],
        "size_cm": [round(float(v), 3) for v in (hi - lo)],
        "flow": mesh.flow,
        "across": mesh.across,
        "pivot": mesh.pivot,
        "fade": mesh.fade,
        "closed_v": mesh.closed_v,
        "shading": "smooth" if mesh.smooth else "flat",
        "cm_per_repeat_u": round(along, 1),
        "cm_per_repeat_v": round(across, 1),
        "alpha_min": round(min(alphas), 3),
        "alpha_max": round(max(alphas), 3),
    }
