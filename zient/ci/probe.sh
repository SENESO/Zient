#!/bin/sh
# What the greeter does, asked many times inside one boot.
#
# A run costs two hours and answers one question, and five runs in a row the
# thing that ran was not the thing we instrumented. So this runs on the
# installed disk, at boot, once, and leaves one file per attempt in
# /var/log/zient-probe/ for us to read off the disk afterwards.
#
# It answers, in order: what the start script actually says, what greetd is
# configured with, whether the seat is active and when it flips, whether the
# greeter runs by hand, whether it draws with an explicit XDG_DATA_DIRS, and
# what its exit code is.

OUT=/var/log/zient-probe
mkdir -p "$OUT"
say() { echo "$@" >> "$OUT/00-baseline.txt"; }

say "== the start script =="
cat /usr/bin/cosmic-greeter-start >> "$OUT/00-baseline.txt" 2>&1
say "== /usr/bin/cosmic-greeter =="
ls -l /usr/bin/cosmic-greeter >> "$OUT/00-baseline.txt" 2>&1
head -5 /usr/bin/cosmic-greeter >> "$OUT/00-baseline.txt" 2>&1
say "== greetd's configuration =="
cat /etc/greetd/cosmic-greeter.toml >> "$OUT/00-baseline.txt" 2>&1
say "== the greeter user =="
id cosmic-greeter >> "$OUT/00-baseline.txt" 2>&1
say "== the kernel command line =="
cat /proc/cmdline >> "$OUT/00-baseline.txt" 2>&1

# The seat, several times, so a flip has a time on it.
for i in 1 2 3 4 5 6; do
  {
    echo "== seat, sample $i =="
    date -u
    loginctl seat-status seat0 2>&1
    fgconsole 2>&1
    systemctl is-active cosmic-greeter.service 2>&1
    systemctl show -p NRestarts --value cosmic-greeter.service 2>&1
  } >> "$OUT/01-seat.txt"
  sleep 10
done

# The greeter by hand, as the greeter user, with the environment a session
# would give it. Twenty seconds is enough to draw or to crash.
run_attempt() {
  name=$1
  shift
  {
    echo "== attempt $name =="
    date -u
    echo "-- environment --"
    env
    echo "-- output --"
    timeout 20 "$@" 2>&1
    echo "-- exit $? --"
  } > "$OUT/$name.txt" 2>&1
}

run_attempt 02-hand-with-xdg \
  su -s /bin/sh cosmic-greeter -c 'XDG_DATA_DIRS=/usr/share:/usr/local/share HOME=/var/lib/cosmic-greeter RUST_LOG=info /usr/bin/cosmic-greeter'

run_attempt 03-hand-minimal \
  su -s /bin/sh cosmic-greeter -c 'env -i HOME=/var/lib/cosmic-greeter RUST_LOG=info /usr/bin/cosmic-greeter'

# Restart greetd with our wrapper in front, so its own start path is exercised.
{
  echo "== attempt 04-restart-greetd =="
  date -u
  : > /var/log/zient-greeter.log
  systemctl restart cosmic-greeter.service
  sleep 25
  echo "-- the greeter's own log --"
  head -40 /var/log/zient-greeter.log 2>&1
  echo "-- the seat after the restart --"
  loginctl seat-status seat0 2>&1
  echo "-- the unit --"
  systemctl is-active cosmic-greeter.service 2>&1
} > "$OUT/04-restart-greetd.txt" 2>&1

# Who owns the display device: cosmic-comp never becomes DRM master, so this is
# the question that decides whether anything but the kernel's framebuffer can
# ever appear.
{
  echo "== the display device =="
  ls -l /dev/dri 2>&1
  echo "-- who holds card0 --"
  fuser -v /dev/dri/card0 2>&1
  echo "-- the driver bound to card0 --"
  ls -l /sys/class/drm/card0/device/driver 2>&1
  echo "-- is plymouth still up --"
  systemctl is-active plymouth-start.service plymouth-quit.service 2>&1
  echo "-- the kernel command line --"
  cat /proc/cmdline 2>&1
} > "$OUT/05-display.txt" 2>&1

# Is the greeter alive and waiting, or has it never asked the compositor for a
# surface? The compositor owns the device now and still shows its own
# background, so the next question is what the client is doing.
{
  echo "== the greeter process =="
  pid=$(pgrep -f 'cosmic-greeter' | head -1)
  echo "pid: ${pid:-none}"
  if [ -n "$pid" ]; then
    cat "/proc/$pid/status" 2>&1 | head -8
    echo "-- waiting on --"
    cat "/proc/$pid/wchan" 2>&1
    echo
    echo "-- its wayland connection --"
    ls -l "/proc/$pid/fd" 2>&1 | head -20
  fi
  echo "== what the compositor says about surfaces =="
  grep -iE 'surface|commit|map|wl_' /var/log/zient-greeter.log 2>&1 | tail -20
} > "$OUT/06-greeter-process.txt" 2>&1

# The greeter's output, captured by this probe rather than by a redirect we
# patch into their script: start it exactly as greetd does, in the greeter
# user's session, and keep what it says.
{
  echo "== the greeter, started the way greetd starts it =="
  date -u
  su -s /bin/sh cosmic-greeter -c 'exec /usr/bin/cosmic-greeter-start' > "$OUT/07-greeter-output.txt" 2>&1 &
  pid=$!
  sleep 20
  echo "-- still running: $(kill -0 $pid 2>/dev/null && echo yes || echo no) --" >> "$OUT/07-greeter-output.txt"
  kill $pid 2>/dev/null || true
  echo "-- what it said --"
  head -60 "$OUT/07-greeter-output.txt" 2>&1
} > "$OUT/07-greeter-run.txt" 2>&1

date -u > "$OUT/99-done.txt"
sync
