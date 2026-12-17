#!/usr/bin/env python3
"""Find the bar's right-hand cluster in a frame, so a click can be aimed at it.

The capture photographs the control centre by clicking the button our bar draws
there, and the position came from the guest's journal: zient-menubar logs the
button's centre when it lays the bar out, the guest hands the two numbers to the
host, and the host clicks them. That works only while zient-menubar runs. It is
now disabled in favour of Unite, so nothing writes that line, status-geometry.txt
arrives empty, the host says "control centre at unknown" and no click happens -
which is why status-menu.png has been missing from every run.

So the position is read off the frame instead: the bar's right-hand cluster is
where the ink is, and ink is what this finds. It prints the cluster's extent and
its centre, and the caller decides what to do with them.

What it does not claim: that the cluster is the control centre. When our own
cluster draws nothing, the rightmost ink is the clock, and a click there opens
the calendar. The extent it prints is how a reader tells the two apart - a
cluster forty pixels wide is one icon, a cluster of a hundred and thirty is the
group - so the caller can name the frame for what it is.

The band is the bar row, four pixels down to forty, which clears the frame's top
edge and stops above the desktop. A column counts as ink when any pixel in the
band differs in luma from that column's own median by more than the threshold,
which is what keeps a bar gradient from reading as ink: the median follows the
gradient and only what is drawn on top of it stands out.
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


def ink_columns(width, height, pixels, top, bottom, threshold):
    """One flag per column: does anything stand out from that column's own median?"""
    ink = []
    for x in range(width):
        luma = []
        for y in range(max(0, top), min(height, bottom)):
            offset = (y * width + x) * 3
            luma.append((pixels[offset] + pixels[offset + 1] + pixels[offset + 2]) // 3)
        if not luma:
            ink.append(False)
            continue
        median = sorted(luma)[len(luma) // 2]
        ink.append(any(abs(value - median) > threshold for value in luma))
    return ink


def right_cluster(ink, max_gap):
    """The rightmost run of ink columns, allowing gaps of at most max_gap between marks."""
    x = len(ink) - 1
    while x >= 0 and not ink[x]:
        x -= 1
    if x < 0:
        return None
    right = left = x
    gap = 0
    while x >= 0:
        if ink[x]:
            left = x
            gap = 0
        else:
            gap += 1
            if gap > max_gap:
                break
        x -= 1
    return left, right


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("frame", help="a PPM the monitor wrote")
    parser.add_argument("--band", default="4,40", help="the bar row, as top,bottom (default 4,40)")
    parser.add_argument("--threshold", type=int, default=45,
                        help="luma difference that counts as ink (default 45)")
    # 26 is measured, not chosen: in run 266's desktop frame the gaps inside the
    # group are 20 and 25 pixels and the gap between the clock and the group is
    # 27. It is a knife edge, which is why the caller prints the extent it got.
    parser.add_argument("--max-gap", type=int, default=26,
                        help="pixels of empty bar allowed inside one cluster (default 26)")
    args = parser.parse_args(argv)

    try:
        top, bottom = [int(value) for value in args.band.split(",")]
        width, height, pixels = read_ppm(args.frame)
    except (OSError, ValueError) as error:
        print("bar-cluster: cannot read the frame: %s" % error, file=sys.stderr)
        return 2

    cluster = right_cluster(ink_columns(width, height, pixels, top, bottom, args.threshold),
                            args.max_gap)
    if cluster is None:
        print("bar-cluster: nothing is drawn in the bar row at all", file=sys.stderr)
        return 1
    left, right = cluster
    print("%d %d %d %d" % (left, right, (left + right) // 2, (top + bottom) // 2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
