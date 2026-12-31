#!/bin/sh
# The same facts, from whichever system runs it.
#
# Our greeter draws its login screen on the live medium and not on the
# installed disk: same binary, same compositor, same script, same emulator.
# The difference between the two is the bug, so this prints a fixed list of
# facts to the serial port on both, in the same order, so a plain diff reads.
#
# Nothing here changes anything. It only reports.

O=/dev/ttyS0
[ -w "$O" ] || O=/dev/console
say() { echo "FACTS: $@" > "$O"; }

say "=== begin ==="
say "--- kernel cmdline ---"
cat /proc/cmdline > "$O" 2>&1
say "--- loaded modules: drm, vt, fb ---"
grep -E '^(drm|vt|fb|virtio_gpu|simpledrm|efifb|vesafb)' /proc/modules > "$O" 2>&1
say "--- dri nodes ---"
ls -l /dev/dri > "$O" 2>&1
say "--- who holds card0 ---"
fuser -v /dev/dri/card0 > "$O" 2>&1
say "--- driver bound to card0 ---"
readlink -f /sys/class/drm/card0/device/driver > "$O" 2>&1
say "--- seat status ---"
loginctl seat-status seat0 > "$O" 2>&1
say "--- active vt ---"
fgconsole > "$O" 2>&1
say "--- greeter unit ---"
systemctl is-active cosmic-greeter.service > "$O" 2>&1
systemctl show -p NRestarts --value cosmic-greeter.service > "$O" 2>&1
say "--- greeter processes ---"
ps -eo pid,ppid,user,stat,comm,args | grep -E 'cosmic-comp|cosmic-greeter' | grep -v grep > "$O" 2>&1
say "--- greeter environment, as greetd gives it ---"
pid=$(pgrep -f 'cosmic-greeter' | head -1)
if [ -n "$pid" ]; then
  tr '\0' '\n' < "/proc/$pid/environ" > "$O" 2>&1
  say "--- its wayland sockets ---"
  ls -l "/proc/$pid/fd" 2>/dev/null | grep -E 'socket|wayland' > "$O" 2>&1
  say "--- its state ---"
  awk '/^State|^Name|^PPid/' "/proc/$pid/status" > "$O" 2>&1
  cat "/proc/$pid/wchan" > "$O" 2>&1
  echo > "$O"
else
  say "no greeter process"
fi
say "--- pam stack for greetd ---"
cat /etc/pam.d/cosmic-greeter > "$O" 2>&1
say "--- libpam-systemd ---"
dpkg -l libpam-systemd 2>/dev/null | tail -2 > "$O" 2>&1
ls -l /lib/*/security/pam_systemd.so /usr/lib/*/security/pam_systemd.so > "$O" 2>&1
say "--- every session logind knows, with its class and user ---"
for id in $(loginctl list-sessions --no-legend 2>/dev/null | awk '{print $1}'); do
  say "session $id:"
  loginctl show-session "$id" -p Id -p Class -p Type -p User -p Name -p Active -p Remote -p Seat -p TTY -p Service 2>&1 > "$O"
done
say "--- how the compositor got the card ---"
cpid=$(pgrep -x cosmic-comp | head -1)
say "cosmic-comp pid: ${cpid:-none}"
say "card0 inode: $(stat -L -c '%d:%i' /dev/dri/card0 2>&1)"
if [ -n "$cpid" ]; then
  ls -l "/proc/$cpid/fd" 2>/dev/null | grep -E 'dri|card' > "$O" 2>&1
  for fd in /proc/$cpid/fd/*; do
    t=$(readlink "$fd" 2>/dev/null)
    case "$t" in
      /dev/dri/*) say "$fd -> $t inode $(stat -L -c '%d:%i' "$t" 2>&1)" ;;
    esac
  done
fi
say "--- did libseat take the device ---"
journalctl -b --no-pager 2>/dev/null | grep -iE 'libseat|TakeDevice|take_device|logind' | tail -12 > "$O" 2>&1
say "--- the start script ---"
cat /usr/bin/cosmic-greeter-start > "$O" 2>&1
say "--- greetd config ---"
cat /etc/greetd/cosmic-greeter.toml > "$O" 2>&1
say "--- greeter stderr, captured here ---"
su -s /bin/sh cosmic-greeter -c 'exec /usr/bin/cosmic-greeter-start' > /tmp/facts-greeter.txt 2>&1 &
p=$!
sleep 20
kill "$p" 2>/dev/null || true
head -40 /tmp/facts-greeter.txt > "$O" 2>&1
say "=== end ==="
sync
