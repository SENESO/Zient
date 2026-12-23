# The Windows compatibility database

This is what a person sees before they download a Windows program on Zient, and
the record that has to exist behind it.

One file per program, in `entries/`. The rating in that file is not written by
hand: `check.py` computes it from the runs in the same file and rejects a file
whose rating its own runs do not support. A program nobody has run says
`unknown`, and `unknown` is what the store shows.

## What a rating means

| Rating | What it tells a person |
| --- | --- |
| `works` | someone ran it on this runtime version, on a real machine, and it did what it is for |
| `works-with-caveats` | it runs, and the caveats list says what is wrong, in the words the person will see |
| `broken` | it was run and it did not work; the run says where it stopped |
| `unknown` | nobody has run it, or the last run was on a different runtime version |

The four are the whole scale. There is no score out of ten and no "mostly
works", because a person deciding whether to download something needs to know
whether it runs, not how a number was formed.

## How an entry gets its evidence

A run is one program, one machine, one build of the runtime. It leaves three
things, and an entry cannot have a rating without them:

1. **The record** (`runs[]` in the entry): the date, the result, which checks
   were made, the exact command, the tester, and the machine: Zient commit,
   Wine version, the sha256 of the installed `zient-wine` package, session type
   (Wayland or X11), GPU and driver. That last set is what makes a result
   repeatable by someone else instead of a story about a laptop.
2. **The log** (`evidence/<entry>/<run id>/stdout.log`): the output of the run,
   at least a few hundred bytes of it. `WINEDEBUG=+relay` is not needed; what is
   needed is enough that a failure can be read.
3. **The screenshot** (`evidence/<entry>/<run id>/screenshot.png`): for a pass,
   the program on screen, at the moment it worked. No screenshot, no pass.

The checks a run can claim come from a fixed list in `schema/checks.json`:
install, launch, menu, input, audio, video, save, multiplayer, exit-clean,
thirty-minutes. A pass always includes `install` and `launch`; anything else the
run did not do is left out, and leaving it out is how a caveat is born.

## Why a rating goes stale

A result belongs to the runtime version that produced it. When `zient-wine`
moves from 11.0 to 12.0, every rating measured on 11.0 is no longer a statement
about what the system ships, so `check.py` requires those entries to say
`unknown` until someone runs them again. The alternative, carrying old ratings
forward because they were probably still true, is how a compatibility database
becomes a lie that costs a person an evening.

## How a run gets made

Today, by hand, on a machine running the image, and the workflow that builds the
package prints the package hash that the entry has to name. The next step is to
make the common case mechanical: a probe that installs a program in a
disposable prefix, runs the same checks, and writes the record and the
screenshot itself. When that exists, the rule stays the same: a run with no
screenshot is not a pass, and a rating with no run is not published.

## What is in here today

No entries. Nothing has been run on an image that carries `zient-wine` yet, and
this directory exists so that the first rating anyone sees has a run behind it.
