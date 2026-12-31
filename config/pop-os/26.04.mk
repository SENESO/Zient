DISTRO_NAME=Zient

ifeq ($(NVIDIA),1)
DISTRO_VOLUME_LABEL=$(DISTRO_NAME)_$(DISTRO_VERSION)_$(DISTRO_ARCH)_NVIDIA
else
DISTRO_VOLUME_LABEL=$(DISTRO_NAME)_$(DISTRO_VERSION)_$(DISTRO_ARCH)
endif

# Show splash screen
DISTRO_PARAMS+=quiet splash
ifeq ($(DISTRO_ARCH),arm64)
	# ARM systems do not default to using the graphical console
	DISTRO_PARAMS+=console=tty0
	# Disables BMC video on Thelio Astra
	DISTRO_PARAMS+=ast.modeset=0
endif

# DEB822 format system repositories, comment out to disable
DEB822:=1
APPS_URI:=http://apt.pop-os.org/proprietary
APPS_KEY=/etc/apt/trusted.gpg.d/pop-keyring-2017-archive.gpg

# Zient's own packages: a signed apt repository published by this repository's
# CI, carrying the packages we build ourselves (zient-wine and the rest).
# zient/apt/README.md says how it is built, signed and published.
#
# This is an address apt has to be able to reach. If the repository is not there
# yet, the first apt-get update inside the chroot fails and the image build dies
# with it, so the release is published before this line is used. Publishing an
# empty repository is part of that: apt is happy with a repository that holds no
# package, and not with one that answers 404.
#
# It is a flat repository, so the suite is ./ and the component is empty; that
# is apt's own way of saying the index sits beside the packages.
ZIENT_PKGS_URI:=https://github.com/SENESO/Zient/releases/download/apt/
ZIENT_PKGS_KEY=/etc/apt/trusted.gpg.d/zient-archive.gpg

# Repositories to be present in installed system
RELEASE_URI:=http://apt.pop-os.org/release
RELEASE_KEY=/etc/apt/trusted.gpg.d/pop-keyring-2017-archive.gpg

# Use proposed repositories instead, if requested
ifeq ($(PROPOSED),1)
RELEASE_URI:=http://apt.pop-os.org/staging/master
endif

# Packages to install
#TODO: cosmic-term is before pop-desktop to ensure it fulfills all x-terminal-emulator depends
# The kernel is Canonical's signed HWE build for 26.04, taken unmodified, as
# decided on 2026-12-23: it boots on the shim's key with no MOK enrolment, and
# keeps the Secure Boot story working on hardware that trusts only the 2023 CA.
# It is not named here because pop-server depends on "linux-system76 |
# linux-raspi": scripts/chroot.sh installs zient-kernel-hwe first, a provider
# package that carries that name and depends on linux-generic-hwe-26.04, so
# Pop's own unsigned mainline kernel is never installed.
DISTRO_PKGS=\
	dracut \
	systemd \
	cosmic-term \
	pop-desktop \
	zient-wine \
	zient-wine-runtimes \
	python3-umu-launcher

# zient-wine comes from Zient's own repository, which this image now carries and
# acquires from (ZIENT_PKGS_URI below). It is in DISTRO_PKGS rather than left
# optional because the image ships the Windows layer: without it a .exe on the
# desktop is an unknown file.

# Packages to install after (to avoid dependency issues)
POST_DISTRO_PKGS=system76-io-dkms
ifeq ($(DISTRO_ARCH),amd64)
POST_DISTRO_PKGS+=\
	system76-acpi-dkms \
	system76-dkms
endif

#TODO: rsync is added because it is not depended on by anything except distinst
# When distinst is removed from the installation, rsync is not available for
# syncing the recovery partition
POST_DISTRO_PKGS+=rsync

#TODO: systemd-boot is added because it is not depended on by anything
# This was broken out from the systemd package for 24.04 and should be
# added to pop-desktop and/or kernelstub
POST_DISTRO_PKGS+=systemd-boot

# Kernel command-line options for using dracut for live boot.
CDLABEL=$(subst .,\.,$(DISTRO_VOLUME_LABEL))
LIVE_BOOT_PARAMS=root=live:CDLABEL=$(CDLABEL) rd.live.image rd.live.dir=/CASPER_PATH rd.live.squashimg=filesystem.squashfs rd.live.overlay rd.live.debug=1

#TODO: revisit whether these kernel params need to be explicitly invoked
# This has been hard-set as a short term fix tied to the Nvidia ISOs'
# inability to successfully reach a GUI session with the state of
# COSMIC in the alpha ISO release.
ifeq ($(NVIDIA),1)
DISTRO_PARAMS+=modules_load=nvidia
DISTRO_PARAMS+=nvidia-drm.modeset=1
POST_DISTRO_PKGS+=nvidia-driver-595
ifeq ($(DISTRO_ARCH),amd64)
POST_DISTRO_PKGS+=amd-ppt-bin
endif
endif

# Staging branches to use when building ISO.
# No values is the same as building from release
# `branch-name` is equivalent to `apt-manage add popdev:branch-name -y`
STAGING_BRANCHES=

# Packages to have in live instance
LIVE_PKGS=\
	dmsetup \
	dracut \
	distinst \
	expect \
	gparted \
	pop-installer \
	pop-installer-dracut

# Packages to remove from installed system (usually installed as Recommends)
RM_PKGS=\
	fcitx5-pinyin-gui \
	gdm3 \
	gnome-online-accounts \
	gnome-shell \
	ibus-mozc \
	imagemagick-7.q16 \
	irqbalance \
	mozc-utils-gui \
	pop-installer-session \
	snapd \
	ubuntu-advantage-tools \
	ubuntu-minimal \
	ubuntu-session \
	ubuntu-wallpapers \
	unattended-upgrades \
	xul-ext-ubufox \
	yaru-theme-gnome-shell

# Packages not installed, but that may need to be discovered by the installer
MAIN_POOL=\
	at \
	dfu-programmer \
	efibootmgr \
	ethtool \
	grub-efi-$(DISTRO_ARCH) \
	grub-efi-$(DISTRO_ARCH)-bin \
	grub-efi-$(DISTRO_ARCH)-signed \
	hdparm \
	kernelstub \
	libfl2 \
	lm-sensors \
	pm-utils \
	pop-hp-vendor \
	pop-hp-vendor-dkms \
	pop-hp-wallpapers \
	postfix \
	powermgmt-base \
	python3-debian \
	python3-distro \
	python3-evdev \
	python3-systemd \
	system76-driver \
	system76-firmware-daemon \
	system76-wallpapers \
	xbacklight
# TODO: system76-driver deps should be revisited: https://github.com/pop-os/system76-driver/issues/292
MAIN_POOL+=\
	firmware-manager \
	firmware-manager-notify \
	firmware-manager-shared \
	gir1.2-notify-0.7 \
	gnome-shell-extension-system76-power \
	hidpi-daemon \
	python3-pydbus \
	python3-xlib \
	system76-power
ifeq ($(DISTRO_ARCH),amd64)
MAIN_POOL+=\
	grub-gfxpayload-lists \
	grub-pc \
	grub-pc-bin \
	libx86-1 \
	system76-oled \
	vbetool
endif

ifeq ($(NVIDIA),1)
MAIN_POOL+=\
	system76-driver-nvidia
endif

# Additional pool packages from the restricted set of packages
ifeq ($(DISTRO_ARCH),amd64)
RESTRICTED_POOL=\
	amd64-microcode \
	intel-microcode \
	iucode-tool
else
RESTRICTED_POOL=
endif

# Extra packages to install in the pool for use by iso creation
POOL_PKGS=\
	grub-efi-$(DISTRO_ARCH)-bin \
	grub-efi-$(DISTRO_ARCH)-signed \
	shim-signed

ifeq ($(HP),1)
DISTRO_VOLUME_LABEL=$(DISTRO_NAME)_$(DISTRO_VERSION)_$(DISTRO_ARCH)_HP
POST_DISTRO_PKGS+=\
	pop-hp-vendor \
	pop-hp-vendor-dkms \
	pop-hp-wallpapers
RM_PKGS+=\
	pop-wallpapers
LIVE_PKGS+=\
	dbus-x11
endif
