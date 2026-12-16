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

## The mapping, one line per icon name

Each file in `src/apps/scalable/` of the upstream repository, fetched the same
day, shipped under the name the application's desktop entry actually asks for
(the names come from the masker's own log, which prints every entry and its
`Icon=`):

| upstream file | shipped as | the entry that asks for it |
| --- | --- | --- |
| terminal.svg | org.gnome.Terminal.svg | org.gnome.Terminal.desktop |
| preferences-system.svg | org.gnome.Settings.svg | org.gnome.Settings.desktop |
| file-manager.svg | org.gnome.Nautilus.svg | org.gnome.Nautilus.desktop |
| accessories-screenshot.svg | org.gnome.Screenshot.svg | org.gnome.Screenshot.desktop |
| help.svg | org.gnome.Yelp.svg | org.gnome.Yelp.desktop |
| preferences-kde-connect.svg | kdeconnect.svg | org.kde.kdeconnect.app.desktop |
| printer.svg | printer.svg | system-config-printer.desktop |
| wine.svg | winetricks.svg | winetricks.desktop |
| preferences-desktop-locale.svg | preferences-desktop-locale.svg | gnome-language-selector.desktop |
| firefox.svg | firefox.svg | firefox.desktop |
