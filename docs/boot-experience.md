# Boot, login and lock: the single screen

The whole idea is one line: a person should see **one screen** that changes, not
three programs swapping places. That is what Mac does and Windows does not.

## The stages

| Stage | What happens | File |
|---|---|---|
| GRUB | Zient menu, dark background, no technical text | `usr/share/zient/boot/grub.cfg` |
| Plymouth | The mark in the centre, a thin line breathing under it, **no text at all** | `usr/share/plymouth/themes/zient/` |
| Handover to login | The same background, the same resolution, a soft fade | `etc/gdm3/greeter.dconf-defaults` |
| Login | User picture, blurred background, password or PIN or fingerprint | GDM + `fprintd` |
| Lock | Large clock, notifications, one gesture to open | `org.gnome.desktop.screensaver` |
| User switching | Without logging anyone out | GDM, enabled |

## The acceptance test, which is the point

**No black flash and no resolution change between any two stages, from firmware to
the desktop.**

That is not an aesthetic preference. The black flash is what makes a system feel
assembled from parts, and a person cannot name it, but feels it every time they
open the machine.

## What is done

- Plymouth: the mark in the centre, the thin line under it, and no text.
  `zient.script` calls no text function at all.
- GRUB: `GRUB_GFXMODE=1920x1080,auto` and `GRUB_GFXPAYLOAD_LINUX=keep`, so the
  kernel continues in the mode GRUB chose, and that is what prevents the flash.
- Login screen: the same background file, the same colour and the same logo the
  desktop uses, and the same icon set, cursors and font
  (`etc/gdm3/greeter.dconf-defaults`).
- GDM's own settings in `etc/gdm3/custom.conf`: Wayland written explicitly rather
  than inherited, automatic login off, TCP off, and root not allowed on the
  chooser.
- Fingerprint: `fprintd` in the image, and GDM uses it when the machine has a
  reader.
- Lock: one background, a large clock, notifications, one gesture to open.
- User switching: `disable-user-switching` left at `false`.

## What is still missing

- **Face unlock:** GNOME has no face reader. `howdy` works through PAM with an IR
  camera, and it is not in the image. This says it is unavailable rather than
  promising it.
- **The logo on the login screen:** set to the mark without a plate, because the
  screen background is dark. What still needs a real machine is whether the screen
  itself opens like this.
- **PIN:** GDM supports it in enterprise configuration, not in the normal
  interface. Until that is sorted, what exists is the password and the
  fingerprint.
- **The fade between Plymouth and GDM:** set with `plymouth-quit-wait` and the
  ordering of `gdm.service`, and not tried on a real machine yet. That is the
  first thing to confirm on the first boot.

## Where this sits in the plan

Before the third level of shell work (the patches in gnome-shell and mutter),
because the boot experience is the first thing a person sees and the last thing
they will forgive.
