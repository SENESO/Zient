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

# The default, and the trap in reading it. A generated grub.cfg sets the default
# twice: first inside `if [ "${next_entry}" ]` to a variable reference, then to
# the real value. Run 179's record printed "grub default: ${next_entry}" and then
# failed the check, because the reader took the first assignment - a shell
# variable, not an entry - and no entry is called that. So a value that is a
# variable reference is not the default, and the first literal one is.
default_raw=$(sed -n 's/^[[:space:]]*set[[:space:]][[:space:]]*default=//p' "$grub" \
    | tr -d '"' | sed 's/[[:space:]]*$//' | grep -v '^\$' | sed -n '1p')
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
# An entry that boots a kernel this disk does not carry is an offer to boot
# something the user does not have. Run 179's installed disk came out with
# "Ubuntu 24.04.5 LTS (on /dev/nvme0n1p1)" in its menu, because os-prober ran
# inside a chroot with the runner's own /dev bound and found the runner's disk.
# That is a defect in what we hand over, and one of its entries says Ubuntu on
# screen, so it is named here and it fails.
foreign=""
printf '%s\n' "$entries" | while IFS='	' read -r idx title line; do
    kernel=$(printf '%s' "$line" | cut -d' ' -f1)
    case $kernel in
        /*) ;;
        *) continue ;;
    esac
    # A kernel is on this disk if its image or its module tree is: a disk that
    # carries one and not the other is a different fault, and this check is about
    # the menu offering something that is not here at all.
    version=$(printf '%s' "$kernel" | sed 's|.*vmlinuz-||')
    if [ ! -e "$root$kernel" ] && [ ! -d "$root/usr/lib/modules/$version" ]; then
        printf 'zient: entry %s boots %s, which is not on this disk: %s\n' "$idx" "$kernel" "$(printf '%s' "$title" | cut -c1-50)"
        printf 'foreign\n'
    fi
done > /tmp/zient-foreign-entries.$$
foreign=$(grep -c '^foreign$' /tmp/zient-foreign-entries.$$ 2>/dev/null || echo 0)
grep -v '^foreign$' /tmp/zient-foreign-entries.$$ 2>/dev/null || true
rm -f /tmp/zient-foreign-entries.$$
if [ "${foreign:-0}" -gt 0 ]; then
    echo "zient: $foreign menu entries boot a kernel that is not on this disk, so this menu offers something the user does not have"
    exit 1
fi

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
