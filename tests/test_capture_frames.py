"""The click checks ask where the change is, not how much of it there was.

Run 192 is what made this a test rather than a judgement call: the launcher
click missed the app grid button, landed on the Files tile, closed the control
centre and focused a window, and a check that only asked "did the frame change"
called that the grid opening. The frames here are small and synthetic, so the
rule is tested on its own rather than through a guest that takes fourteen
minutes.
"""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAME_DIFF = ROOT / "tools/frame-diff.py"

WIDTH, HEIGHT = 200, 120
BACKDROP = b"\x20\x30\x40"

# A menu opens in the top right; the dock is the row an overview must not be
# judged by.
PANEL = (150, 10, 195, 50)
DOCK = (30, 100, 170, 120)


def frame(changes):
    pixels = bytearray(BACKDROP * (WIDTH * HEIGHT))
    for (x0, y0, x1, y1), colour in changes:
        for y in range(y0, y1):
            for x in range(x0, x1):
                index = (y * WIDTH + x) * 3
                pixels[index:index + 3] = colour
    return bytes(pixels)


class TheClickChecks(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def write(self, name, pixels):
        path = self.dir / name
        path.write_bytes(b"P6\n%d %d\n255\n" % (WIDTH, HEIGHT) + pixels)
        return path

    def run_diff(self, before, after, region, *args):
        return subprocess.run(
            [sys.executable, str(FRAME_DIFF),
             "--before", str(before), "--after", str(after),
             "--region", "%d,%d,%d,%d" % region] + list(args),
            capture_output=True, text=True)

    def test_a_surface_showing_the_wallpaper_through_it_has_no_contents(self):
        # Run 255: the Apps view opened as a window with the wallpaper showing
        # through it and nothing drawn inside, and the colour floor passed it at
        # 51,265 colours - the wallpaper is colour-rich, a grid of icons is not.
        # Edges are what tell them apart: a smooth surface has almost none.
        before = self.write("before.ppm", frame([]))
        smooth = self.write("smooth.ppm", frame([((20, 20, 180, 100), b"\x60\x50\x90")]))
        result = self.run_diff(before, smooth, DOCK, "--contents-region", "20,20,180,100",
                               "--edges-min", "2")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("edges", result.stdout)
        # A surface with something drawn in it has edges, and passes.
        blocks = [((x, y, x + 8, y + 8), b"\xff\xff\xff")
                  for x in range(24, 176, 16) for y in range(24, 96, 16)]
        drawn = self.write("drawn.ppm", frame([((20, 20, 180, 100), b"\x60\x50\x90")] + blocks))
        result = self.run_diff(before, drawn, DOCK, "--contents-region", "20,20,180,100",
                               "--edges-min", "2")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_a_menu_opening_changes_its_panel_and_nothing_else(self):
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\xf0\xf0\xf0")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("frame-diff: ok", result.stdout)

    def test_a_menu_closing_and_a_window_focusing_is_not_an_overview(self):
        # Tonight's miss, in the shape it arrived: the control centre closing and
        # a titlebar strip taking focus, with the desktop itself untouched.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\x10\x10\x10"),
                                               ((40, 60, 120, 68), b"\x90\x90\x90")]))
        result = self.run_diff(before, after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("FAILED", result.stdout)

    def test_an_overview_changes_the_whole_screen(self):
        # Run 194, when the grid finally opened: 60.8% of the desktop and 63.8%
        # of the dock row. The overview redraws the dock, so the dock row is not
        # the thing to hold still - it is part of what changed.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([((0, 0, WIDTH, HEIGHT), b"\x50\x50\x70")]))
        result = self.run_diff(before, after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("frame-diff: ok", result.stdout)

    def test_a_dock_tile_lighting_up_is_not_an_overview(self):
        # The dock row changed and the desktop did not: the region passed and the
        # rest failed, which is exit 3. A grid that did not open and a menu that
        # did not open are not the same fault, and the exit code keeps them apart.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(DOCK, b"\xf0\xf0\xf0")]))
        result = self.run_diff(before, after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(3, result.returncode, result.stdout + result.stderr)

    def test_a_panel_that_also_moves_the_screen_fails(self):
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\xf0\xf0\xf0"),
                                               ((0, 80, WIDTH, 95), b"\x00\x00\x00")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(3, result.returncode, result.stdout + result.stderr)
        self.assertIn("of the rest changed", result.stdout)

    def percentages(self, result):
        match = re.search(r"([0-9.]+)% of its own region changed, ([0-9.]+)% of the rest",
                          result.stdout)
        self.assertIsNotNone(match, result.stdout)
        return float(match.group(1)), float(match.group(2))

    def test_the_two_runs_that_taught_us_this_are_classified_with_margin(self):
        # The bounds come from two measured frames, so both are fixtures here
        # and the test asserts the margin rather than only the verdict. Run 192
        # was a click that closed the menu: 0.3% of the dock row, 2.6% of the
        # desktop. Run 194 was the grid opening: 63.8% and 60.8%.
        miss_before = self.write("miss-before.ppm", frame([]))
        # The panel is small here on purpose: on a 200x120 frame a menu-sized
        # rectangle would be 7% of the screen, and the real one was 2.6%.
        miss_after = self.write("miss-after.ppm", frame([((150, 10, 175, 28), b"\x10\x10\x10"),
                                                         ((40, 60, 120, 68), b"\x90\x90\x90")]))
        hit_before = self.write("hit-before.ppm", frame([]))
        hit_after = self.write("hit-after.ppm", frame([((0, 0, WIDTH, HEIGHT), b"\x50\x50\x70")]))

        miss = self.run_diff(miss_before, miss_after, DOCK, "--outside-min", "25", "--inside-min", "10")
        hit = self.run_diff(hit_before, hit_after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(1, miss.returncode, miss.stdout + miss.stderr)
        self.assertEqual(0, hit.returncode, hit.stdout + hit.stderr)

        miss_inside, miss_outside = self.percentages(miss)
        hit_inside, hit_outside = self.percentages(hit)
        self.assertLess(miss_outside, 10, "the miss is too close to the 25% bound")
        self.assertLess(miss_inside, 5, "the miss is too close to the 10% bound")
        self.assertGreater(hit_outside, 40, "the hit is too close to the 25% bound")
        self.assertGreater(hit_inside, 20, "the hit is too close to the 10% bound")

    def test_a_region_with_no_contents_fails_the_colour_floor(self):
        # An overview that opens with nothing in it still changes the screen.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([((0, 0, WIDTH, HEIGHT), b"\x50\x50\x70")]))
        flat = self.run_diff(before, after, DOCK, "--min-colours", "30")
        self.assertEqual(1, flat.returncode, flat.stdout + flat.stderr)
        self.assertIn("distinct colours in the region", flat.stdout)
        busy = self.write("busy.ppm", frame([((0, 0, WIDTH, HEIGHT), b"\x50\x50\x70")]
                                            + [((x, y, x + 4, y + 4), bytes((x % 251, y % 251, 77)))
                                               for x in range(0, WIDTH, 8)
                                               for y in range(0, HEIGHT, 8)]))
        rich = self.run_diff(before, busy, DOCK, "--min-colours", "30")
        self.assertEqual(0, rich.returncode, rich.stdout + rich.stderr)

    def test_the_run_195_race_is_not_read_as_a_menu_that_did_not_open(self):
        # A menu frame and a frame where a window appeared under it: 89.9% of
        # the panel and 43.6% of the rest. The verdict has to be "the screen
        # moved", which is exit 3, not "the panel did not change", which is 1.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\xf0\xf0\xf0"),
                                               ((0, 55, 160, 110), b"\x90\x90\xa0")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(3, result.returncode, result.stdout + result.stderr)
        self.assertIn("of the rest changed", result.stdout)

    def test_a_panel_that_opened_somewhere_else_says_so(self):
        # Run 277: the click opened the control centre and it drew in the
        # top-left corner, so the region under the button did not change and
        # 11.3% of the rest of the screen did. The verdict is still a failure,
        # but the log has to say what happened rather than call a wired menu
        # unwired - the frame's own numbers alone read as "the click did nothing".
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([((0, 55, 160, 110), b"\x90\x90\xa0")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("something changed, but not in the region that was asked for", result.stdout)

    def test_a_panel_that_did_not_change_is_its_own_verdict(self):
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([((0, 55, 160, 110), b"\x90\x90\xa0")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("of it changed", result.stdout)

    def test_a_few_pixels_moving_a_lot_is_not_a_screen_that_moved(self):
        # A comparator that counts single pixels cannot tell a sparse change from
        # a coherent one, and the block mean can. That is all this claims: on the
        # real pairs the quietest screen measured 0.4% of the rest changed and a
        # window appearing measured 52.3%, and those numbers are in the bound
        # test below. Nothing here is a claim about our wallpaper - run 197's own
        # stage frames are static apart from the menu, which is why the dither
        # story this test was first written with is gone.
        before = self.write("before.ppm", frame([]))
        dithered = bytearray(frame([]))
        for y in range(HEIGHT):
            for x in range(WIDTH):
                index = (y * WIDTH + x) * 3
                if (((x * 73856093) ^ (y * 19349663)) % 20) != 0:
                    continue
                noise = 30 if (x + y) % 2 else -30
                for channel in range(3):
                    value = dithered[index + channel] + noise
                    dithered[index + channel] = max(0, min(255, value))
        after = self.write("after.ppm", bytes(dithered))
        result = self.run_diff(before, after, PANEL, "--outside-max", "2")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("% of the rest", result.stdout)

    def test_the_outside_bound_sits_between_a_still_screen_and_a_window(self):
        # 2% is not inherited from the pixel rule any more; it is where the runs
        # put it. Measured outside the panel, with block means:
        #   run 196, the pair it judged     0.0%   a still screen, menu opened
        #   run 197, its stage pair         0.4%   the quietest pair I can rebuild
        #   runs 195 and 197, judged pair  43.6%   a Files window leaving or
        #                                          arriving inside the click
        #   runs 195 and 196, stage pairs  52.3%   a Files window in one frame
        #                                          and not in the other
        # Five times the largest still-screen measurement and twenty times below
        # the smallest real one. Both shapes are built here and have to land on
        # opposite sides of it. The panel's own edge is left alone in both: a
        # block that straddles the edge of a hard colour jump is a change the
        # comparator is right to see, and it is not what this bound is about.
        inner = ((155, 15, 190, 45), b"\xf0\xf0\xf0")
        still = self.run_diff(self.write("still-before.ppm", frame([])),
                              self.write("still-after.ppm", frame([inner])),
                              PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(0, still.returncode, still.stdout + still.stderr)
        self.assertEqual(0.0, float(re.search(r"([0-9.]+)% of the rest",
                                              still.stdout).group(1)))
        window = frame([inner, ((0, 55, 160, 110), b"\x90\x90\xa0")])
        moved = self.run_diff(self.write("moved-before.ppm", frame([])),
                              self.write("moved-after.ppm", window),
                              PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(3, moved.returncode, moved.stdout + moved.stderr)
        self.assertGreater(float(re.search(r"([0-9.]+)% of the rest",
                                           moved.stdout).group(1)), 2.0)

    def test_a_frame_that_cannot_be_read_fails_rather_than_passes(self):
        good = self.write("good.ppm", frame([]))
        missing = self.dir / "never-written.ppm"
        result = self.run_diff(missing, good, PANEL, "--inside-min", "4")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("never-written.ppm", result.stderr)
        not_a_frame = self.dir / "not-a-frame.ppm"
        not_a_frame.write_text("this is not a picture\n", encoding="utf-8")
        result = self.run_diff(good, not_a_frame, PANEL, "--inside-min", "4")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("not a binary PPM", result.stderr)


class TheLoginClickIsSentBeforeTheFrame(unittest.TestCase):
    def test_the_host_clicks_the_login_window_before_photographing_it(self):
        source = (Path(__file__).resolve().parent.parent
                  / "tools" / "capture-screenshots.sh").read_text(encoding="utf-8")
        loop = source.split('say "stage: $name"', 1)[0].rsplit("while ", 1)[-1]
        self.assertIn("click-login*", loop)
        self.assertIn("login-window-centre.txt", loop)
        self.assertIn("pointer_move $centre", loop)
        self.assertIn("pointer_click", loop)
        # The click is part of the stage handling, ahead of the frame the loop
        # takes for that stage, so the picture is of the window after the click.
        self.assertLess(source.index("pointer_click >/dev/null\n                                    sleep 2"),
                        source.index('shot "stage-$name.png" 1 1 || true'))


class TheSettingsStagesAreHeldToTheWindow(unittest.TestCase):
    """A settings stage that photographs the frame before it is a failed stage.

    Run 396 published the Files window under all five settings stage names and
    every one of them passed: the bar's clock ticks, so the frames were not
    byte-identical and the duplicate check stayed quiet, and nothing asked what
    the window's own rect showed. The app's output was thrown away by the launch
    line as well, so the run could not say why the window was missing. Both are
    checked here, because a gate the next edit to the same block can drop is the
    fault it was written for.
    """

    def setUp(self):
        root = Path(__file__).resolve().parent.parent
        self.host = (root / "tools" / "capture-screenshots.sh").read_text(encoding="utf-8")
        self.guest = (root / "mkosi.extra" / "usr/lib/zient/capture"
                      / "zient-capture-run").read_text(encoding="utf-8")

    def test_every_settings_stage_is_measured_in_the_windows_rect(self):
        arm = re.search(r'case "\$name" in\s*\n\s*settings-\*\)(.*?);;', self.host, re.S)
        self.assertIsNotNone(arm, "the settings stages are not held to a frame check")
        self.assertIn("frame-diff.py", arm.group(1))
        self.assertIn("--region 300,110,1080,650", arm.group(1))
        self.assertIn("--inside-min", arm.group(1))

    def test_the_settings_app_is_launched_with_its_output_kept(self):
        self.assertIn('zient-settings --pane wifi', self.guest)
        self.assertIn('>> "$SHARE/settings-stderr.txt"', self.guest)


class ThePublishedFrameIsMeasured(unittest.TestCase):
    """A frame published as a surface is measured for that surface.

    Run 259 shipped the bare desktop as app-grid.png: it differed from the Files
    frame by the clock and one dock icon, so the duplicate check that caught run
    258 stayed quiet about a frame with no Apps view in it. A published frame is
    now asked what it is drawing, and the bounds come from the real frames: the
    drawn store window measured 5.8% edges in the window region and the wallpaper
    0.5%.
    """

    CAPTURE = ROOT / "tools/capture-screenshots.sh"

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def write(self, name, pixels):
        path = self.dir / name
        path.write_bytes(b"P6\n%d %d\n255\n" % (WIDTH, HEIGHT) + pixels)
        return path

    def write_png(self, name, pixels):
        # The frames the capture publishes are PNGs: the monitor writes PPM and
        # vm-screenshot.sh converts it, so this is the format the check has to
        # read. Run 262 failed on "not a binary PPM" before this existed.
        import struct
        import zlib

        def chunk(kind, body):
            return (struct.pack(">I", len(body)) + kind + body
                    + struct.pack(">I", zlib.crc32(kind + body) & 0xffffffff))

        stride = WIDTH * 3
        raw = b"".join(b"\x00" + pixels[row * stride:(row + 1) * stride]
                       for row in range(HEIGHT))
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 6))
               + chunk(b"IEND", b""))
        path = self.dir / name
        path.write_bytes(png)
        return path

    def measure(self, path, *args):
        return subprocess.run(
            [sys.executable, str(FRAME_DIFF), "--frame", str(path),
             "--contents-region", "20,20,180,100"] + list(args),
            capture_output=True, text=True)

    def test_a_wallpaper_frame_has_no_contents_of_its_own(self):
        smooth = self.write("smooth.ppm", frame([]))
        result = self.measure(smooth, "--edges-min", "2")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("edges", result.stdout)

    def test_a_frame_with_something_drawn_in_it_passes(self):
        blocks = [((x, y, x + 8, y + 8), b"\xff\xff\xff")
                  for x in range(24, 176, 16) for y in range(24, 96, 16)]
        drawn = self.write("drawn.ppm", frame(blocks))
        result = self.measure(drawn, "--edges-min", "2")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("frame-diff: ok", result.stdout)

    def test_one_frame_is_not_a_before_and_after(self):
        smooth = self.write("smooth.ppm", frame([]))
        result = subprocess.run(
            [sys.executable, str(FRAME_DIFF), "--frame", str(smooth),
             "--before", str(smooth), "--region", "20,20,180,100"],
            capture_output=True, text=True)
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)

    def test_the_capture_measures_the_frame_it_publishes_as_the_apps_view(self):
        capture = self.CAPTURE.read_text(encoding="utf-8")
        self.assertIn('--frame "$OUT_DIR/app-grid.png"', capture)
        self.assertIn(".grid-empty", capture)

    def test_the_published_png_is_read_the_same_as_the_ppm(self):
        # Run 262: the capture passed app-grid.png, which is a PNG, to a reader
        # that only knew PPM, and the check failed a frame that was fine. The
        # same pixels have to give the same verdict in either format.
        blocks = [((x, y, x + 8, y + 8), b"\xff\xff\xff")
                  for x in range(24, 176, 16) for y in range(24, 96, 16)]
        drawn_ppm = self.write("drawn.ppm", frame(blocks))
        drawn_png = self.write_png("drawn.png", frame(blocks))
        smooth_png = self.write_png("smooth.png", frame([]))
        ppm = self.measure(drawn_ppm, "--edges-min", "2")
        png = self.measure(drawn_png, "--edges-min", "2")
        self.assertEqual(0, png.returncode, png.stdout + png.stderr)
        self.assertEqual(ppm.stdout, png.stdout)
        empty = self.measure(smooth_png, "--edges-min", "2")
        self.assertEqual(1, empty.returncode, empty.stdout + empty.stderr)

    def test_a_frame_that_is_neither_format_fails_rather_than_passes(self):
        broken = self.dir / "broken.png"
        broken.write_bytes(b"not a picture at all")
        result = self.measure(broken, "--edges-min", "2")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
