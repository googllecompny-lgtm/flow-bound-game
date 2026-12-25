"""Tests for the manifest rules (assetlib) and the validate_manifests.py command. Offline."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import support
from support import Lines, item, write_manifest, write_policy

import assetlib
import validate_manifests

DATA = b"hello, this is a test file\n"


def errors_of(problems):
    return [p.message for p in problems if p.level == "error"]


def warnings_of(problems):
    return [p.message for p in problems if p.level == "warning"]


class ManifestRules(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.manifests = self.root / "manifests"
        self.policy = assetlib.Policy()

    def tearDown(self):
        self._tmp.cleanup()

    def load(self):
        return assetlib.load_manifests(self.manifests, self.policy)

    def good(self, **change):
        entry = item("a", "https://example.org/a.zip", DATA, "src/a.zip", unpack=True)
        entry.update(change)
        return entry

    def test_valid_manifest_passes(self):
        write_manifest(self.manifests, "src", [self.good()])
        manifests, problems = self.load()
        self.assertEqual(problems, [])
        self.assertEqual(len(manifests), 1)
        only = manifests[0].items[0]
        self.assertEqual(str(only.dest), "src/a.zip")
        self.assertEqual(str(only.unpack_dir), "src/a")
        self.assertFalse(only.manual)

    def test_empty_item_list_is_valid(self):
        write_manifest(self.manifests, "src", [], notes="nothing chosen yet")
        manifests, problems = self.load()
        self.assertEqual(problems, [])
        self.assertEqual(manifests[0].items, [])
        self.assertEqual(manifests[0].notes, "nothing chosen yet")

    def test_dest_may_carry_the_cache_prefix(self):
        write_manifest(self.manifests, "src", [self.good(dest="Art/ThirdParty/_cache/src/a.zip")])
        manifests, problems = self.load()
        self.assertEqual(problems, [])
        self.assertEqual(str(manifests[0].items[0].dest), "src/a.zip")

    def test_every_required_key_is_required(self):
        for key in assetlib.ITEM_REQUIRED:
            entry = self.good()
            del entry[key]
            write_manifest(self.manifests, "src", [entry])
            manifests, problems = self.load()
            self.assertEqual(manifests, [], key)
            self.assertTrue(any(key in message for message in errors_of(problems)), key)

    def test_top_level_keys_are_required(self):
        self.manifests.mkdir(parents=True)
        (self.manifests / "src.json").write_text(json.dumps({"items": []}), encoding="utf-8")
        _, problems = self.load()
        self.assertTrue(any("source" in message for message in errors_of(problems)))
        (self.manifests / "src.json").write_text(json.dumps({"source": "x"}), encoding="utf-8")
        _, problems = self.load()
        self.assertTrue(any("items" in message for message in errors_of(problems)))

    def test_bad_values_are_errors(self):
        cases = {
            "sha256 too short": {"sha256": "abc"},
            "sha256 not hex": {"sha256": "z" * 64},
            "plain http": {"url": "http://example.org/a.zip"},
            "ftp": {"url": "ftp://example.org/a.zip"},
            "no host": {"url": "https:///a.zip"},
            "credentials in url": {"url": "https://user:secret@example.org/a.zip"},
            "space in url": {"url": "https://example.org/a b.zip"},
            "page not https": {"page": "example.org/page"},
            "bytes zero": {"bytes": 0},
            "bytes negative": {"bytes": -5},
            "bytes as text": {"bytes": "27"},
            "bytes as true": {"bytes": True},
            "licence not allowed": {"licence": "CC-BY-4.0"},
            "evidence too short": {"licence_evidence": "CC0"},
            "unpack as text": {"unpack": "yes"},
            "manual as text": {"manual": "yes"},
            "bad date": {"retrieved": "25/12/2026"},
            "impossible date": {"retrieved": "2026-02-30"},
            "empty id": {"id": ""},
            "empty author": {"author": "  "},
            "dest climbs out": {"dest": "src/../../outside.zip"},
            "dest starts with dots": {"dest": "../outside.zip"},
            "dest absolute": {"dest": "/tmp/outside.zip"},
            "dest home": {"dest": "~/outside.zip"},
            "dest backslash": {"dest": "src\\a.zip"},
            "dest drive": {"dest": "C:/src/a.zip"},
            "dest no folder": {"dest": "a.zip"},
            "dest empty": {"dest": ""},
            "dest part suffix": {"dest": "src/a.zip.part"},
            "dest reserved name": {"dest": "src/nul.zip"},
            "dest bad character": {"dest": "src/a*.zip"},
            "dest control character": {"dest": "src/a\n.zip"},
            "unpack but not an archive": {"dest": "src/a.png"},
        }
        for name, change in cases.items():
            write_manifest(self.manifests, "src", [self.good(**change)])
            manifests, problems = self.load()
            self.assertTrue(errors_of(problems), "%s was accepted" % name)
            self.assertEqual(manifests, [], name)

    def test_unknown_keys_and_upper_case_hash_are_only_warnings(self):
        entry = self.good(colour="grey")
        entry["sha256"] = entry["sha256"].upper()
        write_manifest(self.manifests, "src", [entry], extra_top="x")
        manifests, problems = self.load()
        self.assertEqual(errors_of(problems), [])
        self.assertEqual(len(manifests), 1)
        self.assertEqual(manifests[0].items[0].sha256, support.sha256(DATA))
        text = " ".join(warnings_of(problems))
        self.assertIn("colour", text)
        self.assertIn("extra_top", text)
        self.assertIn("upper case", text)

    def test_folder_other_than_manifest_name_is_a_warning(self):
        write_manifest(self.manifests, "src", [self.good(dest="elsewhere/a.zip")])
        manifests, problems = self.load()
        self.assertEqual(errors_of(problems), [])
        self.assertTrue(any("convention" in message for message in warnings_of(problems)))

    def test_duplicate_id_is_an_error(self):
        write_manifest(self.manifests, "src", [self.good(), self.good(dest="src/b.zip")])
        manifests, problems = self.load()
        self.assertTrue(any("already used" in message for message in errors_of(problems)))

    def test_two_items_cannot_share_a_destination(self):
        write_manifest(self.manifests, "one", [item("a", "https://example.org/a.zip", DATA, "shared/a.zip")])
        write_manifest(self.manifests, "two", [item("b", "https://example.org/b.zip", DATA + b"x", "shared/A.zip")])
        _, problems = self.load()
        self.assertTrue(any("already used by one/a" in message for message in errors_of(problems)))

    def test_destination_inside_another_items_unpack_folder_is_an_error(self):
        write_manifest(self.manifests, "src", [
            item("a", "https://example.org/a.zip", DATA, "src/a.zip", unpack=True),
            item("b", "https://example.org/b.png", DATA + b"x", "src/a/b.png"),
        ])
        _, problems = self.load()
        self.assertTrue(any("inside a path used by src/a" in message for message in errors_of(problems)))

    def test_same_file_twice_is_a_warning(self):
        write_manifest(self.manifests, "src", [
            item("a", "https://example.org/a.zip", DATA, "src/a.zip"),
            item("b", "https://example.org/b.zip", DATA, "src/b.zip"),
        ])
        _, problems = self.load()
        self.assertEqual(errors_of(problems), [])
        self.assertTrue(any("same file" in message for message in warnings_of(problems)))

    def test_broken_json_is_reported_not_raised(self):
        self.manifests.mkdir(parents=True)
        (self.manifests / "src.json").write_text("{ not json", encoding="utf-8")
        manifests, problems = self.load()
        self.assertEqual(manifests, [])
        self.assertTrue(any("JSON" in message for message in errors_of(problems)))

    def test_missing_folder_is_an_error(self):
        _, problems = self.load()
        self.assertTrue(errors_of(problems))

    def test_by_hand_host_needs_the_manual_flag(self):
        self.policy = assetlib.Policy(hosts={"byhand.example": {"mode": "manual", "reason": "robots.txt"}})
        entry = item("a", "https://www.byhand.example/a.zip", DATA, "src/a.zip")
        write_manifest(self.manifests, "src", [entry])
        _, problems = self.load()
        self.assertTrue(any("download-by-hand" in message for message in errors_of(problems)))
        entry["manual"] = True
        write_manifest(self.manifests, "src", [entry])
        manifests, problems = self.load()
        self.assertEqual(errors_of(problems), [])
        self.assertTrue(manifests[0].items[0].manual)

    def test_allowed_licences_come_from_the_policy(self):
        self.policy = assetlib.Policy(allowed_licences=["CC0-1.0", "Paid-Store-Licence"])
        write_manifest(self.manifests, "src", [self.good(licence="Paid-Store-Licence")])
        _, problems = self.load()
        self.assertEqual(errors_of(problems), [])


class PolicyRules(unittest.TestCase):
    def test_rule_covers_subdomains_and_longest_match_wins(self):
        policy = assetlib.Policy(hosts={
            "example.org": {"mode": "identify", "reason": "terms"},
            "files.example.org": {"mode": "manual", "reason": "robots"},
        })
        self.assertEqual(policy.rule_for("example.org")[0], "identify")
        self.assertEqual(policy.rule_for("API.Example.org")[0], "identify")
        self.assertEqual(policy.rule_for("cdn.files.example.org")[0], "manual")
        self.assertEqual(policy.rule_for("notexample.org")[0], "auto")
        self.assertEqual(policy.rule_for(None)[0], "auto")

    def test_unknown_mode_is_refused(self):
        with self.assertRaises(ValueError):
            assetlib.Policy(hosts={"example.org": {"mode": "sometimes"}})

    def test_generic_names(self):
        for name in ("asset-fetch/0.1", "curl/8.5.0", "Mozilla/5.0 (X11; Linux)", "python-requests/2.32",
                     "Python-urllib/3.13", "MyApp/1.0 (https://example.com/my-app; archviz scene builder)", "node"):
            self.assertTrue(assetlib.user_agent_is_generic(name), name)
        for name in ("OurGame-assets/0.1 (https://example.org/ourgame; game art pipeline)", "ArenaTools/2"):
            self.assertFalse(assetlib.user_agent_is_generic(name), name)

    def test_download_rules(self):
        policy = assetlib.Policy(hosts={
            "byhand.example": {"mode": "manual", "reason": "robots.txt says no"},
            "named.example": {"mode": "identify", "reason": "API terms"},
        })
        assetlib.check_download_allowed("https://open.example/a.zip", policy, "asset-fetch/0.1")
        assetlib.check_download_allowed("https://dl.named.example/a.zip", policy, "OurGame-assets/0.1")
        with self.assertRaises(assetlib.PolicyError) as caught:
            assetlib.check_download_allowed("https://dl.named.example/a.zip", policy, "asset-fetch/0.1")
        self.assertIn("generic", str(caught.exception))
        with self.assertRaises(assetlib.PolicyError) as caught:
            assetlib.check_download_allowed("https://byhand.example/a.zip", policy, "OurGame-assets/0.1")
        self.assertIn("robots.txt says no", str(caught.exception))
        with self.assertRaises(assetlib.PolicyError):
            assetlib.check_download_allowed("http://open.example/a.zip", policy, "asset-fetch/0.1")

    def test_user_agent_sources_in_order(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "fetch_config.json"
            self.assertEqual(assetlib.resolve_user_agent(None, config, {}), assetlib.DEFAULT_USER_AGENT)
            config.write_text(json.dumps({"user_agent": "FromFile/1"}), encoding="utf-8")
            self.assertEqual(assetlib.resolve_user_agent(None, config, {}), "FromFile/1")
            self.assertEqual(assetlib.resolve_user_agent(None, config, {"ASSET_FETCH_USER_AGENT": "FromEnv/1"}), "FromEnv/1")
            self.assertEqual(assetlib.resolve_user_agent("FromFlag/1", config, {"ASSET_FETCH_USER_AGENT": "FromEnv/1"}),
                             "FromFlag/1")
            with self.assertRaises(ValueError):
                assetlib.resolve_user_agent("two\nlines", config, {})

    def test_repository_policy_file_loads(self):
        policy = assetlib.Policy.load()
        self.assertEqual(policy.rule_for("kenney.nl")[0], "manual")
        self.assertEqual(policy.rule_for("www.kenney.nl")[0], "manual")
        self.assertEqual(policy.rule_for("api.polyhaven.com")[0], "identify")
        self.assertEqual(policy.rule_for("dl.polyhaven.org")[0], "identify")
        self.assertEqual(policy.rule_for("ambientcg.com")[0], "auto")
        self.assertEqual(policy.allowed_licences, ("CC0-1.0",))


class ValidateCommand(unittest.TestCase):
    def test_exit_codes_and_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            policy = write_policy(root)
            write_manifest(root / "m", "src", [item("a", "https://example.org/a.zip", DATA, "src/a.zip")])
            out = Lines()
            self.assertEqual(validate_manifests.run(["--manifests", str(root / "m"), "--policy", str(policy)], out), 0)
            self.assertIn("1 manifest(s) valid, 0 error(s), 0 warning(s)", out.text)
            write_manifest(root / "m", "bad", [item("a", "https://example.org/a.zip", DATA, "../a.zip")])
            out = Lines()
            self.assertEqual(validate_manifests.run(["--manifests", str(root / "m"), "--policy", str(policy)], out), 1)
            self.assertIn("ERROR: bad.json item 1 (a)", out.text)


if __name__ == "__main__":
    unittest.main()
