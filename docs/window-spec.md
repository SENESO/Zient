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
| 9 | Sidebar glyphs carry the accent colour, not the text colour | capture: every glyph in the Golden Gate Finder sidebar is blue (Downloads, Desktop, Applications), while the labels are near-black; HIG, Sidebars: a sidebar's icons identify the destination, and the selected row is marked by the capsule rather than by colouring the words | the glyphs were drawn in the text colour, white on grey in the rig render (his note on compare-rig-185); now `color: @zient-accent` on the sidebar's images, from the token so dark mode gets its own blue | built, unphotographed | a 4x crop of the sidebar, same crop as the reference's, both in the light theme |
| 8 | The window's corner radius and the sidebar's clipped corner survive a resize | our measurement of the capture: the corner leaves the straight edge 13.75 below the window top | radius 14 on the body and the sidebar column; not yet photographed at the minimum size | built, unphotographed | a frame at the minimum size, 6x on the top-left corner |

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
