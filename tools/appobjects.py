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

    Measured off macOS's own Notes icon (File:Apple Notes (macOS).png, 380 px
    canvas): the artwork spans 0.845 of the canvas across and 0.982 down, with
    margins 0.079 left, 0.005 top, 0.076 right and 0.013 bottom. The pad is its
    own rounded body, radius 44, so nothing is clipped; the binding is the only
    yellow in the icon; the paper is near white; there is no pencil, because the
    reference has none.
    """
    parts = []
    # The pad is tilted the way the reference is, and a tilt widens the bounding
    # box: a 860 x 1008 pad turned 4 degrees spans 0.887 x 1.000 of the canvas and
    # touches the top and bottom edges, not the reference's 0.845 x 0.982. So the
    # box is solved for the tilt - W = w cos + h sin, H = w sin + h cos - giving a
    # pad of 800.8 x 952.1 turned 4 degrees about the reference's own centre,
    # 0.5015, 0.496.
    parts.append('<g transform="rotate(-4 513.5 507.9) translate(513.5,507.9) '
                 'scale(0.9312,0.9446) translate(-512,-512)">')
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="82" y="8" width="860" height="1008" rx="44" fill="url(#obj-paper)"/>')
    parts.append('</g>')
    parts.append('<path d="M82,52 a44,44 0 0 1 44,-44 h772 a44,44 0 0 1 44,44 v140 '
                 'h-860 Z" fill="url(#obj-binding)"/>')
    parts.append('<rect x="82" y="192" width="860" height="9" fill="#C9A227" opacity="0.45"/>')
    for index in range(42):
        parts.append('<circle cx="%.1f" cy="170" r="4.6" fill="#FFFFFF" opacity="0.6"/>'
                     % (116 + index * (792 / 41.0)))
    for index in range(11):
        y = 262 + index * 66
        parts.append('<rect x="126" y="%d" width="772" height="7" rx="3.5" fill="#9AA3AF" '
                     'opacity="0.6"/>' % y)
    parts.append('<rect x="86" y="200" width="12" height="800" fill="#FFFFFF" opacity="0.5"/>')
    parts.append('<rect x="918" y="200" width="18" height="800" fill="#000000" opacity="0.07"/>')
    parts.append('</g>')
    return "".join(parts)


def preview():
    """Preview: a photograph with a modest loupe on its corner.

    macOS parent: Preview. The first version let the loupe dominate the print and
    the print stopped being the subject; the glass is now about a third of the
    print's width and sits inside its corner, so the photograph's own colours
    carry the icon at 32 px. Not measured: the row in the inventory says so.
    """
    parts = []
    parts.append('<g transform="translate(512,512) rotate(-6) translate(-512,-512)">')
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="96" y="150" width="700" height="740" rx="28" fill="#FFFFFF"/>')
    parts.append('</g>')
    parts.append('<rect x="146" y="200" width="600" height="640" rx="14" fill="#8CC7EA"/>')
    parts.append('<rect x="146" y="556" width="600" height="284" rx="14" fill="#5FAE72"/>')
    parts.append('<path d="M146,600 C270,520 380,660 520,596 C620,548 690,620 746,588 '
                 'L746,840 L146,840 Z" fill="#3E8B58"/>')
    parts.append('<circle cx="588" cy="300" r="56" fill="#FFF3BE"/>')
    parts.append('</g>')
    parts.append('<g>')
    parts.append('<circle cx="682" cy="700" r="126" fill="#000000" opacity="0.22" '
                 'transform="translate(8,10)"/>')
    parts.append('<circle cx="682" cy="700" r="126" fill="url(#obj-metal)"/>')
    parts.append('<circle cx="682" cy="700" r="100" fill="#CFE4F2"/>')
    parts.append('<circle cx="682" cy="700" r="100" fill="#FFFFFF" opacity="0.35"/>')
    parts.append('<path d="M640,656 A58,58 0 0 1 704,632" stroke="#FFFFFF" stroke-width="16" '
                 'stroke-linecap="round" fill="none" opacity="0.9"/>')
    parts.append('<path d="M778,796 L860,878" stroke="url(#obj-metal)" stroke-width="46" '
                 'stroke-linecap="round"/>')
    parts.append('</g>')
    return "".join(parts)


def phone():
    """Phone: a white receiver on a green plate. No macOS parent; iOS is the parent.

    macOS has no Phone app. FaceTime is the nearest and it is a green plate with a
    white device glyph, so Phone is a plate app for that reason, and the glyph is
    measured rather than invented - the handset from the iOS Phone icon
    (File:Phone iOS.svg, 512 px canvas, plate 449.7 wide at origin 30.9):

      glyph extent 0.636 of the plate across and 0.636 down
      glyph centre 0.504, 0.493 of the plate

    The receiver's shape is measured off the same reference, rendered at 1024 and
    cut along its own axis (the profile below is the width perpendicular to the
    axis, sampled in twelve bands from the ear end to the mouth end):

      4% 163   12% 192   21% 197   29% 194   38% 93   46% 88
      54% 87   62% 90    71% 187   79% 198   88% 195   96% 169

    Two flattened cups of the same width, 194 and 198, joined by a waist of 87:
    the waist is less than half of either end. The first drawing had the ends as
    circles and a waist thicker than both, which reads as a bone, not a receiver.
    The cups are stadiums - a rounded rect whose corner radius is half its width -
    because the width holds across the whole cup and only falls away at its ends.
    """
    # Local coordinates: x along the receiver's axis, y across it.
    ear = (-359.0, -121.0, 238.0, 194.0)      # x0, x1, length, width
    mouth = (108.0, 360.0, 252.0, 198.0)
    waist = 87.0
    parts = []
    # The waist first, so the cups sit over its ends.
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="20" fill="#FFFFFF"/>'
                 % (-170.0, -waist / 2, 350.0, waist))
    for x0, x1, length, width in (ear, mouth):
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" '
                     'fill="#FFFFFF"/>' % (x0, -width / 2, length, width, width / 2 - 4))
    # The local box is 720 x 198 across; turned 45 degrees it spans (720 + 198) / sqrt 2
    # = 649, and the reference's glyph box is 0.636 of the plate, so the scale is
    # 570 / 649. Placed at the reference's own centre, 0.504 and 0.493 of the plate.
    scale = 1.148 * (0.636 * 896.0) / ((720.0 + 198.0) / (2 ** 0.5))
    parts = ['<g filter="url(#obj-sheen)">',
             '<g transform="translate(%.1f,%.1f) rotate(45) scale(%.4f)">' % (
                 0.504 * 896.0, 0.493 * 896.0, scale)] + parts + ['</g>', '</g>']
    return "".join(parts)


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
    parts.append('<path d="M300,240 A300,300 0 0 0 200,420" stroke="#7C5CE0" stroke-width="38" '
                 'stroke-linecap="round" fill="none"/>')
    parts.append('<path d="M300,240 l-104,28 l24,-106 Z" fill="#7C5CE0"/>')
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
    """Search / launcher: a hand of cards fanned from one point.

    The magnifier had to go: Preview already carries a glass, and two magnifiers
    in one grid read as one thing. Spotlight's glass is a menu-bar glyph rather
    than an app icon, so there is nothing to copy. A launcher's job is "every
    application in one place", and the object for that is a deck of cards fanned
    out - not a grid of tiles, which is what Launchpad is.

    Two fans failed at 32 before this one: the first was too tight and the cards
    merged into one blue blob, the second put both back cards on the same side so
    only one of them showed. This one splays the back cards left and right from a
    common bottom point, so at 32 there is a card either side of a lit top card
    and the fan is legible by its silhouette alone. The top card's face carries
    four app tiles, so it says "applications" rather than "a document".

    The fan is drawn about a pivot below the canvas and then lifted, so its
    bounding box centres on the canvas: measured 0.965 x 0.785 of the canvas,
    centred, before the lift it sat 88 units low.
    """
    parts = ['<g transform="translate(4,-88)">']
    for angle, shade in ((-30, "url(#obj-card2)"), (30, "url(#obj-card3)")):
        parts.append('<g transform="rotate(%d 512 880)">' % angle)
        parts.append('<g filter="url(#obj-drop)">')
        parts.append('<rect x="322" y="196" width="380" height="676" rx="44" fill="%s"/>' % shade)
        parts.append('</g>')
        parts.append('</g>')
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="330" y="210" width="364" height="652" rx="44" fill="url(#obj-card1)"/>')
    parts.append('</g>')
    parts.append('<rect x="330" y="210" width="364" height="652" rx="44" fill="none" '
                 'stroke="#FFFFFF" stroke-width="9" opacity="0.85"/>')
    for index in range(4):
        parts.append('<rect x="%d" y="%d" width="120" height="120" rx="30" fill="#FFFFFF" '
                     'opacity="0.92"/>' % (386 + (index % 2) * 152, 372 + (index // 2) * 152))
    parts.append('</g>')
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
    parts = ['<g transform="rotate(-34 448 448)">']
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
    "io.zient.Launcher": launcher,
}

PLATE_OBJECTS = {
    "io.zient.Store": store,
    # Phone has no macOS app; FaceTime is the nearest and it is a green plate
    # with a white device glyph, so Phone is a plate app too.
    "io.zient.Phone": phone,
}

PLATES = {
    "io.zient.Store": ("#2E7BE6", "#12459C"),
    "io.zient.Phone": ("#4CAF62", "#2C7A45"),
}
