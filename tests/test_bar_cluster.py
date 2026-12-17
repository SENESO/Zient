"""The control centre's position comes off the frame, not off a disabled extension.

The click that photographs the control centre needs two numbers. They used to
come from zient-menubar's journal line, and that extension is disabled now that
the bar is Unite's, so status-geometry.txt arrives empty and the click never
happens: status-menu.png has been missing from every run. The fallback reads the
position off the frame, and these tests hold it to the two things that matter -
it finds the group of icons and not the clock beside it, and it says so instead
of clicking when the bar's right end draws nothing.

The frames here are synthetic and the numbers are the measured ones from run
266's 2-desktop.png: the clock's ink ends at x=1160, the status icons start at
1188 and run to 1265, and the gaps inside the group are 20 and 25 pixels against
27 between the clock and the group.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAR_CLUSTER = ROOT / "tools/bar-cluster.py"

WIDTH, HEIGHT = 400, 60
BAR = b"\x20\x2a\x40"
INK = b"\xf0\xf0\xf0"


def frame(marks):
    """A bar-coloured frame with the given column ranges drawn in ink."""
    pixels = bytearray(BAR * (WIDTH * HEIGHT))
    for left, right in marks:
        for x in range(left, right + 1):
            for y in range(6, 38):
                offset = (y * WIDTH + x) * 3
                pixels[offset:offset + 3] = INK
    return bytes(pixels)


class TheRightCluster(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def write(self, name, pixels):
        path = self.dir / name
        path.write_bytes(b"P6\n%d %d\n255\n" % (WIDTH, HEIGHT) + pixels)
        return path

    def scan(self, path, *args):
        return subprocess.run([sys.executable, str(BAR_CLUSTER), str(path)] + list(args),
                              capture_output=True, text=True)

    def test_it_picks_the_group_of_icons_and_not_the_clock_beside_it(self):
        # The clock is the wide run on the left; the three icons are the group on
        # the right, with the real gaps between them.
        frame_path = self.write("bar.ppm", frame([(250, 290), (318, 333), (354, 357), (383, 395)]))
        result = self.scan(frame_path)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        left, right, x, y = [int(value) for value in result.stdout.split()]
        self.assertEqual((318, 395), (left, right), result.stdout)
        self.assertEqual((left + right) // 2, x)
        self.assertEqual(22, y)

    def test_a_bar_whose_right_end_draws_nothing_is_said_rather_than_clicked(self):
        # The finding behind the missing frame, in the shape it would arrive: the
        # cluster is not drawn, and a click at a guessed position would photograph
        # something else and call it the menu.
        frame_path = self.write("empty.ppm", frame([]))
        result = self.scan(frame_path)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("nothing is drawn", result.stderr)

    def test_a_single_icon_is_reported_as_a_single_icon(self):
        # The extent is what tells a reader whether the group was found or one
        # glyph of it: thirteen pixels is one icon.
        frame_path = self.write("one.ppm", frame([(383, 395)]))
        result = self.scan(frame_path)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        left, right = [int(value) for value in result.stdout.split()[:2]]
        self.assertEqual(12, right - left)

    def test_a_frame_it_cannot_read_fails_rather_than_passes(self):
        broken = self.dir / "broken.ppm"
        broken.write_bytes(b"not a frame")
        result = self.scan(broken)
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)


class TheCapture(unittest.TestCase):
    """The script has to use it, and has to keep retrying the boot frame."""

    CAPTURE = ROOT / "tools/capture-screenshots.sh"

    def setUp(self):
        self.capture = self.CAPTURE.read_text(encoding="utf-8")

    def test_the_position_falls_back_to_the_frame_when_the_guest_gives_none(self):
        self.assertIn('python3 "$HERE/bar-cluster.py"', self.capture)
        self.assertIn("status-geometry.txt", self.capture)

    def test_the_boot_frame_is_retried(self):
        # 262 and 266 both lost it with "gave up after 1 attempts" while every
        # other frame in the script retried.
        self.assertIn("shot 0-boot.png 8 2", self.capture)
        self.assertNotIn("shot 0-boot.png 1 0", self.capture)

    def test_the_click_line_says_what_the_aim_was_read_from(self):
        # Run 283's click used the cluster's rightmost ink, which was the control
        # centre's one-pixel glyph, and "the click changed nothing" then reads
        # the same whether the aim was the button or a pixel beside it. The
        # extent goes on the click's own line as well as on the position line:
        # once the glyph draws, the extent is the whole button, and the next
        # regression says which of the two it hit.
        self.assertIn("asked for $1 $2${3:+ ($3)}", self.capture)
        self.assertIn('pointer_move $coords "$click_extent"', self.capture)
        self.assertIn("the rightmost ink of the bar runs", self.capture)

class TheShellJournal(unittest.TestCase):
    """The shell's own lines get an uncut file of their own.

    Run 278 lost the battery, the wifi and the control centre from the bar
    between two runs, and no published file said why: the guest's journal dump
    is filtered to our own prefixes and cut to sixty lines, which the store fills
    by itself. A dump that asks for the shell's own names, and is not cut, is the
    change that would have answered it.
    """

    GUEST = ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run"

    def test_the_shells_lines_are_published_without_the_prefix_filter(self):
        body = self.GUEST.read_text(encoding="utf-8")
        self.assertIn("shell-journal.txt", body)
        segment = body.split("shell-journal.txt")[0].rsplit("journalctl", 1)[1]
        self.assertIn("gnome-shell", segment)
        self.assertIn("unite", segment)
        self.assertNotIn("tail -", segment.split(">")[0])

    def test_the_first_run_wizard_is_asked_for_its_own_lines(self):
        # The wizard has shown no window in any frame this capture has taken,
        # and firstrun.txt already proves the autostart entry answers on D-Bus.
        # What no run has published is the wizard's own output, so a process
        # list and the journal lines for the app go into the same uncut file.
        body = self.GUEST.read_text(encoding="utf-8")
        segment = body.split("first-run wizard lines", 1)[1].split("shell-journal.txt")[0]
        self.assertIn("pgrep -af", segment)
        self.assertIn("firstrun", segment)
        self.assertIn("python3", segment)
        self.assertNotIn("tail -", segment.split(">")[0])

    def test_the_control_centres_position_comes_from_the_cluster_that_logs_it(self):
        # The bar is zient-status's now, and it logs its own buttons' centres as
        # it places them. The guest still knew only zient-menubar's line, so the
        # position arrived empty and the host fell back to reading the frame -
        # where the rightmost ink was the magnifier, and the click opened the
        # Apps view instead of the panel.
        body = self.GUEST.read_text(encoding="utf-8")
        segment = body.split("status-geometry.txt")[0].rsplit("geometry=", 1)[1]
        self.assertIn("zient-menubar: control-centre at", segment)
        self.assertIn("zient-status: zient-control-centre at", segment)

    def test_the_checked_region_is_the_panels_box_not_the_buttons(self):
        # Run 285 measured the control centre at 837-1246 by 48-283. The region
        # was 870,28,1272,208, so the two toggles at the bottom of the panel sat
        # outside it and a panel that opened exactly where it should read as 4.6%
        # of the screen moving. The region has to hold the whole panel: the same
        # two frames read 74.3% inside and 0.3% outside once it does.
        capture = (ROOT / "tools/capture-screenshots.sh").read_text(encoding="utf-8")
        self.assertIn("--region 820,26,1276,300", capture)
        self.assertNotIn("--region 870,28,1272,208", capture)
