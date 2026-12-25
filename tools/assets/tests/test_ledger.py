"""Tests for make_ledger.py: the ledger document and its cross-check against the manifests. Offline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import support
from support import Lines, item, write_manifest, write_policy

import assetlib
import make_ledger

DATA_A = b"first third-party file" * 20
DATA_B = b"second third-party file" * 20


class LedgerCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.manifests = self.root / "manifests"
        self.ledger = self.root / "ledger"
        self.doc = self.root / "out" / "asset-licence-ledger.md"
        self.policy_file = write_policy(self.root)
        self.out = Lines()
        self.items = [
            item("a", "https://example.org/files/a.zip", DATA_A, "src/a.zip"),
            item("b", "https://example.org/files/b.zip", DATA_B, "src/b.zip"),
        ]
        write_manifest(self.manifests, "src", self.items)

    def tearDown(self):
        self._tmp.cleanup()

    def rows(self, items=None, **changes):
        rows = [assetlib.ledger_row_for(entry, "grey-box arena floor") for entry in (self.items if items is None else items)]
        for row in rows:
            row.update(changes)
        return rows

    def run_tool(self, *extra):
        self.out = Lines()
        arguments = ["--ledger", str(self.ledger), "--manifests", str(self.manifests), "--out", str(self.doc),
                     "--policy", str(self.policy_file)] + list(extra)
        return make_ledger.run(arguments, log=self.out)

    def test_writes_the_document_and_is_repeatable(self):
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows())
        self.assertEqual(self.run_tool(), 0, self.out.text)
        first = self.doc.read_text(encoding="utf-8")
        self.assertIn("Test item a", first)
        self.assertIn(support.sha256(DATA_B), first)
        self.assertIn("grey-box arena floor", first)
        self.assertIn("| **All sources** | **2** |", first)
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.doc.read_text(encoding="utf-8"), first, "the same input must give the same file")
        self.assertEqual(self.run_tool("--check"), 0, self.out.text)

    def test_check_notices_a_stale_document(self):
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows())
        self.assertEqual(self.run_tool("--check"), 1, "no document yet")
        self.assertFalse(self.doc.exists(), "--check must not write")
        self.assertEqual(self.run_tool(), 0, self.out.text)
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows(used_for="arena wall"))
        self.assertEqual(self.run_tool("--check"), 1)
        self.assertIn("out of date", self.out.text)

    def test_manifest_item_without_a_row_fails_and_writes_nothing(self):
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows(items=self.items[:1]))
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("manifest item 'b' has no ledger row", self.out.text)
        self.assertFalse(self.doc.exists())

    def test_row_without_a_manifest_item_fails_and_writes_nothing(self):
        extra = item("c", "https://example.org/files/c.zip", b"not in any manifest", "src/c.zip")
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows(items=self.items + [extra]))
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("has no manifest item", self.out.text)
        self.assertFalse(self.doc.exists())

    def test_missing_ledger_file_for_a_manifest_fails(self):
        self.ledger.mkdir()
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("has no ledger row", self.out.text)

    def test_missing_ledger_folder_fails(self):
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("ledger folder does not exist", self.out.text)

    def test_wrong_columns_fail(self):
        self.ledger.mkdir()
        (self.ledger / "src.csv").write_text("item,source_page,licence\nx,y,z\n", encoding="utf-8")
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("first line must be exactly", self.out.text)

    def test_empty_cells_bad_dates_and_bad_answers_fail(self):
        rows = self.rows()
        rows[0]["used_for"] = ""
        rows[0]["date_retrieved"] = "25 December 2026"
        rows[1]["in_repository"] = "maybe"
        assetlib.write_ledger_csv(self.ledger / "src.csv", rows)
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("the used_for cell is empty", self.out.text)
        self.assertIn("YYYY-MM-DD", self.out.text)
        self.assertIn("in_repository must start with", self.out.text)

    def test_same_file_listed_twice_fails(self):
        rows = self.rows()
        assetlib.write_ledger_csv(self.ledger / "src.csv", rows + [dict(rows[0])])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("listed more than once", self.out.text)

    def test_differences_are_warnings_unless_strict(self):
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows(author="Somebody Else"))
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertIn("author differs from the manifest", self.out.text)
        self.assertEqual(self.run_tool("--strict"), 1)

    def test_committed_third_party_file_is_flagged(self):
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows(in_repository="yes"))
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertIn("not meant to be committed", self.out.text)

    def test_empty_sources_are_listed_with_their_note(self):
        write_manifest(self.manifests, "src", [])
        write_manifest(self.manifests, "later", [], notes="Nothing pinned yet: a person downloads these by hand.")
        assetlib.write_ledger_csv(self.ledger / "src.csv", [])
        assetlib.write_ledger_csv(self.ledger / "later.csv", [])
        self.assertEqual(self.run_tool(), 0, self.out.text)
        text = self.doc.read_text(encoding="utf-8")
        self.assertIn("No items yet.", text)
        self.assertIn("a person downloads these by hand", text)
        self.assertIn("| **All sources** | **0** |", text)

    def test_cells_cannot_break_the_table(self):
        rows = self.rows(restrictions="none | really\nnone")
        assetlib.write_ledger_csv(self.ledger / "src.csv", rows)
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertIn("none \\| really none", self.doc.read_text(encoding="utf-8"))

    def test_invalid_manifest_stops_the_ledger(self):
        broken = dict(self.items[0])
        broken["licence"] = "CC-BY-4.0"
        write_manifest(self.manifests, "src", [broken])
        assetlib.write_ledger_csv(self.ledger / "src.csv", self.rows(items=[broken]))
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("not on the allowed list", self.out.text)
        self.assertFalse(self.doc.exists())


class RepositoryLedger(unittest.TestCase):
    def test_the_repository_ledger_is_up_to_date(self):
        out = Lines()
        self.assertEqual(make_ledger.run(["--check"], log=out), 0, out.text)


if __name__ == "__main__":
    unittest.main()
