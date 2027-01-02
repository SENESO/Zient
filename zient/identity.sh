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
ID_LIKE="ubuntu pop debian"
PRETTY_NAME="Zient 26.04 LTS"
VERSION_ID="26.04"
VERSION_CODENAME=resolute
HOME_URL="https://zient.os/"
SUPPORT_URL="https://zient.os/support"
BUG_REPORT_URL="https://zient.os/issues"
RELEASE

# The regression this line exists for, checked with apport's own code rather than
# with a grep for a token. apport builds the set {ID} plus every ID_LIKE token and
# answers apt_dpkg only when "debian" is in it. Ubuntu ships ID_LIKE=debian and Pop
# ships ID_LIKE="ubuntu debian"; we kept the parent's tokens and lost the one both
# of them carry, so on a Zient system apport could not name a package manager and a
# user whose game failed was shown "Please file a bug and provide /etc/os-release"
# instead of the reason their game failed. A grep for "debian" here would test our
# assumption, and the assumption is what was wrong - so the check runs apport.
if [ -x "$CHROOT/usr/bin/python3" ]; then
  apport_impl=$(chroot "$CHROOT" /usr/bin/env -i     PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin     python3 -c 'from apport.packaging_impl import determine_packaging_implementation as d; print(d())' 2>&1) || true
  case $apport_impl in
    apt_dpkg)
      printf 'identity: apport reads the package manager from this os-release: %s\n' "$apport_impl" ;;
    *ImportError*|*ModuleNotFoundError*)
      # An older apport has no such function. That is not a verdict on our
      # os-release, and saying it was would be the same mistake in the other
      # direction, so it says which it is.
      printf 'identity: this base'"'"'s apport has no determine_packaging_implementation, so its own reading of os-release was not exercised here\n' ;;
    *)
      printf 'identity: apport cannot read a package manager from this os-release, and a user whose program fails would be told to provide /etc/os-release instead of being told why it failed. apport'"'"'s own answer was: %s\n' "$apport_impl" >&2
      exit 1 ;;
  esac
else
  printf 'identity: no python3 in this chroot, so apport'"'"'s own reading of os-release was not exercised\n'
fi

echo "identity: mark"
install -Dm644 "$HERE/branding/zient-mark.svg" "$CHROOT/usr/share/pixmaps/zient-mark.svg"

echo "identity: utmp"
# login(1) writes a record of every session to /run/utmp, and when the file is
# not there it says so on the console instead: "i/o error: Error writing user
# zient (1000) to utmp file: ENOENT: No such file or directory" is on every frame
# of the login screen and on the live medium's console too, for user pop-os. It
# is not decoration - `who`, and the legacy half of loginctl, read that record -
# and it is cheap to end. /run is a tmpfs, so the file cannot be shipped: the
# rule that makes it has to be.
install -Dm644 /dev/stdin "$CHROOT/usr/lib/sysusers.d/zient-utmp.conf" <<'ZE_SYSUSERS'
g utmp 43
ZE_SYSUSERS
install -Dm644 /dev/stdin "$CHROOT/usr/lib/tmpfiles.d/zient-utmp.conf" <<'ZE_TMPFILES'
f /run/utmp 0664 root utmp -
ZE_TMPFILES
printf 'identity: /run/utmp is created by a tmpfiles rule, 0664 root:utmp\n'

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
# photographed on an installed system. Their start script ends with
# `exec cosmic-comp cosmic-greeter > /dev/null 2>&1`, so the greeter's own words
# are thrown away: a crash and a slow draw look identical from outside, which is
# what cost this work a week of nights. While this marker is in the tree the
# greeter's output goes to /tmp/zient-greeter.log, a watcher unit streams its
# errors to the serial port and reports greetd's restart count, and the boot half
# reads both off the installed disk. Remove the marker and the system ships
# exactly as theirs does.
if [ -e "$HERE/test/greeter-log" ]; then
  # Their start script throws the greeter's output away:
  #   exec cosmic-comp cosmic-greeter > /dev/null 2>&1
  # which is why run 56's journal has no words from our binary at all - not a
  # panic, not a warning, nothing. With this marker the output goes to
  # /var/log/zient-greeter.log - /var/log, not /tmp, because /tmp does not
  # survive the poweroff and run 120's greeter wrote there and vanished - and
  # the boot half reads that file off the disk.
  #
  # The greeter runs as the cosmic-greeter user and /var/log belongs to root, so
  # the files it writes are created with its ownership by a tmpfiles rule. Run
  # 163 photographed what happens without this: the start script's own fallback
  # line came out on the installed disk as
  #   /usr/bin/cosmic-greeter-start: 36: cannot create .log: Permission denied
  # and the one record of why the renderer changed was never written at all.
  install -Dm644 /dev/stdin "$CHROOT/usr/lib/tmpfiles.d/zient-greeter-logs.conf" <<'ZE_GREETER_LOGS'
# The greeter's own logs, created with the greeter's ownership. f+ creates the
# file if it is missing and fixes the mode and owner if it is not, so a disk
# built before this rule still gets them.
f+ /var/log/zient-greeter.log 0644 cosmic-greeter cosmic-greeter -
f+ /var/log/zient-greeter-fallback.log 0644 cosmic-greeter cosmic-greeter -
ZE_GREETER_LOGS
  printf 'identity: greeter logs are created with the greeter ownership by a tmpfiles rule\n'
  if [ -e "$CHROOT/usr/bin/cosmic-greeter-start" ]; then
    python3 - "$CHROOT/usr/bin/cosmic-greeter-start" <<'PYSTART'
import sys
path = sys.argv[1]
lines = []
for line in open(path).read().splitlines(True):
    # The script no longer uses exec: it runs the compositor as a child so that
    # it can hand the card over when the greeter is done. Either form is
    # rewritten to the logging one, without exec, so the hand-over still runs.
    if line.startswith('exec cosmic-comp') or line.startswith('cosmic-comp cosmic-greeter'):
        # plymouth is still up when greetd starts the greeter - run 119's watcher
        # printed "plymouth when greetd starts: inactive active" - and a
        # compositor that cannot become DRM master draws nothing. The fork's own
        # start script quits it, but this disk runs the start script out of Pop's
        # cosmic-greeter package, not ours, so the line is put here as well.
        if not any(l.startswith('plymouth --quit') for l in lines):
            lines.append('plymouth --quit > /dev/null 2>&1 || true\n')
        # Run 123 tried LIBSEAT_BACKEND=logind here and it is proven wrong:
        # "Backend 'logind' failed to open seat: No data available" and then
        # "cosmic_comp: Failed to acquire session". The default path is kept.
        # Run 122's greeter also said "Unable to parse your locale:
        # ParserError(InvalidLanguage)" - a session with no locale at all. One
        # line, and it is not the seat, so it is fixed here and nothing else is.
        if not any(l.startswith('export LANG=') for l in lines):
            lines.append('export LANG=C.UTF-8\n')
        # Zient: one attempt on the renderer Mesa picks, and if that attempt
        # dies of SIGSEGV, a second attempt on the reference rasteriser for the
        # rest of this boot. Run 153 measured why: about eighty greeter exits in
        # ten minutes on llvmpipe, seventy-nine of them SIGSEGV, against two
        # starts and no SIGSEGV with GALLIUM_DRIVER=softpipe on the same disk.
        # Keyed on the failure, not on the hardware: the machine that crashes has
        # /dev/dri/renderD128, so no path on this base says "no GPU", and a
        # machine whose driver loads but whose 3D fails at run time would slip
        # past any such test. A machine where llvmpipe works never meets the
        # condition, so it never sees the fallback.
        lines.append(
            'zient_fallback=/run/cosmic-greeter/zient-softpipe\n'
            'zient_greeter() {\n'
            '  if [ "$1" = softpipe ]; then\n'
            '    GALLIUM_DRIVER=softpipe RUST_LOG=${RUST_LOG:-info} cosmic-comp cosmic-greeter'
            ' >> /var/log/zient-greeter.log 2>&1\n'
            '  else\n'
            '    RUST_LOG=${RUST_LOG:-info} cosmic-comp cosmic-greeter'
            ' >> /var/log/zient-greeter.log 2>&1\n'
            '  fi\n'
            '}\n'
            'mkdir -p /run/cosmic-greeter 2>/dev/null || true\n'
            'if [ -e "$zient_fallback" ]; then\n'
            '  echo "--- zient: softpipe was chosen earlier this boot"'
            ' >> /var/log/zient-greeter.log\n'
            '  zient_greeter softpipe\n'
            'else\n'
            '  zient_greeter default\n'
            '  zient_rc=$?\n'
            '  if [ "$zient_rc" -eq 139 ]; then\n'
            '    : > "$zient_fallback" 2>/dev/null || true\n'
            '    echo "--- zient: the greeter exited rc=139 (SIGSEGV) on the renderer Mesa chose;'
            ' this boot now uses GALLIUM_DRIVER=softpipe" >> /var/log/zient-greeter.log\n'
            # The greeter log is truncated in the middle of a boot - run 158's
            # copy began mid-line - so the one line that records why the
            # fallback happened is kept in its own file, appended, which nothing
            # else writes to and nothing rotates away.
            '    echo "$(date -Is) rc=139 on the renderer Mesa chose; this boot now uses GALLIUM_DRIVER=softpipe"'
            ' >> /var/log/zient-greeter-fallback.log\n'
            '    zient_greeter softpipe\n'
            '    echo "--- zient: the softpipe attempt exited rc=$?"'
            ' >> /var/log/zient-greeter.log\n'
            '  fi\n'
            'fi\n'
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
  # Nothing here touches greetd's config any more. Commenting out its
  # [initial_session] did hold the live medium at the login screen, and it also
  # stopped the installer from ever starting, which is the opposite of what the
  # install run needs. The screen is photographed on the installed system now.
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
say "zient-watch: greetd config: $(tr '\n' '|' < /etc/greetd/cosmic-greeter.toml 2>&1)"
say "zient-watch: plymouth when greetd starts: $(systemctl is-active plymouth-quit-wait.service plymouth-start.service 2>&1 | tr '\n' ' ')"
# This run's one attempt, labelled so a line can be traced to the change that
# produced it: the greeter's compositor is started with LIBSEAT_BACKEND=logind
# and LANG=C.UTF-8 in its environment. Everything below is that run's evidence.
say "zient-watch: this run's attempt: seatd enabled only if the disk carries it, LANG=C.UTF-8 in the greeter's environment, and the greeter's environment read from logind's own session leader"
# What greetd hands the greeter decides whether libseat can find its session, so
# its unit and its own configuration are printed here rather than assumed.
say "zient-watch: greetd unit env: $(systemctl show greetd -p Environment -p EnvironmentFile -p User --value 2>&1 | tr '\n' ' ')"
say "zient-watch: greetd config files: $(ls -l /etc/greetd 2>&1 | tr '\n' '|')"
# The question that decides the login screen, asked from greetd's own side before
# anything about seats or DRM is worth reading again: greetd is up, its units
# exist, and no session is ever created for the greeter. So print what greetd is
# told to run, whether that program is on this disk with its permissions, what it
# says when it is run by hand, and greetd's own journal for the boot - a wrong
# command path or argument is a one-line answer and three days of compositor work
# would have been chasing its shadow.
say "zient-watch: greetd journal, this boot: $(journalctl -b -u greetd --no-pager -o cat 2>&1 | tr '\n' '|' | cut -c1-2000)"
greetd_cmd=$(sed -n 's/^command *= *"\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' /etc/greetd/cosmic-greeter.toml 2>/dev/null | sed -n '1,1p')
say "zient-watch: greetd command: ${greetd_cmd:-none}"
if [ -n "$greetd_cmd" ]; then
  greetd_bin=${greetd_cmd%% *}
  say "zient-watch: greetd command on disk: $(ls -l "$greetd_bin" 2>&1)"
fi
# The utmp line on the console frame is login(1) failing to record a session for
# the autologin user, not greetd, so it is kept as evidence and not led with.
say "zient-watch: utmp: $(ls -l /run/utmp /var/log/wtmp /var/log/btmp 2>&1 | tr '\n' '|')"
say "zient-watch: utmp tmpfiles rules: $(grep -rl utmp /usr/lib/tmpfiles.d /etc/tmpfiles.d 2>/dev/null | tr '\n' ' ')"
say "zient-watch: systemd-tmpfiles-setup: $(systemctl show -p ActiveState -p Result systemd-tmpfiles-setup.service 2>&1 | tr '\n' ' ')"
# Run 61's watcher printed the greeter's log at the end of a five-minute window,
# and the greeter restarts often enough that a restart took the watcher with it:
# runs 63 and 64 published no log dump at all. This watcher is its own unit, so a
# restart of the greeter cannot kill it, and it streams: every error or warning
# line the greeter writes goes to the serial port as it is written, and the
# service's restart count is printed every time it changes.
(
  tail -n 0 -F /var/log/zient-greeter.log 2>/dev/null \
    | grep --line-buffered -E 'ERROR|WARN|panicked|FATAL' \
    | cut -c1-200 \
    | while IFS= read -r line; do printf 'zient-watch: log: %s\n' "$line" >> "$port"; done
) >/dev/null 2>&1 &
(
  prev_restarts=""
  prev_sessions=""
  for i in $(seq 1 900); do
    restarts=$(systemctl show -p NRestarts --value cosmic-greeter.service 2>/dev/null)
    sessions=$(loginctl list-sessions --no-legend 2>/dev/null | wc -l)
    # Run greetd's own command by hand only after the frame window, and label it
    # so nobody can mistake a greeter it starts for one greetd started: if this
    # run produced a greeter after t+660s, that greeter is ours, not the boot's.
    if [ "$i" -eq 660 ] && [ -n "${greetd_cmd:-}" ] && [ "${greetd_manual_done:-}" != "1" ]; then
      greetd_manual_done=1
      # Run 154's rc=101 was this line, not the greeter: the command ran from the
      # watcher with no HOME and no XDG_RUNTIME_DIR, and cosmic-greeter panics on
      # a missing runtime dir ("RuntimeDirNotSet", src/lib.rs:313). It also wrote
      # a start and an exit into the greeter's log that looked like greetd's. So
      # the hand-run now carries the greeter user's environment and brackets
      # itself in the log, so a tally can leave it out.
      greeter_home=$(getent passwd cosmic-greeter | cut -d: -f6)
      greeter_uid=$(id -u cosmic-greeter 2>/dev/null || echo 984)
      printf -- '--- zient-watch: hand-run of the greeter command begins (not a greetd start)\n' >> /var/log/zient-greeter.log 2>/dev/null || true
      greetd_out=$(timeout 20 env HOME="${greeter_home:-/var/lib/cosmic-greeter}" \
        XDG_RUNTIME_DIR="/run/user/$greeter_uid" sh -c "$greetd_cmd" 2>&1); greetd_rc=$?
      printf -- '--- zient-watch: hand-run of the greeter command ended rc=%s (not a greetd start)\n' \
        "$greetd_rc" >> /var/log/zient-greeter.log 2>/dev/null || true
      printf 'zient-watch: AFTER THE FRAMES, greetd command run by hand: rc=%s %s\n' \
        "$greetd_rc" "$(printf '%s' "$greetd_out" | tr '\n' '|' | cut -c1-1200)" >> "$port"
    fi
    if [ "$restarts" != "$prev_restarts" ]; then
      printf 'zient-watch: t+%ss greetd restarts=%s sessions=%s comp=%s app=%s\n' \
        "$i" "$restarts" "$sessions" "$(pgrep -c cosmic-comp 2>/dev/null || echo 0)" \
        "$(pgrep -c cosmic-greeter 2>/dev/null || echo 0)" >> "$port"
      prev_restarts=$restarts
    elif [ "$sessions" != "$prev_sessions" ]; then
      printf 'zient-watch: t+%ss sessions=%s (%s)\n' "$i" "$sessions" \
        "$(loginctl list-sessions --no-legend 2>/dev/null | tr '\n' '|')" >> "$port"
      prev_sessions=$sessions
    fi
    # A frame is only readable beside the seat. The screens alternate between the
    # wallpaper and a console, which is a VT being taken away and given back, and
    # nothing so far has said who held it at the second a picture was taken. So
    # the seat, the active VT and the greeter's own session are printed on the
    # same one-second cadence the frames are taken at, then every ten seconds.
    if [ "$i" -le 60 ] || [ $((i % 10)) -eq 0 ]; then
      printf 'zient-watch: t+%ss seat: vt-active=%s seat0=%s greeter=%s\n' "$i" \
        "$(cat /sys/class/tty/tty0/active 2>/dev/null)" \
        "$(loginctl seat-status seat0 2>&1 | tr -s ' \n' ' ' | cut -c1-300)" \
        "$(loginctl show-session "$(loginctl list-sessions --no-legend 2>/dev/null | awk '$3=="cosmic-greeter"{print $1; exit}')" -p VTNr -p Active -p State -p Class 2>&1 | tr '\n' ' ')" >> "$port"
      # Which process is actually painting, and where it lives. The two answers
      # lead to completely different fixes: if the compositor holding the output is
      # the greeter session's, the greeter UI failed to connect or to commit a
      # surface; if it is the user session's after the autologin, the greeter had
      # already exited and the frame is of the wrong session entirely.
      printf 'zient-watch: t+%ss painting: comps=%s ui=%s card0=%s\n' "$i" \
        "$(pgrep -ax cosmic-comp 2>/dev/null | tr '\n' '|')" \
        "$(pgrep -af 'cosmic-greeter' 2>/dev/null | tr '\n' '|')" \
        "$(if command -v fuser > /dev/null 2>&1; then fuser /dev/dri/card0 2>&1 | tr '\n' '|'; else echo '(no fuser)'; fi)" >> "$port"
      printf 'zient-watch: t+%ss where each one lives: %s\n' "$i" \
        "$(for p in $(pgrep -x cosmic-comp 2>/dev/null) $(pgrep -f cosmic-greeter 2>/dev/null); do printf '%s=%s wchan=%s state=%s; ' "$p" "$(cut -d: -f3 /proc/$p/cgroup 2>/dev/null)" "$(cat /proc/$p/wchan 2>/dev/null)" "$(awk '/^State:/{print $2}' /proc/$p/status 2>/dev/null)"; done)" >> "$port"
      if command -v ss > /dev/null 2>&1; then
        printf 'zient-watch: t+%ss wayland peers: %s\n' "$i" \
          "$(ss -xp 2>/dev/null | grep -c 'wayland' || true)" >> "$port"
      fi
    fi
    if [ "$i" = "20" ]; then
      printf 'zient-watch: seat at t+20s: %s\n' "$(loginctl show-session 1 -p Active -p State -p VTNr -p Class -p Type 2>&1 | tr '\n' ' ')" >> "$port"
      printf 'zient-watch: master at t+20s: %s\n' "$(grep -c 'Unable to become drm master' /var/log/zient-greeter.log 2>/dev/null || echo 0)" >> "$port"
    fi
    # Run 119 left the card question open: the frames showed a wallpaper and the
    # journal said the compositor could not become DRM master, but nothing said
    # who was holding /dev/dri/card0 while the greeter was up. These lines name
    # the holders, the greeter's own session, and the greeter's last words, at
    # four points in the boot rather than once.
    case "$i" in 20|60|120|180|240)
      printf 'zient-watch: t+%ss card0 holders: %s\n' "$i" \
        "$(fuser -v /dev/dri/card0 2>&1 | tr '\n' '|')" >> "$port"
      # Run 122: libseat could not open the tty for the greeter. These four lines
      # are what tell whether that is the greeter user's groups, the device
      # permissions, a seatd that is not running, or the session logind gave us.
      printf 'zient-watch: t+%ss greeter user: %s\n' "$i" \
        "$(id cosmic-greeter 2>&1 | tr '\n' '|')" >> "$port"
      printf 'zient-watch: t+%ss devices: %s\n' "$i" \
        "$(ls -l /dev/dri/card0 /dev/tty0 2>&1 | tr '\n' '|')" >> "$port"
      printf 'zient-watch: t+%ss seatd: %s\n' "$i" \
        "$(systemctl is-active seatd seatd-libseat 2>&1 | tr '\n' ' ')" >> "$port"
      printf 'zient-watch: t+%ss sysusers: %s\n' "$i" \
        "$(systemctl is-active systemd-sysusers.service 2>&1 | tr '\n' ' ')" >> "$port"
      printf 'zient-watch: t+%ss seatd socket: %s\n' "$i" \
        "$(ls -l /run/seatd.sock 2>&1 | tr '\n' '|')" >> "$port"
      printf 'zient-watch: t+%ss seatd installed: %s\n' "$i" \
        "$(dpkg -l seatd 2>&1 | tail -n 2 | tr '\n' '|'; ls -l /usr/lib/systemd/system/seatd.service /lib/systemd/system/seatd.service 2>&1 | tr '\n' '|')" >> "$port"
      # Run 124's capture read a process that was already dead. The session's
      # leader is named by logind, so its environment is read even when the
      # compositor has exited - and that is where XDG_SESSION_ID lives, which is
      # the one thing the logind backend needs and could not find.
      # Run 125 filtered the session list on column 5 being the class, and in that
      # listing column 5 is the leader, so the leader came back empty and the
      # environment was read from /proc//environ. The session is found by its user
      # now and the leader is taken from logind itself.
      greeter_session=$(loginctl list-sessions --no-legend 2>/dev/null | awk '$3=="cosmic-greeter" {print $1; exit}')
      leader=$(loginctl show-session "$greeter_session" -p Leader --value 2>/dev/null)
      printf 'zient-watch: t+%ss greeter env (leader %s): %s\n' "$i" "$leader" \
        "$(tr '\0' '\n' < "/proc/$leader/environ" 2>/dev/null | grep -E 'SEATD|XDG_SESSION_ID|XDG_RUNTIME_DIR|LIBSEAT|LANG' | tr '\n' '|')" >> "$port"
      # libseat's logind backend resolves its session with sd_pid_get_session,
      # which reads the cgroup. A perfect logind session and "No data available"
      # from libseat is what a process outside that session's scope looks like, so
      # the cgroup of the greeter, of greetd, and the session's own scope are
      # printed here.
      # Run 126: pgrep by name found nothing, and the unit is not called greetd.
      # The greeter's processes are found by owner now, and the unit name is
      # printed rather than assumed.
      greeter_pid=$(for p in /proc/[0-9]*; do [ "$(stat -c %U "$p" 2>/dev/null)" = cosmic-greeter ] && echo "${p#/proc/}"; done | head -n 1)
      greetd_pid=$(systemctl show -p MainPID --value "$(systemctl list-units --type=service --no-legend 2>/dev/null | awk '/greetd/{print $1; exit}')" 2>/dev/null)
      printf 'zient-watch: t+%ss cgroups: greeter=%s cgroup=%s greetd=%s cgroup=%s\n' "$i" \
        "${greeter_pid:-none}" "$(cat "/proc/${greeter_pid:-0}/cgroup" 2>/dev/null | tr '\n' '|')" \
        "${greetd_pid:-none}" "$(cat "/proc/${greetd_pid:-0}/cgroup" 2>/dev/null | tr '\n' '|')" >> "$port"
      printf 'zient-watch: t+%ss session scope: %s\n' "$i" \
        "$(systemctl status "session-${greeter_session}.scope" --no-pager -n 0 2>&1 | head -n 4 | tr '\n' '|')" >> "$port"
      # Run 126 found a session with no scope. loginctl's own view of it - scope,
      # cgroup, leader - is what says whether the session was registered without
      # one, and greetd's real unit name is printed with it.
      printf 'zient-watch: t+%ss session status: %s\n' "$i" \
        "$(loginctl session-status "$greeter_session" 2>&1 | tr '\n' '|' | cut -c1-600)" >> "$port"
      printf 'zient-watch: t+%ss session fields: %s\n' "$i" \
        "$(loginctl show-session "$greeter_session" 2>&1 | tr '\n' ' ')" >> "$port"
      # Run 126: no scope for the session libseat is told to use. pam_systemd is
      # what creates session-N.scope, so greetd's own PAM file is printed in full
      # and the module is looked for in it rather than assumed.
      printf 'zient-watch: t+%ss pam greetd: %s\n' "$i" \
        "$(tr '\n' '|' < /etc/pam.d/greetd 2>&1)" >> "$port"
      printf 'zient-watch: t+%ss pam systemd: %s\n' "$i" \
        "$(grep -l pam_systemd /etc/pam.d/greetd /etc/pam.d/common-session 2>/dev/null | tr '\n' ' '; grep -c pam_systemd /etc/pam.d/common-session 2>/dev/null | sed 's/^/common-session matches: /')" >> "$port"
      printf 'zient-watch: t+%ss uid984 cgroups: %s\n' "$i" \
        "$(for p in /proc/[0-9]*; do [ "$(stat -c %U "$p" 2>/dev/null)" = cosmic-greeter ] || continue; printf '%s=%s ' "${p#/proc/}" "$(cat "$p/cgroup" 2>/dev/null | tr '\n' ',' )"; done)" >> "$port"
      printf 'zient-watch: t+%ss greetd units: %s\n' "$i" \
        "$(systemctl list-units --type=service --no-legend 2>/dev/null | awk '/greet/{print $1}' | tr '\n' ' ')" >> "$port"
      # The question is what the greeter user can open, so these are asked as
      # the greeter user, not from this root shell.
      printf 'zient-watch: t+%ss as greeter: %s\n' "$i" \
        "$(runuser -u cosmic-greeter -- sh -c 'id; ls -l /dev/tty0 /dev/dri/card0 2>&1; for d in /dev/tty0 /dev/dri/card0; do if [ -r "$d" ]; then echo "$d readable"; else echo "$d NOT readable"; fi; if [ -w "$d" ]; then echo "$d writable"; else echo "$d NOT writable"; fi; done' 2>&1 | tr '\n' '|')" >> "$port"
      printf 'zient-watch: t+%ss greeter session: %s\n' "$i" \
        "$(loginctl show-session "$(loginctl list-sessions --no-legend 2>/dev/null | awk '$3=="cosmic-greeter"{print $1; exit}')" -p Class -p Type -p Active -p State -p VTNr -p TTY -p Remote 2>&1 | tr '\n' ' ')" >> "$port"
      printf 'zient-watch: t+%ss compositors: %s\n' "$i" \
        "$(pgrep -a cosmic-comp 2>/dev/null | tr '\n' '|')" >> "$port"
      printf 'zient-watch: t+%ss greeter log tail: %s\n' "$i" \
        "$(tail -n 3 /var/log/zient-greeter.log 2>/dev/null | tr '\n' '|')" >> "$port"
    esac
    sleep 1
  done
) >/dev/null 2>&1 &
exit 0
WATCH
  install -Dm644 /dev/stdin "$CHROOT/etc/systemd/system/zient-watch.service" <<'WATCHUNIT'
[Unit]
Description=Zient greeter watch, temporary
DefaultDependencies=no
After=local-fs.target
Before=cosmic-greeter.service
[Service]
Type=simple
# The script backgrounds its loops and exits 0, and systemd then treats the unit
# as finished and kills what is left in its cgroup. That is why run 119 and run
# 120 have no t+20s line and no card0 line on the serial port: the loop never
# ran. KillMode=process kills only the script, so the loops keep writing.
KillMode=process
ExecStart=/usr/local/bin/zient-watch.sh
[Install]
WantedBy=basic.target
WATCHUNIT
  # Run 123 named the fault: as the greeter user /dev/dri/card0 is readable and
  # writable but /dev/tty0 is not, and libseat's builtin path tries to manage the
  # VT itself - "Could not open tty0 to update VT: Permission denied" - so the
  # compositor never becomes DRM master. seatd is on this disk and inactive; it
  # exists so that a non-root compositor never touches the tty, the daemon does
  # it over a socket. Enabled here.
  # Run 124 linked seatd into the wants directory and seatd was still inactive
  # with no socket, so the disk may not carry it at all. The unit is looked for
  # before it is enabled, and which case this is gets printed.
  seatd_unit=""
  for candidate in /usr/lib/systemd/system/seatd.service /lib/systemd/system/seatd.service; do
    if [ -e "$CHROOT$candidate" ]; then seatd_unit="$candidate"; break; fi
  done
  if [ -n "$seatd_unit" ]; then
    mkdir -p "$CHROOT/etc/systemd/system/multi-user.target.wants"
    ln -sf "$seatd_unit" "$CHROOT/etc/systemd/system/multi-user.target.wants/seatd.service"
    printf 'identity: seatd enabled from %s, so the greeter never has to open the tty itself\n' "$seatd_unit"
  else
    printf 'identity: this disk has no seatd.service at all, so nothing was enabled; libseat will use its built-in path\n'
  fi
  mkdir -p "$CHROOT/etc/systemd/system/basic.target.wants"
  ln -sf /etc/systemd/system/zient-watch.service \
    "$CHROOT/etc/systemd/system/basic.target.wants/zient-watch.service"
  printf 'identity: the watcher is ordered before the greeter and prints what it finds\n'
fi
# The same facts on both systems, printed to the serial port, so the live
# medium and the installed disk can be diffed instead of described.
if [ -e "$HERE/ci/facts.sh" ]; then
  install -Dm755 "$HERE/ci/facts.sh" "$CHROOT/usr/local/bin/zient-facts.sh"
  mkdir -p "$CHROOT/etc/systemd/system/multi-user.target.wants"
  printf '%s\n' \
    '[Unit]' \
    'Description=Zient facts on the serial port' \
    'After=multi-user.target greetd.service cosmic-greeter.service' \
    '[Service]' \
    'Type=oneshot' \
    'RemainAfterExit=yes' \
    'ExecStart=/usr/local/bin/zient-facts.sh' \
    '[Install]' \
    'WantedBy=multi-user.target' \
    > "$CHROOT/etc/systemd/system/zient-facts.service"
  ln -sf /etc/systemd/system/zient-facts.service \
    "$CHROOT/etc/systemd/system/multi-user.target.wants/zient-facts.service"
  printf 'identity: the facts script is on the medium and runs at multi-user\n'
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
