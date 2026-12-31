#!/bin/sh
# Stage the kernel provider source where the chroot can see it.
#
#   stage-kernel.sh <iso staging dir> [source dir]
#
# mk/chroot.mk mounts the ISO staging tree at /iso inside the chroot, and
# scripts/chroot.sh builds the provider from /iso/zient/kernel/zient-kernel-hwe
# after /iso/zient/kernel/require-provider.sh has vouched for it. Runs 160 and
# 161 both stopped with "cannot open /iso/zient/kernel/require-provider.sh": the
# rule in mk/chroot.mk copied the package directory and nothing else, so the
# guard the chroot script calls was never staged.
#
# That guard cannot catch this itself - it is the file that went missing. So the
# staging is checked here, by name, and zient/ci/check-the-checks.sh runs this
# once with the guard present and once with it taken away.
set -eu
iso=${1:?usage: stage-kernel.sh <iso staging dir> [source dir]}
here=$(cd "$(dirname "$0")" && pwd)
src=${2:-$here/../kernel}

if [ ! -d "$src" ]
then
    echo "zient: the kernel provider source is not in the tree ($src)." >&2
    exit 1
fi

rm -rf "$iso/zient"
mkdir -p "$iso/zient"
cp -a "$src" "$iso/zient/kernel"

for need in require-provider.sh zient-kernel-hwe/DEBIAN/control
do
    if [ ! -e "$iso/zient/kernel/$need" ]
    then
        echo "zient: $need did not reach the chroot, at /iso/zient/kernel/$need." >&2
        echo "zient: scripts/chroot.sh calls it there, so the build stops with 'cannot open' and the" >&2
        echo "zient: kernel swap never runs. Runs 160 and 161 stopped exactly there." >&2
        exit 1
    fi
done
exit 0
