# Building Zient

The build produces one bootable installation image from this tree. Nothing is
downloaded as a finished system: the image is assembled here, from packages,
into a live filesystem, and then into an ISO.

## What you need

- A Linux machine with at least 40 GB free. The build uses about 34 GB.
- Root. The build creates a chroot, mounts filesystems inside it and copies
  device nodes.
- The packages the build drives directly:

  ```sh
  sudo apt-get install debootstrap germinate isolinux mtools ovmf \
    qemu-user-static squashfs-tools xorriso zsync grub-pc-bin \
    python3-pil python3-numpy qemu-system-x86
  ```

  On an amd64 machine also install `grub-efi-amd64-signed`; on arm64,
  `grub-efi-arm64-signed`.
- Two keys:
  - the archive key the packages are verified against,
    `204DD8AEC33A7AFF`, in the keyring of the user running the build;
  - a signing key for the ISO's own package pool. The build signs with
    `--local-user "$(id -un)"` while running as root, so the key's user id has
    to be `root` and it has to live in root's keyring:

    ```sh
    sudo env GNUPGHOME=/root/.gnupg gpg --batch --pinentry-mode loopback \
      --passphrase '' --quick-generate-key root default default never
    ```

## Build it

```sh
sudo -E env "PATH=$PATH" GNUPGHOME=/root/.gnupg make DISTRO_VERSION=26.04 GPG_NAME=root
```

The image lands under `build/`; find it with:

```sh
find build -name '*.iso' -type f -printf '%p %s bytes\n'
```

`make clean` removes the build but keeps the debootstrapped base, and
`make distclean` removes that too. After changing something in the tree,
`make clean && make` is the safe way to rebuild.

## Run it

The image boots in QEMU with UEFI firmware:

```sh
qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -device virtio-gpu-pci -vga none \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive file="$(find build -name '*.iso' | head -1)",media=cdrom,if=none,id=cd0 \
  -device ide-cd,drive=cd0,bus=ide.0
```

Without hardware acceleration this is slow: expect several minutes to the
installer, not seconds. On a machine with KVM, add `-enable-kvm` and it is
quick.

## How this repository builds it in CI

`.github/workflows/build.yml` does the same thing on a GitHub runner: it
installs the dependencies, imports the keys, runs `make`, boots the image it
produced, photographs the screen, and publishes the frames and the build log to
the `ci-build` branch so they can be read without a token. The workflow exists
so that every change to the identity layer is proven on a picture from a real
boot, not on a configuration file that says the right thing.
