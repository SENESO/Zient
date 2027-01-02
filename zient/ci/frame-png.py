#!/usr/bin/env python3
"""Convert a PPM frame into the PNG that goes into the record.

    frame-png.py <in.ppm> <out.png>

The record branch is carried whole by every run that publishes to it: each job
fetches the branch tip, adds its run's directory and pushes. A run publishes
hundreds of frames, and at the full 24-bit size a greeter frame is about two
megabytes - so twenty runs of that is gigabytes, and a publish that should take
seconds took two hours in run 190 before the job was cut off.

These are screenshots of text and flat UI. A 128-colour palette keeps every word
readable - the checks that read frames run OCR on them - and takes a two-megabyte
frame to about a hundred kilobytes. The frame is not resized, so a reader who
counts pixels or measures a lit fraction gets the same numbers as before.
"""
import sys

from PIL import Image


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: frame-png.py <in.ppm> <out.png>", file=sys.stderr)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    image = Image.open(src)
    if image.mode not in ("RGB", "RGBA", "L"):
        image = image.convert("RGB")
    image.convert("P", palette=Image.ADAPTIVE, colors=128).save(dst, optimize=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
