# When the system falls over

Three things, and the third is the important one:

## 1. A screen in the language the person understands

One sentence saying what happened, and a short code they can give to support. Not
a kernel text screen.

The code in this case is `ZIENT-BOOT-2`, and it means: the machine did not finish
starting twice and went back to an older copy. The sentence: "This machine did not
finish starting twice, so it went back to the way it was before the last change."
And after it: "Anything saved after that point is not here. Your files are still
on the disk and can be copied."

## 2. The log is kept, and is never sent without approval

The log is collected in `/var/lib/zient/bootguard/` and in the system journal.
Nothing is sent anywhere automatically. When sending exists, it will be a "send
the report" button that shows the code before it sends.

## 3. Boot repairs itself

`zient-bootguard` counts boot attempts:

- `start` runs early in every boot and increments the counter.
- `ok` runs when the desktop appears, and resets the counter.
- On the second attempt that does not reach the desktop, it calls
  `zient-rollback use --latest`, so the machine goes back to the last good copy,
  and writes `rolled-back.json`, which the session shows once.

Nobody has to hunt for safe mode.

## What was exercised here

`tests/test_bootguard.py` runs the script against a fake root and confirms:

| State | Result |
|---|---|
| One failed attempt | Counter 1, no rollback |
| Two failed attempts | Exactly one rollback, `use --latest` |
| The notice | Contains the code, a sentence containing "twice", and a sentence about the files on disk |
| A healthy boot | The counter goes back to zero |
| A third attempt after a rollback | Another rollback (the state changed, so it is a new attempt) |
| The rollback itself fails | The error shows, and the counter stays as it was |
| `status` | Prints the notice |
| `--dry-run` | Nothing is written |

## What needs a real machine, and will not be called confirmed before that

1. **That the counter really runs before anything can hang.** The unit is
   `Before=sysinit.target`, but a machine that hangs in the initramfs will never
   see it. The real fix is for the counter to live in the initramfs or in GRUB
   itself, and that work is not done.
2. **That the rollback returns to a copy that boots.** The script writes
   `zient_default` into grubenv; if the snapshot itself is broken, that is a
   rollback to a broken point.
3. **That the notice appears only once** in the session, which is handled in the
   backup interface.
4. **That there is no flash or resolution change** between the crash screen and
   the login screen, per the standard in `docs/boot-experience.md`.

The two units `zient-bootguard.service` and `zient-bootguard-ok.service` are in the
image and enabled from the postinst, but they have never run on a real systemd.
