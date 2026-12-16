# The mark-removal list

The user is not supposed to see anything telling them this is Ubuntu inside. That
is also what Canonical's IPRights Policy asks of any modified copy that is
distributed, so the matter is not only cosmetic.

This list is what `tests/test_debranding.py` checks. Every surface here has to be
covered by a test, and any new surface is added here first.

| Surface | File | What was done |
|---|---|---|
| System name | `usr/lib/os-release` | `NAME=Zient`, `ID=zient`, `PRETTY_NAME=Zient 26.04 LTS`, `LOGO=zient-logo` |
| `lsb_release` | `etc/lsb-release` | `DISTRIB_ID=Zient` |
| Text welcome screen | `etc/issue`, `etc/issue.net` | Zient text |
| Login message | `etc/motd` | Empty |
| Login message scripts | `etc/update-motd.d/` | Removed in the postinst, along with the motd-news settings in apt |
| GRUB menu | `usr/share/zient/boot/grub.cfg` | Zient title, no Ubuntu |
| Plymouth | `usr/share/plymouth/themes/zient/zient.script` and `zient.plymouth` | Zient theme, and the module prints no name |
| Login screen | `usr/share/glib-2.0/schemas/99_zient.gschema.override` -> `org.gnome.login-screen logo` | Zient logo |
| About in Settings | `usr/lib/os-release` + `distributor-logo.svg` | Reads the name from os-release, and the logo is ours |
| Distro icon | `usr/share/icons/hicolor/scalable/apps/distributor-logo*.svg` | Present, so anything looking for `distributor-logo` finds us |
| Screen background | `usr/share/backgrounds/zient/` | Ours |
| The store | `usr/share/zient/store/catalog.json` | "Zient's archive" instead of "Ubuntu archive" in the strings that are shown |
| Update messages | `usr/lib/zient/update/` | Zient's strings, and the archive is named for what it is |
| Applications | `usr/share/applications/*.desktop` | Zient names |
| Canonical programs | `mkosi.conf` -> `RemovePackages` | `ubuntu-pro-client`, `ubuntu-report` and `ubuntu-advantage-tools` are removed |
| apt settings | `etc/apt/preferences.d/*.pref` | Mention "Ubuntu" in a comment and in `Pin: release o=Ubuntu`, and that is an archive name read by code, not a mark that is displayed |

## The exceptions, written down so they are not forgotten

**`ID_LIKE="ubuntu debian"` in os-release.** Left on purpose. Third-party
packages and `postinst` scripts read it, and removing it would stop a lot of
things working on Zient. It is not visible to the user anywhere.

**`UBUNTU_CODENAME=resolute`.** The same reason: Ubuntu tools (including
`do-release-upgrade` and some .deb installers) read it.

**`uname -a` says Canonical.** The kernel we ship is Ubuntu's signed kernel, and
that is a deliberate decision (decision 3 in `decisions.md`): we take security
fixes from a company that maintains them, and the cost is that the kernel string
shows in `uname`. There is no way to remove it without building and signing a
kernel ourselves, and then the fixes would not be Canonical's.

**Package versions.** Versions like `1:50.0-1ubuntu1` are the version strings
Ubuntu published. Changing them means the package is not the package. The test
allows them in the version field only.
