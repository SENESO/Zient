"""A failed package download is worth another attempt; a half-built image is not.

Run 50201845581 died eighty-five minutes in with apt exit 100 and sixteen
"503  Service Unavailable" lines from the snapshot archive. The retry block that
exists for the archive's bad minutes never fired, because it only recognised
"Some index files failed to download", so the run reported a package failure as
if it were our own bug.

The second half matters as much as the first: apt fetches every archive before
it unpacks the first, so a failure after "Unpacking" is not a fetch the archive
can be asked for again. Retrying there would throw away a build that had nearly
finished and start from an empty workspace, which is why the classification the
script uses is the thing these tests hold, fed the lines a real log carries.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "build-image.sh"


def retry_reason_source():
    """The real function, lifted out of the script so the test cannot drift."""
    text = SCRIPT.read_text(encoding="utf-8")
    start = text.index("retry_reason() {")
    end = text.index("\n}\n", start) + len("\n}\n")
    return text[start:end]


class TheRetryDecision(unittest.TestCase):
    def reason(self, log_lines):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "attempt.log"
            log.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
            program = retry_reason_source() + '\nretry_reason "$1"\n'
            out = subprocess.run(["sh", "-c", program, "sh", str(log)],
                                 capture_output=True, text=True)
            self.assertEqual(0, out.returncode, out.stderr)
            return out.stdout.strip()

    def test_an_index_the_archive_was_still_writing_is_retried(self):
        # The failure the retry was written for in the first place.
        self.assertEqual("index", self.reason([
            "01:20:00 package-list: resolving against the archive",
            "01:20:04 E: Some index files failed to download. They have been ignored, or old ones used instead.",
        ]))

    def test_a_503_on_the_packages_themselves_is_retried(self):
        # The exact shape of run 50201845581: stamped lines, apt exit 100, and
        # no package installed, so nothing but the fetch was lost.
        self.assertEqual("download", self.reason([
            "02:24:02 Get:845 https://snapshot.ubuntu.com/ubuntu/20261216T000000Z resolute/main amd64 libcanberra-gtk3-0 amd64 0.30-1",
            "02:59:31 E: Failed to fetch https://snapshot.ubuntu.com/ubuntu/20261216T000000Z/pool/main/g/gnome-online-accounts/libgoa-backend-1.0-2_3.58.0-1_amd64.deb  503  Service Unavailable [IP: 185.125.189.37 443]",
            "02:59:31 E: Unable to fetch some archives, maybe run apt update or try with --fix-missing?",
        ]))

    def test_a_failure_after_packages_started_installing_is_not_retried(self):
        # The guard: a second attempt here would start from an empty workspace
        # and lose everything that got this far.
        self.assertEqual("installed", self.reason([
            "01:20:00 Unpacking libc6:amd64 (2.41-6ubuntu1) ...",
            "01:25:00 E: Failed to fetch https://snapshot.ubuntu.com/ubuntu/20261216T000000Z/pool/main/z/zlib/zlib1g_1.3.1.deb  503  Service Unavailable",
        ]))

    def test_a_network_fetch_the_build_makes_itself_is_retried_once(self):
        # Run 367 died on "curl: (35) Recv failure: Connection reset by peer"
        # fetching the Colloid theme in the post-install. That is a network
        # failure the build made itself, outside apt, and it earns one more
        # whole attempt - which the loop caps at one.
        self.assertEqual("network", self.reason([
            "19:56:47 zient: installing the Colloid icon theme",
            "19:56:47 colloid: fetching 2026-08-10",
            "19:56:48 curl: (35) Recv failure: Connection reset by peer",
            "19:56:48 zient: /work/postinst final returned non-zero exit code 35",
        ]))

    def test_the_one_network_retry_is_capped_and_quotes_the_line(self):
        text = SCRIPT.read_text(encoding="utf-8")
        # Capped at one: a broken host must not eat the day.
        self.assertIn("network_retry_spent=0", text)
        self.assertIn("the one whole-build retry for that is already spent: not retrying", text)
        # And the failing line is quoted, so the second attempt is attributable.
        self.assertIn("the log says:", text)

    def test_a_failure_that_is_ours_is_reported_not_retried(self):
        self.assertEqual("other", self.reason([
            "01:10:00 E: Unable to locate package zient-does-not-exist",
        ]))

    def test_the_loop_says_which_attempt_and_why(self):
        text = SCRIPT.read_text(encoding="utf-8")
        # The classification only helps if the run says it out loud, and if a
        # retry is announced rather than silently replacing the failed attempt.
        self.assertIn("attempt $attempt of 3 follows", text)
        self.assertIn("attempt $attempt failed on package downloads the archive answered with 5xx", text)
        self.assertIn("attempt $attempt failed on a package index the archive was still writing", text)
        self.assertIn("not retrying, because a second attempt would start from an empty workspace", text)


if __name__ == "__main__":
    unittest.main()
