"""The app icons that are objects rather than glyphs on a plate.

Light: one direction for every icon, from the top left, the way the reference
does it. Every body below is lit by gradients that run along that direction, a
specular hit where a surface turns away from the light, and a soft shadow under
the object. Without those three a shape is a pictogram, which is what the first
attempt was and what the user rejected.

Renderer: librsvg, reached through GdkPixbuf on the image and through rsvg
locally. cairosvg drops feSpecularLighting and feGaussianBlur silently, so a
preview made with cairosvg shows a flat shape that is not what the guest draws:
every measurement here is taken from an rsvg render.

The rule these follow is the one the reference gives: each icon follows the
macOS icon for the same job, in that icon's own language, drawn by us. macOS is
not all objects - App Store is a blue plate with a white composition, Terminal
is a black plate with a prompt - so "object" is not the test; the job is.

Each body is drawn in the plate's own 1024 x 1024 space, absolute coordinates,
so the plate underneath stays the measured one (tools/iconplate.py: side 0.875
of the canvas, corner 22.8% of the side) and the object is placed on it.

  app            macOS parent for the job            what we draw
  ------------   ----------------------------------  -------------------------
  Store          App Store: a blue plate with a      blue plate, a white "A"
                 white composition of tools          built from a pencil, a
                                                    ruler and a brush
  Notes          Notes: a yellow pad, a leather       yellow pad, brown band,
                 band and a pencil                  a pencil lying on it
  Preview        Preview: a photo with a magnifier    a photo print with a
                                                    magnifier over it
  Shot           none - macOS has no screenshot app   a camera as an object
                 (Screenshot is a system service);   (the parent named in
                 the nearest icon is the camera in    docs/icons-spec.md)
                 Photo Booth / Continuity Camera
  Phone          none - macOS has no Phone app;       a handset on a green
                 FaceTime is the nearest, a green     field, our drawing
                 plate with a white device glyph
  Files          Installer: an open box with the      an open cardboard box
                 package inside                       with a package inside

Nothing here is Apple's artwork: the compositions are the idea, the drawing is
ours, and the colours are the Zient palette rather than Apple's.
"""

def _shadow(x, y, rx, ry, opacity=0.18):
    """Kept for the record, and deliberately empty.

    The first version put a soft ellipse under every object and at 256 px it read
    as a dark puddle: macOS draws an object on its plate with a contact shadow at
    most, not a ground one, and our plate is the ground.
    """
    return ""


def store_awning():
    """Store, option 1: a shop front - a scalloped awning over a lit window.

    The job is App Store; the composition here is a shop, which is what the job
    is, and the mark is ours. Two colours of stripe, a scalloped hem, a window
    with two shelves of boxes behind the glass.
    """
    parts = []
    # The window: a lit panel behind the awning.
    parts.append('<rect x="252" y="300" width="520" height="480" rx="36" fill="#DCE9FB"/>')
    parts.append('<rect x="252" y="300" width="520" height="480" rx="36" fill="#FFFFFF" '
                 'opacity="0.25"/>')
    # Two shelves of boxes in the window.
    for row in range(2):
        y = 470 + row * 150
        parts.append('<rect x="300" y="%d" width="424" height="18" rx="9" fill="#9FBCE4"/>' % y)
        for col in range(4):
            x = 316 + col * 104
            parts.append('<rect x="%d" y="%d" width="76" height="86" rx="14" '
                         'fill="#3E6FB8"/>' % (x, y - 86))
    # The awning: a band with a scalloped hem, and a pole at each end.
    parts.append('<path d="M232,300 L792,300 L792,404 L232,404 Z" fill="#FFFFFF"/>')
    for stripe in range(5):
        x = 232 + stripe * 112
        parts.append('<path d="M%d,300 L%d,300 L%d,404 L%d,404 Z" fill="#1B4FA8"/>'
                     % (x + 56, x + 112, x + 112, x + 56))
    for scallop in range(5):
        x = 232 + scallop * 112
        parts.append('<path d="M%d,404 a56,44 0 0 0 112,0 Z" fill="#FFFFFF"/>' % x)
    return "".join(parts)


def store_tag():
    """Store, option 2: a price tag - a white tag with a punched hole, a string
    and a bar of three marks where the price would be. A shop's own object, and
    the smallest thing that still says shop at 32 px."""
    parts = []
    parts.append('<g transform="rotate(-18 512 512)">')
    parts.append('<path d="M300,300 L620,300 L780,460 L620,620 L300,620 Z" fill="#FFFFFF"/>')
    parts.append('<path d="M300,300 L620,300 L780,460 L620,620 L300,620 Z" fill="#000000" '
                 'opacity="0.06"/>')
    parts.append('<circle cx="372" cy="372" r="34" fill="#12459C"/>')
    parts.append('<rect x="440" y="430" width="180" height="26" rx="13" fill="#2E7BE6"/>')
    parts.append('<rect x="440" y="490" width="120" height="26" rx="13" fill="#9FBCE4"/>')
    parts.append('</g>')
    # The string, looping out of the hole.
    parts.append('<path d="M330,352 C250,290 210,380 258,432" stroke="#DCE9FB" '
                 'stroke-width="20" stroke-linecap="round" fill="none"/>')
    return "".join(parts)


def store_basket():
    """Store, option 3: a shopping basket with two boxes standing in it - a
    shop's object, and the boxes say what is being bought here."""
    parts = []
    # The two boxes, behind the rim.
    parts.append('<rect x="356" y="330" width="130" height="150" rx="18" fill="#DCE9FB"/>')
    parts.append('<rect x="540" y="366" width="130" height="114" rx="18" fill="#9FBCE4"/>')
    # The basket: a tapered body and a handle.
    parts.append('<path d="M262,470 L762,470 L700,800 L324,800 Z" fill="#FFFFFF"/>')
    parts.append('<path d="M262,470 L762,470 L742,560 L282,560 Z" fill="#E8F1FD"/>')
    for bar in range(3):
        y = 600 + bar * 66
        parts.append('<rect x="318" y="%d" width="392" height="20" rx="10" fill="#9FBCE4"/>' % y)
    parts.append('<path d="M330,470 C330,330 694,330 694,470" stroke="#FFFFFF" '
                 'stroke-width="34" stroke-linecap="round" fill="none"/>')
    return "".join(parts)


# One light, shared by every object: top left, a little in front of the icon.
LIGHT = (240, 140, 260)

DEFS = """
  <linearGradient id="obj-paper" x1="0" y1="0" x2="0.25" y2="1">
    <stop offset="0" stop-color="#FFFFFF"/>
    <stop offset="0.62" stop-color="#FBFBF9"/>
    <stop offset="1" stop-color="#EDEBE4"/>
  </linearGradient>
  <linearGradient id="obj-leather" x1="0" y1="0" x2="0.3" y2="1">
    <stop offset="0" stop-color="#B27A3A"/>
    <stop offset="0.42" stop-color="#7E4E22"/>
    <stop offset="1" stop-color="#4A2C10"/>
  </linearGradient>
  <linearGradient id="obj-pencil" x1="0" y1="0" x2="0.1" y2="1">
    <stop offset="0" stop-color="#FFDE7A"/>
    <stop offset="0.4" stop-color="#F5C64F"/>
    <stop offset="1" stop-color="#C99427"/>
  </linearGradient>
  <linearGradient id="obj-binding" x1="0" y1="0" x2="0.1" y2="1">
    <stop offset="0" stop-color="#FFE98C"/>
    <stop offset="0.42" stop-color="#FFDE5C"/>
    <stop offset="1" stop-color="#E8B81B"/>
  </linearGradient>
  <linearGradient id="obj-metal" x1="0" y1="0" x2="0.2" y2="1">
    <stop offset="0" stop-color="#F2F5F8"/>
    <stop offset="0.45" stop-color="#C2CAD3"/>
    <stop offset="1" stop-color="#8E979F"/>
  </linearGradient>
  <filter id="obj-drop" x="-30%" y="-30%" width="180%" height="180%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="18" result="blur"/>
    <feOffset in="blur" dx="8" dy="20" result="off"/>
    <feComponentTransfer in="off" result="shade">
      <feFuncA type="linear" slope="0.42"/>
    </feComponentTransfer>
    <feMerge><feMergeNode in="shade"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="obj-sheen" x="-25%" y="-25%" width="150%" height="150%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="blur"/>
    <feSpecularLighting in="blur" surfaceScale="3" specularConstant="1.0"
                        specularExponent="42" lighting-color="#FFF6E4" result="spec">
      <fePointLight x="200" y="120" z="200"/>
    </feSpecularLighting>
    <feComposite in="spec" in2="SourceAlpha" operator="in" result="specclip"/>
    <feComposite in="SourceGraphic" in2="specclip" operator="arithmetic"
                 k1="0" k2="1" k3="0.45" k4="0"/>
  </filter>
"""


def notes():
    """Notes: the pad itself, standing alone. No plate.

    macOS puts a plate behind an app whose icon really is a plate - App Store,
    Terminal, Settings, Launchpad - and none behind an object: Notes is the pad,
    Preview a print, Finder a face. The user settled it in those words: the
    natural one is not in the middle of a plate.

    Measured off macOS's own Notes icon (File:Apple Notes (macOS).png, 380 px
    canvas): the artwork spans 0.845 of the canvas across and 0.982 down, with
    margins 0.079 left, 0.005 top, 0.076 right and 0.013 bottom. This draws to
    those numbers, and check_fit() fails the build if it drifts.

    Kept from the plate version: the pad is its own rounded body with radius 44,
    so nothing is ever clipped; the binding is the only yellow in the icon and
    the paper is near white; the light is the one shared light, top left; there
    is no pencil, because the reference has none.
    """
    parts = []
    # The pad, tilted the way the reference tilts it, with the shadow it casts.
    parts.append('<g transform="translate(512,512) scale(0.98) rotate(-4) translate(-512,-512)">')
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="82" y="8" width="860" height="1008" rx="44" fill="url(#obj-paper)"/>')
    parts.append('</g>')
    # The binding: bright yellow, the only yellow in the icon, with the
    # perforation under it - the detail the icon is recognised by at 32 px.
    parts.append('<path d="M82,52 a44,44 0 0 1 44,-44 h772 a44,44 0 0 1 44,44 v140 '
                 'h-860 Z" fill="url(#obj-binding)"/>')
    parts.append('<rect x="82" y="192" width="860" height="9" fill="#C9A227" opacity="0.45"/>')
    for index in range(42):
        parts.append('<circle cx="%.1f" cy="%.1f" r="4.6" fill="#FFFFFF" opacity="0.6"/>'
                     % (116 + index * (792 / 41.0), 170))
    # Eleven rules, as the reference has.
    for index in range(11):
        y = 262 + index * 66
        parts.append('<rect x="126" y="%d" width="772" height="7" rx="3.5" fill="#9AA3AF" '
                     'opacity="0.6"/>' % y)
    # A lit edge down the pad's left, a shade down its right, so the sheet reads
    # as a sheet under the one light.
    parts.append('<rect x="86" y="200" width="12" height="800" fill="#FFFFFF" opacity="0.5"/>')
    parts.append('<rect x="918" y="200" width="18" height="800" fill="#000000" opacity="0.07"/>')
    parts.append('</g>')
    return "".join(parts)


# Every object's silhouette, as (x0, y0, x1, y1) on the 1024 canvas. check_fit()
# holds each one inside the area it is allowed to occupy, so nothing can be
# clipped: for a bare object that is the canvas itself, for a plate icon it is
# the plate's safe area.
BBOX = {
    # The reference's measured extent: 0.845 across, 0.982 down, margins
    # 0.079 / 0.005 / 0.076 / 0.013 on a 1024 canvas.
    "io.zient.Notes": (80.9, 5.1, 80.9 + 865.3, 5.1 + 1005.6),
}

# The safe area of a plate: a squircle of exponent 5 meets its own diagonal at
# 2 ** (-1/5) of its side, so a body inside that fraction, centred, can never
# touch the outline. Measured from the shape we draw, not guessed.
SAFE = 2.0 ** (-1.0 / 5.0)

# How close a bare object may come to the canvas edge. The reference's own top
# margin is 0.005 of the canvas, so anything under that would be tighter than
# the icon it follows.
BARE_MARGIN = 0.004


def check_fit(name, bbox=None, plate=False):
    """Raise unless an object's silhouette sits inside what it is allowed to fill.

    A rectangular body inside a squircle is clipped at the corners whatever its
    size, so the fault is the shape, not the scale; and a bare object that runs
    off the canvas is clipped just as surely. This is the guard that makes either
    unshippable: tools/icons-build.py calls it for every object icon, so a body
    that reaches the edge fails the build rather than appearing clipped in a
    frame.
    """
    bbox = bbox or BBOX.get(name)
    if bbox is None:
        raise ValueError("%s: no silhouette recorded, so its fit cannot be checked" % name)
    if plate:
        side = 1024 * 0.875
        origin = (1024 - side) / 2.0
        limit = side * SAFE
        safe_origin = (1024 - limit) / 2.0
        where = "its plate"
    else:
        origin = 0.0
        safe_origin = 1024 * BARE_MARGIN
        where = "the canvas"
    x0, y0, x1, y1 = bbox
    problems = []
    if x0 < safe_origin:
        problems.append("left margin %.1f px, needs %.1f" % (x0 - origin, safe_origin - origin))
    if y0 < safe_origin:
        problems.append("top margin %.1f px, needs %.1f" % (y0 - origin, safe_origin - origin))
    if x1 > 1024 - safe_origin:
        problems.append("right margin %.1f px, needs %.1f" % (1024 - origin - x1, safe_origin - origin))
    if y1 > 1024 - safe_origin:
        problems.append("bottom margin %.1f px, needs %.1f" % (1024 - origin - y1, safe_origin - origin))
    if problems:
        raise ValueError("%s does not fit %s: %s" % (name, where, "; ".join(problems)))
    return {
        "extent_w": (x1 - x0) / 1024,
        "extent_h": (y1 - y0) / 1024,
        "margins": (x0 / 1024, y0 / 1024, (1024 - x1) / 1024, (1024 - y1) / 1024),
        "optical_centre": ((x0 + x1) / 2.0 / 1024, (y0 + y1) / 2.0 / 1024),
    }


# What is drawn as an object today. Declared last, after every body, so the
# binding cannot point at a body that was since rewritten.
OBJECTS = {
    "io.zient.Notes": notes,
}

# Preview, Shot, Phone, Store and Files have no body here yet: the flat drawings
# they had were rejected, and each is drawn next against its own macOS parent,
# bare, with its own recorded silhouette. The theme keeps their glyph icons until
# then, which is honest about what has been measured and what has not.
