# The compositor patch: blur behind other people's windows

> **Deferred by decision.** Decision 27 in `docs/decisions.md` rejected forking
> mutter: blur ships as a pinned extension (Blur my Shell v78, `docs/blur.md`).
> This file is kept as a plan in case the decision changes, and it is neither
> implemented nor a description of what is in the image.

This is the file written before the code. The purpose: real blur behind a window's
content, and a rim that moves with the window edge as it moves. The current shell
does not do that.

## What exists today, verified

- **mutter has no per-window blur.** `MetaWindowActor` composes the window content
  (`MetaShapedTexture`) and paints it; there is no blur pass in
  `meta-window-actor.c` (branch `gnome-50`, read 13 December 2026: the functions
  present are `meta_window_actor_sync_actor_geometry` and
  `meta_window_actor_paint_to_content`, and nothing blurring).
- **The blur we see in GNOME is in the shell's overview**, not in mutter:
  `shell_blur_effect_new()` in `src/shell-blur-effect.c` in gnome-shell, applied
  to a shell actor only.
- Which means the blur we want does not exist anywhere we can use, and has to be
  written.

## What the patch touches

| File | Change |
|---|---|
| `src/compositor/meta-window-actor.c` | Add a blur pass in `paint` before drawing the `MetaShapedTexture`, and store the result in a cached texture |
| `src/compositor/meta-surface-actor.c` | Provide the region to be blurred (the rounded edges) and the damage |
| `src/compositor/shaders/` | A new shader: two-scale blur + desaturation + rim |
| `src/meta/settings` | One key `zient-blur-mode` (full / reduced / off), read from the ladder |

We do not touch the shell, and we do not fork it, so updating means touching
mutter's files only.

## The cost against the budget

- **Memory:** one cached texture per blurred window, at half resolution: a
  1920x1080 window is 4.2 MB. The limit in `docs/design-language.md` is 24 MB per
  window, so one or two windows is fine and twenty is a problem - which is why
  blur is for the active window and the one under it only.
- **GPU:** one pass per blurred window, and only when the damage changes. A
  still window = zero work.
- **What we do not accept:** blurring a window while it moves fast (a new pass
  every frame). In motion we use the cached texture, and the difference is not
  visible.

## The grades when the patch is not there

The patch will not be on every machine: anyone running Ubuntu's mutter, or a new
GNOME release before we rebase, runs without it. Then:

| State | Look |
|---|---|
| Patch present, strong GPU | Full glass: blur + a moving rim |
| Patch present, weak GPU | Half-resolution blur, static rim |
| Patch absent | **Our own surfaces are full glass from GTK CSS**, and other people's windows get a flat translucent fill |
| Neither | Opaque, clean, nothing broken |

**The rule:** not one state looks broken. What goes missing is depth only.

## How we keep it across GNOME releases

1. The fork is pinned to a specific tag (GNOME 50 / mutter 50.x), as decision 21
   says.
2. The patch is one file in `repo/mutter/` as a `git format-patch` series, so the
   rebase is legible.
3. A CI job builds the fork, runs a headless compositor, and confirms it starts
   and puts up a window.
4. If the rebase fails, the image builds with stock mutter, and the look drops a
   grade. No build fails because of the patch.

## What we cannot confirm before the laptop

- That blur runs fast enough on integrated graphics. The numbers in the budget
  table are marked "not confirmed" until they are measured.
- That there is no tearing or motion delay with the patch.
- That shim and Secure Boot are unaffected - mutter is not signed, so there is no
  relationship, but that will be confirmed on the first boot.

## The order

1. Our own surfaces with the material (working: `tools/theme-build.py`).
2. The patch: shader + pass on `MetaWindowActor` + the settings key.
3. The moving rim in the same pass.
4. The automatic rebase + the CI job.
