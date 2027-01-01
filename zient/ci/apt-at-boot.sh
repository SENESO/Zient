#!/bin/sh
# What in this image starts apt or dpkg by itself, read out of the image's own
# files. Usage: apt-at-boot.sh <image root>
#
# Runs 174 and 176 both lost the apt lock to an apt-get already running inside
# the image at boot - "It is held by process 1440 (apt-get)", then pid 1666. The
# game proof masks apt-daily, apt-daily-upgrade, unattended-upgrades and
# packagekit on its command line and the lock was still taken, so the answer is
# not one of the names we assumed.
#
# A unit that runs apt does not have to name it: boot-apt.service can start a
# script that calls apt, and run 176's lock was taken by something no unit file
# we had read mentions. So each unit is read twice - its own lines, and then the
# program its ExecStart= names, grepped for apt - and the package that owns the
# unit is named beside it. The apt hooks and the cron entries are read too.
#
# It names nothing it did not read, and it decides nothing: whether a line here
# is ours to mask or a defect a real user would meet is read off the output.
# It reads a mounted root filesystem, so it needs no privileges and no guest.
set -u

root=${1:-}
if [ -z "$root" ]; then
  echo "usage: apt-at-boot.sh <image root>"
  exit 2
fi
if [ ! -d "$root" ]; then
  echo "apt-at-boot: $root is not a directory, so nothing was read"
  exit 2
fi

# A unit's own lines. The program it starts is grepped separately, below.
pattern='apt-get|/usr/bin/apt|/usr/bin/dpkg|apt install|apt update|apt upgrade|apt full-upgrade|unattended-upgrade'
# What a program has to say to count as calling apt.
calls='apt-get|apt install|apt update|apt upgrade|apt full-upgrade|dpkg '

echo "## image: $root"
echo "## what this image says it is"
head -3 "$root/etc/os-release" 2>/dev/null || echo "(no /etc/os-release)"

echo "## the apt-side packages this image has installed"
if [ -f "$root/var/lib/dpkg/status" ]; then
  awk '/^Package: /{p=$2} /^Status: install ok installed/{print p}' "$root/var/lib/dpkg/status" 2>/dev/null \
    | grep -E '^(apt|apt-utils|unattended-upgrades|packagekit|update-notifier|ubuntu-advantage-tools|ubuntu-pro-client|snapd|cron|anacron)$' \
    | sort | sed 's/^/   /'
else
  echo "   (no /var/lib/dpkg/status)"
fi

units=$(find "$root/usr/lib/systemd/system" "$root/lib/systemd/system" "$root/etc/systemd/system" \
  -maxdepth 2 -type f \( -name '*.service' -o -name '*.timer' -o -name '*.path' -o -name '*.socket' \) \
  2>/dev/null | sort)

# scan_unit prints the evidence and sets unit_calls_apt to yes or no. It is a
# global rather than an exit status so that a unit whose program is missing from
# the image - which is evidence, not a hit - can still be told apart from one
# that calls apt.
unit_calls_apt=no
scan_unit() {
  u=$1
  unit_calls_apt=no
  direct=$(grep -nE "$pattern" "$u" 2>/dev/null | head -8)
  if [ -n "$direct" ]; then
    printf 'its own lines:\n%s\n' "$(printf '%s\n' "$direct" | sed 's/^/   /')"
    unit_calls_apt=yes
  fi
  for prog in $(grep -hoE '^Exec[A-Za-z]*=(-)?[^ ]+' "$u" 2>/dev/null | sed 's/^[^=]*=//; s/^-//'); do
    case $prog in
      /*) ;;
      *) continue ;;
    esac
    if [ ! -f "$root$prog" ]; then
      printf 'starts %s, which is not in this image\n' "$prog"
      continue
    fi
    hits=$(grep -nE "$calls" "$root$prog" 2>/dev/null | head -3)
    if [ -n "$hits" ]; then
      printf 'starts %s, which calls apt:\n%s\n' "$prog" "$(printf '%s\n' "$hits" | sed 's/^/   /')"
      unit_calls_apt=yes
    fi
  done
}

echo
echo "## units that run apt, by their own lines or by the program they start"
evidence=$(mktemp)
hit_units=""
for u in $units; do
  scan_unit "$u" > "$evidence" 2>/dev/null
  if [ "$unit_calls_apt" = yes ]; then
    hit_units="$hit_units $u"
    echo "-- ${u#$root/}"
    sed 's/^/   /' "$evidence"
  fi
done
if [ -z "$hit_units" ]; then
  echo "(none: no unit in this image runs apt, by its own lines or by its program)"
fi

if [ -n "$hit_units" ]; then
  echo
  echo "## the package that owns each of those units, and whether the image enables it"
  for u in $hit_units; do
    rel=${u#$root}
    owner=$(grep -l -F -x "$rel" "$root"/var/lib/dpkg/info/*.list 2>/dev/null | head -1)
    if [ -n "$owner" ]; then
      owner=$(basename "$owner" .list)
    else
      owner="no package lists it"
    fi
    name=$(basename "$u")
    links=$(find "$root/etc/systemd/system" -maxdepth 2 -name "$name" 2>/dev/null | sed "s#^$root##" | tr '\n' ' ')
    printf '   %s <- %s, enabled at: %s\n' "$name" "$owner" "${links:-nothing}"
  done
fi

echo
echo "## timers with an OnBootSec, an OnStartupSec or an OnUnitActiveSec"
found_timer=no
for u in $units; do
  case $u in
    *.timer) ;;
    *) continue ;;
  esac
  grep -qE 'OnBootSec|OnStartupSec|OnUnitActiveSec|OnCalendar' "$u" 2>/dev/null || continue
  found_timer=yes
  echo "-- ${u#$root/}"
  grep -nE 'OnBootSec|OnStartupSec|OnUnitActiveSec|OnCalendar|^Unit=' "$u" 2>/dev/null | head -6 | sed 's/^/   /'
done
[ "$found_timer" = yes ] || echo "(no timer in this image sets any of those)"

echo
echo "## apt's own hooks"
if [ -d "$root/etc/apt/apt.conf.d" ]; then
  hits=$(grep -rnE 'Pre-Invoke|Post-Invoke|DPkg::|APT::Update' "$root/etc/apt/apt.conf.d" 2>/dev/null | sed "s#^$root##" | head -20)
  if [ -n "$hits" ]; then
    printf '%s\n' "$hits" | sed 's/^/   /'
  else
    echo "   (no file in /etc/apt/apt.conf.d sets a hook)"
  fi
else
  echo "   (no /etc/apt/apt.conf.d)"
fi

echo
echo "## cron entries that run apt"
found_cron=no
for d in "$root/etc/cron.d" "$root/etc/cron.hourly" "$root/etc/cron.daily" "$root/etc/crontab"; do
  [ -e "$d" ] || continue
  hits=$(grep -rlE 'apt-get|apt install|apt update' "$d" 2>/dev/null | sed "s#^$root##" | head -10)
  if [ -n "$hits" ]; then
    found_cron=yes
    printf '%s\n' "$hits" | sed 's/^/   /'
  fi
done
[ "$found_cron" = yes ] || echo "   (nothing in cron runs apt)"

echo
echo "## zient's own units, so the mask list can be read against what is there"
if [ -d "$root/usr/lib/systemd/system" ]; then
  ls "$root/usr/lib/systemd/system" 2>/dev/null | grep -E '^zient-' | sed 's/^/   /'
fi
echo "## done"
rm -f "$evidence"
exit 0
