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

Pixels are compared in blocks an eightieth of the frame's width on a side, by the
mean difference of each block, not pixel by pixel. What that buys is the
difference between a sparse change and a coherent one: a few pixels moving a long
way leave the mean of their block alone, and a menu or a window moves all of it.
Measured outside the panel on the runs that exist: the quietest pair 0.4% of the
rest changed, a Files window arriving or leaving inside the click 43.6%, a window
in one frame and not in the other 52.3%.

It is not a fix for any run, and it was first written down as one. Run 197 failed
this check because a Files window came or went inside the click: a real movement,
still reported, and the guest's handshake is what stops it happening.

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
import struct
import sys
import zlib


def read_png(path):
    """Decode an 8-bit RGB or RGBA PNG into the same pixels a PPM gives.

    The frames the capture publishes are PNGs - the monitor writes PPM and
    vm-screenshot.sh converts it, and the copy in ci-results is the PNG alone.
    Run 262 failed on "cannot read the frame: screenshots/app-grid.png is not a
    binary PPM": the check was right to refuse an input it could not read, and
    the input was the one it should have been reading all along. stdlib only, so
    this runs wherever python3 does.
    """
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("%s is not a PNG" % path)
    index, idat, header = 8, [], None
    while index + 8 <= len(data):
        length = struct.unpack(">I", data[index:index + 4])[0]
        kind = data[index + 4:index + 8]
        body = data[index + 8:index + 8 + length]
        index += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if header is None:
        raise ValueError("%s has no header chunk" % path)
    width, height, depth, colour, _, _, interlace = header
    if depth != 8 or colour not in (2, 6) or interlace != 0:
        raise ValueError("%s is a %d-bit PNG of colour type %d%s; only 8-bit RGB and "
                         "RGBA are read" % (path, depth, colour,
                                            " interlaced" if interlace else ""))
    raw = zlib.decompress(b"".join(idat))
    channels = 3 if colour == 2 else 4
    stride = width * channels
    pixels = bytearray(width * height * 3)
    prior = bytearray(stride)
    position = 0
    for row in range(height):
        if position >= len(raw):
            raise ValueError("%s ends before its last row" % path)
        filter_type = raw[position]
        position += 1
        line = bytearray(raw[position:position + stride])
        position += stride
        if len(line) != stride:
            raise ValueError("%s ends before its last row" % path)
        if filter_type == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xff
        elif filter_type == 2:
            for i in range(stride):
                line[i] = (line[i] + prior[i]) & 0xff
        elif filter_type == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prior[i]) >> 1)) & 0xff
        elif filter_type == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prior[i]
                c = prior[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                predictor = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + predictor) & 0xff
        elif filter_type != 0:
            raise ValueError("%s uses PNG filter %d" % (path, filter_type))
        prior = line
        start = row * width * 3
        if channels == 3:
            pixels[start:start + stride] = line
        else:
            for x in range(width):
                pixels[start + x * 3:start + x * 3 + 3] = line[x * 4:x * 4 + 3]
    return width, height, bytes(pixels)


def read_frame(path):
    """A frame from either format the capture produces: a PPM, or the PNG it publishes."""
    with open(path, "rb") as handle:
        magic = handle.read(8)
    if magic.startswith(b"\x89PNG"):
        return read_png(path)
    return read_ppm(path)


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


# Mean difference per pixel, summed over the three channels, above which a block
# counts as changed. A menu or a window over a block moves it by a hundred and
# more; a handful of pixels changing leaves the mean near nothing.
BLOCK_TOLERANCE = 18


def block_size(width):
    return max(4, width // 80)


def changed_blocks(before, after, width, height):
    block = block_size(width)
    stride = width * 3
    for top in range(0, height, block):
        bottom = min(top + block, height)
        for left in range(0, width, block):
            right = min(left + block, width)
            total = 0
            for y in range(top, bottom):
                row = y * stride
                start = row + left * 3
                end = row + right * 3
                if before[start:end] == after[start:end]:
                    continue
                for x in range(left, right):
                    pixel = row + x * 3
                    total += (abs(before[pixel] - after[pixel])
                              + abs(before[pixel + 1] - after[pixel + 1])
                              + abs(before[pixel + 2] - after[pixel + 2]))
            if total > BLOCK_TOLERANCE * (right - left) * (bottom - top):
                yield left, top


def edge_fraction(pixels, width, height, box, threshold):
    """Percent of the box's pixels that differ sharply from a right or lower neighbour.

    A surface with contents in it has edges; a smooth one - a wallpaper, or a
    window showing the wallpaper through itself - does not.
    """
    x0, y0, x1, y1 = box
    counted = edges = 0
    for y in range(max(0, y0), min(height - 1, y1)):
        row = y * width
        for x in range(max(0, x0), min(width - 1, x1)):
            i = (row + x) * 3
            value = (pixels[i] + pixels[i + 1] + pixels[i + 2]) // 3
            right = i + 3
            below = i + width * 3
            counted += 1
            if (abs(value - (pixels[right] + pixels[right + 1] + pixels[right + 2]) // 3) > threshold
                    or abs(value - (pixels[below] + pixels[below + 1] + pixels[below + 2]) // 3) > threshold):
                edges += 1
    return 100.0 * edges / max(1, counted)


def measure_frame(args):
    """One frame on its own: what its contents region is actually drawing.

    The published Apps view frame used to be judged only by the duplicate check,
    and run 259 showed the hole in that: app-grid.png was the bare desktop and it
    differed from the Files frame by a clock and one dock icon, so the check that
    caught run 258 stayed quiet about a frame with no Apps view in it. A frame
    that is published as a surface has to be measured for that surface.
    """
    try:
        width, height, pixels = read_frame(args.frame)
    except (OSError, ValueError) as error:
        print("frame-diff: cannot read the frame: %s" % error, file=sys.stderr)
        return 2
    box = args.contents_region or args.region
    if not box:
        print("frame-diff: --frame wants --contents-region or --region", file=sys.stderr)
        return 2
    try:
        x0, y0, x1, y1 = [int(value) for value in box.split(",")]
    except ValueError:
        print("frame-diff: the region wants x0,y0,x1,y1, not %r" % box, file=sys.stderr)
        return 2
    colours = len({pixels[(y * width + x) * 3:(y * width + x) * 3 + 3]
                   for y in range(max(0, y0), min(height, y1))
                   for x in range(max(0, x0), min(width, x1))})
    edges = edge_fraction(pixels, width, height, (x0, y0, x1, y1),
                          args.edges_threshold)
    print("frame-diff: %s: %d colours in the contents region, %.1f%% of it is edges"
          % (args.label, colours, edges))
    problems = []
    if args.min_colours is not None and colours < args.min_colours:
        problems.append("%d distinct colours in the region, wanted at least %d, so the "
                        "region is not drawing its contents"
                        % (colours, args.min_colours))
    if args.edges_min is not None and edges < args.edges_min:
        problems.append("%.1f%% of the contents region is edges, wanted at least %.1f%%, "
                        "so the surface is drawing no contents of its own"
                        % (edges, args.edges_min))
    if problems:
        print("frame-diff: FAILED: %s" % "; ".join(problems))
        return 1
    print("frame-diff: ok")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", help="the frame before the action")
    parser.add_argument("--after", help="the frame after it")
    parser.add_argument("--frame",
                        help="one frame, measured on its own for what its contents region draws")
    parser.add_argument("--region", help="x0,y0,x1,y1 in pixels")
    parser.add_argument("--label", default="the frame")
    parser.add_argument("--min-colours", type=int,
                        help="distinct colours the after frame must draw in the contents region")
    parser.add_argument("--contents-region",
                        help="where to count colours, as x0,y0,x1,y1; default the region")
    parser.add_argument("--inside-min", type=float)
    parser.add_argument("--inside-max", type=float)
    parser.add_argument("--outside-min", type=float)
    parser.add_argument("--outside-max", type=float)
    parser.add_argument("--edges-min", type=float,
                        help="percent of the contents region that must be edge pixels")
    parser.add_argument("--edges-threshold", type=int, default=14,
                        help="luma difference that counts as an edge (default 14)")
    args = parser.parse_args(argv)

    if args.frame:
        if args.before or args.after:
            print("frame-diff: --frame measures one frame on its own; drop --before and --after",
                  file=sys.stderr)
            return 2
        if (args.inside_min is not None or args.inside_max is not None
                or args.outside_min is not None or args.outside_max is not None):
            print("frame-diff: --frame has nothing to compare, so it takes no inside or "
                  "outside limits", file=sys.stderr)
            return 2
        return measure_frame(args)
    if not args.before or not args.after:
        print("frame-diff: two frames need --before and --after; one frame is --frame",
              file=sys.stderr)
        return 2
    if not args.region:
        print("frame-diff: --region is required for a before and after pair", file=sys.stderr)
        return 2

    try:
        x0, y0, x1, y1 = [int(value) for value in args.region.split(",")]
        width, height, before = read_frame(args.before)
        width_after, height_after, after = read_frame(args.after)
    except (OSError, ValueError) as error:
        print("frame-diff: cannot read the frames: %s" % error, file=sys.stderr)
        return 2
    if (width, height) != (width_after, height_after):
        print("frame-diff: the frames are different sizes: %dx%d and %dx%d"
              % (width, height, width_after, height_after), file=sys.stderr)
        return 2

    inside = outside = 0
    for x, y in changed_blocks(before, after, width, height):
        if x0 <= x < x1 and y0 <= y < y1:
            inside += 1
        else:
            outside += 1

    block = block_size(width)
    blocks_in = max(1, len(range(max(0, x0), min(width, x1), block))
                    * len(range(max(0, y0), min(height, y1), block)))
    blocks_out = max(1, len(range(0, width, block)) * len(range(0, height, block)) - blocks_in)
    inside_pct = 100.0 * inside / blocks_in
    outside_pct = 100.0 * outside / blocks_out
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
    edges = edge_fraction(after, width, height, (cx0, cy0, cx1, cy1),
                          args.edges_threshold)
    print("frame-diff: %s: %.1f%% of its own region changed, %.1f%% of the rest, "
          "%d colours in the contents region, %.1f%% of it is edges"
          % (args.label, inside_pct, outside_pct, colours, edges))

    problems = []
    inside_ok = True
    outside_ok = True
    if args.min_colours is not None and colours < args.min_colours:
        problems.append("%d distinct colours in the region, wanted at least %d, so the "
                        "region is not drawing its contents"
                        % (colours, args.min_colours))
        inside_ok = False
    if args.edges_min is not None and edges < args.edges_min:
        # Colours are not a test of contents on this desktop: the wallpaper is
        # colour-rich and a grid of icons is not. Run 255's Apps view was an
        # empty window with the wallpaper showing through it and measured
        # 51,265 colours, while the store window with its icons measured 2,250.
        # Edges are the difference: 0.6% for a smooth surface, 5.8% for a drawn
        # one. A window that lets the wallpaper through has no edges of its own.
        problems.append("%.1f%% of the contents region is edges, wanted at least %.1f%%, "
                        "so the surface is drawing no contents of its own"
                        % (edges, args.edges_min))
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
        # A region that did not change while the rest of the screen did is not
        # the same fault as a click that changed nothing at all, and the two are
        # indistinguishable from the exit code. Run 277's click opened the
        # control centre and the panel drew in the top-left corner: the region
        # under the button did not change, 11.3% of the rest did, and the run was
        # reported as "the item is not wired" for a menu that was wired and
        # misplaced. The numbers are already printed above; this line says what
        # they mean, so the log does not have to be interpreted to find out.
        if (not inside_ok and args.outside_max is not None
                and outside_pct > args.outside_max):
            print("frame-diff: something changed, but not in the region that was asked "
                  "for: %.1f%% of the rest of the screen, so what opened is elsewhere - "
                  "a panel in the wrong place, or a window under the click"
                  % outside_pct)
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
