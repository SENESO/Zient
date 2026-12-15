# Colloid icon theme

The system's icon theme: the folders, mime types, device and status symbols, and
the generic fallbacks - everything Zient does not draw itself.

- Upstream: https://github.com/vinceliuice/Colloid-icon-theme
- Version: 2026-08-10 (the release tag)
- Tarball: https://github.com/vinceliuice/Colloid-icon-theme/archive/refs/tags/2026-08-10.tar.gz
- SHA-256: `367c3ce3ab85721e41ca9aa4fccd1761ec236d1b8cd7daf65f5e9ec88c1a8a15`
- Licence: GPL-3.0. The text is in `LICENSE` beside this file.

It is not vendored. Vendoring it put 52 MB into the repository and the same into
the image, so `install.sh` fetches the pinned tarball at build time, checks the
checksum above, and installs the dark variant into the image's
`/usr/share/icons`. Only the dark variant ships; the seven entries that point at
the light variant are resolved by copying their targets in, so the shipped theme
is self-contained. A light session falls through to Papirus for those symbols.

The build calls it once, before the image's icons are indexed:

    tools/colloid/install.sh "$BUILDROOT/usr/share/icons"

Papirus is the fallback parent and is packaged in Ubuntu (`papirus-icon-theme`,
also GPL-3.0), so it comes from the archive rather than from here.

Neither theme is derived from Apple's artwork. WhiteSur's icon theme is not
shipped for that reason: its GPL covers the author's work, not Apple's trade
dress. The WhiteSur GTK theme stays, because that is widget styling.
