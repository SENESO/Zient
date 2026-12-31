# The Zient identity layer

This directory is the whole of what is ours on top of Pop!_OS 26.04. It is
written against this tree and from nothing else: no file here was copied,
ported or adapted from the earlier tree.

Rules this layer keeps:

- Nothing GNOME. The desktop is COSMIC (COSMIC Epoch, the Rust shell), and if
  something we want has no COSMIC equivalent it is not shipped yet.
- Identity only: the name, the mark, boot and login branding, and a wallpaper
  drawn here. No apps, no store, no installer chrome, no shell extensions.
- Every picture in here is drawn by code in here, from parts whose licence and
  source are written down beside them: the wallpaper's signs are Noto Sans
  Egyptian Hieroglyphs (SIL OFL 1.1, `fonts/`) and its stone is ambientCG
  Rock035 (CC0 1.0, `textures/`). Nothing is traced from a photograph and no
  picture ships without a licence we can quote in one line.
- No check counts as a check until it has been shown to fail at least once. Four
  harness checks in a row were never seen red - the greeter log path, the frame
  reader that called wallpapers desktops, the game proof's package stanza, and a
  guard that skipped the kernel provider - and each of them read exactly like a
  check that passed. Break the thing deliberately, watch the check go red, put it
  back. `zient/ci/check-the-checks.sh` runs every check in this harness twice,
  once against a fixture that should pass and once against one that should not,
  and fails if a check says the same thing both times. A guard whose red state
  nobody has ever seen is a comment, not a guard.

Where each piece attaches, read from their tree rather than assumed:

- name: `config/pop-os/26.04.mk` (DISTRO_NAME, DISTRO_VOLUME_LABEL), `data/Release`
- boot menus and artwork: `data/grub`, `data/grub-theme`, `data/isolinux`, `data/efi`
- login: COSMIC's greeter (cosmic-greeter), which takes its own config and image
- wallpaper: COSMIC's background setting, fed by `zient/wallpaper.py`
