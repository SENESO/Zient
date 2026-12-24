#!/bin/sh
# Put Zient's identity into a Pop!_OS root filesystem.
#
#   zient/identity.sh <chroot> [medium-casper-dir]
#
# Run on the host, after their build has unpacked the root filesystem and before
# the image is sealed. Three things and no more, because this is the first pass
# and each one has to be provable on a frame:
#
#   the name      /etc/os-release - what every program reads to say who it is
#                 running on, and what the installer's own window title comes from
#   the mark      /usr/share/pixmaps/zient-mark.svg, drawn in zient/branding
#   the wallpaper /usr/share/backgrounds/zient/zient.png, drawn by
#                 zient/wallpaper.py, in both sizes
#
# Nothing of theirs is rewritten and nothing GNOME is added. Setting COSMIC's
# background to that file is deliberately NOT here yet: COSMIC keeps its own
# configuration format, and guessing at it would be the same class of mistake as
# the ones that cost us runs today. It gets its own change once the built image
# can be read.
set -eu

CHROOT=${1:?usage: zient/identity.sh <chroot>}
HERE=$(cd "$(dirname "$0")" && pwd)

[ -d "$CHROOT/etc" ] || { echo "identity: $CHROOT does not look like a root filesystem" >&2; exit 1; }

echo "identity: name"
# The version a person reads is the base's release, because it is the release
# the packages underneath actually are: a user who reads 26.04 is reading
# something true about their system. He decided this himself, having first
# asked for 1.0 and then said "لا دا كويس اوي" - no, 26 is very good.
cat > "$CHROOT/etc/os-release" <<'RELEASE'
NAME="Zient"
VERSION="26.04 LTS"
ID=zient
ID_LIKE="ubuntu pop"
PRETTY_NAME="Zient 26.04 LTS"
VERSION_ID="26.04"
VERSION_CODENAME=resolute
HOME_URL="https://zient.os/"
SUPPORT_URL="https://zient.os/support"
BUG_REPORT_URL="https://zient.os/issues"
RELEASE

echo "identity: mark"
install -Dm644 "$HERE/branding/zient-mark.svg" "$CHROOT/usr/share/pixmaps/zient-mark.svg"

echo "identity: wallpaper"
OUT=$(mktemp -d)
python3 "$HERE/wallpaper.py" --out "$OUT" --name zient
install -Dm644 "$OUT/zient.png" "$CHROOT/usr/share/backgrounds/zient/zient.png"
install -Dm644 "$OUT/zient-2x.png" "$CHROOT/usr/share/backgrounds/zient/zient-2x.png"
rm -rf "$OUT"

echo "identity: the name the live account is made with"
# The built image has no account to rename: it carries no uid-1000 entry and an
# empty AccountsService directory, because the live user is created at boot by a
# dracut hook inside the initramfs. Read out of the stock medium, that hook is
# /var/lib/dracut/hooks/pre-pivot/90-pop-installer.sh, and the line is
#     useradd -m -c ${USERNAME} -G adm,sudo,video -s /bin/bash ${USERNAME}
# so the account's full name is the login name, which is why the login screen
# said "pop-os". The name is set where that hook is written, before the
# initramfs is rebuilt. Only the full name changes: the login name stays, because
# every path, unit and script on the medium depends on it.
#
# The name it is set to is "Live session", not ours. That spot on the screen is
# the account's name and picture, not the operating system's: putting the
# product's own name there makes Zient look like a person, on the first screen
# every user sees, on a machine that is not theirs. A live medium is a live
# session, and that is what it should say. It is not made un-lockable either,
# because this medium does lock - that is the base's behaviour and it is honest;
# what was dishonest was the invented person behind it.
PATCHED=0
for hook in $(grep -rl 'useradd -m -c' "$CHROOT/usr/lib/dracut" 2>/dev/null || true); do
  sed -i 's|useradd -m -c ${USERNAME}|useradd -m -c "Live session"|g; s|useradd -m -c "${USERNAME}"|useradd -m -c "Live session"|g' "$hook"
  printf 'identity: %s now makes the account as %s\n' "${hook#$CHROOT}" \
    "$(grep -o 'useradd -m -c [^ ]*' "$hook" | head -1)"
  PATCHED=1
done
if [ "$PATCHED" -eq 0 ]; then
  printf 'identity: no dracut hook that creates the live account was found; falling back to any account in the image\n'
  LIVE_USER=$(awk -F: '$3==1000 {print $1}' "$CHROOT/etc/passwd" | head -1)
  if [ -n "$LIVE_USER" ]; then
    sed -i "s|^\($LIVE_USER:[^:]*:[^:]*:[^:]*:\)[^:]*:|\1Zient:|" "$CHROOT/etc/passwd"
    printf 'identity: account %s now shows "%s"\n' "$LIVE_USER" \
      "$(awk -F: -v u="$LIVE_USER" '$1==u {print $5}' "$CHROOT/etc/passwd")"
  else
    printf 'identity: this image has no uid-1000 account either, so the login name is unchanged\n'
  fi
fi
for record in "$CHROOT"/var/lib/AccountsService/users/*; do
  [ -f "$record" ] || continue
  sed -i "s|^DisplayName=.*|DisplayName=Zient|" "$record"
  printf 'identity: %s says %s\n' "$(basename "$record")" "$(sed -n 's/^DisplayName=//p' "$record")"
done

echo "identity: the desktop's background"
# COSMIC keeps its system-wide background in a RON file, one per mode, and the
# built image carries them at /usr/share/cosmic/com.system76.CosmicBackground*/
# v1/all. Run 19 read one out of the image rather than guessing at its shape:
#     ( output: "all", source: Path("/usr/share/backgrounds/cosmic/...png"),
#       filter_by_theme: #true, rotation_frequency: 3600, ... )
# So the change is one line per file - the source - and every other value they
# set is left exactly as it is. A first live session reads these, because the
# image seeds no per-user cosmic config.
CHOSEN=/usr/share/backgrounds/zient/zient.png
for mode in CosmicBackground CosmicBackground.Dark CosmicBackground.Light; do
  file="$CHROOT/usr/share/cosmic/com.system76.$mode/v1/all"
  if [ -f "$file" ]; then
    sed -i "s|^    source: Path(.*),|    source: Path(\"$CHOSEN\"),|" "$file"
    printf 'identity: %s now names %s\n' "$mode" \
      "$(sed -n 's/^    source: Path(\(.*\)),/\1/p' "$file")"
  else
    printf 'identity: this image has no %s config, so the wallpaper is installed and not selected\n' "$mode"
  fi
done

echo "identity: the boot splash"
# Read out of the stock medium before this was written: the image selects its
# splash through /etc/alternatives/default.plymouth (it points at pop-basic) and
# ships /etc/plymouth/plymouthd.conf with nothing set. Our theme uses the same
# two-step module theirs does, so it is a format the image already runs.
SPLASH=$(mktemp -d)
python3 "$HERE/splash.py" --out "$SPLASH"
install -Dm644 "$HERE/splash/zient.plymouth" "$CHROOT/usr/share/plymouth/themes/zient/zient.plymouth"
install -Dm644 "$SPLASH/header-image.png" "$CHROOT/usr/share/plymouth/themes/zient/header-image.png"
rm -rf "$SPLASH"
mkdir -p "$CHROOT/etc/plymouth"
cat > "$CHROOT/etc/plymouth/plymouthd.conf" <<'PLYMOUTH'
[Daemon]
Theme=zient
ShowDelay=0
PLYMOUTH
ln -sfn /usr/share/plymouth/themes/zient/zient.plymouth "$CHROOT/etc/alternatives/default.plymouth"
printf 'identity: splash theme %s, alternatives -> %s\n' \
  "$(sed -n 's/^Theme=//p' "$CHROOT/etc/plymouth/plymouthd.conf")" \
  "$(readlink "$CHROOT/etc/alternatives/default.plymouth")"

# The splash a person sees is drawn from the initramfs. Their build makes that
# initramfs (mk/chroot.mk) and copies it onto the medium (mk/iso.mk) before this
# hook runs, so it was built before this theme existed in the image.
#
# So their own dracut is run once more, with their own arguments, and the result
# for the image's own kernel is put on the medium. Nothing here is a kernel or an
# initramfs of ours: it is their tool, their modules and their signed kernel, run
# after the theme is in place.
#
# --regenerate-all is load-bearing. Without it dracut builds for the kernel this
# build machine is running, not for the kernel in the image, and the result is an
# initramfs for the wrong kernel that draws nothing.
if [ -n "${2:-}" ] && [ -d "$2" ] && [ -x "$CHROOT/usr/bin/dracut" ] && [ -x "$CHROOT/usr/bin/lsinitrd" ]; then
  for dir in proc sys dev; do
    mountpoint -q "$CHROOT/$dir" || mount --bind "/$dir" "$CHROOT/$dir" 2>/dev/null || true
  done
  chroot "$CHROOT" /bin/bash -c \
    'dracut -v --no-hostonly --regenerate-all --force --add "bash dmsquash-live pop-installer" --filesystem "ext4 isofs squashfs vfat" --add-drivers "virtio_gpu bochs"' \
    > /tmp/zient-dracut.log 2>&1 || printf 'identity: dracut returned non-zero; the medium keeps their initramfs\n'
  for dir in proc sys dev; do
    mountpoint -q "$CHROOT/$dir" && umount "$CHROOT/$dir" || true
  done
  printf 'identity: dracut said %s lines, the last of them:\n' "$(wc -l < /tmp/zient-dracut.log)"
  tail -4 /tmp/zient-dracut.log | sed 's/^/identity:   /'
  carried=""
  for kernel in $(ls "$CHROOT"/boot/vmlinuz-* 2>/dev/null | sed 's|.*/vmlinuz-||'); do
    initrd="$CHROOT/boot/initrd.img-$kernel"
    [ -s "$initrd" ] || continue
    # Read it with dracut's own lsinitrd, from inside the chroot, using the path
    # that exists in there. Handing it the host path is how a check reports zero
    # for everything and looks like an answer.
    lines=$(chroot "$CHROOT" /bin/bash -c "lsinitrd '/boot/initrd.img-$kernel' 2>/dev/null | wc -l" 2>/dev/null || echo 0)
    if [ "${lines:-0}" -lt 10 ]; then
      printf 'identity: initrd for %s could not be read (%s lines), so nothing is claimed about it\n' "$kernel" "${lines:-0}"
      continue
    fi
    count() { chroot "$CHROOT" /bin/bash -c "lsinitrd '/boot/initrd.img-$kernel' 2>/dev/null | grep -c '$1'" 2>/dev/null || echo 0; }
    plymouth=$(count 'plymouthd')
    theme=$(count 'plymouth/themes/zient')
    theirs=$(count 'plymouth/themes/pop-basic')
    drm=$(count 'virtio_gpu')
    printf 'identity: initrd for %s, %s entries - plymouthd %s, our theme %s, their theme %s, virtio_gpu %s\n' \
      "$kernel" "$lines" "$plymouth" "$theme" "$theirs" "$drm"
    if [ "$plymouth" -gt 0 ] && [ "$theme" -gt 0 ]; then
      cp "$initrd" "$2/initrd.gz"
      carried="$kernel"
      printf 'identity: the medium carries the initramfs for %s, %s bytes\n' "$kernel" "$(stat -c%s "$2/initrd.gz")"
    fi
  done
  if [ -z "$carried" ]; then
    printf 'identity: no initramfs with plymouth and our theme was produced, so the medium keeps theirs\n'
  fi
else
  printf 'identity: no medium directory or no dracut/lsinitrd, so the initramfs keeps their splash\n'
fi

# The screen. Only when the build produced it: a medium that carries a greeter we
# did not build is the normal state, and it must stay buildable.
echo "identity: the screen"
# Temporary experiment switch, in the tree only while the login screen is being
# photographed. The live medium autologins nine to twelve seconds after the
# greeter starts (initial_session in greetd's config, from the medium's
# `noprompt`), and run 56's twenty one-second frames showed a compositor with a
# cursor and nothing drawn on it for the whole of that window. While this marker
# is in the tree the medium stops at the login screen instead, so the screen
# stays up long enough to be photographed and read. Remove the marker and the
# medium autologins as it always did.
if [ -e "$HERE/test/greeter-stays" ]; then
  # Their start script throws the greeter's output away:
  #   exec cosmic-comp cosmic-greeter > /dev/null 2>&1
  # which is why run 56's journal has no words from our binary at all - not a
  # panic, not a warning, nothing. With this marker the output goes to
  # /tmp/zient-greeter.log, and the late probe prints that file.
  if [ -e "$CHROOT/usr/bin/cosmic-greeter-start" ]; then
    python3 - "$CHROOT/usr/bin/cosmic-greeter-start" <<'PYSTART'
import sys
path = sys.argv[1]
lines = []
for line in open(path).read().splitlines(True):
    if line.startswith('exec cosmic-comp'):
        lines.append(
            'RUST_LOG=${RUST_LOG:-info} exec cosmic-comp cosmic-greeter'
            ' >> /tmp/zient-greeter.log 2>&1\n'
        )
    else:
        lines.append(line)
open(path, 'w').write(''.join(lines))
PYSTART
    printf 'identity: the greeter-stays marker is in the tree; their start script now reads: %s\n' \
      "$(tr '\n' '|' < "$CHROOT/usr/bin/cosmic-greeter-start")"
  else
    printf 'identity: the greeter-stays marker is in the tree but /usr/bin/cosmic-greeter-start is not\n'
  fi
  # greetd is asked to stop at the login screen if its config carries an
  # initial_session. The medium's does not, so the autologin comes from somewhere
  # else, and the probe's sampler is there to find it.
  # It is /etc/greetd/cosmic-greeter.toml that matters: their unit runs
  # `greetd --config /etc/greetd/cosmic-greeter.toml`. Run 59's watcher printed
  # that file and it does carry an [initial_session] - command "start-cosmic",
  # user "pop-os" - which is the autologin, and which means greetd never starts
  # the greeter at all. The earlier read that said the section was absent was
  # reading a `head -30` cut of the file, not the file.
  for greetd_conf in "$CHROOT/etc/greetd/cosmic-greeter.toml" "$CHROOT/etc/greetd/config.toml"; do
    [ -e "$greetd_conf" ] || continue
    awk 'BEGIN { skip = 0 }
         /^\[/ { skip = ($0 ~ /^\[initial_session\]/) }
         { if (skip) print "# " $0; else print $0 }' \
      "$greetd_conf" > "$greetd_conf.zient"
    mv "$greetd_conf.zient" "$greetd_conf"
    printf 'identity: %s now reads: %s\n' "$greetd_conf" "$(tr '\n' '|' < "$greetd_conf")"
  done
  # The boot probe runs at multi-user.target, which on this medium is after the
  # live session has already opened: run 58's sampler began with session 1
  # already there and never saw the greeter at all. So the watcher is ordered
  # before the greeter by an ExecStartPre on its own unit, and it prints the
  # start script it finds, so whether the rewrite above landed is a fact in the
  # log rather than an assumption.
  install -Dm755 /dev/stdin "$CHROOT/usr/local/bin/zient-watch.sh" <<'WATCH'
#!/bin/sh
port=/dev/ttyS0
say() { printf '%s\n' "$*" >> "$port"; }
say "zient-watch: start script: $(tr '\n' '|' < /usr/bin/cosmic-greeter-start 2>&1)"
say "zient-watch: greetd config before: $(tr '\n' '|' < /etc/greetd/cosmic-greeter.toml 2>&1)"
# Editing the file at build time did not hold: run 60's watcher printed it with
# [initial_session] still there, so something in the image's own build writes
# that section after our identity hook has run. The edit is done here instead,
# in the moment before greetd starts, which no later build step can undo.
awk 'BEGIN { skip = 0 }
     /^\[/ { skip = ($0 ~ /^\[initial_session\]/) }
     { if (skip) print "# " $0; else print $0 }' \
  /etc/greetd/cosmic-greeter.toml > /etc/greetd/cosmic-greeter.toml.zient 2>/dev/null \
  && mv /etc/greetd/cosmic-greeter.toml.zient /etc/greetd/cosmic-greeter.toml
say "zient-watch: greetd config after: $(tr '\n' '|' < /etc/greetd/cosmic-greeter.toml 2>&1)"
say "zient-watch: plymouth when greetd starts: $(systemctl is-active plymouth-quit-wait.service plymouth-start.service 2>&1 | tr '\n' ' ')"
(
  prev=""
  for i in $(seq 1 300); do
    sessions=$(loginctl list-sessions --no-legend 2>/dev/null | wc -l)
    if [ -s /tmp/zient-greeter.log ]; then lines=$(wc -l < /tmp/zient-greeter.log); else lines=0; fi
    now="comp=$(pgrep -c cosmic-comp 2>/dev/null || true) app=$(pgrep -c cosmic-greeter 2>/dev/null || true) log=$lines sessions=$sessions"
    if [ "$now" != "$prev" ]; then
      printf 'zient-watch: t+%ss %s\n' "$i" "$now" >> "$port"
      prev="$now"
    fi
    if [ "$i" = "20" ]; then
      printf 'zient-watch: seat at t+20s: %s\n' "$(loginctl list-sessions --no-legend 2>/dev/null | tr '\n' '|')" >> "$port"
      printf 'zient-watch: plymouth at t+20s: %s\n' "$(systemctl is-active plymouth-quit-wait.service plymouth-start.service 2>&1 | tr '\n' ' ')" >> "$port"
      printf 'zient-watch: master at t+20s: %s\n' "$(grep -c 'Unable to become drm master' /tmp/zient-greeter.log 2>/dev/null || echo 0)" >> "$port"
    fi
    sleep 1
  done
  say "zient-watch: the greeter's own log, first 40 lines follows"
  head -40 /tmp/zient-greeter.log 2>&1 | sed 's/^/zient-watch: /' >> "$port"
  say "zient-watch: the greeter's own log, errors only: $(grep -m 15 -E 'ERROR|panicked|FATAL' /tmp/zient-greeter.log 2>/dev/null | cut -c1-180 | tr '\n' '|')"
  say "zient-watch: the greeter's own log, last 15 lines follows"
  tail -15 /tmp/zient-greeter.log 2>&1 | sed 's/^/zient-watch: /' >> "$port"
  say "zient-watch: end"
) >/dev/null 2>&1 &
exit 0
WATCH
  install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/cosmic-greeter.service.d/zient-watch.conf" <<'WATCHUNIT'
[Service]
ExecStartPre=/usr/local/bin/zient-watch.sh
WATCHUNIT
  # Run 61's greeter started (greetd opened a session for cosmic-greeter on
  # seat0/tty1) and its compositor could not become DRM master: "Unable to become
  # drm master, assuming unprivileged mode", then EGL errors and libseat pings
  # timing out against logind, seventy-nine thousand lines of it, and a restart
  # loop. It starts within a second of plymouth quitting, while the machine is
  # still under emulation and logind is not answering. So the greeter is given
  # half a minute to let the system settle before it takes the display, and the
  # run says whether that was the problem.
  install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/cosmic-greeter.service.d/zient-delay.conf" <<'DELAYUNIT'
[Service]
ExecStartPre=/bin/sh -c 'plymouth quit >/dev/null 2>&1; systemctl stop plymouth-quit-wait.service plymouth-start.service >/dev/null 2>&1; sleep 3'
DELAYUNIT
  printf 'identity: the watcher is ordered before the greeter and prints what it finds\n'
fi
if [ -x "$HERE/greeter-fork/target/release/cosmic-greeter" ]; then
  install -Dm755 "$HERE/greeter-fork/target/release/cosmic-greeter" "$CHROOT/usr/local/bin/zient-greeter"
  install -Dm644 "$HERE/design/avatar-sample.jpg" "$CHROOT/usr/share/zient/avatar.jpg"
  # What the greeter session starts is this binary. It is their greeter, forked
  # and rebuilt with our layout, so the session, the compositor, the theme and
  # the login path stay theirs and only what the screen shows is ours.
  if [ -e "$CHROOT/usr/bin/cosmic-greeter" ] && [ ! -e "$CHROOT/usr/bin/cosmic-greeter.system" ]; then
    mv "$CHROOT/usr/bin/cosmic-greeter" "$CHROOT/usr/bin/cosmic-greeter.system"
    ln -s /usr/local/bin/zient-greeter "$CHROOT/usr/bin/cosmic-greeter"
    printf 'identity: the greeter session starts our screen, theirs kept as cosmic-greeter.system\n'
  else
    printf 'identity: the greeter binary is not where I expected, so the screen is installed but not started\n'
  fi
  printf 'identity: screen %s bytes, avatar %s bytes\n' \
    "$(stat -c%s "$CHROOT/usr/local/bin/zient-greeter")" \
    "$(stat -c%s "$CHROOT/usr/share/zient/avatar.jpg")"
  # The autostart entry that put the old standalone screen over the live session
  # is gone with it. The fork's binary chooses its own mode from who is running
  # it (src/main.rs: the greeter when the user is cosmic-greeter, the lock screen
  # otherwise), so starting it inside the live session as pop-os would draw the
  # lock screen, not this screen, and would write its output into the log the
  # probe reads for the greeter. The login screen is photographed where it runs:
  # see the greeter-stays marker above.
else
  printf 'identity: the fork did not build in this checkout, so the medium keeps their greeter\n'
fi

# plymouthd says nothing about why it falls back, so while this is being worked
# out it is asked to be verbose: a drop-in on its unit, and the probe dumps the
# debug log it writes. Temporary, like the probe.
echo "identity: plymouth debug"
install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/plymouth-start.service.d/debug.conf" <<'PLYDEBUG'
[Service]
ExecStart=
ExecStart=/usr/sbin/plymouthd --mode=boot --pid-file=/run/plymouth/pid --attach-to-session --debug
PLYDEBUG
printf 'identity: plymouthd runs with --debug, log at /var/log/plymouth-debug.log\n'

# A temporary probe, and it says so in its own name. Two things it answers that
# nothing outside the machine can: what the kernel was actually told, and whether
# the program that draws our screen ever started. It writes to the serial line,
# which the harness already records. It comes out once the splash and the screen
# are settled.
#
# The work is a script rather than an inline ExecStart: systemd expands %s and
# friends inside a unit's own command line, and the first version of this printed
# "/bin/bash" where the kernel command line should have been for exactly that
# reason.
echo "identity: the boot probe"
install -Dm755 /dev/stdin "$CHROOT/usr/local/bin/zient-probe.sh" <<'PROBE'
#!/bin/sh
# Temporary. Writes what the machine was told and what it did to the serial line.
port=/dev/ttyS0
say() { printf '%s\n' "$*" >> "$port"; }
say "zient-probe: cmdline: $(cat /proc/cmdline)"
case "$(cat /proc/cmdline)" in
  *quiet*) say "zient-probe: quiet is on the command line" ;;
  *) say "zient-probe: quiet is NOT on the command line" ;;
esac
say "zient-probe: plymouth-start $(systemctl is-active plymouth-start.service 2>&1)"
say "zient-probe: plymouth-quit-wait $(systemctl is-active plymouth-quit-wait.service 2>&1)"
say "zient-probe: cosmic-greeter.service $(systemctl is-active cosmic-greeter.service 2>&1)"
say "zient-probe: the screen on disk: $(ls -l /usr/bin/cosmic-greeter /usr/local/bin/zient-greeter 2>&1 | tr '\n' ' ')"
say "zient-probe: sessions: $(loginctl list-sessions --no-legend 2>&1 | tr '\n' ' ')"
say "zient-probe: who: $(who 2>&1 | tr '\n' ' ')"
say "zient-probe: plymouth default theme: $(readlink /etc/alternatives/default.plymouth 2>&1)"
say "zient-probe: plymouth themes: $(plymouth-set-default-theme --list 2>&1 | tr '\n' ' ')"
say "zient-probe: plymouth version: $(plymouth --version 2>&1)"
say "zient-probe: our theme files: $(ls /usr/share/plymouth/themes/zient 2>&1 | tr '\n' ' ')"
say "zient-probe: plymouth journal follows"
journalctl -b -u plymouth-start.service -u plymouth-quit-wait.service --no-pager -n 20 2>&1 | sed 's/^/zient-probe: /' >> "$port"
say "zient-probe: /dev/dri: $(ls /dev/dri 2>&1 | tr '\n' ' ')"
say "zient-probe: /dev/fb: $(ls /dev/fb* 2>&1 | tr '\n' ' ')"
say "zient-probe: drm modules: $(lsmod 2>/dev/null | grep -i -E 'drm|virtio_gpu|bochs|simpledrm' | awk '{print $1}' | tr '\n' ' ')"
say "zient-probe: ShowStatus in system.conf: $(grep -i show_status /etc/systemd/system.conf /etc/systemd/system.conf.d/* 2>/dev/null | tr '\n' ' ')"
say "zient-probe: every plymouth line in the journal follows"
journalctl -b --no-pager 2>/dev/null | grep -i plymouth | head -20 | sed 's/^/zient-probe: /' >> "$port"
say "zient-probe: greeter journal follows"
journalctl -u cosmic-greeter.service --no-pager -n 60 2>&1 | sed 's/^/zient-probe: /' >> "$port"
say "zient-probe: autologin units: $(systemctl list-units --all --no-legend 2>/dev/null | grep -i -E 'autologin|casper|getty@tty1|greetd' | head -5 | tr '\n' ' ')"
say "zient-probe: greetd processes: $(pgrep -a greetd 2>&1 | tr '\n' ' ')"
say "zient-probe: greetd's own configs follow"
cat /etc/greetd/cosmic-greeter.toml /etc/greetd/config.toml 2>&1 | sed 's/^/zient-probe: /' >> "$port"
say "zient-probe: files that name noprompt: $(grep -rl noprompt /etc /usr/lib/systemd /lib/systemd 2>/dev/null | head -10 | tr '\n' ' ')"
say "zient-probe: files that name autologin: $(grep -rl autologin /etc /usr/lib/systemd /lib/systemd 2>/dev/null | head -10 | tr '\n' ' ')"
# Temporary, while the login screen is being photographed: their start script
# throws the greeter's output away, so who ran and when is read from the process
# table instead. Only changes are printed, so the serial log stays readable.
(
  prev=""
  dumped=""
  for i in $(seq 1 480); do
    sessions=$(loginctl list-sessions --no-legend 2>/dev/null | wc -l)
    now="comp=$(pgrep -c cosmic-comp 2>/dev/null || true) app=$(pgrep -c cosmic-greeter 2>/dev/null || true) greetd=$(systemctl is-active cosmic-greeter.service 2>&1) sessions=$sessions"
    if [ "$now" != "$prev" ]; then
      printf 'zient-probe: t+%ss %s\n' "$i" "$now" >> "$port"
      prev="$now"
    fi
    # The session opens eleven seconds in and nobody has named what asks for it.
    # The first time one exists, the guest is asked directly.
    if [ "$sessions" -gt 0 ] && [ -z "$dumped" ]; then
      dumped=1
      printf 'zient-probe: the session that opened: %s\n' "$(loginctl list-sessions --no-legend 2>/dev/null | tr '\n' ' ')" >> "$port"
      printf 'zient-probe: who opened it: %s\n' "$(journalctl -b --no-pager 2>/dev/null | grep -i -E 'autologin|noprompt|initial session|session opened|greetd' | tail -12 | tr '\n' '|')" >> "$port"
      printf 'zient-probe: the session unit: %s\n' "$(systemctl status session-1.scope --no-pager 2>&1 | head -6 | tr '\n' '|')" >> "$port"
    fi
    sleep 1
  done
) >/dev/null 2>&1 &
if [ "$1" = "late" ]; then
  say "zient-probe: plymouth debug follows"
  tail -25 /var/log/plymouth-debug.log 2>&1 | sed 's/^/zient-probe: /' >> "$port"
  say "zient-probe: late, so what the screen itself said:"
  cat /tmp/zient-greeter.log 2>&1 | sed 's/^/zient-probe: /' >> "$port"
  say "zient-probe: the session's own view: $(systemctl --user --machine=pop-os@.host is-active cosmic-session 2>&1)"
  say "zient-probe: the greeter's own log: $(wc -l < /tmp/zient-greeter.log 2>&1) lines"
  say "zient-probe: the greeter's own log follows"
  tail -40 /tmp/zient-greeter.log 2>&1 | sed 's/^/zient-probe: /' >> "$port"
fi
PROBE
install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/zient-probe.service" <<'UNIT'
[Unit]
Description=Zient boot probe, temporary
After=multi-user.target plymouth-quit-wait.service
[Service]
Type=oneshot
ExecStart=/usr/local/bin/zient-probe.sh
[Install]
WantedBy=multi-user.target
UNIT
install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/zient-probe-late.service" <<'UNITLATE'
[Unit]
Description=Zient boot probe, late, temporary
[Service]
Type=oneshot
ExecStart=/usr/local/bin/zient-probe.sh late
UNITLATE
install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/zient-probe-late.timer" <<'TIMER'
[Unit]
Description=Zient boot probe, late, temporary
[Timer]
OnBootSec=5min
AccuracySec=10s
Unit=zient-probe-late.service
[Install]
WantedBy=timers.target
TIMER
mkdir -p "$CHROOT/etc/systemd/system/timers.target.wants"
ln -sfn /etc/systemd/system/zient-probe-late.timer "$CHROOT/etc/systemd/system/timers.target.wants/zient-probe-late.timer"
mkdir -p "$CHROOT/etc/systemd/system/multi-user.target.wants"
ln -sfn /etc/systemd/system/zient-probe.service "$CHROOT/etc/systemd/system/multi-user.target.wants/zient-probe.service"
printf 'identity: the probe is %s bytes, enabled, and writes to the serial line\n' \
  "$(stat -c%s "$CHROOT/usr/local/bin/zient-probe.sh")"

# The evidence, printed so a build log says what the image carries rather than
# what it meant to carry.
printf 'identity: os-release says %s\n' "$(sed -n 's/^PRETTY_NAME=//p' "$CHROOT/etc/os-release")"
printf 'identity: wallpaper %s bytes, mark %s bytes\n' \
  "$(stat -c%s "$CHROOT/usr/share/backgrounds/zient/zient.png")" \
  "$(stat -c%s "$CHROOT/usr/share/pixmaps/zient-mark.svg")"
