"""GTK's own parser is the only authority on whether gtk.css is a stylesheet.

Everything else in test_theme.py reads the file as text. That is how 38 dead
declarations survived: "@define-color takes a colour" and "a box-shadow needs a
length" are rules only GTK enforces, and text assertions cannot see them.

This test loads the file into a real Gtk.CssProvider and fails on any parsing
error, naming the line and column. It needs a GTK4 that this box does not
install system-wide, so it runs against the prefix that tools/gtk-rig/gtk-rig.sh
builds, and skips with a message naming that script when the prefix is absent.
A skip is not a pass: the rig is the only thing that can prove this file.
"""

import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css"
PARSE = ROOT / "tools/gtk-rig/parse.py"
PREFIX = Path(os.environ.get("RIG_PREFIX", os.environ.get("ZIENT_GTK4_PREFIX",
                                    str(ROOT / "tools/gtk-rig/prefix"))))


def environment(prefix):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(prefix / "usr/lib/python3/dist-packages")
    env["GI_TYPELIB_PATH"] = str(prefix / "usr/lib/x86_64-linux-gnu/girepository-1.0")
    env["LD_LIBRARY_PATH"] = ":".join([
        str(prefix / "usr/lib/x86_64-linux-gnu"),
        str(prefix / "usr/lib"),
        env.get("LD_LIBRARY_PATH", ""),
    ])
    return env


class TheStylesheetParses(unittest.TestCase):
    def setUp(self):
        if (PREFIX / "usr/lib/x86_64-linux-gnu").is_dir():
            return
        # A skip is how a test stops protecting anything, so the reason has to
        # say what is not being checked and what still is. The prefix is built
        # in the working clone and not in a fresh worktree or CI, and a test
        # that cannot run in CI must not read as the code being wrong. The
        # static half - no sheet may use a colour name it does not define -
        # needs no GTK and runs everywhere (test_theme.TheGeneratedSheet).
        reason = ("no GTK4 prefix at %s, so GTK never parses the generated "
                  "stylesheet here; the declarations are unchecked in this "
                  "checkout and only the static colour-name check runs. Build "
                  "the prefix with ./tools/gtk-rig/rig.sh --css "
                  "mkosi.extra/etc/gtk-4.0/gtk.css --out /tmp/shots to check "
                  "them." % PREFIX)
        if os.environ.get("ZIENT_ALLOW_NO_GTK4") == "1":
            self.skipTest("ZIENT_ALLOW_NO_GTK4=1: " + reason)
        self.skipTest(reason)

    def test_gtk_accepts_every_declaration(self):
        result = subprocess.run(["python3", str(PARSE), str(CSS)],
                                capture_output=True, text=True, env=environment(PREFIX))
        self.assertEqual(result.returncode, 0, result.stderr[-800:])
        errors = [line for line in result.stdout.splitlines() if line.strip() and not line.startswith("ERRORS")]
        self.assertEqual(errors, [], "GTK rejects %d declarations:\n%s"
                         % (len(errors), "\n".join(errors)))


if __name__ == "__main__":
    unittest.main()
