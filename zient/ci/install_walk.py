#!/usr/bin/env python3
"""Walk Pop's installer to the end without a person, over QMP.

The installer is a GTK application and has no unattended mode that this tree
knows of, so it is driven the way a person drives it: look at the screen, find
the button, click it, look again. The looking is OCR of the frame the run already
takes; the clicking is QMP input events against the usb-tablet the harness
attaches, which is why the coordinates are absolute.

Every step is written to the log with what was seen and what was clicked, so the
run reads as a record rather than a claim. Nothing here guesses a layout: if a
page is not recognised, it says so and stops, and the frame stays on disk for a
person to read.
"""

import json
import os
import socket
import subprocess
import sys
import time

# In the order they are tried. The first page the installer shows is the language
# list, whose button says Select; the disk page says Erase and Install; the last
# page says Restart.
WANTED = [
    "Erase and Install",
    "Clean Install",
    "Erase and install",
    "Restart",
    "Select",
    "Continue",
    "Next",
]

# Words that mean the installer has finished with the disk.
DONE_WORDS = ["Installation complete", "Installation Complete", "Restart"]


class Qmp:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(30)
        self.sock.connect(path)
        self.file = self.sock.makefile("rwb", buffering=0)
        json.loads(self.file.readline())  # greeting
        self.cmd("qmp_capabilities")

    def cmd(self, name, args=None):
        message = {"execute": name}
        if args:
            message["arguments"] = args
        self.file.write((json.dumps(message) + "\n").encode())
        reply = json.loads(self.file.readline())
        if "error" in reply:
            raise RuntimeError(f"{name}: {reply['error']}")
        return reply

    def screendump(self, path):
        self.cmd("screendump", {"filename": path})

    def click(self, x, y, width, height):
        # QMP's absolute axes run 0..32767 whatever the screen size, so a pixel
        # coordinate sent raw lands within a few pixels of the top-left corner.
        # Run 71 clicked 'Select' 109 times and never advanced a page: every one
        # of those clicks went to the corner.
        ax = int(x * 32767 / width)
        ay = int(y * 32767 / height)
        self.cmd(
            "input-send-event",
            {
                "events": [
                    {"type": "abs", "data": {"axis": "x", "value": ax}},
                    {"type": "abs", "data": {"axis": "y", "value": ay}},
                ]
            },
        )
        for down in (True, False):
            self.cmd(
                "input-send-event",
                {"events": [{"type": "btn", "data": {"down": down, "button": "left"}}]},
            )
            time.sleep(0.1)


def ocr_words(png):
    """Return [(text, left, top, width, height)] from tesseract's tsv output."""
    out = subprocess.run(
        ["tesseract", png, "-", "tsv"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    words = []
    for line in out.stdout.splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12:
            continue
        text = parts[11].strip()
        if not text:
            continue
        try:
            left, top, width, height = (int(parts[6]), int(parts[7]), int(parts[8]), int(parts[9]))
        except ValueError:
            continue
        words.append((text, left, top, width, height))
    return words


def frame_size(png):
    from PIL import Image

    with Image.open(png) as picture:
        return picture.size

def find(words, phrase):
    """Every place a phrase appears, lowest on the screen first.

    The word on a button and the same word in a title are not the same target:
    run 71 wanted the Select button and clicked the "Select a Language" title.
    A button sits at the bottom of a page, so the lowest match wins.
    """
    wanted = phrase.lower().split()
    found = []
    for i in range(len(words)):
        run = words[i:i + len(wanted)]
        if len(run) != len(wanted):
            continue
        if [w[0].lower().strip(".,:") for w in run] != wanted:
            continue
        tops = [w[2] for w in run]
        if max(tops) - min(tops) > 12:
            continue
        left = min(w[1] for w in run)
        top = min(w[2] for w in run)
        right = max(w[1] + w[3] for w in run)
        bottom = max(w[2] + w[4] for w in run)
        found.append(((left + right) // 2, (top + bottom) // 2))
    found.sort(key=lambda spot: spot[1], reverse=True)
    return found


def main():
    socket_path = sys.argv[1]
    work = sys.argv[2]
    rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    os.makedirs(work, exist_ok=True)
    qmp = Qmp(socket_path)
    log = open(os.path.join(work, "install-walk.txt"), "a", buffering=1)

    def say(text):
        print(text, flush=True)
        log.write(text + "\n")

    installed = False
    misses = 0
    clicked = 0
    tried = set()
    for step in range(rounds):
        ppm = os.path.join(work, f"walk-{step:03d}.ppm")
        png = os.path.join(work, f"walk-{step:03d}.png")
        try:
            qmp.screendump(ppm)
        except Exception as err:  # noqa: BLE001 - the run should say why, not crash
            say(f"step {step}: screendump failed: {err}")
            return 1
        subprocess.run(
            ["python3", "-c", "import sys; from PIL import Image; Image.open(sys.argv[1]).save(sys.argv[2])", ppm, png],
            check=False,
        )
        if not os.path.exists(png):
            say(f"step {step}: no picture from {ppm}")
            return 1
        words = ocr_words(png)
        seen = " ".join(w[0] for w in words)[:400]
        say(f"step {step}: saw: {seen}")
        if any(done.lower() in seen.lower() for done in DONE_WORDS):
            installed = True
        target = None
        for phrase in WANTED:
            spots = [spot for spot in find(words, phrase) if spot not in tried]
            if spots:
                target = (phrase, spots[0])
                break
        if not target:
            # Two different silences, and they need different patience. Before the
            # first click the machine is still booting: run 70's walker gave up
            # after five minutes of text console and never saw the installer at
            # all. After a click the installer is working, which under emulation
            # can be half an hour of progress bars with nothing to press.
            misses += 1
            limit = 45 if clicked == 0 else 150
            say(f"step {step}: nothing to click ({misses} in a row, limit {limit}); the frame is {png}")
            if misses >= limit:
                return 2 if not installed else 0
            time.sleep(20)
            continue
        misses = 0
        clicked += 1
        phrase, (x, y) = target
        width, height = frame_size(png)
        say(f"step {step}: clicking {phrase!r} at {x},{y} of {width}x{height}")
        qmp.click(x, y, width, height)
        # A click that changes nothing means the target was wrong: run 72 clicked
        # the words "Select a Language" ninety-three times and the page never
        # moved. So the frame after the click is compared with the one before it,
        # and a spot that changed nothing is not tried again.
        time.sleep(3)
        after_ppm = os.path.join(work, f"walk-{step:03d}-after.ppm")
        after_png = os.path.join(work, f"walk-{step:03d}-after.png")
        try:
            qmp.screendump(after_ppm)
            subprocess.run(
                ["python3", "-c", "import sys; from PIL import Image; Image.open(sys.argv[1]).save(sys.argv[2])", after_ppm, after_png],
                check=False,
            )
            after_words = ocr_words(after_png) if os.path.exists(after_png) else []
            after_seen = " ".join(w[0] for w in after_words)
            if after_seen == seen:
                say(f"step {step}: the click changed nothing, so {phrase!r} at {x},{y} is not the button")
                tried.add((x, y))
            else:
                say(f"step {step}: the page changed after the click")
                tried.clear()
        except Exception as err:  # noqa: BLE001
            say(f"step {step}: could not check the click: {err}")
        if phrase.lower().startswith("restart"):
            say("step: clicked restart, the installer is done")
            return 0
        time.sleep(20)
    say("walk: ran out of rounds without reaching the end")
    return 3


if __name__ == "__main__":
    sys.exit(main())
