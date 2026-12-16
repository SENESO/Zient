# The window: behaviour, not only colour

He said the target is not looks only. This is the behaviour half of the store
window, in the same shape as the other contracts: a row per behaviour, its
source, what ours does today, the state a photograph must show, and the frame
that proves it. A row is `done` only when a photograph shows the state. A
behaviour driven by setting state in code proves nothing, so every row here is
driven with real input and photographed after it.

Sources are not restricted to Apple. Each row cites one of: Apple's HIG or
Apple Design Resources; an open-source implementation whose code can be read
(WhiteSur's GTK themes, Nemo, the shell and compositor projects); a published
measurement somebody else took and wrote down; or our own measurement of a
Golden Gate 27.3 capture, with the pixel it came from. Where two sources
disagree the row records both, which one we followed and why. A measurement
beats a description, and nothing is chosen silently.

| # | behaviour | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 1 | Drag the window by its toolbar or the sidebar's top area, and drop it somewhere new | HIG, Windows: "people drag a window by its title bar"; capture: the Finder window's title area is its toolbar row | a Gtk.WindowHandle around the toolbar and the sidebar's top area; not yet driven | built, unphotographed | two frames from one run: at the first position, then after a host press-move-release on the toolbar, with the position printed from the window |
| 2 | A drop is clamped to the work area, so the window cannot be dropped off-screen or under the dock | capture: a Finder window never opens under the Dock; our own dock measurement (12px of wallpaper under the strip) | not implemented: the compositor places the window, and no clamp is applied | missing | a frame after a drag deliberately past the screen's edge, with the resulting position printed |
| 3 | Double-click the toolbar zooms, and the second double-click returns to the previous frame | HIG, Windows: double-clicking the title bar zooms; Apple's own "zoom, not maximise" wording | `zoom()` is wired to the toolbar's double-click and keeps the previous size | built, unphotographed | three frames: before, after the first double-click, after the second, size printed each time |
| 4 | Resize from all eight edges and corners | HIG, Windows: windows are resizable from any edge or corner | toolkit-provided edges, no themed grip; the minimum is enforced (row 5) | partial | a frame per edge, driven by a drag on that edge, with the resulting size printed |
| 5 | The window refuses to go below its minimum size | our own choice, bounded by content: below 560x360 the toolbar loses the capsule or the search field | `set_size_request(560, 360)` | built, unphotographed | a frame after a drag inward that would go below the minimum, with the size printed |
| 6 | The lights show their glyphs when the pointer is anywhere over the set | capture: hovering any traffic light in Golden Gate shows all three glyphs; WhiteSur's GTK theme does the same with a `:hover` on the container | `.zient-window-controls:hover .zient-light image` | built, unphotographed | one frame at rest and one with the pointer over the middle light, cropped 6x on the three |
| 7 | An unfocused window has dimmed lights and a muted title | capture: Golden Gate's inactive Finder window draws grey lights and a grey title; HIG, Windows: the active window is distinguished from inactive ones | nothing: the lights keep their colours when the window loses focus | missing | two frames from one run: ours focused, then the same window after focus moves elsewhere |
| 8 | The window's corner radius and the sidebar's clipped corner survive a resize | our measurement of the capture: the corner leaves the straight edge 13.75 below the window top | radius 14 on the body and the sidebar column; not yet photographed at the minimum size | built, unphotographed | a frame at the minimum size, 6x on the top-left corner |
| 9 | Sidebar glyphs carry the accent colour, not the text colour | capture: every glyph in the Golden Gate Finder sidebar is blue (Downloads, Desktop, Applications), while the labels are near-black; HIG, Sidebars: a sidebar's icons identify the destination, and the selected row is marked by the capsule rather than by colouring the words | the glyphs were drawn in the text colour, white on grey in the rig render (his note on compare-rig-185); now `color: @zient-accent` on the sidebar's images, from the token so dark mode gets its own blue | built, unphotographed | a 4x crop of the sidebar, same crop as the reference's, both in the light theme |
| 10 | The sidebar's labels are the reference's near-black, not a lighter grey | measured off the same 560x280 rectangle of both windows at 1x: the reference's label pixels bottom out at #050504 (antialiased, so the drawn colour is effectively black), ours at #1D1F22 | our token draws the label lighter than the reference's, visible side by side at 1x without a magnifier | missing | the same comparison, cropped to the sidebar's labels only, at 2x |
| 11 | The sidebar's row pitch matches the reference's | measured the same way: the reference's icon rows are 32.5 apart (Recents 86, Shared 118.5, Applications 181.5, Desktop 214, Documents 245.5, Downloads 278); ours are 38 apart (All apps 392, Installed 472, Updates 510) | ours is 5.5 looser, which is why our sidebar shows fewer rows in the same height; I first wrote this down as "tighter" from the eyeball and the measurement says the opposite | missing | the same comparison at 1x with the row centres printed beside it |
| 12 | The selection capsule is darker than the sidebar pane | measured on the 1x comparison: the reference's Downloads capsule reads darker than the pane around it; ours is #FFFFFF against a pane of #EDEDEC, so it is 18 levels lighter and reads as a hole rather than a selection | the token is right (#DCDCDB) and is not what is being painted. Two things paint over it: `list > row:selected:not(:focus)` in the generated sheet sets `@zient-surface-raised`, white in light mode, and wins because the sidebar list is not focused; and zient-overrides-light.css still carries the older `alpha(@zient-accent, 0.22)` selection. A wrong paint order, not a wrong colour | missing | the same 1x comparison after the fix, cropped to the capsule |
| 13 | The section headers are legible at 1x | measured: the reference's "Favorites" bottoms out at #7B7B7A (123,123,122); ours does not go below #ECECEB in the same band, because the header asks for `@zient-dim-text`, a colour name the generated sheet never defines - the token is called `text-dim`. GTK drops a declaration whose colour is undefined, so the label inherits white and disappears into the pane | white text on a #EDEDEC pane: invisible, not merely dim. A test now fails if any generated sheet uses a colour name it does not define | missing | a 4x crop of the header band, ours beside the reference's |
| 14 | The traffic lights match the reference's size, spacing and inset | measured off the Golden Gate capture at 2x: diameter 14, centres 23 apart, first centre 25.75 from the window's left edge and 25.25 from its top; measured on the 1x comparison, ours: diameter 16, centres 25 apart, first centre 10.5 from the left and 25.5 from the top | larger by 2, wider spaced by 2, and 15 points too far into the corner, which is why ours reads as lights in the wrong place rather than lights of the wrong size | missing | the same comparison cropped to the lights at 4x, with all four numbers printed beside it |
| 15 | A focused window has coloured lights and an unfocused one greys them | measured off the Golden Gate capture: a focused window's three lights are red, amber and green at 14 diameter; HIG, Windows: the active window is the one whose controls are coloured | the theme defines all three colours and the store creates three light widgets, and the rig draws all three. The guest frame does not: at y=157 of run 192's 5-store.png there are two circles, amber (246,189,67) at x=102..115 and green (72,201,95) at x=126..139, and no red one anywhere, while the tree walk counts three. So this is not a theme that never paints colour - it is one light that never gets drawn, and the next run's trace prints each light's allocation to say which | partial | the store's trace, then the window's top-left at 8x in both the focused and the unfocused state |
| 16 | A third-party application's window shows the same focused lights | measured on run 192's 3-files.png: the Files window's lights are the ones that read grey, while the store's are amber and green; Files is GTK3 and is drawn by the vendored WhiteSur theme, not by our generated sheet | unknown: WhiteSur's gtk-3.0 block decides this window's lights, and our theme never touches them. That is the two-hands-on-one-screen problem in the one place a person looks first | unverified | 3-files.png cropped to its lights at 8x, beside the store's, in the same run |
| 17 | The three lights sit inside the window's top-left corner, red included | measured off run 49730943940's 5-store.png: amber at x 156-167, green at 178-190, nothing red anywhere, and the window's left edge at x=150 on the row below them; the trace prints the three lights at 0, 25 and 50 in their own parent, so the box is laid out and the first one lands outside the frame's edge | the light colours are now defined before the rules that use them, which is one way a light draws as the toolkit's grey button; the post-layout trace prints each light's coordinates relative to the window, which is the number the frame cannot give | partial | 5-store.png cropped to the window's top-left corner at 4x, with the three lights and the window edge in the same crop |
| 18 | Sidebar labels are not clipped at the window's left edge | measured on the same frame: the labels read "re", "egories" and "pplications" instead of Store, Categories and Applications, so the list's content is laid out to the left of where the pane begins | not fixed: it shares a cause with row 19, and the relative-position trace is what will name it | missing | the same crop, the sidebar's labels complete |

## The comparison is part of the picture

A comparison only means something when both halves are the same surface. So the
publish cuts our half from the window's own reported size, not from a rectangle
typed into the script: the store writes its width and height to
`store-geometry.txt`, the capture prints that line before and after every shot,
and `zient-compare` finds the window's origin in the frame by the sidebar's own
fill, cuts exactly the window, and scales both halves to one width. A light
reference refuses a dark frame unless `--allow-theme-mismatch` says otherwise,
because light against dark proves the colours differ and nothing else. The
geometry line the comparison prints (`origin x,y window WxH`) is the only claim
about position this window can make under Wayland, and a window that reaches
past the frame says so in the label.

## What drives the input

The guest cannot move a Wayland pointer, so the input is the host's: the capture
script already clicks the control centre by reading the button's centre from the
shell's journal. Window drags and resizes use the same route: the guest prints
the geometry the pointer should start from, the host presses, moves and releases,
and the guest prints what actually happened.

## Why the frames are the test

Every row above can be made to look right by setting a state in code, and that is
exactly what would pass a test and fail a person. The frames are taken after real
input, and each one prints the window's own geometry beside it, so a frame that
shows the wrong state cannot be explained away by the code being right.