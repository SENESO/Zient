# The wallpaper: our own, in the reference's register

Apple's artwork is not shippable, so this is the one surface where the
reference cannot be matched by measurement. What can be matched is the
register: the reference's wallpaper is not a flat fill, it is layered - a
soft ground, a second shape or two behind it, and light that falls across
them, so the desktop has depth without competing with the windows on it.

Everything here is built by `tools/wallpaper-build.py` from a small set of
numbers, so it is one file to swap and one function to re-tune. A row is
`done` only when a guest frame shows it.

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 1 | Not Apple's artwork, and not a copy of it | the constraint on this project: no Apple assets ship, wallpapers included | our own render, procedural, no image copied in | done, unphotographed | any desktop frame |
| 2 | Layered, with depth: a ground, at least two soft shapes behind it, and a light fall across them | the Golden Gate capture's desktop: the wallpaper has visible depth and a light source, not a single vertical ramp | a flat vertical gradient, which is a placeholder rather than a desktop (his note on the 01:19 frame) | missing | a desktop frame beside the reference's wallpaper at the same size |
| 3 | Quiet under windows: no high-frequency detail, and nothing that competes with a window's edge | HIG, Desktop: the wallpaper is a background, and a busy one makes window edges hard to read | a flat gradient is quiet by accident rather than by design | missing | a frame with a window over it, cropped to the window's edge |
| 4 | One file behind the token, so the desktop, the lock screen and the bar all read the same source | our own architecture: the wallpaper is referenced by a token, not baked into a theme file | `tools/wallpaper-build.py` writes the image and the token points at it | built, unphotographed | the token and the rendered file, then a frame |
| 5 | A light and a dark variant, chosen by the session's colour scheme | HIG, Dark Mode: the desktop has a dark appearance too | light only | missing | two frames, one per scheme |
| 6 | Rendered at the screen's own size, and at 2x for a HiDPI screen, without banding | our own measurement: a gradient rendered at 1280x800 and scaled to 2560x1600 shows bands at the step boundaries | one size, 1280x800 | missing | a 2x frame, cropped to the gradient's midpoint |
| 7 | The bar reads through it: no material of the bar's own | measured off the Golden Gate capture: the bar's pixels are the wallpaper's pixels, unshifted | the bar still paints a translucent fill (menubar row 10) | missing | a desktop frame over the new wallpaper, the bar's pixels compared with the wallpaper's |

## Why this is worth a spec of its own

The wallpaper is the largest single area of every frame we show him, and it is
the only surface where a placeholder is obvious at a glance. A flat gradient
says "unfinished" louder than any wrong corner radius, because there is nothing
else on the screen that size. It also sets the bar's job: if the wallpaper has
depth, a bar with a fill of its own looks pasted on, which is why rows 2 and 7
are the same decision seen from two sides.
