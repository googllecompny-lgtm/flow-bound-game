"""Unit tests for the effects-kit mesh data (no Blender needed).

What they prove
    * UVs stay inside 0..1, U covers the whole flow and runs the documented way;
    * meshes that wrap around an axis have a clean seam (no face is stretched
      backwards across it);
    * triangle counts, sizes and pivots are the ones listed in the documents;
    * normals are unit length and point out of the surface, also after the
      conversion to Blender space, which mirrors Y;
    * vertex-colour fades are where the documents say;
    * debris pieces are closed, convex and centred on their centre of volume;
    * the generator is deterministic.

How to run (from the repository root; needs Python 3 with numpy)

    python3 -m unittest discover -s Art/VFX/tests -v
"""

import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
if KIT not in sys.path:
    sys.path.insert(0, KIT)

import kit_meshes as km  # noqa: E402

# name: triangles. These numbers are quoted in docs/art/vfx-kit.md.
EXPECTED_TRIANGLES = {
    "SM_VFX_Ring": 192,
    "SM_VFX_Disc": 144,
    "SM_VFX_Tube": 192,
    "SM_VFX_Dome": 352,
    "SM_VFX_Cone": 168,
    "SM_VFX_SphereCore": 360,
    "SM_VFX_TrailRibbon": 15,
    "SM_VFX_TrailCross": 30,
    "SM_VFX_Helix": 94,
    "SM_VFX_Arc": 46,
    "SM_VFX_BurstCross": 27,
}
# name: (min corner, max corner) in centimetres, Unreal axes
EXPECTED_BOUNDS = {
    "SM_VFX_Ring": ((-50, -50, 0), (50, 50, 0)),
    "SM_VFX_Disc": ((-50, -50, 0), (50, 50, 0)),
    "SM_VFX_Tube": ((-50, -50, 0), (50, 50, 100)),
    "SM_VFX_Dome": ((-50, -50, 0), (50, 50, 50)),
    "SM_VFX_Cone": ((0, -50, -50), (100, 50, 50)),
    "SM_VFX_SphereCore": ((-50, -50, -50), (50, 50, 50)),
    "SM_VFX_TrailRibbon": ((-100, -10, 0), (0, 10, 0)),
    "SM_VFX_TrailCross": ((-100, -10, -10), (0, 10, 10)),
    "SM_VFX_BurstCross": ((0, -21.65, -25), (100, 21.65, 25)),
}
DEBRIS = [f"SM_VFX_Debris{spec[0]}" for spec in km.DEBRIS_SPECS]


def tri_area(p0, p1, p2):
    return 0.5 * float(np.linalg.norm(np.cross(p1 - p0, p2 - p0)))


class MeshKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes = km.build_all()

    def flow_meshes(self):
        return {n: m for n, m in self.meshes.items() if n not in DEBRIS}

    # ------------------------------------------------------------------
    def test_kit_contents(self):
        names = list(self.meshes)
        self.assertEqual(len(names), 17)
        self.assertEqual(len(DEBRIS), 6)
        for n in names:
            self.assertTrue(n.startswith("SM_VFX_"), n)
        for n in list(EXPECTED_TRIANGLES) + DEBRIS:
            self.assertIn(n, self.meshes)

    def test_triangle_counts(self):
        for name, count in EXPECTED_TRIANGLES.items():
            self.assertEqual(self.meshes[name].triangle_count, count, name)
        for name in DEBRIS:
            m = self.meshes[name]
            self.assertEqual(m.triangle_count, 2 * m.vertex_count - 4, name)  # closed triangle mesh
            self.assertTrue(8 <= m.triangle_count <= 24, (name, m.triangle_count))
        total = sum(m.triangle_count for m in self.meshes.values())
        self.assertLess(total, 2000)

    def test_bounds_and_pivots(self):
        for name, (lo, hi) in EXPECTED_BOUNDS.items():
            blo, bhi = self.meshes[name].bounds()
            np.testing.assert_allclose(blo, lo, atol=0.02, err_msg=name)
            np.testing.assert_allclose(bhi, hi, atol=0.02, err_msg=name)
        # helix: on a 50 cm column, 100 cm tall, pivot on the axis at the bottom
        lo, hi = self.meshes["SM_VFX_Helix"].bounds()
        self.assertAlmostEqual(lo[2], 0.0, places=6)
        self.assertAlmostEqual(hi[2], 100.0, places=6)
        self.assertLess(max(abs(lo[0]), abs(lo[1]), hi[0], hi[1]), 51.0)
        # arc: outer edge on the 50 cm circle around the pivot, opening forward
        arc = np.asarray(self.meshes["SM_VFX_Arc"].verts)
        radii = np.hypot(arc[:, 0], arc[:, 1])
        self.assertAlmostEqual(float(radii.max()), 50.0, places=6)
        self.assertGreaterEqual(float(radii.min()), 50.0 - km.ARC_WIDTH - 1e-6)
        self.assertTrue(np.all(arc[:, 0] > 0))        # everything is in front of the pivot
        self.assertTrue(np.allclose(arc[:, 2], 0.0))

    def test_no_degenerate_faces(self):
        for name, m in self.meshes.items():
            for (p0, p1, p2), _ in m.triangles():
                self.assertGreater(tri_area(p0, p1, p2), 1e-3, name)
            for f in m.faces:
                self.assertEqual(len(set(f)), len(f), name)
                self.assertIn(len(f), (3, 4), name)

    def test_no_stray_or_duplicate_vertices(self):
        for name, m in self.meshes.items():
            used = {i for f in m.faces for i in f}
            self.assertEqual(used, set(range(m.vertex_count)), name)
            if name in ("SM_VFX_BurstCross", "SM_VFX_TrailCross"):
                continue  # crossing cards meet at a shared tip on purpose
            v = np.asarray(m.verts)
            d = np.linalg.norm(v[:, None, :] - v[None, :, :], axis=2)
            d[np.diag_indices_from(d)] = 1.0
            self.assertGreater(float(d.min()), 1e-3, name)

    # ------------------------------------------------------------------
    # UVs
    # ------------------------------------------------------------------
    def test_uvs_stay_inside_zero_to_one(self):
        for name, m in self.meshes.items():
            uv = np.asarray([c for face in m.uvs for c in face])
            self.assertGreaterEqual(float(uv.min()), -1e-9, name)
            self.assertLessEqual(float(uv.max()), 1.0 + 1e-9, name)

    def test_u_covers_the_whole_flow(self):
        for name, m in self.flow_meshes().items():
            u = np.asarray([c[0] for face in m.uvs for c in face])
            self.assertAlmostEqual(float(u.min()), 0.0, places=9, msg=name)
            self.assertAlmostEqual(float(u.max()), 1.0, places=9, msg=name)

    def test_v_covers_zero_to_one(self):
        for name, m in self.flow_meshes().items():
            v = np.asarray([c[1] for face in m.uvs for c in face])
            if name == "SM_VFX_Helix":
                # full width is 0..1; pointed ends stay centred on 0.5
                self.assertAlmostEqual(float(v.min()), 0.0, places=6)
                self.assertAlmostEqual(float(v.max()), 1.0, places=6)
            elif name == "SM_VFX_Arc":
                self.assertAlmostEqual(float(v.min()), 0.0, places=9)
                self.assertAlmostEqual(float(v.max()), 1.0, places=2)
            else:
                self.assertAlmostEqual(float(v.min()), 0.0, places=9, msg=name)
                self.assertAlmostEqual(float(v.max()), 1.0, places=9, msg=name)

    def test_closed_meshes_have_a_clean_seam(self):
        """Around the axis every face spans exactly one step of V, including the
        faces that touch the seam; no face runs backwards from V near 1 to V = 0."""
        closed = [n for n, m in self.meshes.items() if m.closed_v]
        self.assertEqual(sorted(closed), sorted(["SM_VFX_Ring", "SM_VFX_Disc", "SM_VFX_Tube",
                                                 "SM_VFX_Dome", "SM_VFX_Cone", "SM_VFX_SphereCore"]))
        for name in closed:
            m = self.meshes[name]
            step = 1.0 / m.v_segments
            seam_low = seam_high = 0
            for face in m.uvs:
                vs = [c[1] for c in face]
                self.assertAlmostEqual(max(vs) - min(vs), step, places=9, msg=name)
                seam_low += min(vs) < 1e-12
                seam_high += max(vs) > 1.0 - 1e-12
            self.assertGreater(seam_low, 0, name)
            self.assertEqual(seam_low, seam_high, name)
            # the two sides of the seam share their vertices (the mesh is welded there)
            first = {i for f, uv in zip(m.faces, m.uvs) for i, c in zip(f, uv) if c[1] < 1e-12}
            last = {i for f, uv in zip(m.faces, m.uvs) for i, c in zip(f, uv) if c[1] > 1.0 - 1e-12}
            self.assertEqual(first, last, name)

    def test_uv_triangles_are_not_flipped_or_collapsed(self):
        """Every triangle has some area in UV space and all of a mesh's triangles
        have the same UV winding (no mirrored patches)."""
        for name, m in self.flow_meshes().items():
            b = m.to_blender()
            signs = set()
            for f, uv in zip(b["faces"], b["uvs"]):
                for k in range(1, len(f) - 1):
                    (u0, v0), (u1, v1), (u2, v2) = uv[0], uv[k], uv[k + 1]
                    area = 0.5 * ((u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0))
                    self.assertGreater(abs(area), 1e-7, name)
                    signs.add(area > 0)
            self.assertEqual(len(signs), 1, f"{name} has mirrored UV patches")

    def test_u_runs_along_the_documented_flow(self):
        def corners(m):
            v = np.asarray(m.verts)
            for f, uv in zip(m.faces, m.uvs):
                for i, c in zip(f, uv):
                    yield v[i], c[0], c[1]

        def check(name, measure, lo_ok=None):
            pts = list(corners(self.meshes[name]))
            us = np.array([p[1] for p in pts])
            vals = np.array([measure(p[0]) for p in pts])
            order = np.argsort(us, kind="stable")
            # value must never decrease as U grows (compare the extremes within each U level)
            levels = np.unique(np.round(us, 9))
            prev_max = -np.inf
            for lv in levels:
                sel = vals[np.abs(us - lv) < 1e-9]
                self.assertGreaterEqual(float(sel.min()), prev_max - 1e-6, f"{name}: U does not follow the flow")
                prev_max = float(sel.max())
            self.assertGreater(float(vals[order[-1]]), float(vals[order[0]]), name)

        check("SM_VFX_Ring", lambda p: math.hypot(p[0], p[1]))             # outward
        check("SM_VFX_Disc", lambda p: math.hypot(p[0], p[1]))             # outward
        check("SM_VFX_Tube", lambda p: p[2])                               # upward
        check("SM_VFX_Dome", lambda p: math.atan2(math.hypot(p[0], p[1]), p[2]))  # top to rim
        check("SM_VFX_Cone", lambda p: p[0])                               # forward
        check("SM_VFX_SphereCore", lambda p: -p[0])                        # front to back
        check("SM_VFX_TrailRibbon", lambda p: -p[0])                       # backward
        check("SM_VFX_TrailCross", lambda p: -p[0])                        # backward
        check("SM_VFX_BurstCross", lambda p: p[0])                         # forward
        check("SM_VFX_Arc", lambda p: math.atan2(p[1], p[0]))              # left to right
        # helix: the centre line (average of a row's corners) climbs with U
        m = self.meshes["SM_VFX_Helix"]
        pts = list(corners(m))
        by_u = {}
        for p, u, _ in pts:
            by_u.setdefault(round(u, 9), []).append(p[2])
        zs = [float(np.mean(by_u[u])) for u in sorted(by_u)]
        self.assertTrue(all(b > a for a, b in zip(zs, zs[1:])))

    def test_v_directions(self):
        """Spot checks of the V directions quoted in the documents."""
        def corner_list(name):
            m = self.meshes[name]
            v = np.asarray(m.verts)
            return [(v[i], c) for f, uv in zip(m.faces, m.uvs) for i, c in zip(f, uv)]

        # Ring: V = 0.25 is a quarter turn from forward (+X) towards the right (+Y).
        for p, (u, v) in corner_list("SM_VFX_Ring"):
            if abs(v - 0.25) < 1e-9:
                self.assertGreater(p[1], 0); self.assertAlmostEqual(p[0], 0.0, places=6)
        # Cone and sphere: V = 0 is underneath, V = 0.25 is to the right, V = 0.5 is on top.
        for name in ("SM_VFX_Cone", "SM_VFX_SphereCore"):
            for p, (u, v) in corner_list(name):
                if math.hypot(p[1], p[2]) < 1e-6:
                    continue
                if abs(v - 0.0) < 1e-9 or abs(v - 1.0) < 1e-9:
                    self.assertLess(p[2], 0, name); self.assertAlmostEqual(p[1], 0.0, places=6)
                if abs(v - 0.25) < 1e-9:
                    self.assertGreater(p[1], 0, name)
                if abs(v - 0.5) < 1e-9:
                    self.assertGreater(p[2], 0, name)
        # Trail ribbon: V = 0 on the left edge (-Y), V = 1 on the right edge (+Y).
        for p, (u, v) in corner_list("SM_VFX_TrailRibbon"):
            if u == 0.0:
                self.assertAlmostEqual(v, 0.5 + p[1] / km.TRAIL_WIDTH, places=9)
        # Helix: the upper edge has the smaller V.
        m = self.meshes["SM_VFX_Helix"]
        v = np.asarray(m.verts)
        for f, uv in zip(m.faces, m.uvs):
            if len(f) == 4:
                top = [(v[i][2], c[1]) for i, c in zip(f, uv) if abs(c[0] - uv[0][0]) < 1e-9]
                top.sort()
                self.assertGreater(top[0][1], top[-1][1])   # lower point has the larger V
        # Arc: V = 0 on the outer edge.
        for p, (u, vv) in corner_list("SM_VFX_Arc"):
            if vv == 0.0:
                self.assertAlmostEqual(math.hypot(p[0], p[1]), 50.0, places=6)

    def test_taper_trims_instead_of_squeezing(self):
        """On the tapered strips V is tied to real distance, so the picture keeps
        its scale and is simply cut off by the outline."""
        m = self.meshes["SM_VFX_TrailRibbon"]
        v = np.asarray(m.verts)
        for f, uv in zip(m.faces, m.uvs):
            for i, c in zip(f, uv):
                self.assertAlmostEqual(c[1], 0.5 + v[i][1] / km.TRAIL_WIDTH, places=9)
                self.assertAlmostEqual(c[0], -v[i][0] / km.UNIT_LENGTH, places=9)

    def test_texture_scale_figures(self):
        """Centimetres covered by one texture repeat (quoted in the documents)."""
        along, across = self.meshes["SM_VFX_Tube"].uv_scale()
        self.assertAlmostEqual(along, 100.0, delta=0.5)
        self.assertAlmostEqual(across, 2 * math.pi * 50, delta=2.5)   # the wall is made of 32 flat panels
        along, across = self.meshes["SM_VFX_TrailRibbon"].uv_scale()
        self.assertAlmostEqual(along, 100.0, delta=0.5)
        self.assertAlmostEqual(across, km.TRAIL_WIDTH, delta=0.1)

    # ------------------------------------------------------------------
    # normals and winding
    # ------------------------------------------------------------------
    def test_normals_are_unit_length(self):
        for name, m in self.meshes.items():
            n = np.asarray([c for face in m.normals for c in face])
            np.testing.assert_allclose(np.linalg.norm(n, axis=1), 1.0, atol=1e-9, err_msg=name)

    def test_blender_conversion_mirrors_y_and_keeps_faces_outward(self):
        for name, m in self.meshes.items():
            b = m.to_blender()
            src = np.asarray(m.verts)
            dst = np.asarray(b["verts"])
            np.testing.assert_allclose(dst[:, 0], src[:, 0] / 100.0, atol=1e-12)
            np.testing.assert_allclose(dst[:, 1], -src[:, 1] / 100.0, atol=1e-12)
            np.testing.assert_allclose(dst[:, 2], src[:, 2] / 100.0, atol=1e-12)
            self.assertEqual(len(b["faces"]), len(m.faces))
            for f, uv, nrm in zip(b["faces"], b["uvs"], b["normals"]):
                pts = dst[f]
                geo = np.zeros(3)
                for k in range(len(f)):
                    geo += np.cross(pts[k], pts[(k + 1) % len(f)])
                geo /= np.linalg.norm(geo)
                for nv in nrm:
                    # stored normal and Blender's face normal agree to within 40 degrees
                    self.assertGreater(float(np.dot(geo, nv)), math.cos(math.radians(40)), name)
                for u, v in uv:
                    self.assertTrue(-1e-9 <= v <= 1 + 1e-9)

    def test_v_is_flipped_for_blender(self):
        m = self.meshes["SM_VFX_TrailRibbon"]
        b = m.to_blender()
        # same multiset of (u, 1 - v) per face
        for uv_ue, uv_bl in zip(m.uvs, b["uvs"]):
            a = sorted((round(u, 9), round(1.0 - v, 9)) for u, v in uv_ue)
            c = sorted((round(u, 9), round(v, 9)) for u, v in uv_bl)
            self.assertEqual(a, c)

    def test_round_meshes_have_exact_normals(self):
        tube = self.meshes["SM_VFX_Tube"]
        v = np.asarray(tube.verts)
        for f, nrm in zip(tube.faces, tube.normals):
            for i, n in zip(f, nrm):
                np.testing.assert_allclose(n, (v[i][0] / 50.0, v[i][1] / 50.0, 0.0), atol=1e-9)
        for name, centre in (("SM_VFX_SphereCore", (0, 0, 0)), ("SM_VFX_Dome", (0, 0, 0))):
            m = self.meshes[name]
            v = np.asarray(m.verts)
            for f, nrm in zip(m.faces, m.normals):
                for i, n in zip(f, nrm):
                    np.testing.assert_allclose(n, v[i] / 50.0, atol=1e-9, err_msg=name)
        cone = self.meshes["SM_VFX_Cone"]
        v = np.asarray(cone.verts)
        for f, nrm in zip(cone.faces, cone.normals):
            for i, n in zip(f, nrm):
                self.assertLess(n[0], 0)                       # leans back towards the tip
                if math.hypot(v[i][1], v[i][2]) > 1e-6:
                    radial = np.array([0.0, v[i][1], v[i][2]]); radial /= np.linalg.norm(radial)
                    self.assertGreater(float(np.dot(n, radial)), 0.85)
        for name in ("SM_VFX_Ring", "SM_VFX_Disc", "SM_VFX_TrailRibbon", "SM_VFX_Arc"):
            for nrm in self.meshes[name].normals:
                for n in nrm:
                    self.assertEqual(tuple(n), (0.0, 0.0, 1.0), name)

    # ------------------------------------------------------------------
    # vertex colours
    # ------------------------------------------------------------------
    def test_vertex_colours(self):
        for name, m in self.meshes.items():
            col = np.asarray([c for face in m.colors for c in face])
            self.assertGreaterEqual(float(col.min()), 0.0, name)
            self.assertLessEqual(float(col.max()), 1.0, name)
            if name in DEBRIS:
                self.assertTrue(np.all(col[:, 3] == 1.0), name)
                self.assertTrue(np.all(col[:, 0] == col[:, 1]) and np.all(col[:, 1] == col[:, 2]), name)
                self.assertGreaterEqual(float(col[:, 0].min()), 0.55)
                self.assertGreater(float(col[:, 0].max() - col[:, 0].min()), 0.15, name)
            else:
                self.assertTrue(np.all(col[:, :3] == 1.0), name)

    def test_fades_are_where_the_documents_say(self):
        def alpha_at(name, u_value):
            m = self.meshes[name]
            vals = {round(c[3], 9) for uv, col in zip(m.uvs, m.colors) for t, c in zip(uv, col)
                    if abs(t[0] - u_value) < 1e-9}
            self.assertEqual(len(vals), 1, (name, u_value, vals))
            return vals.pop()

        self.assertEqual(alpha_at("SM_VFX_Ring", 0.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Ring", 0.5), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Ring", 1.0), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Tube", 0.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Tube", 0.2), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Tube", 0.8), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Tube", 1.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Dome", 0.0), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Dome", 1.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Cone", 0.0), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Cone", 0.5), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Cone", 1.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_TrailRibbon", 0.0), 1.0)
        self.assertEqual(alpha_at("SM_VFX_TrailRibbon", 0.25), 1.0)
        self.assertEqual(alpha_at("SM_VFX_TrailRibbon", 1.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Helix", 0.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Helix", 0.5), 1.0)
        self.assertEqual(alpha_at("SM_VFX_Helix", 1.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Arc", 0.0), 0.0)
        self.assertEqual(alpha_at("SM_VFX_Arc", 1.0), 1.0)
        self.assertEqual(alpha_at("SM_VFX_BurstCross", 0.0), 1.0)
        self.assertEqual(alpha_at("SM_VFX_BurstCross", 0.4), 1.0)
        self.assertEqual(alpha_at("SM_VFX_BurstCross", 1.0), 0.0)
        for name in ("SM_VFX_Disc", "SM_VFX_SphereCore"):
            col = np.asarray([c for face in self.meshes[name].colors for c in face])
            self.assertTrue(np.all(col == 1.0), name)

    # ------------------------------------------------------------------
    # debris
    # ------------------------------------------------------------------
    def test_debris_pieces_are_closed_convex_and_centred(self):
        for spec, name in zip(km.DEBRIS_SPECS, DEBRIS):
            m = self.meshes[name]
            v = np.asarray(m.verts)
            # closed: every edge is used by exactly two triangles, once in each direction
            edges = {}
            for f in m.faces:
                self.assertEqual(len(f), 3)
                for k in range(3):
                    e = (f[k], f[(k + 1) % 3])
                    edges[e] = edges.get(e, 0) + 1
            for (a, b), count in edges.items():
                self.assertEqual(count, 1, name)
                self.assertIn((b, a), edges, name)
            # convex: no vertex lies outside any face plane; normals point outward
            volume = 0.0
            centroid = np.zeros(3)
            for f, nrm in zip(m.faces, m.normals):
                p0, p1, p2 = v[f[0]], v[f[1]], v[f[2]]
                n = np.cross(p1 - p0, p2 - p0); n /= np.linalg.norm(n)
                np.testing.assert_allclose(nrm[0], n, atol=1e-9)
                self.assertLessEqual(float(((v - p0) @ n).max()), 1e-6, name)
                vol = float(np.dot(p0, np.cross(p1, p2))) / 6.0
                volume += vol
                centroid += vol * (p0 + p1 + p2) / 4.0
            self.assertGreater(volume, 0, name)
            np.testing.assert_allclose(centroid / volume, 0.0, atol=1e-6, err_msg=name)
            # size as specified; no sliver facets; no needle-thin piece
            size = v.max(axis=0) - v.min(axis=0)
            self.assertAlmostEqual(float(size.max()), spec[4], places=6, msg=name)
            self.assertGreater(float(size.min()), 0.15 * float(size.max()), name)
            for (p0, p1, p2), _ in m.triangles():
                self.assertGreater(tri_area(p0, p1, p2), 1.0, name)   # at least 1 square cm

    def test_debris_pieces_differ(self):
        sizes = []
        for name in DEBRIS:
            lo, hi = self.meshes[name].bounds()
            sizes.append(tuple(np.round(np.sort(hi - lo), 2)))
        self.assertEqual(len(set(sizes)), len(sizes))

    def test_convex_hull_helper(self):
        cube = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
        pts = np.array(cube + [(0.5, 0.5, 0.5)], dtype=float) + np.linspace(0, 1e-3, 27).reshape(9, 3)
        tris = km.convex_hull(pts)
        self.assertNotIn(8, {i for t in tris for i in t})   # the inner point is not on the hull
        self.assertEqual(len(tris), 12)

    # ------------------------------------------------------------------
    def test_generator_is_deterministic(self):
        again = km.build_all()
        self.assertEqual(list(again), list(self.meshes))
        for name, m in self.meshes.items():
            o = again[name]
            self.assertEqual(m.verts, o.verts, name)
            self.assertEqual(m.faces, o.faces, name)
            self.assertEqual(m.uvs, o.uvs, name)
            self.assertEqual(m.colors, o.colors, name)
            self.assertEqual(m.normals, o.normals, name)

    def test_summary_has_the_documented_fields(self):
        s = km.summary(self.meshes["SM_VFX_Tube"])
        self.assertEqual(s["triangles"], 192)
        self.assertEqual(s["size_cm"], [100.0, 100.0, 100.0])
        self.assertEqual(s["bounds_min_cm"][2], 0.0)
        self.assertEqual((s["alpha_min"], s["alpha_max"]), (0.0, 1.0))


if __name__ == "__main__":
    unittest.main()
