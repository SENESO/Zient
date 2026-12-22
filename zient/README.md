# The Zient identity layer

This directory is the whole of what is ours on top of Pop!_OS 26.04. It is
written against this tree and from nothing else: no file here was copied,
ported or adapted from the earlier tree.

Rules this layer keeps:

- Nothing GNOME. The desktop is COSMIC (COSMIC Epoch, the Rust shell), and if
  something we want has no COSMIC equivalent it is not shipped yet.
- Identity only: the name, the mark, boot and login branding, and a wallpaper
  drawn here. No apps, no store, no installer chrome, no shell extensions.
- Every picture in here is drawn by code in here, so it cannot drift from what
  it claims to be and it carries no licence we cannot quote.

Where each piece attaches, read from their tree rather than assumed:

- name: `config/pop-os/26.04.mk` (DISTRO_NAME, DISTRO_VOLUME_LABEL), `data/Release`
- boot menus and artwork: `data/grub`, `data/grub-theme`, `data/isolinux`, `data/efi`
- login: COSMIC's greeter (cosmic-greeter), which takes its own config and image
- wallpaper: COSMIC's background setting, fed by `zient/wallpaper.py`
