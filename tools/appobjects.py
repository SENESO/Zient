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

LIGHT = (240, 140, 260)

DEFS = """
  <linearGradient id="obj-paper" x1="0" y1="0" x2="0.25" y2="1">
    <stop offset="0" stop-color="#FFFFFF"/>
    <stop offset="0.62" stop-color="#FBFBF9"/>
    <stop offset="1" stop-color="#EDEBE4"/>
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
  <linearGradient id="obj-blue" x1="0" y1="0" x2="0.2" y2="1">
    <stop offset="0" stop-color="#8FC0F5"/>
    <stop offset="0.45" stop-color="#3E86E8"/>
    <stop offset="1" stop-color="#1B5BB8"/>
  </linearGradient>
  <linearGradient id="obj-body" x1="0" y1="0" x2="0.25" y2="1">
    <stop offset="0" stop-color="#6E767F"/>
    <stop offset="0.5" stop-color="#4A5058"/>
    <stop offset="1" stop-color="#2C3137"/>
  </linearGradient>
  <linearGradient id="obj-cardboard" x1="0" y1="0" x2="0.2" y2="1">
    <stop offset="0" stop-color="#D8B183"/>
    <stop offset="0.55" stop-color="#B98A5A"/>
    <stop offset="1" stop-color="#8E6540"/>
  </linearGradient>
  <linearGradient id="obj-card1" x1="0" y1="0" x2="0.15" y2="1">
    <stop offset="0" stop-color="#B9A8F2"/>
    <stop offset="1" stop-color="#6C5ACB"/>
  </linearGradient>
  <linearGradient id="obj-card2" x1="0" y1="0" x2="0.15" y2="1">
    <stop offset="0" stop-color="#A9B6F0"/>
    <stop offset="1" stop-color="#5566C4"/>
  </linearGradient>
  <linearGradient id="obj-card3" x1="0" y1="0" x2="0.15" y2="1">
    <stop offset="0" stop-color="#9FCDF2"/>
    <stop offset="1" stop-color="#3F82C9"/>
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
    """Notes: the pad itself. macOS parent: Notes, measured.

    Measured off macOS's own Notes icon (File:Apple Notes (macOS).png, 380 px
    canvas): the artwork spans 0.845 of the canvas across and 0.982 down, with
    margins 0.079 left, 0.005 top, 0.076 right and 0.013 bottom. The pad is its
    own rounded body, radius 44, so nothing is clipped; the binding is the only
    yellow in the icon; the paper is near white; there is no pencil, because the
    reference has none.
    """
    parts = []
    parts.append('<g transform="translate(512,512) scale(0.98) rotate(-4) translate(-512,-512)">')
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
      the band spans 36 px of 512 at the ear end, 56 at the middle and 65 at the
      mouth end - the mouth end is wider, and that difference is what reads at
      32 px

    The shape is the reference's: a band that bows down and to the left, an ear
    cup at the top left and a larger mouth cup at the bottom right, both turned
    to follow the band. A straight bar with two round lobes reads as a bone and a
    symmetric one reads as a pipe; both were tried and both were wrong.
    """
    plate = 896.0
    origin = 64.0
    cx = origin + 0.504 * plate
    cy = origin + 0.493 * plate
    half = 0.636 * plate / 2.0           # 285
    ear = (cx - half + 58, cy - half + 58)
    mouth = (cx + half - 58, cy + half - 58)
    parts = []
    parts.append('<g filter="url(#obj-sheen)">')
    parts.append('<path d="M%.1f,%.1f A%.1f,%.1f 0 0 0 %.1f,%.1f" stroke="#FFFFFF" '
                 'stroke-width="96" stroke-linecap="round" fill="none"/>'
                 % (ear[0], ear[1], half * 1.28, half * 1.28, mouth[0], mouth[1]))
    parts.append('<rect x="%.1f" y="%.1f" width="152" height="184" rx="72" fill="#FFFFFF" '
                 'transform="rotate(-45 %.1f %.1f)"/>'
                 % (ear[0] - 76, ear[1] - 92, ear[0], ear[1]))
    parts.append('<rect x="%.1f" y="%.1f" width="196" height="222" rx="92" fill="#FFFFFF" '
                 'transform="rotate(-45 %.1f %.1f)"/>'
                 % (mouth[0] - 98, mouth[1] - 111, mouth[0], mouth[1]))
    parts.append('</g>')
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
    """Search / launcher: a fan of cards. No macOS parent, and a decision.

    The magnifier had to go: Preview already carries a glass, and two magnifiers
    in one grid read as one thing. Spotlight's glass is a menu-bar glyph rather
    than an app icon, so there is nothing to copy. A launcher's job is "every
    application in one place", and the object for that is a deck of cards fanned
    out - not a grid of tiles, which is what Launchpad is, and not a glass. The
    fan survives 32 px because the three edges stay separate at that size.
    """
    parts = []
    for index, angle in enumerate((-18, -4, 10)):
        parts.append('<g transform="rotate(%d 512 560)">' % angle)
        parts.append('<g filter="url(#obj-drop)">')
        parts.append('<rect x="%d" y="196" width="440" height="640" rx="52" '
                     'fill="url(#obj-card%d)"/>' % (292 - index * 6, index + 1))
        parts.append('</g>')
        parts.append('</g>')
    parts.append('<g transform="rotate(10 512 560)">')
    parts.append('<rect x="316" y="248" width="392" height="248" rx="34" fill="#FFFFFF" '
                 'opacity="0.28"/>')
    parts.append('<circle cx="512" cy="372" r="54" fill="#FFFFFF" opacity="0.9"/>')
    parts.append('</g>')
    return "".join(parts)


def store():
    """Store: a plate app, App Store's job. Blue plate, our composition.

    App Store is one of the few macOS icons that really is a plate, so Store
    keeps the measured plate and carries a white composition on it. Ours is not
    Apple's "A": it is three stepped tiles with a download badge, which says
    "applications, arriving" and belongs to the grid it sits in.
    """
    parts = []
    for index in range(3):
        y = 296 + index * 118
        inset = index * 26
        parts.append('<rect x="%d" y="%d" width="%d" height="102" rx="26" '
                     'fill="#FFFFFF" fill-opacity="%.2f"/>'
                     % (296 + inset, y, 430 - 2 * inset, 0.5 + 0.18 * index))
    parts.append('<circle cx="686" cy="736" r="128" fill="#FFFFFF"/>')
    parts.append('<path d="M686,668 L686,768 M640,724 L686,774 L732,724" stroke="#2E7BE6" '
                 'stroke-width="28" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    parts.append('<path d="M616,798 L756,798" stroke="#2E7BE6" stroke-width="28" '
                 'stroke-linecap="round"/>')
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
