#!/bin/sh
# Run at boot inside the installed system by zient-game-proof.service.
#
# It is scaffolding the harness put on a copy of the installed disk: it mounts the
# host's 9p share, runs the same guest script the live proof runs (told that its
# scaffolding is already installed), keeps the guest's own console output, and
# powers the machine off so the harness knows it is done. It changes nothing in
# the system it runs in.
mkdir -p /mnt
if ! mount -t 9p -o trans=virtio,version=9p2000.L zient /mnt; then
  echo "installed-game-proof: the share did not mount, so nothing was run" >> /mnt/guest-console.log 2>/dev/null || true
  sync
  systemctl poweroff --no-block
  exit 1
fi
SCAFFOLDING_PREINSTALLED=yes sh /mnt/game-in-guest.sh > /mnt/guest-console.log 2>&1
rc=$?
echo "ZIENT-GUEST-EXIT=$rc" >> /mnt/guest-console.log
echo "installed-game-proof: the guest script returned $rc" >> /mnt/game.log
sync
systemctl poweroff --no-block
exit 0
