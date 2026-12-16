# Design language: material, motion, and a performance budget

The standard: a rich system that does not look cheap. That comes before the feature
count.

## 1. Material: glass, not transparency

| Element | Value | Note |
|---|---|---|
| Surface opacity | 62% for the top layer, 74% for the layer under it | Layers: window over sidebar over card |
| Background blur | 24px in the full mode, 12px in the reduced one | Computed once per surface, not every frame |
| Desaturation | 12% | So the colour behind does not shout |
| Rim light | 1px, white at 18% by day and 14% at night | Only on the edge facing the light |
| Inner glow | A 1px inner shadow in the raised surface's colour | Gives a sense of thickness |
| Radii | 12px for windows, 10px for cards, 8px for buttons, 6px for small items | No exceptions |
| Shadow | Tinted with the content's colour, not grey: `shadow: 0 8px 24px rgba(accent, 0.18)` | A grey shadow is the first thing that gives a design away |

**The order that creates depth:** the desktop background (blurred, 74%) -> the window
(62% + rim) -> the card (raised surface, no transparency) -> the interactive element
(light fill). Each layer raises brightness by 4% and no more.

## 2. Motion: spring, not a straight line

| Motion | Value |
|---|---|
| Window open | scale from 0.94 + fade, springy `cubic-bezier(0.2, 0.9, 0.2, 1)`, 220ms |
| Close | scale to 0.97 + fade, 140ms |
| Dock icon magnification | 1.25x under the pointer, with a springy settle, 180ms |
| Card lift | 2px up + a deeper shadow, 120ms |
| Button press | scale 0.97, 90ms |
| Panel appearing | slides 8px from the edge + fade, 180ms |
| Page switch | fade + 4px slide, 160ms |

**Rule:** no `linear`, no motion longer than 250ms, and no motion for something that
is not visible.

## 3. The performance budget

| Number | Limit | Confirmed? |
|---|---|---|
| CPU idle on a still desktop | <= 1% | **Not confirmed** - needs the laptop |
| GPU idle on a still desktop | <= 2% | **Not confirmed** |
| Repaints on a still desktop | zero continuous repaints | Confirmed in the code: blur is computed on change only |
| 1080p motion on integrated graphics | 60 frames/s, no stutter | **Not confirmed** |
| Material memory | <= 24 MB per active window | **Not confirmed** |
| Battery in an idle session | <= 3%/hour | **Not confirmed** |

**The mitigation ladder, four grades chosen from the hardware:**

1. Full glass: 24px blur + 12% desaturation + rim.
2. Reduced blur: 12px, no desaturation.
3. Flat translucent fill: 88% with no blur, rim kept.
4. Opaque: the surface colour, plain.

The grade is chosen from the GPU type and memory, and the step down happens silently.
There is no setting called "glass quality" in the interface.

**What was dropped from the material because it does not fit the budget:** a real
reflection on the edges (needs a shader per surface), and blur that moves behind a
window while it moves (a repaint every frame).

## 4. Dark and light: two sets, not one inverted

The tokens are in `mkosi.extra/usr/share/zient/theme/tokens.json`, and both sets have
to carry the same names. The test fails if a colour exists in one mode and not the
other.

**One file per mode.** GTK does not know `prefers-color-scheme`, and there are no
custom properties (`--x`) in `@define-color`, so any attempt to put both modes in one
file produces declarations GTK rejects. So the generator writes two files: `gtk.css`
for light and `gtk-dark.css` for dark, and the session picks one. A token missing from
one mode cannot slip through, because each file is generated from one set.

And shadows: `@define-color` takes a colour only, so a shadow became a colour
(`shadow-color`) and a length (`shadows.card`) that the generator combines. And blur
(`material.blur`) came out of the CSS entirely: GTK cannot blur what is behind the
window, so that belongs to the compositor (`docs/compositor.md`).

| Token | Light | Dark | What changes in the material |
|---|---|---|---|
| `surface` | `#FBF9F6` | `#0B0E17` | - |
| `surface-raised` | `#FFFFFF` | `#161B26` | - |
| `material-tint` | white 72% | black 68% | The colour the blur mixes with |
| `rim` | white 32% | white 14% | Less shine at night |
| `text` | `#14161A` | `#F2F4F8` | - |
| `text-dim` | `#5A5F68` | `#A6AEBC` | - |
| `border` | `#00000012` | `#FFFFFF14` | - |
| `accent` | `#2F6BFF` | `#6E9BFF` | The dark one is lighter so it shows on dark |
| `danger` | `#C62828` | `#FF6B6B` | - |
| `shadow` | `rgba(40,60,110,0.14)` | `rgba(0,0,0,0.55)` | The shadow's direction and strength differ |

**Switching:** automatic at sunset and sunrise (from
`org.gnome.desktop.interface color-scheme` with `night-light`), and manual from the
top bar and from Settings. The wallpaper switches with it, and `picture-uri-dark` is
set by the wallpaper work.

**How it is applied:** `tools/theme-build.py` reads `tokens.json` and writes
`/etc/gtk-4.0/gtk.css`, and every GTK4 app on the machine reads that file. Both names
always exist (`zient-light-*` and `zient-dark-*`), and our own surfaces take a
`.zient-dark` class when the session is dark. **No media query**, because GTK4 does not
support them reliably, and the test fails if one appears in the file.

**Apps we do not draw ourselves:** they follow the mode from `color-scheme` in
`org.gnome.desktop.interface` + libadwaita, and anything that is not GTK takes it from
the `org.freedesktop.portal.Settings` portal. No app is force-tinted.

## 5. Where the shell cannot follow, and what following would cost

| Thing | Does the shell do it? | Cost |
|---|---|---|
| The glass material in our windows | **Yes**, with GTK4 CSS on `/etc/gtk-4.0/gtk.css` | No extra cost |
| Blur behind the window itself | **No**. mutter only blurs behind the overview | A shader in mutter: a level-3 patch, maintenance with every release |
| A moving rim on the window edge | **No** | The same shader |
| Dock icon magnification | **No**, Ubuntu Dock offers no hover magnification | Needs a separate change in the shell |
| Window open motion (scale 0.94) | **Partly**. mutter fades; the scale needs a `scale` setting in the shell | An extension of ours, not a patch |
| Menu and panel motion | **No** in GNOME | An extension of ours |
| Tinted shadow | **Yes** in our windows, **no** for other people's windows | - |
| Login screen with the same material | **No**, gdm draws with GTK3 | A full gdm theme, or our own gdm later |

**What we do today:** every surface we draw ourselves (the store, our Settings, our
windows, our dialogs) gets the material and the motion in full. **What waits for level
3:** blur behind other people's windows, a moving rim, and a login screen with the
material.

## 6. The "it looks cheap" checklist

- [ ] One icon family, one stroke width, one radius. Mixing styles = failure.
- [ ] One font in all its weights, and one fixed scale. No system font appears in a
      surface of ours.
- [ ] Our own mouse cursor, our own window buttons, our own selection colour, our own
      scrollbars. A default cursor or a default scrollbar on screen = failure.
- [ ] Spacing on a 4px grid, and nothing glued to an edge.
- [ ] An empty state that says something useful and suggests the next step, not
      "nothing here".
- [ ] Every dialog, toast and progress bar drawn by us in the same material, not the
      toolkit's default shape.
- [ ] Real content everywhere: real names, sizes and descriptions. Placeholder text
      looks cheap immediately.
- [ ] No default text on the boot screen, no default GRUB, no default installer look.

**What is still a default for us, written here rather than forgotten:**
1. Icons: we started our own family (34 symbolic icons on one grid). The rest still
   comes from Adwaita through `Inherits`, and whatever we have not drawn comes from
   there.
2. The cursor: Adwaita. No cursor of ours.
3. Scrollbars: Adwaita's default.
4. The font: Inter, with a scale of 7 styles in `tokens.json` (section 8).
5. The login screen: gdm in Ubuntu's look with our logo.
6. The installer: Calamares in a near-default look.

Each of those is on the "makes it look cheap" list until it is done.

## 7. The guards

- `tests/test_theme.py`: the tokens' names have to match between the two modes, and
  every surface of ours has to use the tokens rather than a fixed colour.
- A colour written in code (`#RRGGBB` or `rgb(`) in any file of ours = failure, except
  in `tokens.json`.

## 8. The type scale

One font, one scale, one unit. The unit is **pt**, not px, because GNOME's own setting
(`font-name='Inter 11'`) is in that scale, and we should not have two scales saying
different things.

| Style | Size | Weight | Line height | Where |
| --- | --- | --- | --- | --- |
| `zient-caption` | 9pt | 400 | 1.35 | Hints, detail under an item, counters |
| `zient-body` | 11pt | 400 | 1.45 | All ordinary text. This is the default |
| `zient-body-strong` | 11pt | 600 | 1.45 | An item's name, important text inside a line |
| `zient-title-3` | 12pt | 600 | 1.3 | A small section heading |
| `zient-title-2` | 13pt | 600 | 1.25 | A page heading |
| `zient-title-1` | 15pt | 600 | 1.2 | A screen's large heading |
| `zient-large-title` | 21pt | 600 | 1.15 | Login screen, welcome, first run |

Rules:

- A size not in this table is a bug. The test catches any `font-size` in the code
  outside the scale.
- No third weight besides 400 and 600. 500 looks wobbly in Inter at these sizes.
- No fake capitals (`text-transform: uppercase`). Arabic does not carry them, and
  English looks shouty.
- Technical text (code, a path, a command) uses `zient-mono` and nothing else.

## 9. Icons

One family, drawn by us, generated from `tools/icons-build.py` (the table is the
source, the SVG is the output). 34 symbolic icons so far.

The rules:

- A 16x16 grid, 1.5 stroke width, rounded caps, rounded corners. Any icon outside these
  rules fails the test.
- Drawn in black (`#000000`) only. GTK colours a symbolic icon itself, so if we put a
  colour in, that colour stays fixed in both modes and does not follow the theme.
- The name has to end in `-symbolic`, and the name is the one GTK and Adwaita ask for,
  so our icon wins without touching the app's code.
- `index.theme` sets `Inherits=Adwaita,hicolor`: what we drew takes priority, and what
  does not exist yet comes from Adwaita. No missing icon, and no empty space.
- The theme itself is enabled from `99_zient.gschema.override` with
  `icon-theme='Zient'`.

Still missing: application icons (a coloured square shape for each app of ours), the
distribution's own icon, the cursor, and the scrollbars. That is the work that comes
next, in that order.

## 10. Application icons: the shape system

The symbolic family is now one family. Application icons have to look like the same
family next to it in the dock, the store and the launcher, and have to read **cleanly**
at the dock size (64 px), not at 1024.

**The geometry, in numbers:**

| Element | Value | Why |
| --- | --- | --- |
| Canvas | 1024x1024, the drawing fills the whole canvas | Apple asks for a square layer and cuts the corner itself (developer.apple.com HIG, app-icons); we cut it ourselves, so the shape is drawn inside the file rather than applied from outside |
| Corner | 26% of the width = 266 px on 1024 | Measured from Apple's own renderer, Icon Composer 27.2 (starck.studio/iconwright/guides/app-icon-corner-radius, read 15 December 2026). The 22.37% figure is the pre-Liquid-Glass corner and is not used |
| Shape | superellipse, solved exponent = 3.188 | A continuous corner has no single radius, so "26%" hangs on the diameter: R(n)=sqrt(2)*(c/2)*2^(-1/n)/(n-1), and R=266.24 comes out at n=3.188. Solved numerically in tools/iconplate.py, not by eye |
| Gradient | vertical, top = the base +10% lightness, bottom = the darker colour | The light comes from above in every icon, and no icon has inverted lighting |
| Inner edge | white 18% at 4 thickness on 1024 | Our choice; it gives the shape an edge without looking like a border |
| Glyph | 55% of the canvas, measured on the glyph's own ink rather than its box | Phosphor Fill (MIT, @phosphor-icons/core 2.1.1), copied by tools/phosphor_fill.py with the licence in tools/phosphor/LICENSE. The glyph's ink fills 69%-100% of its box, so each glyph is placed by its own box so the eye compares shapes rather than sizes |
| Glyph: why Fill rather than stroke | Solid drawing | A 1.5 stroke on a 16 grid, blown up on a coloured plate, becomes a hair and disappears at dock size |
| The size that decides | 64 px (the dock) | The large number (1024) is for print and the store, and the judgement is at 64 |

**Colours:** every app has one colour, and both (light and dark) have to reach at least
**3:1** against white, or the glyph turns to mud at dock size. The test computes that
ratio with the WCAG formula, not by taste. The first run caught the Notes colour at
2.16:1, and it was changed.

**Forbidden:** letters inside an application icon, a gradient with more than two
colours, a shadow inside the icon itself (the dock and the launcher draw the shadow),
and any icon lit from below.

**The distribution mark** is built on the same plate and the same proportions, and its
glyph is the letter Z, not text, so it draws the same on any machine with no font.

The letter is **solid**, not drawn with a stroke. The first version used the family's
strokes (1.5 on a 16 grid), and at 32 px the stroke goes and the whole mark turns to
mud. Apple's mark and Microsoft's mark are both solid shapes with no stroke inside, and
that is the standard we measure against at this size.

And the depth inside the letter itself: the top and bottom bars are the front face in
full white, and the letter's diagonal is the back face, white at 50%. One value
changes, and the shape stays one shape at 32. We tried the letter split down the
diagonal (the back face takes the bottom bar, so the letter looks half sunk in shadow),
and we tried two overlapping letters (it looks like a smudged print), and both were
dropped at 32.

In the places the mark appears small (the boot screen, the installer header, the
installer icon, the "About" panel, the login screen) there are no hand-drawn files: one
table in the generator (`SURFACES`) says which shape and which size each surface wants.
The light surface takes the plate, and the dark surface takes the letter alone with no
plate, because the navy plate disappears on a near-black background. The PNGs are
generated from the same source and kept in the repo, and a test opens each one and
confirms its size and that its colours are the mark's colours.

The three files GNOME looks for (`distributor-logo`, `distributor-logo-zient`,
`zient-logo`) are generated from the same source, and a test catches it if they drift
apart.

Still missing: raster (PNG) icon sizes for the places that do not read SVG, the mouse
cursor, the scrollbars, and the login screen and installer.

## 11. Cursors

The mouse cursor is the only thing in the interface that moves with the hand, so any
mistake in it is felt immediately. The rules:

| Element | Value | Why |
| --- | --- | --- |
| Grid | 32x32 | The same grid as the icons, and the drawing is measured with the same ruler |
| Body | white (`#FFFFFF`) | Shows on any background |
| Outline | `#1B1B1B` at 1.5 | Shows on light and dark backgrounds, and needs no shadow |
| Sizes | 24, 32, 48, 64 | 24 is the default, 48 for high-density screens |
| Hotspot | in the table, on a 32 grid | An arrow whose hotspot is not on its tip clicks somewhere else |

**The generator:** `tools/cursors-build.py`. It writes Xcursor files itself (the magic,
the TOC, each image's header, and the pixels in ARGB order multiplied by the alpha), so
the image needs no `xcursorgen` on the build machine. A cursor file written wrongly
does not fail at build time, it fails at the user as a cursor that does not appear, so
the test reads the file back and confirms every field, and that the hotspot is inside
the image at every size.

**The names:** every shape in the table has a primary name and its aliases
(`left_ptr`, `hand2`, `xterm`, `fleur`, `sb_h_double_arrow`, `forbidden`...) so any app
looking for one of the standard X names finds it. The test catches any file in the
folder that is not in the table, because that is the trace of an old set.

**Known:** the set is built on `Adwaita` as its source (`Inherits=Adwaita`), so a shape
we have not drawn (like `dnd-none`) comes from there instead of disappearing.

**Still missing:** the set has not been tried on real X or Wayland; there is no
graphics server on the build machine. What was confirmed is that every file reads
correctly and every hotspot is inside the image.

## 12. Scrollbars

The scrollbar is the element touched most in a day, and the one least thought about.
The shape:

| Element | Value | Why |
| --- | --- | --- |
| Width at rest | 6 px | Thin so it does not eat the content |
| Width on approach | 10 px | It grows when the pointer comes near, not before |
| Edges | fully round (999) | A flat cap looks cut off |
| Track | transparent, no frame | A drawn track sticks to the content |
| Arrows | none | Every arrow is another thing a person has to aim at |

**The colours** are in the tokens, one set per mode, and the test computes the contrast
after putting the bar over the surface (WCAG, not by eye):

| Mode | At rest | On hover | While dragging |
| --- | --- | --- | --- |
| Light | 3.33:1 | 5.64:1 | 10.14:1 |
| Dark | 4.50:1 | 7.26:1 | 10.93:1 |

The minimum for a control is 3:1, and rest in both modes is above it. Any change that
brings a number below 3:1 fails the test, and is not discussed in review.

**Motion** comes from the same `motion`: 120 milliseconds on the spring curve, so the
bar thickens in the same rhythm as the rest of the interface.

**Still missing:** this CSS is generated and verified as text and contrast, but it has
not been loaded in a real GTK4, because there is no GTK4 on the build machine. The
first run on the laptop is what will prove GTK accepts the file and applies the rules.

## 13. Element states: no colour from Adwaita

Every state of every element has a token, the generator writes them, and no colour is
written by hand in the stylesheet. Measured in pixels off the render after the work:

| Element | Light | Dark |
| --- | --- | --- |
| Window surface | `#FBF9F6` | `#0B0E17` |
| Normal button / hover / pressed | `#FFFFFF` / `#F4F2EF` / `#EAE7E2` | `#161B26` / `#1D2432` / `#232B3C` |
| Primary button | `#2F6BFF` | `#6E9BFF` |
| Danger button | `#C62828` | `#FF8A8A` |
| Switch (track) | `#2F6BFF` | `#6E9BFF` |
| Switch handle | `#FFFFFF` | `#F2F4F8` |
| Selected row: background / text | `#2F6BFF` / `#FFFFFF` | `#6E9BFF` / `#0B0E17` |
| Sidebar | `#F1EEE9` | `#070910` |
| Popup menu | `#FFFFFF` | `#161B26` |
| Focus ring | `#2F6BFF` | `#6E9BFF` |

**The three traps in Adwaita**, each of which made a rule that looks right and does not
work:

1. Adwaita draws button fills with `background-image` (a gradient), so a
   `background-color` sits underneath it and does not show at all. It needs
   `background-image: none`.
2. Many states in Adwaita are written with a two-class selector, so a one-class rule
   loses on specificity however late it is loaded. The fix: repeat the class
   (`button.suggested-action.suggested-action`).
3. Some surfaces are drawn on a child node (`popover > contents`), not on the element
   itself.

And a fourth rule: a row takes its background from the row and its text from the label,
so a row colour alone leaves dark text on blue in dark mode (2.2:1 contrast). It needs
`row:selected label { color: ... }`.

## 14. Arabic in the same stack

`Inter` has no Arabic. When the stack names one family, Pango drops to another family
for each Arabic letter on its own, so the metrics differ from the Latin beside it, and
that is exactly what the brief says must not happen.

The stack is now: `Inter, "IBM Plex Sans Arabic", "Noto Sans Arabic", sans-serif`, and
`fonts-ibm-plex` is in the image (`mkosi.conf.d/20-packages-desktop.conf`), because a
family named in the stack and not installed is a promise, not a fact.

The proof that the Arabic family really makes a difference: we rendered the same scene
with the full stack and again with `Inter` alone, and the difference was 7.29% of the
pixels. If Pango had been dropping to the same family in both cases, the difference
would have been zero.

---

## 15. libadwaita windows: a `.libadwaita` file does nothing on Ubuntu

**Decision (13 December 2026): option 1.** libadwaita windows keep their official
look, there is no fork of libadwaita, and there is no `.libadwaita` file in the image.
The reason: that is a decision to take after a real first boot, when someone sees the
look with their own eyes rather than on paper; and because the second option carries the
same cost as the permanent fork decision 27 rejected. This item is closed until someone
sees the machine running and says otherwise.

**What the brief said:** an opt-in marker, an empty file named `.libadwaita` in the
theme's `gtk-4.0` folder.

**What was confirmed:** that file is not a mechanism in libadwaita itself. It is a
patch in Zorin OS's libadwaita, and Zorin's own developer documentation says a theme has
to place that file for Zorin to enable tinting for stock libadwaita windows. The
libadwaita inside Ubuntu 26.04 does not carry that patch, so the file would be copied
into the image, read by nobody, and the windows would keep their own look. (Source:
Zorin's developer documentation,
`help.zorin.com/docs/system-software/third-party-themes/`, read 13 December 2026.)

**We do not place the file.** An opt-in marker that promises something and does not do
it is worse than no marker: after that, anyone who sees the file assumes the windows are
being tinted, and when they ask why they are not, they will look in the wrong place.

**The three options, and this decision is the user's rather than ours:**

1. **Leave them as they are:** libadwaita windows (Settings, the new Nautilus and any
   GNOME app) keep their official look, and our own windows use our look. Zero
   maintenance, and a look that is not fully unified. This is the current state.
2. **Take Zorin's patch into libadwaita:** full tinting, but that is a fork of a core
   library that repeats with every GNOME release, and the same kind of cost we rejected
   in decision 27 (no mutter fork).
3. **Write a replacement:** not realistic. libadwaita redraws its own windows, and there
   is no interception point other than the patch.

What happens now: `zient-glass`, `zient-card` and all our surfaces are in
`/etc/gtk-4.0/gtk.css`, and they work in any GTK4 app that reads the theme, but
libadwaita ignores that theme on purpose (that is protection from above, not a gap in
our work).

---

## 16. The decision: look and behaviour like macOS, and our values became description rather than reference

**Decision (13 December 2026, from Eslam):** the look and the behaviour follow macOS to
the letter: a menu bar at the top, a dock that magnifies on hover, window buttons
(traffic lights) on the left with their exact behaviour including option-click, sheets
that come down from the window's title bar rather than a new dialog, Spotlight-style
search on `Super`, a Mission Control-style overview, and motion that feels like a spring
rather than a linear curve.

**What that decision means:** `tokens.json` is no longer the reference for motion and
measurements. The reference is now macOS's proportions, and our values describe how we
get there. Any token that exists is read that way from now on.

**What goes (not fixed, removed):**

| Thing | Why |
|---|---|
| The current motion vocabulary (`83/167/250/333ms` and Material curves) | Those are Microsoft's numbers, and the decision asks for Apple's feel |
| The `e1...e128` shadow ladder | A macOS shadow is softer and less spread; that ladder is replaced |
| The rule "accent for the primary action only" | macOS fills the selected sidebar row with the accent. That rule was right in the other direction |
| Our glass material (`.zient-glass`) | Replaced by vibrancy: the same idea, different values, and a different relationship with the background |
| Adwaita's measurements (row height, button padding) | Replaced by macOS proportions |
| The GNOME top bar as a final shape | Its place is right; its look and content have to change |
| The current window buttons (`button-layout` left only) | The order is right; the shape and behaviour are not |

**What stays:** the pipeline `tokens.json -> tools/theme-build.py -> gtk.css` (the
method, not the values), the rig and the capture method, the contrast tests over
backgrounds, the Arabic font stack, the wallpaper work, the whole store layer (catalog,
search, queue, window), the Wine colour generation, the pinned-extension policy, and all
the tools and tests.

**Three technical walls that have to be stated before anyone promises "exactly":**

1. **There are no springs in GNOME.** All shell animation is `Clutter.Timeline` with
   known curves; there is no spring physics. What we can do is a cubic-bezier curve very
   close to a spring, or an extension that runs the animation itself. Any talk of
   "spring" in the docs has to be written as "a curve that imitates a spring".
2. **The button behaviour, the sheets, the dock and the top menu are not settings.**
   Option-click on the green button, dock magnification on hover, the top menu, and the
   sheets: each one needs an extension or a patch, and each one's cost is in
   `docs/roadmap.md` (levels 2 and 3).
3. **No libadwaita adoption.** libadwaita windows (Settings and the rest) keep their own
   look (decision 15). "Exactly like macOS" in apps we do not draw ourselves is
   impossible without forking libadwaita, and decision 27 rejected that.

**The legal line:** no assets from Apple: no SF Pro, no Apple icon set, no Apple
wallpapers. We make close substitutes and say in the docs that they are substitutes.
That is not a preference, it is a line we do not cross.

**The reference version, by number (13 December 2026):** macOS **27 Golden Gate**,
version **27.2.1** released 9 November 2026
([Apple](https://support.apple.com/en-us/109033)), with **27.3** at release candidate
since 7 December 2026
([MacRumors](https://www.macrumors.com/2026/12/07/macos-golden-gate-27-3-rc/)). The full
brief is kept in the repo in `docs/macos-design-brief.md`.

**The difference between Tahoe 26 and Golden Gate 27 that we carry, in one line:** Golden
Gate kept Liquid Glass and corrected it, with one global transparency slider, a window
radius of 16 instead of 26, and colour back in the sidebar icons
([The Verge](https://www.theverge.com/tech/943695/apple-wwdc-2026-macos-27-macbook-mac-announcement-features),
[bremer-media](https://notes.bremer-media.com/macos/corner-radius-sizes.html)); and 27.3
brought no visual change at system level, only vertical tabs and adaptive Dark Mode in
Safari, a more capable Siri, and Live Activities. So "the latest version" here does not
mean "a new look".

**Applying the measurement in Zient:** the window frame radius is `16px` in
`radii.window`, the Golden Gate figure the design brief carries, and it replaced the
`12px` before it. The capture agrees: on `27-Golden-Gate-Notes.png` (2x, a 1220 x 806
desktop) the window's corner leaves the straight edges at 33 px across the top, 16 at 4
below, 11 at 8, 7 at 12 and 4 at 16, and a circle fitted to those points gives r = 31 to
32 px - 15.5 to 16 points at 1x. An earlier reading in this repo had it at 13.75, taken
from where the edge leaves the straight line 27.5 px below the window top; a 32 px
radius leaves it 32 px below, so that reading cut the curve early. It is kept in
`sources` in `tokens.json` as what it said and why it was short. The same token generates
the radius of the windows Zient draws and the surfaces that follow it. This does not
change the window frames of other applications, which GNOME or the application itself
draws.

This is the window's corner and not the menu's: the dropdown that drops from the bar
measures 11.5 to 12 on the reference's own capture, and the two numbers are separate
tokens on purpose. One must not drift into the other.
**The rule this episode leaves:** re-read the picture at the feature itself before
either a published number or an earlier reading is quoted. Neither outranks the other;
both are claims about the same pixels, and the only way to settle them is to fit the
feature on the capture. Here a published 16 and a measured 13.75 disagreed, and the
capture gave 16 - so the earlier reading was the wrong one, not the published figure.
A reading taken at a threshold, from a neighbouring column, or where a curve looks like
it ends is not a reading of the feature.

**Dock position:** instead of Ubuntu's left-extending bar, Zient's default is a fixed
dock at the bottom of the screen, as wide as its content, with icons based on `48px`
logical. The number is [J] from the study, not a measurement from Apple. The defaults do
not lock out the user's choice. This change adds no hover magnification and does not
change the icon shapes.

**Store window buttons:** red for close, yellow to minimise, green to maximise, in
Zient's colours and sizes from the tokens [J]. Their functions remain GTK's own,
including maximise and restore. The full screen menu and Option actions are not
implemented, and the drawing of other windows' buttons is unchanged.
