#!/usr/bin/env python3
"""Say where two frames differ, not just how much.

A click that opens a menu and a click that closes one both change the screen.
Run 192 is the evening that cost: the launcher click missed the app grid button,
landed on the Files tile, closed the control centre and focused a window, and a
check that only asked "did the frame change" called that the grid opening.

So the question is where the change is. Two shapes cover both menus:

  a panel      its own region changes and the rest of the frame stays put
  an overview  the whole screen changes the way a full-screen grid does, the
               dock row included: when the grid opens the overview redraws the
               dock, so a rule that asked the dock row to stay put failed a real
               grid in run 194 (63.8% of the dock row against 60.8% of the rest)

The region is pixels as x0,y0,x1,y1, half open like a range. Each percentage is
of its own area, so "12% of the panel" and "0.4% of everything else" are both
readable numbers rather than one number about the whole screen.

A change is not the same as contents. An overview that opens with no icons in it
would still change the screen, so --min-colours asks how many distinct colours
the region is actually drawing. Run 194's grid has 3739 in its icon area and run
192's window 1102, which is where the floor the capture passes comes from.

Exit 0 when the change is the change that was asked for, 1 when the region did
not do what was asked, 3 when the region did and the rest of the screen moved
instead, and 2 when the frames cannot be read: a check that cannot read its input
must fail rather than pass. The caller needs 1 and 3 apart - a menu that did not
open and a window that appeared under the click are different faults.
"""

import argparse
import sys


def read_ppm(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"P6"):
        raise ValueError("%s is not a binary PPM" % path)
    index, parts = 2, []
    while len(parts) < 3:
        while data[index:index + 1].isspace():
            index += 1
        if data[index:index + 1] == b"#":
            while data[index:index + 1] != b"\n":
                index += 1
            continue
        start = index
        while not data[index:index + 1].isspace():
            index += 1
        parts.append(int(data[start:index]))
    index += 1
    width, height, _ = parts
    pixels = data[index:index + width * height * 3]
    if len(pixels) != width * height * 3:
        raise ValueError("%s ends before its last pixel" % path)
    return width, height, pixels


def changed_pixels(before, after, width, height):
    stride = width * 3
    for y in range(height):
        row = y * stride
        if before[row:row + stride] == after[row:row + stride]:
            continue
        for x in range(width):
            pixel = row + x * 3
            if (abs(before[pixel] - after[pixel])
                    + abs(before[pixel + 1] - after[pixel + 1])
                    + abs(before[pixel + 2] - after[pixel + 2])) > 60:
                yield x, y


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--region", required=True, help="x0,y0,x1,y1 in pixels")
    parser.add_argument("--label", default="the frame")
    parser.add_argument("--min-colours", type=int,
                        help="distinct colours the after frame must draw in the contents region")
    parser.add_argument("--contents-region",
                        help="where to count colours, as x0,y0,x1,y1; default the region")
    parser.add_argument("--inside-min", type=float)
    parser.add_argument("--inside-max", type=float)
    parser.add_argument("--outside-min", type=float)
    parser.add_argument("--outside-max", type=float)
    args = parser.parse_args(argv)

    try:
        x0, y0, x1, y1 = [int(value) for value in args.region.split(",")]
        width, height, before = read_ppm(args.before)
        width_after, height_after, after = read_ppm(args.after)
    except (OSError, ValueError) as error:
        print("frame-diff: cannot read the frames: %s" % error, file=sys.stderr)
        return 2
    if (width, height) != (width_after, height_after):
        print("frame-diff: the frames are different sizes: %dx%d and %dx%d"
              % (width, height, width_after, height_after), file=sys.stderr)
        return 2

    inside = outside = 0
    for x, y in changed_pixels(before, after, width, height):
        if x0 <= x < x1 and y0 <= y < y1:
            inside += 1
        else:
            outside += 1

    inside_area = max(1, (min(x1, width) - max(x0, 0)) * (min(y1, height) - max(y0, 0)))
    outside_area = max(1, width * height - inside_area)
    inside_pct = 100.0 * inside / inside_area
    outside_pct = 100.0 * outside / outside_area
    cx0, cy0, cx1, cy1 = x0, y0, x1, y1
    if args.contents_region:
        try:
            cx0, cy0, cx1, cy1 = [int(value) for value in args.contents_region.split(",")]
        except ValueError:
            print("frame-diff: --contents-region wants x0,y0,x1,y1, not %r" % args.contents_region,
                  file=sys.stderr)
            return 2
    colours = len({after[(y * width + x) * 3:(y * width + x) * 3 + 3]
                   for y in range(max(0, cy0), min(height, cy1))
                   for x in range(max(0, cx0), min(width, cx1))})
    print("frame-diff: %s: %.1f%% of its own region changed, %.1f%% of the rest, "
          "%d colours in the contents region"
          % (args.label, inside_pct, outside_pct, colours))

    problems = []
    inside_ok = True
    outside_ok = True
    if args.min_colours is not None and colours < args.min_colours:
        problems.append("%d distinct colours in the region, wanted at least %d, so the "
                        "region is not drawing its contents"
                        % (colours, args.min_colours))
        inside_ok = False
    if args.inside_min is not None and inside_pct < args.inside_min:
        problems.append("%.1f%% of it changed, wanted at least %.1f%%"
                        % (inside_pct, args.inside_min))
        inside_ok = False
    if args.inside_max is not None and inside_pct > args.inside_max:
        problems.append("%.1f%% of it changed, wanted at most %.1f%%"
                        % (inside_pct, args.inside_max))
        inside_ok = False
    if args.outside_min is not None and outside_pct < args.outside_min:
        problems.append("%.1f%% of the rest changed, wanted at least %.1f%%"
                        % (outside_pct, args.outside_min))
        outside_ok = False
    if args.outside_max is not None and outside_pct > args.outside_max:
        problems.append("%.1f%% of the rest changed, wanted at most %.1f%%"
                        % (outside_pct, args.outside_max))
        outside_ok = False
    if problems:
        print("frame-diff: FAILED: %s" % "; ".join(problems))
        # 3 when the region did what was asked and it was the rest of the screen
        # that moved. Run 195's guest opened the Files window while the click
        # was in flight; "the panel changed and the screen moved" and "the panel
        # did not change at all" are different faults and a caller that reports
        # one as the other wastes a build.
        if inside_ok and not outside_ok:
            return 3
        return 1
    print("frame-diff: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
