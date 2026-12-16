# Booting the image: the machine that can, and the commands

The image has never been booted. Everything visual in `docs/verification.md` was
done on a GTK rig, not on a running system. This file says what is needed for a
running system to exist, and what the commands are.

## 1. The machine

| Need | Why | Minimum |
|---|---|---|
| root | mkosi builds as root, there is no other way | - |
| KVM (`/dev/kvm`) | Without it qemu emulates the CPU, about 10 times slower | Required |
| Memory | 2 GB for the build, 4 GB for the guest | 8 GB recommended |
| Disk | mkosi output + package cache + guest writes | 60 GB |
| Network | The build downloads every package | Required |

The machine this code was written on has no root (sudo refuses with
`no_new_privs`), no mkosi, no qemu and no `/dev/kvm`, and 2 GB on a single core.
So nothing was built or booted there.

**WSL2 on Windows:** this is the most likely machine to have. It needs Windows 11
with virtualization enabled in the BIOS, and `nestedVirtualization=true` under
`[wsl2]` in `.wslconfig`, and then `ls /dev/kvm` has to find the file. Without it
WSL2 cannot run a guest, and the script says so in one line instead of building
for two hours and failing after that.

## 2. The commands

```sh
sudo tools/build-image.sh          # builds, and checks every condition before it
sudo tools/run-vm.sh --image mkosi.output/zient_26.04.raw
```

`build-image.sh` checks before it starts: root, mkosi version (26 or newer), 60 GB
free, 2 GB of memory, and DNS for `archive.ubuntu.com`. Any one missing stops the
script with one line naming what is missing, not two hours later.

`run-vm.sh` checks: `/dev/kvm` exists and is readable and writable, qemu is
installed, available memory covers the guest plus 1 GB, 20 GB free next to the
image, and OVMF is present (the image boots with shim and grub, which means UEFI).
Then it boots with `-enable-kvm -machine q35 -cpu host`.

## 3. The four images

After boot, the first run makes the user account, then the desktop. The four
images that are required, and how to take them:

| Image | State | How |
|---|---|---|
| `1-desktop.png` | The desktop with the dawn wallpaper | Leave the screen alone |
| `2-blur.png` | The shell with blur | Open the menus (click the clock) or `Super` |
| `3-window.png` | A window | Open Files from the dock |
| `4-store.png` | The store | `zient-store` from the terminal |

The capture itself is from outside the guest, with nothing inside it:

```sh
tools/vm-screenshot.sh /tmp/zient-monitor.XXXX.sock 1-desktop.png
```

The socket is printed at the start of `run-vm.sh`. `run-vm.sh --screenshot
1-desktop.png` takes one on its own 90 seconds after boot.

## 4. What is not confirmed

- **The three scripts have never run.** They were checked with `sh -n` (syntax
  only), and the condition path was exercised here: `build-image.sh` stopped on
  the absence of root, and `run-vm.sh` stopped on the absence of `--image`. The
  first real run is what says the build completes.
- **The image filename:** `mkosi.output/zient_*.raw`, with the version and the
  architecture in the name. The script takes the newest and does not guess the
  name.
- **Blur inside the guest:** the extension is installed and enabled in dconf, but
  nobody has seen the shell load it. `2-blur.png` is the first real evidence for
  it, or the first evidence that it is not working.

## 5. GitHub Actions: the route that works without a laptop

`.github/workflows/build-image.yml` does the above on `ubuntu-latest`:

1. Prints the free space before anything else.
2. Deletes the toolchains installed in the runner image (`/usr/share/dotnet`,
   `/opt/hostedtoolcache`, `/usr/local/lib/android`, `/opt/ghc`, `/usr/lib/jvm`,
   and others), and prints the real number before and after in the run summary.
3. Installs mkosi: if the Ubuntu archive has 26 or newer it takes it with apt,
   otherwise it takes it from the git tag into a venv
   (`pip install "git+https://github.com/systemd/mkosi@v27.1"`), because mkosi is
   not on PyPI at all. It prints the version, and stops if it is below 26.
4. Sets up KVM: the runner provides `/dev/kvm` on amd64, but the user is not in
   the `kvm` group, so the script writes a udev rule containing `static_node=kvm`
   and runs `udevadm trigger`. If `/dev/kvm` is not there, the step fails loudly
   instead of dropping to emulation without anyone noticing.
5. `sudo tools/build-image.sh --min-free-gb "$FREE_GB"` - so the build runs with
   the real space, and the number is in the log.
6. Boots the image headless (`-display none -vnc none`), takes the four images
   from the monitor socket, and goes back and takes the image again if it came out
   black.
7. Uploads the images and the build log as artifacts.
8. **Publishes after every stage, not only at the end.** `tools/ci-publish.sh`
   pushes to the `ci-results` branch after checkout, after cleaning the disk,
   after installing mkosi, after the KVM check, after the build, and after the
   images. Every push adds a line to `status.md` with the time, the stage and the
   numbers measured, so a run that dies in the second minute shows up in the
   second minute. The first push after checkout is what proves within seconds
   that the token is allowed to write, and that was the only risk that could have
   left you blind.

   The branch is small on purpose: `status.md` and `README.md`, and at the end
   only the four images and the log tails. It reads without any permission on
   Actions:

   ```sh
   git fetch origin ci-results
   git show origin/ci-results:status.md
   ```

   If the push comes back 403, the script warns once, records that it was blocked,
   and carries on, so the run does not fail because of publishing, and the
   artifact stays. The workflow never pushes to `main`.

Every step writes a `start:` line and a `done:` line into `ci-status.txt`, so the
report says which step it stopped at, not just that the operation failed.

**The number to expect:** a runner on a private repo is 2 cores and about 14 GB
free before cleaning. After deleting the toolchains the number usually comes out
between 30 and 45 GB, which is less than the 60 in the table above. The script
claims no more than that: it prints the number, warns, and carries on. If the
build stops on space, the smallest fix is a bigger runner (a paid plan), or a
public repo (those runners have 4 cores and a bigger disk), not shrinking the
image.

**All of this has not run yet.** The workflow was written and checked as YAML
only, and the test confirms the steps exist and do what is written. The first run
is what says the real space, whether mkosi 26 works on the systemd 255 in the
runner, and whether the blur showed up in the second image.
