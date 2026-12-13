# Zient branding: what is real and what is a placeholder

## The mark

The mark is **generated**. `tools/icons-build.py` draws it, and both files in
`logo/` are its output: `zient-logo.svg` is the letter on the app icons' own
tile, `zient-mark.svg` is the bare letter on transparent for surfaces that are
already dark. Nothing here is drawn by hand, and nothing is rendered with a list
of commands a person runs.

The letter is a filled Z on the same 512 tile and the same light direction as
every app icon. The top and bottom bars are the front plane in white, the
letter's own diagonal is the back plane at 50%, so the fold is the letter's
geometry rather than an effect laid on top. At 32 pixels the two values still
read; the earlier stroke drawing did not.

## Where it appears, and at what size

A light surface gets the tile, a dark one gets the bare letter. The table lives
in `SURFACES` in `tools/icons-build.py`; a new surface is a row there, never a
new file.

| Surface | File | Form | Size |
| --- | --- | --- | --- |
| Boot splash | `usr/share/plymouth/themes/zient/logo.png` | bare | 256 |
| Installer header | `usr/share/calamares/branding/zient/productLogo.png` | bare | 256 |
| Installer window icon | `usr/share/calamares/branding/zient/productIcon.png` | tile | 128 |
| About pane | `usr/share/pixmaps/distributor-logo.png` | tile | 128 |
| Login screen | `usr/share/pixmaps/zient-logo.png` | bare | 128 |
| Dock, launcher, store | `usr/share/icons/hicolor/scalable/apps/zient-logo.svg` | tile | scalable |

`tests/test_mark_surfaces.py` holds this: the masters are the generator's
output, every committed PNG is the size its surface declares, and no PNG still
carries a colour from the artwork this replaced.

## Palette

## Palette

| Role | Hex | Where it is used |
|---|---|---|
| ink | `#0B0E17` | backgrounds: GRUB, plymouth, Calamares, wallpaper |
| surface | `#151A26` | panels, input fields |
| mark tile | `#2B3A67` to `#141C33` | the mark's tile, top to bottom, the same as every app icon |
| accent | `#4C8DFF` | default buttons, progress bars |
| text | `#E6EAF2` | body text on dark |
| muted | `#8A93A6` | secondary labels, the GRUB timeout line |

## Re-rendering the PNGs

Every PNG in `mkosi.extra` is generated from the same source:

```sh
python3 tools/icons-build.py --png
```

That needs `cairosvg` and `Pillow`, which the build host does not need: the PNGs
are committed, so an ordinary build uses the files as they are. Run the command
when the mark changes, and commit the result. Without `--png` the generator
writes only the SVGs and needs nothing but the standard library.

The GRUB background must stay 24-bit PNG without alpha: grub's `png` module reads it, and transparency is where it usually breaks.

## What still needs real design work

- **The mark at 16 pixels.** The letter is checked at 32, not at 16, where a
  launcher's smallest entry draws it. That check has not been done.
- **A wordmark.** There is none. `os-release` and Calamares only use `Zient` as text.
- **The GRUB theme font.** It uses Unifont because converting Inter to a `.pf2` needs `grub-mkfont` at build time. Adding Inter means generating the font in `mkosi.postinst.chroot`.
- **The plymouth animation.** The current one is a slow fade on a dot. It is deliberately minimal because it cannot be tested without a real plymouth.
- **Calamares slideshow.** No `show.qml`, so no slideshow during install.

## Licence

The placeholder artwork in this directory was made for this repository and carries the repository's licence. The fonts the desktop uses, Inter and Noto, are both SIL Open Font License; neither is bundled here, both come from Ubuntu packages.
