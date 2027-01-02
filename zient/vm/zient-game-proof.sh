#!/bin/sh
# Run at boot inside the installed system by zient-game-proof.service.
#
# It is scaffolding the harness put on a copy of the installed disk: it mounts the
# host's 9p share, runs the same guest script the live proof runs (told that its
# scaffolding is already installed), keeps the guest's own console output, and
# powers the machine off so the harness knows it is done. It changes nothing in
# the system it runs in.
#
# The first thing it writes goes to the disk, not to the share. Until now the
# first message on a failed mount was written to /mnt/guest-console.log - the
# share that had just failed to mount - so it went nowhere, and the first
# successful write was already inside the thing that was broken. And the shipped
# image runs zient-watch, which owns ttyS0 from about one second in, so the
# installed proof never sees its own boot messages on the console either. That
# leaves the disk log as the only reliable channel, and it has to be opened before
# anything that can fail.
disk_log=/var/log/installed-game-proof.log
: > "$disk_log" 2>/dev/null || true
echo "installed-game-proof: the unit started at $(date -u +%H:%M:%S) on $(uname -r)" >> "$disk_log" 2>/dev/null || true

mkdir -p /mnt
if ! mount -t 9p -o trans=virtio,version=9p2000.L zient /mnt; then
  echo "installed-game-proof: the share did not mount, so nothing was run" >> "$disk_log" 2>/dev/null || true
  sync
  systemctl poweroff --no-block
  exit 1
fi
echo "installed-game-proof: the share is mounted at /mnt" >> "$disk_log" 2>/dev/null || true

SCAFFOLDING_PREINSTALLED=yes sh /mnt/game-in-guest.sh > /mnt/guest-console.log 2>&1
rc=$?
echo "ZIENT-GUEST-EXIT=$rc" >> /mnt/guest-console.log
echo "installed-game-proof: the guest script returned $rc" >> /mnt/game.log
# The exit code goes on the disk as well, immediately before the poweroff. A
# poweroff is otherwise the only success signal this proof gives, and nothing
# distinguishes it from the harness stopping the machine at its timeout - which is
# what run 190's record shows.
echo "installed-game-proof: the guest script returned $rc at $(date -u +%H:%M:%S)" >> "$disk_log" 2>/dev/null || true
sync
systemctl poweroff --no-block
exit 0
