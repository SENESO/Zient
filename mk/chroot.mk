$(BUILD)/debootstrap:
	mkdir -p $(BUILD)

	# Remove old debootstrap
	sudo rm -rf "$@" "$@.partial"

	# Install using debootstrap
	if ! sudo debootstrap \
		--arch=$(DISTRO_ARCH) \
		"$(UBUNTU_CODE)" \
		"$@.partial" \
		"$(UBUNTU_MIRROR)"; \
	then \
		cat "$@.partial/debootstrap/debootstrap.log"; \
		false; \
	fi

	sudo touch "$@.partial"
	sudo mv "$@.partial" "$@"

$(BUILD)/chroot: $(BUILD)/debootstrap
	# Unmount chroot if mounted
	scripts/unmount.sh "$@.partial"

	# Remove old chroot
	sudo rm -rf "$@" "$@.partial"

	# Copy chroot
	sudo cp -a "$<" "$@.partial"

	# Make temp directory for modifications
	sudo rm -rf "$@.partial/iso"
	sudo mkdir -p "$@.partial/iso"

	# Copy chroot script
	sudo cp "scripts/chroot.sh" "$@.partial/iso/chroot.sh"
	sudo cp "scripts/repos.sh" "$@.partial/iso/repos.sh"

	# Zient: the kernel provider package is built inside the chroot, so its source
	# has to be there. Run 157 built and shipped Pop's kernel anyway, because this
	# copy was missing and the guard in chroot.sh skipped the provider instead of
	# failing - the image booted vmlinuz-7.3.9-76070309-generic while the change
	# looked applied. Runs 160 and 161 then stopped at "cannot open
	# /iso/zient/kernel/require-provider.sh": this rule copied the package directory
	# alone, so the guard chroot.sh calls was never staged. The staging is a script
	# now, and it checks what it staged before the chroot is entered.
	sudo sh "zient/ci/stage-kernel.sh" "$@.partial/iso"

	# Mount chroot
	"scripts/mount.sh" "$@.partial"

	# Workaround for dracut issue on 26.04 when nvidia driver runs update-initramfs with host kernel
	sudo mkdir -p "$@.partial/lib/modules/$(shell uname -r)"

	# Zient: the chroot script below runs apt against the Pop! archive, and their
	# own key export comes after it, so apt refuses the repo before the key can
	# exist inside the chroot - runs 7 and 8 both died exactly there with
	# "NO_PUBKEY 204DD8AEC33A7AFF ... The repository is not signed". Same key,
	# put in place first. Nothing else about their order changes.
	sudo mkdir -p "$@.partial/etc/apt/trusted.gpg.d"
	gpg --batch --yes --export "204DD8AEC33A7AFF" \
		| sudo tee "$@.partial/etc/apt/trusted.gpg.d/pop-keyring-2017-archive.gpg" > /dev/null

	# Zient's own package repository key. It goes in here, before anything can
	# ask for it, for the same reason the key above does: apt refuses a source
	# whose key is missing, and that source is added further down this same rule.
	sudo install -m 644 "zient/apt/zient-archive.gpg" \
		"$@.partial/etc/apt/trusted.gpg.d/zient-archive.gpg"

	# Install dependencies of chroot script
	sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
		"UPDATE=1 \
		UPGRADE=1 \
		INSTALL=\"--no-install-recommends gnupg software-properties-common\" \
		AUTOREMOVE=1 \
		CLEAN=1 \
		/iso/chroot.sh"

	# Copy GPG public key for Pop staging repositories
	gpg --batch --yes --export "204DD8AEC33A7AFF" | sudo tee "$@.partial/iso/pop-keyring-2017-archive.gpg" > /dev/null

	# Clean APT sources
	sudo truncate --size=0 "$@.partial/etc/apt/sources.list"

	# Temporarily set apt preferences
	sudo cp "data/apt-preferences" "$@.partial/etc/apt/preferences.d/pop-iso"

	# Copy kernelstub configuration
	sudo mkdir "$@.partial/etc/kernelstub"
	sudo cp "data/$(DISTRO_ARCH)/kernelstub" "$@.partial/etc/kernelstub/configuration"

	# Setup DEB822 format repos on 20.10 or later
	if [ -n "${DEB822}" ]; then \
		sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
			"FILENAME=\"/etc/apt/sources.list.d/system.sources\" \
			NAME=\"${DISTRO_NAME} System Sources\" \
			TYPES=\"deb deb-src\" \
			URIS=\"${UBUNTU_MIRROR}\" \
			SUITES=\"$(UBUNTU_CODE) $(UBUNTU_CODE)-security $(UBUNTU_CODE)-updates $(UBUNTU_CODE)-backports\" \
			COMPONENTS=\"main restricted universe multiverse\" \
			SIGNED_BY=\"${UBUNTU_KEY}\" \
			/iso/repos.sh"; \
	fi

	# Add release URIs
	if [ -n "${RELEASE_URI}" ]; then \
		sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
			"FILENAME=\"/etc/apt/sources.list.d/${DISTRO_CODE}-release.sources\" \
			NAME=\"${DISTRO_NAME} Release Sources\" \
			TYPES=\"deb deb-src\" \
			URIS=\"${RELEASE_URI}\" \
			SUITES=\"${UBUNTU_CODE}\" \
			COMPONENTS=\"main\" \
			SIGNED_BY=\"${RELEASE_KEY}\" \
			/iso/repos.sh"; \
	fi

	# Zient's own packages, from the repository this repository publishes.
	# A flat repository: ./ is the suite and the component is empty, which is
	# how apt is told that the index sits beside the packages instead of under
	# dists/. The key was put in place at the top of this rule.
	if [ -n "${ZIENT_PKGS_URI}" ]; then \
		sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
			"FILENAME=\"/etc/apt/sources.list.d/zient-packages.sources\" \
			NAME=\"${DISTRO_NAME} Packages\" \
			TYPES=\"deb\" \
			URIS=\"${ZIENT_PKGS_URI}\" \
			SUITES=\"./\" \
			COMPONENTS=\"\" \
			SIGNED_BY=\"${ZIENT_PKGS_KEY}\" \
			/iso/repos.sh"; \
	fi

	# Run chroot script
	sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
		"KEY=\"/iso/pop-keyring-2017-archive.gpg\" \
		STAGING_BRANCHES=\"$(STAGING_BRANCHES)\" \
		UPDATE=1 \
		UPGRADE=1 \
		INSTALL=\"$(DISTRO_PKGS)\" \
		LANGUAGES=\"$(LANGUAGES)\" \
		PURGE=\"$(RM_PKGS)\" \
		AUTOREMOVE=1 \
		CLEAN=1 \
		/iso/chroot.sh \
		$(DISTRO_REPOS)"

	# Add extra URIS
	if [ -n "${APPS_URI}" ]; then \
		sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
			"FILENAME=\"/etc/apt/sources.list.d/${DISTRO_CODE}-apps.sources\" \
			NAME=\"${DISTRO_NAME} Applications\" \
			TYPES=\"deb\" \
			URIS=\"${APPS_URI}\" \
			SUITES=\"${UBUNTU_CODE}\" \
			COMPONENTS=\"main\" \
			SIGNED_BY=\"${APPS_KEY}\" \
			/iso/repos.sh"; \
	fi

	# Rerun chroot script to install POST_DISTRO_PKGS
	sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
		"INSTALL=\"$(POST_DISTRO_PKGS)\" \
		PURGE=\"$(RM_PKGS)\" \
		AUTOREMOVE=1 \
		CLEAN=1 \
		/iso/chroot.sh"

	# Remove apt preferences
	sudo rm "$@.partial/etc/apt/preferences.d/pop-iso"

	# Remove workaround for dracut issue on 26.04
	sudo rmdir --ignore-fail-on-non-empty "$@.partial/lib/modules/$(shell uname -r)"

	# Unmount chroot
	"scripts/unmount.sh" "$@.partial"

	sudo rm -rf "$@.partial"/root/.launchpadlib

	# Remove temp directory for modifications
	sudo rm -rf "$@.partial/iso"

	sudo touch "$@.partial"
	sudo mv "$@.partial" "$@"

$(BUILD)/chroot.tag: $(BUILD)/chroot
	sudo $(CHROOT) "$<" /bin/bash -e -c "dpkg-query -W --showformat='\$${Package}\t\$${Version}\n'" > "$@"

$(BUILD)/live: $(BUILD)/chroot
	# Unmount chroot if mounted
	scripts/unmount.sh "$@.partial"

	# Remove old chroot
	sudo rm -rf "$@" "$@.partial"

	# Copy chroot
	sudo cp -a "$<" "$@.partial"

	# Make temp directory for modifications
	sudo rm -rf "$@.partial/iso"
	sudo mkdir -p "$@.partial/iso"

	# Copy chroot script
	sudo cp "scripts/chroot.sh" "$@.partial/iso/chroot.sh"

	# Zient: this rule runs /iso/chroot.sh too, so it needs the kernel provider
	# staged beside it exactly like the chroot rule above. Run 162 fixed the
	# chroot rule and died one rule later at "cannot open
	# /iso/zient/kernel/require-provider.sh". Every rule that hands chroot.sh to a
	# chroot stages the provider; zient/ci/check-the-checks.sh walks this file and
	# fails if one of them does not.
	sudo sh "zient/ci/stage-kernel.sh" "$@.partial/iso"

	# Copy console-setup script
	sudo cp "scripts/console-setup.sh" "$@.partial/iso/console-setup.sh"

	# Mount chroot
	"scripts/mount.sh" "$@.partial"

	# Copy GPG public key for APT CDROM
	gpg --batch --yes --export "$(GPG_NAME)" | sudo tee "$@.partial/iso/apt-cdrom.gpg" > /dev/null

	# Copy system76-power default modprobe.d configuration
	sudo cp "data/system76-power.conf" "$@.partial/etc/modprobe.d/system76-power.conf"

	# Copy ubuntu-drivers-common default prime-discrete configuration
	sudo cp "data/prime-discrete" "$@.partial/etc/prime-discrete"

	# Run chroot script
	sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
		"KEY=\"/iso/apt-cdrom.gpg\" \
		STAGING_BRANCHES=\"$(STAGING_BRANCHES)\" \
		INSTALL=\"$(LIVE_PKGS)\" \
		PURGE=\"$(RM_PKGS)\" \
		AUTOREMOVE=1 \
		CLEAN=1 \
		/iso/chroot.sh"

	# Remove undesired casper script
	if [ -e "$@.partial/usr/share/initramfs-tools/scripts/casper-bottom/01integrity_check" ]; then \
		sudo rm -f "$@.partial/usr/share/initramfs-tools/scripts/casper-bottom/01integrity_check"; \
	fi

	# Make casper script for initial setup set the version
	if [ -n "$(GNOME_INITIAL_SETUP_STAMP)" ]; then \
		sudo sed -i \
		's|touch /root/home/$$USERNAME/.config/gnome-initial-setup-done|echo -n "$(GNOME_INITIAL_SETUP_STAMP)" > /root/home/$$USERNAME/.config/gnome-initial-setup-done|' \
		"$@.partial/usr/share/initramfs-tools/scripts/casper-bottom/52gnome_initial_setup"; \
	fi

	# Update apt cache
	sudo $(CHROOT) "$@.partial" /usr/bin/apt-get update

	# Update appstream cache
	if [ -e "$@.partial/usr/bin/appstreamcli" ]; then \
		sudo $(CHROOT) "$@.partial" /usr/bin/appstreamcli refresh-cache --force; \
	fi

	# Update fwupd cache
	if [ -e "$@.partial/usr/bin/fwupdtool" ]; then \
		sudo $(CHROOT) "$@.partial" /usr/bin/fwupdtool refresh --force; \
	fi

	# Run console-setup script
	sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
		"/iso/console-setup.sh"

	# Create missing network-manager file
	if [ -e "$@.partial/etc/NetworkManager/conf.d" ]; then \
		sudo touch "$@.partial/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"; \
	fi

	# Rebuild initramfs with dracut's host-only mode disabled
	if [ -x "$@.partial/usr/bin/dracut" ]; then \
		sudo $(CHROOT) "$@.partial" /bin/bash -e -c 'dracut -v --no-hostonly --regenerate-all --force --add "bash dmsquash-live pop-installer" --filesystem "ext4 isofs squashfs vfat"'; \
	fi

	# Unmount chroot
	"scripts/unmount.sh" "$@.partial"

	sudo rm -rf "$@.partial"/root/.launchpadlib

	# Remove temp directory for modifications
	sudo rm -rf "$@.partial/iso"

	sudo touch "$@.partial"
	sudo mv "$@.partial" "$@"

$(BUILD)/live.tag: $(BUILD)/live
	sudo $(CHROOT) "$<" /bin/bash -e -c "dpkg-query -W --showformat='\$${Package}\t\$${Version}\n'" > "$@"

$(BUILD)/pool: $(BUILD)/chroot
	# Unmount chroot if mounted
	scripts/unmount.sh "$@.partial"

	# Remove old chroot
	sudo rm -rf "$@" "$@.partial"

	# Copy chroot
	sudo cp -a "$<" "$@.partial"

	# Make temp directory for modifications
	sudo rm -rf "$@.partial/iso"
	sudo mkdir -p "$@.partial/iso"

	# Create pool directory
	sudo mkdir -p "$@.partial/iso/pool"

	# Copy chroot script
	sudo cp "scripts/chroot.sh" "$@.partial/iso/chroot.sh"

	# Zient: the same staging as the two rules above, for the same reason.
	sudo sh "zient/ci/stage-kernel.sh" "$@.partial/iso"

	# Mount chroot
	"scripts/mount.sh" "$@.partial"

	# Run chroot script
	sudo $(CHROOT) "$@.partial" /bin/bash -e -c \
		"MAIN_POOL=\"$(MAIN_POOL)\" \
		RESTRICTED_POOL=\"$(RESTRICTED_POOL)\" \
		INSTALL=\"$(POOL_PKGS)\" \
		CLEAN=1 \
		/iso/chroot.sh"

	# Unmount chroot
	"scripts/unmount.sh" "$@.partial"

	sudo rm -rf "$@.partial"/root/.launchpadlib

	# Save package pool
	sudo mv "$@.partial/iso/pool" "$@.partial/pool"

	# Remove temp directory for modifications
	sudo rm -rf "$@.partial/iso"

	sudo touch "$@.partial"
	sudo mv "$@.partial" "$@"
