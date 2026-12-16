# No Linux in the user's face

The standard: a person should not feel they are on Linux. The feeling wanted: Mac
polish, Windows familiarity. This file is rules, and underneath them a test that
fails if a rule is broken.

## The rules

1. **No technical word in any text the user sees.** No package name, no config file
   path, no shell command, no `sudo`, no `root`, no `permission denied`, no
   `dconf`, no `gsettings`, no GNOME extension name, and no word that needs a
   dictionary.
2. **Every error message is one plain sentence:** what happened, what the system is
   doing now, and one button at most. No stack trace, no exit code, no log on the
   screen.
3. **No path needs a terminal.** Anything that needs a terminal today either has an
   interface, or is written into `docs/steps-audit.md` as a defect.
4. **No window in the default toolkit's shape.** Every window of ours has one
   shape, one button order, and plain words.
5. **Nothing that gives away the base:** no Ubuntu mark, no package manager window,
   no GRUB text, no init messages, and no text fallback for plymouth. The full list
   is in `docs/debranding.md`.

## What we take from Windows and Mac on purpose

| Thing | From | Ours |
|---|---|---|
| Window buttons on the left | Windows | `button-layout='close,minimize,maximize:'` |
| Super alone opens the menu | Windows | Zient launcher |
| Super+D, Super+E and Super+L | Windows | Present |
| Alt+Tab and Alt+F4 | Windows | Present |
| Ctrl+Shift+Esc for System Monitor | Windows | Present |
| Alt+Shift and Super+Space to switch language | Windows | Both bound |
| Cmd+Space for search | Mac | Zient launcher |
| Cmd+Q, Cmd+W, Cmd+N, Cmd+comma | Mac | In the Mac profile |
| Cmd+Tab and Cmd+backtick to switch | Mac | Present |
| Instant search in Settings | Mac | GNOME search |
| Quick preview with Space | Mac | Zient Preview |
| Home folder, trash, desktop | Both | The same shape |
| One screen from boot to login | Mac | `docs/boot-experience.md` |

## What is checked

`tests/test_plain_language.py` checks every string in the Arabic catalogs, every
`.desktop` file, and every store description, and fails if it finds a word from the
blocked list. The only word that gets through is the name of a command of ours
(`zient-store` and the like), because the person using the terminal is us calling
it, not the other way round.
