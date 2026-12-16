# The menu bar: the contract

Eleven lines, each one a thing the bar must do. The reference is macOS 27
Golden Gate, build 26C62, and every measurement here was taken from a 2x
capture of it (512pixels' Aqua screenshot library, `27-Golden-Gate-Desktop.png`
and `27-Golden-Gate-Finder-Gallery.png`), not from an earlier release. Where a
line is our choice, it says so.

A line is `done` only when a frame shows it, and `built, unphotographed` when
the code is in and no picture exists yet - the distinction that cost us two days
when an extension was listed as enabled and its module had never loaded.
`missing` means it is ours to build. `not possible` means the platform will not
carry it, with the reason, and the closest honest thing named next to it. The photograph column says which
frame proves the line, because a line without one is a claim.

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 1 | Our mark at the far left: 12 by 15 points, its left edge 21 from the screen's edge | measured off the Golden Gate capture: the mark occupies 12x15 logical points with its left edge 21 from the screen's edge | ours: zient-menubar draws our own Z mark, never Apple's | built, unphotographed | `2-desktop.png`, left end of the bar |
| 2 | The mark's menu: About This Computer, System Settings, Sleep, Restart, Shut Down, in that order, 22 from the mark to the application's name | HIG, The menu bar, for the menu's role; the item order is ours until a capture of the reference's open menu exists (our library has the bar closed) | ours, from our own list; the order is our choice and is recorded as such | built, unphotographed | the bar's menu open, clicked the way the control centre is |
| 3 | The focused application's name, from its desktop entry, 13pt, bold | measured off the capture: the application name's cap height against the bar's 24-point height; HIG, The menu bar, on the name being the application's | ours: the name comes from the desktop entry (app id, then StartupWMClass, then executable), 13pt bold | done | two frames, two applications focused |
| 4 | The application's own menus: File, Edit, View, Go, Window, Help, changing with the application | HIG, The menu bar: the bar carries the focused application's own menus | ours, from what the window publishes; applications that publish nothing fall back to a default set | partial | one frame per application, showing a different menu set |
| 5 | Menus switch on hover while one is open, without a click | HIG, The menu bar: menus switch as the pointer moves while one is open; WhiteSur's GTK menubar and GNOME's own menubar do the same | ours: nothing yet; a click is required today | missing | a frame mid-hover with the second menu open |
| 6 | Right side is battery, wifi, control centre, clock, and nothing else | measured off the capture's right end: battery, wifi, control centre, clock, and nothing else | ours: network, control centre and clock, after volume, input and search were removed | built, unphotographed | `2-desktop.png`, right end of the bar |
| 6a | Battery is absent on a machine without one, and that is correct: the live VM shows three items, not four | measured: the live VM has no battery, and three items is the correct reading of the capture | ours: three items on a machine without a battery, which is the point of the row | measured | `2-desktop.png` on a VM with no battery; the row exists so nobody later "fixes" the missing item |
| 7 | An overflow arrow that collects items that do not fit, chosen by width and not by the user | HIG, The menu bar: extras that do not fit move into an overflow that the system decides, not the user | ours: nothing; the bar is fixed-width today | missing | a frame with the bar full and the arrow visible |
| 8 | Cmd-drag to rearrange the status items | HIG, The menu bar: menu bar extras can be rearranged by dragging with the Command key held | ours: nothing; only our own items could be rearranged, and they are not | missing | two frames, before and after a drag |
| 9 | The clock opens notifications and the calendar when clicked | HIG, Notification Center: the clock opens notifications and the calendar | GNOME's date menu, which is already what a click on the clock opens | built by GNOME, unphotographed | a frame with the clock's menu open |
| 10 | The wallpaper runs through the bar: in 27 the bar has no material of its own | measured off the capture: the bar's pixels are the wallpaper's pixels, unshifted, so the bar has no material of its own in 27 | ours: nothing; the bar still paints a translucent fill | missing | `2-desktop.png` over a photographic wallpaper, with no fill on the bar |
| 11 | Translucency is a setting between Clear and Tinted, not a fixed value | Apple's macOS resources for 27 describe the window and menu bar tint as a setting with a Clear end and a Tinted end; not measured | ours, our own setting; nothing built | missing | two frames, the same wallpaper at both ends of the setting |
| 12 | The focused application's name is heavier than the menu titles beside it | HIG, The menu bar: the application's name is set in a heavier weight than its menus; measured off the Golden Gate capture at 2x, the name's stems are visibly thicker than File, Edit, View at the same size | the extension's stylesheet sets `.zient-appmenu-name { font-weight: 600 }`, but the guest frame shows Zient, File and Window at one weight, so the rule is not reaching the label: either 600 has no face in the UI font we ship, or another rule wins | missing | `2-desktop.png`, the left of the bar at 2x, ours beside the reference's |

## What each line costs, and what the platform will not do

**4. The application's own menus.** GTK applications publish their commands as
actions over D-Bus (`org.gtk.Actions`); they do not publish a menu bar, because
no Linux desktop draws one. So File, Edit and View can be built from the actions
the focused window offers, which is what the extension does now, and Go and Help
have no source to read. A window that publishes nothing gets no menus, and that
is the honest outcome rather than a menu of dead items.

**5. Hover to switch.** Our own menus can do this: while one is open, the pointer
entering another button opens that one. GNOME's own panel menus are not ours to
change, so a hover over the clock's menu while ours is open will not switch it.

**7. The overflow arrow.** GNOME Shell has no overflow for panel items. Ours can
have one: measure the bar's available width, and when the items exceed it,
collapse the surplus behind an arrow at the end of the cluster, in width order
and not by what the user would prefer. The reference chooses by width too.

**8. Cmd-drag.** GNOME's panel does not reorder items by dragging, and its own
items are not ours to move. Our own items can be dragged and the order kept in a
setting. Rearranging GNOME's clock or quick settings is not possible without
replacing them, which is a different job.

**10. The wallpaper runs through the bar.** What the reference does structurally
is draw the entire bar as one window over the wallpaper. That is a compositing
model we cannot and need not copy: what is visible is that the bar has no fill
and the wallpaper shows through. That visible part is ours to do, by removing
the panel's background in the shell theme. The text then has to follow the
wallpaper's brightness the way macOS chooses white or black per picture, or a
light wallpaper gives white text on white.

**11. The translucency setting.** macOS 27 replaced the Clear/Tinted choice with
a slider that runs from fully transparent to opaque, for the whole interface. We
can give the bar that slider - a setting of ours between no fill and a tinted
fill - but it will not govern the whole interface, because the other surfaces
are GTK themes rather than one compositor.

## Two claims from outside that the captures were asked to check

- "macOS 27 draws the whole menu bar as one window instead of one small window
  per status item." This is a claim about how the bar is composited, published
  in a 2026 write-up and repeated by people whose menu bar utilities stopped
  working. A still frame cannot show it, and I am not going to say the capture
  proves it. What the capture does show, independently, is the consequence the
  same article states: the bar has no background of its own, and the wallpaper's
  gradient runs through it unbroken.
- "There is a built-in overflow arrow when the bar runs out of room or items
  would sit behind the notch." The Golden Gate desktop capture has room to
  spare, so no arrow is in it. Unverified from the pixels; the article is the
  only source, and it is a source about the app ecosystem rather than a
  measurement.

## The bar, measured: the reference beside ours

The reference numbers are off the 2x capture `27-Golden-Gate-Desktop.png`
(2816 x 1762, so one logical point is two pixels). Ours are off `2-desktop.png`
from run 49777310423, at 1x. Every number below was read from the pixels by
finding the light-ink runs in the bar's rows; none is recalled.

| what | reference (pt) | ours (pt) | verdict |
| --- | --- | --- | --- |
| The mark | 12 wide x 15 tall, left edge 21 from the screen edge | 14 wide x 14 tall, left edge 17 | fails: 2 too wide, 1 short, 4 too far left |
| Mark to the application's name | 22 (mark ends 32.5, name starts 54.5) | 35 (mark ends 30, name starts 65) | fails: 13 too wide |
| The application's name | cap height 10.5, stem visibly heavier than the menus | cap height 11, same weight as the menus | fails on weight; 0.5 taller |
| Gap between menu titles | 21.5 to 22, five gaps measured at 43 to 44 px on the 2x capture | 32 between Zient and File, 27 between File and Window | fails: 5 to 10 too wide |
| Menu title cap height | 10 ("File" 20 px tall on the 2x capture) | 11 | fails: 1 too tall |
| Which menus | Finder, File, Edit, View, Go, Window, Help | Zient, File, Window | fails: four menus absent |
| Right cluster, in order | battery, wifi, control centre, clock | network glyph, control centre, clock | fails: no battery on a VM without one, which is correct (row 6a), but the glyph widths do not match |
| Right cluster gaps | 22.5, 26, 24 between the four items | 18.5, 21.5 | fails |
| Clock text width | 120 ("Wed Sep 9  8:11 PM") | 164 ("Wed Dec 16 10:56 AM") | fails: 44 too wide, which is the type or the spacing, not the content |
| The bar's own fill | none: the wallpaper's own pixels run through the bar | a translucent fill | fails (row 10) |

## The menu that drops from the bar, measured

Two more captures from the same library have a menu open at 2x (2816 x 1762):
`27-Golden-Gate-About-This-Mac-Menu.png` (the Apple menu, ten items, five
separators, one highlighted row) and `27-Golden-Gate-Finder-Menu.png` (the Finder
menu, with disabled items). The numbers below were read from those pixels:
panel edges by the border's step, the highlight by its blue, the rows by their
ink runs, the separator by the darker hairline. Nothing here is recalled.

| what | reference (pt) | ours (pt) | verdict |
| --- | --- | --- | --- |
| Panel's top edge | 31 from the screen's top, so 7 below a 24-point bar | not captured | unmeasured |
| Panel corner radius | 11.5 to 12 (a circle fitted to the top-left curve: 22 to 23.5 px at 2x) | not captured | unmeasured |
| Panel's own vertical padding | 5 above the first row, 5 below the last | not captured | unmeasured |
| Panel width | 284 for the Apple menu: it follows the widest item | not captured | unmeasured |
| Item height (row pitch) | 24 (48 to 50 px at 2x) | not captured | unmeasured |
| Highlight inset from the panel's edge | 5 left, 5 right, 5 top | not captured | unmeasured |
| Highlight colour | rgb(0, 122, 255), the system accent, opaque over the panel | not captured | unmeasured |
| Text left inset | 16.5 from the panel's left edge (33 px at 2x) | not captured | unmeasured |
| Icon left inset, rows that have one | 19, with the text then starting at 41.5 | not captured | unmeasured |
| Shortcut's right edge | 18.5 to 19.5 from the panel's right edge | not captured | unmeasured |
| Submenu chevron's right edge | 20.5 from the panel's right edge | not captured | unmeasured |
| Separator | a 1-point hairline, about 25 luminance below the panel's fill, spanning 16 in from each edge, inside a block 11 tall (a 35 pitch between the rows either side of one) | not captured | unmeasured |
| Enabled item ink | rgb(39, 37, 37) at its darkest | not captured | unmeasured |
| Disabled item ink | rgb(186, 176, 177) as it composites over the panel | not captured | unmeasured |
| Panel fill | translucent: the backdrop's shapes and edges are visible through it, lightened. In the Finder capture the window behind and the wallpaper's curve both show through the panel's right half | not captured | unmeasured |

Two things this capture settles about the bar itself. The bar still has no fill:
a column at x=1400, right of the menus and over plain wallpaper, shows no step at
all where the bar ends (the values run 111 to 113 across the boundary), so the
wallpaper's own pixels are the bar's pixels, which is row 10 of the table above.
And the panel's first row sits 5 below the panel's top with the highlight filling
24 of it, which is where the 24-point row height comes from rather than from the
text's ink.

**Ours, from run 234's `app-menu.png`.** The capture now clicks the application
menu and photographs it, and the frame-diff proved the click (10.0% of the
panel's own region changed, 0.0% of the rest of the screen). Ours has two items,
New Window and Quit, so the rows that need a separator, a disabled item or a
hovered one have no picture yet and stay `not captured`.

| what | reference (pt) | ours (pt) | verdict |
| --- | --- | --- | --- |
| Panel's top edge | 31 from the screen's top, 7 below the bar | 30, so 6 below the bar | passes, 1 out |
| Panel corner radius | 11.5 to 12 | 20.5 | fails: 9 too round |
| Panel's own vertical padding | 5 | 5 (87 tall for two 38.5 rows) | passes |
| Panel width | follows the widest item | 218 for "New Window" | not comparable |
| Item height (row pitch) | 24 | 38.5 | fails: 14.5 too tall |
| Highlight inset from the panel's edge | 5 | not captured: nothing was hovered | unmeasured |
| Highlight colour | rgb(0, 122, 255) | not captured | unmeasured |
| Text left inset | 16.5 | 18 | passes, 1.5 out |
| Icon left inset, rows that have one | 19 | no icons in our menus | not applicable |
| Shortcut's right edge | 18.5 to 19.5 | our items carry no shortcuts | not applicable |
| Submenu chevron's right edge | 20.5 | our items carry no submenus | not applicable |
| Separator | 1-point hairline 25 luminance below the fill, 16 in from each edge, in an 11-tall block | not captured: two items, no separator | unmeasured |
| Enabled item ink | rgb(39, 37, 37) at its darkest | rgb(123, 124, 128) | fails: the shell's dimmed menu ink, not a menu's |
| Disabled item ink | rgb(186, 176, 177) | not captured | unmeasured |
| Panel fill | translucent, the backdrop visible through it | rgb(25, 27, 34), opaque to the eye over this wallpaper | unmeasured: one wallpaper, no proof either way |

Two of these are one stylesheet away and two are not. The radius, the row height
and the ink are the shell theme's `.popup-menu` rules, which we can override the
same way the bar's were. The ink being 123 rather than near-black is the shell's
dimmed menu colour; a menu whose text is grey reads as disabled, which is why it
is in this table rather than in a note.

**Where GTK draws the panel, not us.** The menus that drop from our bar are
GNOME Shell popup menus (St widgets with the shell theme's `.popup-menu`
stylesheet), not GTK menus, so what we control is the stylesheet: background,
radius, padding, item height, the hover highlight, the disabled colour and the
separator. What we do not control is the popup's own window behaviour -
translucency is the compositor's blur through blur-my-shell, and the panel's
offset from the bar is set by the shell's menu manager. Those two are recorded as
constraints rather than skipped.
