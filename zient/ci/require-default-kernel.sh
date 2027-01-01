#!/bin/sh
# What the disk will boot by default, and whether the fallback is still reachable.
#
#   require-default-kernel.sh <mounted root> [booted version]
#
# The design keeps two Canonical-signed kernels on the disk on purpose: the HWE
# kernel we agreed, and the older one a machine can still land on if the newer
# one will not boot. Neither is a leftover. A fallback nobody can reach is not a
# fallback, and a default that quietly points at the older kernel would undo the
# swap without failing anything - so both are named in the record and both are
# checked here.
set -u
root=${1:?usage: require-default-kernel.sh <mounted root> [booted version]}
booted=${2:-}

grub=$root/boot/grub/grub.cfg
if [ ! -f "$grub" ]; then
    echo "zient: no $grub on this disk, so the default entry cannot be read"
    exit 1
fi

newest=$(ls -1 "$root/usr/lib/modules" 2>/dev/null | sort -V | tail -1)
oldest=$(ls -1 "$root/usr/lib/modules" 2>/dev/null | sort -V | head -1)
if [ -z "$newest" ]; then
    echo "zient: no module trees under /usr/lib/modules on this disk"
    exit 1
fi

default_raw=$(sed -n 's/^[[:space:]]*set[[:space:]][[:space:]]*default=//p' "$grub" | sed -n '1p' | tr -d '"' | sed 's/[[:space:]]*$//')
echo "   grub default: ${default_raw:-unset}"

entries=$(awk '
  /^[[:space:]]*menuentry[[:space:]]/ {
    idx++
    title = $0
    sub(/^[[:space:]]*menuentry[[:space:]]*/, "", title)
    next
  }
  /^[[:space:]]*linux[[:space:]]/ && idx > 0 && !seen[idx] {
    line = $0
    sub(/^[[:space:]]*linux[[:space:]]*/, "", line)
    printf "%d\t%s\t%s\n", idx - 1, title, line
    seen[idx] = 1
  }
' "$grub")
if [ -z "$entries" ]; then
    echo "zient: no menuentry with a linux line in $grub"
    exit 1
fi
printf '%s\n' "$entries" | while IFS='	' read -r idx title line; do
    echo "   entry $idx: $(printf '%s' "$title" | cut -c1-60) -> $(printf '%s' "$line" | cut -d' ' -f1)"
done

chosen=""
case $default_raw in
    ''|saved) chosen=$newest ;;
    *[!0-9]*) chosen=$(printf '%s\n' "$entries" | awk -F'	' -v t="$default_raw" 'index($2, t) { print $3; exit }') ;;
    *)        chosen=$(printf '%s\n' "$entries" | awk -F'	' -v i="$default_raw" '$1 == i { print $3; exit }') ;;
esac
chosen_ver=$(printf '%s' "$chosen" | sed 's|.*vmlinuz-||; s|[[:space:]].*||')
if [ -z "$chosen_ver" ]; then
    echo "zient: the default entry could not be resolved to a kernel (default=${default_raw:-unset})"
    exit 1
fi
echo "   the default entry boots $chosen_ver; the newest installed is $newest"

bad=0
if [ "$chosen_ver" != "$newest" ]; then
    echo "zient: GRUB's default entry boots $chosen_ver, and the newest kernel on this disk is $newest."
    echo "zient: the swap would be undone at the boot loader without anything failing. Fix the default."
    bad=1
fi
if [ -n "$booted" ] && [ "$booted" != "$newest" ]; then
    echo "zient: this disk booted $booted, and the newest kernel on it is $newest."
    bad=1
fi
if [ "$oldest" = "$newest" ]; then
    echo "zient: this disk carries one kernel ($newest) and no fallback. The older Canonical-signed"
    echo "zient: kernel is the one a machine lands on when the newer one will not boot; keep it."
    bad=1
else
    echo "   the fallback kernel $oldest is installed and is not the default"
fi
[ "$bad" -eq 0 ] || exit 1
echo "   the default is the agreed kernel and the fallback is reachable"
exit 0
