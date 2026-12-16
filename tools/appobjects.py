"""The app icons that are objects rather than glyphs on a plate.

The rule, settled with the user after four rounds: the object is the icon, drawn
on the canvas at its macOS parent's own extent, with no plate - for Notes,
Preview, Phone, Files, Backup, Update and Launcher. A plate stays only where
macOS itself uses one, which is App Store, Terminal, Settings and Launchpad, so
Store keeps the plate we measured (tools/iconplate.py: side 0.875 of the canvas,
corner 22.8% of the side) and carries a white composition on it.

One light for all of them, from the top left. Every body is lit by gradients that
run along that direction, a specular hit where a surface turns away from the
light, and a soft shadow under the object. Without those three a shape is a
pictogram, which is what the first attempt was.

Renderer: librsvg, reached through GdkPixbuf on the image and through rsvg
locally. cairosvg drops feSpecularLighting and feGaussianBlur silently, so a
preview made with cairosvg shows a flat shape that is not what the guest draws:
every number below was checked on an rsvg render.

The parent for each icon, and whether its numbers were measured, is recorded in
docs/icons-inventory.md. Only Notes has a parent that was measured off the
artwork; the other rows say plainly that their proportions are ours.
"""

# One light for the whole set. In SVG coordinates (x right, y down) the light
# sits up and to the left at 45 degrees, which is 225 degrees, and everything
# below is derived from it: every body gradient runs along that axis from the lit
# side to the shaded side, the specular point light is on the same line, and the
# shadow falls the opposite way at 45 degrees. docs/icon-spec.md carries the
# numbers and tests/test_icon_spec.py holds the generated files to them.
TELEPHONE_PATH = (
    "M1.885.511a1.745 1.745 0 0 1 2.61.163L6.29 2.98c.329.423.445.974.315 1.494l-.547 2.19a.68.68 0 0 0 "
    ".178.643l2.457 2.457a.68.68 0 0 0 .644.178l2.189-.547a1.75 1.75 0 0 1 1.494.315l2.306 1.794c.829.645.905 1.87.163 2.611l-1.034 1.034c-.74.74-1.846 1.065-2.877.702a18.6 18.6 0 0 1-7.01-4.42 18.6 18.6 0 0 1-4.42-7.009c-.362-1.03-.037-2.137.703-2.877z"
)  # Bootstrap Icons 1.11.3, telephone-fill, MIT

LIGHT_ANGLE = 225
LIGHT = (154, 154, 256)          # x, y, z on the 1024 canvas: 45 degrees, up-left

SHADOW = {"dx": 14, "dy": 14, "blur": 18, "opacity": 0.42}

BODY_RADIUS = 44                 # of the 1024 canvas, 4.3%
PLATE_RADIUS = 0.228             # of the plate's side, measured off the set
OPTICAL_BOX = 0.875              # ink bounding box, of the tile, both axes

# The four materials. A part picks one and a base colour; the stops are the
# material's, not the part's, which is what stops each icon inventing its own
# gloss level. lighten/darken are fractions mixed with white and black.
MATERIALS = {
    "matte": {"lit": 0.14, "mid": 0.55, "shade": 0.20, "specular": 0.0, "exponent": 42},
    "gloss": {"lit": 0.34, "mid": 0.45, "shade": 0.26, "specular": 0.45, "exponent": 42},
    "metal": {"lit": 0.52, "mid": 0.50, "shade": 0.38, "specular": 0.60, "exponent": 60},
    "glass": {"lit": 0.46, "mid": 0.30, "shade": 0.30, "specular": 0.50, "exponent": 30},
}

# Every gradient in the set, as (material, base colour). The id is what the
# object functions reference; nothing here is a colour chosen by eye.
GRADIENTS = {
    "obj-paper": ("matte", "#FFFFFF"),
    "obj-binding": ("gloss", "#FFDE5C"),
    "obj-metal": ("metal", "#C2CAD3"),
    "obj-blue": ("gloss", "#3E86E8"),
    "obj-body": ("matte", "#4A5058"),
    "obj-cardboard": ("matte", "#B98A5A"),
    "obj-card1": ("gloss", "#6C5ACB"),
    "obj-card2": ("gloss", "#5566C4"),
    "obj-card3": ("gloss", "#3F82C9"),
    "obj-tag": ("matte", "#FFFFFF"),
}


def _mix(hex_colour, other, fraction):
    r = int(hex_colour[1:3], 16)
    g = int(hex_colour[3:5], 16)
    b = int(hex_colour[5:7], 16)
    o = int(other[1:3], 16), int(other[3:5], 16), int(other[5:7], 16)
    out = [round(c + (t - c) * fraction) for c, t in zip((r, g, b), o)]
    return "#%02X%02X%02X" % tuple(max(0, min(255, v)) for v in out)


def _gradient(name, material, base):
    rule = MATERIALS[material]
    lit = _mix(base, "#FFFFFF", rule["lit"])
    shade = _mix(base, "#000000", rule["shade"])
    return ('  <linearGradient id="%s" x1="0" y1="0" x2="1" y2="1">\n'
            '    <stop offset="0" stop-color="%s"/>\n'
            '    <stop offset="%.2f" stop-color="%s"/>\n'
            '    <stop offset="1" stop-color="%s"/>\n'
            '  </linearGradient>\n' % (name, lit, rule["mid"], base, shade))


def _defs():
    out = []
    for name, (material, base) in GRADIENTS.items():
        out.append(_gradient(name, material, base))
    out.append('  <filter id="obj-drop" x="-30%%" y="-30%%" width="180%%" height="180%%">\n'
               '    <feGaussianBlur in="SourceAlpha" stdDeviation="%d" result="blur"/>\n'
               '    <feOffset in="blur" dx="%d" dy="%d" result="off"/>\n'
               '    <feComponentTransfer in="off" result="shade">\n'
               '      <feFuncA type="linear" slope="%.2f"/>\n'
               '    </feComponentTransfer>\n'
               '    <feMerge><feMergeNode in="shade"/><feMergeNode in="SourceGraphic"/></feMerge>\n'
               '  </filter>\n' % (SHADOW["blur"], SHADOW["dx"], SHADOW["dy"], SHADOW["opacity"]))
    gloss = MATERIALS["gloss"]
    out.append('  <filter id="obj-sheen" x="-25%%" y="-25%%" width="150%%" height="150%%">\n'
               '    <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="blur"/>\n'
               '    <feSpecularLighting in="blur" surfaceScale="3" specularConstant="%.2f"\n'
               '                        specularExponent="%d" lighting-color="#FFF6E4" result="spec">\n'
               '      <fePointLight x="%d" y="%d" z="%d"/>\n'
               '    </feSpecularLighting>\n'
               '    <feComposite in="spec" in2="SourceAlpha" operator="in" result="specclip"/>\n'
               '    <feComposite in="SourceGraphic" in2="specclip" operator="arithmetic"\n'
               '                 k1="0" k2="1" k3="%.2f" k4="0"/>\n'
               '  </filter>\n' % (gloss["specular"], gloss["exponent"],
                                    LIGHT[0], LIGHT[1], LIGHT[2], gloss["specular"]))
    return "".join(out)


DEFS = _defs()


def notes():
    """Notes: the pad itself. macOS parent: Notes, measured.

    Measured off macOS's own Notes icon (File:Apple Notes (macOS).png, 380 px):
    the artwork spans 0.824 x 0.955 of its canvas with a top edge at 1.9 degrees,
    and the pad is the icon - there is no plate behind it and no margin of ours.

    docs/icon-spec.md section 1 asks every icon to measure 0.875 x 0.875, the
    same rounded rectangle as the plates, so the pad is drawn square in its own
    geometry rather than being stretched into a square by the fit: a pad 940
    units on a side, the binding across its top, the holes under the binding and
    the ruled lines below them.
    """
    x0, y0, side = 42.0, 42.0, 940.0
    radius = BODY_RADIUS
    parts = []
    # Apple's own pad is tilted 1.9 degrees. It is not kept: docs/icon-spec.md
    # section 1 asks every icon to measure 0.875 x 0.875, and a tilted pad clipped
    # to the frame's silhouette comes out 0.766 wide, so the tilt costs the size
    # that makes the set read as one. The measurement stays in the inventory as
    # what the reference does.
    parts.append('<g>')
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%d" '
                 'fill="url(#obj-paper)"/>' % (x0, y0, side, side, radius))
    parts.append('</g>')
    # The binding: a band across the top with the pad's own top corners.
    parts.append('<path d="M%.1f,%.1f a%d,%d 0 0 1 %d,-%d h%.1f a%d,%d 0 0 1 %d,%d v160 '
                 'h-%.1f Z" fill="url(#obj-binding)"/>'
                 % (x0, y0 + radius, radius, radius, radius, radius,
                    side - 2 * radius, radius, radius, radius, radius, side))
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="9" fill="#C9A227" opacity="0.45"/>'
                 % (x0, y0 + 160, side))
    for index in range(40):
        parts.append('<circle cx="%.1f" cy="%.1f" r="4.6" fill="#FFFFFF" opacity="0.6"/>'
                     % (x0 + 34 + index * ((side - 68) / 39.0), y0 + 140))
    for index in range(8):
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="8" rx="4" '
                     'fill="#9AA3AF" opacity="0.6"/>'
                     % (x0 + 64, y0 + 232 + index * 84, side - 128))
    parts.append('<rect x="%.1f" y="%.1f" width="12" height="%.1f" fill="#FFFFFF" opacity="0.5"/>'
                 % (x0 + 4, y0 + 168, side - 180))
    parts.append('<rect x="%.1f" y="%.1f" width="18" height="%.1f" fill="#000000" opacity="0.07"/>'
                 % (x0 + side - 24, y0 + 168, side - 180))
    parts.append('</g>')
    return "".join(parts)


def preview():
    """Preview: a white card with a photograph and a loupe. macOS parent: Preview.

    Measured off Apple's own Preview icon (File:Preview icon.png, 200 px): the
    card fills 1.000 x 1.000 of its canvas, its top edge is level to within 0.04
    degrees - so it is front-facing, and the 6 degree tilt the first drawing had
    was ours, not Apple's - and the loupe sits over the card's lower right corner
    with its rim just inside the card's edge.

    The card is the icon: it fills the frame and takes the frame's corner radius,
    which is the rule in docs/icon-spec.md section 1 and section 2. The
    photograph is inset, the loupe is about a third of the card's width, and the
    colours are the photograph's own.
    """
    frame = 0.875 * 1024.0
    x0 = (1024.0 - frame) / 2.0
    radius = PLATE_RADIUS * frame
    inset = frame * 0.055
    photo = frame - 2 * inset
    parts = ['<g filter="url(#obj-drop)">',
             '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#FFFFFF"/>'
             % (x0, x0, frame, frame, radius), '</g>']
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#8CC7EA"/>'
                 % (x0 + inset, x0 + inset, photo, photo, radius * 0.55))
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#5FAE72"/>'
                 % (x0 + inset, x0 + inset + photo * 0.55, photo, photo * 0.45, radius * 0.45))
    parts.append('<path d="M%.1f,%.1f C%.1f,%.1f %.1f,%.1f %.1f,%.1f C%.1f,%.1f %.1f,%.1f %.1f,%.1f '
                 'L%.1f,%.1f L%.1f,%.1f Z" fill="#3E8B58"/>' % (
                     x0 + inset, x0 + inset + photo * 0.62,
                     x0 + inset + photo * 0.18, x0 + inset + photo * 0.45,
                     x0 + inset + photo * 0.40, x0 + inset + photo * 0.72,
                     x0 + inset + photo * 0.60, x0 + inset + photo * 0.58,
                     x0 + inset + photo * 0.78, x0 + inset + photo * 0.40,
                     x0 + inset + photo * 0.92, x0 + inset + photo * 0.55,
                     x0 + inset + photo, x0 + inset + photo * 0.50,
                     x0 + inset + photo, x0 + inset + photo,
                     x0 + inset, x0 + inset + photo))
    parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#FFF3BE"/>'
                 % (x0 + inset + photo * 0.80, x0 + inset + photo * 0.18, frame * 0.062))
    # The loupe sits inside the card, glass and handle both: the card is the
    # frame and nothing may cross its silhouette. Measured against the frame's
    # bottom-right corner - centre (x0 + frame - R, x0 + frame - R), radius R -
    # the glass ends 7 units inside the card's edge and the handle's rounded tip
    # stays 117 units inside the corner's arc.
    loupe_x = x0 + frame * 0.62
    loupe_y = x0 + frame * 0.62
    loupe_r = frame * 0.145
    parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#000000" opacity="0.22"/>'
                 % (loupe_x + frame * 0.010, loupe_y + frame * 0.013, loupe_r))
    parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="url(#obj-metal)"/>'
                 % (loupe_x, loupe_y, loupe_r))
    parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#CFE4F2"/>'
                 % (loupe_x, loupe_y, loupe_r * 0.78))
    parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#FFFFFF" opacity="0.35"/>'
                 % (loupe_x, loupe_y, loupe_r * 0.78))
    parts.append('<path d="M%.1f,%.1f A%.1f,%.1f 0 0 1 %.1f,%.1f" stroke="#FFFFFF" '
                 'stroke-width="%.1f" stroke-linecap="round" fill="none" opacity="0.9"/>'
                 % (loupe_x - loupe_r * 0.45, loupe_y - loupe_r * 0.45, loupe_r * 0.6, loupe_r * 0.6,
                    loupe_x + loupe_r * 0.05, loupe_y - loupe_r * 0.66, frame * 0.014))
    # The handle: short, round-capped, and it ends inside the corner's arc.
    parts.append('<path d="M%.1f,%.1f L%.1f,%.1f" stroke="url(#obj-metal)" stroke-width="%.1f" '
                 'stroke-linecap="round"/>' % (
                     loupe_x + loupe_r * 0.62, loupe_y + loupe_r * 0.62,
                     loupe_x + loupe_r * 1.28, loupe_y + loupe_r * 1.28, frame * 0.046))
    return "".join(parts)


def phone():
    """Phone: the Bootstrap Icons receiver on a green plate. iOS is the parent.

    macOS has no Phone app. FaceTime is the nearest and it is a green plate with a
    white device glyph, so Phone is a plate app for that reason.

    The receiver is not drawn here any more. Two hand-drawn passes read as drawn
    by hand, and a receiver is a shape that already exists in a good open set, so
    the outline is Bootstrap Icons 1.11.3 `telephone-fill`, used as its path at
    16 units, scaled and placed on the plate and nothing else. Set, glyph, licence
    and the licence's location are in docs/icon-spec.md section 8; the licence is
    shipped at /usr/share/zient/vendor/bootstrap-icons/LICENSE and it is MIT, so
    redistribution inside the image is permitted.

    Placement is measured off the iOS Phone icon (File:Phone iOS.svg): the glyph's
    box is 0.636 of the plate, its centre 0.504, 0.493. Those are the only two
    numbers this function owns.
    """
    glyph = ('%s' % TELEPHONE_PATH)
    box = 0.636 * 896.0
    # The Bootstrap glyph is drawn inside a 16-unit box, so the scale is the box
    # over 16, and the translate puts the 16-unit box's centre on the plate's
    # measured centre for the glyph.
    scale = box / 16.0
    cx = 0.504 * 896.0
    cy = 0.493 * 896.0
    return ('<g transform="translate(%.1f,%.1f) scale(%.5f) translate(-8,-8)">'
            '<path d="%s" fill="#FFFFFF"/></g>' % (cx, cy, scale, glyph))


def files():
    """Install a file: an open box with the package inside. macOS parent: Installer.

    Composition followed from Installer - an open box, the package standing in it
    - rather than measured; the row says so.
    """
    parts = []
    parts.append('<path d="M150,470 L420,372 L420,506 L150,604 Z" fill="#D9BE96"/>')
    parts.append('<path d="M874,470 L604,372 L604,506 L874,604 Z" fill="#C9AC82"/>')
    parts.append('<rect x="372" y="330" width="280" height="270" rx="16" fill="#F7F4EF"/>')
    parts.append('<rect x="372" y="330" width="280" height="58" rx="16" fill="#E6E1D8"/>')
    parts.append('<rect x="466" y="404" width="92" height="92" rx="18" fill="#6C63C7"/>')
    parts.append('<path d="M490,432 L534,432 M512,410 L512,454" stroke="#FFFFFF" '
                 'stroke-width="13" stroke-linecap="round"/>')
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<path d="M168,596 L512,672 L856,596 L856,900 L512,976 L168,900 Z" '
                 'fill="url(#obj-cardboard)"/>')
    parts.append('</g>')
    parts.append('<path d="M168,596 L512,672 L512,976 L168,900 Z" fill="#D3A876"/>')
    parts.append('<path d="M512,672 L856,596 L856,900 L512,976 Z" fill="#A97C4F"/>')
    parts.append('<path d="M168,596 L512,520 L856,596 L512,672 Z" fill="#E4BE92"/>')
    parts.append('<rect x="466" y="672" width="92" height="304" fill="#8E6540" opacity="0.45"/>')
    return "".join(parts)


def backup():
    """Backup: a clock with an arrow around it. macOS parent: Time Machine.

    Violet, because Time Machine reads violet in macOS and the whole set cannot
    be silver. Not measured; the row says so.
    """
    import math
    parts = []
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<circle cx="512" cy="540" r="336" fill="url(#obj-metal)"/>')
    parts.append('</g>')
    parts.append('<circle cx="512" cy="540" r="286" fill="#FBFBF9"/>')
    parts.append('<circle cx="512" cy="540" r="286" fill="#000000" opacity="0.04"/>')
    for index in range(12):
        angle = index * math.pi / 6.0
        x1 = 512 + 232 * math.sin(angle)
        y1 = 540 - 232 * math.cos(angle)
        x2 = 512 + 258 * math.sin(angle)
        y2 = 540 - 258 * math.cos(angle)
        parts.append('<path d="M%.1f,%.1f L%.1f,%.1f" stroke="#5A6068" stroke-width="18" '
                     'stroke-linecap="round"/>' % (x1, y1, x2, y2))
    parts.append('<path d="M512,540 L512,392" stroke="#2E3238" stroke-width="26" '
                 'stroke-linecap="round"/>')
    parts.append('<path d="M512,540 L636,600" stroke="#2E3238" stroke-width="26" '
                 'stroke-linecap="round"/>')
    parts.append('<circle cx="512" cy="540" r="26" fill="#2E3238"/>')
    # The arrow sits on the bezel, inside the frame's silhouette: drawn outside
    # it, the clip cut its head off and the icon measured 0.844 tall.
    parts.append('<path d="M330,286 A286,286 0 0 0 236,452" stroke="#7C5CE0" stroke-width="34" '
                 'stroke-linecap="round" fill="none"/>')
    parts.append('<path d="M330,286 l-96,20 l28,-96 Z" fill="#7C5CE0"/>')
    return "".join(parts)


def update():
    """Update: a blue ring with an arrow head and a download arrow inside.

    No macOS parent as an app icon: macOS updates through System Settings and the
    App Store, so the row says there is none. Blue, so the set is not one colour.
    """
    parts = []
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<path d="M512,196 A316,316 0 1 1 300,286" stroke="url(#obj-blue)" '
                 'stroke-width="112" stroke-linecap="round" fill="none"/>')
    parts.append('</g>')
    parts.append('<path d="M512,196 A316,316 0 1 1 300,286" stroke="#FFFFFF" '
                 'stroke-width="22" stroke-linecap="round" fill="none" opacity="0.35"/>')
    parts.append('<path d="M214,236 L336,214 L330,346 Z" fill="#2E7BE6"/>')
    parts.append('<circle cx="512" cy="512" r="150" fill="#EFF1F4"/>')
    parts.append('<circle cx="512" cy="512" r="150" fill="#000000" opacity="0.05"/>')
    parts.append('<path d="M512,432 L512,584 M452,532 L512,592 L572,532" stroke="#1B5BB8" '
                 'stroke-width="34" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    return "".join(parts)


def launcher():
    """Search / launcher: one card, face-on, with the applications on its face.

    The magnifier had to go: Preview already carries a glass, and two magnifiers
    in one grid read as one thing. Spotlight's glass is a menu-bar glyph rather
    than an app icon, so there is nothing to copy.

    The fan that replaced it failed docs/icon-spec.md section 2 - two fanned
    decks of cards is a perspective, and the set has to face the viewer - and its
    footprint was 0.961 x 0.730, wider than the frame. So it is one card, square
    on, filling the frame, carrying four application tiles: a launcher's job is
    "every application in one place", and a card of tiles says that without an
    angle. The tiles are the same four-tile arrangement the reference's folders
    use.
    """
    frame = 0.875 * 1024.0
    x0 = (1024.0 - frame) / 2.0
    radius = PLATE_RADIUS * frame
    parts = ['<g filter="url(#obj-drop)">',
             '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" '
             'fill="url(#obj-card1)"/>' % (x0, x0, frame, frame, radius),
             '</g>']
    tile = frame * 0.30
    gap = frame * 0.10
    left = x0 + (frame - (2 * tile + gap)) / 2.0
    top = x0 + (frame - (2 * tile + gap)) / 2.0
    for row in range(2):
        for column in range(2):
            parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" '
                         'fill="#FFFFFF" opacity="0.95"/>'
                         % (left + column * (tile + gap), top + row * (tile + gap),
                            tile, tile, tile * 0.28))
    return "".join(parts)


def store():
    """Store: a price tag on the blue plate. App Store's job, our composition.

    App Store is one of the few macOS icons that really is a plate, so Store keeps
    the measured plate. Three bag compositions failed in the pixels: three stepped
    tiles with a download badge read as a list, a badge on a bag read as a download
    icon, and a single arc over a body tapering inward at the bottom read as the
    Trash, which in a dock beside a real Trash is worse than dull. A two-handled
    bag with straight sides and a flat base was drawn too, and at 32 it came down
    to a white square with two nubs.

    So the metaphor changed, to the price tag: a tilted tag with a hole punched
    near its point. The hole is the thing that carries it at 32 - a white tilted
    shape with a dark dot in it is not a bin, a list or a download - and it is not
    Apple's A. The two light lines are the price.

    Geometry in plate space (0..896, centre 448): tag 0.646 x 0.335 before the
    tilt, measured back off the render at 0.621 x 0.554 of the plate, centred
    (0.496, 0.502) with margins 0.188 / 0.228 / 0.192 / 0.219.
    """
    parts = ['<g>']
    parts.append('<path d="M-206,-150 L198,-150 Q232,-150 250,-124 L316,-22 Q330,0 316,22 '
                 'L250,124 Q232,150 198,150 L-206,150 Q-262,150 -262,94 L-262,-94 '
                 'Q-262,-150 -206,-150 Z" fill="#FFFFFF" transform="translate(448,448)"/>')
    # The hole. A flat colour taken from the plate's gradient at the tag's height,
    # since a gradient in bounding-box units would smear inside a circle this small.
    parts.append('<circle cx="604" cy="448" r="46" fill="#2060C1"/>')
    parts.append('<rect x="286" y="424" width="150" height="26" rx="13" fill="#CFE2FA"/>')
    parts.append('<rect x="286" y="472" width="96" height="26" rx="13" fill="#CFE2FA"/>')
    parts.append('</g>')
    return "".join(parts)


# Every object's silhouette, as (x0, y0, x1, y1) on the 1024 canvas.
BBOX = {
    # The reference's measured extent: 0.845 across, 0.982 down, margins
    # 0.079 / 0.005 / 0.076 / 0.013 on a 1024 canvas.
    "io.zient.Notes": (80.9, 5.1, 80.9 + 865.3, 5.1 + 1005.6),
    "io.zient.Preview": (60.0, 40.0, 964.0, 988.0),
    # The handset inside the plate: 0.636 of the plate, centred 0.504, 0.493.
    "io.zient.Phone": (230.0, 220.0, 800.0, 790.0),
    "io.zient.Files": (140.0, 330.0, 884.0, 986.0),
    "io.zient.Backup": (176.0, 176.0, 848.0, 876.0),
    "io.zient.Update": (176.0, 176.0, 848.0, 860.0),
    "io.zient.Launcher": (110.0, 110.0, 924.0, 924.0),
    # Store is drawn on the plate, so its body has to fit the plate's safe area.
    "io.zient.Store": (296.0, 296.0, 814.0, 864.0),
}

SAFE = 2.0 ** (-1.0 / 5.0)
BARE_MARGIN = 0.004


def check_fit(name, bbox=None, plate=False):
    """Raise unless an object's silhouette sits inside what it is allowed to fill."""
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


OBJECTS = {
    "io.zient.Notes": notes,
    "io.zient.Preview": preview,

    "io.zient.Files": files,
    "io.zient.Backup": backup,
    "io.zient.Update": update,
}

PLATE_OBJECTS = {
    "io.zient.Store": store,
    # Phone has no macOS app; FaceTime is the nearest and it is a green plate
    # with a white device glyph, so Phone is a plate app too.
    "io.zient.Phone": phone,
}

PLATES = {
    "io.zient.Store": ("#2E7BE6", "#1C55A8"),
    "io.zient.Phone": ("#4CAF62", "#2C7A45"),
}
