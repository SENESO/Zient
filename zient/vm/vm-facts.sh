#!/bin/sh
# Run inside the installed system at boot, once, by zient-vm-facts.service.
#
# The installed-boot job has no console session inside the installed system, and
# a disk may keep no persistent journal, so the four facts that decide whether a
# green guest frame is about the product cannot otherwise be read: AppArmor's
# state, the kernel's AppArmor switch, whether any profile loaded, and the sysctl
# that decides whether an unprivileged bwrap is confined at all.
#
# It appends to one file and changes nothing else. It is harness scaffolding on
# the system under test, and the record says so.
out=/var/log/zient-vm-facts.txt
{
  echo "== boot at $(date -u +%FT%TZ)"
  echo "== this system"
  uname -r
  head -2 /etc/os-release 2>/dev/null
  echo "== apparmor.service"
  printf 'is-active: '; systemctl is-active apparmor.service 2>&1
  printf 'is-enabled: '; systemctl is-enabled apparmor.service 2>&1
  systemctl status apparmor.service --no-pager -l -n 0 2>&1 | head -20
  echo "== the kernel's own AppArmor switch"
  cat /sys/module/apparmor/parameters/enabled 2>&1
  echo "== aa-status --enabled"
  aa-status --enabled 2>&1
  echo "aa-status --enabled returned $?"
  echo "== profiles the kernel has loaded"
  wc -l < /sys/kernel/security/apparmor/profiles 2>&1
  echo "== whether an unprivileged bwrap is confined"
  sysctl kernel.apparmor_restrict_unprivileged_userns 2>&1
  echo "== the unit's own journal from this boot"
  journalctl -u apparmor.service -b --no-pager -n 30 2>&1 | tail -30
  echo "== done"
} >> "$out" 2>&1
# Sync before the machine stops, and stop it: this boot exists to write this file
# down, and a machine killed mid-flight can leave the page cache on the floor.
# A clean poweroff means the file is on the disk when the harness reads it back.
sync
systemctl poweroff --no-block > /dev/null 2>&1 || sync
exit 0
