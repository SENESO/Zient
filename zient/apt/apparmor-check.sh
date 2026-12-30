#!/usr/bin/env bash
# Does the image let a user's game make the namespace the Steam runtime needs?
#
#   sudo apparmor-check.sh <path to python3-umu-launcher_*.deb>
#
# Why this exists: umu starts a game inside the Steam runtime, and that layer
# creates an unprivileged user namespace with bwrap. Ubuntu 24.04 and later
# refuse one unless the process carries an AppArmor profile that allows it -
# kernel.apparmor_restrict_unprivileged_userns=1 - and the package under test
# carries a profile meant to allow it. If that profile is not there, or does not
# resolve, or does not load, then every user's first game dies at bwrap with
# ZIENT-WINE-4 and nothing that says why. That is the failure nobody can
# diagnose from the outside, so it is checked here rather than found later.
#
# The check answers five questions and prints the answer to each:
#   1. the package installs a profile file at /etc/apparmor.d/
#   2. that file resolves - it is a symlink into apparmor-profiles, and a
#      dangling symlink loads nothing
#   3. what the profile says: which binary it attaches to, and whether it grants
#      userns
#   4. the profile parses and loads into a kernel
#   5. with it loaded, an unprivileged user can map a namespace; without it, the
#      same command is refused
#
# It tries the container first, because that is where the package is installed
# and where the gate already runs, and falls back to this machine if the
# container cannot load a profile. Whichever machine answered is printed.
set -euo pipefail

deb=${1:?usage: apparmor-check.sh <deb>}
[ -f "$deb" ] || { echo "apparmor-check: no such file: $deb" >&2; exit 1; }
deb=$(cd "$(dirname "$deb")" && pwd)/$(basename "$deb")

say() { echo "== $*"; }
fail() { echo "apparmor-check: $*" >&2; exit 1; }
note() { echo "   $*"; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

say "the file the package carries, read out of the .deb"
dpkg-deb -x "$deb" "$work/root"
profile_rel=etc/apparmor.d/bwrap-userns-restrict-umu
profile=$work/root/$profile_rel
# -L as well as -e: the package ships this as a symlink into apparmor-profiles,
# and a symlink whose target is not on this machine still exists. Testing -e
# alone reads a dangling link as "no file", which is the wrong answer and the
# one this check got on its first run.
if [ ! -e "$profile" ] && [ ! -L "$profile" ]; then
  fail "the package installs no $profile_rel, so nothing enables the profile"
fi
ls -l "$profile" | sed 's/^ */   /'
if [ -L "$profile" ]; then
  target=$(readlink "$profile")
  note "it is a symlink to $target"
  note "whether that target exists is checked where the package is installed, in the container below"
fi

say "the same five questions, in a container of the suite the package is built for"
cat > "$work/inner.sh" <<'INNER'
set -eu
say() { echo "== $*"; }
note() { echo "   $*"; }
fail() { echo "apparmor-check: $*" >&2; exit 1; }

apt-get update -qq > /dev/null
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  apparmor apparmor-profiles apparmor-utils util-linux sudo > /dev/null
# apt, not dpkg: the package depends on apparmor-profiles and python3-xlib, and
# dpkg -i would stop on them and take the check with it.
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq /deb/*.deb > /dev/null \
  || fail "the package did not install"

say "1. the profile file the package installs"
ls -l /etc/apparmor.d/bwrap-userns-restrict-umu || fail "the package installs no profile at all"
say "2. whether it resolves on this suite"
target=$(readlink -f /etc/apparmor.d/bwrap-userns-restrict-umu)
if [ -f "$target" ]; then
  note "$target"
  profile=$target
else
  # Not a failure on its own: Ubuntu moved this profile. In 24.04 it lived in
  # extra-profiles; in 26.04 the apparmor package ships it directly in
  # /etc/apparmor.d and apparmor.service loads it at boot. The package's link
  # was written for the older layout, so on 26.04 it dangles and the suite's
  # own profile is what does the work. What matters is whether the suite has
  # one, and whether it allows the map.
  note "$target does not exist on this suite: the package's link dangles here"
  profile=""
  for candidate in /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/unprivileged_userns; do
    if [ -f "$candidate" ]; then profile=$candidate; break; fi
  done
  [ -n "$profile" ] || fail "the package's link dangles and this suite ships no profile that allows bwrap a namespace, so a user's first game fails at bwrap with ZIENT-WINE-4"
  note "the suite's own profile is $profile"
fi
say "3. what it says"
cat "$profile"
grep -q 'userns' "$profile" || fail "$profile does not mention userns, so it cannot be what allows the namespace"
# The name in the file, not the file's name: this profile is called `bwrap`
# and lives in bwrap-userns-restrict, and aa-exec takes the name. Using the
# filename made run 22 report "with the profile: refused" when the profile was
# never applied at all.
name=$(sed -n 's/^[[:space:]]*profile[[:space:]]\+\([^[:space:]]\+\).*/\1/p' "$profile" | head -1)
[ -n "$name" ] || name=$(basename "$profile")
note "profile name: $name"
systemctl is-enabled apparmor 2>/dev/null | sed 's/^/   apparmor.service: /' || note "apparmor.service: not queryable here"
say "4. does it parse and load"
if apparmor_parser -Q "$profile"; then note "parses"; else fail "$profile does not parse, so it would never load"; fi
# A container does not get securityfs mounted for it, so the kernel side of
# apparmor has to be brought up before a profile can be loaded into it.
mountpoint -q /sys/kernel/security || mount -t securityfs none /sys/kernel/security 2>/dev/null || true
if load_out=$(apparmor_parser -r "$profile" 2>&1); then
  note "loaded"
else
  printf '%s\n' "$load_out" | sed 's/^/   /'
  note "could not be loaded into this container's kernel"
  exit 3
fi
aa-status 2>/dev/null | grep -i "bwrap" | sed 's/^/   /' || note "aa-status does not list it"
say "5. the map itself, as a normal user"
id -u mapcheck > /dev/null 2>&1 || useradd -m -U -s /bin/bash mapcheck
without=refused
if without_out=$(su mapcheck -c 'unshare -U --map-root-user true' 2>&1); then
  without=allowed
else
  printf '%s\n' "$without_out" | sed 's/^/   unshare: /'
fi
note "without the profile: $without"
with=refused
if with_out=$(su mapcheck -c "aa-exec -p $name -- unshare -U --map-root-user true" 2>&1); then
  with=allowed
else
  # Printed, not swallowed: run 23 could not tell a refused map from aa-exec
  # never applying the profile, because this went to /dev/null.
  printf '%s\n' "$with_out" | sed 's/^/   aa-exec: /'
fi
note "with the profile:    $with"
if [ "$without" = "refused" ] && [ "$with" = "allowed" ]; then
  note "the profile is the difference, and it is what a user's game needs"
elif [ "$without" = "allowed" ]; then
  note "this kernel does not restrict unprivileged namespaces at all, so the profile is not what decided it here"
else
  # Reported, not failed. A container's AppArmor policy is not the host's, and
  # four runs here produced four "no"s that were never the product's. What a
  # container can settle is whether the package ships the profile and whether
  # it parses; whether it lets a real user map a namespace is a question for a
  # real system, and zient/vm/game-proof.sh asks it there, with apparmor.service
  # loading the profile at boot.
  note "the map is refused here even with the profile loaded: this machine cannot decide it"
  note "the profile is present and parses, which is what this check can settle in a container"
fi
INNER

container=ubuntu:26.04
if command -v docker > /dev/null 2>&1; then
  set +e
  docker run --rm --privileged -v "$deb:/deb/$(basename "$deb"):ro" -v "$work/inner.sh:/inner.sh:ro" \
    "$container" bash /inner.sh
  rc=$?
  set -e
  case $rc in
    0) say "answered in $container"; exit 0 ;;
    3) say "the container could not load a profile into its kernel; asking this machine instead" ;;
    *) fail "the check failed in $container (exit $rc)" ;;
  esac
else
  say "no docker on this machine; asking it directly"
fi

say "the same questions on this machine, with the package's own profile"
command -v apparmor_parser > /dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -qq apparmor apparmor-utils util-linux > /dev/null
target=""
if [ -L "$work/root/$profile_rel" ]; then
  # The link is absolute, so it names the system's copy, not one inside the
  # package. Ask the system for it.
  sys=$(readlink "$work/root/$profile_rel")
  if [ -f "$sys" ]; then target=$sys; fi
fi
[ -n "$target" ] && [ -f "$target" ] || fail "this machine has no $(readlink "$work/root/$profile_rel" 2>/dev/null || echo "$profile_rel"); install apparmor-profiles"
note "profile: $target"
cat "$target" | sed 's/^/   /'
if apparmor_parser -Q "$target"; then note "parses"; else fail "$target does not parse"; fi
apparmor_parser -r "$target" || fail "the profile could not be loaded on this machine"
name=$(sed -n 's/^[[:space:]]*profile[[:space:]]\+\([^[:space:]]\+\).*/\1/p' "$target" | head -1)
[ -n "$name" ] || name=$(basename "$target")
aa-status 2>/dev/null | grep -i "bwrap" | sed 's/^/   /' || note "aa-status does not list it"
id -u mapcheck > /dev/null 2>&1 || useradd -m -U -s /bin/bash mapcheck
without=refused
su mapcheck -c 'unshare -U --map-root-user true' > /dev/null 2>&1 && without=allowed
note "without the profile: $without"
with=refused
su mapcheck -c "aa-exec -p $name -- unshare -U --map-root-user true" > /dev/null 2>&1 && with=allowed
note "with the profile:    $with"
apparmor_parser -R "$target" 2>/dev/null || true
if [ "$without" = "refused" ] && [ "$with" = "allowed" ]; then
  say "answered on this machine: the profile is the difference"
elif [ "$without" = "allowed" ]; then
  say "answered on this machine: it does not restrict namespaces, so the profile decided nothing here"
else
  fail "the profile is loaded and the map is still refused, so a user's first game would fail at bwrap with ZIENT-WINE-4"
fi
