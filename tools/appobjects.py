"""The six app icons that are objects rather than glyphs on a plate.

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


def store():
    """App Store's job, our tools: a white A made of a pencil, a ruler, a brush."""
    parts = []
    # The A's two legs, as round-capped bars.
    parts.append('<g stroke-linecap="round" fill="none">')
    parts.append('<path d="M352,772 L512,268" stroke="#000000" stroke-opacity="0.18" '
                 'stroke-width="104" transform="translate(6,10)"/>')
    parts.append('<path d="M672,772 L512,268" stroke="#000000" stroke-opacity="0.18" '
                 'stroke-width="104" transform="translate(6,10)"/>')
    parts.append('<path d="M352,772 L512,268" stroke="#FFFFFF" stroke-width="104"/>')
    parts.append('<path d="M672,772 L512,268" stroke="#FFFFFF" stroke-width="104"/>')
    parts.append('</g>')
    # The pencil at the foot of the left leg: a wooden cone with a graphite point.
    parts.append('<path d="M286,838 L352,772 L418,838 L352,904 Z" fill="#F3E3C8"/>')
    parts.append('<path d="M286,838 L352,772 L418,838 Z" fill="#F7EDD9"/>')
    parts.append('<path d="M320,804 L352,772 L384,804 L352,836 Z" fill="#3A3F45"/>')
    # The ruler: the crossbar, with four ticks along its top edge.
    parts.append('<rect x="380" y="548" width="264" height="120" rx="24" fill="#FFFFFF"/>')
    parts.append('<rect x="380" y="548" width="264" height="34" rx="17" fill="#E6E9EE"/>')
    for tick in range(4):
        x = 424 + tick * 60
        parts.append('<rect x="%d" y="556" width="16" height="40" rx="8" fill="#12459C"/>' % x)
    # The brush at the foot of the right leg: ferrule, then bristles.
    parts.append('<path d="M700,700 L742,742 L700,784 L658,742 Z" fill="#D8DEE6"/>')
    parts.append('<path d="M742,742 L784,784 L742,826 L700,784 Z" fill="#2F3640"/>')
    parts.append('<path d="M742,742 L784,784 L742,826 Z" fill="#1E242B"/>')
    return "".join(parts)


def notes():
    """Notes: a ruled pad, a leather band across the top, a pencil on it."""
    parts = [_shadow(512, 846, 250, 26)]
    parts.append('<rect x="286" y="214" width="452" height="608" rx="34" fill="#FFFFFF"/>')
    parts.append('<rect x="286" y="214" width="452" height="608" rx="34" fill="#000000" '
                 'opacity="0.06"/>')
    for index in range(6):
        y = 400 + index * 66
        parts.append('<rect x="352" y="%d" width="320" height="14" rx="7" fill="#C9CDD4"/>' % y)
    # The leather band, and the stitching line across it.
    parts.append('<rect x="286" y="214" width="452" height="112" rx="34" fill="#8A5A2B"/>')
    parts.append('<rect x="286" y="300" width="452" height="26" fill="#8A5A2B"/>')
    parts.append('<rect x="330" y="268" width="364" height="6" rx="3" fill="#C08A4E" '
                 'opacity="0.7"/>')
    # The pencil, lying across the band.
    parts.append('<g transform="rotate(-14 512 300)">')
    parts.append('<rect x="336" y="276" width="352" height="46" rx="10" fill="#F2C14E"/>')
    parts.append('<rect x="336" y="276" width="352" height="16" rx="8" fill="#FBE29A"/>')
    parts.append('<path d="M688,276 L740,299 L688,322 Z" fill="#E8D9BE"/>')
    parts.append('<path d="M718,290 L740,299 L718,308 Z" fill="#3A3F45"/>')
    parts.append('<rect x="336" y="276" width="34" height="46" rx="10" fill="#D9A93A"/>')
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
    """Phone: a handset on a green field. No macOS parent; FaceTime is nearest."""
    # A receiver, drawn as a bar with a wider ear and mouth end, tilted 45
    # degrees: the arc with two balls read as a bone at 32 px.
    parts = []
    parts.append('<g transform="rotate(-45 512 512)">')
    parts.append('<rect x="252" y="446" width="520" height="132" rx="66" fill="#FFFFFF"/>')
    parts.append('<rect x="252" y="404" width="168" height="216" rx="80" fill="#FFFFFF"/>')
    parts.append('<rect x="604" y="404" width="168" height="216" rx="80" fill="#FFFFFF"/>')
    # A dark grille in each end, so the two ends read as ear and mouth.
    parts.append('<rect x="298" y="470" width="76" height="84" rx="30" fill="#2B7E4D" '
                 'opacity="0.35"/>')
    parts.append('<rect x="650" y="470" width="76" height="84" rx="30" fill="#2B7E4D" '
                 'opacity="0.35"/>')
    parts.append('</g>')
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


OBJECTS = {
    "io.zient.Store": store,
    "io.zient.Notes": notes,
    "io.zient.Preview": preview,
    "io.zient.Shot": shot,
    "io.zient.Phone": phone,
    "io.zient.Files": files,
}

# Plate gradients for the six, light and dark, chosen so the object keeps its
# contrast at every size: the object is light on a saturated plate.
PLATES = {
    "io.zient.Store": ("#2E7BE6", "#12459C"),
    "io.zient.Notes": ("#D9A233", "#AE7414"),
    "io.zient.Preview": ("#3FA6C8", "#1D6F8C"),
    "io.zient.Shot": ("#5A6068", "#31363C"),
    "io.zient.Phone": ("#45A168", "#25704A"),
    "io.zient.Files": ("#8A6A4A", "#5E452C"),
}
