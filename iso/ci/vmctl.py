#!/usr/bin/env python3
"""Drive a guest: start it, take pictures of it, click and type in it.

Every command here talks to QEMU's own control socket (QMP), so what it does to
the guest is what a person at the keyboard would do: a pointer that moves, a
button that clicks, keys that are pressed. That matters because the proof this
exists for is a photo of the installer being used, not a screenshot of a
rehearsal.

    vmctl.py start   --disk out/disk.img [--iso zient-installer.iso] --qmp SOCK --serial LOG
    vmctl.py shot    --qmp SOCK --out 1-welcome.png
    vmctl.py clicktext --qmp SOCK --text Next
    vmctl.py click   --qmp SOCK --x 512 --y 700
    vmctl.py type    --qmp SOCK --text "Zient User"
    vmctl.py key     --qmp SOCK --keys ret
    vmctl.py wait-text --qmp SOCK --text Done --timeout 1800
    vmctl.py ocr     --qmp SOCK
    vmctl.py quit    --qmp SOCK

Finding a button by its words rather than by a coordinate is what makes this
survive a layout change: the picture is read with tesseract, the word is found
where it actually is, and the click lands on it. A coordinate that was right
yesterday is a click into the void today, and a click into the void in an
installer is a run that hangs for forty minutes.

The pointer is absolute because the guest is started with a usb-tablet: without
one, QEMU's absolute coordinates do nothing and every click lands at the last
relative position.
"""

import argparse
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

ABS_MAX = 32767


# --- QMP ------------------------------------------------------------------
class QMP:
    """One connection to QEMU's control socket."""

    def __init__(self, path, timeout=60):
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socket.settimeout(timeout)
        self.socket.connect(path)
        self.handle = self.socket.makefile("rwb")
        self._read()                      # the greeting
        self.command("qmp_capabilities")

    def _read(self):
        while True:
            line = self.handle.readline()
            if not line:
                raise SystemExit("qmp: the socket closed")
            message = json.loads(line)
            if "event" in message:
                continue
            return message

    def command(self, name, **arguments):
        payload = {"execute": name}
        if arguments:
            payload["arguments"] = arguments
        self.handle.write((json.dumps(payload) + "\n").encode())
        self.handle.flush()
        reply = self._read()
        if "error" in reply:
            raise SystemExit("qmp %s: %s" % (name, reply["error"].get("desc", reply["error"])))
        return reply.get("return")

    def close(self):
        try:
            self.handle.close()
            self.socket.close()
        except OSError:
            pass


# --- pictures -------------------------------------------------------------
def read_ppm(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"P6"):
        raise SystemExit("%s is not a binary PPM" % path)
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
    return width, height, data[index:index + width * height * 3]


def write_png(path, width, height, pixels):
    def chunk(kind, body):
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF))
    stride = width * 3
    raw = b"".join(b"\x00" + pixels[row * stride:(row + 1) * stride] for row in range(height))
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6))
                     + chunk(b"IEND", b""))


def grab(qmp, ppm):
    """One frame from the guest's framebuffer, and how many colours it has."""
    Path(ppm).unlink(missing_ok=True)
    qmp.command("screendump", filename=str(ppm))
    deadline = time.time() + 20
    while time.time() < deadline and not Path(ppm).exists():
        time.sleep(0.2)
    if not Path(ppm).exists():
        raise SystemExit("the guest wrote no frame")
    # QEMU writes the file, then finishes it; a zero-length file is a race.
    while time.time() < deadline and Path(ppm).stat().st_size == 0:
        time.sleep(0.2)
    width, height, pixels = read_ppm(ppm)
    step = max(1, (width * height) // 4000)
    colours = len({pixels[i * 3:i * 3 + 3] for i in range(0, width * height, step)})
    return width, height, pixels, colours


# --- reading the screen ---------------------------------------------------
def ocr_words(png, psm="11"):
    """Every word tesseract can read in the picture, with where it is.

    psm 11 is "sparse text": a window with a button, a title and a body, none of
    them in a column. The default page-segmentation mode reads the installer's
    screens as prose and misses the buttons entirely.
    """
    if not shutil.which("tesseract"):
        raise SystemExit("tesseract is not installed: apt-get install tesseract-ocr")
    result = subprocess.run(["tesseract", str(png), "-", "--psm", psm, "tsv"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        return []
    words = []
    for line in result.stdout.splitlines()[1:]:
        fields = line.split("\t")
        if len(fields) < 12:
            continue
        try:
            left, top, width, height = (int(fields[6]), int(fields[7]),
                                        int(fields[8]), int(fields[9]))
            confidence = float(fields[10])
        except ValueError:
            continue
        text = fields[11].strip()
        if not text or confidence < 0:
            continue
        words.append({
            "text": text,
            "x": left + width // 2,
            "y": top + height // 2,
            "left": left, "top": top, "width": width, "height": height,
            "confidence": confidence,
        })
    return words


def find(words, wanted, nth=0):
    """The word on screen that matches, ignoring case and punctuation.

    Matched on the whole word, and on the start of it, because OCR reads "Next"
    as "Next" but a button labelled "Install now" is two words and a person
    would click either.
    """
    target = wanted.strip().lower()
    exact = [w for w in words if w["text"].strip().lower() == target]
    if not exact:
        exact = [w for w in words if target in w["text"].strip().lower()]
    if not exact:
        return None
    # Highest confidence first: the same word can appear in the body text and on
    # the button, and the button is the one that is crisp.
    exact.sort(key=lambda w: -w["confidence"])
    return exact[nth] if len(exact) > nth else None


# --- acting on the guest --------------------------------------------------
def move(qmp, x, y, width, height):
    ax = max(0, min(ABS_MAX, int(x / width * ABS_MAX)))
    ay = max(0, min(ABS_MAX, int(y / height * ABS_MAX)))
    qmp.command("input-send-event", events=[
        {"type": "abs", "data": {"axis": "x", "value": ax}},
        {"type": "abs", "data": {"axis": "y", "value": ay}},
    ])


def click_at(qmp, x, y, width, height, button="left"):
    # Every event is a tagged union, and qemu 10 wants the members nested under
    # "data": {"type": "abs", "data": {"axis": ...}} works and
    # {"type": "btn", "down": True} does not. Sent flat, qemu answers
    # "Parameter 'events[0].data' is missing" and the click never happens - which
    # is what stopped run 40 on the installer's first screen, after the installer
    # had finally drawn it.
    move(qmp, x, y, width, height)
    time.sleep(0.25)
    qmp.command("input-send-event", events=[{"type": "btn", "data": {"down": True, "button": button}}])
    time.sleep(0.12)
    qmp.command("input-send-event", events=[{"type": "btn", "data": {"down": False, "button": button}}])
    # Long enough for the toolkit to have seen the release on the button before
    # the pointer leaves it. Qt takes a press and a release on different widgets
    # as a drag, not a click, so parking too early silently swallows the press.
    time.sleep(0.5)
    # Park the pointer in the corner. A button under the pointer is drawn in its
    # hover state, and the next step reads the screen with tesseract: run 58 got
    # to the location page, left the pointer on Next, and could not read "Next"
    # for the next two minutes because the hovered label had gone dark on dark.
    # Parking it means no step ever reads a hovered button.
    move(qmp, 2, 2, width, height)


CHARS = {
    " ": "spc", ".": "dot", "-": "minus", "/": "slash", "'": "apostrophe",
    ",": "comma", ";": "semicolon", "=": "equal", "_": "shift-minus",
    ":": "shift-semicolon", "@": "shift-2", "!": "shift-1", "?": "shift-slash",
    "(": "shift-9", ")": "shift-0", "$": "shift-4", "*": "shift-8",
    "|": "shift-backslash", "{": "shift-bracketleft", "}": "shift-bracketright",
    "[": "bracketleft", "]": "bracketright", "<": "shift-comma", ">": "shift-dot",
    "+": "shift-equal", "\"": "shift-apostrophe", "%": "shift-5", "&": "shift-7",
    "#": "shift-3", "~": "shift-grave", "`": "grave", "^": "shift-6", "\\": "backslash",
}


def key_names(text):
    """The qcodes for one character, in the order they are pressed."""
    if text in CHARS:
        name = CHARS[text]
        return name.split("-") if "-" in name else [name]
    if text.isdigit():
        return [text]
    lowered = text.lower()
    if "a" <= lowered <= "z":
        return [lowered] if text.islower() else ["shift", lowered]
    raise SystemExit("vmctl: no key for %r" % text)


def type_text(qmp, text, delay=0.05):
    for character in text:
        qmp.command("send-key", keys=[{"type": "qcode", "data": name} for name in key_names(character)],
                    **{"hold-time": 60})
        time.sleep(delay)


# --- starting the guest ---------------------------------------------------
OVMF_CANDIDATES = [
    "/usr/share/OVMF/OVMF_CODE_4M.secboot.fd",
    "/usr/share/OVMF/OVMF_CODE_4M.fd",
    "/usr/share/OVMF/OVMF_CODE.secboot.fd",
    "/usr/share/OVMF/OVMF_CODE.fd",
    "/usr/share/qemu/OVMF.fd",
]


def start(args):
    for path in (args.qmp, args.serial):
        Path(path).unlink(missing_ok=True)

    command = ["qemu-system-x86_64",
               "-machine", "q35",
               "-accel", args.accel,
               "-cpu", "host" if args.accel == "kvm" else "max",
               "-smp", str(args.cpus),
               "-m", str(args.memory),
               # Standard VGA: this is the device screendump is written against.
               # A virtio-gpu scanout comes back blank through it, which looks
               # exactly like a guest that never booted.
               "-device", "VGA",
               "-display", "none",
               # Absolute pointer: without it every click is relative and lands
               # wherever the last one left the cursor. A q35 machine has no USB
               # bus of its own, so the controller is asked for by name - a
               # usb-tablet with nowhere to plug in is a qemu that exits before
               # it ever opens its control socket.
               "-device", "qemu-xhci,id=xhci",
               "-device", "usb-tablet,bus=xhci.0",
               "-netdev", "user,id=net0",
               "-device", "virtio-net-pci,netdev=net0",
               "-qmp", "unix:%s,server=on,wait=off" % args.qmp,
               "-serial", "file:%s" % args.serial,
               "-pidfile", args.pidfile]

    if args.uefi:
        code = next((p for p in OVMF_CANDIDATES if Path(p).exists()), None)
        if not code:
            raise SystemExit("no OVMF firmware found: apt-get install ovmf")
        variables = Path(args.qmp).with_suffix(".vars.fd")
        shutil.copy(Path(code).parent / "OVMF_VARS_4M.fd", variables)
        command += ["-drive", "if=pflash,format=raw,readonly=on,file=%s" % code,
                    "-drive", "if=pflash,format=raw,file=%s" % variables]

    for index, disk in enumerate(args.disk):
        command += ["-drive", "file=%s,format=raw,if=virtio,cache=writeback" % disk]
    if args.iso:
        command += ["-drive", "file=%s,media=cdrom,if=none,id=cd0" % args.iso,
                    "-device", "ide-cd,drive=cd0,bus=ide.0"]

    log = open(args.log, "wb")
    process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                               start_new_session=True)
    Path(args.pidfile).write_text(str(process.pid))

    # The socket file appearing is not the guest being up: qemu creates it and
    # can still exit on the next argument. What says the guest is up is a QMP
    # handshake that answers.
    deadline = time.time() + 60
    last = ""
    while time.time() < deadline:
        if process.poll() is not None:
            log.close()
            raise SystemExit("qemu exited: %s" % Path(args.log).read_text(errors="replace")[-2000:])
        if Path(args.qmp).exists():
            try:
                probe = QMP(args.qmp, timeout=10)
                probe.command("query-status")
                probe.close()
                print("guest started, pid %d, qmp %s" % (process.pid, args.qmp))
                return 0
            except (OSError, SystemExit) as error:
                last = str(error)
        time.sleep(0.5)
    log.close()
    raise SystemExit("qemu started but never answered on %s: %s" % (args.qmp, last))


# --- the commands ---------------------------------------------------------
def do_shot(qmp, args):
    ppm = str(Path(args.out).with_suffix(".ppm"))
    for attempt in range(1, args.retry + 1):
        if attempt > 1:
            time.sleep(args.wait)
        width, height, pixels, colours = grab(qmp, ppm)
        print("frame %dx%d, %d distinct colours (attempt %d)" % (width, height, colours, attempt))
        if colours >= args.min_colours or attempt == args.retry:
            write_png(args.out, width, height, pixels)
            Path(ppm).unlink(missing_ok=True)
            print(args.out)
            return 0 if colours >= args.min_colours else 1
    return 1


def do_probe(qmp, args):
    """Measure a rectangle of the screen: how many colours, and how bright.

    A ticked checkbox and an empty one are the same two colours of text to
    tesseract and different pixels to a camera: the tick is a light glyph in a
    dark square. This is what lets a step assert a control's state instead of
    assuming it.
    """
    ppm = "/tmp/vmctl-probe.ppm"
    width, height, pixels, _ = grab(qmp, ppm)
    Path(ppm).unlink(missing_ok=True)
    left, top = max(0, args.x), max(0, args.y)
    right, bottom = min(width, left + args.w), min(height, top + args.h)
    seen, brightest, total, count = set(), 0, 0, 0
    for y in range(top, bottom):
        row = y * width * 3
        for x in range(left, right):
            i = row + x * 3
            pixel = pixels[i:i + 3]
            seen.add(pixel)
            brightest = max(brightest, max(pixel))
            total += max(pixel)
            count += 1
    if not count:
        print("the rectangle is off the screen: the frame is %dx%d" % (width, height))
        return 1
    print("colours=%d brightest=%d mean=%.1f" % (len(seen), brightest, total / float(count)))
    return 0


def do_ocr(qmp, args):
    ppm = "/tmp/vmctl-ocr.ppm"
    width, height, pixels, colours = grab(qmp, ppm)
    png = "/tmp/vmctl-ocr.png"
    write_png(png, width, height, pixels)
    words = ocr_words(png, args.psm)
    print("%dx%d, %d colours, %d words" % (width, height, colours, len(words)))
    for word in sorted(words, key=lambda w: (w["top"], w["left"])):
        print("  %-28s at %4d,%4d conf %.0f" % (word["text"], word["x"], word["y"], word["confidence"]))
    return 0


def screen_words(words):
    """What the screen says, and roughly where: one page's fingerprint.

    Two different installer pages never have the same words in the same places,
    so a comparison of this before and after a click answers "did the page
    turn?" without needing a marker word for every page.
    """
    return tuple(sorted((w["text"].strip().lower(), w["x"] // 24, w["y"] // 24)
                        for w in words))


def do_clicktext(qmp, args):
    ppm = "/tmp/vmctl-find.ppm"
    png = "/tmp/vmctl-find.png"
    for attempt in range(1, args.retry + 1):
        width, height, pixels, colours = grab(qmp, ppm)
        write_png(png, width, height, pixels)
        words = ocr_words(png)
        hit = find(words, args.text, args.nth)
        if not hit:
            print("attempt %d: no %r on screen yet (%d words read)" % (attempt, args.text, len(words)))
            time.sleep(args.wait)
            continue
        if args.clicks < 2:
            # One press, no check: this is a click into a field, and a field
            # does not change the page's words. Only a page-turning press asks
            # for more than one.
            x, y = hit["x"] + args.dx, hit["y"] + args.dy
            print("found %r at %d,%d (conf %.0f); clicking %d,%d"
                  % (hit["text"], hit["x"], hit["y"], hit["confidence"], x, y))
            click_at(qmp, x, y, width, height)
            time.sleep(args.settle)
            return 0
        before = screen_words(words)
        for press in range(1, args.clicks + 1):
            x, y = hit["x"] + args.dx, hit["y"] + args.dy
            print("found %r at %d,%d (conf %.0f); clicking %d,%d%s"
                  % (hit["text"], hit["x"], hit["y"], hit["confidence"], x, y,
                     "" if press == 1 else " (press %d)" % press))
            click_at(qmp, x, y, width, height)
            time.sleep(args.settle)
            width, height, pixels, colours = grab(qmp, ppm)
            write_png(png, width, height, pixels)
            words = ocr_words(png)
            if screen_words(words) != before:
                print("the screen changed")
                return 0
            # The page did not turn. Two things do that, and both want another
            # press rather than a different approach:
            #
            # 1. The window was still settling when the picture was read. Run 57
            #    found "Next" at 998,619 and clicked it, but by then the window
            #    had grown 28 pixels and dropped 21, so the click landed 46
            #    pixels above the button - on the window background.
            # 2. The first click on a window that does not have the focus is
            #    spent giving it the focus. Run 57's buttons also never showed
            #    the default button's accent, which Qt only draws for an active
            #    window, and Enter did nothing either: nothing in that window had
            #    the keyboard.
            #
            # So read the screen again and press again where the word is now.
            hit = find(words, args.text, args.nth)
            if not hit:
                print("clicked %r and the screen did not change" % args.text)
                return 1
        print("clicked %r %d times and the screen never changed" % (args.text, args.clicks),
              file=sys.stderr)
        return 1
    print("never found %r on screen" % args.text, file=sys.stderr)
    return 1


def do_wait_text(qmp, args):
    ppm = "/tmp/vmctl-wait.ppm"
    png = "/tmp/vmctl-wait.png"
    deadline = time.time() + args.timeout
    while time.time() < deadline:
        try:
            width, height, pixels, colours = grab(qmp, ppm)
        except SystemExit:
            time.sleep(args.wait)
            continue
        if colours >= 12:
            write_png(png, width, height, pixels)
            hit = find(ocr_words(png), args.text)
            if hit:
                print("saw %r after %ds" % (hit["text"], int(args.timeout - (deadline - time.time()))))
                return 0
        time.sleep(args.wait)
    print("never saw %r within %ds" % (args.text, args.timeout), file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="vmctl", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_start = sub.add_parser("start", help="start a guest")
    p_start.add_argument("--disk", action="append", default=[])
    p_start.add_argument("--iso")
    p_start.add_argument("--qmp", required=True)
    p_start.add_argument("--serial", required=True)
    p_start.add_argument("--log", default="/tmp/vmctl-qemu.log")
    p_start.add_argument("--pidfile", default="/tmp/vmctl-qemu.pid")
    p_start.add_argument("--memory", type=int, default=4096)
    p_start.add_argument("--cpus", type=int, default=2)
    p_start.add_argument("--accel", default="kvm")
    p_start.add_argument("--uefi", action="store_true", default=True)
    p_start.add_argument("--no-uefi", dest="uefi", action="store_false")

    p_shot = sub.add_parser("shot", help="photograph the guest")
    p_shot.add_argument("--qmp", required=True)
    p_shot.add_argument("--out", required=True)
    p_shot.add_argument("--retry", type=int, default=1)
    p_shot.add_argument("--wait", type=int, default=5)
    p_shot.add_argument("--min-colours", type=int, default=24)

    p_probe = sub.add_parser("probe", help="measure a rectangle of the screen")
    p_probe.add_argument("--qmp", required=True)
    p_probe.add_argument("--x", type=int, required=True)
    p_probe.add_argument("--y", type=int, required=True)
    p_probe.add_argument("--w", type=int, default=16)
    p_probe.add_argument("--h", type=int, default=16)

    p_ocr = sub.add_parser("ocr", help="read every word on screen")
    p_ocr.add_argument("--qmp", required=True)
    p_ocr.add_argument("--psm", default="11")

    p_click = sub.add_parser("click", help="click at a pixel")
    p_click.add_argument("--qmp", required=True)
    p_click.add_argument("--x", type=int, required=True)
    p_click.add_argument("--y", type=int, required=True)

    p_ct = sub.add_parser("clicktext", help="click the word")
    p_ct.add_argument("--qmp", required=True)
    p_ct.add_argument("--text", required=True)
    p_ct.add_argument("--dx", type=int, default=0)
    p_ct.add_argument("--dy", type=int, default=0)
    p_ct.add_argument("--nth", type=int, default=0)
    p_ct.add_argument("--retry", type=int, default=12)
    p_ct.add_argument("--wait", type=int, default=5)
    p_ct.add_argument("--settle", type=float, default=1.5)
    # --clicks 1 is one press and no check, for a click into a field: a field
    # does not change what is on screen. --clicks N turns the page, and presses
    # again where the word has moved if the page did not turn.
    p_ct.add_argument("--clicks", type=int, default=1)

    p_type = sub.add_parser("type", help="type a string")
    p_type.add_argument("--qmp", required=True)
    p_type.add_argument("--text", required=True)

    p_key = sub.add_parser("key", help="press keys")
    p_key.add_argument("--qmp", required=True)
    p_key.add_argument("--keys", required=True)

    p_wait = sub.add_parser("wait-text", help="wait until a word is on screen")
    p_wait.add_argument("--qmp", required=True)
    p_wait.add_argument("--text", required=True)
    p_wait.add_argument("--timeout", type=int, default=600)
    p_wait.add_argument("--wait", type=int, default=5)

    p_quit = sub.add_parser("quit", help="shut the guest down")
    p_quit.add_argument("--qmp", required=True)

    args = parser.parse_args(argv)
    if args.command == "start":
        return start(args)

    if args.command == "quit":
        qmp = QMP(args.qmp)
        try:
            qmp.command("quit")
        except SystemExit:
            pass
        qmp.close()
        return 0

    qmp = QMP(args.qmp)
    try:
        if args.command == "shot":
            return do_shot(qmp, args)
        if args.command == "ocr":
            return do_ocr(qmp, args)
        if args.command == "probe":
            return do_probe(qmp, args)
        if args.command == "clicktext":
            return do_clicktext(qmp, args)
        if args.command == "wait-text":
            return do_wait_text(qmp, args)
        if args.command == "click":
            ppm = "/tmp/vmctl-size.ppm"
            width, height, _, _ = grab(qmp, ppm)
            click_at(qmp, args.x, args.y, width, height)
            print("clicked %d,%d of %dx%d" % (args.x, args.y, width, height))
            return 0
        if args.command == "type":
            type_text(qmp, args.text)
            print("typed %d characters" % len(args.text))
            return 0
        if args.command == "key":
            keys = [{"type": "qcode", "data": name} for name in args.keys.split(",")]
            qmp.command("send-key", keys=keys, **{"hold-time": 60})
            print("pressed %s" % args.keys)
            return 0
    finally:
        qmp.close()
    return 2


if __name__ == "__main__":
    sys.exit(main())
