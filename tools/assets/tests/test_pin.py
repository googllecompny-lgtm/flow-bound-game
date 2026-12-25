"""Tests for pin_candidates.py against a throwaway web server on this machine. Offline."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import support
from support import EVIDENCE, Lines, LocalServer, Route, Sleeps, make_zip, write_policy

import assetlib
import fetch_assets
import make_ledger
import pin_candidates

ZIP = make_zip({"Surface_Color.png": b"colour" * 100, "Surface_Roughness.png": b"rough" * 100})
TEXT = b"a single file\n" * 40


def candidate(cid, dest, url=None, unpack=False, evidence=EVIDENCE, **extra):
    entry = {"id": cid, "title": "Candidate %s" % cid, "author": "Test Author", "page": "https://example.org/page/%s" % cid,
             "licence": "CC0-1.0", "restrictions": "none", "dest": dest, "unpack": unpack, "why": "A test reason."}
    if url is not None:
        entry["url"] = url
    if evidence is not None:
        entry["licence_evidence"] = evidence
    entry.update(extra)
    return entry


class PinCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.candidates = self.root / "candidates"
        self.candidates.mkdir()
        self.manifests = self.root / "manifests"
        self.cache = self.root / "cache"
        self.ledger = self.root / "ledger"
        self.policy_file = write_policy(self.root)
        self.server = LocalServer()
        self.out = Lines()
        self.sleeps = Sleeps()

    def tearDown(self):
        self.server.close()
        self._tmp.cleanup()

    def write_candidates(self, stem, entries, source="src.example"):
        (self.candidates / (stem + ".json")).write_text(
            json.dumps({"source": source, "candidates": entries}), encoding="utf-8")

    def common(self):
        return ["--candidates", str(self.candidates), "--manifests", str(self.manifests), "--cache", str(self.cache),
                "--ledger", str(self.ledger), "--policy", str(self.policy_file)]

    def run_tool(self, *extra):
        self.out = Lines()
        return pin_candidates.run(self.common() + ["--date", "2026-12-25"] + list(extra), log=self.out, sleep=self.sleeps)

    def manifest(self, stem="src"):
        return json.loads((self.manifests / (stem + ".json")).read_text(encoding="utf-8"))

    def two_candidates(self):
        self.server.routes["/files/a.txt"] = Route(TEXT)
        self.server.routes["/files/b.zip"] = Route(ZIP)
        self.write_candidates("src", [
            candidate("a", "src/a.txt", self.server.url("/files/a.txt")),
            candidate("b", "src/b.zip", self.server.url("/files/b.zip"), unpack=True, used_for="arena floor"),
        ])

    def test_pins_into_manifest_ledger_and_cache(self):
        self.two_candidates()
        self.assertEqual(self.run_tool("--source", "src"), 0, self.out.text)
        items = self.manifest()["items"]
        self.assertEqual([entry["id"] for entry in items], ["a", "b"])
        self.assertEqual(items[0]["bytes"], len(TEXT))
        self.assertEqual(items[0]["sha256"], support.sha256(TEXT))
        self.assertEqual(items[1]["sha256"], support.sha256(ZIP))
        self.assertEqual(items[0]["retrieved"], "2026-12-25")
        self.assertEqual(list(items[0]), list(assetlib.ITEM_REQUIRED), "keys in the agreed order, nothing extra")
        self.assertEqual((self.cache / "src" / "b" / "Surface_Color.png").read_bytes(), b"colour" * 100)
        rows, problems = assetlib.read_ledger_csv(self.ledger / "src.csv")
        self.assertEqual(problems, [])
        self.assertEqual([row["used_for"] for row in rows], [pin_candidates.DEFAULT_USED_FOR, "arena floor"])
        self.assertEqual(self.sleeps.calls, [1.0])

        # What was pinned is exactly what the other tools accept.
        shared = ["--manifests", str(self.manifests), "--policy", str(self.policy_file)]
        self.assertEqual(fetch_assets.run(shared + ["--cache", str(self.cache), "--verify"], log=Lines()), 0)
        out = Lines()
        self.assertEqual(make_ledger.run(shared + ["--ledger", str(self.ledger), "--out", str(self.root / "ledger.md"),
                                                   "--strict"], log=out), 0, out.text)

    def test_second_run_asks_for_nothing(self):
        self.two_candidates()
        self.assertEqual(self.run_tool("--source", "src"), 0, self.out.text)
        asked = len(self.server.requests)
        self.assertEqual(self.run_tool("--source", "src"), 0, self.out.text)
        self.assertEqual(len(self.server.requests), asked)
        self.assertIn("already pinned", self.out.text)
        self.assertEqual(len(self.manifest()["items"]), 2)

    def test_only_candidates_are_ever_requested(self):
        self.two_candidates()
        self.server.routes["/files/other.zip"] = Route(b"not a candidate")
        self.assertEqual(self.run_tool("--source", "src", "--id", "a"), 0, self.out.text)
        self.assertEqual(self.server.paths(), ["/files/a.txt"])
        self.assertEqual([entry["id"] for entry in self.manifest()["items"]], ["a"])

    def test_list_and_dry_run_change_nothing(self):
        self.two_candidates()
        self.assertEqual(self.run_tool("--list"), 0, self.out.text)
        self.assertIn("ready to pin", self.out.text)
        self.assertEqual(self.run_tool("--source", "src", "--dry-run"), 0, self.out.text)
        self.assertIn("would pin", self.out.text)
        self.assertEqual(self.server.requests, [])
        self.assertFalse(self.manifests.exists())
        self.assertFalse(self.cache.exists())

    def test_no_evidence_no_pin(self):
        self.server.routes["/files/a.txt"] = Route(TEXT)
        self.write_candidates("src", [candidate("a", "src/a.txt", self.server.url("/files/a.txt"), evidence=None)])
        self.assertEqual(self.run_tool("--source", "src"), 1)
        self.assertIn("no licence evidence", self.out.text)
        self.assertEqual(self.server.requests, [])
        self.assertEqual(self.run_tool("--source", "src", "--evidence",
                                       "Read on 2026-12-25 on the page: 'Licence: Creative Commons CC0.'"), 0, self.out.text)
        self.assertIn("Creative Commons CC0", self.manifest()["items"][0]["licence_evidence"])

    def test_failed_download_pins_nothing(self):
        self.server.routes["/files/b.zip"] = Route(ZIP)
        self.write_candidates("src", [
            candidate("a", "src/a.txt", self.server.url("/files/gone.txt")),
            candidate("b", "src/b.zip", self.server.url("/files/b.zip"), unpack=True),
        ])
        self.assertEqual(self.run_tool("--source", "src"), 1)
        self.assertIn("NOT PINNED src/a", self.out.text)
        self.assertEqual([entry["id"] for entry in self.manifest()["items"]], ["b"], "one failure does not stop the next")

    def test_archive_that_cannot_be_unpacked_safely_is_not_pinned(self):
        bad = make_zip({"../outside.txt": b"escape"})
        self.server.routes["/files/bad.zip"] = Route(bad)
        self.write_candidates("src", [candidate("bad", "src/bad.zip", self.server.url("/files/bad.zip"), unpack=True)])
        self.assertEqual(self.run_tool("--source", "src"), 1)
        self.assertIn("cannot be unpacked safely", self.out.text)
        self.assertFalse((self.manifests / "src.json").exists())
        self.assertFalse((self.root / "outside.txt").exists())

    def test_host_that_wants_a_named_client(self):
        self.policy_file = write_policy(self.root, hosts={"127.0.0.1": {"mode": "identify", "reason": "its terms say so"}})
        self.two_candidates()
        self.assertEqual(self.run_tool("--list"), 0)
        self.assertIn("needs the project's User-Agent", self.out.text)
        self.assertEqual(self.run_tool("--source", "src"), 1)
        self.assertIn("generic name", self.out.text)
        self.assertEqual(self.server.requests, [])
        self.assertEqual(self.run_tool("--source", "src", "--user-agent", "OurGame-assets/0.1 (game art pipeline)"), 0,
                         self.out.text)
        self.assertEqual(set(agent for _, agent in self.server.requests), {"OurGame-assets/0.1 (game art pipeline)"})

    def test_by_hand_candidate_is_pinned_from_a_file_and_never_requested(self):
        self.write_candidates("hand", [candidate("pack", "hand/pack.zip", unpack=True, evidence=None, manual=True)])
        self.assertEqual(self.run_tool("--source", "hand"), 1)
        self.assertIn("downloaded by hand", self.out.text)
        self.assertFalse((self.manifests / "hand.json").exists())

        downloaded = self.root / "Downloads" / "some name (1).zip"
        downloaded.parent.mkdir()
        downloaded.write_bytes(ZIP)
        self.assertEqual(self.run_tool("--source", "hand", "--id", "pack", "--file", str(downloaded)), 1)
        self.assertIn("no licence evidence", self.out.text)
        self.assertEqual(self.run_tool("--source", "hand", "--id", "pack", "--file", str(downloaded), "--evidence",
                                       "Read on 2026-12-25 in License.txt inside the archive: 'License: Creative Commons Zero, CC0'"),
                         0, self.out.text)
        entry = self.manifest("hand")["items"][0]
        self.assertTrue(entry["manual"])
        self.assertEqual(entry["sha256"], support.sha256(ZIP))
        self.assertEqual(entry["url"], "https://example.org/page/pack", "with no direct link, the page is recorded")
        self.assertEqual((self.cache / "hand" / "pack.zip").read_bytes(), ZIP)
        self.assertTrue((self.cache / "hand" / "pack" / "Surface_Color.png").is_file())
        self.assertEqual(self.server.requests, [])
        # fetch_assets accepts the result and still contacts nobody.
        out = Lines()
        self.assertEqual(fetch_assets.run(["--manifests", str(self.manifests), "--cache", str(self.cache),
                                           "--policy", str(self.policy_file)], log=out), 0, out.text)

    def test_broken_candidates_file_is_reported(self):
        self.write_candidates("src", [{"id": "a", "title": "No other keys"}])
        self.assertEqual(self.run_tool("--source", "src"), 1)
        self.assertIn("is missing", self.out.text)
        self.write_candidates("src", [candidate("a", "../escape.txt", "https://example.org/a.txt")])
        self.assertEqual(self.run_tool("--source", "src"), 1)
        self.assertIn("'..'", self.out.text)

    def test_usage_mistakes(self):
        self.two_candidates()
        self.assertEqual(self.run_tool(), 2)
        self.assertEqual(self.run_tool("--source", "nowhere"), 2)
        self.assertEqual(self.run_tool("--source", "src", "--id", "zzz"), 2)
        self.assertEqual(self.run_tool("--source", "src", "--file", "x.zip"), 2)
        self.assertEqual(self.run_tool("--source", "src", "--date", "yesterday"), 2)


class RepositoryCandidates(unittest.TestCase):
    def test_the_repository_candidates_files_are_valid(self):
        policy = assetlib.Policy.load()
        files = sorted(assetlib.CANDIDATE_DIR.glob("*.json"))
        self.assertTrue(files, "the shortlist lives in tools/assets/candidates/")
        for path in files:
            data, errors = pin_candidates.load_candidates(path, policy)
            self.assertEqual(errors, [], path.name)
            for entry in data["candidates"]:
                self.assertEqual(entry["licence"], "CC0-1.0")
                self.assertTrue(entry["dest"].startswith(assetlib.CACHE_PREFIX + path.stem + "/"), entry["dest"])


if __name__ == "__main__":
    unittest.main()
