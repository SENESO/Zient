#!/usr/bin/env bash
# The one thing a package has to pass before the repository will carry it.
#
#   gate.sh --deb FILE
#
# It installs that exact .deb and runs the smoke test the package declares in
# zient/apt/packages.d/<package>.conf. If either fails, the package does not
# enter the repository.
#
# Why the repository re-tests a package its own build already tested: the build
# proved the package it made works, and this proves the bytes that arrived are
# those bytes. An artifact can be replaced, an upload can truncate, and a
# package that installs but does nothing is exactly the failure this catches.
#
# A package with no conf file is refused, not passed. The conf is where a person
# wrote down what "this package works" means for it; without one there is no
# test to pass, and "no test" must not read as "passed".
#
# Needs root, because it installs. Run it under sudo in the workflow.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
conf_dir=$here/packages.d
deb=""

while [ $# -gt 0 ]; do
  case "$1" in
    --deb)      deb=$2; shift 2 ;;
    --conf-dir) conf_dir=$2; shift 2 ;;
    -h|--help)  sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "gate.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done

fail() { echo "gate: $*" >&2; exit 1; }
say()  { echo "== $*"; }

[ -n "$deb" ] || { echo "gate.sh: --deb is required" >&2; exit 2; }
[ -f "$deb" ] || fail "no such package: $deb"

package=$(dpkg-deb -f "$deb" Package)
version=$(dpkg-deb -f "$deb" Version)
arch=$(dpkg-deb -f "$deb" Architecture)
[ -n "$package" ] || fail "$deb does not say what package it is"

say "$package $version $arch"
echo "   $deb"
echo "   $(sha256sum "$deb" | cut -d' ' -f1)"

conf=$conf_dir/$package.conf
if [ ! -f "$conf" ]; then
  cat >&2 <<ZE_NOCONF
gate: $package has no smoke test declared.
  looked for: $conf
A package enters this repository only after its own smoke test passes, and the
conf file is where that test is named. Add one before publishing $package:
  ARTIFACT=$package
  SMOKE=path/to/smoke.sh
  SMOKE_DEPS=""
ZE_NOCONF
  exit 1
fi

ARTIFACT=""
SMOKE=""
SMOKE_DEPS=""
GATE_CONTAINER=""
# shellcheck disable=SC1090
. "$conf"
[ -n "$SMOKE" ] || fail "$conf names no SMOKE script"
[ -f "$here/../../$SMOKE" ] || fail "$conf names $SMOKE, which is not in the tree"

# A package can be built for a suite this runner is not. umu-launcher's debs
# carry compiled extensions tagged for one Python ABI, so the build Zient ships
# cannot run on a 24.04 runner at all - no dependency fixes that. When a conf
# names GATE_CONTAINER, the install and the smoke test happen inside that image
# instead of on the runner, which is the same test on the machine the package is
# for.
if [ -n "$GATE_CONTAINER" ] && [ "${ZIENT_GATE_IN_CONTAINER:-}" != "1" ]; then
  command -v docker > /dev/null 2>&1 \
    || fail "$package declares GATE_CONTAINER=$GATE_CONTAINER and there is no docker to run it with"
  tree=$(cd "$here/../.." && pwd)
  debdir=$(cd "$(dirname "$deb")" && pwd)
  inner=/deb/$(basename "$deb")
  say "gate: $package is for $GATE_CONTAINER, so this runs inside it"
  echo "   image $GATE_CONTAINER"
  echo "   package $inner"
  # Said where the run shows the image, because it is the one caveat: this is
  # Ubuntu's resolute, not Pop's build of it. The ABI and the package's declared
  # dependencies are the suite's, so executing here proves what running on a
  # resolute-based system proves; anything that differs in Pop's python3 would
  # need this image swapped, which is one line in the package's conf.
  docker run --rm \
    -v "$tree:/src" -v "$debdir:/deb:ro" -w /src \
    -e ZIENT_GATE_IN_CONTAINER=1 \
    "$GATE_CONTAINER" bash -c "
      set -e
      apt-get update -qq
      apt-get install -y -qq --no-install-recommends dpkg ca-certificates > /dev/null
      bash /src/zient/apt/gate.sh --deb $inner
    "
  exit $?
fi

if [ -n "$SMOKE_DEPS" ]; then
  say "test dependencies"
  # shellcheck disable=SC2086
  apt-get update -qq || fail "apt-get update failed while installing test dependencies"
  # shellcheck disable=SC2086
  apt-get install -y --no-install-recommends $SMOKE_DEPS > /dev/null \
    || fail "could not install the test dependencies: $SMOKE_DEPS"
  echo "   $SMOKE_DEPS"
fi

# A package of ours may depend on another package of ours - zient-wine-runtimes
# depends on zient-wine - so the gate has to know where our repository is before
# it installs anything. Run 50 of apt-repo failed here for exactly that reason:
# dpkg refused the dependency, apt "corrected" it by removing the package, and
# the gate reported a package that does not install. Nothing was wrong with the
# package; the machine had no repository to resolve it from.
repo_url=${ZIENT_APT_URL:-https://github.com/SENESO/Zient/releases/download/apt/}
if [ ! -f /etc/apt/trusted.gpg.d/zient-archive.gpg ] && [ -f "$here/zient-archive.gpg" ]; then
  say "our own repository, so a package can depend on another of ours"
  install -m 644 "$here/zient-archive.gpg" /etc/apt/trusted.gpg.d/zient-archive.gpg
  printf 'Types: deb\nURIs: %s\nSuites: ./\nComponents: \nSigned-By: /etc/apt/trusted.gpg.d/zient-archive.gpg\n' \
    "$repo_url" > /etc/apt/sources.list.d/zient.sources
  apt-get update -qq || fail "apt-get update failed against $repo_url"
  echo "   $repo_url"
  # What this machine can actually resolve for the packages this one depends on,
  # so the next failure of run 50's shape says "no candidate" rather than
  # "did not install". The dependency names come from the package itself.
  deps=$(dpkg-deb -f "$deb" Depends 2>/dev/null | tr ',' '\n' | sed 's/(.*//; s/|.*//' | awk '{print $1}' | grep -v '^$' || true)
  for dep in $deps; do
    policy=$(apt-cache policy "$dep" 2>/dev/null | sed -n '2p' | sed 's/^ *//')
    echo "   $dep: ${policy:-no candidate}"
  done
fi

say "install"
if ! dpkg -i "$deb" > /tmp/gate-dpkg.log 2>&1; then
  # A package whose dependencies are not on a clean machine is not a broken
  # package; let apt finish the job and then decide. A package that still will
  # not install after that is broken.
  echo "   dpkg wanted help with dependencies, letting apt resolve them"
  apt-get -f install -y > /tmp/gate-apt.log 2>&1 || true
  if ! dpkg -s "$package" > /dev/null 2>&1 || [ "$(dpkg-query -W -f '${Status}' "$package" 2>/dev/null)" != "install ok installed" ]; then
    echo "---- dpkg said ----" >&2
    tail -25 /tmp/gate-dpkg.log >&2
    echo "---- apt said ----" >&2
    tail -15 /tmp/gate-apt.log >&2
    fail "$package did not install"
  fi
fi
echo "   installed"

say "smoke test: $SMOKE"
ZIENT_DEB="$deb" ZIENT_PACKAGE="$package" ZIENT_VERSION="$version" \
  bash "$here/../../$SMOKE" || fail "$package installs but its smoke test failed, so it does not enter the repository"

say "gate: $package $version passed"
