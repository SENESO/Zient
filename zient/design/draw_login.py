#!/usr/bin/env python3
"""Drawings of Zient's login screen, before any of it is code.

Six stills at the size the machine runs at, 1280x800:

    login-picture.png    a person whose account has a picture
    login-initials.png   the same person with no picture: initials
    login-live.png       the live medium, where there is no person at all
    login-hint.png       the question mark open: the hint the person wrote
    login-failed.png     a wrong password, with the attempts left
    login-reset.png      the way back in

The layout is two anchors: the clock at the top, the person at the bottom, and
the wall sharp and untouched between them. Every number comes from one scale,
written once below. Nothing is placed by eye.

    zient/design/draw_login.py --out DIR
"""
import argparse
import pathlib

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
WALL = HERE.parent / "wallpaper-out" / "zient.png"
PORTRAIT = HERE / "avatar-sample.jpg"
FONTS = pathlib.Path.home() / ".local" / "share" / "fonts"

WIDTH, HEIGHT = 1280, 800

# One scale. Everything on the screen is a multiple of 8.
GRID = 8
MARGIN = 48                      # from the screen edges to the content
RADIUS = 8                       # fields and chips
FIELD_WIDTH = 224
FIELD_HEIGHT = 32
AVATAR = 50
STATUS_WIDTH, STATUS = 40, 32    # the status buttons, top right

CLOCK_TIME_TOP = 40              # Inter Medium 60
CLOCK_DATE_TOP = 116             # Inter Regular 15
STATUS_TOP = 40
AVATAR_TOP = 616
NAME_TOP = 672                   # Inter SemiBold 14
FIELD_TOP = 704
LINE_TOP = 744                   # the one line under the field, when there is one

TEXT = (239, 236, 230)
TEXT_SECONDARY = (176, 169, 158)
TEXT_FAINT = (140, 133, 124)
GOLD = (216, 166, 87)
WARNING = (224, 138, 120)
FIELD_FILL = (20, 17, 14, 205)
FIELD_BORDER = (255, 255, 255, 46)
CHIP_FILL = (20, 17, 14, 150)
CHIP_BORDER = (255, 255, 255, 34)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def wall():
    """The wallpaper, sharp and untouched. The wall is the point of the screen."""
    return Image.open(WALL).convert("RGB").resize((WIDTH, HEIGHT), Image.LANCZOS)


def centred(draw, text, y, face, fill):
    left, top, right, bottom = draw.textbbox((0, 0), text, font=face)
    draw.text(((WIDTH - (right - left)) / 2 - left, y - top), text, font=face, fill=fill)


def rounded(draw, box, radius, fill, border):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=1)


def clock(draw):
    centred(draw, "8:24", CLOCK_TIME_TOP, font("Inter-Medium.otf", 60), TEXT)
    centred(draw, "Wednesday, 23 December", CLOCK_DATE_TOP, font("Inter-Regular.otf", 15), TEXT_SECONDARY)


def dashed_rect(draw, box, colour, dash=4, gap=3):
    """A dashed outline: the mark that says "a control goes here, not the look"."""
    left, top, right, bottom = box
    for x in range(int(left), int(right), dash + gap):
        draw.line([x, top, min(x + dash, right), top], fill=colour, width=1)
        draw.line([x, bottom, min(x + dash, right), bottom], fill=colour, width=1)
    for y in range(int(top), int(bottom), dash + gap):
        draw.line([left, y, left, min(y + dash, bottom)], fill=colour, width=1)
        draw.line([right, y, right, min(y + dash, bottom)], fill=colour, width=1)


def placeholder(draw, box, label, size=8):
    dashed_rect(draw, box, (255, 255, 255, 90))
    face = font("Inter-Medium.otf", size)
    left, top, right, bottom = draw.textbbox((0, 0), label, font=face)
    x = box[0] + (box[2] - box[0] - (right - left)) / 2 - left
    y = box[1] + (box[3] - box[1] - (bottom - top)) / 2 - top
    draw.text((x, y), label, font=face, fill=(255, 255, 255, 130))


def status_row(draw):
    """Four slots, named. The real glyphs come from the image's icon theme."""
    labels = ("KEYB", "BATT", "WIFI", "PWR")
    x = WIDTH - MARGIN - STATUS_WIDTH
    for label in labels:
        placeholder(draw, [x, STATUS_TOP, x + STATUS_WIDTH, STATUS_TOP + STATUS], label)
        x -= STATUS_WIDTH + GRID


def avatar_picture(image, box):
    photo = Image.open(PORTRAIT).convert("RGB")
    side = min(photo.size)
    top = int(photo.size[1] * 0.06)
    photo = photo.crop(((photo.size[0] - side) // 2, top,
                        (photo.size[0] - side) // 2 + side, top + side)).resize((AVATAR * 4, AVATAR * 4), Image.LANCZOS)
    mask = Image.new("L", (AVATAR * 4, AVATAR * 4), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, AVATAR * 4 - 1, AVATAR * 4 - 1], fill=255)
    photo = photo.resize((AVATAR, AVATAR), Image.LANCZOS)
    mask = mask.resize((AVATAR, AVATAR), Image.LANCZOS)
    image.paste(photo, box, mask)
    ImageDraw.Draw(image).ellipse([box[0], box[1], box[0] + AVATAR - 1, box[1] + AVATAR - 1],
                                  outline=(255, 255, 255, 60), width=1)


def avatar_initials(draw, box, initials):
    draw.ellipse([box[0], box[1], box[0] + AVATAR - 1, box[1] + AVATAR - 1],
                 fill=(30, 25, 20), outline=(255, 255, 255, 60), width=1)
    face = font("Inter-Medium.otf", 18)
    left, top, right, bottom = draw.textbbox((0, 0), initials, font=face)
    draw.text((box[0] + (AVATAR - (right - left)) / 2 - left,
               box[1] + (AVATAR - (bottom - top)) / 2 - top), initials, font=face, fill=TEXT)


def field(draw, focused=False):
    x = (WIDTH - FIELD_WIDTH) // 2
    placeholder(draw, [x, FIELD_TOP, x + FIELD_WIDTH, FIELD_TOP + FIELD_HEIGHT], "password field", 9)


def question_button(draw, open_state=False):
    x = (WIDTH + FIELD_WIDTH) // 2 + GRID
    y = FIELD_TOP + (FIELD_HEIGHT - 24) / 2
    dashed_rect(draw, [x, y, x + 24, y + 24], (255, 255, 255, 90))
    face = font("Inter-Medium.otf", 11)
    left, top, right, bottom = draw.textbbox((0, 0), "?", font=face)
    draw.text((x + (24 - (right - left)) / 2 - left, y + (24 - (bottom - top)) / 2 - top),
              "?", font=face, fill=(255, 255, 255, 130))


def line_under_field(draw, text, colour=None):
    if text:
        centred(draw, text, LINE_TOP, font("Inter-Regular.otf", 12), colour or TEXT_SECONDARY)


def reset_card(draw, top):
    """The way back in. The rows are where the system's own buttons go."""
    width = 360
    height = 264
    x = (WIDTH - width) // 2
    rounded(draw, [x, top, x + width, top + height], 12, (22, 18, 15, 240), (255, 255, 255, 40))
    draw.text((x + 24, top + 24), "Reset password", font=font("Inter-SemiBold.otf", 18), fill=TEXT)
    draw.text((x + 24, top + 52), "To set a new password, prove the account is yours.",
              font=font("Inter-Regular.otf", 12), fill=TEXT_SECONDARY)
    y = top + 88
    for row in ("Use a recovery key", "Ask another administrator"):
        dashed_rect(draw, [x + 24, y, x + width - 24, y + 40], (255, 255, 255, 90))
        draw.text((x + 40, y + 13), row, font=font("Inter-Medium.otf", 13), fill=TEXT)
        y += 48
    draw.text((x + 24, top + height - 34), "Back to sign in", font=font("Inter-Regular.otf", 12), fill=TEXT_SECONDARY)


def note(draw):
    """Say on the drawing itself what it is, so it is never mistaken for the look."""
    draw.text((MARGIN, HEIGHT - 24),
              "layout drawing - every control here is a placeholder, not the final look",
              font=font("Inter-Regular.otf", 10), fill=(255, 255, 255, 120))


def draw_screen(kind, out):
    image = wall()
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    clock(draw)
    status_row(draw)

    if kind in ("picture", "hint", "failed"):
        avatar_picture(image, ((WIDTH - AVATAR) // 2, AVATAR_TOP))
        centred(draw, "Eslam Ashraf", NAME_TOP, font("Inter-SemiBold.otf", 14), TEXT)
    elif kind == "initials":
        avatar_initials(draw, ((WIDTH - AVATAR) // 2, AVATAR_TOP), "EA")
        centred(draw, "Eslam Ashraf", NAME_TOP, font("Inter-SemiBold.otf", 14), TEXT)
    elif kind == "live":
        # No person: no picture, no initials, no name. The session says what it is.
        centred(draw, "Live session", NAME_TOP + 2, font("Inter-Regular.otf", 14), TEXT_SECONDARY)
    elif kind != "reset":
        raise SystemExit("unknown kind: %s" % kind)

    if kind == "reset":
        reset_card(draw, 240)
    else:
        field(draw, focused=kind in ("picture", "failed"))
        question_button(draw, open_state=(kind == "hint"))
        if kind == "hint":
            line_under_field(draw, "Your hint: the name of my first school")
        elif kind == "failed":
            line_under_field(draw, "Wrong password. Two attempts left.", WARNING)

    note(draw)
    image = Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")
    image.save(out)
    print("wrote", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="zient/design/out")
    arguments = parser.parse_args()
    folder = pathlib.Path(arguments.out)
    folder.mkdir(parents=True, exist_ok=True)
    for kind in ("picture", "initials", "live", "hint", "failed", "reset"):
        draw_screen(kind, folder / ("login-%s.png" % kind))


if __name__ == "__main__":
    main()
