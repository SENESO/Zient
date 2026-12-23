#!/usr/bin/env python3
"""Zient's wallpaper, drawn here.

A wall of carved hieroglyph columns: warm dark stone, real signs cut into it,
gold lying in the cuts so it catches the light on the side the light comes
from, and the far end of the wall left in shadow.

Parts, and where they come from:

  the signs   Noto Sans Egyptian Hieroglyphs, SIL Open Font License 1.1
              github.com/notofonts/egyptian-hieroglyphs  (zient/fonts/)
  the stone   Rock035 colour map, CC0 1.0, ambientCG
              ambientcg.com/view?id=Rock035  (zient/textures/)

Light, carving and composition are ours. Nothing is traced from a photograph.

    zient/wallpaper.py --out DIR        # writes zient.png and zient-2x.png

Same numbers in, same pixels out.
"""
import argparse
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
FONT_PATH = HERE / "fonts" / "NotoSansEgyptianHieroglyphs-Regular.ttf"
STONE_PATH = HERE / "textures" / "stone.jpg"

# The Egyptian Hieroglyphs block. These are the signs with a full body in the
# font, so a sign reads as a carved figure rather than as a thin outline.
SIGNS = ([chr(c) for c in range(0x13000, 0x1301E)] + [chr(c) for c in range(0x13020, 0x13040)]
         + [chr(c) for c in
            (0x13079, 0x13080, 0x1308B, 0x1309C, 0x130A7, 0x130B0, 0x130C0, 0x130D2,
             0x130E0, 0x130ED, 0x13100, 0x13113, 0x13124, 0x1313A, 0x13153, 0x13171,
             0x13190, 0x131A3, 0x131BC, 0x131CB, 0x131DB, 0x131F3, 0x13205, 0x13216,
             0x1322C, 0x1323F, 0x13250, 0x1325C, 0x1326E, 0x1327F, 0x13290, 0x132A2,
             0x132AA, 0x132BC, 0x132CB, 0x132D8, 0x132E8, 0x132F9, 0x13300, 0x1330B,
             0x1331A, 0x1332B, 0x1333C, 0x1334E, 0x1335C, 0x1336B, 0x1337D, 0x1338B,
             0x13399, 0x133A1, 0x133AF, 0x133C0, 0x133D1, 0x133E0, 0x133F0, 0x13401,
             0x1340D, 0x1341B, 0x1342F, 0x13435, 0x13440, 0x1344A)])

SEED = 20261222
COLUMNS = 10
CELL = 70
GAP = 0.6
PAD = 8
DIVIDER = 4

STONE = 45.0          # the stone's base value
TONE = 0.32           # how much the rock's own broad tone shows
RELIEF = 0.45         # its coarser relief
GOLD_LIT = (238, 186, 102)
GOLD_DIM = (26, 19, 10)
WARM = (1.10, 0.96, 0.82)

_sign_cache = {}


def sign_mask(character, box_w, box_h, body=0.82):
    """A sign as a filled shape: its outline, with its own enclosed body filled."""
    key = (character, box_w, box_h, body)
    if key in _sign_cache:
        return _sign_cache[key]
    font = ImageFont.truetype(str(FONT_PATH), int(box_h * 1.35))
    image = Image.new("L", (int(box_h * 2.0), int(box_h * 1.9)), 0)
    ImageDraw.Draw(image).text((box_h * 0.3, box_h * 0.2), character, font=font, fill=255)
    box = image.getbbox()
    if not box:
        _sign_cache[key] = None
        return None
    image = image.crop(box)
    width, height = image.size
    padded = Image.new("L", (width + 2, height + 2), 0)
    padded.paste(image, (1, 1))
    probe = padded.copy()
    ImageDraw.floodfill(probe, (0, 0), 128, thresh=8)
    inside = np.asarray(probe) == 0
    body_mask = np.asarray(padded).astype(np.float32) / 255.0
    body_mask = np.maximum(body_mask, inside.astype(np.float32) * body)
    image = Image.fromarray((np.clip(body_mask, 0, 1) * 255).astype(np.uint8)).crop((1, 1, width + 1, height + 1))
    scale = min(box_w / image.size[0], box_h / image.size[1])
    image = image.resize((max(1, int(image.size[0] * scale)), max(1, int(image.size[1] * scale))), Image.LANCZOS)
    _sign_cache[key] = image
    return image


def blur(array, radius):
    if radius <= 0:
        return array
    flat = Image.fromarray(np.clip(array * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(flat).astype(np.float32) / 255.0


def shift(array, dx, dy=0):
    out = np.zeros_like(array)
    height, width = array.shape
    xs0, xs1 = max(0, dx), min(width, width + dx)
    ys0, ys1 = max(0, dy), min(height, height + dy)
    out[ys0:ys1, xs0:xs1] = array[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out


def stone_field(width, height, supersample):
    """Warm dark stone: the rock's own tone and relief, its grain, and dust."""
    source = Image.open(STONE_PATH).convert("RGB")
    source_w, source_h = source.size
    randomiser = np.random.default_rng(SEED + 4)
    half = (width // 2, height // 2)
    texture = Image.new("RGB", (width, height))
    for column in range(2):
        for row in range(2):
            crop_w, crop_h = int(source_w * 0.62), int(source_h * 0.62)
            x = int(randomiser.integers(0, source_w - crop_w))
            y = int(randomiser.integers(0, source_h - crop_h))
            piece = source.crop((x, y, x + crop_w, y + crop_h)).resize(half, Image.BICUBIC)
            texture.paste(piece, (column * width // 2, row * height // 2))
    value = np.asarray(texture.convert("L")).astype(np.float32) / 255.0
    low, high = np.percentile(value, 2), np.percentile(value, 98)
    value = np.clip((value - low) / max(1e-6, high - low), 0, 1)
    mid = blur(value, 6 * supersample)
    relief = blur(value, 1.6 * supersample) - mid
    grain = value - blur(value, 1.0 * supersample)
    grain = np.clip(grain, -0.05, 0.05) / 0.05
    dust = blur(np.random.default_rng(SEED + 21).random((height, width)).astype(np.float32), 0.8 * supersample) - 0.5
    field = (mid - mid.mean()) * TONE + relief * RELIEF + grain * 0.30 + dust * 0.30
    base = STONE * (1.0 + field)
    return np.stack([base * WARM[0], base * WARM[1], base * WARM[2]], axis=-1)


def wall_profile(width, columns):
    """The seams between the blocks of the wall, and each block's own tint."""
    pitch = width / columns
    randomiser = np.random.default_rng(SEED + 5)
    profile = np.ones(width, np.float32)
    tint = np.ones(width, np.float32)
    for column in range(columns):
        x0 = int(column * pitch)
        tint[x0:int((column + 1) * pitch)] = randomiser.uniform(0.94, 1.06)
        if column:
            cut = DIVIDER
            profile[max(0, x0 - cut):x0] *= 0.40
            profile[max(0, x0 - cut - 3):max(0, x0 - cut)] *= 1.35
            profile[x0:x0 + 2] *= 0.72
    return blur(profile[None, :], 0.5)[0] * tint


def signs_mask(width, height, supersample):
    randomiser = np.random.default_rng(SEED)
    mask = Image.new("L", (width, height), 0)
    pitch = width / COLUMNS
    for column in range(COLUMNS):
        pad = PAD * supersample
        inner = pitch - 2 * pad
        y = -8 * supersample + randomiser.uniform(0, 4 * supersample)
        while y < height + 8 * supersample:
            character = SIGNS[int(randomiser.integers(len(SIGNS)))]
            cell = CELL * supersample * randomiser.uniform(0.92, 1.06)
            sign = sign_mask(character, int(inner * randomiser.uniform(0.80, 0.99)), int(cell * 0.95))
            if sign is not None:
                x = int(column * pitch + pad + (inner - sign.size[0]) / 2 + randomiser.uniform(-1, 1) * supersample)
                mask.paste(sign, (x, int(y + (cell - sign.size[1]) / 2)), sign)
            y += cell + GAP * supersample
    return np.asarray(mask).astype(np.float32) / 255.0


def draw(width, height, supersample=2):
    """One frame of the wall at (width, height), drawn larger and reduced."""
    inner_w, inner_h = width * supersample, height * supersample
    raw = signs_mask(inner_w, inner_h, supersample)

    yy, xx = np.mgrid[0:inner_h, 0:inner_w].astype(np.float32)
    u, v = xx / inner_w, yy / inner_h

    # One light, from the left edge, falling away across the wall and a little
    # towards the top and bottom.
    light = np.clip(1.0 - np.abs(u - 0.00) / 1.15, 0, 1) ** 0.95
    light *= 1.0 - 0.18 * ((v - 0.5) * 2) ** 2
    light = np.clip(light, 0, 1)

    image = stone_field(inner_w, inner_h, supersample) * wall_profile(inner_w, COLUMNS)[None, :, None]

    # The cut sits in the stone: a contact shadow just outside it.
    grown = np.asarray(Image.fromarray((raw * 255).astype(np.uint8))
                       .filter(ImageFilter.MaxFilter(5))).astype(np.float32) / 255.0
    contact = blur(np.clip(grown - raw, 0, 1), 1.2 * supersample)
    image = image * (1.0 - 0.45 * contact[..., None])

    cut = blur(raw, 0.5 * supersample)
    image = image * (1.0 - 0.55 * cut[..., None])

    # How far into the cut a pixel sits, measured from the wall that faces the
    # light: the right-hand wall, because the light comes from the left.
    depth = int(4.0 * supersample)
    near = np.zeros_like(raw)
    total = 0.0
    for step in range(1, depth + 1):
        weight = 1.0 - (step - 1) / float(depth)
        near += weight * np.clip(raw - shift(raw, -step), 0, 1)
        total += weight
    near = blur(np.clip(near / total * 1.15, 0, 1), 0.35 * supersample)

    away = np.zeros_like(raw)
    for step in range(1, int(1.8 * supersample) + 1):
        away += np.clip(raw - shift(raw, step), 0, 1)
    away = blur(np.clip(away, 0, 1), 0.35 * supersample)

    lit_gold = np.array(GOLD_LIT, np.float32)
    dim_gold = np.array(GOLD_DIM, np.float32)
    warmth = 0.85 + 0.30 * (np.asarray(Image.fromarray(
        (np.random.default_rng(SEED + 3).random((40, 64)) * 255).astype(np.uint8)
    ).resize((inner_w, inner_h), Image.BICUBIC)).astype(np.float32) / 255.0)
    t = light ** 1.10
    t = t * (0.62 + 0.38 * near)
    gold = dim_gold[None, None, :] + (lit_gold - dim_gold)[None, None, :] * t[..., None] * warmth[..., None]
    gold = gold * (1.0 - 0.35 * away[..., None])

    image = image * (1.0 - cut[..., None]) + gold * cut[..., None]

    # The far wall of each cut catches the light; the near wall keeps its shadow.
    edge = blur(np.clip(raw - np.asarray(Image.fromarray((raw * 255).astype(np.uint8))
                                         .filter(ImageFilter.MinFilter(3))).astype(np.float32) / 255.0, 0, 1), 0.4 * supersample)
    image = image * (1.0 - 0.55 * edge[..., None])
    image = image + (near * cut * 0.85 * light)[..., None] * np.array([1.0, 0.87, 0.62], np.float32)[None, None, :] * 150.0

    # The stone takes the raking light too.
    image = image * (0.52 + 0.92 * light[..., None])

    radius = np.sqrt(((u - 0.5) * 1.05) ** 2 + ((v - 0.5) * 0.95) ** 2)
    vignette = 1.0 - 0.44 * np.clip((radius - 0.30) / 0.72, 0, 1) ** 1.5
    image *= vignette[..., None]

    frame = Image.fromarray(np.clip(image, 0, 255).astype(np.uint8)).resize((width, height), Image.LANCZOS)
    pixels = np.asarray(frame).astype(np.float32)
    pixels += np.random.default_rng(SEED + 9).normal(0, 1.1, (height, width, 1))
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="zient/wallpaper-out")
    parser.add_argument("--name", default="zient")
    arguments = parser.parse_args()
    folder = pathlib.Path(arguments.out)
    folder.mkdir(parents=True, exist_ok=True)
    # The 1x frame is drawn twice its size and reduced, which is what keeps the
    # thin cuts clean. The 2x frame is drawn at its own size: it is already
    # twice the pixels, and drawing it at four times would be minutes of work
    # for detail nobody sees on a wall.
    for scale, suffix, supersample in ((1, "", 2), (2, "-2x", 1)):
        path = folder / ("%s%s.png" % (arguments.name, suffix))
        draw(1280 * scale, 800 * scale, supersample).save(path, optimize=True)
        print("wrote", path)


if __name__ == "__main__":
    main()
