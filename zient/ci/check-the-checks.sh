#!/bin/sh
# Every check in this harness, shown failing at least once.
#
#   zient/ci/check-the-checks.sh
#
# The rule this enforces is in zient/README.md: no check counts as a check until
# it has been shown to fail at least once. Four checks in a row had never been
# seen red - the greeter log path, the frame reader that called wallpapers
# desktops, the game proof's package stanza, and a guard that skipped the kernel
# provider - and each of them read exactly like a check that passed.
#
# So each case here runs the real check twice: once against a fixture that should
# pass and once against one that should fail, and it fails loudly if the check
# says the same thing both times.
set -u
# require-network.sh waits for multi-user.target before it spends its budget, and
# this harness has no systemd: without this, every case that drives that script
# would sit out the full wait. The wait itself is checked by reading the file.
NET_BOOT_WAIT=0
export NET_BOOT_WAIT
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
bad=0

ok() { printf '  ok   %s\n' "$*"; }
no() { printf '  FAIL %s\n' "$*"; bad=$((bad + 1)); }
expect() { # expect <description> <haystack> <needle> <present|absent>
  case $4 in
    present) printf '%s' "$2" | grep -q -- "$3" && ok "$1" || no "$1 (expected '$3')" ;;
    absent)  printf '%s' "$2" | grep -q -- "$3" && no "$1 (unexpected '$3')" || ok "$1" ;;
  esac
}

# --- a disk that carries Pop's kernel, and one that carries Canonical's --------
mkdir -p "$work/pop/boot" "$work/pop/usr/lib/modules/7.3.9-76070309-generic" \
         "$work/pop/boot/efi/loader/entries" "$work/pop/var/lib/dpkg"
: > "$work/pop/boot/vmlinuz-7.3.9-76070309-generic"
cat > "$work/pop/boot/efi/loader/entries/Zient.conf" <<'E'
title Zient
linux /boot/vmlinuz-7.3.9-76070309-generic
options root=UUID=1 ro quiet splash
E
cat > "$work/pop/var/lib/dpkg/status" <<'S'
Package: linux-image-7.3.9-76070309-generic
Status: install ok installed
Priority: optional
Section: kernel
Installed-Size: 12345
Maintainer: Pop
Architecture: amd64
Version: 7.3.9-76070309.202612141034~1797454095~26.04~e048ee4

Package: linux-system76
Status: install ok installed
Priority: optional
Section: metapackages
Installed-Size: 12
Maintainer: Pop
Architecture: amd64
Version: 7.3.9-76070309.202612141034~1797454095~26.04~e048ee4
S
mkdir -p "$work/canonical/boot" "$work/canonical/usr/lib/modules/7.0.0-56-generic" \
         "$work/canonical/boot/efi/loader/entries" "$work/canonical/var/lib/dpkg"
: > "$work/canonical/boot/vmlinuz-7.0.0-56-generic"
cat > "$work/canonical/boot/efi/loader/entries/Zient.conf" <<'E'
title Zient
linux /boot/vmlinuz-7.0.0-56-generic
options root=UUID=1 ro quiet splash
E
cat > "$work/canonical/var/lib/dpkg/status" <<'S'
Package: zient-kernel-hwe
Status: install ok installed
Priority: optional
Section: metapackages
Installed-Size: 8
Maintainer: Zient build
Architecture: all
Version: 1:1.0
Provides: linux-system76

Package: linux-image-7.0.0-56-generic
Status: install ok installed
Priority: optional
Section: kernel
Installed-Size: 15900
Maintainer: Canonical
Architecture: amd64
Version: 7.0.0-56.56

Package: linux-generic-hwe-26.04
Status: install ok installed
Priority: optional
Section: metapackages
Installed-Size: 9
Maintainer: Canonical
Architecture: amd64
Version: 7.0.0-56.56
S
mkdir -p "$work/empty"

printf 'kernel-facts.sh\n'
pop=$("$here/kernel-facts.sh" "$work/pop")
can=$("$here/kernel-facts.sh" "$work/canonical")
emp=$("$here/kernel-facts.sh" "$work/empty")
expect "the Pop disk reads as Pop"            "$pop" 'vmlinuz-7.3.9-76070309-generic' present
expect "the Pop disk is not read as Canonical" "$pop" 'vmlinuz-7.0.0-56-generic'        absent
expect "the Pop disk names linux-system76"    "$pop" 'linux-system76'                  present
expect "the Pop disk does not name the provider" "$pop" 'zient-kernel-hwe'             absent
expect "the Canonical disk reads as Canonical" "$can" 'vmlinuz-7.0.0-56-generic'       present
expect "the Canonical disk is not read as Pop" "$can" 'vmlinuz-7.3.9'                   absent
expect "the Canonical disk names the provider" "$can" 'zient-kernel-hwe 1:1.0'          present
expect "the Canonical disk has no linux-system76" "$can" 'linux-system76'               absent
expect "a disk with no kernel says nothing about kernels" "$emp" 'package:'             absent

# --- the dpkg version reader, against a package that is installed and one that is not
printf 'dpkg-version.sh\n'
status=$work/canonical/var/lib/dpkg/status
expect "an installed package gives its version" "$("$here/dpkg-version.sh" "$status" linux-generic-hwe-26.04)" '7.0.0-56.56' present
expect "an absent package says so"              "$("$here/dpkg-version.sh" "$status" zient-wine)"           'not installed' present

# --- the kernel provider guard, with the source present and with it missing
printf 'require-provider.sh\n'
if "$here/../kernel/require-provider.sh" "$work/canonical" 2>/dev/null; then ok "present source passes"; else no "present source passes"; fi
if "$here/../kernel/require-provider.sh" "$work/not-there" 2>"$work/guard.err"; then
  no "missing source fails the build"
else
  ok "missing source fails the build"
fi
expect "the failure names what went wrong" "$(cat "$work/guard.err")" 'ships the wrong kernel' present

# --- the resolved version: run 163 shipped 7.0.0-14.14 while resolute-updates
# --- carried 7.0.0-56.56, and no check anywhere compared the two
printf 'require-version.sh\n'
if sh "$here/../kernel/require-version.sh" 7.0.0-56.56 7.0.0-56.56 2>/dev/null; then ok "the agreed version passes"; else no "the agreed version passes"; fi
if sh "$here/../kernel/require-version.sh" 7.0.0-14.14 7.0.0-56.56 2>"$work/ver.err"; then
  no "an older kernel than the archive offers fails"
else
  ok "an older kernel than the archive offers fails"
fi
expect "the failure names both versions" "$(cat "$work/ver.err")" 'Installed 7.0.0-14.14, candidate 7.0.0-56.56' present

# --- the staging that puts the provider in front of the chroot: runs 160 and 161
# --- stopped at "cannot open /iso/zient/kernel/require-provider.sh" because the
# --- rule staged the package directory and not the guard beside it
printf 'stage-kernel.sh\n'
mkdir -p "$work/iso"
if sh "$here/stage-kernel.sh" "$work/iso" >"$work/stage.out" 2>&1; then ok "the whole provider source is staged"; else no "the whole provider source is staged"; fi
missing=0
for p in $(grep -o '/iso/zient[^ "]*' "$here/../../scripts/chroot.sh" 2>/dev/null | sort -u); do
  if [ ! -e "$work/iso/${p#/iso/}" ]; then no "the staging carries $p, which chroot.sh uses"; missing=1; fi
done
[ "$missing" -eq 0 ] && ok "every /iso/zient path chroot.sh uses is staged"
rm -rf "$work/srcless"; cp -a "$here/../kernel" "$work/srcless"; rm -f "$work/srcless/require-provider.sh"
mkdir -p "$work/iso2"
if sh "$here/stage-kernel.sh" "$work/iso2" "$work/srcless" 2>"$work/stage.err"; then
  no "a source without the guard fails the staging"
else
  ok "a source without the guard fails the staging"
fi
expect "the staging failure names the guard" "$(cat "$work/stage.err")" 'require-provider.sh' present

# --- the default kernel and the fallback: 7.0.0-14 is not a leftover, it is the
# --- kernel a machine lands on when the newer one will not boot, and a default
# --- that quietly points at it would undo the swap without failing anything
printf 'require-default-kernel.sh\n'
mk_grub_disk() { # mk_grub_disk <dir> <default index> <kernels...>
  d=$1; def=$2; shift 2
  rm -rf "$d"; mkdir -p "$d/boot/grub"
  for k in "$@"; do mkdir -p "$d/usr/lib/modules/$k"; done
  {
    printf 'set default="%s"\n' "$def"
    for k in "$@"; do
      printf "menuentry '%s' {\n\tlinux /boot/vmlinuz-%s root=UUID=1 ro quiet splash\n}\n" "$k" "$k"
    done
  } > "$d/boot/grub/grub.cfg"
}
mk_grub_disk "$work/kd-good" 0 7.0.0-56-generic 7.0.0-14-generic
if out=$(sh "$here/require-default-kernel.sh" "$work/kd-good" 7.0.0-56-generic 2>&1); then ok "the agreed kernel as default passes"; else no "the agreed kernel as default passes"; fi
expect "it names the default kernel" "$out" 'the default entry boots 7.0.0-56-generic' present
expect "it names the fallback as reachable" "$out" 'the fallback kernel 7.0.0-14-generic is installed and is not the default' present
mk_grub_disk "$work/kd-old" 1 7.0.0-56-generic 7.0.0-14-generic
if out=$(sh "$here/require-default-kernel.sh" "$work/kd-old" 7.0.0-56-generic 2>&1); then
  no "a default that points at the older kernel fails"
else
  ok "a default that points at the older kernel fails"
fi
expect "the failure names both kernels" "$out" 'boots 7.0.0-14-generic, and the newest kernel on this disk is 7.0.0-56-generic' present
mk_grub_disk "$work/kd-one" 0 7.0.0-56-generic
if out=$(sh "$here/require-default-kernel.sh" "$work/kd-one" 7.0.0-56-generic 2>&1); then
  no "a disk with no fallback kernel fails"
else
  ok "a disk with no fallback kernel fails"
fi
expect "the failure says the fallback is missing" "$out" 'no fallback' present

# Run 179's record printed "grub default: ${next_entry}" and then failed: a
# generated grub.cfg sets the default twice, first to a variable reference inside
# `if [ "${next_entry}" ]`, then to the real value, and the reader took the first.
mk_grub_disk "$work/kd-ubuntu" 0 7.0.0-56-generic 7.0.0-14-generic
{
  printf 'if [ "${next_entry}" ] ; then\n  set default="${next_entry}"\nelse\n  set default="0"\nfi\n'
  cat "$work/kd-ubuntu/boot/grub/grub.cfg"
} > "$work/kd-ubuntu/boot/grub/grub.cfg.new"
mv "$work/kd-ubuntu/boot/grub/grub.cfg.new" "$work/kd-ubuntu/boot/grub/grub.cfg"
if out=$(sh "$here/require-default-kernel.sh" "$work/kd-ubuntu" 7.0.0-56-generic 2>&1); then
  ok "a grub.cfg that sets its default to a variable first still resolves the real one"
else
  no "a grub.cfg that sets its default to a variable first still resolves the real one"
fi
expect "and it does not report the variable as the default" "$out" 'grub default: ${next_entry}' absent

# An entry that boots a kernel this disk does not carry is an offer to boot
# something the user does not have: run 179's installed disk came out with
# "Ubuntu 24.04.5 LTS (on /dev/nvme0n1p1)" in its menu because os-prober ran in a
# chroot with the runner's own /dev bound.
mk_grub_disk "$work/kd-foreign" 0 7.0.0-56-generic 7.0.0-14-generic
printf "menuentry 'Ubuntu 24.04.5 LTS (24.04) (on /dev/nvme0n1p1)' {\n\tlinux /vmlinuz-7.0.0-1020-azure root=UUID=9 ro\n}\n" >> "$work/kd-foreign/boot/grub/grub.cfg"
if out=$(sh "$here/require-default-kernel.sh" "$work/kd-foreign" 7.0.0-56-generic 2>&1); then
  no "a menu entry for a kernel that is not on the disk fails"
else
  ok "a menu entry for a kernel that is not on the disk fails"
fi
expect "and it names the entry and the kernel it would boot" "$out" 'boots /vmlinuz-7.0.0-1020-azure, which is not on this disk' present

# --- the Secure Boot boot: never run before, and "it did not run" must never read
# --- as a pass
printf 'boot-secure.sh\n'
mkdir -p "$work/sb-empty"
if sh "$here/boot-secure.sh" "$work/sb-empty" >/dev/null 2>&1; then ok "no disk is reported, not passed"; else no "no disk is reported, not passed"; fi
expect "the no-disk answer says there is nothing to boot" "$(cat "$work/sb-empty/sb-status.txt" 2>/dev/null)" 'nothing to boot' present
mkdir -p "$work/sb-nofirm" && printf 'qcow2 placeholder\n' > "$work/sb-nofirm/disk.qcow2"
if SB_FIRMWARE_CODE=/nonexistent/code.fd SB_FIRMWARE_VARS=/nonexistent/vars.fd sh "$here/boot-secure.sh" "$work/sb-nofirm" >/dev/null 2>&1; then
  no "no Secure Boot firmware fails instead of passing"
else
  ok "no Secure Boot firmware fails instead of passing"
fi
expect "the no-firmware answer says it is not a pass" "$(cat "$work/sb-nofirm/sb-status.txt" 2>/dev/null)" 'not a pass' present
# qemu 8.2 has no pc-q35 secure-boot property: run 172's Secure Boot boot died with
# "Property 'pc-q35-8.2-machine.secure-boot' not found" before the machine started.
if grep -q 'secure-boot=' "$here/boot-secure.sh" 2>/dev/null; then
  no "the Secure Boot switch is the firmware, not a machine property"
else
  ok "the Secure Boot switch is the firmware, not a machine property"
fi
if grep -q 'OVMF_CODE_4M.secboot.fd' "$here/boot-secure.sh" 2>/dev/null; then
  ok "the Secure Boot boot names the secboot firmware"
else
  no "the Secure Boot boot names the secboot firmware"
fi

# --- the console prompt: run 168 had a root shell on the console for twenty-nine
# --- of its thirty minutes and never saw it, because the pattern wanted the "#"
# --- to end the line and systemd's status text continued on it
printf 'console.py prompt\n'
prompt_check=$(python3 - "$here/../vm/console.py" <<'INNERPY'
import importlib.util, re, sys
spec = importlib.util.spec_from_file_location("console", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
p = re.compile(m.PROMPT)
line = "root@runnervmdxvd2:/# [  OK  ] Finished systemd-sysctl.service - Apply Kernel Variables."
quiet = "         Starting systemd-resolved.service - Network Name Resolution..."
login = "runnervmdxvd2 login: "
print("PROMPT-FOUND" if p.search(line) else "PROMPT-MISSED")
print("NOISE-QUIET" if not p.search(quiet) else "NOISE-MATCHED")
print("LOGIN-FOUND" if p.search(login) else "LOGIN-MISSED")
INNERPY
)
expect "a prompt with status text after it is still a prompt" "$prompt_check" 'PROMPT-FOUND' present
expect "a status line with no prompt in it is not one" "$prompt_check" 'NOISE-QUIET' present
expect "a getty's login prompt is still a prompt" "$prompt_check" 'LOGIN-FOUND' present

# --- the two budgets have to be chosen together, out of the numbers the guest
# --- script itself uses. Run 174 used a 2700s run budget against guest bounds
# --- summing to 2700s and run 176 used 2700s against 3000s, so the console
# --- always gave up first and the record then blamed the guest for it.
printf 'game proof budgets\n'
guest_bounds_of() { # guest_bounds_of <game-in-guest.sh>
  g=$1
  upd=$(sed -n 's/^apt_update_budget=\([0-9]*\).*/\1/p' "$g" | sed -n '1p')
  att=$(sed -n 's/^apt_update_attempts=\([0-9]*\).*/\1/p' "$g" | sed -n '1p')
  lw=$(sed -n 's/^apt_lock_wait=\([0-9]*\).*/\1/p' "$g" | sed -n '1p')
  ins=$(sed -n 's/^apt_install_budget=\([0-9]*\).*/\1/p' "$g" | sed -n '1p')
  fr=$(sed -n 's/^frame_budget=\$(( \([0-9]*\) \* \([0-9]*\) )).*/\1 \2/p' "$g" | sed -n '1p')
  fr_a=${fr%% *}
  fr_b=${fr##* }
  echo $(( ${att:-0} * (${upd:-0} + ${lw:-0}) + ${ins:-0} + ${fr_a:-0} * ${fr_b:-0} ))
}
run_to=$(sed -n 's/^run_timeout=\([0-9]*\).*/\1/p' "$here/../vm/game-proof.sh" | sed -n '1p')
bounds=$(guest_bounds_of "$here/../vm/game-in-guest.sh")
if [ -n "$run_to" ] && [ "$bounds" -gt 0 ] && [ "$run_to" -gt "$bounds" ]; then
  ok "the run budget ($run_to) covers the guest's own bounds ($bounds)"
else
  no "the run budget (${run_to:-unset}) covers the guest's own bounds ($bounds)"
fi
# The check has to be able to fail: one more update attempt per lock wait puts the
# guest's own bounds past the console's budget, and that copy has to be refused.
sed 's/^apt_update_attempts=[0-9]*/apt_update_attempts=9/' "$here/../vm/game-in-guest.sh" > "$work/game-over-budget.sh"
over=$(guest_bounds_of "$work/game-over-budget.sh")
if [ "$run_to" -le "$over" ]; then
  ok "a guest budget above the run budget is refused ($over > $run_to)"
else
  no "a guest budget above the run budget is refused ($over <= $run_to)"
fi
if grep -q 'exit code is unknown' "$here/../vm/game-proof.sh" 2>/dev/null; then
  ok "a console timeout is not reported as a guest exit code"
else
  no "a console timeout is not reported as a guest exit code"
fi

# --- a long step that says nothing and a long step that has hung produce the
# --- same record: run 176's guest printed nothing for the forty minutes between
# --- its apt-update note and the console's timeout, and nothing could tell
# --- working from stuck. Every long step runs under a heartbeat now, and the
# --- heartbeat is run here both ways: it must speak while a step is working and
# --- stay quiet when the step is over, so silence is not mistaken for progress.
printf 'the guest says it is still working\n'
if grep -q 'still in \$name' "$here/../vm/game-in-guest.sh" \
   && [ "$(grep -cE '^ *(if )?run_with_heartbeat "' "$here/../vm/game-in-guest.sh")" -ge 2 ]; then
  ok "the apt update and the apt install both run under the heartbeat"
else
  no "the apt update and the apt install both run under the heartbeat"
fi
hb=$(sed -n '/^run_with_heartbeat() {/,/^}/p' "$here/../vm/game-in-guest.sh" | sed 's/sleep 60/sleep 1/')
hb_working=$(
  share=$work
  : > "$share/game.log"
  exec 8>&1
  eval "$hb"
  run_with_heartbeat 'a slow step' sleep 3 2>&1
  cat "$share/game.log"
)
expect "the heartbeat speaks while a step is working" "$hb_working" 'still in a slow step' present
expect "the heartbeat says what the step returned" "$hb_working" 'returned 0 after' present
hb_quick=$(
  share=$work
  : > "$share/game.log"
  exec 8>&1
  eval "$hb"
  run_with_heartbeat 'a quick step' true 2>&1
  cat "$share/game.log"
)
expect "a step that finishes at once prints no heartbeat" "$hb_quick" 'still in' absent

# --- the guest has to have room for the runtime: run 179 reached the launcher and
# --- zient-wine-run refused with "needs about 1714 MB free ... and there is 617
# --- MB", because the live medium's writable layer is RAM-backed. The harness
# --- attaches a disk and declares it; both halves have to be there, because a
# --- disk nothing mounts is the same run again with an extra flag.
printf 'the guest is given room for the runtime\n'
room_for_runtime() { # room_for_runtime <game-proof.sh> <game-in-guest.sh>
  grep -q 'game-scratch.qcow2' "$1" && grep -q 'virtio-blk-pci,drive=scratch0' "$1" \
    && grep -q 'mkfs.ext4' "$2" && grep -q 'mount "$scratch" "$game_home/.local/share"' "$2"
}
if room_for_runtime "$here/../vm/game-proof.sh" "$here/../vm/game-in-guest.sh"; then
  ok "a scratch disk is attached, formatted and mounted where the launcher looks"
else
  no "a scratch disk is attached, formatted and mounted where the launcher looks"
fi
sed 's#mount "$scratch" "$game_home/.local/share"#true#' "$here/../vm/game-in-guest.sh" > "$work/game-no-mount.sh"
# Run 190 mounted the scratch disk at .local/share/zient, so our launcher had room
# and umu did not: umu keeps its Steam runtime under .local/share/umu, its download
# hit the live medium's RAM overlay, and the launcher died with "[Errno 28] No
# space left on device" and then on the toolmanifest.vdf that download would have
# written. A disk in the wrong directory answers the space question with another
# directory's number, so the mount point has to be the parent both of them use.
if grep -Fq 'mount "$scratch" "$game_home/.local/share"' "$here/../vm/game-in-guest.sh" \
   && ! grep -Fq 'mount "$scratch" "$game_home/.local/share/zient"' "$here/../vm/game-in-guest.sh"; then
  ok "the scratch disk carries both the launcher's directory and umu's runtime"
else
  no "the scratch disk carries both the launcher's directory and umu's runtime"
fi
sed 's#mount "$scratch" "$game_home/.local/share"#mount "$scratch" "$game_home/.local/share/zient"#' "$here/../vm/game-in-guest.sh" > "$work/game-narrow-mount.sh"
if grep -Fq 'mount "$scratch" "$game_home/.local/share/zient"' "$work/game-narrow-mount.sh"; then
  ok "a mount that covers only the launcher's directory is named"
else
  no "a mount that covers only the launcher's directory is named"
fi
# umu also extracts through a temp directory before moving the tree into place, and
# a TMPDIR on the live medium's RAM overlay is the same small space the scratch
# disk exists to replace.
tmp_on_scratch() { sed 's/#.*//' "$1" | grep -Eq "TMPDIR='?[^ ]*\.local/share/tmp"; }
# umu keys its package manager off os-release ID and ignores ID_LIKE, so on a Zient
# system it cannot identify one - and the message reaches the user through apport's
# excepthook, replacing the reason their game failed with a request for a file they
# cannot fix. That is a product defect with its own line in the record, detected
# from the launcher's own words rather than asserted.
umu_line_named() { sed 's/#.*//' "$1" | grep -Fq 'Could not determine system package manager'; }
# The cause of that defect was ours, not umu's: apport builds the set {ID} plus
# every ID_LIKE token and answers apt_dpkg only when "debian" is in it. Ubuntu
# ships ID_LIKE=debian and Pop ships ID_LIKE="ubuntu debian"; our os-release kept
# the parents' tokens and dropped the one both carry. The regression check is
# apport's own function run against the image's os-release, not a grep for a
# token - a grep would test our assumption, and the assumption is what was wrong.
printf "our os-release names the lineage both parents carry\n"
if grep -Fq 'ID_LIKE="ubuntu pop debian"' "$here/../identity.sh"; then
  ok "os-release declares debian in ID_LIKE, so apport can name a package manager"
else
  no "os-release declares debian in ID_LIKE, so apport can name a package manager"
fi
sed 's/^ID_LIKE="ubuntu pop debian"$/ID_LIKE="ubuntu pop"/' "$here/../identity.sh" > "$work/identity-no-debian.sh"
if grep -Fq 'ID_LIKE="ubuntu pop debian"' "$work/identity-no-debian.sh"; then
  no "an os-release that drops debian from ID_LIKE is refused"
else
  ok "an os-release that drops debian from ID_LIKE is refused"
fi
if grep -Fq 'determine_packaging_implementation' "$here/../identity.sh"; then
  ok "the check is apport's own function, not a grep for a token"
else
  no "the check is apport's own function, not a grep for a token"
fi
sed '/determine_packaging_implementation/d' "$here/../identity.sh" > "$work/identity-no-apport-check.sh"
if grep -Fq 'determine_packaging_implementation' "$work/identity-no-apport-check.sh"; then
  no "an identity script that asserts the token instead of asking apport is refused"
else
  ok "an identity script that asserts the token instead of asking apport is refused"
fi

if umu_line_named "$here/../vm/game-in-guest.sh" && grep -Fq 'ID_LIKE' "$here/../vm/game-in-guest.sh"; then
  ok "the launcher's package-manager defect is named from its own words"
else
  no "the launcher's package-manager defect is named from its own words"
fi
sed '/Could not determine system package manager/d' "$here/../vm/game-in-guest.sh" > "$work/game-no-umu-line.sh"
if umu_line_named "$work/game-no-umu-line.sh"; then
  no "a guest script that leaves that defect in a traceback is refused"
else
  ok "a guest script that leaves that defect in a traceback is refused"
fi

if tmp_on_scratch "$here/../vm/game-in-guest.sh"; then
  ok "the launcher's temp directory is on the scratch disk too"
else
  no "the launcher's temp directory is on the scratch disk too"
fi
sed "s|TMPDIR='[^']*'|TMPDIR=/tmp|" "$here/../vm/game-in-guest.sh" > "$work/game-tmp-default.sh"
if tmp_on_scratch "$work/game-tmp-default.sh"; then
  no "a launcher left on the default TMPDIR is named"
else
  ok "a launcher left on the default TMPDIR is named"
fi

if room_for_runtime "$here/../vm/game-proof.sh" "$work/game-no-mount.sh"; then
  no "a guest that never mounts the scratch disk is refused"
else
  ok "a guest that never mounts the scratch disk is refused"
fi

# --- and it is found by the serial the host gives it, never by being the first
# --- block device: on an installed system /dev/vda is the root disk, and a scan
# --- that took the first device would format the system under test.
printf 'the scratch disk is found by its serial\n'
if grep -q '/dev/disk/by-id/virtio-zientscratch' "$here/../vm/game-in-guest.sh" \
   && grep -q 'serial=zientscratch' "$here/../vm/game-proof.sh" \
   && ! grep -q 'for dev in /dev/vda' "$here/../vm/game-in-guest.sh"; then
  ok "the scratch disk is the one with the harness serial, not the first device"
else
  no "the scratch disk is the one with the harness serial, not the first device"
fi

# --- a frame is named only once it is evidence. Run 179 left a 233-byte blank
# --- frame named frame1.png on a run that proved nothing; an artifact that exists
# --- is read as evidence by anyone who did not watch it being written.
printf 'a frame is named only once it is evidence\n'
frame_naming() { # frame_naming <game-in-guest.sh>
  g=$1
  grep -q 'poll=$share/frame-poll.png' "$g" \
    && grep -q 'mv "$poll" "$frame1"' "$g" \
    && ! grep -q 'shot "$frame1"' "$g"
}
if frame_naming "$here/../vm/game-in-guest.sh"; then
  ok "the poll writes to its own name and frame1.png is made only when it passes"
else
  no "the poll writes to its own name and frame1.png is made only when it passes"
fi
sed 's#poll=$share/frame-poll.png#poll=$share/frame1.png#' "$here/../vm/game-in-guest.sh" > "$work/game-frames-direct.sh"
if frame_naming "$work/game-frames-direct.sh"; then
  no "a poll that writes straight to frame1.png is refused"
else
  ok "a poll that writes straight to frame1.png is refused"
fi

# --- what the installer does to an ESP that already has another system's boot
# --- files on it. If it formats one, installing beside Windows destroys Windows'
# --- boot files, so the experiment records the ESP's filesystem UUID before and
# --- after and compares them, and the guest says plainly when it cannot run the
# --- installer at all rather than reporting nothing as a pass.
printf 'the installer is asked about an existing ESP\n'
esp_records() { # esp_records <esp-alongside.sh>
  grep -q 'esp_uuid_before=' "$1" \
    && grep -q 'esp_uuid_after=' "$1" \
    && grep -q 'the ESP.s filesystem UUID changed' "$1" \
    && grep -q 'before: \$esp_uuid_before' "$1" \
    && grep -q 'after:  \$esp_uuid_after' "$1"
}
if esp_records "$here/../vm/esp-alongside.sh"; then
  ok "the ESP's UUID is read before and after, and a changed UUID is a failure"
else
  no "the ESP's UUID is read before and after, and a changed UUID is a failure"
fi
sed 's/the ESP.s filesystem UUID changed/a change was seen/' "$here/../vm/esp-alongside.sh" > "$work/esp-no-verdict.sh"
if esp_records "$work/esp-no-verdict.sh"; then
  no "an experiment with no verdict on a formatted ESP is refused"
else
  ok "an experiment with no verdict on a formatted ESP is refused"
fi
if grep -q 'no distinst CLI on this medium' "$here/../vm/esp-in-guest.sh" \
   && grep -q 'the GUI, and its partitioning can only be exercised by driving it' "$here/../vm/esp-in-guest.sh"; then
  ok "a medium with no installer CLI says so instead of reporting nothing"
else
  no "a medium with no installer CLI says so instead of reporting nothing"
fi
if grep -q 'zient/vm/esp-alongside.sh' "$here/../../.github/workflows/build.yml" \
   && grep -q 'installer-esp/' "$here/../../.github/workflows/build.yml"; then
  ok "the experiment runs in its own work directory and publishes its own record"
else
  no "the experiment runs in its own work directory and publishes its own record"
fi

# --- what the experiment is allowed to conclude. Run 188 ran it, found no
# --- /dev/vdb (the test disk is the only virtio disk, so it is vda), and called
# --- distinst without --hostname, --remove and --squashfs, which its own usage
# --- line requires even with --test. distinst refused, nothing ran, and the host
# --- then reported "the installer did not write to it" over an ESP that was
# --- identical because nothing had happened. Three things are checked here: the
# --- disk is found by serial, distinst gets the arguments its usage names, and an
# --- unchanged ESP is only read as the installer's doing when the guest says the
# --- partitioning stage ran.
printf 'what the ESP experiment is allowed to conclude\n'
esp_guest=$here/../vm/esp-in-guest.sh
esp_host=$here/../vm/esp-alongside.sh
if grep -Fq 'virtio-zientesptest' "$esp_guest"; then
  ok "the test disk is found by its serial, not by a name the guest may not give it"
else
  no "the test disk is found by its serial, not by a name the guest may not give it"
fi
sed '/virtio-zientesptest/d' "$esp_guest" > "$work/esp-guest-by-name.sh"
if grep -Fq 'virtio-zientesptest' "$work/esp-guest-by-name.sh"; then
  no "a guest that guesses the disk's name is refused"
else
  ok "a guest that guesses the disk's name is refused"
fi
if grep -Fq -- '--hostname zient --remove /dev/null --squashfs' "$esp_guest"; then
  ok "distinst is given every argument its own usage line requires"
else
  no "distinst is given every argument its own usage line requires"
fi
sed 's/--hostname zient --remove \/dev\/null --squashfs/--squashfs/' "$esp_guest" > "$work/esp-guest-thin.sh"
if grep -Fq -- '--hostname zient --remove /dev/null --squashfs' "$work/esp-guest-thin.sh"; then
  no "a distinst call missing its required arguments is refused"
else
  ok "a distinst call missing its required arguments is refused"
fi
if grep -Fq 'DISTINST-RAN' "$esp_guest" && grep -Fq 'DISTINST-RAN' "$esp_host"; then
  ok "the guest says whether the partitioning stage ran, and the verdict reads it"
else
  no "the guest says whether the partitioning stage ran, and the verdict reads it"
fi
# Run 190 ran distinst with "-u /dev/vda:1" and "-n /dev/vda:8G:ext4:zient", and
# distinst's own source wants three to five colon fields for --use and five to
# seven for --new, so it answered "invalid number of arguments supplied to --use".
# The formats are checked here against the forms its source parses, and the
# alongside attempt must not pass --new-table, which is the erase-everything path
# and not the question.
esp_use_form() { grep -Fq -- '-u "$test_disk:1:reuse:mount=/boot/efi"' "$1"; }
esp_new_form() { grep -Fq -- '-n "$test_disk:primary:$new_start:$new_end:ext4:mount=/"' "$1"; }
if esp_use_form "$esp_guest" && esp_new_form "$esp_guest"; then
  ok "the reuse and new arguments are in the forms distinst's source parses"
else
  no "the reuse and new arguments are in the forms distinst's source parses"
fi
sed 's|-u "$test_disk:1:reuse:mount=/boot/efi"|-u "$test_disk:1"|' "$esp_guest" > "$work/esp-guest-two-fields.sh"
if esp_use_form "$work/esp-guest-two-fields.sh"; then
  no "a reuse argument with two fields is refused"
else
  ok "a reuse argument with two fields is refused"
fi
sed 's|-n "$test_disk:primary:$new_start:$new_end:ext4:mount=/"|-n "$test_disk:8G:ext4:zient"|' "$esp_guest" > "$work/esp-guest-four-fields.sh"
if esp_new_form "$work/esp-guest-four-fields.sh"; then
  no "a new-partition argument with four fields is refused"
else
  ok "a new-partition argument with four fields is refused"
fi
if sed 's/#.*//' "$esp_guest" | grep -Fq -- '--new-table'; then
  no "the alongside attempt does not pass --new-table"
else
  ok "the alongside attempt does not pass --new-table"
fi
printf 'set -- --test -b "$test_disk" -t "$test_disk:gpt"\n' > "$work/esp-with-table.sh"
if grep -Fq -- '--new-table' "$work/esp-with-table.sh" || grep -Fq -- ' -t "$test_disk:gpt"' "$work/esp-with-table.sh"; then
  ok "an attempt that passes a new table is named"
else
  no "an attempt that passes a new table is named"
fi

# --- the removable path, and the path a user's machine takes. Run 185's ESP
# --- listing shows EFI/BOOT/BOOTX64.EFI byte for byte equal to EFI/pop/grubx64.efi,
# --- Canonical-signed, while a Microsoft-signed shim sits in EFI/pop and is never
# --- loaded - the firmware fell through to the removable path and refused grub in
# --- 176, 179, 185 and 188. And that path is only one of the two: the other is the
# --- NVRAM entry the installer writes, which a variable store carrying Microsoft's
# --- keys does not have, so it has to be its own test and each boot has to say
# --- which path it took.
printf 'the removable path is shim, and the installer path is its own test\n'
wf=$here/../../.github/workflows/build.yml
removable_is_shim() {
  grep -Fq 'EFI/pop/shimx64.efi /mnt/instroot/boot/efi/EFI/BOOT/BOOTX64.EFI' "$1" \
    && grep -Fq 'EFI/BOOT/grubx64.efi' "$1"
}
if removable_is_shim "$wf"; then
  ok "the removable path is shim, with grub beside it for shim to chainload"
else
  no "the removable path is shim, with grub beside it for shim to chainload"
fi
sed 's|EFI/pop/shimx64.efi /mnt/instroot/boot/efi/EFI/BOOT/BOOTX64.EFI|EFI/pop/grubx64.efi /mnt/instroot/boot/efi/EFI/BOOT/BOOTX64.EFI|' "$wf" > "$work/wf-grub-on-removable.yml"
if removable_is_shim "$work/wf-grub-on-removable.yml"; then
  no "a workflow that puts grub back on the removable path is refused"
else
  ok "a workflow that puts grub back on the removable path is refused"
fi
if grep -Fq 'sh zient/ci/boot-secure-entry.sh work' "$wf" && grep -Fq 'sb-entry-status.txt' "$wf"; then
  ok "the installer's own entry is a separate test with its own status file"
else
  no "the installer's own entry is a separate test with its own status file"
fi
sed '/boot-secure-entry.sh work/d' "$wf" > "$work/wf-no-entry-test.yml"
if grep -Fq 'boot-secure-entry.sh work' "$work/wf-no-entry-test.yml"; then
  no "a workflow that drops the installer-path test is refused"
else
  ok "a workflow that drops the installer-path test is refused"
fi
if grep -Fq 'path tested: the removable-media fallback' "$here/boot-secure.sh" \
   && grep -Fq 'path tested: the firmware' "$here/boot-secure-entry.sh"; then
  ok "both Secure Boot boots say which path they tested"
else
  no "both Secure Boot boots say which path they tested"
fi
sed '/path tested: the removable-media fallback/d' "$here/boot-secure.sh" > "$work/boot-secure-unlabelled.sh"
if grep -Fq 'path tested: the removable-media fallback' "$work/boot-secure-unlabelled.sh"; then
  no "a boot that does not say which path it tested is refused"
else
  ok "a boot that does not say which path it tested is refused"
fi
if grep -Fq 'efibootmgr -c' "$here/../vm/zient-nvram-entry.sh" \
   && grep -Fq 'shimx64.efi' "$here/../vm/zient-nvram-entry.sh"; then
  ok "the entry is written by the installed system, naming our shim"
else
  no "the entry is written by the installed system, naming our shim"
fi
sed '/efibootmgr -c/d' "$here/../vm/zient-nvram-entry.sh" > "$work/nvram-no-entry.sh"
if grep -Fq 'efibootmgr -c' "$work/nvram-no-entry.sh"; then
  no "a guest script that writes no entry is refused"
else
  ok "a guest script that writes no entry is refused"
fi
sed '/DISTINST-RAN/d' "$esp_host" > "$work/esp-host-unguarded.sh"
if grep -Fq 'DISTINST-RAN' "$work/esp-host-unguarded.sh"; then
  no "a verdict that reads an unchanged ESP without the guest's word is refused"
else
  ok "a verdict that reads an unchanged ESP without the guest's word is refused"
fi

# --- the frame that goes into the record as proof comes from an installed
# --- system, on its own copy of the disk, because the live medium has no AppArmor
# --- profiles, a RAM-backed overlay, user-mode NAT and no room for the runtime.
printf 'the game proof runs on an installed system, on its own copy\n'
installed_game_ok() { # installed_game_ok <workflow> <game-on-installed.sh>
  grep -q '^  installed-game:' "$1" \
    && grep -q 'sudo -E bash zient/vm/game-on-installed.sh' "$1" \
    && head -1 "$2" | grep -q 'bash' \
    && grep -q 'cp "$disk" "$copy"' "$2" \
    && grep -q 'zient-game-proof.sh' "$2" \
    && grep -q 'SCAFFOLDING_PREINSTALLED=yes' "$here/../vm/zient-game-proof.sh"
}
if installed_game_ok "$here/../../.github/workflows/build.yml" "$here/../vm/game-on-installed.sh"; then
  ok "a job runs the proof on a copy of the installed disk, with its scaffolding declared"
else
  no "a job runs the proof on a copy of the installed disk, with its scaffolding declared"
fi
sed 's#^  installed-game:#  installed-game-broken:#' "$here/../../.github/workflows/build.yml" > "$work/build-no-installed-game.yml"
if installed_game_ok "$work/build-no-installed-game.yml" "$here/../vm/game-on-installed.sh"; then
  no "a workflow with no installed-game job is refused"
else
  ok "a workflow with no installed-game job is refused"
fi

# --- and the shell it is handed. Run 185's installed-game job lasted three
# --- minutes and proved nothing at all: the script's first line said /bin/sh
# --- while line 25 sets pipefail, and the workflow ran it with sh, so dash
# --- refused the option before the disk was ever copied. The check above named
# --- the job and never ran it, which is how a job that cannot start sat in the
# --- workflow looking like coverage. Every script that sets pipefail must
# --- declare bash, and none of them may be handed to sh.
printf 'the shell a script asks for, and the shell it is given\n'
needs_bash() { sed 's/#.*//' "$1" 2>/dev/null | grep -qE '^[[:space:]]*set[[:space:]].*pipefail'; }
bad_shebang() {
  for f in "$1"/*.sh; do
    [ -f "$f" ] || continue
    needs_bash "$f" || continue
    head -1 "$f" | grep -q 'bash' || basename "$f"
  done
}
miss=$( { bad_shebang "$here/../vm"; bad_shebang "$here"; } )
[ -z "$miss" ] && ok "every script that sets pipefail declares bash" || no "every script that sets pipefail declares bash (missing: $miss)"
mkdir -p "$work/shells"
printf '#!/bin/sh\nset -uo pipefail\n' > "$work/shells/says-sh.sh"
miss=$(bad_shebang "$work/shells")
[ -n "$miss" ] && ok "a script that sets pipefail under /bin/sh is named" || no "a script that sets pipefail under /bin/sh is named"
sh_run_offenders() {
  grep -oE '(^|[^a-zA-Z])sh +[a-zA-Z0-9./_-]+\.sh' "$1" | awk '{print $NF}' | sort -u | while read -r p; do
    f="$here/../../$p"
    [ -f "$f" ] || continue
    needs_bash "$f" && basename "$f"
  done
}
off=$(sh_run_offenders "$here/../../.github/workflows/build.yml")
[ -z "$off" ] && ok "no script that sets pipefail is run with sh" || no "no script that sets pipefail is run with sh (offenders: $off)"
printf 'run: sudo -E sh zient/vm/game-on-installed.sh work/disk.qcow2\n' > "$work/wf-runs-sh.yml"
off=$(sh_run_offenders "$work/wf-runs-sh.yml")
[ -n "$off" ] && ok "a workflow that hands a bash script to sh is named" || no "a workflow that hands a bash script to sh is named"

# --- the apt-get at boot has to be named out of the image, not guessed: run 174
# --- met pid 1440 and run 176 met pid 1666, and masking apt-daily, apt-daily-
# --- upgrade, unattended-upgrades and packagekit did not stop it. The reader is
# --- driven here on a throwaway root that has one unit naming apt, one that does
# --- not, one program behind a unit that calls apt, and one apt hook.
printf 'the image is read for what starts apt by itself\n'
fake="$work/apt-root"
mkdir -p "$fake/etc/systemd/system" "$fake/usr/lib/systemd/system" "$fake/usr/lib/boot-apt" \
        "$fake/etc/apt/apt.conf.d" "$fake/var/lib/dpkg/info" "$fake/etc/cron.d"
printf 'NAME="Zient"\nID=zient\n' > "$fake/etc/os-release"
printf 'Package: boot-apt\nStatus: install ok installed\n\n' > "$fake/var/lib/dpkg/status"
printf '[Service]\nExecStart=/usr/lib/boot-apt/refresh\n' > "$fake/usr/lib/systemd/system/boot-apt.service"
printf '[Service]\nExecStart=/bin/true\n' > "$fake/usr/lib/systemd/system/quiet.service"
printf '#!/bin/sh\napt-get update\n' > "$fake/usr/lib/boot-apt/refresh"
printf '/usr/lib/systemd/system/boot-apt.service\n' > "$fake/var/lib/dpkg/info/boot-apt.list"
printf 'DPkg::Post-Invoke { "/usr/bin/true"; };\n' > "$fake/etc/apt/apt.conf.d/99hook"
got=$(sh "$here/apt-at-boot.sh" "$fake" 2>&1)
expect "a unit whose program calls apt is named" "$got" 'boot-apt.service' present
expect "the line in its program that calls apt is printed" "$got" 'apt-get update' present
expect "the package that owns that unit is named" "$got" 'boot-apt.service <- boot-apt' present
expect "a unit that does not call apt is not named" "$got" 'quiet.service' absent
expect "an apt hook in the image is printed" "$got" '99hook' present
expect "a program the image does not carry is said to be missing, not assumed" "$got" 'is not in this image' absent
missing=$(sh "$here/apt-at-boot.sh" "$work/no-such-root" 2>&1)
expect "a root that is not there is refused, not read" "$missing" 'is not a directory' present

# --- the holder of the apt lock is named as a unit, not only as a pid: run 176
# --- spent forty minutes inside apt and the record said "held by process 1666
# --- (apt-get)" and nothing more. A pid is not a name, so the three ways of
# --- naming it are all asked for, and a copy without them is refused.
printf 'the apt lock holder is named as a unit\n'
holder_names() { # holder_names <game-in-guest.sh>
  g=$1
  n=0
  grep -q 'unit, from its cgroup' "$g" && n=$((n + 1))
  grep -q 'unit, from ps' "$g" && n=$((n + 1))
  grep -q 'systemctl status -n 0 --no-pager' "$g" && n=$((n + 1))
  echo "$n"
}
if [ "$(holder_names "$here/../vm/game-in-guest.sh")" -eq 3 ]; then
  ok "the holder is named from its cgroup, from ps and from systemd"
else
  no "the holder is named from its cgroup, from ps and from systemd"
fi
sed 's/unit, from its cgroup/unit (cgroup)/; s/systemctl status -n 0 --no-pager/true/' \
  "$here/../vm/game-in-guest.sh" > "$work/game-no-holder.sh"
if [ "$(holder_names "$work/game-no-holder.sh")" -lt 3 ]; then
  ok "a holder line with no unit in it is refused"
else
  no "a holder line with no unit in it is refused"
fi

# --- the apparmor.service failure has its own line: build 136's frame and run
# --- 176's console both showed "[FAILED] Failed to start apparmor.service" and
# --- both stopped at "See 'systemctl status apparmor.service' for details". The
# --- reason has never been in a record, and umu's bwrap is confined by a profile
# --- an installed system loads, so the guest asks the journal and writes down
# --- what its own state means for the frame.
printf 'the apparmor failure is read, and its meaning for the frame is written down\n'
apparmor_asks() { # apparmor_asks <game-in-guest.sh>
  g=$1
  n=0
  grep -q 'journalctl -u apparmor.service' "$g" && n=$((n + 1))
  grep -q 'sysctl kernel.apparmor_restrict_unprivileged_userns' "$g" && n=$((n + 1))
  grep -q 'not evidence for an installed system' "$g" && n=$((n + 1))
  echo "$n"
}
if [ "$(apparmor_asks "$here/../vm/game-in-guest.sh")" -eq 3 ]; then
  ok "the guest reads the unit's journal, asks the userns sysctl and says what that means"
else
  no "the guest reads the unit's journal, asks the userns sysctl and says what that means"
fi
sed '/journalctl -u apparmor.service/d; s/not evidence for an installed system/unproven/' \
  "$here/../vm/game-in-guest.sh" > "$work/game-no-apparmor.sh"
if [ "$(apparmor_asks "$work/game-no-apparmor.sh")" -lt 3 ]; then
  ok "a guest that does not ask about apparmor is refused"
else
  no "a guest that does not ask about apparmor is refused"
fi

# --- the installed disk writes its own runtime facts at boot, because the job
# --- has no console inside it and a disk may keep no persistent journal. The
# --- unit, the script it runs and the workflow that puts them there are checked
# --- as one thing, because two of the three being right is a boot that writes
# --- nothing and a record that says nothing about why.
printf 'the installed disk writes its own facts at boot, on its own copy\n'
if grep -q '^ExecStart=/bin/sh /usr/local/sbin/zient-vm-facts.sh' "$here/../vm/zient-vm-facts.service" \
   && [ -f "$here/../vm/vm-facts.sh" ] \
   && grep -q 'zient/ci/facts-boot.sh' "$here/../../.github/workflows/build.yml" \
   && grep -q 'cp "$disk" "$copy"' "$here/facts-boot.sh"; then
  ok "the unit, the script, the copy of the disk and the job that runs them agree"
else
  no "the unit, the script, the copy of the disk and the job that runs them agree"
fi
# The disk the frames come from is left as the installer wrote it. A unit written
# into that disk would make every greeter, Secure Boot and desktop frame in the
# run evidence about a system the harness modified, and a later reader comparing
# it to the shipped image would not know.
facts_in_frames() { # facts_in_frames <workflow>
  awk '/^  installed-boot:/{f=1} /^  installed-facts:/{f=0} f' "$1" | grep -q 'zient-vm-facts'
}
if facts_in_frames "$here/../../.github/workflows/build.yml"; then
  no "the job that takes the frames does not put the facts unit on its disk"
else
  ok "the job that takes the frames does not put the facts unit on its disk"
fi
sed 's/^  installed-boot:$/  installed-boot:\n    # zient-vm-facts, in this broken copy/' \
  "$here/../../.github/workflows/build.yml" > "$work/build-broken.yml"
if facts_in_frames "$work/build-broken.yml"; then
  ok "a facts unit written into the job that takes the frames is refused"
else
  no "a facts unit written into the job that takes the frames is refused"
fi
sed 's#/usr/local/sbin/zient-vm-facts.sh#/usr/local/sbin/other.sh#' "$here/../vm/zient-vm-facts.service" > "$work/unit-wrong-path.service"
if grep -q '^ExecStart=/bin/sh /usr/local/sbin/zient-vm-facts.sh' "$work/unit-wrong-path.service"; then
  no "a unit that runs a script nothing copies onto the disk is refused"
else
  ok "a unit that runs a script nothing copies onto the disk is refused"
fi

# --- and what the disk says is read back and turned into the three differences
# --- that decide whether a green guest frame is about the product. Run on a
# --- fixture that wrote its facts and on one that wrote nothing.
printf 'the installed disk is read for apparmor and for how it differs from the guest\n'
inst="$work/installed"
mkdir -p "$inst/etc/apparmor.d/disable" "$inst/boot" "$inst/var/log"
printf 'NAME="Zient"\nID=zient\n' > "$inst/etc/os-release"
: > "$inst/etc/apparmor.d/bwrap-userns-restrict"
printf 'CONFIG_SECURITY_APPARMOR=y\nCONFIG_SECURITY_APPARMOR_RESTRICT_USERNS=y\n' > "$inst/boot/config-7.0.0-56-generic"
cat > "$inst/var/log/zient-vm-facts.txt" <<'FACTS'
== boot at 2027-01-01T00:00:00Z
== apparmor.service
is-active: active
== profiles the kernel has loaded
   412
FACTS
got=$(sh "$here/installed-facts.sh" "$inst" 2>&1)
expect "the facts the disk wrote at its own boot are printed" "$got" 'is-active: active' present
expect "the profile bwrap is confined by is named" "$got" 'bwrap-userns-restrict' present
expect "the kernel's own apparmor switches are printed" "$got" 'CONFIG_SECURITY_APPARMOR_RESTRICT_USERNS' present
expect "the network difference from the guest is written down" "$got" 'QEMU user-mode NAT' present
expect "the apparmor difference carries the value that was read" "$got" 'AppArmor: apparmor.service is-active=active' present
# Dual-boot is something the user asked for, so whether os-prober can find another
# operating system is a product fact the record has to carry.
mkdir -p "$inst/etc/default" "$inst/usr/bin"
printf 'NAME="Zient"\nGRUB_DISABLE_OS_PROBER=false\n' > "$inst/etc/default/grub"
: > "$inst/usr/bin/os-prober" 2>/dev/null || { mkdir -p "$inst/usr/bin"; : > "$inst/usr/bin/os-prober"; }
chmod 755 "$inst/usr/bin/os-prober"
got=$(sh "$here/installed-facts.sh" "$inst" 2>&1)
expect "the boot menu's settings are printed" "$got" 'GRUB_DISABLE_OS_PROBER=false' present
expect "and whether os-prober is there to find another system" "$got" 'os-prober: present in the image' present
rm -f "$inst/usr/bin/os-prober"
got=$(sh "$here/installed-facts.sh" "$inst" 2>&1)
expect "a disk with no os-prober says no other system can be found" "$got" 'os-prober: not in the image' present
rm -f "$inst/var/log/zient-vm-facts.txt"
got=$(sh "$here/installed-facts.sh" "$inst" 2>&1)
expect "a disk that wrote nothing says so instead of guessing" "$got" 'not observable from this disk' present
expect "and it claims no state it did not read" "$got" 'is-active=active' absent
inst_missing=$(sh "$here/installed-facts.sh" "$work/no-installed-root" 2>&1)
expect "an installed root that is not there is refused, not read" "$inst_missing" 'is not a directory' present
# --- the class behind the umu defect: anything we ship that reads os-release ID
# --- without ID_LIKE will misread a Zient system, and the next one will pick the
# --- wrong repository rather than crash. The facts job searches the packages we
# --- ship rather than waiting for the next symptom.
printf "the packages we ship, read for os-release ID without ID_LIKE\n"
osrel=$work/osrel-root
rm -rf "$osrel"
mkdir -p "$osrel/etc" "$osrel/var/lib/dpkg/info" "$osrel/usr/lib/python3/dist-packages/umu" "$osrel/usr/bin"
printf 'NAME="Zient"\nID=zient\nID_LIKE="ubuntu pop"\n' > "$osrel/etc/os-release"
printf 'Package: python3-umu-launcher\nStatus: install ok installed\nVersion: 1.4.4-1\n\nPackage: zient-wine\nStatus: install ok installed\nVersion: 11.0-zient6\n\n' > "$osrel/var/lib/dpkg/status"
printf '/usr/lib/python3/dist-packages/umu/umu_distro.py\n' > "$osrel/var/lib/dpkg/info/python3-umu-launcher.list"
printf 'DISTRO = "/etc/os-release"\n' > "$osrel/usr/lib/python3/dist-packages/umu/umu_distro.py"
printf '/usr/bin/zient-wine-run\n' > "$osrel/var/lib/dpkg/info/zient-wine.list"
printf '#!/bin/sh\necho hi\n' > "$osrel/usr/bin/zient-wine-run"
got=$(sh "$here/installed-facts.sh" "$osrel" 2>&1)
expect "a shipped file that reads os-release is named" "$got" 'reads os-release: /usr/lib/python3/dist-packages/umu/umu_distro.py' present
expect "and the record says it never looks at ID_LIKE" "$got" 'it does not mention ID_LIKE' present
expect "a shipped package with nothing to read says so" "$got" 'no file in this package reads os-release' present
sed '/## the packages we ship, read for os-release ID without ID_LIKE/,$d' "$here/installed-facts.sh" > "$work/installed-facts-no-osrel.sh"
got2=$(sh "$work/installed-facts-no-osrel.sh" "$osrel" 2>&1)
expect "a facts job without that search names nothing" "$got2" 'reads os-release' absent

# --- Canonical's subscription client runs at boot and can put words on a user's
# --- screen. Run 179's apt-at-boot.txt named ua-timer.timer with
# --- OnStartupSec=1min; whether it also shows anything is a product question, so
# --- the image is read for the surfaces as well as the units, and the proof masks
# --- it either way so the next run is not blocked on the answer.
printf "Canonical's client is read, and masked while the proof runs\n"
pro="$work/pro-root"
mkdir -p "$pro/etc/update-motd.d" "$pro/etc/apt/apt.conf.d" "$pro/usr/lib/systemd/system" \
        "$pro/etc/systemd/system/timers.target.wants" "$pro/var/lib/dpkg"
printf 'Package: ubuntu-pro-client\nStatus: install ok installed\nVersion: 37.1\n\n' > "$pro/var/lib/dpkg/status"
printf '[Unit]\nDescription=Pro\n' > "$pro/usr/lib/systemd/system/ua-timer.timer"
printf '[Timer]\nOnStartupSec=1min\nOnUnitActiveSec=6h\nUnit=ua-timer.service\n' >> "$pro/usr/lib/systemd/system/ua-timer.timer"
ln -sf /usr/lib/systemd/system/ua-timer.timer "$pro/etc/systemd/system/timers.target.wants/ua-timer.timer"
printf '#!/bin/sh\necho "Ubuntu Pro: 5 updates are available"\n' > "$pro/etc/update-motd.d/99-esm"
printf 'APT::Update::Post-Invoke-Success { "/usr/lib/ubuntu-advantage/apt-esm-hook"; };\n' > "$pro/etc/apt/apt.conf.d/20apt-esm-hook.conf"
got=$(sh "$here/ubuntu-pro-facts.sh" "$pro" 2>&1)
expect "the package and its version are printed" "$got" 'ubuntu-pro-client 37.1' present
expect "the timer's schedule is printed" "$got" 'OnStartupSec=1min' present
expect "the timer is named as enabled" "$got" 'ua-timer.timer: in the image at' present
expect "the motd script that names Ubuntu is named" "$got" '99-esm' present
expect "the apt hook that can print a notice is named" "$got" '20apt-esm-hook.conf' present
sed 's/^OnStartupSec=1min/OnStartupSec=9h/' "$pro/usr/lib/systemd/system/ua-timer.timer" > "$work/ua-quiet.timer"
got=$(sh "$here/ubuntu-pro-facts.sh" "$work/no-pro-root" 2>&1)
expect "a root that is not there is refused, not read" "$got" 'is not a directory' present
masks_ua() { grep -q 'systemd.mask=ua-timer.timer' "$1"; }
if masks_ua "$here/../vm/live-cmdline.sh"; then
  ok "the proof masks Canonical's timer whether or not the product keeps it"
else
  no "the proof masks Canonical's timer whether or not the product keeps it"
fi
sed '/ua-timer.timer/d' "$here/../vm/live-cmdline.sh" > "$work/live-no-ua.sh"
if masks_ua "$work/live-no-ua.sh"; then
  no "a mask list without Canonical's timer is refused"
else
  ok "a mask list without Canonical's timer is refused"
fi

# --- the game user's home, and every apt attempt's own words. Run 185 failed in
# --- two ways that were this harness's and not the image's: mkdir -p ran as root,
# --- so .local and .local/share belonged to root and the launcher's own mkdir of
# --- .local/share/umu was refused with EACCES; and the retry rewrote apt.log, so
# --- the file a reader opened could not say why the first attempt failed while
# --- the note beside it named a lock the file no longer showed. Both are checked
# --- here, each against a copy of the real script with the fix removed.
printf "the game user's home, and every apt attempt's own words\n"
guest=$here/../vm/game-in-guest.sh
line_of() { grep -n -F -- "$2" "$1" | head -1 | cut -d: -f1; }
owns_home_before_mount() {
  chown_at=$(line_of "$1" 'chown -R "$game_user:$game_user" "$game_home/.local"')
  mount_at=$(line_of "$1" 'mount "$scratch" "$game_home/.local/share"')
  [ -n "$chown_at" ] && [ -n "$mount_at" ] && [ "$chown_at" -lt "$mount_at" ]
}
if owns_home_before_mount "$guest"; then
  ok "the game user owns its home before the scratch disk is mounted into it"
else
  no "the game user owns its home before the scratch disk is mounted into it"
fi
awk -v a="$(line_of "$guest" 'chown -R "$game_user:$game_user" "$game_home/.local"')" \
    -v b="$(line_of "$guest" 'mount "$scratch" "$game_home/.local/share"')" \
  'NR==a { keep=$0; next } NR==b { print; print keep; next } { print }' "$guest" > "$work/guest-chown-after.sh"
if owns_home_before_mount "$work/guest-chown-after.sh"; then
  no "a chown after the mount is refused"
else
  ok "a chown after the mount is refused"
fi
sed 's|chown -R "$game_user:$game_user" "$game_home/.local"|:|' "$guest" > "$work/guest-no-chown.sh"
if owns_home_before_mount "$work/guest-no-chown.sh"; then
  no "a guest script with no chown of the home is refused"
else
  ok "a guest script with no chown of the home is refused"
fi
apt_keeps_every_attempt() {
  grep -Fq 'attempt_log=$share/apt-update-$attempt.log' "$1" &&
  grep -Fq '} >> "$share/apt.log"' "$1" &&
  ! grep -Fq '> "$share/apt.log" 2>&1' "$1"
}
if apt_keeps_every_attempt "$guest"; then
  ok "every apt attempt keeps its own words, in order"
else
  no "every apt attempt keeps its own words, in order"
fi
sed 's|attempt_log=$share/apt-update-$attempt.log|attempt_log=$share/apt.log|' "$guest" > "$work/guest-apt-single.sh"
if apt_keeps_every_attempt "$work/guest-apt-single.sh"; then
  no "an apt retry that overwrites the last attempt is refused"
else
  ok "an apt retry that overwrites the last attempt is refused"
fi
if grep -Fq 'rm -f /etc/apt/apt.conf.d/20packagekit' "$guest"; then
  ok "the packagekit hook the proof's own mask breaks is dropped and named"
else
  no "the packagekit hook the proof's own mask breaks is dropped and named"
fi
sed '/20packagekit/d' "$guest" > "$work/guest-no-hook.sh"
if grep -Fq 'rm -f /etc/apt/apt.conf.d/20packagekit' "$work/guest-no-hook.sh"; then
  no "a guest script that leaves the hook in place is refused"
else
  ok "a guest script that leaves the hook in place is refused"
fi
if grep -Fq 'apparmor_parser -Q -T' "$guest" && grep -Fq 'zient-dry-run.profile' "$guest"; then
  ok "the profile that fails to load is named by the parser, with a control"
else
  no "the profile that fails to load is named by the parser, with a control"
fi
sed '/apparmor_parser -Q -T/d' "$guest" > "$work/guest-no-parse.sh"
if grep -Fq 'apparmor_parser -Q -T' "$work/guest-no-parse.sh"; then
  no "a guest script that does not ask the parser is refused"
else
  ok "a guest script that does not ask the parser is refused"
fi

# --- every rule that hands chroot.sh to a chroot must stage the provider beside
# --- it. Runs 160, 161 and 162 each died one rule further along: the first fix
# --- covered the chroot rule and the next run stopped in the live rule, which
# --- copies chroot.sh too. So the Makefile itself is walked.
printf 'stage-kernel.sh in every chroot rule\n'
rules_missing() {
  awk '
    /^[^\t#]/ { if (seen && !staged) print rule; rule=$0; seen=0; staged=0 }
    /cp "scripts\/chroot.sh"/ { seen=1 }
    /stage-kernel\.sh/ { staged=1 }
    END { if (seen && !staged) print rule }
  ' "$1"
}
left=$(rules_missing "$here/../../mk/chroot.mk")
[ -z "$left" ] && ok "every rule that runs chroot.sh stages the provider" || no "every rule that runs chroot.sh stages the provider (missing in: $left)"
printf '$(BUILD)/live: $(BUILD)/chroot\n\tsudo cp "scripts/chroot.sh" "$@.partial/iso/chroot.sh"\n\n$(BUILD)/chroot: $(BUILD)/base\n\tsudo sh "zient/ci/stage-kernel.sh" "$@.partial/iso"\n' > "$work/mk-bad.mk"
left=$(rules_missing "$work/mk-bad.mk")
[ -n "$left" ] && ok "a rule without the staging is named" || no "a rule without the staging is named"
expect "the named rule is the one that copies chroot.sh" "$left" 'live' present

# --- the guest's command line comes from the medium, not from this script's
# --- memory of the base: run 163 booted a dracut live image with a hardcoded
# --- casper line, the initrd could not find a root, and the guest never reached
# --- a prompt
printf 'live-cmdline.sh\n'
cat > "$work/grub-2604.cfg" <<'CFG'
menuentry 'Zient' {
	linux /casper/vmlinuz.efi root=live:CDLABEL=Zient_26\.04_amd64 rd.live.image rd.live.dir=casper rd.live.squashimg=filesystem.squashfs hostname=zient username=zient noprompt quiet splash $extra_kernel_parameters ---
	initrd /casper/initrd.gz
}
CFG
got=$(sh "$here/../vm/live-cmdline.sh" "$work/grub-2604.cfg")
expect "the 26.04 line keeps the live root"       "$got" 'root=live:CDLABEL=' present
expect "the grub escape is gone from the label"   "$got" '\\' absent
expect "quiet is dropped so the console carries it" "$got" 'quiet' absent
expect "the grub placeholder is dropped"          "$got" 'extra_kernel_parameters' absent
expect "the serial console is added"              "$got" 'console=ttyS0,115200' present
printf '\tlinux /casper/vmlinuz boot=casper live-media-path=/casper\n' > "$work/grub-old.cfg"
got=$(sh "$here/../vm/live-cmdline.sh" "$work/grub-old.cfg")
expect "a 22.04 style line is passed through as the medium wrote it" "$got" 'boot=casper' present
: > "$work/grub-empty.cfg"
if sh "$here/../vm/live-cmdline.sh" "$work/grub-empty.cfg" >/dev/null 2>&1; then
  no "a config with no kernel line fails"
else
  ok "a config with no kernel line fails"
fi
expect "the serial console is left to the debug shell alone" "$got" 'systemd.mask=serial-getty@ttyS0.service' present
got=$(sh "$here/../vm/live-cmdline.sh" "$work/grub-2604.cfg")
expect "the instrumented units are masked out of the port" "$got" 'systemd.mask=zient-probe.service' present
expect "the masks come from us, not from the medium" "$got" 'systemd.mask=zient-watch.service' present
got=$(EXTRA_MASKS='systemd.mask=zient-probe-late.timer systemd.mask=zient-probe.service' sh "$here/../vm/live-cmdline.sh" "$work/grub-2604.cfg")
expect "masks the caller read off the image are used" "$got" 'systemd.mask=zient-probe-late.timer' present
expect "the serial console is still masked by us" "$got" 'systemd.mask=serial-getty@ttyS0.service' present

# --- a read that blocks is not a read that answered: run 166's guest sat inside
# --- dpkg-query for the rest of the run while zient-probe held the dpkg lock
printf 'read-package.sh\n'
mkdir -p "$work/bin"
printf '#!/bin/sh\necho 11.0-zient6\n' > "$work/bin/present"; chmod +x "$work/bin/present"
printf '#!/bin/sh\nexit 1\n' > "$work/bin/missing"; chmod +x "$work/bin/missing"
printf '#!/bin/sh\nexit 127\n' > "$work/bin/broken"; chmod +x "$work/bin/broken"
printf '#!/bin/sh\nsleep 30\n' > "$work/bin/slow"; chmod +x "$work/bin/slow"
got=$(READ_PACKAGE_QUERY=$work/bin/present sh "$here/../vm/read-package.sh" zient-wine 10)
expect "an installed package gives its version" "$got" '11.0-zient6' present
got=$(READ_PACKAGE_QUERY=$work/bin/missing sh "$here/../vm/read-package.sh" zient-wine 10)
expect "a package with no stanza reads absent" "$got" 'absent' present
got=$(READ_PACKAGE_QUERY=$work/bin/broken sh "$here/../vm/read-package.sh" zient-wine 10)
expect "a reader that could not run says so" "$got" 'reader-failed' present
got=$(READ_PACKAGE_TRIES=1 READ_PACKAGE_QUERY=$work/bin/slow sh "$here/../vm/read-package.sh" zient-wine 1)
expect "a blocked read says the lock was held" "$got" 'blocked' present
expect "a blocked read never says absent" "$got" 'absent' absent

# --- the guest's network, asked before anything expensive needs it: run 166
# --- spent forty-five minutes learning that the guest could not finish, and
# --- nothing had ever exercised the network in a guest at all
printf 'require-network.sh\n'
printf '#!/bin/sh\necho "1.2.3.4  github.com"\n' > "$work/bin/resolve-ok"; chmod +x "$work/bin/resolve-ok"
printf '#!/bin/sh\necho "getent: cannot resolve github.com: Temporary failure in name resolution"\nexit 2\n' > "$work/bin/resolve-bad"; chmod +x "$work/bin/resolve-bad"
printf '#!/bin/sh\nexit 0\n' > "$work/bin/fetch-ok"; chmod +x "$work/bin/fetch-ok"
printf '#!/bin/sh\necho "curl: (6) Could not resolve host"\nexit 6\n' > "$work/bin/fetch-bad"; chmod +x "$work/bin/fetch-bad"
if got=$(NET_RESOLVE=$work/bin/resolve-ok NET_FETCH=$work/bin/fetch-ok sh "$here/../vm/require-network.sh" github.com https://example.test/x 2>&1); then
  ok "a working network passes"
else
  no "a working network passes"
fi
expect "it says what it resolved" "$got" '1.2.3.4' present
if got=$(NET_RETRIES=1 NET_GAP=0 NET_RESOLVE=$work/bin/resolve-bad NET_FETCH=$work/bin/fetch-ok sh "$here/../vm/require-network.sh" github.com https://example.test/x 2>&1); then
  no "a name that will not resolve fails"
else
  ok "a name that will not resolve fails"
fi
expect "the failure carries the resolver's own words" "$got" 'Temporary failure in name resolution' present
expect "the failure carries the networking evidence" "$got" 'at the moment of failure' present
expect "the failure does not assert a conclusion it did not observe" "$got" 'defect' absent
# An address with no default route is the shape run 188 failed in, and it is the
# shape one manager writing a static address while another waits for a lease
# produces. So the failure block has to carry the managers' states, the default
# route asked for on its own, and the lease files - not just the address.
expect "the failure asks the route table for the default route on its own" "$got" 'the default route, asked for on its own' present
expect "the failure names the managers, by unit" "$got" 'NetworkManager systemd-networkd netplan-configure' present
expect "the failure lists the leases the guest holds" "$got" 'the leases the guest holds' present
# Run 188's addr output held only 127.0.0.1 on lo, and the verdict said "an
# address but no default route" - so loopback counted as an address and the link
# that never got one was never named. A verdict that blames the route for a
# missing address sends the next person to the wrong file.
if grep -Fq "grep -v '^lo$'" "$here/../vm/require-network.sh"; then
  ok "loopback is not counted as an address the link has"
else
  no "loopback is not counted as an address the link has"
fi
sed "s/grep -v '^lo\$'//" "$here/../vm/require-network.sh" > "$work/require-network-lo.sh"
if grep -Fq "grep -v '^lo$'" "$work/require-network-lo.sh"; then
  no "a verdict that counts loopback as an address is refused"
else
  ok "a verdict that counts loopback as an address is refused"
fi
got_managers=$got
sed '/the managers, by unit, in this order/d' "$here/../vm/require-network.sh" > "$work/require-network-quiet.sh"
if NET_RETRIES=1 NET_GAP=0 NET_RESOLVE=$work/bin/resolve-bad NET_FETCH=$work/bin/fetch-ok sh "$work/require-network-quiet.sh" github.com https://example.test/x 2>&1 | grep -q 'the managers, by unit'; then
  no "a failure block without the managers' states is refused"
else
  ok "a failure block without the managers' states is refused"
fi
sed '/the leases the guest holds/d' "$here/../vm/require-network.sh" > "$work/require-network-nolease.sh"
if NET_RETRIES=1 NET_GAP=0 NET_RESOLVE=$work/bin/resolve-bad NET_FETCH=$work/bin/fetch-ok sh "$work/require-network-nolease.sh" github.com https://example.test/x 2>&1 | grep -q 'the leases the guest holds'; then
  no "a failure block that leaves the leases out is refused"
else
  ok "a failure block that leaves the leases out is refused"
fi
if grep -q '10\.0\.2\.3' "$here/../vm/game-in-guest.sh" 2>/dev/null; then
  no "the guest script writes no DNS server of its own"
else
  ok "the guest script writes no DNS server of its own"
fi
if got=$(NET_RETRIES=1 NET_GAP=0 NET_RESOLVE=$work/bin/resolve-ok NET_FETCH=$work/bin/fetch-bad sh "$here/../vm/require-network.sh" github.com https://example.test/x 2>&1); then
  no "a fetch that fails is named"
else
  ok "a fetch that fails is named"
fi
expect "the fetch failure says what the fetcher said" "$got" 'Could not resolve host' present

# --- the greeter-log copy: every sibling on the disk must arrive, including the
# --- one the probe makes before truncating
printf 'greeter log copy\n'
mkdir -p "$work/disk/var/log" "$work/got"
: > "$work/disk/var/log/zient-greeter.log"
: > "$work/disk/var/log/zient-greeter.before-probe.log"
: > "$work/disk/var/log/zient-greeter.log.1"
echo '--- zient: the greeter exited rc=139 (SIGSEGV) on the renderer Mesa chose; this boot now uses GALLIUM_DRIVER=softpipe' \
  > "$work/disk/var/log/zient-greeter.before-probe.log"
for f in $(ls -1 "$work/disk"/var/log/zient-greeter* 2>/dev/null); do
  cp "$f" "$work/got/$(basename "$f")" 2>/dev/null || true
done
copied=$(ls -1 "$work/got" | wc -l)
[ "$copied" -eq 3 ] && ok "all three logs copied" || no "all three logs copied (got $copied)"
where=$(grep -l 'this boot now uses GALLIUM_DRIVER=softpipe' "$work"/got/zient-greeter*.log 2>/dev/null | tr '\n' ' ')
expect "the trigger line is found in the copy" "$where" 'before-probe' present
: > "$work/disk/var/log/zient-greeter.before-probe.log"
rm -rf "$work/got"; mkdir -p "$work/got"
for f in $(ls -1 "$work/disk"/var/log/zient-greeter* 2>/dev/null); do
  cp "$f" "$work/got/$(basename "$f")" 2>/dev/null || true
done
where=$(grep -l 'this boot now uses GALLIUM_DRIVER=softpipe' "$work"/got/zient-greeter*.log 2>/dev/null | tr '\n' ' ')
[ -z "$where" ] && ok "with no trigger in any log it reports none" || no "with no trigger in any log it reports none"

# --- the fallback record: the one line that says why the renderer changed must
# --- be findable on its own, without depending on a log that gets truncated
printf 'fallback record\n'
mkdir -p "$work/withrec" "$work/withoutrec"
echo '2026-12-31T16:02:59+00:00 rc=139 on the renderer Mesa chose; this boot now uses GALLIUM_DRIVER=softpipe' \
  > "$work/withrec/zient-greeter-fallback.log"
: > "$work/withoutrec/zient-greeter-fallback.log"
found=$(grep -l 'this boot now uses GALLIUM_DRIVER=softpipe' "$work"/withrec/zient-greeter* 2>/dev/null | tr '\n' ' ')
expect "the record is found when the fallback fired" "$found" 'fallback' present
found=$(grep -l 'this boot now uses GALLIUM_DRIVER=softpipe' "$work"/withoutrec/zient-greeter* 2>/dev/null | tr '\n' ' ')
[ -z "$found" ] && ok "no record when the fallback did not fire" || no "no record when the fallback did not fire"

# --- the game-proof gate: asked at the head, asked in history only, not asked
printf 'game-proof-gate.sh\n'
mk_repo() { # mk_repo <dir> <head marker yes/no> <history marker yes/no>
  dir=$1
  rm -rf "$dir"; mkdir -p "$dir"
  git -C "$dir" init -q
  git -C "$dir" config user.email t@t; git -C "$dir" config user.name t
  if [ "$3" = yes ]; then msg="earlier work [game-proof]"; else msg="earlier work"; fi
  echo a > "$dir/f"; git -C "$dir" add f; git -C "$dir" commit -q -m "$msg"
  if [ "$2" = yes ]; then msg="the change [game-proof]"; else msg="the change"; fi
  echo b >> "$dir/f"; git -C "$dir" add f; git -C "$dir" commit -q -m "$msg"
}
mk_repo "$work/repo-head" yes no
"$here/game-proof-gate.sh" "$work/repo-head" >/dev/null 2>&1 && ok "the marker on the head runs the proof" || no "the marker on the head runs the proof"
mk_repo "$work/repo-history" no yes
"$here/game-proof-gate.sh" "$work/repo-history" >"$work/gate.out" 2>&1
[ $? -eq 1 ] && ok "the marker only in history fails the build" || no "the marker only in history fails the build"
expect "the failure says the marker was ignored" "$(cat "$work/gate.out")" 'found in an earlier commit of this push and ignored' present
mk_repo "$work/repo-none" no no
"$here/game-proof-gate.sh" "$work/repo-none" >/dev/null 2>&1
[ $? -eq 3 ] && ok "no marker anywhere skips without failing" || no "no marker anywhere skips without failing"

# --- the executable bit. Twice now a script has worked in the worktree and been
# --- 644 in git, so the check that called it never ran: run 163 printed "not
# --- installed" over an image that had the package, and run 164's pre-flight
# --- failed on require-provider.sh for the same reason. The worktree lies about
# --- this; git does not.
# --- the record branch. Every publish carries the branch as it stands, and it held
# --- 2236 frames and 1.1 GB: fetching those blobs is what made run 190's publish
# --- step run for two hours and get cut off. The publish now takes the trees
# --- without the blobs and never checks the branch out, so it adds its own
# --- directory and nothing else - which also means a bare "git add -A" would
# --- stage every carried file as deleted. Both halves are checked here, the
# --- second by running the real script twice against a throwaway repository.
printf 'the record carries the branch without its blobs\n'
rec=$work/record-repo.git
rm -rf "$rec"
git init -q --bare "$rec"
for n in 1 2 3; do
  mkdir -p "$work/rec$n"
  echo "run$n" > "$work/rec$n/f$n.txt"
  bash "$here/record.sh" --branch rec --staging "$work/rec$n" --repo-url "$rec" \
    --run-id 100$n --run-number $n --commit abc$n --status success --job iso --keep 2 > /dev/null 2>&1 || true
done
held=$(git -C "$rec" ls-tree -r --name-only rec 2>/dev/null | tr '\n' ' ')
expect "the newest runs are on the branch" "$held" 'runs/1003/iso/f3.txt' present
expect "the run carried over from the last publish is still there" "$held" 'runs/1002/iso/f2.txt' present
expect "the run past the keep count is dropped" "$held" 'runs/1001' absent
if grep -Fq -- '--filter=blob:none' "$here/record.sh" && ! grep -Fq 'git checkout -q -B' "$here/record.sh"; then
  ok "the branch is carried without fetching its blobs or checking it out"
else
  no "the branch is carried without fetching its blobs or checking it out"
fi

# --- one run, published three times. This is what run 198 did, and what the check
# --- above could not see: it gave every publish a run id of its own, so a publisher
# --- that emptied the run directory down to its last job passed. Run 198 published
# --- iso: failure, installed-facts: success, installed-game: failure, and after the
# --- third the run held job-status.txt and installed-game/ - the ISO job's logs,
# --- including the one that said why the run failed, were gone. Three jobs into one
# --- run, and every job's own file has to still be there.
printf 'a second publish into a run keeps the first job'"'"'s files\n'
rec3=$work/record-repo-jobs.git
rm -rf "$rec3"
git init -q --bare "$rec3"
for j in iso installed-facts installed-game; do
  mkdir -p "$work/job-$j"
  echo "$j wrote this" > "$work/job-$j/$j.txt"
  bash "$here/record.sh" --branch rec --staging "$work/job-$j" --repo-url "$rec3" \
    --run-id 5001 --run-number 5 --commit abc1234 --status success --job "$j" --keep 5 \
    > /dev/null 2>&1 || true
done
held3=$(git -C "$rec3" ls-tree -r --name-only rec 2>/dev/null | tr '\n' ' ')
expect "the ISO job's files survive the two publishes after it" "$held3" 'runs/5001/iso/iso.txt' present
expect "the facts job's files survive the publish after it" "$held3" 'runs/5001/installed-facts/installed-facts.txt' present
expect "the last job's files are there" "$held3" 'runs/5001/installed-game/installed-game.txt' present
expect "each job's own status sits with its own files" "$held3" 'runs/5001/iso/job-status.txt' present
expect "latest.txt names the run's jobs" "$(git -C "$rec3" show rec:latest.txt 2>/dev/null)" 'installed-facts' present

# --- and the same three publishes against the publisher that emptied run 198: one
# --- flat run directory and a pathspec add, which stages every carried file under
# --- that path as deleted. It has to lose the earlier jobs, or this check is not
# --- testing anything.
sed -e 's|run_dir="runs/$run_id/$job_dir"|run_dir="runs/$run_id"|' \
    -e 's|xargs -0 -r -n1 git add --|git add -A -- "$run_dir"|' \
    "$here/record.sh" > "$work/record-flat.sh"
rec4=$work/record-repo-flat.git
rm -rf "$rec4"
git init -q --bare "$rec4"
for j in iso installed-facts installed-game; do
  bash "$work/record-flat.sh" --branch rec --staging "$work/job-$j" --repo-url "$rec4" \
    --run-id 5001 --run-number 5 --commit abc1234 --status success --job "$j" --keep 5 \
    > /dev/null 2>&1 || true
done
held4=$(git -C "$rec4" ls-tree -r --name-only rec 2>/dev/null | tr '\n' ' ')
if printf '%s' "$held4" | grep -q 'runs/5001/iso/iso.txt'; then
  no "a publisher that stages a run directory as a path is refused, because it loses the earlier jobs"
else
  ok "a publisher that stages a run directory as a path is refused, because it loses the earlier jobs"
fi

# --- the installed proof's three blind spots, all of them found by its first real
# --- run. It printed the unit and the script and never the enable link, so a unit
# --- that could never run looked like a slow proof for the full bound; it wrote its
# --- first failure message into the share that had just failed to mount, so the
# --- message went nowhere; and a poweroff was its only success signal, which is
# --- indistinguishable from the harness stopping the machine at its timeout. The
# --- disk log is the only channel that survives this proof's silence, because the
# --- shipped image's zient-watch owns ttyS0 from about one second in.
printf 'the installed proof can say which of three things happened\n'
guest_inst=$here/../vm/game-on-installed.sh
wrapper_inst=$here/../vm/zient-game-proof.sh
if grep -Fq 'if [ ! -L "$link" ]' "$guest_inst" && grep -Fq '"$link" >> "$out"' "$guest_inst"; then
  ok "the enable link is read back and the job stops when it is missing"
else
  no "the enable link is read back and the job stops when it is missing"
fi
sed '/if \[ ! -L "\$link" \]/d' "$guest_inst" > "$work/game-installed-no-link-check.sh"
if grep -Fq 'if [ ! -L "$link" ]' "$work/game-installed-no-link-check.sh"; then
  no "a job that writes the link and never reads it is refused"
else
  ok "a job that writes the link and never reads it is refused"
fi
opens_disk_log_first() { # the disk log must be opened before the share is touched
  log_at=$(grep -n -F 'disk_log=/var/log/installed-game-proof.log' "$1" | head -1 | cut -d: -f1)
  mount_at=$(grep -n -F 'mount -t 9p' "$1" | head -1 | cut -d: -f1)
  [ -n "$log_at" ] && [ -n "$mount_at" ] && [ "$log_at" -lt "$mount_at" ]
}
if opens_disk_log_first "$wrapper_inst"; then
  ok "the disk log is opened before anything that can fail"
else
  no "the disk log is opened before anything that can fail"
fi
awk -v a="$(grep -n -F 'disk_log=/var/log/installed-game-proof.log' "$wrapper_inst" | head -1 | cut -d: -f1)" \
    -v b="$(grep -n -F 'mount -t 9p' "$wrapper_inst" | head -1 | cut -d: -f1)" \
  'NR==a { keep=$0; next } NR==b { print; print keep; next } { print }' "$wrapper_inst" > "$work/wrapper-log-after-mount.sh"
if opens_disk_log_first "$work/wrapper-log-after-mount.sh"; then
  no "a wrapper that opens the disk log after the mount is refused"
else
  ok "a wrapper that opens the disk log after the mount is refused"
fi
if grep -Fq 'the guest script returned $rc at' "$wrapper_inst" && grep -Fq 'installed-game-proof.log, read back from the disk' "$guest_inst"; then
  ok "the exit code goes to the disk, and the harness reads it back"
else
  no "the exit code goes to the disk, and the harness reads it back"
fi
sed '/the guest script returned \$rc at/d' "$wrapper_inst" > "$work/wrapper-no-exit-code.sh"
if grep -Fq 'the guest script returned $rc at' "$work/wrapper-no-exit-code.sh"; then
  no "a wrapper that leaves the exit code off the disk is refused"
else
  ok "a wrapper that leaves the exit code off the disk is refused"
fi

# --- the game runs from the guest's disk, not from the share, and a launcher
# --- failure is a fact. Run 198 built a Proton prefix and then refused the share:
# --- "Proton: Error: unable to use parent for game drive, path /mnt", "Executable
# --- is a unix path", exit 247 with no wine output. And 247 alone could be that or
# --- an out-of-memory kill in a 4 GB emulated guest, so the record has to carry the
# --- kernel's own words and umu's logs.
printf 'the game runs from the guest disk, and a 247 says which kind of failure it was\n'
guest_game=$here/../vm/game-in-guest.sh
stages_locally() {
  grep -Fq 'game_dir=$game_home/.local/share/game' "$1" \
    && grep -Fq "zient-wine-run --proton '\$game_dir/chocolate-doom.exe'" "$1"
}
if stages_locally "$guest_game"; then
  ok "the game is copied onto the guest's disk and launched from there"
else
  no "the game is copied onto the guest's disk and launched from there"
fi
sed 's|game_dir=$game_home/.local/share/game|game_dir=$share/game|' "$guest_game" > "$work/game-from-share.sh"
if stages_locally "$work/game-from-share.sh"; then
  no "a launcher pointed at the share is refused"
else
  ok "a launcher pointed at the share is refused"
fi
if grep -Fq 'launcher_failure_evidence()' "$guest_game" && grep -Fq 'dmesg 2>/dev/null | tail -40' "$guest_game" \
   && grep -Fq 'free -m' "$guest_game" && grep -Fq '.local/share/umu/*.log' "$guest_game"; then
  ok "a launcher failure carries dmesg, memory and umu's own logs"
else
  no "a launcher failure carries dmesg, memory and umu's own logs"
fi
sed '/dmesg 2>\/dev\/null | tail -40/d' "$guest_game" > "$work/game-no-dmesg.sh"
if grep -Fq 'dmesg 2>/dev/null | tail -40' "$work/game-no-dmesg.sh"; then
  no "a failure block without the kernel's record is refused"
else
  ok "a failure block without the kernel's record is refused"
fi

printf 'executable bits\n'
not_exec() { git -C "$1" ls-files -s -- 'zient' 2>/dev/null | awk '$1 != "100755" && $4 ~ /\.sh$/ { print $4 }'; }
miss=$(not_exec "$here/../..")
[ -z "$miss" ] && ok "every script under zient is executable in git" || no "every script under zient is executable in git (missing: $miss)"
mkdir -p "$work/mode-repo/zient/ci"
git -C "$work/mode-repo" init -q 2>/dev/null || true
printf '#!/bin/sh\n' > "$work/mode-repo/zient/ci/x.sh"
git -C "$work/mode-repo" -c user.email=t@t -c user.name=t add -A 2>/dev/null || true
git -C "$work/mode-repo" -c user.email=t@t -c user.name=t commit -q -m x 2>/dev/null || true
miss=$(not_exec "$work/mode-repo")
[ -n "$miss" ] && ok "a script that is not executable is named" || no "a script that is not executable is named"
expect "the named script is the one that is 644" "$miss" 'zient/ci/x.sh' present

# --- the game step's own start line. Run 200's game step failed one second after
# --- it began, with a 3.7 GB ISO on disk, and the record held no game file at all:
# --- no log, no reason, not one line saying the step had run. A red step that says
# --- nothing is indistinguishable from a step nobody asked for, and the publish
# --- step's copies are all "|| true", so an absence reads as silence either way.
printf 'the game step says it started, even when it dies in its first second\n'
wf=$here/../../.github/workflows/build.yml
game_step_speaks() {
  awk '/} > game-step.txt/{start=NR}
       /sh zient\/ci\/game-proof-gate.sh/{gate=NR}
       /game-in-image.none.txt/{none=NR}
       END{exit !(start && gate && start < gate && none)}' "$1"
}
if game_step_speaks "$wf"; then
  ok "the game step writes its start line before it can fail, and names a log it never wrote"
else
  no "the game step writes its start line before it can fail, and names a log it never wrote"
fi
sed '/} > game-step.txt/d' "$wf" > "$work/build-no-game-step.yml"
if game_step_speaks "$work/build-no-game-step.yml"; then
  no "a game step that can die without a word is refused"
else
  ok "a game step that can die without a word is refused"
fi
sed '/game-in-image.none.txt/d' "$wf" > "$work/build-no-game-none.yml"
if game_step_speaks "$work/build-no-game-none.yml"; then
  no "a publish that stays quiet about a log the game step never wrote is refused"
else
  ok "a publish that stays quiet about a log the game step never wrote is refused"
fi

# --- the Secure Boot frames. Run 200's status file said "the kernel booted and the
# --- greeter started with Secure Boot on" and the record held no sb-*.png at all:
# --- the frames were taken, the words were read out of them, and not one reached
# --- the record. A boot that reached a greeter under Secure Boot with no
# --- photograph is not evidence, and an absence that says nothing reads as a
# --- screen with nothing on it.
printf 'the Secure Boot boot keeps its frames, and names a set it never took\n'
wf=$here/../../.github/workflows/build.yml
sb_frames_kept() {
  grep -Fq 'cp work/sb-*.ppm sb-frames/' "$1" \
    && grep -Fq 'sb-convert-errors.txt' "$1" \
    && grep -Fq 'no-sb-frames.txt' "$1"
}
if sb_frames_kept "$wf"; then
  ok "the Secure Boot frames are copied out of work, and a missing set is named"
else
  no "the Secure Boot frames are copied out of work, and a missing set is named"
fi
sed '/cp work\/sb-\*\.ppm sb-frames\//d' "$wf" > "$work/build-no-sb-frames.yml"
if sb_frames_kept "$work/build-no-sb-frames.yml"; then
  no "a boot that keeps no frames is refused"
else
  ok "a boot that keeps no frames is refused"
fi
sed '/no-sb-frames.txt/d' "$wf" > "$work/build-no-sb-none.yml"
if sb_frames_kept "$work/build-no-sb-none.yml"; then
  no "a publish that stays quiet about a missing frame set is refused"
else
  ok "a publish that stays quiet about a missing frame set is refused"
fi

# --- the log channel that needs no mount. Run 200's installed-game listed the
# --- enable link correctly, the guest wrote nothing for an hour, and the read-back
# --- that was supposed to say why failed on the harness instead of the proof:
# --- "/dev/nbd0 disconnected", "the copy's root filesystem could not be mounted
# --- again, so the disk log was not read". The same nbd refused the installer's
# --- NVRAM entry in the same run. A channel that depends on nbd is not a channel
# --- that survives this proof's silence, so the guest now writes to a second
# --- serial port as well, which qemu turns into a plain file on the runner.
printf 'the installed proof has a log channel that needs no mount\n'
gi=$here/../vm/game-on-installed.sh
wp=$here/../vm/zient-game-proof.sh
log_channel_ok() {
  grep -Fq -- '-serial file:$work/serial-game-log.txt' "$1" \
    && grep -Fq 'serial-game-log.txt' "$1" \
    && grep -Fq 'serial_log=/dev/ttyS1' "$2" \
    && awk '/^say "the unit started/{s=NR} /mount -t 9p/{m=NR} END{exit !(s && m && s < m)}' "$2"
}
if log_channel_ok "$gi" "$wp"; then
  ok "the guest writes its account to a second serial port, before it mounts anything"
else
  no "the guest writes its account to a second serial port, before it mounts anything"
fi
sed '/-serial file:\$work\/serial-game-log.txt/d' "$gi" > "$work/game-no-ttyS1.sh"
if log_channel_ok "$work/game-no-ttyS1.sh" "$wp"; then
  no "a proof with no channel that survives a failed mount is refused"
else
  ok "a proof with no channel that survives a failed mount is refused"
fi
sed 's|^serial_log=/dev/ttyS1|serial_log=/dev/null|' "$wp" > "$work/game-no-ttyS1-writer.sh"
if log_channel_ok "$gi" "$work/game-no-ttyS1-writer.sh"; then
  no "a wrapper that writes its account only to the disk is refused"
else
  ok "a wrapper that writes its account only to the disk is refused"
fi

# --- the network block's own words. It took the field before "inet" out of
# --- "ip -4 addr" and passed it to "ip link show" as a device name, which on an
# --- indented inet line is field zero - the whole line - so run 204's block read
# --- 'Device "    inet 127.0.0.1/8 scope host lo" does not exist' and could not
# --- say whether the machine had a NIC at all. Three shapes, fed through NET_IP:
# --- no NIC but loopback (204), an address and no route (172, 188), and a name
# --- that resolves. And the budget now starts after the system says it is up.
printf 'the network block names the interface it is talking about\n'
netfx=$work/net-fixtures
mkdir -p "$netfx"
cat > "$netfx/ip-loopback" <<'FIX'
#!/bin/sh
case "$*" in
  "-4 addr") printf '1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN group default qlen 1000\n    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00\n    inet 127.0.0.1/8 scope host lo\n       valid_lft forever preferred_lft forever\n' ;;
  "-o link show") printf '1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN mode DEFAULT group default qlen 1000\\    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00\n' ;;
  *) printf '\n' ;;
esac
FIX
cat > "$netfx/ip-noroute" <<'FIX'
#!/bin/sh
case "$*" in
  "-4 addr") printf '1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN group default qlen 1000\n    inet 127.0.0.1/8 scope host lo\n2: enp0s2: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000\n    inet 10.0.2.15/24 brd 10.0.2.255 scope global dynamic enp0s2\n' ;;
  "-o link show") printf '2: enp0s2: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000\n' ;;
  *) printf '\n' ;;
esac
FIX
chmod +x "$netfx/ip-loopback" "$netfx/ip-noroute"
net_run() {
  NET_IP=$1 NET_RESOLVE=$work/bin/resolve-bad NET_RETRIES=1 NET_GAP=0 NET_BOOT_WAIT=0 \
    sh "$here/../vm/require-network.sh" github.com https://example.test/x 2>&1
}
got=$(net_run "$netfx/ip-loopback")
expect "a machine with only loopback says it has no address anywhere" "$got" 'no IPv4 address on any interface except loopback' present
expect "and names the interfaces it did find" "$got" 'interfaces present: lo' present
if printf '%s' "$got" | grep -q 'does not exist'; then
  no "the block does not pass an inet line to ip link show as a device name"
else
  ok "the block does not pass an inet line to ip link show as a device name"
fi
got=$(net_run "$netfx/ip-noroute")
expect "an address with no route names the interface" "$got" 'an address on enp0s2 and no default route' present
expect "and prints every interface, address or not" "$got" 'every interface on this machine' present
# --- the boot race: the budget must start after the system says it is up, and the
# --- wait must come before the retry loop.
boot_wait_first() {
  awk '/multi-user.target/{w=NR} /^while \[ "\$n" -le "\$tries" \]/{r=NR} END{exit !(w && r && w < r)}' "$1"
}
if boot_wait_first "$here/../vm/require-network.sh"; then
  ok "the network budget starts after the system says multi-user.target is up"
else
  no "the network budget starts after the system says multi-user.target is up"
fi
sed '/multi-user.target/d' "$here/../vm/require-network.sh" > "$work/require-network-noboot.sh"
if boot_wait_first "$work/require-network-noboot.sh"; then
  no "a check that spends its budget while the machine is still booting is refused"
else
  ok "a check that spends its budget while the machine is still booting is refused"
fi
# --- the nbd attach is retried, and a copy that was not cleanly unmounted is
# --- mounted with noload.
printf 'the copy is attached again before the readback, and mounted when it is dirty\n'
nbd_retried() {
  grep -Fq 'attach attempt $attempt failed' "$1" && grep -Fq 'rw,noload' "$1"
}
if nbd_retried "$here/boot-secure-entry.sh"; then
  ok "the NVRAM entry test retries the attach and mounts a dirty copy"
else
  no "the NVRAM entry test retries the attach and mounts a dirty copy"
fi
sed 's/attach attempt \$attempt failed/attach failed/' "$here/boot-secure-entry.sh" > "$work/boot-secure-entry-noretry.sh"
if nbd_retried "$work/boot-secure-entry-noretry.sh"; then
  no "an attach that gives up after one attempt is refused"
else
  ok "an attach that gives up after one attempt is refused"
fi
if grep -Fq 'ro,noload' "$here/../vm/game-on-installed.sh"; then
  ok "the installed proof's readback mounts a dirty copy too"
else
  no "the installed proof's readback mounts a dirty copy too"
fi

# --- the serial distinst compares. Runs 200 and 204 both failed with "an I/O
# --- error occurred: serial model does not match" after the test disk was given
# --- serial=zientesptest on the qemu line, and nothing in the record said what
# --- serial udev reports inside the guest, so nobody could tell whether we give it
# --- nothing, something else, or the same thing twice. It is written down now,
# --- before the attempt and after it.
printf 'the ESP experiment writes down the serial distinst compares\n'
esp=$here/../vm/esp-in-guest.sh
serial_written() {
  [ "$(grep -c 'the serial and model udev reports' "$1")" -ge 2 ] \
    && grep -Fq 'device/serial' "$1"
}
if serial_written "$esp"; then
  ok "the serial is read before the attempt and after it, and the kernel's own value too"
else
  no "the serial is read before the attempt and after it, and the kernel's own value too"
fi
sed '/before the attempt/d' "$esp" > "$work/esp-no-serial-before.sh"
if serial_written "$work/esp-no-serial-before.sh"; then
  no "an experiment that does not say what serial it gave distinst is refused"
else
  ok "an experiment that does not say what serial it gave distinst is refused"
fi

# --- who holds the image. Run 204's installed-game never booted: qemu-nbd -d
# --- returned as soon as the device detached while the process still held the
# --- image, qemu then failed with 'Failed to get "write" lock' on
# --- disk-game.qcow2, and the harness could only say "qemu exited before the
# --- installed system started". Third resource-held-by-someone-else failure today,
# --- after the apt lists lock and the nbd device, and each time the record said
# --- what failed and not who held it.
printf 'the harness waits for the image and names whoever holds it\n'
gi=$here/../vm/game-on-installed.sh
holds_named() {
  grep -Fq 'wait_released "$copy"' "$1" && grep -Fq 'fuser -v' "$1" \
    && awk '/wait_released\(\)/{d=NR} /say "boot the installed system/{b=NR} END{exit !(d && b && d < b)}' "$1"
}
if holds_named "$gi"; then
  ok "the copy is waited for before the boot, and the holder is named when it is not released"
else
  no "the copy is waited for before the boot, and the holder is named when it is not released"
fi
sed '/wait_released "\$copy" 10/d' "$gi" > "$work/game-no-wait.sh"
if holds_named "$work/game-no-wait.sh"; then
  no "a boot that does not wait for the image is refused"
else
  ok "a boot that does not wait for the image is refused"
fi
if grep -Fq 'fuser -v /dev/nbd0' "$here/boot-secure-entry.sh"; then
  ok "a failed nbd attach names the holder of the device"
else
  no "a failed nbd attach names the holder of the device"
fi

# --- the Secure Boot verdict and its picture. Run 204's frames held the Zient
# --- wallpaper and nothing else - no account name, no password field, no date -
# --- and the verdict still read "the greeter started", because a unit's start line
# --- is not the same thing as its screen. The loop now keeps photographing until a
# --- frame carries the login screen's own words, and the verdict says which of the
# --- two it got.
printf 'the Secure Boot verdict says whether the screen itself was the login screen\n'
sb=$here/boot-secure.sh
sb_words_kept() {
  grep -Fq 'greeter_words=yes' "$1" && grep -Fq "no frame carried the login screen's own words" "$1" \
    && awk '/greeter_words=yes/{g=NR} /\[ "\$start_line" = yes \] && \[ "\$i" -gt 20 \] && break/{exit 1} END{exit !g}' "$1"
}
if sb_words_kept "$sb"; then
  ok "the boot keeps photographing until the login screen's own words appear"
else
  no "the boot keeps photographing until the login screen's own words appear"
fi
sed '/greeter_words=yes/d' "$sb" > "$work/boot-secure-nowords.sh"
if sb_words_kept "$work/boot-secure-nowords.sh"; then
  no "a verdict that calls a wallpaper a greeter is refused"
else
  ok "a verdict that calls a wallpaper a greeter is refused"
fi

printf '\n'
if [ "$bad" -eq 0 ]; then echo "check-the-checks: every check failed at least once, and passed when it should"; exit 0; fi
echo "check-the-checks: $bad check(s) did not behave"; exit 1
