# WhiteSur, vendored

The look Zient ships is [WhiteSur](https://github.com/vinceliuice), by
vinceliuice, GPL-3.0 (`COPYING` in this directory): the GTK theme, the icon
theme and the cursors. Together they are a complete macOS-like set - buttons,
entries, combos, switches, checkboxes, scrollbars, sidebars, header bars,
menus, the window shadow, the file-manager and application icons, and the
pointer.

What is vendored is the project's own release archive for the two variants we
use, byte for byte, so what the image installs is what upstream built rather
than something we rebuilt from sass here:

| file | from | pinned at |
| --- | --- | --- |
| `WhiteSur-Dark.tar.xz` | gtk: `release/WhiteSur-Dark.tar.xz` | `99247ecd219bdc1c7409baff062b4aafcf1102a7` (tag `2026-09-10`) |
| `WhiteSur-Light.tar.xz` | gtk: `release/WhiteSur-Light.tar.xz` | `99247ecd219bdc1c7409baff062b4aafcf1102a7` (tag `2026-09-10`) |
| `WhiteSur-icons.tar.xz` | icons: the tree `install.sh -d <dir> -t default` builds, `WhiteSur-dark` and `WhiteSur-light`, without the generated `icon-theme.cache` | `73d8040da51a9ed74e47c7366e7e9ff437601a5c` (2026-09-10) |
| `WhiteSur-cursors.tar.xz` | cursors: `dist/`, which upstream builds, as `WhiteSur-cursors/` | `e190baf618ed95ee217d2fd45589bd309b37672b` (2025-04-05) |

The icon and cursor archives are built here rather than downloaded because
upstream publishes no archive for them; what goes in is exactly what their own
installer produces at those commits, with the icon cache left out because the
image regenerates it.

`mkosi.postinst.chroot` extracts the two GTK variants into `/usr/share/themes`,
the icons and cursors into `/usr/share/icons`, and appends
`/etc/gtk-4.0/zient-overrides-{dark,light}.css` - our colours, our
surfaces, our typography and our window controls, generated from
`tokens.json` - to the theme's `gtk-4.0/gtk.css`. Nothing else about upstream's
files is edited.

Upstream is GPL-3.0 and this repository ships the licence beside it. The theme
is a build input, not a fork: when upstream changes, the archive is replaced and
the commit above moves with it.
