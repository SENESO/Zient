#!/usr/bin/env bash

set -e -x

export DEBIAN_FRONTEND=noninteractive
export HOME=/root
export LC_ALL=C

# Generate a machine ID
if [ -n "$(which dbus-uuidgen)" ]
then
    dbus-uuidgen > /etc/machine-id
    ln -sf /etc/machine-id /var/lib/dbus/machine-id
fi

if [ ! -f /run/systemd/resolve/stub-resolv.conf ]
then
    mkdir -p /run/systemd/resolve
    echo "nameserver 1.1.1.1" > /run/systemd/resolve/stub-resolv.conf
fi

# Correctly specify resolv.conf
ln -sf ../run/systemd/resolve/stub-resolv.conf /etc/resolv.conf

# Enable i386 on amd64 installs so that steam is installable out of the box
if [ "$(dpkg --print-architecture)" == "amd64" ]
then
    dpkg --add-architecture i386
fi

# Add APT key
if [ -n "${KEY}" ]
then
    echo "Adding APT key: ${KEY}"
    cp -v "${KEY}" /etc/apt/trusted.gpg.d/
fi

# Add all distro PPAs
if [ $# -gt 0 ]
then
    echo "Enabling repository source"
    ENABLE_SOURCE=--enable-source
    for repo in "$@"
    do
        if [ "$repo" == "--" ]
        then
            echo "Disabling repository source"
            ENABLE_SOURCE=
        else
            echo "Adding repository '$repo'"
            if [[ "${repo}" == "deb "* ]]
            then
                echo "${repo}" >> /etc/apt/sources.list
                if [ -n "${ENABLE_SOURCE}" ]
                then
                    echo "${repo}" | sed 's/^deb /deb-src /' >> /etc/apt/sources.list
                fi
            else
                add-apt-repository ${ENABLE_SOURCE} --yes "${repo}"
            fi
        fi
    done
fi

if [ -n "${STAGING_BRANCHES}" ]
then
    if ! command -v apt-manage; then
        echo "Installing python3-repolib to add requested staging branches"
        apt-get update -y
        apt-get install -y python3-repolib
    fi

    for branch in $STAGING_BRANCHES; do
      echo "Adding preference for '$branch'"
      apt-manage add "popdev:${branch}" -y
    done
fi

# Update package definitions
if [ -n "${UPDATE}" ]
then
    apt-get update -y
fi

# Upgrade installed packages
if [ -n "${UPGRADE}" ]
then
    apt-get upgrade -y --allow-downgrades
fi

# Zient: the kernel. The recorded decision of 2026-12-23 is to take Canonical's
# signed HWE kernel unmodified, keep everything else Pop's, and rebuild third
# party modules against the Ubuntu ABI. It cannot simply replace Pop's package:
# pop-server depends on "linux-system76 | linux-raspi", so without a provider
# apt installs Pop's own unsigned mainline kernel alongside the signed one. The
# provider is built from zient/kernel/zient-kernel-hwe, installed first, and
# carries that name so the dependency resolves to it.
# Zient: the kernel provider source must be in the chroot. mk/chroot.mk puts it
# there; if it is missing, this stops the build by name rather than letting apt
# satisfy pop-server with Pop's own kernel and shipping the wrong kernel in a
# green run. The guard lives in zient/kernel/require-provider.sh so that
# zient/ci/check-the-checks.sh can watch it refuse.
sh /iso/zient/kernel/require-provider.sh /iso/zient/kernel/zient-kernel-hwe
rm -rf /tmp/zient-kernel-hwe /tmp/zient-kernel-hwe.deb
cp -a /iso/zient/kernel/zient-kernel-hwe /tmp/zient-kernel-hwe
chown -R root:root /tmp/zient-kernel-hwe
dpkg-deb --build /tmp/zient-kernel-hwe /tmp/zient-kernel-hwe.deb
apt-get install -y /tmp/zient-kernel-hwe.deb
# Zient: which kernel the provider actually resolved to, said out loud. Run 163
# installed linux-generic-hwe-26.04 7.0.0-14.14 while resolute-updates carries
# 7.0.0-56.56, and the whole harness was happy, because "the provider installed"
# is a different statement from "the kernel we chose is on the image". The lists
# are refreshed here so apt is answering from current indexes, and the two
# versions are compared by name.
apt-get update -y
# apt satisfies a dependency it already has and does not upgrade it. Run 165 is
# that, exactly: linux-generic-hwe-26.04 7.0.0-14.14 was already installed, the
# provider's Depends was met by it, and 7.0.0-56.56 sat in the candidate slot
# untouched. The kernel the swap was agreed for is the newest the archive offers,
# so it is asked for by name rather than left to dependency resolution.
apt-get install -y --only-upgrade linux-generic-hwe-26.04
zient_kernel_installed=$(dpkg-query -W -f='${Version}' linux-generic-hwe-26.04 2>/dev/null || echo none)
zient_kernel_candidate=$(apt-cache policy linux-generic-hwe-26.04 2>/dev/null | awk '/Candidate:/ { print $2; exit }')
echo "zient: linux-generic-hwe-26.04 installed=$zient_kernel_installed candidate=$zient_kernel_candidate"
sh /iso/zient/kernel/require-version.sh "$zient_kernel_installed" "${zient_kernel_candidate:-none}"

# Install packages
if [ -n "${INSTALL}" ]
then
    echo "Installing packages: ${INSTALL}"
    apt-get install -y ${INSTALL}
fi

if [ -n "${LANGUAGES}" ]
then
    pkgs=""
    for language in ${LANGUAGES}
    do
        echo "Adding language '$language'"
        pkgs+=" $(XDG_CURRENT_DESKTOP=GNOME check-language-support --show-installed --language="$language")"
    done
    if [ -n "$pkgs" ]
    then
        apt-get install -y --no-install-recommends $pkgs
    fi
fi

# Remove packages
if [ -n "${PURGE}" ]
then
    echo "Removing packages: ${PURGE}"
    apt-get purge -y ${PURGE}
fi

# Remove unnecessary packages
if [ -n "${AUTOREMOVE}" ]
then
    apt-get autoremove --purge -y
fi

# Download main pool packages
if [ -n "${MAIN_POOL}" ]
then
    mkdir -p "/iso/pool/main"
    chown -R _apt "/iso/pool/main"
    pushd "/iso/pool/main"
        apt-get download ${MAIN_POOL}
    popd
fi

# Download restricted pool packages
if [ -n "${RESTRICTED_POOL}" ]
then
    mkdir -p "/iso/pool/restricted"
    chown -R _apt "/iso/pool/restricted"
    pushd "/iso/pool/restricted"
        apt-get download ${RESTRICTED_POOL}
    popd
fi

# Remove apt files
if [ -n "${CLEAN}" ]
then
    apt-get clean -y
fi

# Remove temporary files
rm -rf /tmp/*

# Remove machine ID
rm -f /var/lib/dbus/machine-id
