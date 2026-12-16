# MacTahoe icon artwork, vendored

Source: https://github.com/vinceliuice/MacTahoe-icon-theme, branch `main`, file
`src/apps/scalable/terminal.svg`, fetched 16 December 2026. The repository
declares GPL-3.0 and `COPYING` here is that licence, unmodified.

What this is: the source artwork for the applications the grid and the dock draw.
Our derived tiles are GPL-3.0 because of it, and the sources travel with them -
this directory is that source, and the scripts that derive from it are in
`tools/`. Nothing here is Apple's artwork: MacTahoe is a rendering of the Mac
register by its own author, which is what makes it shippable at all.

Scope: only the icons the grid and the dock actually draw. Anything else falls
back to the theme the image already carries, so the download stays small and the
licence claim covers only what we ship.

The first application derived from it is Terminal, whose artwork is the dark
window that reads as a white glyph on our plate today. It is at
`mkosi.extra/usr/share/icons/Zient/scalable/apps/org.gnome.Terminal.svg`.
