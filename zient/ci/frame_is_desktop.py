#!/usr/bin/env python3
"""Is this frame a login screen or a desktop, or is it still booting?

    zient/ci/frame_is_desktop.py work/frame-std-600s.ppm   -> prints a verdict

This check reads words out of the frame with tesseract and nothing else. It does
not count colours and it does not look for panels. Run 119 showed why: the Zient
wallpaper alone has 8,393 distinct colours and no interface on it, and the
colour rule called that frame a desktop in all three boots of that run - our
greeter, Pop's own greeter, and the autologin photograph - while the screen had
nothing but the picture on it. A green run meant nothing.

What every screen we are trying to reach carries is a clock: our login screen
puts the time and the date in the top middle, and a COSMIC desktop puts the time
in its top panel. A wallpaper carries no readable time. So the rule is: a word
that reads as a clock (or a weekday or a month) in the top part of the frame. The
words that were read are printed with the verdict, so the line says what it saw.

No frame is a desktop because of its colours, its edges or its variety.
"""
import re
import subprocess
import sys

from PIL import Image

MIN_CONFIDENCE = 70
# A clock, as tesseract hands it back. It sometimes joins the meridiem to the
# digits ("1:24AM"), which run 152 showed: the login screen was drawn, the
# reading said no words at all, and the frame said "Thursday, December 31 /
# 1:24AM". Accept the joined form rather than calling a drawn screen undrawn.
CLOCK = re.compile(r"^\d{1,2}[:.]\d{2}\s*(?:[ap]\.?m\.?)?$", re.IGNORECASE)
DAYS = {
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun",
}
MONTHS = {
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
}
TOP_SHARE = 0.45  # the clock sits in the top part of both screens


def read_words(frame):
    """Every word tesseract is sure of, with where it sits."""
    try:
        done = subprocess.run(
            ["tesseract", frame, "-", "tsv"],
            capture_output=True, text=True,
        )
    except FileNotFoundError:
        raise SystemExit("frame_is_desktop: tesseract is not installed, so no frame can be read")
    if done.returncode != 0:
        raise SystemExit("frame_is_desktop: tesseract failed on %s: %s"
                         % (frame, (done.stderr or "").strip()))
    words = []
    for line in done.stdout.splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12:
            continue
        text = parts[11].strip()
        if not text:
            continue
        try:
            confidence = float(parts[10])
            top = int(parts[7])
            height = int(parts[9])
        except ValueError:
            continue
        if confidence < MIN_CONFIDENCE:
            continue
        words.append({"text": text, "confidence": confidence,
                      "top": top, "height": height})
    return words


def main():
    if len(sys.argv) != 2:
        print("usage: frame_is_desktop.py FRAME")
        return 2
    frame = sys.argv[1]
    with Image.open(frame) as image:
        height = image.size[1]
    words = read_words(frame)
    shown = " ".join(w["text"] for w in words[:24]) or "(none)"
    limit = height * TOP_SHARE
    clock = None
    for word in words:
        centre = word["top"] + word["height"] / 2.0
        if centre > limit:
            continue
        text = word["text"].strip(",.;")
        if CLOCK.match(text) or text.lower() in DAYS or text.lower() in MONTHS:
            clock = word
            break
    if clock is not None:
        print("desktop (read %r at y=%d of %d; words: %s)"
              % (clock["text"], clock["top"], height, shown))
        return 0
    if not words:
        print("not-yet (tesseract read no words at all out of this frame; a frame with "
              "visible text that reads as empty means the reading failed, not that the "
              "screen is blank - look at the frame itself)")
        return 0
    print("not-yet (no clock and no date read out of the frame; words: %s)" % shown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
