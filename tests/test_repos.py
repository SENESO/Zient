"""Tests for tools/verify-repos.py, the tool that proves the apt chains.

The tool itself runs apt against local archives, and tests/run.sh runs it whole
with --offline. These are the pure parts underneath it: the parsers that decide
whether a signature covers the file it claims to, and whether a candidate is
the one the preferences asked for. A parser that quietly returns nothing is the
failure mode that would make the tool say "ok" about anything.
"""

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/verify-repos.py"


def load():
    loader = importlib.machinery.SourceFileLoader("verify_repos", str(TOOL))
    spec = importlib.util.spec_from_loader("verify_repos", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


verify = load()


RELEASE = """Origin: repo.zient.io
Suite: resolute
MD5Sum:
 aaa 10 main/binary-amd64/Packages
SHA256:
 1f2e 179 main/binary-amd64/Packages
 3c4d 120 main/binary-amd64/Packages.gz
"""

PACKAGES = """Package: zient-store
Version: 2.0+zient1
Architecture: all
Description: first
 more of the first

Package: zient-notes
Version: 1.0
Architecture: all
Description: second
"""


class ReleaseParsing(unittest.TestCase):
    def test_reads_the_sha256_block_only(self):
        hashes = verify.parse_release(RELEASE)
        self.assertEqual(hashes, {"main/binary-amd64/Packages": "1f2e",
                                  "main/binary-amd64/Packages.gz": "3c4d"})

    def test_a_file_missing_from_the_release_is_absent(self):
        self.assertNotIn("main/binary-amd64/Packages.xz", verify.parse_release(RELEASE))

    def test_no_sha256_section_means_no_hashes(self):
        self.assertEqual(verify.parse_release("Origin: x\nSuite: y\n"), {})


class StanzaParsing(unittest.TestCase):
    def test_finds_the_named_package(self):
        self.assertEqual(verify.stanza(PACKAGES, "zient-store")["Version"], "2.0+zient1")
        self.assertEqual(verify.stanza(PACKAGES, "zient-notes")["Version"], "1.0")

    def test_a_missing_package_is_none_not_an_empty_stanza(self):
        self.assertIsNone(verify.stanza(PACKAGES, "firefox"))

    def test_continuation_lines_do_not_start_a_new_field(self):
        self.assertNotIn(" more of the first", verify.stanza(PACKAGES, "zient-store"))


class CandidateParsing(unittest.TestCase):
    POLICY = """firefox:
  Installed: (none)
  Candidate: 160.0.1~build1
  Version table:
     1:1snap1-0ubuntu8 -1
        500 http://127.0.0.1:1 resolute/main amd64 Packages

wine:
  Installed: (none)
  Candidate: (none)
  Version table:
"""

    def test_reads_the_candidate(self):
        self.assertEqual(verify.apt_candidate(self.POLICY, "firefox"), "160.0.1~build1")

    def test_none_is_none(self):
        self.assertIsNone(verify.apt_candidate(self.POLICY, "wine"))

    def test_a_package_apt_does_not_know_is_none(self):
        self.assertIsNone(verify.apt_candidate(self.POLICY, "hello"))


class HostSubstitution(unittest.TestCase):
    def test_rewrites_the_pin_and_counts_the_lines(self):
        text, hits = verify.substitute_host('Pin: origin "repo.zient.io"\n', "repo.zient.io",
                                            "127.0.0.2")
        self.assertEqual(hits, 1)
        self.assertIn('"127.0.0.2"', text)
        self.assertNotIn("repo.zient.io", text)

    def test_leaves_everything_else_alone(self):
        original = "Package: firefox\nPin: release o=Ubuntu\nPin-Priority: -1\n"
        text, hits = verify.substitute_host(original, "repo.zient.io", "127.0.0.2")
        self.assertEqual(hits, 0)
        self.assertEqual(text, original)

    def test_the_real_preferences_files_are_what_gets_rewritten(self):
        zient, hits = verify.substitute_host(verify.ZIENT_PREF.read_text(),
                                             "repo.zient.io", "127.0.0.2")
        self.assertGreaterEqual(hits, 1)
        self.assertIn("Package: *", zient)
        self.assertIn("Pin-Priority: -1", zient)
        mozilla, hits = verify.substitute_host(verify.MOZILLA_PREF.read_text(),
                                               "packages.mozilla.org", "127.0.0.3")
        self.assertEqual(hits, 1)
        self.assertIn("Pin: release o=Ubuntu", mozilla)


class Versions(unittest.TestCase):
    def test_an_epoch_beats_a_higher_number(self):
        self.assertEqual(verify.newest(["1:1snap1-0ubuntu8", "160.0.1~build1"]),
                         "1:1snap1-0ubuntu8")

    def test_a_zient_revision_is_newer_than_the_same_version(self):
        self.assertEqual(verify.newest(["2.0", "2.0+zient1"]), "2.0+zient1")

    def test_one_version_is_itself(self):
        self.assertEqual(verify.newest(["1.0"]), "1.0")


if __name__ == "__main__":
    unittest.main()
