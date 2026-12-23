#!/usr/bin/env python3
"""Drawings of Zient's login screen, before any of it is code.

Three stills at the size the machine runs at, 1280x800:

    login-picture.png    a person whose account has a picture
    login-initials.png   the same person with no picture: initials
    login-live.png       the live medium, where there is no person at all

Every number here comes from one scale, written once at the top. Nothing is
placed by eye: the column is 360 wide and centred, the rhythm is the 8px grid,
and the weights follow the base's own surfaces so the screen does not look like
it arrived from another system.

    zient/design/draw_login.py --out DIR
"""
import argparse
import pathlib

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
WALL = HERE.parent / "wallpaper-out" / "zient.png"
PORTRAIT = HERE / "avatar-sample.jpg"
FONTS = pathlib.Path.home() / ".local" / "share" / "fonts"

WIDTH, HEIGHT = 1280, 800

# One scale. Everything on the screen is a multiple of 8.
GRID = 8
COLUMN = 360                     # the content column
RADIUS = 10                      # fields and cards
FIELD_HEIGHT = 44
AVATAR = 112
CHIP = 44

# The vertical rhythm, from the top of the screen.
CLOCK_TIME_TOP = 88
CLOCK_DATE_TOP = 140
AVATAR_TOP = 232
NAME_TOP = 376
FIELD_TOP = 440
ROW_TOP = 512

TEXT = (239, 236, 230)
TEXT_SECONDARY = (167, 160, 150)
TEXT_FAINT = (128, 122, 114)
GOLD = (216, 166, 87)
WARNING = (224, 138, 120)
FIELD_FILL = (18, 15, 12, 190)
FIELD_BORDER = (255, 255, 255, 31)
CHIP_FILL = (18, 15, 12, 150)
CHIP_BORDER = (255, 255, 255, 26)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def wall():
    """The wallpaper, sharp. It is our wall and the wall is the reason the screen
    exists, so it is not blurred: only a little darkening, so the edges of the
    frame sit down and the centre does the work."""
    image = Image.open(WALL).convert("RGB").resize((WIDTH, HEIGHT), Image.LANCZOS)
    shade = Image.new("RGB", (WIDTH, HEIGHT), (4, 4, 3))
    return Image.blend(image, shade, 0.10)


def scrim(image):
    """A local scrim under the person, the name and the field - not a full-screen
    blur. Enough contrast to read the type, with the wall still legible around
    it, which is the Windows behaviour he described rather than the Mac one."""
    height, width = HEIGHT, WIDTH
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).ellipse([width / 2 - 320, 90, width / 2 + 320, 620], fill=210)
    mask = mask.filter(ImageFilter.GaussianBlur(110))
    dark = Image.new("RGB", (width, height), (8, 7, 6))
    return Image.composite(dark, image, mask)


def centred(draw, text, y, face, fill):
    left, top, right, bottom = draw.textbbox((0, 0), text, font=face)
    draw.text(((WIDTH - (right - left)) / 2 - left, y - top), text, font=face, fill=fill)


def rounded(draw, box, radius, fill, border):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=1)


def chip(draw, x, y, label=None, glyph=None):
    rounded(draw, [x, y, x + CHIP, y + CHIP], RADIUS, CHIP_FILL, CHIP_BORDER)
    if label:
        face = font("Inter-Medium.otf", 14)
        left, top, right, bottom = draw.textbbox((0, 0), label, font=face)
        draw.text((x + (CHIP - (right - left)) / 2 - left, y + (CHIP - (bottom - top)) / 2 - top),
                  label, font=face, fill=TEXT_SECONDARY)
    if glyph:
        glyph(draw, x, y)


def keyboard_glyph(draw, x, y):
    # A keyboard: three rows of keys in a 22x14 box, drawn from the grid.
    left = x + (CHIP - 22) / 2
    top = y + (CHIP - 14) / 2
    draw.rounded_rectangle([left, top, left + 22, top + 14], radius=3, outline=TEXT_SECONDARY, width=1)
    for row in range(2):
        for column in range(4):
            cx = left + 3 + column * 5
            cy = top + 3 + row * 5
            draw.rectangle([cx, cy, cx + 2, cy + 2], fill=TEXT_SECONDARY)


def power_glyph(draw, x, y):
    cx, cy = x + CHIP / 2, y + CHIP / 2
    draw.arc([cx - 7, cy - 6, cx + 7, cy + 8], start=300, end=240, fill=TEXT_SECONDARY, width=1)
    draw.line([cx, cy - 9, cx, cy - 1], fill=TEXT_SECONDARY, width=1)


def avatar_picture(image, box):
    photo = Image.open(PORTRAIT).convert("RGB")
    # The portrait is a tall panel; the face is in its upper third, so the
    # square comes from there and the circle is filled with the person rather
    # than with the edge of a painting.
    side = min(photo.size)
    top = int(photo.size[1] * 0.06)
    photo = photo.crop(((photo.size[0] - side) // 2, top,
                        (photo.size[0] - side) // 2 + side, top + side)).resize((AVATAR * 2, AVATAR * 2), Image.LANCZOS)
    mask = Image.new("L", (AVATAR * 2, AVATAR * 2), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, AVATAR * 2 - 1, AVATAR * 2 - 1], fill=255)
    photo = photo.resize((AVATAR, AVATAR), Image.LANCZOS)
    mask = mask.resize((AVATAR, AVATAR), Image.LANCZOS)
    image.paste(photo, box, mask)
    # A hairline ring, so a pale picture does not bleed into the wall.
    ImageDraw.Draw(image).ellipse([box[0], box[1], box[0] + AVATAR - 1, box[1] + AVATAR - 1],
                                  outline=(255, 255, 255, 40), width=1)


def avatar_initials(draw, box, initials):
    draw.ellipse([box[0], box[1], box[0] + AVATAR - 1, box[1] + AVATAR - 1],
                 fill=(30, 25, 20), outline=(255, 255, 255, 34), width=1)
    face = font("Inter-Medium.otf", 40)
    left, top, right, bottom = draw.textbbox((0, 0), initials, font=face)
    draw.text((box[0] + (AVATAR - (right - left)) / 2 - left,
               box[1] + (AVATAR - (bottom - top)) / 2 - top), initials, font=face, fill=TEXT)


def field(draw, y, focused=False):
    x = (WIDTH - COLUMN) // 2
    rounded(draw, [x, y, x + COLUMN, y + FIELD_HEIGHT], RADIUS, FIELD_FILL,
            GOLD if focused else FIELD_BORDER)
    # The lock, at the left of the field, and the placeholder beside it.
    lx, ly = x + 20, y + FIELD_HEIGHT / 2
    draw.rounded_rectangle([lx, ly - 3, lx + 11, ly + 8], radius=2, outline=TEXT_FAINT, width=1)
    draw.arc([lx + 2, ly - 9, lx + 9, ly - 1], start=180, end=360, fill=TEXT_FAINT, width=1)
    face = font("Inter-Regular.otf", 15)
    draw.text((x + 44, y + (FIELD_HEIGHT - 20) / 2), "Password", font=face, fill=TEXT_FAINT)
    # The reveal control, at the right.
    ex, ey = x + COLUMN - 26, y + FIELD_HEIGHT / 2
    draw.ellipse([ex - 7, ey - 4, ex + 7, ey + 4], outline=TEXT_FAINT, width=1)
    draw.ellipse([ex - 2, ey - 2, ex + 2, ey + 2], fill=TEXT_FAINT)


def question_button(draw, y, open_state=False):
    """The way to the hint: a question mark beside the field."""
    x = (WIDTH + COLUMN) // 2 + 12
    box = [x, y + (FIELD_HEIGHT - 32) / 2, x + 32, y + (FIELD_HEIGHT - 32) / 2 + 32]
    draw.ellipse(box, fill=CHIP_FILL, outline=GOLD if open_state else CHIP_BORDER, width=1)
    face = font("Inter-Medium.otf", 16)
    left, top, right, bottom = draw.textbbox((0, 0), "?", font=face)
    draw.text((box[0] + (32 - (right - left)) / 2 - left, box[1] + (32 - (bottom - top)) / 2 - top),
              "?", font=face, fill=TEXT_SECONDARY)


def hint_panel(draw, y, hint):
    x = (WIDTH - COLUMN) // 2
    box = [x, y, x + COLUMN, y + 88]
    rounded(draw, box, RADIUS, FIELD_FILL, FIELD_BORDER)
    draw.text((x + 20, y + 16), "YOUR PASSWORD HINT", font=font("Inter-Medium.otf", 11), fill=TEXT_FAINT)
    draw.text((x + 20, y + 38), hint, font=font("Inter-Regular.otf", 16), fill=TEXT)
    draw.text((x + 20, y + 64), "Hide hint", font=font("Inter-Regular.otf", 12), fill=TEXT_SECONDARY)


def failure(draw, y, message, offer_reset):
    centred(draw, message, y, font("Inter-Regular.otf", 13), WARNING)
    if offer_reset:
        centred(draw, "Forgot password?", y + 26, font("Inter-Regular.otf", 13), TEXT_SECONDARY)


def reset_card(draw, top):
    """The way back in: what it takes to set a new password."""
    x = (WIDTH - COLUMN) // 2
    height = 300
    box = [x, top, x + COLUMN, top + height]
    rounded(draw, box, 14, (22, 18, 15, 235), (255, 255, 255, 36))
    draw.text((x + 24, top + 24), "Reset password", font=font("Inter-SemiBold.otf", 20), fill=TEXT)
    draw.text((x + 24, top + 56), "To set a new password, prove the account is yours.",
              font=font("Inter-Regular.otf", 13), fill=TEXT_SECONDARY)
    rows = ["Use a recovery key", "Ask another administrator"]
    y = top + 96
    for row in rows:
        rounded(draw, [x + 24, y, x + COLUMN - 24, y + 48], RADIUS, (255, 255, 255, 10), (255, 255, 255, 30))
        draw.text((x + 40, y + 15), row, font=font("Inter-Medium.otf", 15), fill=TEXT)
        # A chevron, because the row opens something rather than acting here.
        cx, cy = x + COLUMN - 48, y + 24
        draw.line([cx - 3, cy - 5, cx + 2, cy], fill=TEXT_SECONDARY, width=1)
        draw.line([cx + 2, cy, cx - 3, cy + 5], fill=TEXT_SECONDARY, width=1)
        y += 60
    draw.text((x + 24, top + height - 40), "Back to sign in", font=font("Inter-Regular.otf", 13), fill=TEXT_SECONDARY)


def clock(draw):
    centred(draw, "8:24", CLOCK_TIME_TOP, font("Inter-Medium.otf", 44), TEXT)
    centred(draw, "Wednesday, 23 December", CLOCK_DATE_TOP, font("Inter-Regular.otf", 15), TEXT_SECONDARY)


def controls(draw, y):
    # Keyboard layout and power, side by side, centred under the field.
    left = WIDTH / 2 - CHIP - GRID / 2
    chip(draw, left, y, glyph=keyboard_glyph)
    chip(draw, WIDTH / 2 + GRID / 2, y, glyph=power_glyph)


def draw_screen(kind, out, treatment="scrim"):
    image = wall()
    if treatment == "scrim":
        image = scrim(image)
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    clock(draw)

    if kind in ("picture", "hint", "failed"):
        avatar_picture(image, ((WIDTH - AVATAR) // 2, AVATAR_TOP))
        centred(draw, "Eslam Ashraf", NAME_TOP, font("Inter-SemiBold.otf", 26), TEXT)
    elif kind == "initials":
        avatar_initials(draw, ((WIDTH - AVATAR) // 2, AVATAR_TOP), "EA")
        centred(draw, "Eslam Ashraf", NAME_TOP, font("Inter-SemiBold.otf", 26), TEXT)
    elif kind == "live":
        # No person: no picture, no initials, no name. The session says what it
        # is, in the secondary voice, where a person's name would be.
        centred(draw, "Live session", 336, font("Inter-Regular.otf", 20), TEXT_SECONDARY)
    elif kind != "reset":
        raise SystemExit("unknown kind: %s" % kind)

    if kind == "hint":
        field(draw, FIELD_TOP)
        question_button(draw, FIELD_TOP, open_state=True)
        hint_panel(draw, FIELD_TOP + FIELD_HEIGHT + 16, "The name of my first school")
    elif kind == "failed":
        field(draw, FIELD_TOP, focused=True)
        failure(draw, FIELD_TOP + FIELD_HEIGHT + 12, "Wrong password. Two attempts left.", False)
        controls(draw, ROW_TOP + 56)
    elif kind == "reset":
        reset_card(draw, 250)
    else:
        field(draw, FIELD_TOP, focused=(kind == "picture"))
        question_button(draw, FIELD_TOP)
        controls(draw, ROW_TOP)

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
    # The same screen with nothing between the wall and the type, so he can pick.
    draw_screen("picture", folder / "login-picture-clear.png", treatment="clear")


if __name__ == "__main__":
    main()
