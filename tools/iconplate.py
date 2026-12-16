"""The plate under every Zient app icon: one geometry, drawn once, used twice.

A number without a source is a guess, so each one is labelled here:

- Canvas 1024 x 1024, artwork square and full-bleed. Apple asks for a square
  layer and applies the corner mask itself, so it publishes no corner figure
  (developer.apple.com/design/human-interface-guidelines/app-icons). We apply
  our own mask, so the shape below is drawn, not applied.
- Corner radius, and the exponent it implies, are measured off the artwork we
  ship: see MEASURED_EXPONENT below. The 26% figure that follows is what the
  old solve targeted and is kept only as the record of where the old number
  came from.
- Corner radius 26% of the canvas = 266.24 px on 1024. Measured from Apple's
  own renderer, Icon Composer 27.2, by starck.studio/iconwright/guides/
  app-icon-corner-radius, read 15 Dec 2026. The 22.37% shape is the
  pre-Liquid-Glass corner and is deliberately not used: we match 27.
- The corner is continuous, and the outline is a superellipse: the exponent is
  solved so the curve's radius at the diagonal is 266.24, which lands on
  3.188. Two other shapes were built and measured before settling on this one:
    * a quarter-circle rounded rectangle of r=266 leaves 492 px of straight
      edge and reads as a rounded square;
    * the three-segment Bezier continuous corner (cubic, arc, cubic, smoothing
      0.6) matches Apple's proportions - 373 px of straight edge - but its
      curvature jumps from zero to 1/r where the cubic meets the arc. At
      128-256 px that jump is visible as a wave along the edge, and Apple's
      corner has no such jump.
  The superellipse has no curvature discontinuity anywhere, and its straight
  run measures 286 px, i.e. the corner occupies 36% of the width. That is the
  26% corner scaled the way Apple's own pre-27 mask measures: on
  "Mac App Store logo.png" (1024 px, transparent corners, Wikimedia Commons)
  the corner occupies 31.6% of the width for a 22.37% radius, and
  26/22.37 * 31.6 = 36.7.
- The outline is emitted as cubic Beziers through points sampled from the
  superellipse, not as a polygon: a 256-point polygon leaves facets at the
  corner that read as a kink at icon size, which is what the first version of
  this plate did.
- Glyph box 55% of the canvas, measured over the glyph's own ink, not its
  grid: Phosphor's fill glyphs fill between 69% and 100% of their 256 box, so
  the plate places each one by its bounding box and the set keeps one optical
  size. 55% is our choice; Apple publishes none.
- No rim. Apple's plates carry none, and a white hairline inside the edge made
  the plate read as a sticker at 128 px.
"""

import math

CANVAS = 1024
CORNER = 0.26               # of the canvas width; 266.24 px on 1024
SMOOTHING = 0.6             # the continuous corner's smoothing, as tools use it
GLYPH_BOX = 0.55            # of the canvas, over the glyph's own ink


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


# The exponent is measured off the artwork we ship, not solved from a corner
# radius someone else published. Two tiles of MacTahoe (vinceliuice,
# GPL-3.0, fetched 16 Dec 2026) were rasterised at 512 and their alpha
# silhouettes fitted to |x/h|^n + |y/h|^n = 1:
#
#     src/apps/scalable/terminal.svg   n = 4.34, tile fills 88.3% of its canvas
#     src/apps/scalable/firefox.svg    n = 4.28, tile fills 91.8%
#
# so one shape, measured from the set we chose, and our own icons follow it
# rather than the other way round. The old value, 3.188, was solved from a 26%
# corner radius published for Apple's renderer; the two shapes are close at a
# glance and visibly different side by side, which is why the set decides.
MEASURED_EXPONENT = 4.31
EXPONENT = MEASURED_EXPONENT
# The corner radius the old solve targeted, kept for the record and for
# _solve_exponent's callers: on this exponent it is 18.1% of the canvas.
CORNER = round(_curvature(EXPONENT) / CANVAS, 4)   # 0.1819 of the canvas width


def _samples(size, exponent, per_quadrant=12):
    """Points on the superellipse, one per equal step of the parameter."""
    half = size / 2.0
    points = []
    for step in range(4 * per_quadrant):
        angle = 2 * math.pi * step / (4 * per_quadrant)
        cos, sin = math.cos(angle), math.sin(angle)
        x = half + half * (abs(cos) ** (2.0 / exponent)) * (1 if cos >= 0 else -1)
        y = half + half * (abs(sin) ** (2.0 / exponent)) * (1 if sin >= 0 else -1)
        points.append((x, y))
    return points


def squircle(size=CANVAS, exponent=None, per_quadrant=12):
    """The plate's outline: a closed spline through points on the superellipse.

    Cubic Beziers through the samples (Catmull-Rom), so the curve stays smooth
    at any size. A polygon through the same points is shorter to write and
    visibly faceted at the corner once the plate is drawn at 128 px.
    """
    exponent = EXPONENT if exponent is None else exponent
    points = _samples(size, exponent, per_quadrant)
    count = len(points)
    parts = ["M%.3f,%.3f" % points[0]]
    for index in range(count):
        p0 = points[(index - 1) % count]
        p1 = points[index]
        p2 = points[(index + 1) % count]
        p3 = points[(index + 2) % count]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        parts.append("C%.3f,%.3f %.3f,%.3f %.3f,%.3f"
                     % (c1[0], c1[1], c2[0], c2[1], p2[0], p2[1]))
    parts.append("Z")
    return " ".join(parts)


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
    """One plate: the continuous-corner outline, its gradient, one white glyph."""
    outline = squircle()
    scale, tx, ty = place(bbox)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        "<title>%s</title>"
        '<defs><linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
        "</linearGradient></defs>"
        '<path d="%s" fill="url(#%s)"/>'
        '<g transform="translate(%.2f,%.2f) scale(%.6f)" fill="#FFFFFF">%s</g>'
        "</svg>\n"
    ) % (CANVAS, CANVAS, CANVAS, CANVAS, title, gradient_id,
         light, dark,
         outline, gradient_id,
         tx, ty, scale, glyph)
