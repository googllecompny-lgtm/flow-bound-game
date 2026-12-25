"""Unit tests for the effects-kit textures.

What they prove
    * the tiling noises really tile (the wrap-around seam looks like any other
      pair of neighbouring pixel lines), and the test can tell when one does not;
    * the flipbook loops (the frame after the last one is frame 0, and the jump
      from the last frame to the first is no bigger than an ordinary step);
    * shapes, gradients, packed channels and file formats are what the
      documents say they are;
    * the generator is deterministic and the PNG files on disk are up to date.

How to run (from the repository root; needs Python 3 with numpy and Pillow)

    python3 -m unittest discover -s Art/VFX/tests -v

``python3 -m pytest Art/VFX/tests`` works too. No Blender needed.
"""

import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
if KIT not in sys.path:
    sys.path.insert(0, KIT)

import kit_textures as kt  # noqa: E402

EXPORT_DIR = os.path.normpath(os.path.join(KIT, "..", "Export", "VFX"))


class TextureKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tex = kt.build_all()

    # ------------------------------------------------------------------
    # format
    # ------------------------------------------------------------------
    def test_names_and_formats(self):
        """Every texture is 8-bit, square, a power of two, and named T_VFX_..._M."""
        self.assertGreaterEqual(len(self.tex), 13)
        for name, t in self.tex.items():
            with self.subTest(name=name):
                self.assertTrue(name.startswith("T_VFX_") and name.endswith("_M"))
                self.assertEqual(t.data.dtype, np.uint8)
                h, w = t.data.shape[:2]
                self.assertEqual(h, w)
                self.assertEqual(w & (w - 1), 0, "side must be a power of two")
                self.assertIn(t.mode, ("L", "RGBA"))
                if t.mode == "RGBA":
                    self.assertEqual(t.data.shape[2], 4)
                    self.assertEqual(sorted(t.channels), ["A", "B", "G", "R"])

    def test_noise_sizes(self):
        for name in ("T_VFX_NoiseSoft_M", "T_VFX_NoiseSharp_M", "T_VFX_NoiseCells_M",
                     "T_VFX_NoiseRidged_M", "T_VFX_NoiseStreak_M", "T_VFX_NoisePack_M"):
            self.assertEqual(self.tex[name].data.shape[0], 512, name)
        for name in ("T_VFX_ShapeRadial_M", "T_VFX_ShapeRing_M", "T_VFX_ShapeBand_M",
                     "T_VFX_GradLinear_M", "T_VFX_GradCurved_M", "T_VFX_ShapePack_M"):
            self.assertEqual(self.tex[name].data.shape[0], 256, name)

    # ------------------------------------------------------------------
    # tiling
    # ------------------------------------------------------------------
    def test_tiling_textures_have_no_seam(self):
        """Every texture flagged as tiling: across the wrap-around edge, values
        and slopes change no more than between the roughest pair of ordinary
        neighbouring lines, and no more than double the interior average.
        (Shapes that are black on every border pass with a seam step of zero.)"""
        checked = 0
        for name, t in self.tex.items():
            if t.mode != "L":
                continue
            for axis, flag in (("u", t.tiles_u), ("v", t.tiles_v)):
                if not flag:
                    continue
                rep = kt.seam_report(t.data, axis)
                with self.subTest(name=name, axis=axis):
                    self.assertTrue(kt.seam_is_clean(rep), rep)
                    if rep["step_mean"] > 0.05:  # skip lines that are flat anyway
                        self.assertLess(rep["step_ratio"], 2.0, rep)
                        self.assertLess(rep["kink_ratio"], 2.0, rep)
                checked += 1
        self.assertGreaterEqual(checked, 17)

    def test_all_five_noises_tile_both_ways(self):
        """The noises have detail right up to the edge, so here the seam must be
        comparable to the interior in both directions: between half and double
        the average change between neighbouring lines, for values and for slopes."""
        for name in ("T_VFX_NoiseSoft_M", "T_VFX_NoiseSharp_M", "T_VFX_NoiseCells_M",
                     "T_VFX_NoiseRidged_M", "T_VFX_NoiseStreak_M"):
            t = self.tex[name]
            self.assertTrue(t.tiles_u and t.tiles_v, name)
            for axis in ("u", "v"):
                rep = kt.seam_report(t.data, axis)
                self.assertGreater(rep["step_mean"], 0.5, f"{name} is suspiciously flat")
                self.assertTrue(0.5 < rep["step_ratio"] < 2.0, (name, axis, rep))
                self.assertTrue(0.5 < rep["kink_ratio"] < 2.0, (name, axis, rep))
                self.assertTrue(kt.seam_is_clean(rep), (name, axis, rep))

    def test_seam_check_detects_a_real_seam(self):
        """Negative control: the same check must fail on noise that does not tile.

        The noise is sampled over 2.5 lattice cells while the lattice repeats
        every 8, so the right edge does not lead back into the left edge."""
        c = kt.pixel_centres(256)
        u, v = np.meshgrid(c, c)
        broken = kt.to_u8(0.5 + 0.5 * kt.perlin2_at(u * 2.5, v * 2.5, (8, 8), 99))
        for axis in ("u", "v"):
            rep = kt.seam_report(broken, axis)
            self.assertFalse(kt.seam_is_clean(rep), rep)
            self.assertGreater(rep["step_ratio"], 3.0, rep)
        # ... and passes when the very same noise is sampled over a whole period.
        whole = kt.to_u8(0.5 + 0.5 * kt.perlin2_at(u * 8, v * 8, (8, 8), 99))
        for axis in ("u", "v"):
            self.assertTrue(kt.seam_is_clean(kt.seam_report(whole, axis)))

    def test_seam_check_detects_a_slope_kink(self):
        """Negative control for the kink test: an arch that is 0 at both edges.
        The values meet across the wrap, but the slope turns from falling to
        rising there, which would show as a crease when the picture repeats."""
        u = kt.pixel_centres(256)
        arch = 4.0 * u * (1.0 - u)
        img = kt.to_u8(np.repeat(arch[None, :], 256, axis=0))
        rep = kt.seam_report(img, "u")
        self.assertLessEqual(rep["step_seam"], rep["step_max"])   # the value test alone would pass
        self.assertGreater(rep["kink_seam"], 3.0 * rep["kink_max"])  # the slope test catches it
        self.assertFalse(kt.seam_is_clean(rep))
        # The bowed erosion ramp has exactly this property across V, which is
        # why it is not flagged as tiling.
        curved = self.tex["T_VFX_GradCurved_M"]
        self.assertFalse(curved.tiles_v)
        self.assertFalse(kt.seam_is_clean(kt.seam_report(curved.data, "v")))

    def test_ramps_are_marked_as_not_tiling_along_u(self):
        for name in ("T_VFX_GradLinear_M", "T_VFX_GradCurved_M"):
            t = self.tex[name]
            self.assertFalse(t.tiles_u)
            self.assertFalse(kt.seam_is_clean(kt.seam_report(t.data, "u")), name)

    # ------------------------------------------------------------------
    # erosion behaviour
    # ------------------------------------------------------------------
    def test_equalised_noises_erode_linearly(self):
        """With an equalised mask, a threshold t leaves a share of 1 - t visible."""
        for name, t in self.tex.items():
            if t.mode == "L" and t.histogram == "equalised":
                counts = np.bincount(t.data.ravel(), minlength=256)
                self.assertEqual(counts.min(), counts.max(), name)  # all 256 levels equally used
                for thr in (0.1, 0.25, 0.5, 0.75, 0.9):
                    self.assertAlmostEqual(kt.coverage(t.data, thr), 1.0 - thr, delta=0.004, msg=name)

    def test_ridged_noise_uses_the_full_range(self):
        d = self.tex["T_VFX_NoiseRidged_M"].data
        self.assertEqual(int(d.min()), 0)
        self.assertEqual(int(d.max()), 255)
        self.assertLess(kt.coverage(d, 0.75), 0.25)  # bright veins are the minority

    # ------------------------------------------------------------------
    # shapes and gradients
    # ------------------------------------------------------------------
    @staticmethod
    def _border(d):
        return np.concatenate([d[0, :], d[-1, :], d[:, 0], d[:, -1]])

    def test_round_shapes_are_black_at_the_border(self):
        for name in ("T_VFX_ShapeRadial_M", "T_VFX_ShapeRing_M"):
            d = self.tex[name].data
            self.assertEqual(int(self._border(d).max()), 0, name)
            self.assertEqual(int(d.max()), 255, name)
            self.assertTrue(np.array_equal(d, d[::-1, :]) and np.array_equal(d, d[:, ::-1]), name)
            self.assertTrue(np.array_equal(d, d.T), name)

    def test_radial_falloff_decreases_from_the_centre(self):
        d = self.tex["T_VFX_ShapeRadial_M"].data.astype(int)
        half = d[128, 128:]
        self.assertEqual(half[0], 255)
        self.assertTrue(np.all(np.diff(half) <= 0))

    def test_ring_has_crisp_outside_and_soft_inside(self):
        d = self.tex["T_VFX_ShapeRing_M"].data.astype(int)
        half = d[128, 128:]
        peak = int(np.argmax(half))
        self.assertEqual(half[0], 0)                       # hollow centre
        inner_width = peak - int(np.argmax(half > 12))     # from 5 % up to the peak
        outer_width = int(np.argmax(half[peak:] < 12))     # from the peak down to 5 %
        self.assertGreater(inner_width, 2 * outer_width)
        self.assertGreaterEqual(outer_width, 6, "outer edge still needs a few pixels to stay smooth")

    def test_band(self):
        d = self.tex["T_VFX_ShapeBand_M"].data.astype(int)
        self.assertTrue(np.all(d == d[:, :1]))             # constant along U
        col = d[:, 0]
        self.assertEqual(col[0], 0)
        self.assertEqual(col[-1], 0)
        self.assertEqual(col[128], 255)
        self.assertTrue(np.array_equal(col, col[::-1]))

    def test_linear_gradient(self):
        d = self.tex["T_VFX_GradLinear_M"].data.astype(int)
        self.assertTrue(np.all(d == d[:1, :]))             # constant along V
        row = d[0]
        self.assertEqual(row[0], 0)
        self.assertEqual(row[-1], 255)
        self.assertTrue(np.all(np.diff(row) >= 0))
        self.assertLessEqual(int(np.diff(row).max()), 1)   # no banding steps

    def test_curved_gradient(self):
        d = self.tex["T_VFX_GradCurved_M"].data.astype(int)
        self.assertTrue(np.all(np.diff(d, axis=1) >= 0))   # rises along U on every row
        self.assertTrue(np.array_equal(d, d[::-1, :]))     # symmetric across V
        self.assertLessEqual(int(d.min()), 1)
        self.assertEqual(int(d.max()), 255)
        # The centre line leads the edges by the bow: same value is reached earlier in U.
        centre, edge = d[128], d[0]
        level = 128
        lead = (int(np.argmax(edge >= level)) - int(np.argmax(centre >= level))) / d.shape[1]
        self.assertAlmostEqual(lead, kt.GRAD_CURVED_BOW, delta=0.02)

    def test_debug_texture_marks_the_edges(self):
        d = self.tex["T_VFX_DebugFlow_M"].data
        self.assertTrue(np.all(d[:, 0] == 255))            # U = 0: white bar
        self.assertTrue(np.all(d[2, 12:] == d[2, 12]))     # V = 0: solid line
        self.assertGreater(len(np.unique(d[-3, 12:])), 1)  # V = 1: dashed line
        # chevrons get brighter along U
        bright = [int(d[40:216, x0:x0 + 64].max()) for x0 in (0 + 12, 64, 128, 192)]
        self.assertTrue(bright[1] < bright[2] < bright[3])

    # ------------------------------------------------------------------
    # channel packing
    # ------------------------------------------------------------------
    def test_packed_channels_match_the_single_textures(self):
        for pack_name in ("T_VFX_NoisePack_M", "T_VFX_ShapePack_M"):
            pack = self.tex[pack_name]
            for i, ch in enumerate("RGBA"):
                single = self.tex[pack.channels[ch]].data
                packed = pack.data[..., i]
                with self.subTest(pack=pack_name, channel=ch):
                    if ch == "A":
                        self.assertTrue(np.array_equal(packed, np.maximum(single, kt.PACK_MIN_ALPHA)))
                    else:
                        self.assertTrue(np.array_equal(packed, single))

    def test_packed_channels_are_four_different_masks(self):
        for pack_name in ("T_VFX_NoisePack_M", "T_VFX_ShapePack_M"):
            d = self.tex[pack_name].data.astype(np.float64)
            for i in range(4):
                for j in range(i + 1, 4):
                    diff = np.abs(d[..., i] - d[..., j]).mean()
                    self.assertGreater(diff, 10.0, f"{pack_name} channels {i} and {j} look alike")

    def test_packed_alpha_is_never_zero(self):
        """Unreal's PNG infill only touches pixels whose alpha is exactly 0."""
        for pack_name in ("T_VFX_NoisePack_M", "T_VFX_ShapePack_M"):
            self.assertGreaterEqual(int(self.tex[pack_name].data[..., 3].min()), 1)

    # ------------------------------------------------------------------
    # flipbook
    # ------------------------------------------------------------------
    def _frames(self):
        sheet = self.tex["T_VFX_PuffLoop_8x8_M"].data
        return np.stack([kt.flipbook_frame_from_sheet(sheet, i) for i in range(kt.FLIPBOOK_FRAMES)])

    def test_flipbook_layout(self):
        sheet = self.tex["T_VFX_PuffLoop_8x8_M"].data
        self.assertEqual(sheet.shape, (1024, 1024))
        self.assertEqual(kt.FLIPBOOK_GRID * kt.FLIPBOOK_FRAME, 1024)
        frames = self._frames()
        self.assertEqual(frames.shape, (64, 128, 128))
        # frame 0 is top-left, frame 1 is to its right, frame 8 starts the second row
        self.assertTrue(np.array_equal(sheet[:128, :128], kt.to_u8(kt.puff_frame(0))))
        self.assertTrue(np.array_equal(sheet[:128, 128:256], kt.to_u8(kt.puff_frame(1))))
        self.assertTrue(np.array_equal(sheet[128:256, :128], kt.to_u8(kt.puff_frame(8))))

    def test_flipbook_loops_exactly(self):
        """The noise repeats in time: frame 64 is frame 0, frame 65 is frame 1, frame -1 is frame 63."""
        n = kt.FLIPBOOK_FRAMES
        for i in (0, 1, 17):
            a = kt.puff_frame(i)
            b = kt.puff_frame(i + n)
            self.assertLess(float(np.abs(a - b).max()), 1e-9)
        self.assertLess(float(np.abs(kt.puff_frame(-1) - kt.puff_frame(n - 1)).max()), 1e-9)

    def test_flipbook_wrap_step_is_an_ordinary_step(self):
        rep = kt.loop_report(self._frames())
        self.assertGreater(rep["inner_min"], 0.5, "the puff must actually change from frame to frame")
        self.assertLessEqual(rep["wrap_step"], rep["inner_max"] * 1.05, rep)
        self.assertGreaterEqual(rep["wrap_step"], rep["inner_min"] * 0.95, rep)
        self.assertTrue(0.5 < rep["wrap_ratio"] < 1.5, rep)

    def test_loop_check_detects_a_broken_loop(self):
        """Negative control: drop the last 16 frames and the wrap step becomes a visible jump."""
        frames = self._frames()[:48]
        rep = kt.loop_report(frames)
        self.assertGreater(rep["wrap_step"], rep["inner_max"] * 2.0, rep)

    def test_flipbook_frames_are_black_at_their_borders(self):
        frames = self._frames()
        border = max(int(frames[:, 0, :].max()), int(frames[:, -1, :].max()),
                     int(frames[:, :, 0].max()), int(frames[:, :, -1].max()))
        self.assertEqual(border, 0)

    def test_flipbook_frames_are_soft_and_filled(self):
        frames = self._frames().astype(np.float64)
        for i in range(0, 64, 7):
            f = frames[i]
            self.assertEqual(f.max(), 255)
            lit = (f > 12).mean()
            self.assertTrue(0.25 < lit < 0.70, f"frame {i} covers {lit:.2f} of its cell")
            mid = ((f > 40) & (f < 215)).sum() / max((f > 12).sum(), 1)
            self.assertGreater(mid, 0.35, f"frame {i} should be mostly soft greys, not a hard blob")
        # centre of mass stays near the middle of the frame
        ys, xs = np.mgrid[0:128, 0:128]
        for i in range(0, 64, 9):
            w = frames[i]
            cx, cy = (w * xs).sum() / w.sum(), (w * ys).sum() / w.sum()
            self.assertLess(abs(cx - 63.5), 12)
            self.assertLess(abs(cy - 63.5), 12)

    # ------------------------------------------------------------------
    # determinism and files on disk
    # ------------------------------------------------------------------
    def test_generator_is_deterministic(self):
        again = kt.build_all()
        self.assertEqual(list(again), list(self.tex))
        for name in self.tex:
            self.assertTrue(np.array_equal(again[name].data, self.tex[name].data), name)

    def test_exported_png_files_match_the_generator(self):
        if not os.path.isdir(EXPORT_DIR):
            self.skipTest("Art/Export/VFX does not exist yet; run make_textures.py first")
        from PIL import Image
        missing = [n for n in self.tex if not os.path.isfile(os.path.join(EXPORT_DIR, n + ".png"))]
        if len(missing) == len(self.tex):
            self.skipTest("no texture files exported yet; run make_textures.py first")
        self.assertEqual(missing, [])
        for name, t in self.tex.items():
            with Image.open(os.path.join(EXPORT_DIR, name + ".png")) as img:
                self.assertEqual(img.mode, t.mode, name)
                self.assertEqual(img.format, "PNG")
                on_disk = np.array(img)
            self.assertEqual(on_disk.dtype, np.uint8, name)
            self.assertTrue(np.array_equal(on_disk, t.data), f"{name}.png is stale; run make_textures.py")


if __name__ == "__main__":
    unittest.main()
