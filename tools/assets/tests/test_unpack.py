"""Tests for safe unpacking: no archive member may be written outside its folder. Offline."""

from __future__ import annotations

import io
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import support
from support import make_tar, make_zip, make_zip_with_symlink

import assetlib

GOOD = {"Surface_Color.png": b"c" * 300, "maps/Surface_Normal.png": b"n" * 300}


def raw_zip(names):
    """A zip whose member names are written exactly as given (the zipfile module would clean some)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name in names:
            info = zipfile.ZipInfo("placeholder")
            info.filename = name  # set after construction so nothing is normalised
            bundle.writestr(info, b"payload")
    return buffer.getvalue()


class UnpackCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.box = self.root / "box"          # everything the unpacker may touch
        self.box.mkdir()
        self.outside = self.root / "outside"  # must stay empty
        self.outside.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def archive(self, name, data):
        path = self.box / name
        path.write_bytes(data)
        return path

    def assert_refused(self, name, data, expect=None, limits=None):
        archive = self.archive(name, data)
        target = self.box / "unpacked"
        with self.assertRaises(assetlib.UnpackError) as caught:
            assetlib.safe_unpack(archive, target, support.sha256(data), limits)
        if expect:
            self.assertIn(expect, str(caught.exception))
        self.assertFalse(target.exists(), "a refused archive must leave no unpacked folder")
        self.assertEqual(sorted(p.name for p in self.box.iterdir()), [name], "no staging folder may be left behind")
        self.assertEqual(list(self.outside.iterdir()), [])
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["box", "outside"])
        archive.unlink()

    def test_zip_unpacks_and_records_what_it_wrote(self):
        data = make_zip(GOOD)
        archive = self.archive("pack.zip", data)
        files = assetlib.safe_unpack(archive, self.box / "pack", support.sha256(data))
        self.assertEqual(files, [("Surface_Color.png", 300), ("maps/Surface_Normal.png", 300)])
        self.assertEqual((self.box / "pack" / "maps" / "Surface_Normal.png").read_bytes(), b"n" * 300)
        self.assertEqual(assetlib.unpack_state(self.box / "pack", support.sha256(data)), (True, "2 file(s)"))

    def test_tar_variants_unpack(self):
        for mode, name in (("w:gz", "pack.tar.gz"), ("w:bz2", "pack.tar.bz2"), ("w:xz", "pack.tar.xz"), ("w", "pack.tar")):
            data = make_tar(GOOD, mode)
            archive = self.archive(name, data)
            target = self.box / ("out-" + name.replace(".", "-"))
            files = assetlib.safe_unpack(archive, target, support.sha256(data))
            self.assertEqual(len(files), 2, name)
            self.assertEqual((target / "Surface_Color.png").read_bytes(), b"c" * 300)

    def test_zip_member_climbing_out_is_refused(self):
        for bad in ("../outside/evil.txt", "maps/../../outside/evil.txt", "..\\outside\\evil.txt"):
            self.assert_refused("pack.zip", raw_zip(["ok.txt", bad]), "unsafe or unusable name")

    def test_zip_member_with_absolute_path_is_refused(self):
        for bad in ("/tmp/evil.txt", str(self.outside / "evil.txt"), "C:/Windows/evil.txt", "C:\\evil.txt", "~/evil.txt"):
            self.assert_refused("pack.zip", raw_zip(["ok.txt", bad]), "unsafe or unusable name")

    def test_zip_symbolic_link_is_refused(self):
        self.assert_refused("pack.zip", make_zip_with_symlink("link", str(self.outside)), "symbolic link")

    def test_zip_duplicate_names_are_refused(self):
        self.assert_refused("pack.zip", raw_zip(["Readme.txt", "README.TXT"]), "twice")

    def test_zip_names_windows_cannot_store_are_refused(self):
        for bad in ("what?.txt", "nul.txt", "trailing.dot.", "a/ b.txt"):
            self.assert_refused("pack.zip", raw_zip([bad]), "unsafe or unusable name")

    def test_tar_links_and_special_files_are_refused(self):
        self.assert_refused("pack.tar.gz", make_tar(GOOD, links={"link": (tarfile.SYMTYPE, str(self.outside))}), "link or special file")
        self.assert_refused("pack.tar.gz", make_tar(GOOD, links={"hard": (tarfile.LNKTYPE, "Surface_Color.png")}), "link or special file")
        self.assert_refused("pack.tar.gz", make_tar(GOOD, links={"pipe": (tarfile.FIFOTYPE, "")}), "link or special file")

    def test_tar_member_climbing_out_is_refused(self):
        self.assert_refused("pack.tar.gz", make_tar({"../outside/evil.txt": b"x"}), "unsafe or unusable name")
        self.assert_refused("pack.tar.gz", make_tar({"/tmp/evil.txt": b"x"}), "unsafe or unusable name")

    def test_limits_stop_oversized_archives(self):
        big = make_zip({"a.bin": b"\0" * 200000, "b.bin": b"\0" * 200000})
        self.assertLess(len(big), 2000, "the test archive should compress very well")
        self.assert_refused("pack.zip", big, "limit", assetlib.UnpackLimits(max_total_bytes=100000))
        self.assert_refused("pack.zip", big, "limit", assetlib.UnpackLimits(max_files=1))
        self.assert_refused("pack.tar.gz", make_tar({"a.bin": b"\0" * 200000}), "limit",
                            assetlib.UnpackLimits(max_total_bytes=100000))
        self.assert_refused("pack.tar.gz", make_tar({"a.bin": b"1", "b.bin": b"2"}), "entries",
                            assetlib.UnpackLimits(max_files=1))

    def test_not_an_archive_is_refused(self):
        self.assert_refused("pack.zip", b"this is not a zip file", "could not be read")
        self.assert_refused("pack.tar.gz", b"this is not a tar file", "could not be read")
        self.assert_refused("pack.rar", b"whatever", "not an archive this tool can open")

    def test_unpacking_again_replaces_old_contents(self):
        first = make_zip({"old.txt": b"old"})
        second = make_zip({"new.txt": b"new"})
        target = self.box / "pack"
        assetlib.safe_unpack(self.archive("pack.zip", first), target, support.sha256(first))
        (target / "stray.txt").write_bytes(b"left by hand")
        assetlib.safe_unpack(self.archive("pack.zip", second), target, support.sha256(second))
        self.assertEqual(sorted(p.name for p in target.iterdir()), [assetlib.UNPACK_MARKER, "new.txt"])

    def test_state_notices_tampering(self):
        data = make_zip(GOOD)
        target = self.box / "pack"
        digest = support.sha256(data)
        self.assertEqual(assetlib.unpack_state(target, digest), (False, "not unpacked yet"))
        assetlib.safe_unpack(self.archive("pack.zip", data), target, digest)
        self.assertEqual(assetlib.unpack_state(target, "f" * 64), (False, "unpacked from a different archive"))
        (target / "Surface_Color.png").write_bytes(b"short")
        self.assertEqual(assetlib.unpack_state(target, digest), (False, "unpacked file Surface_Color.png has changed size"))
        (target / "Surface_Color.png").unlink()
        self.assertEqual(assetlib.unpack_state(target, digest), (False, "unpacked file Surface_Color.png is missing"))
        (target / assetlib.UNPACK_MARKER).unlink()
        self.assertEqual(assetlib.unpack_state(target, digest), (False, "unpacked folder has no record file"))

    @unittest.skipUnless(hasattr(os, "symlink"), "needs symbolic links")
    def test_link_planted_in_the_cache_cannot_redirect_a_write(self):
        try:
            os.symlink(str(self.outside), str(self.box / "src"))
        except OSError:
            self.skipTest("this account may not create symbolic links")
        with self.assertRaises(ValueError):
            assetlib.inside(self.box, assetlib.normalise_dest("src/a.zip"))
        self.assertEqual(list(self.outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
