#!/bin/sh
# The kernel command line the medium itself boots with.
#
#   live-cmdline.sh <boot config file>
#
# The game proof used to boot the image with a command line it made up:
# "boot=casper", which is what config/pop-os/22.04.mk and 24.04.mk carry. The
# 26.04 tree boots with dracut's live module instead - root=live:CDLABEL=...,
# rd.live.image, rd.live.dir=casper - so the guest's initrd went looking for a
# root it could not find, dropped into the dracut emergency shell, and never
# reached a prompt. Run 163 is that run.
#
# So the line comes from the medium's own boot config, not from this script's
# memory of the base. Quiet and splash are dropped so the console carries the
# boot, the grub placeholder and the separator are dropped because they are not
# kernel parameters, and the serial console and debug shell are added.
set -eu
cfg=${1:?usage: live-cmdline.sh <boot config file>}

line=$(grep -m1 '^[[:space:]]*linux[[:space:]]' "$cfg" 2>/dev/null || true)
if [ -z "$line" ]
then
    echo "zient: no 'linux' line in $cfg, so there is no command line to take from the medium." >&2
    exit 1
fi
# Everything after the kernel image path.
params=$(printf '%s\n' "$line" | sed 's/^[[:space:]]*linux[[:space:]]*//' | cut -d' ' -f2-)

keep=""
for token in $params
do
    case $token in
        quiet|splash|noprompt|'---'|*'$'*) continue ;;
    esac
    # grub writes the volume label with its own escapes in it, because
    # CDLABEL=$(subst .,\.,...) in config/pop-os/26.04.mk. grub's parser eats
    # the backslash on its way to the kernel, so a script reading the file
    # directly has to eat it too, or the label it looks for is not the label on
    # the medium.
    token=$(printf '%s' "$token" | sed 's/\\\././g; s/\\\\/\\/g')
    keep="$keep $token"
done
# The serial console is shared, and only the debug shell may write to it. Run 166
# found debug-shell and serial-getty both starting on ttyS0 while zient-watch,
# zient-facts and zient-probe wrote to it continuously - 1870 lines, most of them
# zient-watch's seat report - so the commands we sent went to whichever process
# happened to be reading and the guest script's own output was buried. The proof
# needs one reader on that port.
masks="systemd.mask=serial-getty@ttyS0.service"
# The image's own package machinery runs at boot and holds the apt lock. Run 174's
# scaffolding install waited behind "It is held by process 1440 (apt-get)" and the
# console timed out before the guest script could go on. The proof installs its
# own scaffolding; nothing else should be touching apt on this boot.
masks="$masks systemd.mask=apt-daily.service systemd.mask=apt-daily.timer"
masks="$masks systemd.mask=apt-daily-upgrade.service systemd.mask=apt-daily-upgrade.timer"
masks="$masks systemd.mask=unattended-upgrades.service systemd.mask=packagekit.service"
# Canonical's subscription client runs at boot too. Run 179's apt-at-boot.txt found
# ua-timer.timer from ubuntu-pro-client with OnStartupSec=1min - a minute after
# every boot - and it reaches apt through esm-cache. Whether Zient should carry
# that at all is a product question, read separately from the image; while this
# proof runs, nothing but its own scaffolding touches apt on this boot.
masks="$masks systemd.mask=ua-timer.timer systemd.mask=ua-timer.service"
masks="$masks systemd.mask=esm-cache.service systemd.mask=apt-news.service"
masks="$masks systemd.mask=motd-news.timer systemd.mask=motd-news.service"
if [ -n "${EXTRA_MASKS:-}" ]; then
    # The caller reads the unit names off the image itself. Run 168 masked
    # zient-probe.service and the probe still ran, because the image starts it
    # from zient-probe-late.timer - a name nobody had looked up.
    masks="$masks ${EXTRA_MASKS# }"
else
    masks="$masks systemd.mask=zient-watch.service systemd.mask=zient-facts.service"
    masks="$masks systemd.mask=zient-probe.service"
fi
printf '%s\n' "console=ttyS0,115200 systemd.unit=multi-user.target systemd.debug_shell=ttyS0 $masks$keep"
