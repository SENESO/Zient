# The icon spec

One document for the icon set, so that a new icon is drawn to a rule instead of
to taste, and so that a reviewer can say which rule an icon breaks rather than
that it "feels wrong". Every number here is either measured off the reference
set or stated once and derived from everywhere else; where a number is ours
rather than measured, it says so.

The direction comes from Apple's own guidance for app icons, quoted by two
independent write-ups of the macOS HIG: "App icons combine a rounded-rectangle
shape, a front-facing perspective, and a consistent drop shadow to provide a
unified visual experience", with the surrounding rules "make real objects look
real", "establish a single focus point", "embrace simplicity" and "consider
depicting a familiar tool to communicate what people use your app to do".

That sentence names the three things a set has to share, and they are the three
rules below. The rest of the document is what those three need to be
enforceable.

## 1. The frame: one rounded rectangle, filled

**Every icon fills the tile.** The rounded rectangle is the shape of an icon, not
a background behind it: the pad IS the shape, the print IS the shape. An object
floating inside the frame with a margin of its own reads as a different kind of
thing beside one that fills it, which is why the set looked unrelated.

- The frame is **0.875 of the tile** - 56 of 64 px in the dock, 896 of 1024 in
  the artwork - which is where the plated icons already sit. One number for the
  artwork and the dock, not two.
- Corner radius: **22.8% of the frame's side**, measured off the shipped
  MacTahoe set (tools/iconplate.py, `PLATE_RADIUS`). The same radius on every
  icon.
- Footprint: the silhouette's bounding box fills the frame. Its larger axis is
  0.875 of the tile and its smaller axis is at least **0.80 of the tile** -
  an aspect no narrower than 0.91, so nothing reads as a stripe inside a square.
  A clock is a circle inscribed in the frame, not a circle with a margin round
  it; a pad is the frame with a binding, not a pad with a border.
- The dock normalises third-party artwork into the same box (its ink box scaled
  to 0.875 of the tile), which is a size rule and not a restyle: see section 6.

The reference numbers in `docs/icons-inventory.md` measured artwork *inside* its
canvas - Notes at 0.845 x 0.982 of a 1024 canvas. They describe the reference
icon, which fills its own shape; applying them as a margin was the mistake that
made our objects float. They stay in the inventory as the record of what the
reference does, and this rule governs what we draw.

## 2. Front-facing perspective

**Every icon faces the viewer.** No tilt, no rotation, no fan, no perspective.
A tilted print, a tilted tag and a fanned deck each break the set on their own.

An icon that genuinely needs an angle is an exception and is listed here with
its reason and its angle. There are no exceptions today; the four icons that had
one are being redrawn.

## 3. One light, one shadow

**Light at 225 degrees.** In SVG coordinates (x right, y down) the light sits up
and to the left at 45 degrees. Everything follows from it:

- Every body gradient runs along that axis: `x1="0" y1="0" x2="1" y2="1"`.
- The specular point light is on the same line: `fePointLight x="154" y="154"
  z="256"` on the 1024 canvas.
- The shadow falls the opposite way, at 45 degrees.

**One shadow for the set:** offset `dx=14 dy=14`, blur `18`, opacity `0.42`,
drawn by `obj-drop` and by nothing else. No second shadow, no per-icon tuning,
and no shadow inside a plate - a plate app's composition sits on the plate, not
on the wallpaper.

## 4. Materials

Four materials, each a fixed set of gradient stops derived from one base colour
plus whether it may take a specular highlight. A part picks a material and a
base colour; it does not pick stops. The stops are mixed with white and black by
these fractions:

| material | lit stop | mid | shade stop | specular | exponent | what it is for |
| --- | --- | --- | --- | --- | --- | --- |
| matte | +14% white | 0.55 | +20% black | none | - | paper, card, cardboard, painted metal |
| gloss | +34% white | 0.45 | +26% black | 0.45 | 42 | coated colour: the binding, the plates, the cards |
| metal | +52% white | 0.50 | +38% black | 0.60 | 60 | brushed or anodised metal: the clock's bezel |
| glass | +46% white | 0.30 | +30% black | 0.50 | 30 | lenses, loupes, transparent covers |

A part that needs a colour the four materials cannot produce is a part that
needs a new material, added to this table with its numbers, not a part with
hand-written stops.

## 5. Colour range

One set does not shout: no icon's most saturated 5% of pixels may exceed
**S = 0.85**, and the value of every opaque artwork pixel stays inside
**V = 0.40 to 1.00**. The paper and the plates sit at the top of that range on
purpose; nothing sits below 0.40, which is where a shape stops reading as a
material and starts reading as a hole.

## 6. What this spec does not cover

**Third-party icons keep their own artwork.** Firefox, Terminal, Help, Printers,
Language Support, Winetricks and the rest are other people's icons, and macOS
shows Firefox's real icon among Apple's for the same reason. They are not
restyled, not recoloured and not plated to match ours; the dock's optical box
normalisation is the only thing applied to them, and that is a size rule, not a
restyle. Any later attempt to make them "consistent" is out of scope by this
paragraph.

## 7. Enforcement

- `tools/appobjects.py` carries the numbers: `LIGHT`, `SHADOW`, `BODY_RADIUS`,
  `PLATE_RADIUS`, `OPTICAL_BOX`, `MATERIALS` and `GRADIENTS`. Nothing in an icon
  function writes a gradient stop or a shadow parameter of its own.
- `tests/test_icon_spec.py` holds the generated files to this document: one
  shadow, its four numbers, the light's position, the gradient direction, the
  corner radius, and no hand-written stop outside the material table.
- `tools/icon-audit.py --spec --frame PATH` measures the footprint, the rotation
  and the colour range off a render and writes the frame.
- The measurement frame (footprint, perspective, shadow) is produced by
  `tools/icon-audit.py --spec` and travels with the report that claims an icon
  meets this document.
