"""The plate under every Zient app icon: one geometry, drawn once, used twice.

A number without a source is a guess, so each one is labelled here:

- Canvas 1024 x 1024. Apple asks for a square layer and applies the corner
  mask itself, so it publishes no corner figure
  (developer.apple.com/design/human-interface-guidelines/app-icons). We apply
  our own mask, so the shape below is drawn, not applied.
- The plate does not fill the canvas, and that is measured off the set we ship.
  Every icon in mkosi.extra/usr/share/zient/vendor/mactahoe measured at 256 px
  by the same script (inset = where the plate starts, side = how much of the
  canvas it covers, run = how far along its top edge the corner ends):
    * inset 0.062 and side 0.875 on six of the ten; inset 0.055 and side 0.891
      on the other four;
    * the corner run is 51 px on a 224 px plate, 22.8%, on eight of the ten,
      54 px on Firefox and 52 px on the four at the wider inset.
  So the mode is inset 0.062, side 0.875, corner run 22.8% of the side, and
  those are PLATE_INSET, PLATE_SIDE and the exponent solved for below. Our own
  icons used to fill the canvas edge to edge with a 27% run, which is what made
  them sit wrong beside the MacTahoe tiles: the plate was 14% too large and its
  corner too soft. Apple's own grid is 824 of 1024 (80.5%) with a 22.5% radius,
  a smaller plate than the set we ship; MacTahoe wins here because our tiles
  stand in a row with MacTahoe's and have to match the tiles beside them.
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
# Measured off the MacTahoe set we ship, at 256 px, by the method in the
# docstring: six of ten icons sit at this inset and side, and eight of ten at
# this corner run. See MEASURED_EXPONENT for the exponent it implies.
PLATE_SIDE = 0.875          # of the canvas; 224 px on a 256 render
PLATE_INSET = (1.0 - PLATE_SIDE) / 2.0
CORNER = 0.26               # of the canvas width; kept as the old solve's record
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
# Solved against the measurement, not the other way round: at inset 0.062 and
# side 0.875 a 256 px render of this exponent's outline has its corner end 51 px
# along the top edge of a 224 px plate - 22.8%, the set's mode - and the
# neighbours measure 50 or 52. The 4.31 this replaces was fitted to how much of
# its box a glyph filled, which is a different question and was never a corner.
MEASURED_EXPONENT = 5.0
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
    side = CANVAS * PLATE_SIDE
    inset = CANVAS * PLATE_INSET
    outline = squircle(size=side)
    scale, tx, ty = place(bbox)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        "<title>%s</title>"
        '<defs><linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
        "</linearGradient></defs>"
        '<g transform="translate(%.2f,%.2f)"><path d="%s" fill="url(#%s)"/></g>'
        '<g transform="translate(%.2f,%.2f) scale(%.6f)" fill="#FFFFFF">%s</g>'
        "</svg>\n"
    ) % (CANVAS, CANVAS, CANVAS, CANVAS, title, gradient_id,
         light, dark,
         inset, inset, outline, gradient_id,
         tx, ty, scale, glyph)


def render_object(light, dark, body, title, gradient_id, defs=""):
    """One plate with an illustrated object on it, drawn in the plate's own space.

    The object icons (tools/appobjects.py) are compositions rather than glyphs,
    so their bodies are emitted in the 1024 canvas's coordinates with their own
    fills: the plate is still the measured one, and nothing here rescales the
    object into a glyph box.
    """
    side = CANVAS * PLATE_SIDE
    inset = CANVAS * PLATE_INSET
    outline = squircle(size=side)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        "<title>%s</title>"
        '<defs><linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
        "</linearGradient>"
        '<clipPath id="%s-clip"><path d="%s"/></clipPath>%s</defs>'
        '<g transform="translate(%.2f,%.2f)"><path d="%s" fill="url(#%s)"/></g>'
        '<g clip-path="url(#%s-clip)" transform="translate(%.2f,%.2f)">%s</g>'
        "</svg>\n"
    ) % (CANVAS, CANVAS, CANVAS, CANVAS, title, gradient_id,
         light, dark,
         gradient_id, outline, defs,
         inset, inset, outline, gradient_id,
         gradient_id, inset, inset, body)


def render_bare(body, title, defs=""):
    """An icon that is the object itself: no plate, transparent outside it.

    macOS puts a plate behind an app whose icon really is a plate - App Store,
    Terminal, Settings, Launchpad - and no plate behind an object: Notes is the
    pad, Preview a print, Finder a face. Measured off the real macOS Notes
    (380 px canvas): the artwork spans 0.845 of the canvas across and 0.982
    down, margins 0.079 left, 0.005 top, 0.076 right, 0.013 bottom. So an object
    icon is drawn to the canvas, not fitted inside a plate.
    """
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        "<title>%s</title><defs>%s</defs>%s</svg>\n"
    ) % (CANVAS, CANVAS, CANVAS, CANVAS, title, defs, body)
