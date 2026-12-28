# Windows programs on Zient

Zient runs Windows programs and games. The person who installs Zient does not
open a terminal, does not create a prefix, does not answer a compatibility
question, and does not go looking for a driver. They open the file.

This directory is the part of the system that keeps that promise.

## What we own, and what we do not

- **Wine is ours.** It is LGPL 2.1, so we take the source, build it, patch it
  and ship our own package. `wine/` is that build.
- **Proton is ours for games**, driven by umu so it works outside Steam as well
  as inside it. Not built yet.
- **Easy Anti-Cheat is not a program we can write.** It is an agreement between
  a game and the server it talks to, and nothing on the machine can join that
  agreement. What we can do is meet its technical requirements: signed kernel,
  Secure Boot, TPM. The rest of the system already does.
- **Vanguard and Ricochet cannot run on Linux** and refuse virtual machines.
  The only honest route is real Windows on the same machine, which is an
  installer job rather than a Wine job.

## The promise, in one sentence

Open the file and it runs. Everything in here is measured against that, and no
screen or claim is allowed to exist without a run behind it.

## What is in here now

- `wine/` is our Wine package: one pinned upstream release, a short patch queue,
  a build script, a packaging script and a smoke test. The workflow
  `.github/workflows/wine-package.yml` builds the package and proves it runs.
- `compat/` is the compatibility database: one JSON file per program, the rules
  for what counts as proof, and a checker that refuses a rating with no run
  behind it.

- `launcher/` is the double-click handler: `zient-wine-run`, the MIME types it
  claims, and the tests that pin its decisions down. It ships in the same
  package as the runtime, because neither is useful alone.

Not built yet, in this order: Proton through umu for games, the Windows runtimes
Wine asks for (mono and gecko) inside the image, and the store page that shows a
program's rating before the download.
