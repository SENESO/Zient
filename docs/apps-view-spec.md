# The Apps view, measured

macOS 27 has no Launchpad. It was removed in macOS 26 and Golden Gate did not
restore it: the app surface is the Apps view in Spotlight, opened from the Dock's
Apps icon or by Spotlight and Command-1. Apple's own support page is the source -
"View and open apps on Mac", support.apple.com/guide/mac-help/open-apps-in-spotlight-mh35840/mac -
and the numbers below are read off its screenshot, which the page embeds at
`ipcdn-web.apple.com/assets/v2/web/0fe18f1a-144a-4140-8966-258db10dc660`
(1144 x 802, PNG).

**The image's scale is not established.** It is neither marked 1x nor 2x, and a
screenshot that has been through a page pipeline can be either. So every number
here is in the image's own pixels and every comparison is a ratio against the
icon's own width. Ratios survive an unknown scale; points do not, and none are
claimed.

| what | measured (image px) | as a ratio of the icon |
| --- | --- | --- |
| The window | 638 wide x 438 tall, at x 252, y 210 | 13.6 x 9.3 icons |
| Window corner radius | about 22, fitted to the top-left curve | 0.47 |
| Header, window top to the first icon row | 55 | 1.17 |
| Icon | 47 square | 1.00 |
| Columns | 7 | - |
| Column pitch | 86 | 1.83 |
| Gap between icons | 39 | 0.83 |
| Label ink, widest in the frame ("Reminders") | 48 | 1.02 of the icon, 0.56 of the pitch |
| Label's own height, ascender to descender | about 11 | 0.23 |
| Labels truncated | none, in fifteen apps | - |

What the ratios say, in one line: the reference's grid is tight - a gap between
icons of 0.83 of an icon's width - and its labels are allowed to be as wide as
the icon itself.

## Ours, for the comparison

From run 235's `app-grid.png`, at 1x, 1280 x 800:

| what | ours (px) | as a ratio of the icon |
| --- | --- | --- |
| Icon | 56 square | 1.00 |
| Column pitch | 142 | 2.54 |
| Gap between icons | 86 | 1.54 |
| Label ink at rest, "KDE Connect" truncated | 88 | 1.57 of the icon, 0.62 of the pitch |
| Labels truncated | two: "KDE Conn…" and "Language …" | - |

So our gap is 1.54 icons where the reference's is 0.83, and our labels truncate
at 1.57 icons where the reference's longest fits in 1.02. The label is not
clipped by a rule we set: gnome-shell 50's `appDisplay.js` ellipsizes at the end
inside the cell and expands the title to full width on hover (`_updateMultiline`).
The room comes from the cell, so the fix is fewer columns at a wider cell, not a
stylesheet class - and that changes the grid's look, so it waits on which surface
we ship.

## The row at the top of the window

Zoomed, it is a search field and not a title: a small glyph at the left, then a
rounded chip carrying the active category's name, then the text cursor where you
type, and a "..." menu at the window's right edge. Typing filters the grid; the
chip is the category filter.

| what | measured (image px) | as a ratio of the icon |
| --- | --- | --- |
| Chip's height | 23 (its fill runs y 219 to 241 at the chip's own column) | 0.49 |
| Chip's left inset from the window's edge | about 46 | 0.98 |
| The glyph at the left | 27 wide, its left edge 8 from the window's edge | 0.57 wide, 0.17 in |
| Where the category's text starts | 305, so 53 from the window's edge | 1.13 |
| The text cursor | x 506 to 507 | 5.4 from the window's edge |
| The "..." menu | x 860 to 889 | 12.9 from the window's edge |

The chip's corner radius is **not measured**. Its fill differs from the window's
by about ten luminance units, and at that difference its corner curve cannot be
separated from the window's own gradient; a number here would be a guess wearing
a measurement's clothes.

## What appears in the grid

The reference lists applications. It does not list every desktop entry on the
disk, and the two are not the same set: run 252's frame carried Backups, Color
Profile, Language Support, Printers and KDE Connect beside Files and Notes, and
two tiles both called "Screenshot".

The rule, in the order it is applied:

1. **A hidden entry is not an application.** `NoDisplay=true` and
   `OnlyShowIn`/`NotShowIn` are the entry's own statement that it is reached
   some other way, and `should_show()` already answers it.
2. **A settings panel is not an application.** It is a page of the Settings
   window with a desktop entry of its own. Recognised by the category the panel
   carries (`Settings`, `X-GNOME-Settings-Panel`) or by the `-panel.desktop`
   name every GNOME panel has.
3. **An entry that exists to open one file is not an application.** Our own
   package inspector, `io.zient.Files`, is the one on this system: it is reached
   by double-clicking the package, not from a launcher. Each such exclusion is
   named in the source with its reason; an entry added without one is a bug.
4. **One program, one tile.** Two desktop entries can name the same program.
   They are merged by display name, and where two claim the same name ours wins,
   because ours is the one carrying the icon we ship.

What is deliberately *not* a rule: Ubuntu's menu categories. `Utility` and
`System` hold both applications and settings pages, which is how the five above
reached the grid. The categories are used to exclude the panels that declare
themselves panels, and for nothing else.

## No window chrome

The reference's window has no titlebar and no window buttons. Its top edge is
the search row: glyph, chip, cursor, "...". A frame from run 252 drew a GTK
header bar reading "Apps" with two of its three lights, which is the toolkit's
default rather than anything the reference shows, so the window is undecorated
and its rounding comes from its own content on a transparent surface.
