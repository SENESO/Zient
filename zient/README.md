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
- A fix verified only where it was applied is not verified. Runs 160, 161 and
  162 each died on the same missing file in a different rule of `mk/chroot.mk`:
  the fix went into the rule that had failed, and the check confirmed the rule
  that had just been fixed. The check was sound; the question it asked was too
  small. That is the no-op gate one level up, and it costs a full build each
  time. So when a fix lands in a file that repeats a pattern, count the
  occurrences before the push, not just the one that failed, and let a walk over
  the file say it: `zient/ci/check-the-checks.sh` reads `mk/chroot.mk` and fails
  if any rule that hands `scripts/chroot.sh` to a chroot does not stage the
  kernel provider beside it, and `zient/ci/stage-kernel.sh` checks by name that
  what it staged is what `scripts/chroot.sh` calls. The same walk belongs on
  anything else that repeats - the workflow's steps, the staging calls, the
  probe's copy lists - and a walk that only runs when someone remembers to run
  it is not a pre-flight. The workflow runs `zient/ci/check-the-checks.sh`
  before it starts the build, so a staging defect costs seconds instead of a
  run.

Where each piece attaches, read from their tree rather than assumed:

- name: `config/pop-os/26.04.mk` (DISTRO_NAME, DISTRO_VOLUME_LABEL), `data/Release`
- boot menus and artwork: `data/grub`, `data/grub-theme`, `data/isolinux`, `data/efi`
- login: COSMIC's greeter (cosmic-greeter), which takes its own config and image
- wallpaper: COSMIC's background setting, fed by `zient/wallpaper.py`

Reading the greeter frames, so nobody mistakes a slow screen for a broken one:

- The first ten to fifteen seconds of a greeter boot are black, and that is the
  greeter starting, not a blank screen. Run 166's `installed-greeter-15s.png` is
  pure black and `installed-180s.png` from the same boot is the whole login
  screen - wallpaper, date and time, icon row, avatar, name and password field.
  A verdict of "not-yet" on an early frame is a fact about the clock, not about
  the screen.
- The verdict that counts comes from words read out of the frame, never from its
  colour or its size. A frame the reader cannot read says so in its own words.

Reading the installed proof, which is blind in a way the live one is not:

- The shipped image runs `zient-watch` on the installed system and it owns
  `ttyS0` from about one second in, so the installed proof never sees its own
  boot messages on the console. A machine that started the proof's unit and one
  that never did look identical from the harness's side of the serial port.
- So the wrapper writes `/var/log/installed-game-proof.log` on the disk before it
  touches the share, and the harness reads that file back afterwards. Three states
  that used to be one blank record are now three: no file at all (the unit never
  started), a file that stops at the mount (the unit started and the share
  failed), and a file carrying the exit code (the proof ran and said how it
  ended). A poweroff on its own is not a success signal: the harness stopping a
  machine at its timeout looks the same from outside.
- The enable link is part of the scaffolding that has to be read back. A unit and
  its script with no link in `multi-user.target.wants` is a machine with nothing
  to do, and the wait for it looks exactly like a slow proof.
