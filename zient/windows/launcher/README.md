# zient-wine-run

The program a double-click reaches. One entry point for every Windows file, so
that a person never has to know which of them they are looking at.

    zient-wine-run FILE [ARGS...]
    zient-wine-run --dry-run FILE      say what it would do, run nothing
    zient-wine-run --install FILE      treat it as an installer

## What it decides, and from what

Nothing is decided from the file name alone, because a name is a claim and the
file has bytes:

- **PE header**: machine type (32-bit or 64-bit), and whether the file is a
  program with a window, a console program, or a library. A library is refused,
  with a code, rather than started and left to fail.
- **Console programs run directly**, so their output and exit code are the
  launcher's to report. Windowed programs are started through Wine's shell, so
  they behave like programs started from the desktop.
- **Installers** are `.msi` (Windows Installer), or a program whose name says
  setup, install, update, patch or uninstaller. They are run directly and their
  exit code is the answer. After one succeeds, the shortcuts it created in the
  environment are turned into launchers, which is the other half of the promise:
  the program is not only run, it is there afterwards.

## The environment

One prefix, at `~/.local/share/zient/wine/prefixes/default`, overridable with
`ZIENT_WINE_PREFIX`. It is created once: the directory first, then
`wineboot --init --quiet`, because Wine's loader creates a missing prefix itself
and shows its own dialog while it does. The first run prints one line saying so;
after that there is nothing to wait for.

## When it fails

Every failure ends with a short code, so a person who cannot fix it has
something to quote:

| Code | Meaning |
| --- | --- |
| `ZIENT-WINE-1` | no Windows runtime is installed |
| `ZIENT-WINE-2` | this file is not a Windows program |
| `ZIENT-WINE-3` | the Windows environment could not be prepared |
| `ZIENT-WINE-4` | the program failed, with its exit code |
| `ZIENT-WINE-5` | the program ran, and its launcher could not be created |

## What is not here yet

- **Proton.** The runtime is chosen in one function with one branch today. A
  game that a Proton rule covers will be added there, and nothing else in this
  file needs to change.
- **Progress.** The first run prints a line and then waits. A window with a
  progress bar belongs here, drawn by Zient rather than by Wine, and it is the
  next thing to add.
- **Per-program environments.** Everything shares one prefix. Programs that
  disagree about a Windows version need their own, and the compatibility
  database is where that decision will be written down.

## Tests

`test_zient_wine_run.py` covers the decisions without Wine: headers, installer
detection, refusal of a library, the dry run, the prefix rules. Running a real
program is `smoke.sh`'s job, on a machine that has one, and it does exactly that
with `cmd.exe` and `notepad.exe` from Wine's own tree.
