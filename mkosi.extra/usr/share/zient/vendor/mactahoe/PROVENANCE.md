# MacTahoe, vendored


## The icon theme

`MacTahoe-icons.tar.xz` is [MacTahoe-icon-theme](https://github.com/vinceliuice/MacTahoe-icon-theme)
by vinceliuice, GPL-3.0 (`COPYING-icons`), pinned at `839848b9a8a38a92a6936e30c4abe35cc6f2546d`.

It is built here rather than downloaded because upstream publishes no release
archive: the tarball is exactly what `install.sh -d <dir> -t default` produces at
that commit - `MacTahoe`, `MacTahoe-dark` and `MacTahoe-light` - with the icon
cache left out because the image regenerates it. The image installs it as the
system icon theme, with WhiteSur's icon theme as the fallback for names it does
not carry.

## The wallpaper

| file | from | pinned at |
| --- | --- | --- |
| `usr/share/backgrounds/zient/mactahoe-day.jpeg` | MacTahoe-gtk-theme, `wallpaper/MacTahoe-day.jpeg` | `main`, 16 December 2026 |
| `usr/share/backgrounds/zient/mactahoe-night.jpeg` | MacTahoe-gtk-theme, `wallpaper/MacTahoe-night.jpeg` | `main`, 16 December 2026 |

Both 3840x2160, taken byte for byte from the theme's own repository under its
COPYING (GPL-3.0), the same licence as the icon theme beside them. They are not
Apple's wallpapers: the reference's desktop reads as Mac partly because the
picture behind the windows is not a flat ramp, and a flat ramp is also why a
blurred bar looked like a solid black one - there was nothing behind it to show
through.

## The shell theme

| what | from | pinned at |
| --- | --- | --- |
| `usr/share/themes/MacTahoe-Dark/` | MacTahoe-gtk-theme, `release/MacTahoe-Dark.tar.xz` | `main`, 16 December 2026 |

The release archive is the project's own build, unpacked as shipped. It carries
a `gnome-shell` directory beside the GTK themes, and that directory is what the
bar is made of: the panel's material, the right-hand cluster's pill and glyph
shapes, and the popover. Selected through User Themes (vendored separately under
`vendor/user-theme`). The GTK theme in use stays WhiteSur-Dark; this is the
shell only.
