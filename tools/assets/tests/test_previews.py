"""Tests for the preview tools' shared rules and for the contact sheet layout. Offline, no Blender."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import support
from support import Lines, item, make_zip, write_manifest

import assetlib
import previewlib

try:
    import numpy
    from PIL import Image
    HAVE_IMAGING = True
except ImportError:  # the sheet tests need Pillow and numpy; the rules do not
    HAVE_IMAGING = False


def png_bytes(folder: Path, grey: int, size: int = 32) -> bytes:
    path = folder / "scratch.png"
    previewlib.write_png(path, numpy.full((size, size, 3), grey))
    return path.read_bytes()


class MapNames(unittest.TestCase):
    def test_both_naming_styles_are_recognised(self):
        cases = {
            "Concrete034_1K-JPG_Color.jpg": "colour",
            "Concrete034_1K-JPG_NormalGL.jpg": "normal_gl",
            "Concrete034_1K-JPG_NormalDX.jpg": "normal_dx",
            "Concrete034_1K-JPG_Roughness.jpg": "roughness",
            "Concrete034_1K-JPG_Displacement.jpg": "height",
            "Concrete034_1K-JPG_AmbientOcclusion.jpg": "occlusion",
            "Metal012_1K-PNG_Metalness.png": "metallic",
            "asphalt_02_diff_1k.jpg": "colour",
            "asphalt_02_nor_gl_1k.jpg": "normal_gl",
            "asphalt_02_nor_dx_1k.jpg": "normal_dx",
            "asphalt_02_arm_1k.jpg": "arm",
            "asphalt_02_rough_1k.jpg": "roughness",
            "asphalt_02_disp_1k.png": "height",
            "Concrete034.png": None,
            "grid_dark.png": None,
            "colorful_poster.png": None,
            "DaySkyHDRI021A_2K_TONEMAPPED.jpg": None,
        }
        for name, expected in cases.items():
            self.assertEqual(previewlib.map_kind(name), expected, name)

    def test_script_arguments(self):
        self.assertEqual(previewlib.split_cli(["blender", "--background", "--python", "x.py", "--", "--selftest"]), ["--selftest"])
        self.assertEqual(previewlib.split_cli(["x.py", "--", "--only", "kenney"]), ["--only", "kenney"])
        self.assertEqual(previewlib.split_cli(["x.py", "--selftest"]), ["--selftest"])
        self.assertEqual(previewlib.split_cli(["blender", "--background", "--python", "x.py"]), [])
        self.assertEqual(previewlib.safe_name("Day Sky/021 A"), "Day_Sky_021_A")


@unittest.skipUnless(HAVE_IMAGING, "needs numpy and Pillow")
class GroupsAndSheets(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.manifests = self.root / "manifests"
        self.cache = self.root / "cache"
        self.tiles = self.root / "tiles"
        self.out = self.root / "sheets"
        grey = png_bytes(self.root, 120)
        light = png_bytes(self.root, 200)
        surface = make_zip({"Test001_1K-PNG_Color.png": grey, "Test001_1K-PNG_NormalGL.png": light,
                            "Test001_1K-PNG_Roughness.png": light, "Test001.png": grey})
        flat = make_zip(dict(("PNG/grid_%02d.png" % n, png_bytes(self.root, 20 * n)) for n in range(1, 12)))
        sounds = make_zip({"Audio/click_1.ogg": b"x" * 40, "Audio/click_2.ogg": b"y" * 40, "License.txt": b"CC0"})
        entries = [("Test001_1K-PNG", "src/Test001_1K-PNG.zip", surface, True), ("grids", "src/grids.zip", flat, True),
                   ("clicks", "src/clicks.zip", sounds, True),
                   ("ground_diff_1k", "src/ground/ground_diff_1k.png", grey, False),
                   ("ground_arm_1k", "src/ground/ground_arm_1k.png", light, False),
                   ("sky_2k", "src/sky_2k.hdr", b"#?RADIANCE\n" + b"0" * 64, False),
                   ("not_fetched", "src/missing.zip", b"never downloaded", True)]
        items = []
        for item_id, dest, data, unpack in entries:
            items.append(item(item_id, "https://example.org/" + dest, data, dest, unpack=unpack))
            if item_id == "not_fetched":
                continue
            target = self.cache.joinpath(*dest.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if unpack:
                assetlib.safe_unpack(target, self.cache.joinpath(*dest[:-4].split("/")), support.sha256(data))
        write_manifest(self.manifests, "src", items)
        self.loaded, problems = assetlib.load_manifests(self.manifests, assetlib.Policy())
        self.assertEqual(problems, [])

    def tearDown(self):
        self._tmp.cleanup()

    def test_png_writer_round_trip(self):
        rows = numpy.zeros((4, 6, 3))
        rows[1, 2] = (255, 128, 7)
        previewlib.write_png(self.root / "a" / "t.png", rows)
        with Image.open(str(self.root / "a" / "t.png")) as picture:
            self.assertEqual(picture.size, (6, 4))
            self.assertEqual(picture.convert("RGB").getpixel((2, 1)), (255, 128, 7))
            self.assertEqual(picture.convert("RGB").getpixel((0, 0)), (0, 0, 0))

    def test_groups(self):
        groups = dict((g.label, g) for g in previewlib.collect_groups(self.loaded, self.cache))
        self.assertEqual(sorted(groups), ["Test001_1K-PNG", "clicks", "grids", "ground", "sky_2k"])
        self.assertEqual(groups["Test001_1K-PNG"].kind, "surface")
        self.assertEqual(sorted(groups["Test001_1K-PNG"].maps), ["colour", "normal_gl", "roughness"])
        self.assertEqual(groups["ground"].kind, "surface", "single files in one folder are one asset")
        self.assertEqual(sorted(groups["ground"].maps), ["arm", "colour"])
        self.assertEqual(groups["sky_2k"].kind, "sky")
        self.assertEqual(groups["grids"].kind, "flat")
        self.assertEqual(len(groups["grids"].images), 11)
        self.assertEqual(groups["clicks"].kind, "sounds")
        self.assertEqual(len(groups["clicks"].sounds), 2)

    def run_sheets(self, *extra):
        import make_contact_sheets
        self.log = Lines()
        return make_contact_sheets.run(["--manifests", str(self.manifests), "--cache", str(self.cache), "--tiles", str(self.tiles),
                                        "--out", str(self.out)] + list(extra), log=self.log)

    def test_sheet_is_made_within_the_limits_and_is_repeatable(self):
        self.assertEqual(self.run_sheets(), 0, self.log.text)
        sheet = self.out / "src_contact_sheet.jpg"
        first = sheet.read_bytes()
        self.assertLessEqual(len(first), 400 * 1024)
        with Image.open(str(sheet)) as picture:
            self.assertLessEqual(picture.width, 1600)
            self.assertGreater(picture.height, 600)
        self.assertIn("5 asset(s)", self.log.text)
        self.assertEqual(self.run_sheets(), 0, self.log.text)
        self.assertEqual(sheet.read_bytes(), first, "the same input must give the same sheet")

    def test_rendered_tile_is_used_when_there_is_one(self):
        self.assertEqual(self.run_sheets(), 0, self.log.text)
        plain = (self.out / "src_contact_sheet.jpg").read_bytes()
        previewlib.write_png(self.tiles / "src" / "Test001_1K-PNG.png", numpy.full((48, 64, 3), (200, 40, 40)))
        assetlib.write_json(self.tiles / previewlib.TILE_INDEX, {"tiles": [
            {"source": "src", "id": "Test001_1K-PNG", "kind": "surface", "tile": "src/Test001_1K-PNG.png", "lit_by": "sky_2k"}]})
        self.assertEqual(self.run_sheets(), 0, self.log.text)
        self.assertNotEqual((self.out / "src_contact_sheet.jpg").read_bytes(), plain)

    def test_unreadable_picture_is_reported(self):
        (self.cache / "src" / "grids" / "PNG" / "grid_01.png").write_bytes(b"not a picture")
        self.assertEqual(self.run_sheets(), 1)
        self.assertIn("could not read grid_01.png", self.log.text)
        self.assertTrue((self.out / "src_contact_sheet.jpg").is_file(), "the rest of the sheet is still made")

    def test_nothing_cached_means_no_sheet(self):
        import shutil
        shutil.rmtree(str(self.cache))
        self.assertEqual(self.run_sheets(), 1)
        self.assertIn("Nothing to show", self.log.text)
        self.assertEqual(self.run_sheets("--only", "nowhere"), 2)


if __name__ == "__main__":
    unittest.main()
