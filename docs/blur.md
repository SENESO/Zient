# Blur: the extension we ship, and who maintains it

The decision is in `docs/decisions.md` number 27. This file says what was actually
verified, and what still needs a laptop.

## 1. What ships

| Item | Value | Kind |
|---|---|---|
| Extension | Blur my Shell, `blur-my-shell@aunetx` | [V] |
| Version | v78, released 11 November 2026 | [V] |
| The file downloaded | `blur-my-shell@aunetx.shell-extension.zip` from GitHub releases | [V] |
| sha256 | `b8d48cafae520c13ccb5a1648024db1b539aa35573f22074b682676375b050fa` | [V] |
| Size | 456343 bytes, 186 files after unpacking | [V] |
| Licence | GPL-3.0-or-later | [V] |
| Install location | `/usr/share/gnome-shell/extensions/blur-my-shell@aunetx` | [V] |
| Shell versions in the metadata | 46 to 51 | [V] |

The Arabic translation comes with the release itself
(`locale/ar/LC_MESSAGES/blur-my-shell@aunetx.mo`), not from us, so there is no
msgid of ours in the catalog.

## 2. The fork, and how we know it is still the same one

`extensions/blur-my-shell.pin.json` holds the version, the URL, the hash and the
size, and `extensions/blur-my-shell.manifest` holds a sha256 for each of the 186
files.

```
tools/extension-vendor.py check                     # the tree we ship against the manifest, no network
tools/extension-vendor.py verify-pin blur-my-shell@aunetx   # downloads the release again and compares
```

`verify-pin` ran on 13 December 2026: the hash matched, and the tree matched the
downloaded release file by file, which means `local_patches` is empty on purpose.
The first patch we make is recorded in `local_patches` in the same pin file, and
the manifest is regenerated, so the difference from upstream is written down
rather than kept in someone's head.

## 3. How it is enabled

`/etc/dconf/db/local.d/10-zient-blur` writes
`org.gnome.shell.enabled-extensions`. That key is **one list, not a merge**:
whoever writes it last wins. Ubuntu enables its own bundle from
`10_ubuntu-dock.gschema.override` inside `gnome-shell-ubuntu-extensions`, so our
list repeats every extension that package ships (from the resolute file list, 13
December 2026) and adds ours. If Ubuntu changes its bundle, the list has to change
with it, or the missing extensions go quiet without anyone noticing.

## 4. Our defaults

Upstream's default is [V], our choice is [J], and the reason is written down.

| Key | Upstream | Ours | Why |
|---|---|---|---|
| `applications.blur` | `false` | `true` | Without it the shell blurs and the windows do not |
| `applications.enable-all` | `false` | `true` | Every window, not a whitelist we maintain |
| `applications.unblur-when-fullscreen` | `false` | `true` | A fullscreen video gets no blur |
| `applications.dynamic-opacity` | `true` | `true` | Left alone, and written down so it is visible |
| `applications.blacklist` | `['Plank','Conky']` | + the video players in our image | An opaque window has no way to be detected, so we name it |
| `power-saver` | `true` | `true` | Blur turns itself off on battery |
| `panel.blur` | `true` | `true` | |
| `popup.blur` | `true` | `true` | |
| `popup.static-blur` | `false` | `false` | Dynamic blur, as upstream |

The exception that cannot be done in code: blur here is a trick in the shell, an
opaque window has no blur to begin with, and a transparent window gets blurred.
There is no opacity detection, so the blacklist is the only tool.

## 5. The off switch

Three levels, smallest to largest:

1. **One user, no terminal:** Tweaks -> Extensions -> Blur my Shell -> off. That
   writes to their own dconf, beats any default of ours, and nothing is locked.
2. **The whole machine, without touching anyone's home:** `zient-blur off` (then
   `zient-blur on` to come back, and `zient-blur status` for the state). It writes
   `/etc/dconf/db/local.d/99-zient-blur-off` and calls `dconf update`. Needs root,
   and needs a log out and back in.
3. **Removal:** delete `/usr/share/gnome-shell/extensions/blur-my-shell@aunetx`
   and `10-zient-blur`, then `dconf update`. The extension is not part of the
   shell, so nothing else falls over.

## 6. The cost, plainly

- **Time:** a day or two of engineering with every GNOME release (March and
  September), held at the `.beta`, plus testing time, plus the chance of an
  unplanned hotfix. That is [J], an estimate rather than a measurement.
- **Performance numbers:** none. The project publishes no benchmark and neither
  does anyone else, and we have not booted an image yet. There is no frame number
  and no battery number in any file in this repo, and whatever gets written has to
  be [M], measured on the laptop: frame timing and power draw with dynamic blur at
  4K and at 1440p/165Hz.
- **Quality:** this is not compositor blur. Transparency drops a little so the
  blur can show, so text contrast drops a little. It will not be as clean as
  Plasma and never will be.

## 7. Checklist with every mutter or gnome-shell update

The extension runs inside the shell, so the shell loads it at every login. The
test that catches the break before the user does:

1. Normal login: blur on the top bar, and on the menus (Quick Settings and the
   calendar).
2. A normal window: blur behind its content.
3. Fullscreen video: no blur.
4. Lock and unlock: blur is back, and the radius is unchanged (the project's
   history has exactly four problems at this point, all closed).
5. Suspend and wake: the same.
6. `journalctl -b -o cat /usr/bin/gnome-shell | grep -i -e blur -e extension`
   must be free of errors.

## 8. How to bump the version

1. `tools/extension-vendor.py verify-pin blur-my-shell@aunetx` on the current
   version, so we know where we stand.
2. Download the new zip, compute the sha256, write it into `pin.json` with the
   version and the date.
3. Unpack over
   `mkosi.extra/usr/share/gnome-shell/extensions/blur-my-shell@aunetx`, and
   regenerate the manifest.
4. `tools/extension-vendor.py check`, then `./tests/run.sh`.
5. If we carry a patch, write it into `local_patches`, and compare the difference
   against the new release before deleting the old one.

## 9. What is verified and what is not

**Verified:** the version and hash from the official release; the tree matches the
download file by file; the schemas compile with `glib-compile-schemas` (ran it on
the tree and it produced `gschemas.compiled`); `mkosi.postinst.chroot` compiles the
schemas of every extension in the image; `zient-blur off/on/status` ran against a
temporary directory in the test; the dconf file parses correctly as a keyfile.

**Not verified:** no image has been booted, so there is no evidence the shell
loads the extension, and there is no real blurred screenshot from Zient. There is
no performance measurement. Until both of those happen, any talk of "look" or
"speed" is talk, not measurement.
