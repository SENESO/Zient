#!/bin/sh
# The kernel the provider resolved to must be the one the archive offers.
#
#   require-version.sh <installed version> <candidate version>
#
# Run 163 installed linux-generic-hwe-26.04 7.0.0-14.14 while resolute-updates
# carries 7.0.0-56.56. Every check in the harness was happy: the provider was
# installed, the name resolved, and the disk carried a Canonical kernel. It was
# just not the kernel the swap was agreed for, and nothing said so. "The provider
# installed" is not the same statement as "the kernel we chose is on the image".
set -eu
installed=${1:?usage: require-version.sh <installed version> <candidate version>}
candidate=${2:?usage: require-version.sh <installed version> <candidate version>}
if [ "$installed" != "$candidate" ]
then
    echo "zient: the kernel on this image is not the newest the archive offers, so it is not the" >&2
    echo "zient: kernel the swap was agreed for. Installed $installed, candidate $candidate." >&2
    echo "zient: fix the resolution, not the number; nothing downstream should work around it." >&2
    exit 1
fi
exit 0
