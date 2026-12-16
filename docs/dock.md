# The dock

`zient-dock@zient` draws the strip at the bottom of the screen. It is ours
rather than Ubuntu Dock's because the two things that make a dock read as macOS
cannot be settings: Ubuntu Dock has no magnification at all, and it does not
mask other applications' icons into squircles. The settings we had already
changed stay in `99_zient-dock.gschema.override` and still apply while Ubuntu
Dock is the fallback (see below).

## The numbers

Straight from `macos-study.md` §5.4, which tags every one of them `[J]` because
Apple publishes none of them:

| what | value |
|---|---|
| icon at rest | 48px |
| peak under the pointer | 1.4× (67px) |
| falloff | cosine over three neighbours: `s = 1 + 0.4 · ½(1 + cos(πd/3))` |
| time | 180ms |
| the pointer | the icon under it stays under it; the strip grows around it |

The arithmetic lives in `magnify.js`, which has no shell in it, so
`tests/test_dock.py` runs it under node and checks the peak, the falloff, that
it never rises again, and that the strip's shift keeps the nearest icon where
the pointer is.

## What it looks like at 1280×800

The capture's resolution. With *n* items the strip is `n·48 + (n−1)·8 + 24`
wide and `48 + 9 + 16` tall (73px), centred on the monitor and 12px above its
bottom edge:

| items | width | left edge | top edge |
|---|---|---|---|
| 6 | 352px | 464px | 715px |
| 7 | 408px | 436px | 715px |
| 8 | 464px | 408px | 715px |

When it magnifies it grows upward and sideways from that bottom edge, which
never moves. The strip itself is a translucent material (62% opacity, 22px
corners, a 1px hairline and a shadow), so the wallpaper shows through it.

## Launchpad

Real, not a placeholder. The launcher at the left end opens the shell's own
application grid, the same set of applications the overview shows; there is no
second list for us to keep in step. It has no rocket glyph of its own: it draws
our `view-grid-symbolic` icon, which is the closest thing in our own set to the
Launchpad mark.

## The fallback, and how it works

Ubuntu Dock stays enabled and installed. This extension builds its strip, adds
it to the layout, and only then asks Ubuntu Dock to hide through its own
`manualhide` setting, remembering the value it found so `disable()` can put it
back. So:

- if this extension fails before that point, nothing was hidden and the session
  still has a dock;
- if it fails afterwards, the strip stays where it is and the handlers are
  guarded, so the dock is still usable;
- switching this extension off in Tweaks brings Ubuntu Dock back.

## What it does not do yet

- **Reordering.** Icons cannot be dragged to rearrange favourites; the order is
  the favourites list order.
- **Window previews.** Hovering an icon does not show its windows; clicking
  activates the application.
- **More than one monitor.** The strip lives on the primary monitor.
- **Squircle masks.** Icons are drawn as their themes draw them. Our own are
  already superellipses (`tools/icons-build.py`, exponent 5); other
  applications' are not, and masking them needs the shell to clip each icon,
  which is its own piece of work.

## Verification

The settings, the metadata, the JavaScript, the magnification arithmetic, the
fallback's order and the Arabic catalogue are all checked by
`tests/test_dock.py`. The strip itself is drawn by the shell, so the photograph
from the capture script is what says it looks right; nothing on the build
machine can see it.
