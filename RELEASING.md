# Releasing a medium

Two obligations meet on every build: it ships their GPL work modified, and it
ships ours. This file is the checklist, written down here so it is read before a
medium is handed to anyone rather than discovered afterwards.

## The fork's source travels with the binary

`zient/greeter-fork/` is cosmic-greeter, modified, and the medium ships it as
`/usr/bin/cosmic-greeter`. Under GPL-3.0 section 6(d), everyone who receives that
medium must also be offered the corresponding source for that exact binary, from
the same place and at no extra charge. This repository is public (checked
2026-12-24: `SENESO/Zient`, private `false`), so the offer is a link, not a
separate archive.

Before a medium leaves the machine:

- [ ] The medium's own documentation names the commit the medium was built from
      and links the source tree **at that commit**, not at `main` and not at
      `build`. Shape: `https://github.com/SENESO/Zient/tree/<sha>`.
- [ ] That link is opened once, signed out, and shows the tree. A link that wants
      a login is not an offer. (Checked 2026-12-24 for
      `2cfc0f8ec62ecacaeaea9ab9b9dd309e1b42b8c4`: the page resolves
      anonymously and lists the tree.)
- [ ] The same holds for the second fork, `zient/settings-fork/` (cosmic-settings,
      shipped as `/usr/bin/cosmic-settings`), whose `UPSTREAM` records
      `pop-os/cosmic-settings` at `455d8b6`. It is in the tree and not on any
      medium yet: it has to be built and packaged first, so this line becomes
      live the moment that deb lands in the ISO.
- [ ] The same documentation says where the fork came from: `pop-os/cosmic-greeter`
      at `55719f95d277c1b2b00aee866dd4aa7ef2fb193e`, which is what
      `zient/greeter-fork/UPSTREAM` records. With the link above that is the
      corresponding source: our diff plus the upstream it sits on.
- [ ] The commit in the link is the commit the shipped binary was built from. If
      the two differ, the build fails instead of publishing.

## In place, and not in place

In place:

- the fork records its upstream commit in `zient/greeter-fork/UPSTREAM`, and
  `README.zient.md` beside it lists the change as numbered items;
- `THIRD-PARTY.md` names the fork, its licence, its source URL and the commit;
- the fork's licence text and its SPDX headers are upstream's, untouched;
- the repository is public, so a commit link is readable by anyone.

Not in place yet, and required before a medium is handed out:

- nothing on the medium itself names the commit or links the source. There is no
  `/usr/share/doc/zient/RELEASE.txt` yet, and no page or note on the medium
  carries it;
- nothing checks that the commit on the medium is the commit the binary came
  from.

## The check to build, when it is built

One file, written by the identity hook at build time, asserted by the publish
step:

1. `zient/identity.sh` writes `/usr/share/doc/zient/RELEASE.txt` in the chroot,
   carrying the commit it is building (`git -C "$HERE" rev-parse HEAD`), the tree
   URL at that commit, and the fork's upstream line from `UPSTREAM`.
2. The publish step reads that file out of the built medium and fails the run when
   its commit is not the commit the run built, so a medium whose link and binary
   disagree is never published.

Neither step exists yet. This is written down first so that the next medium is
not handed out on the assumption that someone remembered.
