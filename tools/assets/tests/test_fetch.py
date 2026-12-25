"""Tests for fetch_assets.py against a throwaway web server on this machine. Offline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import support
from support import Lines, LocalServer, Route, Sleeps, item, make_zip, write_manifest, write_policy

import assetlib
import fetch_assets

TEXT = b"plain file contents\n" * 50
ZIP = make_zip({"Surface_Color.png": b"colour" * 100, "maps/Surface_Normal.png": b"normal" * 100})


class FetchCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.manifests = self.root / "manifests"
        self.cache = self.root / "cache"
        self.policy_file = write_policy(self.root)
        self.server = LocalServer()
        self.out = Lines()
        self.sleeps = Sleeps()

    def tearDown(self):
        self.server.close()
        self._tmp.cleanup()

    def run_tool(self, *extra):
        self.out = Lines()
        arguments = ["--manifests", str(self.manifests), "--cache", str(self.cache),
                     "--policy", str(self.policy_file)] + list(extra)
        return fetch_assets.run(arguments, log=self.out, sleep=self.sleeps)

    def two_items(self):
        self.server.routes["/files/a.txt"] = Route(TEXT)
        self.server.routes["/files/b.zip"] = Route(ZIP)
        write_manifest(self.manifests, "src", [
            item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt"),
            item("b", self.server.url("/files/b.zip"), ZIP, "src/b.zip", unpack=True),
        ])

    def test_downloads_verifies_unpacks_and_second_run_is_quiet(self):
        self.two_items()
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), TEXT)
        self.assertEqual((self.cache / "src" / "b.zip").read_bytes(), ZIP)
        self.assertEqual((self.cache / "src" / "b" / "Surface_Color.png").read_bytes(), b"colour" * 100)
        self.assertEqual((self.cache / "src" / "b" / "maps" / "Surface_Normal.png").read_bytes(), b"normal" * 100)
        self.assertTrue((self.cache / "src" / "b" / assetlib.UNPACK_MARKER).is_file())
        self.assertEqual(sorted(self.server.paths()), ["/files/a.txt", "/files/b.zip"])
        self.assertEqual(self.sleeps.calls, [1.0])  # one polite pause between the two downloads
        self.assertIn("2 of 2 item(s) in place", self.out.text)
        self.assertEqual(list(self.cache.rglob("*" + assetlib.PART_SUFFIX)), [])

        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(len(self.server.requests), 2, "the second run must not contact the server")
        self.assertEqual(self.run_tool("--verify"), 0, self.out.text)
        self.assertEqual(len(self.server.requests), 2)

    def test_sends_its_user_agent_and_only_asks_for_listed_files(self):
        self.two_items()
        self.server.routes["/files/not-listed.zip"] = Route(b"never asked for")
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(set(agent for _, agent in self.server.requests), {assetlib.DEFAULT_USER_AGENT})
        self.assertNotIn("/files/not-listed.zip", self.server.paths())
        self.assertEqual(self.server.routes["/files/not-listed.zip"].hits, 0)

    def test_custom_user_agent(self):
        self.two_items()
        self.assertEqual(self.run_tool("--user-agent", "OurGame-assets/0.1 (game art pipeline)"), 0, self.out.text)
        self.assertEqual(set(agent for _, agent in self.server.requests), {"OurGame-assets/0.1 (game art pipeline)"})

    def test_one_download_at_a_time(self):
        entries = []
        for index in range(4):
            data = ("file %d " % index).encode() * 2000
            self.server.routes["/f%d.bin" % index] = Route(data, delay=0.05)
            entries.append(item("f%d" % index, self.server.url("/f%d.bin" % index), data, "src/f%d.bin" % index))
        write_manifest(self.manifests, "src", entries)
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.server.max_active, 1)
        self.assertEqual(self.server.paths(), ["/f0.bin", "/f1.bin", "/f2.bin", "/f3.bin"])

    def test_wrong_contents_are_not_kept(self):
        self.server.routes["/files/a.txt"] = Route(b"X" * len(TEXT))  # right size, wrong bytes
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("sha256 is", self.out.text)
        self.assertFalse((self.cache / "src" / "a.txt").exists())
        self.assertEqual(list(self.cache.rglob("*")), [self.cache / "src"])
        self.assertEqual(self.server.routes["/files/a.txt"].hits, 1, "a changed file is not a reason to retry")

    def test_wrong_declared_size_fails_before_reading(self):
        self.server.routes["/files/a.txt"] = Route(TEXT + b"extra")
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("the file upstream has changed", self.out.text)
        self.assertFalse((self.cache / "src" / "a.txt").exists())

    def test_too_much_data_without_a_declared_size_is_refused(self):
        self.server.routes["/files/a.txt"] = Route(TEXT + b"extra", send_length=False)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("more than the", self.out.text)
        self.assertFalse((self.cache / "src" / "a.txt").exists())

    def test_no_declared_size_still_works(self):
        self.server.routes["/files/a.txt"] = Route(TEXT, send_length=False)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), TEXT)

    def test_not_found_is_not_retried(self):
        write_manifest(self.manifests, "src", [item("a", self.server.url("/missing.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("404", self.out.text)
        self.assertEqual(self.server.paths(), ["/missing.txt"])
        self.assertEqual(self.sleeps.calls, [])

    def test_busy_server_is_retried_with_growing_pauses(self):
        self.server.routes["/files/a.txt"] = Route(TEXT, fail_first=2, fail_status=503)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.server.routes["/files/a.txt"].hits, 3)
        self.assertEqual(self.sleeps.calls, [2.0, 4.0])
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), TEXT)

    def test_retry_after_header_is_respected(self):
        self.server.routes["/files/a.txt"] = Route(TEXT, fail_first=1, fail_status=429, retry_after="7")
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.sleeps.calls, [7.0])

    def test_cut_off_transfer_is_retried(self):
        self.server.routes["/files/a.txt"] = Route(TEXT, truncate_first=1)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.server.routes["/files/a.txt"].hits, 2)
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), TEXT)

    def test_gives_up_after_the_allowed_attempts(self):
        self.server.routes["/files/a.txt"] = Route(TEXT, fail_first=99, fail_status=500)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool("--retries", "2"), 1)
        self.assertEqual(self.server.routes["/files/a.txt"].hits, 3)
        self.assertEqual(self.sleeps.calls, [2.0, 4.0])
        self.assertIn("after 3 attempts", self.out.text)
        self.assertFalse((self.cache / "src" / "a.txt").exists())

    def test_one_failure_does_not_stop_the_other_items(self):
        self.server.routes["/files/b.zip"] = Route(ZIP)
        write_manifest(self.manifests, "src", [
            item("a", self.server.url("/missing.txt"), TEXT, "src/a.txt"),
            item("b", self.server.url("/files/b.zip"), ZIP, "src/b.zip", unpack=True),
        ])
        self.assertEqual(self.run_tool(), 1)
        self.assertTrue((self.cache / "src" / "b" / "Surface_Color.png").is_file())
        self.assertIn("1 of 2 item(s) in place", self.out.text)

    def test_redirect_on_the_same_server_is_followed(self):
        self.server.routes["/get?file=a.txt"] = Route(redirect=self.server.url("/store/a.txt"))
        self.server.routes["/store/a.txt"] = Route(TEXT)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/get?file=a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.server.paths(), ["/get?file=a.txt", "/store/a.txt"])
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), TEXT)

    def test_redirect_to_plain_http_elsewhere_is_refused(self):
        self.server.routes["/files/a.txt"] = Route(redirect="http://files.example.invalid/a.txt")
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("redirect refused", self.out.text)
        self.assertEqual(self.server.paths(), ["/files/a.txt"])
        self.assertEqual(self.sleeps.calls, [])

    def test_redirect_to_a_by_hand_host_is_refused(self):
        self.policy_file = write_policy(self.root, hosts={"byhand.example.invalid": {"mode": "manual", "reason": "robots.txt"}})
        self.server.routes["/files/a.txt"] = Route(redirect="https://www.byhand.example.invalid/a.txt")
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("redirect refused", self.out.text)
        self.assertIn("download-by-hand", self.out.text)

    def test_dry_run_touches_nothing(self):
        self.two_items()
        self.assertEqual(self.run_tool("--dry-run"), 0, self.out.text)
        self.assertEqual(self.server.requests, [])
        self.assertFalse(self.cache.exists())
        self.assertIn("would download a", self.out.text)
        self.assertIn("Would download 2 file(s)", self.out.text)

    def test_verify_finds_missing_changed_and_damaged_files(self):
        self.two_items()
        self.assertEqual(self.run_tool("--verify"), 1)
        self.assertIn("not in the cache", self.out.text)
        self.assertEqual(self.server.requests, [])
        self.assertFalse(self.cache.exists(), "--verify must not create anything")

        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.run_tool("--verify"), 0, self.out.text)

        (self.cache / "src" / "a.txt").write_bytes(b"Y" * len(TEXT))  # same size, different bytes
        self.assertEqual(self.run_tool("--verify"), 1)
        self.assertIn("has sha256", self.out.text)

        (self.cache / "src" / "a.txt").write_bytes(TEXT)
        (self.cache / "src" / "b" / "Surface_Color.png").unlink()
        self.assertEqual(self.run_tool("--verify"), 1)
        self.assertIn("unpacked file Surface_Color.png is missing", self.out.text)
        self.assertEqual(len(self.server.requests), 2, "--verify must not use the network")

        self.assertEqual(self.run_tool(), 0, self.out.text)  # a normal run repairs the unpacked folder
        self.assertTrue((self.cache / "src" / "b" / "Surface_Color.png").is_file())
        self.assertEqual(len(self.server.requests), 2, "repairing an unpacked folder needs no download")

    def test_verify_mentions_files_nobody_listed(self):
        self.two_items()
        self.assertEqual(self.run_tool(), 0, self.out.text)
        (self.cache / "src" / "dropped-in.png").write_bytes(b"?")
        self.assertEqual(self.run_tool("--verify"), 0, self.out.text)
        self.assertIn("no manifest lists: src/dropped-in.png", self.out.text)

    def test_changed_cached_file_is_downloaded_again(self):
        self.two_items()
        (self.cache / "src").mkdir(parents=True)
        (self.cache / "src" / "a.txt").write_bytes(b"stale")
        (self.cache / "src" / ("b.zip" + assetlib.PART_SUFFIX)).write_bytes(b"left over from a crash")
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), TEXT)
        self.assertEqual((self.cache / "src" / "b.zip").read_bytes(), ZIP)
        self.assertEqual(list(self.cache.rglob("*" + assetlib.PART_SUFFIX)), [])

    def test_only_selects_manifests(self):
        self.server.routes["/one.txt"] = Route(TEXT)
        self.server.routes["/two.txt"] = Route(TEXT + b"2")
        write_manifest(self.manifests, "one", [item("a", self.server.url("/one.txt"), TEXT, "one/a.txt")], source="One Site")
        write_manifest(self.manifests, "two", [item("a", self.server.url("/two.txt"), TEXT + b"2", "two/a.txt")])
        self.assertEqual(self.run_tool("--only", "two"), 0, self.out.text)
        self.assertEqual(self.server.paths(), ["/two.txt"])
        self.assertEqual(self.run_tool("--only", "one site"), 0, self.out.text)  # the source text also works
        self.assertEqual(self.server.paths(), ["/two.txt", "/one.txt"])
        self.assertEqual(self.run_tool("--only", "three"), 2)
        self.assertIn("no manifest is called three", self.out.text)

    def test_invalid_manifest_stops_everything(self):
        self.two_items()
        write_manifest(self.manifests, "bad", [item("x", self.server.url("/files/a.txt"), TEXT, "../escape.txt")])
        self.assertEqual(self.run_tool(), 1)
        self.assertEqual(self.server.requests, [])
        self.assertIn("Nothing was done", self.out.text)
        self.assertFalse(self.cache.exists())

    def test_by_hand_item_is_never_requested(self):
        self.server.routes["/files/a.txt"] = Route(TEXT)
        write_manifest(self.manifests, "src", [item("a", self.server.url("/files/a.txt"), TEXT, "src/a.txt", manual=True)])
        self.assertEqual(self.run_tool(), 1)
        self.assertEqual(self.server.requests, [])
        self.assertIn("need a person", self.out.text)
        self.assertIn("https://example.org/page/a", self.out.text)

        (self.cache / "src").mkdir(parents=True)
        (self.cache / "src" / "a.txt").write_bytes(TEXT)  # the person saved it
        self.assertEqual(self.run_tool(), 0, self.out.text)
        self.assertEqual(self.run_tool("--verify"), 0, self.out.text)
        self.assertEqual(self.server.requests, [])

        (self.cache / "src" / "a.txt").write_bytes(b"something else")
        self.assertEqual(self.run_tool(), 1)
        self.assertEqual((self.cache / "src" / "a.txt").read_bytes(), b"something else", "a person's file is never deleted")
        self.assertEqual(self.server.requests, [])

    def test_host_that_wants_a_named_client(self):
        self.policy_file = write_policy(self.root, hosts={"127.0.0.1": {"mode": "identify", "reason": "API terms"}})
        self.two_items()
        self.assertEqual(self.run_tool(), 1)
        self.assertEqual(self.server.requests, [])
        self.assertIn("generic name", self.out.text)
        self.assertEqual(self.run_tool("--dry-run"), 1)
        self.assertEqual(self.server.requests, [])
        self.assertEqual(self.run_tool("--user-agent", "OurGame-assets/0.1"), 0, self.out.text)
        self.assertEqual(len(self.server.requests), 2)

    def test_command_line_mistakes(self):
        self.two_items()
        self.assertEqual(self.run_tool("--dry-run", "--verify"), 2)
        self.assertEqual(self.run_tool("--user-agent", "bad\nagent"), 2)
        self.assertEqual(self.server.requests, [])


class DownloadFunction(unittest.TestCase):
    """assetlib.download used directly, as pin_candidates.py uses it (no expected size or hash)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.server = LocalServer()

    def tearDown(self):
        self.server.close()
        self._tmp.cleanup()

    def test_measures_an_unknown_file(self):
        self.server.routes["/a.bin"] = Route(TEXT)
        result = assetlib.download(self.server.url("/a.bin"), self.root / "x" / "a.bin", log=Lines(), sleep=Sleeps())
        self.assertEqual((result.size, result.sha256, result.attempts), (len(TEXT), support.sha256(TEXT), 1))

    def test_size_limit_applies_when_nothing_is_expected(self):
        self.server.routes["/a.bin"] = Route(b"0" * 5000)
        with self.assertRaises(assetlib.DownloadError):
            assetlib.download(self.server.url("/a.bin"), self.root / "a.bin", max_bytes=1000, log=Lines(), sleep=Sleeps())
        self.assertEqual(list(self.root.iterdir()), [])
        self.server.routes["/b.bin"] = Route(b"0" * 5000, send_length=False)
        with self.assertRaises(assetlib.DownloadError):
            assetlib.download(self.server.url("/b.bin"), self.root / "b.bin", max_bytes=1000, log=Lines(), sleep=Sleeps())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_refused_address_sends_nothing(self):
        with self.assertRaises(assetlib.PolicyError):
            assetlib.download("http://example.invalid/a.bin", self.root / "a.bin", log=Lines(), sleep=Sleeps())
        with self.assertRaises(assetlib.PolicyError):
            assetlib.download("file:///etc/hostname", self.root / "a.bin", log=Lines(), sleep=Sleeps())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_unreachable_server_is_a_transient_failure(self):
        closed = LocalServer()
        address = closed.url("/a.bin")
        closed.close()
        pauses = Sleeps()
        with self.assertRaises(assetlib.DownloadError) as caught:
            assetlib.download(address, self.root / "a.bin", retries=1, log=Lines(), sleep=pauses)
        self.assertTrue(caught.exception.transient)
        self.assertEqual(pauses.calls, [2.0])

    def test_refusal_by_a_network_proxy_is_not_retried_and_names_the_host(self):
        import urllib.error
        from unittest import mock

        class Refusing(object):
            def __init__(self, handlers):
                self.redirects = [h for h in handlers if isinstance(h, assetlib._CheckedRedirects)][0]

            def open(self, request, timeout=None):
                self.redirects.last_target = "https://files.example.invalid/store/a.bin"
                raise urllib.error.URLError(OSError("Tunnel connection failed: 403 Forbidden"))

        pauses = Sleeps()
        with mock.patch.object(assetlib.urllib.request, "build_opener", lambda *handlers: Refusing(handlers)):
            with self.assertRaises(assetlib.DownloadError) as caught:
                assetlib.download("https://example.org/get?file=a.bin", self.root / "a.bin", log=Lines(), sleep=pauses)
        self.assertFalse(caught.exception.transient)
        self.assertEqual(pauses.calls, [], "asking again cannot help, so there is no second attempt")
        self.assertIn("files.example.invalid", str(caught.exception))
        self.assertIn("after 1 attempt", str(caught.exception))
        self.assertIsNone(assetlib.proxy_refusal(OSError("Connection refused")))
        self.assertEqual(assetlib.proxy_refusal(OSError("Tunnel connection failed: 407 Proxy Authentication Required")), "407")


if __name__ == "__main__":
    unittest.main()
