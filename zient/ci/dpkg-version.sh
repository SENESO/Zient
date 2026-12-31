#!/bin/sh
# The version dpkg has installed for a package, read from a status file.
#
#   zient/ci/dpkg-version.sh /var/lib/dpkg/status zient-wine
#
# Prints the version, or "not installed". The obvious version of this was
# `grep -A1 "^Package: zient-wine$" | awk '/^Version:/'`, which never matches:
# the line after Package: is Status:, and Version: comes several lines further
# down. It reported every package as missing on every image. Run 156 printed
# "zient-wine: not installed" over an image whose own apt-proof.txt says
# "ii zient-wine 11.0-zient6".
status=${1:?usage: dpkg-version.sh <status file> <package>}
package=${2:?usage: dpkg-version.sh <status file> <package>}
version=$(awk -v pkg="$package" '
  $0 == "Package: " pkg { found = 1; next }
  found && /^Version:/ { print $2; exit }
  found && /^$/ { exit }
' "$status" 2>/dev/null)
printf '%s\n' "${version:-not installed}"
