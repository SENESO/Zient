"""The plate under every Zient app icon: one geometry, drawn once, used twice.

A number without a source is a guess, so each one is labelled here:

- Canvas 1024 x 1024, artwork square and full-bleed. Apple asks for a square
  layer and applies the corner mask itself, so it publishes no corner figure
  (developer.apple.com/design/human-interface-guidelines/app-icons). We apply
  our own mask, so the shape below is drawn, not applied.
- Corner radius 26% of the canvas = 266.24 px on 1024. Measured from Apple's
  own renderer, Icon Composer 27.2, by starck.studio/iconwright/guides/
  app-icon-corner-radius, read 15 Dec 2026. The 22.37% shape is the
  pre-Liquid-Glass corner and is deliberately not used: we match 27.
- Continuous corner, not a quarter-circle: the outline is the superellipse
  |2x/c|^n + |2y/c|^n = 1. A superellipse has no single radius, so "26%" is
  pinned where the eye reads it, at the diagonal: its radius of curvature there
  is R(n) = sqrt(2) * (c/2) * 2**(-1/n) / (n - 1). R(2) = 512 (a circle),
  R(3) = 287.4, R(3.2) = 265.1, and EXPONENT is the n solved for R = 266.24.
- Glyph box 55% of the canvas, measured over the glyph's own ink, not its
  grid: Phosphor's fill glyphs fill between 69% and 100% of their 256 box, so
  the plate places each one by its bounding box and the set keeps one optical
  size. 55% is our choice; Apple publishes none.
- Rim: a white hairline, 4 px on 1024, at 18% opacity, just inside the edge.
  Our choice. Without it the plate reads flat where the gradient is darkest.
"""

import math

CANVAS = 1024
CORNER = 0.26               # of the canvas width; 266.24 px on 1024
GLYPH_BOX = 0.55            # of the canvas, over the glyph's own ink
RIM_WIDTH = 4.0             # canvas units
RIM_OPACITY = 0.18
STEPS = 256                 # polygon samples for the outline


def _curvature(exponent, half=CANVAS / 2.0):
    """Radius of curvature of the superellipse at its diagonal."""
    return math.sqrt(2.0) * half * 2.0 ** (-1.0 / exponent) / (exponent - 1.0)


def _solve_exponent(target):
    """The exponent whose diagonal curvature equals target. R falls as n rises."""
    low, high = 2.0001, 8.0
    for _ in range(200):
        middle = (low + high) / 2.0
        if _curvature(middle) > target:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


EXPONENT = round(_solve_exponent(CORNER * CANVAS), 3)   # 3.188


def squircle(size, exponent=None, steps=STEPS):
    """The plate's outline: a superellipse sampled into a closed path."""
    exponent = EXPONENT if exponent is None else exponent
    half = size / 2.0
    points = []
    for step in range(steps):
        angle = 2 * math.pi * step / steps
        cos, sin = math.cos(angle), math.sin(angle)
        x = half + half * (abs(cos) ** (2.0 / exponent)) * (1 if cos >= 0 else -1)
        y = half + half * (abs(sin) ** (2.0 / exponent)) * (1 if sin >= 0 else -1)
        points.append((x, y))
    return "M%.2f,%.2f " % points[0] + " ".join("L%.2f,%.2f" % p for p in points[1:]) + " Z"


def place(bbox, box=GLYPH_BOX, canvas=CANVAS):
    """Scale and offset that centre a glyph's ink in the glyph box.

    bbox is the glyph's ink in its own viewBox units: (x0, y0, x1, y1). Returns
    (scale, translate_x, translate_y) for a transform applied to the glyph.
    """
    x0, y0, x1, y1 = bbox
    width, height = x1 - x0, y1 - y0
    scale = (box * canvas) / max(width, height)
    return (scale,
            (canvas - width * scale) / 2.0 - x0 * scale,
            (canvas - height * scale) / 2.0 - y0 * scale)


def render(light, dark, glyph, bbox, title, gradient_id):
    """One plate: the superellipse, its gradient, its rim, one white glyph."""
    outline = squircle(CANVAS)
    scale, tx, ty = place(bbox)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        "<title>%s</title>"
        '<defs><linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
        "</linearGradient></defs>"
        '<path d="%s" fill="url(#%s)"/>'
        '<path d="%s" fill="none" stroke="#FFFFFF" stroke-opacity="%s" stroke-width="%s"/>'
        '<g transform="translate(%.2f,%.2f) scale(%.6f)" fill="#FFFFFF">%s</g>'
        "</svg>\n"
    ) % (CANVAS, CANVAS, CANVAS, CANVAS, title, gradient_id,
         light, dark,
         outline, gradient_id,
         outline, RIM_OPACITY, RIM_WIDTH,
         tx, ty, scale, glyph)
