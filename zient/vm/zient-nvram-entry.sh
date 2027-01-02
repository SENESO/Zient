#!/usr/bin/env bash
# Run at boot inside a copy of the installed system by zient-nvram-entry.service.
#
# The Secure Boot proof has only ever exercised the removable-media fallback
# path, because the firmware variable store it boots from is Microsoft's own file
# with no entry of ours in it - so the firmware falls through to
# EFI/BOOT/BOOTX64.EFI. A machine the installer has just installed onto takes a
# different path: an NVRAM entry naming our shim, which is what distinst writes.
#
# This writes that entry, from inside the installed system, so that the next boot
# can take the path a user's machine takes. It runs on a copy of the disk, and
# the entry it writes lives in the firmware's variable store rather than on the
# disk: the pristine disk is what the second boot uses.
mkdir -p /mnt
if ! mount -t 9p -o trans=virtio,version=9p2000.L zient /mnt; then
  echo "zient-nvram-entry: the share did not mount, so no entry was written" > /tmp/nvram.log 2>&1
  sync
  systemctl poweroff --no-block
  exit 1
fi
{
  echo "== efibootmgr on this installed system"
  command -v efibootmgr || echo "efibootmgr: not on this system, so the installer's own entry cannot be written here"
  echo "== the entries this firmware carries before anything is written"
  efibootmgr -v 2>&1 | head -20
  echo "== the disk, and the partition the ESP is on"
  ls -l /dev/vda /dev/vda1 2>&1
  echo "== the entry the installer writes: \\EFI\\pop\\shimx64.efi on the ESP"
  efibootmgr -c -d /dev/vda -p 1 -L "Zient" -l '\EFI\pop\shimx64.efi' 2>&1
  echo "   efibootmgr returned $?"
  echo "== the entries after"
  efibootmgr -v 2>&1 | head -20
  echo "ZIENT-NVRAM-DONE"
} >> /mnt/nvram.log 2>&1
sync
systemctl poweroff --no-block
exit 0
