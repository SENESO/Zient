# It runs everything

The promise: any Windows program, any game, any Linux app, and any installer - a
double click and it works, with no setup and no talk about compatibility. That
matters more than any store screen, so it is written before it.

## The table

| Type | What the person does | What the system does | What can fail | How we confirmed it |
|---|---|---|---|---|
| `.exe` installer | Double click | `zient-wine` prepares a prefix, runs the installer, reads what it wrote into the menu, and makes a `.desktop` with the program's name and icon | An installer that wants a .NET or Visual C++ that is not there | Tried on a real prefix? **No** |
| `.msi` | Double click | The same path with `msiexec`, and `msitools` in the image to read the MSI's contents before running | An MSI that asks questions unsupported in silent mode | **No** |
| A Windows program that needs .NET or VC++ | Does nothing | The recipe engine finds what the installer asked for, installs the right runtime from `runtimes.json`, and carries on | A runtime version that is not in the list | Tried on the recipes only, not on a real installer |
| A Steam game on Proton | Double click a Steam link, or install from the store | Steam installs, Proton turns on, and the game's first run makes its own prefix | GPU driver or anti-cheat | **No** |
| `.deb` | Double click | `zient-files` reads the package, shows the name, version and dependencies before installing, then installs | Dependencies that are missing | The reader was tried on real packages; the install was not |
| AppImage | Double click | Confirms it really is an AppImage, confirms the architecture, makes it executable, and runs it | An AppImage that needs FUSE or old libraries | Tried on a real AniCraft, and it works |
| Flatpak | From the store, or double click a `.flatpakref` | Adds the remote, verifies the signature, installs | A remote that is not signed | Tried on ArtCraft and Flathub (signature only) |
| Snap | - | **Not supported** | - | `snapd` removed from the image on purpose |
| tar.gz / zip | Double click | Opens in the file manager, and if it contains an executable that is offered as "run it" | Missing libraries | Partly |

## The four that are unsupported or unconfirmed, written down here

1. **Snap is not supported.** The image has no `snapd` on purpose, and that is a
   recorded decision. Anything that says "install it from Snap" will find an
   alternative route in the store or will not be found.
2. **No real Windows installer has been tried.** The recipes and the prefix logic
   were exercised, but a real installer that is compressed or asks unsupported
   questions will not be called working before it is tried.
3. **Anti-cheat is not supported**, and most competitive games will not work. That
   is a technical limit, not something we can solve.
4. **A game's first run on Proton** needs a working GPU driver, and that will only
   be confirmed on a machine.

## What has to be present for this to work, and where

| Need | Where |
|---|---|
| Wine 11 | Our repo (not in the Ubuntu archive) |
| `wine-binfmt` | The image, so a `.exe` opens on a double click |
| `msitools` | The image, to read MSI |
| `cabextract` | The image, for old Windows installers |
| `winetricks` | The image, for the runtimes |
| File type associations | `/usr/share/applications/mimeapps.list` and `/etc/xdg/mimeapps.list` |
| The handlers | `mkosi.extra/usr/share/zient/store/catalog.json` |

## What the tests check

- Every file type in the table has a `handler` in the catalog, and the test fails
  if a type disappears.
- The recipes validate (`zient-wine validate`) on every test run.
- The AppImage path is exercised on a real file, and the architecture is confirmed.
- The `.deb` is really read (the ar and control members), not guessed.

## What needs the laptop

- A real `.exe` installer from start to finish, and a `.msi` too.
- A Steam game on Proton from the first run.
- Installing a `.deb` with its dependencies.

Those are first in the queue the moment the image boots.
