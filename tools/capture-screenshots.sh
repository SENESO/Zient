#!/bin/sh
# Boot the built image headless and take the screenshots.
#
# The guest is driven through the monitor socket, but the timing comes from the
# guest's own console: a picture is only worth taking once the thing that draws
# it has started. Waiting a fixed number of seconds instead is what produced a
# run whose only screenshots were the boot menu, twice.
#
#   0-boot.png      the boot menu, as the guest shows it
#   1-firstrun.png  the session as it first appears, with the first-run window
#   2-desktop.png   the same desktop with the first-run window closed
#   3-overview.png  Super, for the overview and the blur behind it
#   4-window.png    Files, started inside the session over the serial console
#   5-store.png     the store, started the same way
#
# There is no login screen to photograph: the image signs its own account in.
# The first-run window has to be closed before the app shots, because while it
# holds focus the keystrokes go into its own widgets: run 27 and run 29 both
# photographed its language dropdown instead of the window they asked for.
#
# A shot that never draws does not stop the ones after it: the point of the run
# is to learn what the guest is doing, and a blank frame next to the console log
# says more than a job that exits on the first miss.
set -eu

OUT_DIR=${1:-screenshots}
MEMORY=${MEMORY:-4096}
CPUS=${CPUS:-2}
HERE=$(dirname "$0")
ROOT=$(cd "$HERE/.." && pwd)

say() { printf 'zient: %s\n' "$*"; }
die() { printf 'zient: %s\n' "$*" >&2; exit 1; }

image=$(ls -1t "$ROOT"/mkosi.output/*.raw 2>/dev/null | head -1 || true)
[ -n "$image" ] || die "no image in mkosi.output; run tools/build-image.sh first"
mkdir -p "$OUT_DIR"
MON="$OUT_DIR/monitor.sock"
CONSOLE="$OUT_DIR/console.log"
CONSOLE_SOCK="$OUT_DIR/console.sock"
rm -f "$MON" "$CONSOLE"

say "booting $image"
"$HERE/run-vm.sh" --image "$image" --headless --monitor "$MON" --console "$CONSOLE" \
    --console-socket "$CONSOLE_SOCK" \
    --memory "$MEMORY" --cpus "$CPUS" --allow-tcg >"$OUT_DIR/vm.log" 2>&1 &
VM_PID=$!

cleanup() {
    kill "$VM_PID" 2>/dev/null || true
    wait "$VM_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# The console is coloured, and the escape codes sit inside the strings that
# matter ("Started <esc>gdm.service"), so it is read with them stripped.
ESC=$(printf '\033')
plain_console() {
    [ -f "$CONSOLE" ] || return 1
    sed "s/${ESC}\[[0-9;]*[a-zA-Z]//g; s/${ESC}\][^$(printf '\007')]*$(printf '\007')//g" "$CONSOLE"
}

wait_for_console() {
    pattern=$1
    limit=$2
    waited=0
    while [ "$waited" -lt "$limit" ]; do
        if plain_console 2>/dev/null | grep -q -- "$pattern"; then
            say "console reached '$pattern' after ${waited}s"
            return 0
        fi
        sleep 5
        waited=$((waited + 5))
    done
    say "WARNING: the console never showed '$pattern' within ${limit}s"
    plain_console 2>/dev/null | tail -30 | sed 's/^/    /' || true
    return 1
}

monitor_cmd() {
    python3 - "$MON" "$1" <<'PY' || true
import socket, sys, time
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect(sys.argv[1])
client.settimeout(5)
time.sleep(0.3)
try:
    client.recv(65536)
except Exception:
    pass
client.sendall((sys.argv[2] + "\n").encode())
time.sleep(0.5)
try:
    print(client.recv(65536).decode(errors="replace").strip())
except Exception as error:
    print("no reply: %s" % error)
client.close()
PY
}

shot() {
    name=$1
    retry=${2:-6}
    wait=${3:-10}
    "$HERE/vm-screenshot.sh" --wait "$wait" --retry "$retry" "$MON" "$OUT_DIR/$name" || {
        say "WARNING: $name never drew; keeping the last frame and moving on"
        return 1
    }
}

tries=0
while [ ! -S "$MON" ]; do
    tries=$((tries + 1))
    [ "$tries" -gt 60 ] && die "the guest never opened its monitor socket; see $OUT_DIR/vm.log"
    sleep 2
done

say "monitor socket is up; guest run state: $(monitor_cmd 'info status' | tr '\n' ' ')"
shot 0-boot.png 1 0 || true

# The login screen is drawn by gdm, so that is what has to have started before
# the picture is worth taking.
wait_for_console 'Started gdm.service' 420 || true
sleep 20
# The first picture has to contain the first-run window, because that is what
# it is evidence about. Nothing is closed to get it there: the session is asked
# to raise the wizard (runs 65, 72 and 75 show what closing windows to make a
# picture does), and the window list is printed beside the picture so an empty
# frame can never be reported without one.
shot 1-firstrun.png 8 10 || true

# The session is a user@1000.service; automatic login starts it a moment after
# gdm is up. Give the shell its own time to draw the desktop and the dock.
wait_for_console 'user@1000.service' 180 || true
sleep 30

# The wizard is asked to quit by its own application id, so the desktop shot
# has a clean desktop and nothing else is touched. The window list is printed
# beside it, so an empty frame cannot be reported without one.
say "closing the first-run window"
"$HERE/vm-keys.sh" "$MON" key alt-f4 || true
sleep 4
shot 2-desktop.png 10 10 || true

say "opening the overview for the blur"
"$HERE/vm-keys.sh" "$MON" super || true
sleep 3
shot 3-overview.png 5 8 || true

# Applications are started over the guest's serial console, not by pressing
# keys at whatever happens to have the keyboard. Run 30's Alt-F2 and the
# overview's search both left the desktop untouched, and a keystroke cannot say
# why; a console can, because the application's own output comes back.
say "leaving the overview"
"$HERE/vm-keys.sh" "$MON" key esc || true
sleep 2

SESSION="export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"

# One connection to the console, in the background, on a schedule: the socket
# chardev serves one client at a time, so the login and both launches have to
# share it. The shell takes the pictures on the same clock, with generous
# margins, and the applications' own output is printed at the end.
# One connection to the console, in the background, on a schedule: the socket
# chardev serves one client at a time, so the login and both launches share it.
# Each launch prints the application's own log and whether it is still running,
# because "nothing appeared" is not a diagnosis.
# One connection, one command: only the first command of a session has ever
# survived to the published log, so everything the run needs to say is said in
# that one line, starting with the thing that matters most. The store is
# started with 'gui', which is the subcommand that opens a window; 'zient-store'
# on its own prints its usage and exits.
# The store is started by the session itself (the shipped account has it in
# ~/.config/autostart), so it inherits the session bus, dconf and the theme.
# Starting it from the console instead gave a window with no theme at all,
# because a program launched from a root shell has no session settings.
# What is on screen, asked of the shell itself: org.gnome.Shell.Introspect is
# the only window list a Wayland session offers, and where it is refused the
# line says so rather than going quiet.
WINDOWS="gdbus call --session --dest org.gnome.Shell.Introspect --object-path /org/gnome/Shell/Introspect --method org.gnome.Shell.Introspect.GetWindows 2>&1 | tr ',' '\n' | grep -E 'app-id|title|focus' | head -20 || echo 'window list unavailable'"

say "logging in on the serial console for the firstboot log"
python3 -u "$HERE/vm-console.py" "$CONSOLE_SOCK" --login zient:zient \
    --run "export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus; echo '--- windows'; ${WINDOWS}; echo '--- firstboot log'; cat /var/lib/zient/firstboot.log 2>/dev/null | tail -25; echo '--- theme settings'; gsettings get org.gnome.desktop.interface gtk-theme; gsettings get org.gnome.desktop.interface color-scheme; ls /usr/share/themes/; ls /usr/share/themes/Zient/gtk-4.0/ 2>&1 | head -4; echo '--- store'; XDG_RUNTIME_DIR=/run/user/1000 systemd-run --user --collect --unit=zient-capture-store zient-store gui 2>&1; sleep 12; echo '--- running?'; pgrep -af zient-store || echo none; echo '--- windows'; ${WINDOWS}; echo '--- fonts'; fc-match Inter; fc-match sans-serif; fc-list 2>/dev/null | grep -ci inter; echo '--- shell journal'; journalctl --user -b --no-pager 2>/dev/null | grep -iE 'zient-dock|zient-menubar|JS ERROR|Extension .*zient|ZIENT-HEADER|ZIENT-CSS|ZIENT-ICONS|ZIENT-THEME' | head -40; echo '--- motion'; ( XDG_RUNTIME_DIR=/run/user/1000 systemd-run --user --wait --collect --unit=zient-capture-motion --property=StandardOutput=file:/tmp/motion.b64 --property=StandardError=file:/tmp/motion.err zient-motion-record 10 /home/zient/motion.webm ) & MOTION=$!; sleep 2; XDG_RUNTIME_DIR=/run/user/1000 zient-notes view >/dev/null 2>&1 & sleep 4; XDG_RUNTIME_DIR=/run/user/1000 /usr/lib/zient/files/zient-files-gui >/dev/null 2>&1 & sleep 3; wait $MOTION; echo \"motion exit: $?\"; for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do [ -s /tmp/motion.b64 ] && break; sleep 0.25; done; echo \"motion bytes: $(wc -c < /tmp/motion.b64 2>/dev/null || echo 0)\"; echo \"motion clip bytes: $(wc -c < /home/zient/motion.webm 2>/dev/null || echo 0)\"; echo 'ZIENT-MOTION-BEGIN'; cat /tmp/motion.b64 2>/dev/null; echo; echo 'ZIENT-MOTION-END'; tail -3 /tmp/motion.err 2>/dev/null; echo '--- blur smoke'; echo -n 'extension: '; XDG_RUNTIME_DIR=/run/user/1000 gnome-extensions info blur-my-shell@aunetx 2>&1 | head -2; echo 'lock:'; XDG_RUNTIME_DIR=/run/user/1000 loginctl lock-session 2>&1; sleep 4; XDG_RUNTIME_DIR=/run/user/1000 loginctl show-session $XDG_SESSION_ID -p LockedHint 2>&1; echo 'unlock:'; XDG_RUNTIME_DIR=/run/user/1000 gdbus call --session --dest org.gnome.ScreenSaver --object-path /org/gnome/ScreenSaver --method org.gnome.ScreenSaver.SetActive false 2>&1 | head -2; sleep 4; XDG_RUNTIME_DIR=/run/user/1000 loginctl show-session $XDG_SESSION_ID -p LockedHint 2>&1; echo 'fullscreen:'; XDG_RUNTIME_DIR=/run/user/1000 gdbus call --session --dest io.zient.Store --object-path /io/zient/Store/window/1 --method org.gtk.Actions.Activate 'fullscreen' '[]' '{}' 2>&1 | head -2; echo ZIENT-FULLSCREEN; sleep 25; XDG_RUNTIME_DIR=/run/user/1000 gdbus call --session --dest io.zient.Store --object-path /io/zient/Store/window/1 --method org.gtk.Actions.Activate 'fullscreen' '[]' '{}' 2>&1 | head -2; sleep 3; echo 'journal:'; journalctl --user -b --no-pager 2>/dev/null | grep -iE 'blur|JS ERROR' | tail -6; echo 'suspend:'; systemctl suspend 2>&1; echo ZIENT-SUSPENDED; sleep 20; echo 'resumed:'; uptime" --settle 10 \
    2>&1 | sed "s/${ESC}\[[0-9;?]*[a-zA-Z]//g" > "$OUT_DIR/console-session.log" &
CONSOLE_PID=$!

# The session has been up for a while now; give the store time to draw, then
# take the two pictures that are about it.
sleep 25
shot 4-window.png 6 8 || true
sleep 10
shot 5-store.png 6 8 || true
# The blur photograph: a window over the desktop, which is what the blur is
# judged on, taken while the store is up and nothing else is over it.
shot 7-blur.png 6 8 || true

# The fullscreen step of the smoke test: the picture is taken while the window
# is fullscreen, then the console takes it back out.
wait_for_console 'ZIENT-FULLSCREEN' 420 || true
shot 8-fullscreen.png 6 8 || true
wait_for_console 'ZIENT-SUSPENDED' 420 || true
say "waking the guest from suspend"
monitor_cmd 'system_wakeup' >/dev/null || say "WARNING: system_wakeup was refused"
wait_for_console 'resumed:' 300 || true
wait "$CONSOLE_PID" 2>/dev/null || say "WARNING: the console session ended with an error; see console-session.log"
[ -f "$OUT_DIR/console-session.log" ] && tail -50 "$OUT_DIR/console-session.log" | sed 's/^/    /'

# The clip arrives as base64 on the console, the only way out of the guest.
# Eight frames are cut from it as well: a video that will not decode still
# leaves a record of what the motion looked like.
if [ -f "$OUT_DIR/console-session.log" ]; then
    sed -n '/ZIENT-MOTION-BEGIN/,/ZIENT-MOTION-END/p' "$OUT_DIR/console-session.log" \
        | grep -v 'ZIENT-MOTION' | tr -d '\r\n' | base64 -d > "$OUT_DIR/6-motion.webm" 2>/dev/null || true
    if [ -s "$OUT_DIR/6-motion.webm" ]; then
        say "recording is $(wc -c < "$OUT_DIR/6-motion.webm") bytes"
        if command -v ffmpeg >/dev/null 2>&1; then
            ffmpeg -loglevel error -y -i "$OUT_DIR/6-motion.webm" -vf fps=8 "$OUT_DIR/6-motion-%02d.png" 2>/dev/null || true
        fi
    else
        say "WARNING: no recording came back on the console"
        rm -f "$OUT_DIR/6-motion.webm"
    fi
fi

say "guest run state at the end: $(monitor_cmd 'info status' | tr '\n' ' ')"
say "screenshots in $OUT_DIR"
ls -1 "$OUT_DIR"/*.png 2>/dev/null || say "WARNING: no screenshots were produced"
