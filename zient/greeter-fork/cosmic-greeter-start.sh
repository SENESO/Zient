#!/bin/sh
# Zient: the greeter's session, started by greetd.
#
# Two things here are ours, and both come from run 119.
#
# plymouth first. Run 119's watcher printed "plymouth when greetd starts:
# inactive active" - plymouth-start.service was still up when greetd started the
# greeter - and the journal on the same disk shows what that costs:
# "cosmic-comp: Unable to become drm master, assuming unprivileged mode". A
# compositor that cannot become DRM master draws nothing on the screen. Quitting
# plymouth here is what removed that line when it was tried by hand; it is in the
# shipped script now instead of in a hand-made patch on a CI disk.
plymouth --quit > /dev/null 2>&1 || true
rm -rf /run/cosmic-greeter/cosmic/com.system76.CosmicSettingsDaemon/v1/* > /dev/null 2>&1

# Not `exec`: the compositor runs as a child so that this script survives it and
# can hand the card over when the greeter is done.
cosmic-comp cosmic-greeter > /dev/null 2>&1

# Hand the card over at login. Run 119: the greeter's compositor went away at
# 15:14:20 and the session's own cosmic-comp started at 15:14:21 and logged
# "Unable to become drm master" - one second after the greeter was gone, with the
# card not yet free. This session now waits, briefly and at most five seconds,
# until nothing holds /dev/dri/card0 before it ends, so the session that follows
# finds the device free. Best effort: as the greeter user fuser cannot see
# another user's open files, and with no fuser at all the wait is skipped.
if command -v fuser > /dev/null 2>&1; then
  i=0
  while [ "$i" -lt 25 ] && fuser /dev/dri/card0 > /dev/null 2>&1; do
    i=$((i + 1))
    sleep 0.2 2>/dev/null || sleep 1
  done
fi
exit 0
