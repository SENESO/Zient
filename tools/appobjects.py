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
    """Notes: a ruled pad under one light, with a leather band and a pencil.

    The macOS parent is Notes itself: a yellow pad, a band across its top, a
    pencil on it. Three things make it an object rather than a pictogram - the
    paper darkens towards its bottom edge and its lit edge catches the light, the
    leather band carries a specular hit where it turns away, and the pad casts a
    shadow onto the plate.

    Fit: the artwork spans 0.94 of the plate's width and 0.95 of its height with
    the optical centre at (0.50, 0.485), which is the rule measured off the
    MacTahoe set (tools/appiconfit.py). The pencil runs across the pad, not
    across the band, so the band reads as the pad's binding.
    """
    parts = []
    # The pad, its shadow, and the lit edge along its top sheet.
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="112" y="150" width="800" height="742" rx="46" fill="url(#obj-paper)"/>')
    parts.append('</g>')
    parts.append('<rect x="124" y="166" width="776" height="20" rx="10" fill="#FFFFFF" '
                 'opacity="0.5"/>')
    # Ten rules, thick enough to survive 32 px: the first attempt drew six at
    # 11 px and they disappeared at icon size.
    for index in range(10):
        y = 322 + index * 56
        parts.append('<rect x="196" y="%d" width="632" height="16" rx="8" fill="#A9B2BE" '
                     'opacity="0.85"/>' % y)
    # The band: leather, its sheen, its stitching, and the shadow it casts on the
    # paper below it.
    parts.append('<g filter="url(#obj-sheen)">')
    parts.append('<path d="M112,196 a46,46 0 0 1 46,-46 h708 a46,46 0 0 1 46,46 v128 '
                 'h-800 Z" fill="url(#obj-leather)"/>')
    parts.append('</g>')
    parts.append('<path d="M170,268 h684" stroke="#D9A468" stroke-width="8" '
                 'stroke-dasharray="18 20" opacity="0.5" fill="none"/>')
    parts.append('<rect x="112" y="324" width="800" height="26" fill="#000000" opacity="0.14"/>')
    # The pencil, lying on the pad below the band: body with a lit top edge,
    # metal ferrule, rubber, wood, lead.
    parts.append('<g transform="rotate(-7 512 430)">')
    parts.append('<rect x="150" y="402" width="700" height="64" rx="18" fill="url(#obj-pencil)"/>')
    parts.append('<rect x="156" y="408" width="688" height="16" rx="8" fill="#FFF3C4" '
                 'opacity="0.8"/>')
    parts.append('<g filter="url(#obj-sheen)">')
    parts.append('<rect x="786" y="402" width="56" height="64" fill="url(#obj-metal)"/>')
    parts.append('</g>')
    parts.append('<rect x="842" y="402" width="48" height="64" rx="14" fill="#E4837F"/>')
    parts.append('<path d="M150,402 L82,434 L150,466 Z" fill="#F5E8CE"/>')
    parts.append('<path d="M120,417 L82,434 L120,451 Z" fill="#3A3F45"/>')
    parts.append('</g>')
    return "".join(parts)


def preview():
    """Preview: a photo print with a magnifier over its corner."""
    parts = [_shadow(512, 830, 240, 24)]
    parts.append('<g transform="rotate(-6 512 520)">')
    parts.append('<rect x="222" y="240" width="512" height="500" rx="18" fill="#FFFFFF"/>')
    parts.append('<rect x="262" y="280" width="432" height="420" rx="8" fill="#7FC3E8"/>')
    parts.append('<rect x="262" y="480" width="432" height="220" rx="8" fill="#5FAE72"/>')
    parts.append('<path d="M262,520 C360,470 430,560 520,516 C610,472 640,540 694,512 '
                 'L694,700 L262,700 Z" fill="#3E8B58"/>')
    parts.append('<circle cx="640" cy="330" r="46" fill="#FFF2B8"/>')
    parts.append('</g>')
    # The magnifier: a steel rim, glass, and a handle.
    parts.append('<g>')
    parts.append('<circle cx="672" cy="676" r="150" fill="#000000" opacity="0.18" '
                 'transform="translate(8,12)"/>')
    parts.append('<circle cx="672" cy="676" r="150" fill="#C9D2DB"/>')
    parts.append('<circle cx="672" cy="676" r="122" fill="#9FC9E4"/>')
    parts.append('<circle cx="672" cy="676" r="122" fill="#FFFFFF" opacity="0.35"/>')
    parts.append('<path d="M628,614 A62,62 0 0 1 700,592" stroke="#FFFFFF" stroke-width="18" '
                 'stroke-linecap="round" fill="none" opacity="0.9"/>')
    parts.append('<path d="M782,786 L872,876" stroke="#B9C3CD" stroke-width="54" '
                 'stroke-linecap="round"/>')
    parts.append('</g>')
    return "".join(parts)


def shot():
    """Shot: a camera as an object. No macOS parent: macOS has no screenshot app."""
    parts = [_shadow(512, 764, 268, 26)]
    parts.append('<rect x="244" y="318" width="536" height="412" rx="56" fill="#3A4048"/>')
    parts.append('<rect x="244" y="318" width="536" height="140" rx="56" fill="#4B525B"/>')
    parts.append('<rect x="244" y="392" width="536" height="66" fill="#4B525B"/>')
    # The viewfinder bump and the shutter button.
    parts.append('<rect x="404" y="272" width="200" height="72" rx="26" fill="#2E333A"/>')
    parts.append('<rect x="700" y="286" width="66" height="34" rx="17" fill="#C9CFD6"/>')
    # The lens: barrel rings, glass, highlight.
    parts.append('<circle cx="512" cy="536" r="164" fill="#22262B"/>')
    parts.append('<circle cx="512" cy="536" r="132" fill="#5C646E"/>')
    parts.append('<circle cx="512" cy="536" r="108" fill="#1B2A3A"/>')
    parts.append('<circle cx="512" cy="536" r="78" fill="#3E7BB5"/>')
    parts.append('<circle cx="512" cy="536" r="78" fill="#8FC4E8" opacity="0.45"/>')
    parts.append('<path d="M470,486 A56,56 0 0 1 546,468" stroke="#FFFFFF" stroke-width="16" '
                 'stroke-linecap="round" fill="none" opacity="0.85"/>')
    return "".join(parts)


def phone():
    """Phone: a receiver, curved, with a flattened cup at each end.

    Third attempt, and the first two say why this is drawn this way: an arc with
    two round lobes read as a dog bone, and a straight bar with rounded ends read
    as a key. A receiver has a curved waist that is thinner than either cup, and
    two flattened cups of different sizes, each turned to follow the arc.
    """
    parts = []
    # The curved waist: an arc, thick enough to read at 32 and thin beside the cups.
    parts.append('<path d="M336,688 C336,470 470,336 688,336" stroke="#FFFFFF" '
                 'stroke-width="96" stroke-linecap="round" fill="none"/>')
    # The mouth cup, at the lower end: the larger of the two, flattened.
    parts.append('<ellipse cx="336" cy="688" rx="152" ry="104" fill="#FFFFFF" '
                 'transform="rotate(45 336 688)"/>')
    # The ear cup, at the upper end: smaller, flattened the other way.
    parts.append('<ellipse cx="688" cy="336" rx="124" ry="86" fill="#FFFFFF" '
                 'transform="rotate(45 688 336)"/>')
    # A grille in each cup, so the ends read as ear and mouth.
    parts.append('<ellipse cx="336" cy="688" rx="76" ry="42" fill="#2B7E4D" opacity="0.28" '
                 'transform="rotate(45 336 688)"/>')
    parts.append('<ellipse cx="688" cy="336" rx="58" ry="30" fill="#2B7E4D" opacity="0.28" '
                 'transform="rotate(45 688 336)"/>')
    return "".join(parts)


def files():
    """Install a file: Installer's job. An open box with the package inside."""
    parts = [_shadow(512, 828, 236, 26)]
    # The two open flaps, behind the box.
    parts.append('<path d="M258,430 L470,352 L470,470 L258,548 Z" fill="#D9BE96"/>')
    parts.append('<path d="M766,430 L554,352 L554,470 L766,548 Z" fill="#C9AC82"/>')
    # The package inside, standing up.
    parts.append('<rect x="392" y="352" width="240" height="230" rx="14" fill="#F4F1EC"/>')
    parts.append('<rect x="392" y="352" width="240" height="52" rx="14" fill="#E4DFD6"/>')
    parts.append('<rect x="470" y="404" width="84" height="84" rx="16" fill="#6C63C7"/>')
    parts.append('<path d="M492,430 L532,430 M512,414 L512,454" stroke="#FFFFFF" '
                 'stroke-width="12" stroke-linecap="round"/>')
    # The box, in front.
    parts.append('<path d="M268,540 L512,600 L756,540 L756,772 L512,832 L268,772 Z" '
                 'fill="#B98A5A"/>')
    parts.append('<path d="M268,540 L512,600 L512,832 L268,772 Z" fill="#C99A68"/>')
    parts.append('<path d="M512,600 L756,540 L756,772 L512,832 Z" fill="#A97C4F"/>')
    parts.append('<path d="M268,540 L512,480 L756,540 L512,600 Z" fill="#DDB184"/>')
    parts.append('<rect x="470" y="600" width="84" height="232" fill="#8E6540" opacity="0.55"/>')
    return "".join(parts)


# Held back until the redraw is agreed: Store is being redrawn because a white A
# on a blue plate is Apple's composition, and Phone because a round-lobed arc
# read as a dog bone at 32 px. Both are candidates here, not shipped icons.
CANDIDATES = {
    "store-awning": store_awning,
    "store-tag": store_tag,
    "store-basket": store_basket,
}

# Shot is not drawn: MacTahoe carries accessories-screenshot, and its artwork is
# shipped unmodified. The inventory in docs/icons-inventory.md says so per icon.
# What is drawn as an object today, and what is held. Declared at the end of the
# file, after every body is defined: an earlier binding would keep pointing at a
# body that was since rewritten, which is exactly what happened once.

# Plate gradients for the six, light and dark, chosen so the object keeps its
# contrast at every size: the object is light on a saturated plate.
PLATES = {
    # Deep amber, not the bright yellow it was: at 32 px a yellow plate and the
    # pad's yellow binding merged into one block and the perforation vanished.
    # In the reference the yellow is the binding and nothing else, so the plate
    # is the only colour that moves.
    "io.zient.Notes": ("#8A5A0B", "#5C3A05"),
    "io.zient.Preview": ("#3FA6C8", "#1D6F8C"),
    "io.zient.Files": ("#8A6A4A", "#5E452C"),
}


def notes():
    """Notes: a pad inside the plate, with its own rounded silhouette.

    The fault this fixes is structural, not cosmetic: a rectangular object inside
    a squircle is clipped at the corners whatever its size, so shrinking it does
    not help. The pad is therefore a rounded body of its own - radius 44 on a
    716 px pad - and it sits inside the plate with clearance on every side.

    Fit, as fractions of the plate: extent 0.800 across and 0.860 down,
    clearance 0.100 left, 0.070 top, 0.100 right, 0.070 bottom, optical centre
    at (0.500, 0.485) of the plate. The safe area is 0.871 of the plate, which is
    where a squircle of exponent 5 meets its own diagonal (2 ** (-1/5)), so a
    body inside 0.871 can never touch the outline; tools/appobjects.check_fit()
    fails the build if one does.

    The reference is macOS's own Notes icon: a pad, a yellow binding strip with
    a perforation under it, white ruled paper, a soft shadow, and no pencil -
    the pencil was ours and the real icon does not carry one.
    """
    plate = 896.0
    x0 = 64 + 0.100 * plate          # 153.6
    y0 = 64 + 0.070 * plate          # 126.7
    w = 0.800 * plate                # 716.8
    h = 0.860 * plate                # 770.6
    parts = []
    parts.append('<g filter="url(#obj-drop)">')
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="44" '
                 'fill="url(#obj-paper)"/>' % (x0, y0, w, h))
    parts.append('</g>')
    # The binding: a yellow band, rounded with the pad, and the perforation.
    parts.append('<path d="M%.1f,%.1f a44,44 0 0 1 44,-44 h%.1f a44,44 0 0 1 44,44 v%.1f '
                 'h-%.1f Z" fill="url(#obj-binding)"/>'
                 % (x0, y0 + 44, w - 88, 0.145 * h, w))
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="8" fill="#C9A227" '
                 'opacity="0.5"/>' % (x0, y0 + 0.145 * h, w))
    for index in range(40):
        parts.append('<circle cx="%.1f" cy="%.1f" r="4.4" fill="#FFFFFF" opacity="0.55"/>'
                     % (x0 + 30 + index * (w - 60) / 39.0, y0 + 0.115 * h))
    # Nine rules: fewer than the reference's eleven, because ours are drawn at a
    # larger size and eleven of them would read as texture at 32 px.
    for index in range(9):
        y = y0 + 0.26 * h + index * (0.072 * h)
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="7" rx="3.5" '
                     'fill="#9AA3AF" opacity="0.6"/>' % (x0 + 40, y, w - 80))
    # A lit edge down the pad's left, a shade down its right.
    parts.append('<rect x="%.1f" y="%.1f" width="12" height="%.1f" fill="#FFFFFF" '
                 'opacity="0.45"/>' % (x0 + 4, y0 + 0.16 * h, 0.82 * h))
    parts.append('<rect x="%.1f" y="%.1f" width="18" height="%.1f" fill="#000000" '
                 'opacity="0.06"/>' % (x0 + w - 22, y0 + 0.16 * h, 0.82 * h))
    return "".join(parts)


# Every object's silhouette, as (x0, y0, x1, y1) on the 1024 canvas. check_fit()
# holds each one inside the plate's safe area, so nothing can be clipped.
BBOX = {
    "io.zient.Notes": (153.6, 126.7, 153.6 + 716.8, 126.7 + 770.6),
}

# The safe area: a squircle of exponent 5 meets its own diagonal at 2 ** (-1/5)
# of its side, so a body inside that fraction, centred, can never touch the
# outline. Measured from the shape we draw, not guessed.
SAFE = 2.0 ** (-1.0 / 5.0)


def check_fit(name, bbox=None):
    """Raise unless an object's silhouette sits inside the plate's safe area.

    A rectangular body inside a squircle is clipped at the corners whatever its
    size: the fault is the shape, not the scale. This is the guard that makes
    that unshippable - it is called by tools/icons-build.py for every object
    icon, so a body that reaches the outline fails the build rather than
    appearing clipped in a frame.
    """
    bbox = bbox or BBOX.get(name)
    if bbox is None:
        raise ValueError("%s: no silhouette recorded, so its fit cannot be checked" % name)
    side = 1024 * 0.875
    origin = (1024 - side) / 2.0
    safe = side * SAFE
    safe_origin = (1024 - safe) / 2.0
    x0, y0, x1, y1 = bbox
    problems = []
    if x0 < safe_origin:
        problems.append("left clearance %.1f px, needs %.1f" % (x0 - origin, safe_origin - origin))
    if y0 < safe_origin:
        problems.append("top clearance %.1f px, needs %.1f" % (y0 - origin, safe_origin - origin))
    if x1 > 1024 - safe_origin:
        problems.append("right clearance %.1f px, needs %.1f" % (1024 - origin - x1, safe_origin - origin))
    if y1 > 1024 - safe_origin:
        problems.append("bottom clearance %.1f px, needs %.1f" % (1024 - origin - y1, safe_origin - origin))
    if problems:
        raise ValueError("%s does not fit its plate: %s" % (name, "; ".join(problems)))
    return {
        "extent_w": (x1 - x0) / side,
        "extent_h": (y1 - y0) / side,
        "clearance": (x0 - origin, y0 - origin, 1024 - origin - x1, 1024 - origin - y1),
        "optical_centre": ((x0 + x1) / 2.0 / 1024, (y0 + y1) / 2.0 / 1024),
    }


OBJECTS = {
    "io.zient.Notes": notes,
}

HELD = {
    "io.zient.Preview": preview,
    "io.zient.Files": files,
}
