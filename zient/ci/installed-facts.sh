#!/bin/sh
# What the installed disk says about itself, and the three ways it differs from
# the guest the game proof runs in. Usage: installed-facts.sh <mounted installed root>
#
# The question this file exists to answer: is a green frame from the live guest
# about the product, or about the harness? The guest boots the ISO's squashfs
# with a writable overlay on the ISO's kernel and reaches the network through
# QEMU's user-mode NAT. The installed system does neither. And AppArmor decides
# whether umu's bwrap runs under the confinement it will run under on a real
# install, so its state has to be read on this disk rather than assumed from the
# live medium.
#
# The disk writes its own runtime facts at boot through zient-vm-facts.service,
# which this job puts there before the boot: this job has no console session
# inside the installed system to type commands into. That unit is declared in the
# record, writes one file and changes nothing else.
#
# It decides nothing about the product. It prints what it read, and where the
# value could not be read it says so in the same words.
set -u

root=${1:-}
if [ -z "$root" ]; then
  echo "usage: installed-facts.sh <mounted installed root>"
  exit 2
fi
if [ ! -d "$root" ]; then
  echo "installed-facts: $root is not a directory, so nothing was read"
  exit 2
fi

echo "## what this disk is"
head -3 "$root/etc/os-release" 2>/dev/null || echo "(no /etc/os-release)"
ls -1 "$root"/boot/vmlinuz-* 2>/dev/null | sed "s#^$root##" | sed 's/^/   kernel: /' || echo "   (no kernel in /boot)"
echo "   the root filesystem: $root"

echo
echo "## the runtime facts this disk wrote at its own boot"
facts="$root/var/log/zient-vm-facts.txt"
if [ -f "$facts" ]; then
  sed 's/^/   /' "$facts"
else
  echo "   no facts file at /var/log/zient-vm-facts.txt"
  if [ -e "$root/etc/systemd/system/zient-vm-facts.service" ]; then
    echo "   the unit is on the disk; its enable link is:"
    ls -l "$root/etc/systemd/system/multi-user.target.wants/zient-vm-facts.service" 2>&1 | sed "s#^$root##" | sed 's/^/   /'
  else
    echo "   and the unit is not on the disk either, so it never ran: the boot wrote nothing down"
  fi
fi

echo
echo "## AppArmor, from the disk's own files"
if [ -d "$root/etc/apparmor.d" ]; then
  echo "   profiles in /etc/apparmor.d: $(ls "$root/etc/apparmor.d" 2>/dev/null | wc -l)"
  ls -1 "$root/etc/apparmor.d" 2>/dev/null | head -20 | sed 's/^/   /'
  echo "   disabled: $(ls "$root/etc/apparmor.d/disable" 2>/dev/null | tr '\n' ' ')"
  ls -l "$root/etc/apparmor.d/bwrap-userns-restrict" 2>&1 | sed "s#^$root##" | sed 's/^/   /'
else
  echo "   (no /etc/apparmor.d on this disk)"
fi
echo "   the unit, and whether the disk enables it:"
ls -l "$root/usr/lib/systemd/system/apparmor.service" 2>&1 | sed "s#^$root##" | sed 's/^/   /'
ls -l "$root/etc/systemd/system/multi-user.target.wants/apparmor.service" "$root/etc/systemd/system/sysinit.target.wants/apparmor.service" 2>&1 | sed "s#^$root##" | sed 's/^/   /'
echo "   the packages:"
if [ -f "$root/var/lib/dpkg/status" ]; then
  awk '/^Package: /{p=$2} /^Version: /{v=$2} /^Status: install ok installed/{print "   " p " " v}' "$root/var/lib/dpkg/status" 2>/dev/null \
    | grep -E ' (apparmor|apparmor-profiles|libapparmor1|python3-apparmor) ' | head -10
else
  echo "   (no /var/lib/dpkg/status)"
fi

echo
echo "## the boot menu's own settings, and whether another operating system can appear in it"
# Dual-boot is a thing the user asked for, so whether os-prober runs on THIS disk
# is a product fact and not a detail: grub 2.12 leaves it off unless the image
# turns it on, and with it off a user's Windows never appears in our menu.
if [ -f "$root/etc/default/grub" ]; then
  sed 's/^/   /' "$root/etc/default/grub"
else
  echo "   (no /etc/default/grub on this disk)"
fi
if [ -x "$root/usr/bin/os-prober" ] || [ -x "$root/usr/lib/os-probes/50mounted-tests" ]; then
  echo "   os-prober: present in the image"
else
  echo "   os-prober: not in the image, so no other operating system can be found for the menu"
fi
if [ -f "$root/var/lib/dpkg/status" ]; then
  awk '/^Package: /{p=$2} /^Version: /{v=$2} /^Status: install ok installed/{print "   " p " " v}' "$root/var/lib/dpkg/status" 2>/dev/null \
    | grep -E ' (os-prober|grub-common|grub-efi-amd64|grub-efi-amd64-signed|shim-signed) ' | head -10
fi

echo
echo "## the kernel this disk boots, and its AppArmor settings"
for config in "$root"/boot/config-*; do
  [ -f "$config" ] || continue
  echo "-- ${config#$root}"
  grep -E 'CONFIG_SECURITY_APPARMOR|CONFIG_LSM=|CONFIG_SECURITY_APPARMOR_RESTRICT_USERNS' "$config" 2>/dev/null | sed 's/^/   /'
done
echo "   sysctl settings on the disk that name apparmor:"
grep -rn 'apparmor' "$root/etc/sysctl.conf" "$root/etc/sysctl.d" 2>/dev/null | sed "s#^$root##" | head -10 || true

echo
echo "## the installed system's own journal, when it keeps one"
if [ -d "$root/var/log/journal" ]; then
  journalctl -D "$root/var/log/journal" --list-boots --no-pager 2>&1 | tail -5 | sed 's/^/   /'
  echo "   -- apparmor.service, all boots in that journal"
  journalctl -D "$root/var/log/journal" -u apparmor.service --no-pager -n 40 2>&1 | sed 's/^/   /'
else
  echo "   this disk keeps no persistent journal (/var/log/journal is absent), so the boot's own record is not on the disk"
fi

echo
echo "## how this disk differs from the guest the game proof runs in"
echo "   1. the guest boots the ISO's squashfs with a writable overlay on the ISO's own kernel;"
echo "      this disk boots its own root filesystem and its own kernel, which is the one listed above."
echo "      A green frame in the guest is about the ISO's kernel and a throwaway overlay, not about this disk."
echo "   2. the guest reaches the network through QEMU user-mode NAT; an installed system uses the DHCP"
echo "      path its own network stack brings up, so a green network check in the guest says nothing"
echo "      about DHCP on an installed system."
apparmor_state=""
if [ -f "$facts" ]; then
  active=$(grep -m1 '^is-active:' "$facts" 2>/dev/null | cut -d: -f2- | tr -d ' ')
  profiles=$(awk '/^== profiles the kernel has loaded/{getline; print; exit}' "$facts" 2>/dev/null | tr -d ' ')
  apparmor_state="apparmor.service is-active=${active:-unread}, profiles loaded=${profiles:-unread}"
elif [ -d "$root/var/log/journal" ]; then
  apparmor_state="the disk keeps a journal and its apparmor lines are printed above; it wrote no facts file at boot"
else
  apparmor_state="not observable from this disk: it wrote no facts file at boot and keeps no persistent journal"
fi
echo "   3. AppArmor: $apparmor_state"
echo "## done"
exit 0
