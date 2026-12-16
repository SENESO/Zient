# Roadmap

This order is sequential on purpose: one item is done, committed and decided, then
the next. Every item is written with its real state beside it, not a promise.

## The six essentials

| # | Item | State | What it means |
|---|---|---|---|
| 1 | Preview | Done, needs a real desktop | Opens any file, annotates it, signs it, crops it, rotates it, converts it |
| 2 | Launcher | Not yet | Search across apps and files, calculation and unit and currency conversion inside the search, and correct Arabic |
| 3 | Notes and Reminders | Not yet | Notes and reminders, and sync between them |
| 4 | Backup UI | Not yet | An interface over btrfs snapshots that a non-technical person understands, and one go-back button |
| 5 | Screenshot + OCR | Not yet | Screenshot, annotate it, and text extracted from it |
| 6 | Phone link | Not yet | A clean interface for the link |

## Windows fingerprints

After the six, and by the same rule: one after the other.

| Item | Why | Note |
|---|---|---|
| Snap Layouts | GNOME does not have it: hover the maximize button and choose a split | Needs an extension or a shell patch |
| Clipboard history on `Super+V` | Windows 11 has it, GNOME does not | Needs a clipboard manager + search + settings |
| The PowerToys set | Advanced window zones, bulk rename, colour picker, text extraction from an image, always-on-top | Each tool on its own, not one bundle |
| Task View and Alt+Tab with previews | GNOME has the Overview, but Alt+Tab has no preview | Real previews need the compositor |
| Face unlock | Windows Hello | Needs an IR or 3D camera, and not every machine has one |

## Mac fingerprints

| Item | Why | Note |
|---|---|---|
| Stage Manager | A focus mode: one app in front, the rest to the side | Needs a shell extension |
| Spotlight | = item 2 (the Launcher) | Not a new item |
| Quick Look | = item 1 (Preview) | Not a new item |
| Time Machine | = item 4 (Backup UI) | Not a new item |

## The shell workstream

After the apps, not before them. The goal: the best of every interface, built on
GNOME rather than replacing it.

| Item | From | What it means |
|---|---|---|
| Dock | Mac shape + Windows behaviour | Window grouping, pinning, and right-click menus (jump lists) |
| Snap Layouts | Windows 11 | Hover the maximize button and choose a split |
| A clean top bar | Mac + Windows | Search and system state in one bar |
| Mission Control | Mac | A look at every window |
| Window buttons | Windows (right) / Mac (left) | Right by default, and a switch to the left tied to the shortcut profile |

### The shell in three levels, with the cost of each

| Level | What is in it | Cost |
|---|---|---|
| 1. Settings, themes and defaults | Icons, fonts, colours, radii, transparency, window buttons, wallpapers | Days |
| 2. Extensions | Dock, taskbar behaviour, Snap Layouts, smooth animation, top-bar blur, context menus | Weeks |
| 3. Patches to gnome-shell and mutter | Motion, gestures, the overview, and the micro-interactions | Months, and after the image actually boots |

**A binding rule:** we do not depend on any extension installed from the web. Any
extension we depend on is forked, pinned to GNOME 50, and maintained by us. A GNOME
update from above switches the extension off and leaves the user with a broken
screen, and that is the fastest way to lose a user.

## Boot, login and lock experience (before level 3)

The single screen: Plymouth, a soft handover to the login screen, a login with a
picture and a fingerprint, a lock with a large clock, and user switching without
logging out. The acceptance standard is in `docs/boot-experience.md`: no black flash
and no resolution change between any two stages, from firmware to the desktop.

**Why before level 3:** level 3 touches motion and gestures, and the boot experience
is what sets the feel of the whole system. It is the first thing a person sees and
the last thing they will forgive.

---

## What we will not do

**Continuity, Handoff, iMessage and AirDrop.** These are not code we are missing;
they need Apple's own hardware and its closed protocols. Any attempt comes out
half-working, and half-working is worse than nothing.

**The substitute:** LocalSend for moving files between machines, which is open
source and runs on Windows, Mac, Linux, Android and iOS. The app is in the store,
and needs trying on Zient.
