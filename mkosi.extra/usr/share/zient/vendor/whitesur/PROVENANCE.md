# WhiteSur, vendored

The GTK theme Zient ships is [WhiteSur](https://github.com/vinceliuice/WhiteSur-gtk-theme)
by vinceliuice, GPL-3.0 (`COPYING` in this directory). It is a complete macOS-like
widget set: buttons, entries, combos, switches, checkboxes, scrollbars,
sidebars, header bars, menus and the window shadow.

What is vendored is the project's own release archive for the two variants we
use, byte for byte, so what the image installs is what upstream built rather
than something we rebuilt from sass here:

| file | from |
| --- | --- |
| `WhiteSur-Dark.tar.xz` | `release/WhiteSur-Dark.tar.xz` |
| `WhiteSur-Light.tar.xz` | `release/WhiteSur-Light.tar.xz` |

Pinned at commit `99247ecd219bdc1c7409baff062b4aafcf1102a7` (tag `2026-09-10`),
which is the 10 September 2026 release.

`mkosi.postinst.chroot` extracts both into `/usr/share/themes` and appends
`/usr/share/zient/theme/overrides-{dark,light}.css` - our colours, our
surfaces, our typography and our window controls, generated from
`tokens.json` - to the theme's `gtk-4.0/gtk.css`. Nothing else about upstream's
files is edited.

Upstream is GPL-3.0 and this repository ships the licence beside it. The theme
is a build input, not a fork: when upstream changes, the archive is replaced and
the commit above moves with it.
