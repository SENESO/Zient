#!/bin/sh
# What this image carries from Canonical's subscription service, and whether any
# of it reaches the user's screen. Usage: ubuntu-pro-facts.sh <image root>
#
# Why: run 179's apt-at-boot.txt names ua-timer.timer, from ubuntu-pro-client,
# with OnStartupSec=1min - a timer that fires a minute after every boot, runs the
# Pro client, and reaches apt. That makes it a candidate for the apt lock the
# game proof keeps losing, and a bigger question than the lock: a service nobody
# asked for, running on every Zient machine, in a product whose rule is that
# nothing on screen says Ubuntu.
#
# So this reads three things and decides nothing: is the package installed, is
# its timer enabled, and does anything it ships put words in front of a user - a
# motd line, an apt notice, a profile hook, a desktop entry. motd-news is read
# beside it for the same reason: it fetches news from Canonical at boot and puts
# it in the login message.
#
# It reads a mounted root filesystem, so it needs no privileges and no guest.
set -u

root=${1:-}
if [ -z "$root" ]; then
  echo "usage: ubuntu-pro-facts.sh <image root>"
  exit 2
fi
if [ ! -d "$root" ]; then
  echo "ubuntu-pro-facts: $root is not a directory, so nothing was read"
  exit 2
fi

echo "## image: $root"

echo "## the packages, as the image's own dpkg database has them"
if [ -f "$root/var/lib/dpkg/status" ]; then
  awk '/^Package: /{p=$2} /^Version: /{v=$2} /^Status: /{s=$0} /^$/{if (p ~ /ubuntu-pro|ubuntu-advantage|motd-news|base-files/) print "   " p " " v " [" s "]"; p=""; v=""; s=""}' \
    "$root/var/lib/dpkg/status" 2>/dev/null | sort -u | head -20
else
  echo "   (no /var/lib/dpkg/status)"
fi

echo
echo "## its units, and whether the image enables them"
for unit in ua-timer.timer ua-timer.service esm-cache.service ubuntu-advantage.service ua-reboot-cmds.service apt-news.service motd-news.service motd-news.timer; do
  found=""
  for dir in "$root/usr/lib/systemd/system" "$root/lib/systemd/system" "$root/etc/systemd/system"; do
    [ -f "$dir/$unit" ] && found="$found ${dir#$root}"
  done
  links=$(find "$root/etc/systemd/system" -maxdepth 2 -name "$unit" 2>/dev/null | sed "s#^$root##" | tr '\n' ' ')
  if [ -n "$found" ] || [ -n "$links" ]; then
    printf '   %s: in the image at%s, enabled at: %s\n' "$unit" "$found" "${links:-nothing}"
  else
    printf '   %s: not in this image\n' "$unit"
  fi
done
echo "   -- the timer's own schedule"
for t in ua-timer.timer motd-news.timer; do
  for dir in "$root/usr/lib/systemd/system" "$root/lib/systemd/system"; do
    [ -f "$dir/$t" ] || continue
    echo "   ${dir#$root}/$t:"
    grep -nE 'OnStartupSec|OnUnitActiveSec|OnCalendar|OnBootSec|Unit=' "$dir/$t" 2>/dev/null | sed 's/^/      /'
  done
done

echo
echo "## what reaches a user's screen: the login message"
if [ -d "$root/etc/update-motd.d" ]; then
  ls -1 "$root/etc/update-motd.d" 2>/dev/null | sed 's/^/   /'
  echo "   -- scripts in it that name pro, esm or ubuntu"
  grep -rlniE 'ubuntu|esm|pro ' "$root/etc/update-motd.d" 2>/dev/null | sed "s#^$root##" | sed 's/^/   /'
else
  echo "   (no /etc/update-motd.d)"
fi
echo "   -- /etc/motd and its parts, as shipped"
for f in "$root/etc/motd" "$root/etc/motd.tail" "$root/etc/default/motd-news" "$root/etc/default/motd"; do
  [ -e "$f" ] || continue
  echo "   ${f#$root}:"
  head -10 "$f" 2>/dev/null | sed 's/^/      /'
done

echo
echo "## what reaches a user's screen: apt's own notices"
for f in "$root"/etc/apt/apt.conf.d/*esm* "$root"/etc/apt/apt.conf.d/*pro* "$root"/etc/apt/apt.conf.d/*20apt*; do
  [ -f "$f" ] || continue
  echo "   ${f#$root}:"
  head -20 "$f" 2>/dev/null | sed 's/^/      /'
done
for hook in "$root/usr/lib/ubuntu-advantage/apt-esm-hook" "$root/usr/lib/ubuntu-advantage/apt-esm-json-hook"; do
  [ -f "$hook" ] || continue
  echo "   ${hook#$root}: strings it can print"
  grep -oE '"[^"]{12,}"' "$hook" 2>/dev/null | head -8 | sed 's/^/      /'
done

echo
echo "## what reaches a user's screen: shell hooks and desktop entries"
for f in "$root"/etc/profile.d/*; do
  [ -f "$f" ] || continue
  if grep -qiE 'ubuntu-advantage|ubuntu-pro|\bpro\b|\bua\b' "$f" 2>/dev/null; then
    echo "   ${f#$root}:"
    grep -niE 'ubuntu-advantage|ubuntu-pro|\bpro\b|\bua\b' "$f" 2>/dev/null | head -5 | sed 's/^/      /'
  fi
done
for d in "$root"/usr/share/applications/*.desktop; do
  [ -f "$d" ] || continue
  if grep -qiE 'ubuntu pro|ubuntu-advantage|esm' "$d" 2>/dev/null; then
    echo "   ${d#$root}:"
    grep -niE 'Name=|Exec=|Comment=' "$d" 2>/dev/null | head -5 | sed 's/^/      /'
  fi
done

echo
echo "## the client itself, and its state directory"
ls -l "$root/usr/bin/pro" "$root/usr/bin/ua" "$root/usr/libexec/ubuntu-advantage" 2>&1 | sed "s#^$root##" | sed 's/^/   /'
ls -1 "$root/var/lib/ubuntu-advantage" 2>&1 | head -10 | sed 's/^/   /'
echo "## done"
exit 0
