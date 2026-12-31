#!/bin/sh
# The kernel provider source must be inside the chroot, or the image ships the
# wrong kernel while looking like the swap happened.
#
#   require-provider.sh /iso/zient/kernel/zient-kernel-hwe
#
# Run 157 built green and shipped Pop's kernel: mk/chroot.mk copies only the two
# scripts into the chroot, the guard in chroot.sh found no provider, skipped it,
# and apt satisfied pop-server the only way left - by installing linux-system76.
# Nothing said so. This exits non-zero and says so.
source=${1:?usage: require-provider.sh <path to the provider source>}
if [ ! -d "$source" ]
then
    echo "zient: the kernel provider source is not in the chroot ($source)." >&2
    echo "zient: without it apt satisfies pop-server by installing Pop's own kernel, and the image" >&2
    echo "zient: ships the wrong kernel while looking like the swap happened. Run 157 did exactly that." >&2
    exit 1
fi
exit 0
