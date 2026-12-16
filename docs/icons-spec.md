# The icons: the tile, the register, and who draws what

Two problems that look like one. The silhouette is the dock's job: one mask, one
corner, one inset, applied to every tile whatever the application drew. The
artwork is a different problem, and a mask around a flat glyph gives a flat glyph
in a squircle. A macOS dock reads as a dock because each tile is a lit object:
a ground with a gradient, light from one side, a highlight where the light
lands, and a shadow under the plate. Our dock currently carries Adwaita/Colloid
flat glyphs, which is why the mask alone does not finish the job.

Rows are `done` only when a guest frame shows them.

## The tile

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 1 | One silhouette for every tile: the superellipse the artwork we ship uses | measured 16 December 2026 off MacTahoe's own tiles (vinceliuice, GPL-3.0): src/apps/scalable/terminal.svg rasterised at 512 and fitted on its alpha edge gives exponent n = 4.34 with the tile filling 88.3% of its canvas, and firefox.svg gives n = 4.28 at 91.8%. One shape, taken from the set we chose rather than forced onto it: n = 4.31, which puts the corner at 18.19% of the canvas (186.27 px on 1024). The old value, 3.188, was solved from a 26% corner published for Apple's renderer and is kept in tools/iconplate.py only as the record of where it came from | tools/iconplate.py carries MEASURED_EXPONENT = 4.31 and the dock's clip carries the same number; a test holds the two together, and the 17 generated application icons and the distro mark were regenerated to it | built, unphotographed | the dock at 4x with each tile's size and filled fraction printed beside it |
| 2 | One size and one inset: every plate the same size in its box, with the same margin | measured on the 01:19 guest frame: six tiles at 48x48 with a filled fraction of 0.90, the file manager's at 42x42 and 0.961 before the mask | after the mask, every tile is drawn into a 48x48 plate; the artwork inside keeps its own aspect | built, unphotographed | the same 4x crop, measured again |
| 3 | A shadow under each plate, so the tile sits on the dock rather than in it | the reference dock: every tile has a soft shadow under it, and the dock's own surface is behind that | nothing | missing | the dock at 4x, the pixels under a tile compared with the dock's surface |
| 4 | The trash is a tile like the others, or it is deliberately not | unverified: the reference crops we hold do not include the trash, and a plate behind a bin glyph would be a guess | a bare white glyph, no plate | unverified | a frame of the dock's right end beside the reference's |

## The register: what an icon is made of

Every row here applies to each icon we draw. An icon that fails any of them is a
flat glyph and does not ship.

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 5 | A ground with a gradient, not a single fill | the reference dock's tiles: each plate's ground runs from a lighter top to a darker bottom, which is what makes it read as a surface | our own 17 plates have a gradient ground (tools/iconplate.py); the flat glyphs the dock inherits do not | partial | one tile at 4x, the ground's top and bottom pixels printed |
| 6 | One light direction, from above, shared by every icon | the reference: highlights sit on the upper edge of each tile's subject, shadows below it | our plates carry a vertical gradient but no drawn highlight | partial | a row of tiles at 4x, the highlight on each in the same place |
| 7 | A highlight where the light lands, and a shadow where it does not | the reference: every subject inside a plate has a lit edge and a shadowed one | nothing on the inherited glyphs | missing | one tile at 8x |
| 8 | No icon ships as a single flat fill of one colour | this spec's own rule, and the reason the dock still reads as another desktop | the inherited glyph set does exactly this | missing | the dock at 2x: a row of tiles, each with more than one tone in its subject |
| 9 | Third-party artwork is never recoloured or redrawn; it is masked only | our own rule from the icon work: a program's own identity is not ours to change | the masker keeps a program's artwork and applies the plate only | done, unphotographed | a third-party tile at 4x beside its original file |
| 10 | Every entry the desktop shows resolves a real icon, not a fallback | measured on run 194's app grid: some tiles carry a plate and real artwork, others fall back to a symbolic glyph, and a fallback that happens to sit on a plate cannot be told from a set member by eye | the masker covered only the store's catalogue, so anything not in it kept the inherited theme's icon. It now masks every installed application's Icon= too, and names the desktop file for anything with no artwork. The dock writes every installed application to the journal with its icon name and whether it resolved: that is the two lists, from the machine | built, unphotographed | app-grid.png beside the journal's zient-icons lines, resolved against fallback. The audit itself was dead on arrival for a night: _auditIcons had been written into ZientDock, the dock's own class, while enable() calls it on the extension, so the timeout fired, logged "audit running", and threw "TypeError: this._auditIcons is not a function" | 
| 11 | One application is one tile | measured: run 49711855874's masker.txt names five entries that share Icon=kdeconnect - app, daemon, handler, nonplasma, sms - and the grid shows three tiles with the same artwork. A masker names icons, not applications, so it cannot separate them | four of the five are services and plugins with no window of their own and are hidden by tools/desktop-hide.py; the application entry stays | built, unphotographed | app-grid.png, one KDE Connect tile |
| 12 | An app folder is a tile holding a small grid of the apps inside it, not a different kind of object | reference: a macOS Launchpad folder is a rounded tile with a grid of the apps inside, and GNOME Shell draws the same idea - its app grid draws a 3x3 preview of the folder's contents | the shell draws it; we do not. A folder holding one app shows that app in the first cell, top-left, which reads as a shrunk glyph but is the preview working. Measured on run 49706947612's app-grid.png | done | app-grid.png at 4x on the Utilities tile |
| 13 | A tile in the grid means there is an application behind it | measured: run 49716499647's masker.txt, "catalogue names 89 apps: 72 resolved to an icon, 17 have none". Of the seventeen, twelve are catalogue application ids that no package installs a desktop file for, so they were never in the grid and hiding them is a no-op. What the grid did show twice over was KDE Connect: five entries share Icon=kdeconnect and three tiles carried it. And once the masker began skipping NoDisplay entries the counts moved where they should: 64 of 72 installed entries became 23 of 25, and 136 masked icons became 95, which is the number now describing what the grid draws | tools/desktop-hide.py appends NoDisplay=true from tools/hide-desktop-entries.txt, and every name in that file is one the masker's log names on the image: the four KDE Connect service and plugin entries, five other services and handlers, python3.14 whose Icon is an absolute .xpm path, and a glob rule for *-panel.desktop. That glob is a guard and not a fix: all 28 gnome-*-panel files already ship NoDisplay=true, so it changed nothing on the image and must not be read as 28 tiles removed | partial | app-grid.png, one KDE Connect tile and no Settings panel tiles |
| 14 | Every application in the grid has artwork | the same count: 5 of the 17 unresolved names are applications with a window - obs-studio, zeroad, luanti, gnome-sushi, gnome-shell-extension-manager - so they need an icon rather than a hide | nothing drawn for any of the five | missing | app-grid.png with each of the five on a plate, at 4x |
| 15 | An Icon= that is an absolute path can never be masked | measured: run 49711855874's masker.txt prints "no artwork for python3.14.desktop (Icon=/usr/share/pixmaps/python3.14.xpm)" - a path is not a theme name, so no theme lookup resolves it and no plate is ever drawn behind it | the entry is hidden with the other command-line tools, and the reason is recorded in tools/hide-desktop-entries.txt | done | masker.txt with the line absent, because the entry no longer reaches the grid |
| 16 | The app grid opens with two blank cards under the search field | measured: run 49716499647's app-grid.png, two empty rectangles at the top of the grid where the shell's own content should be | nothing; they are the shell's, and neither the theme nor the masker draws them | missing | app-grid.png, the top of the grid, with the cards absent or filled |
| 17 | The artwork is MacTahoe, vendored under GPL-3.0, and only what we ship | decided 16 December 2026 on the user's "do what you want": MacTahoe (vinceliuice, GPL-3.0, Tahoe register) over the MIT set whose coverage is unmeasured. Our derived tiles are GPL-3.0 and the sources travel with them | vendored at mkosi.extra/usr/share/zient/vendor/mactahoe with its COPYING; the first derived tile is Terminal, at org.gnome.Terminal.svg, and the masker now keeps any name our theme already ships rather than masking it | partial | app-grid.png, the Terminal tile before and after |

## Who draws what

**Ours to draw** (17): the applications we ship under our own names - the store,
the file manager's own icon if we ship one, the launcher, the settings panels,
the installer, and the rest of the catalogue in `tools/icons-build.py`.

**Ours to mask, never to redraw** (everything else): Firefox, LibreOffice,
Thunderbird, and any program a person installs. Its artwork is its identity.

**Neither** (the gap this spec exists for): the system tiles that are currently
Adwaita or Colloid glyphs - Files, Terminal, Text Editor, Camera, Phone, and the
rest of the inherited set. They are not ours to draw and not a third party's
artwork either: they are placeholders that came with the desktop, and they are
what makes our dock look like a Linux dock. Replacing them is the work in
`docs/icons-candidates.md`.

## Wish list

- A folder holding fewer than nine apps should centre the cells it uses rather
  than fill from the top-left. That is a layout change inside GNOME Shell's own
  app grid, not an icon, and it is not work for tonight: the shell draws the
  preview, and the only lever the theme has is the folder icon itself, which
  would replace the picture everywhere in the system rather than in that tile.

## Why the audit reported nothing for a night

The dock's icon audit was added to answer one question: which applications resolve
a real icon and which fall back. For a night it answered nothing. Three faults sat
on top of each other and each one looked like the same silence:

1. the journal stage ran after the smoke test that locks the session, so it never
   ran at all;
2. the journal read that did run was a tail of sixty lines, and the store's own
   startup chatter filled it before the audit's turn;
3. underneath both, the audit itself threw. `_auditIcons` had been written into
   `ZientDock`, the dock's class, while `enable()` calls it on the extension, so
   the timeout fired, logged `zient-icons: audit running`, and raised
   `TypeError: this._auditIcons is not a function`.

The third one could not fail loudly, and that is the part worth keeping. A method
on the wrong class produces an exception with none of our prefix, in a callback
nobody is watching, on a code path that has already said it started.

**The rule, for the next person who writes a diagnostic here:** a diagnostic must
capture the errors it does not own. `icons-journal.txt` was collecting only
`zient-icons:` lines and reported an empty file, which reads exactly like an audit
that never ran. It collects `JS ERROR` and the dock's own lines now, and the
TypeError appeared on the first run after that change. A check that filters to its
own prefix will report silence, and silence will be believed.