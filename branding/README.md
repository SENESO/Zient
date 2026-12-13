# Zient branding: what is real and what is a placeholder

## The mark

`logo/zient-logo.svg` is the master: a dark rounded square with a blue Z. `logo/zient-mark.svg` is the same Z on a transparent background, for watermarks and small sizes.

**This is placeholder artwork, made to get every branding surface wired to a real file.** It is not a designed identity. It exists so the build has something to install and so the next person has a shape to replace rather than a blank.

To replace it:

1. Put the new mark in `logo/zient-logo.svg` (512x512, square, works at 32px).
2. Re-render the PNGs (see below).
3. Nothing else changes: no config file names the artwork, only paths.

## Palette

| Role | Hex | Where it is used |
|---|---|---|
| ink | `#0B0E17` | backgrounds: GRUB, plymouth, Calamares, wallpaper |
| surface | `#151A26` | panels, input fields |
| accent | `#4C8DFF` | the Z, default buttons, progress bars |
| text | `#E6EAF2` | body text on dark |
| muted | `#8A93A6` | secondary labels, the GRUB timeout line |

## Re-rendering the PNGs

Every PNG in `mkosi.extra` is generated from the SVG with ImageMagick. From the repo root:

```sh
magick -background none branding/logo/zient-logo.svg -resize 256x256 mkosi.extra/usr/share/plymouth/themes/zient/logo.png
magick -background none branding/logo/zient-logo.svg -resize 256x256 mkosi.extra/usr/share/calamares/branding/zient/productLogo.png
magick -background none branding/logo/zient-logo.svg -resize 128x128 mkosi.extra/usr/share/calamares/branding/zient/productIcon.png
magick -size 64x64 xc:none -fill '#4C8DFF' -draw 'circle 32,32 32,10' mkosi.extra/usr/share/plymouth/themes/zient/pulse.png
magick -background none branding/logo/zient-mark.svg -resize 520x520 -alpha set -channel A -evaluate multiply 0.10 +channel /tmp/mark.png
magick -size 1920x1080 gradient:'#0B0E17-#161C2B' /tmp/mark.png -gravity center -composite -depth 8 -define png:color-type=2 mkosi.extra/usr/share/grub/themes/zient/background.png
cp mkosi.extra/usr/share/grub/themes/zient/background.png mkosi.extra/usr/share/calamares/branding/zient/wallpaper.png
cp mkosi.extra/usr/share/grub/themes/zient/background.png mkosi.extra/usr/share/backgrounds/zient/default.png
```

The GRUB background must stay 24-bit PNG without alpha: grub's `png` module reads it, and transparency is where it usually breaks.

## What still needs real design work

- **The mark.** A geometric Z is a placeholder, not an identity. It says nothing about the product.
- **A wordmark.** There is none. `os-release` and Calamares only use `Zient` as text.
- **The GRUB theme font.** It uses Unifont because converting Inter to a `.pf2` needs `grub-mkfont` at build time. Adding Inter means generating the font in `mkosi.postinst.chroot`.
- **The plymouth animation.** The current one is a slow fade on a dot. It is deliberately minimal because it cannot be tested without a real plymouth.
- **Calamares slideshow.** No `show.qml`, so no slideshow during install.

## Licence

The placeholder artwork in this directory was made for this repository and carries the repository's licence. The fonts the desktop uses, Inter and Noto, are both SIL Open Font License; neither is bundled here, both come from Ubuntu packages.
