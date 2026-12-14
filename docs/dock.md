# The dock

The dock is Ubuntu Dock (Dash to Dock) with our defaults, because it already
does the hard parts: favourites, running applications, click to switch, drag to
reorder, and a position the user can change. What it does not do is look like
the dock in `macos-study.md` §5.4, so this is the list of what we changed, what
we can still change through its own schema, and what it cannot do at all.

## Changed (settings, in `99_zient-dock.gschema.override`)

| what | setting | why |
|---|---|---|
| launcher at the left end | `show-apps-at-top=true` | macOS puts Launchpad at the start of the strip, not the end |
| a dot under a running app | `running-indicator-style='DOTS'` | macOS marks a running application with a dot, not a bar |
| a translucent strip | `transparency-mode='FIXED'`, `background-opacity` | the strip is a material over the wallpaper, not a slab; the opacity is a token (`dock.background-opacity`) |
| 48px icons, fixed | `dash-max-icon-size`, `icon-size-fixed` | the study's number, unchanged |

## Still to do, and why it is not a setting

- **Magnification on hover.** Dash to Dock has no such feature; there is no key
  to turn on. The study asks for 1.4× at the pointer with a cosine falloff over
  three neighbours and 180ms (`§5.4`). Producing it means either a companion
  extension that scales the dock's own icon actors, or a dock of our own. Both
  are real work and neither is a default; this file will say which was chosen
  when it is done.
- **Squircle icons.** Our own application icons are already superellipses
  (`tools/icons-build.py`, exponent 5). Icons that belong to other applications
  are whatever their own icon theme draws, usually a rounded square, and GNOME's
  dock does not mask them. A macOS-shaped dock needs either a mask in the shell
  or an icon theme that draws every icon on the same squircle canvas.
- **A shadow under the strip.** CSS on the dock's actor, and it needs a
  photograph to tune rather than a guess.

## Verification

Settings are checked by `tests/test_dock.py` against the generated override and
the tokens, so a token and the shipped default cannot drift apart. Whether the
strip looks right is decided by the photograph the capture script takes.
