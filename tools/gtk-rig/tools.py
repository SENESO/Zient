#!/usr/bin/env python3
"""Compare two render directories, and build contact sheets.

    python3 tools.py compare DIR_A DIR_B [--threshold 8]
        For every shot present in both: identical, or the share of pixels that
        moved by more than --threshold levels, the mean absolute difference and
        the bounding box of everything that changed. Exit code 1 if any shot
        differs, so a stylesheet change can gate a script.

    python3 tools.py contact DIR [--mode light] [--out DIR]
        One sheet per mode: every shot, its filename underneath, so the whole
        state is visible at once. The individual PNGs stay the evidence.

    python3 tools.py probe IMAGE x,y [x,y ...]
        Print the colour at each point, in #RRGGBB and in levels.
"""
import argparse, glob, os, sys
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

FONT_CANDIDATES = [
    os.path.expanduser("~/.local/share/fonts/Inter-Regular.otf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def font(size):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def hexat(img, xy):
    px = img.convert("RGB").getpixel(xy)
    return "#%02X%02X%02X" % px, px


def compare(a_dir, b_dir, threshold):
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(a_dir, "*.png")))
    rows, differing = [], 0
    for name in names:
        pa, pb = os.path.join(a_dir, name), os.path.join(b_dir, name)
        if not os.path.exists(pb):
            rows.append((name, "only in A", "", "", ""))
            differing += 1
            continue
        if open(pa, "rb").read() == open(pb, "rb").read():
            rows.append((name, "identical", "0.00%", "0.00", "-"))
            continue
        ia, ib = Image.open(pa).convert("RGB"), Image.open(pb).convert("RGB")
        if ia.size != ib.size:
            rows.append((name, "size %s vs %s" % (ia.size, ib.size), "", "", ""))
            differing += 1
            continue
        diff = ImageChops.difference(ia, ib)
        stat = ImageStat.Stat(diff)
        mean = sum(stat.mean) / 3.0
        mask = diff.convert("L").point(lambda v: 255 if v > threshold else 0)
        moved = sum(1 for v in mask.getdata() if v) / float(ia.size[0] * ia.size[1])
        box = mask.getbbox()
        verdict = "same" if moved == 0 else "changed"
        if moved:
            differing += 1
        rows.append((name, verdict, "%.3f%%" % (moved * 100), "%.2f" % mean,
                     "%d,%d %dx%d" % (box[0], box[1], box[2] - box[0], box[3] - box[1]) if box else "-"))
    for name in sorted(os.path.basename(p) for p in glob.glob(os.path.join(b_dir, "*.png"))):
        if not os.path.exists(os.path.join(a_dir, name)):
            rows.append((name, "only in B", "", "", ""))
            differing += 1
    w = max(len(r[0]) for r in rows) + 2
    print("%-*s %-10s %8s %6s  %s" % (w, "shot", "verdict", "moved", "mean", "changed box (x,y wxh)"))
    print("-" * (w + 48))
    for r in rows:
        print("%-*s %-10s %8s %6s  %s" % (w, r[0], r[1], r[2], r[3], r[4]))
    print("\n%d of %d shots differ" % (differing, len(rows)))
    return 1 if differing else 0


def contact(directory, mode, out_dir, cols, thumb_w):
    files = sorted(glob.glob(os.path.join(directory, "%s-*.png" % mode)))
    if not files:
        print("no shots for mode", mode)
        return 1
    ims = [(os.path.basename(f), Image.open(f).convert("RGB")) for f in files]
    ratio = thumb_w / float(ims[0][1].size[0])
    th = int(ims[0][1].size[1] * ratio)
    pad, cap = 12, 26
    rows = (len(ims) + cols - 1) // cols
    W = cols * thumb_w + (cols + 1) * pad
    H = rows * (th + cap) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    f = font(15)
    for i, (name, im) in enumerate(ims):
        c, r = i % cols, i // cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (th + cap + pad)
        sheet.paste(im.resize((thumb_w, th), Image.LANCZOS), (x, y))
        draw.text((x + 2, y + th + 5), name, fill=(226, 226, 232), font=f)
    out = os.path.join(out_dir, "contact-%s.png" % mode)
    sheet.save(out)
    print("CONTACT", out, sheet.size)
    return 0


def probe(image, points):
    im = Image.open(image)
    for p in points:
        x, y = [int(v) for v in p.split(",")]
        h, rgb = hexat(im, (x, y))
        print("%-42s (%4d,%4d) %s  rgb%s" % (os.path.basename(image), x, y, h, rgb))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compare")
    c.add_argument("a"); c.add_argument("b")
    c.add_argument("--threshold", type=int, default=8)
    s = sub.add_parser("contact")
    s.add_argument("dir"); s.add_argument("--mode", default="light")
    s.add_argument("--out", default=None); s.add_argument("--cols", type=int, default=3)
    s.add_argument("--thumb-width", type=int, default=760)
    p = sub.add_parser("probe")
    p.add_argument("image"); p.add_argument("points", nargs="+")
    a = ap.parse_args()
    if a.cmd == "compare":
        sys.exit(compare(a.a, a.b, a.threshold))
    if a.cmd == "contact":
        sys.exit(contact(a.dir, a.mode, a.out or a.dir, a.cols, a.thumb_width))
    if a.cmd == "probe":
        probe(a.image, a.points)


if __name__ == "__main__":
    main()
