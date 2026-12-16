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
