"""What a downloaded file is, and what installing it would do.

This module holds every decision and no widgets. The GTK front-end
(zient-files-gui) and the command line (zient-files) both call in here, which
is what makes the behaviour testable without a desktop.

Rules it enforces:
  - .apk: read the ABIs the package actually carries; refuse when none of them
    can run on this machine, and say so in one sentence a person can act on.
  - .deb: say what the package is, who built it and what it still needs before
    anything is installed.
  - .exe: never install by guessing; look for a recipe and refuse when there is
    none.
  - .AppImage: check it is really an AppImage, not just an executable.
"""

import configparser
import gettext
import io
import os
import platform
import shutil
import struct
import subprocess
import tarfile
import zipfile
from pathlib import Path

DOMAIN = "zient-files"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

RECIPE_DIRS = ("/usr/share/zient/wine/recipes", "/etc/zient/wine/recipes")

# ELF machine -> the dpkg architecture name we compare against.
ELF_ARCH = {
    0x3E: "amd64",
    0xB7: "arm64",
    0x28: "armhf",
    0x03: "i386",
}
APK_ABI_TO_DPKG = {
    "x86_64": "amd64",
    "x86": "i386",
    "arm64-v8a": "arm64",
    "armeabi-v7a": "armhf",
}


def host_arch():
    machine = platform.machine()
    return {"x86_64": "amd64", "aarch64": "arm64", "armv7l": "armhf", "i686": "i386"}.get(machine, machine)


def classify(path):
    """Identify by content, not by extension: a renamed file is still what it is."""
    path = Path(path)
    try:
        with path.open("rb") as handle:
            head = handle.read(8)
    except OSError:
        return "unreadable"

    if head.startswith(b"!<arch>\n"):
        return "deb"
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    if head.startswith(b"\x7fELF"):
        return "elf"
    if head.startswith(b"MZ"):
        return "exe"
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")[:4096]
    except OSError:
        return "unknown"
    if "[Flatpak Ref]" in text:
        return "flatpakref"
    if path.suffix.lower() in (".desktop",):
        return "desktop"
    return "unknown"


def _ar_members(path):
    """Yield (name, bytes) for each member of a .deb (an ar archive)."""
    with open(path, "rb") as handle:
        if handle.read(8) != b"!<arch>\n":
            raise ValueError("not an ar archive")
        while True:
            header = handle.read(60)
            if len(header) < 60:
                return
            name = header[0:16].decode("utf-8", "replace").strip().rstrip("/")
            size_field = header[48:58].decode("utf-8", "replace").strip()
            size = int(size_field) if size_field.isdigit() else 0
            data = handle.read(size)
            if size % 2:
                handle.read(1)
            yield name, data


def _read_control(data):
    """Read ./control out of a control.tar.* member."""
    for mode in ("r:gz", "r:xz", "r:"):
        try:
            with tarfile.open(fileobj=io.BytesIO(data), mode=mode) as archive:
                for member in archive.getmembers():
                    if member.name.lstrip("./") == "control":
                        extracted = archive.extractfile(member)
                        if extracted:
                            return extracted.read().decode("utf-8", "replace")
        except (tarfile.TarError, OSError, EOFError):
            continue
    return None


def parse_control(text):
    fields = {}
    current = None
    for line in text.splitlines():
        if line.startswith(" ") and current:
            fields[current] += " " + line.strip()
        elif ":" in line:
            key, _, value = line.partition(":")
            current = key.strip()
            fields[current] = value.strip()
    return fields


def missing_dependencies(depends, installed=None):
    """Which of a package's Depends are not on this machine.

    Alternatives (a | b) count as satisfied when either side is installed.
    Version constraints are ignored on purpose: apt is the one that will
    resolve them, this only tells the user what to expect.
    """
    if not depends:
        return []
    have = installed if installed is not None else installed_packages()
    missing = []
    for clause in depends.split(","):
        clause = clause.strip()
        if not clause:
            continue
        options = [option.strip().split(" ")[0].split("(")[0] for option in clause.split("|")]
        options = [option for option in options if option]
        if not any(option.split(":")[0] in have for option in options):
            missing.append(" | ".join(options))
    return missing


def installed_packages():
    dpkg = shutil.which("dpkg-query")
    if not dpkg:
        return set()
    result = subprocess.run([dpkg, "-W", "-f=${Package}\n"], capture_output=True, text=True)
    return {line.strip().split(":")[0] for line in result.stdout.splitlines() if line.strip()}


def inspect_deb(path, installed=None):
    try:
        members = dict(_ar_members(path))
    except (OSError, ValueError) as error:
        return {"kind": "deb", "blocking": [_("this file looks like a deb but cannot be read: %s") % error]}

    control_member = next((name for name in members if name.startswith("control.tar")), None)
    control = parse_control(_read_control(members[control_member]) or "") if control_member else {}
    if not control:
        return {"kind": "deb", "blocking": [_("this deb has no readable control file")]}

    arch = control.get("Architecture", "?")
    host = host_arch()
    blocking = []
    warnings = []

    if arch not in ("all", host, "any"):
        blocking.append(_("this package is built for %s and this machine is %s") % (arch, host))

    missing = missing_dependencies(control.get("Depends", ""), installed=installed)
    if missing:
        warnings.append(_("it needs %d package(s) that are not installed; apt will fetch them") % len(missing))

    return {
        "kind": "deb",
        "name": control.get("Package", Path(path).stem),
        "version": control.get("Version", "?"),
        "summary": control.get("Description", "").splitlines()[0] if control.get("Description") else "",
        "details": [
            (_("package"), control.get("Package", "?")),
            (_("version"), control.get("Version", "?")),
            (_("architecture"), arch),
            (_("maintainer"), control.get("Maintainer", "?")),
            (_("installed size"), _("%s KB") % control.get("Installed-Size", "?")),
            (_("depends"), control.get("Depends", _("nothing"))),
        ],
        "missing_dependencies": missing,
        "blocking": blocking,
        "warnings": warnings,
        "action": {"kind": "apt", "argv": ["apt-get", "install", "-y", str(path)]},
    }


def inspect_apk(path):
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            manifest = "AndroidManifest.xml" in names
    except (OSError, zipfile.BadZipFile) as error:
        return {"kind": "apk", "blocking": [_("this file looks like an APK but cannot be read: %s") % error]}

    abis = set()
    for name in names:
        parts = name.split("/")
        if len(parts) > 2 and parts[0] == "lib":
            abis.add(parts[1])

    host = host_arch()
    usable = {abi for abi in abis if APK_ABI_TO_DPKG.get(abi) == host}

    blocking = []
    warnings = []
    if not manifest:
        warnings.append(_("no AndroidManifest.xml: this may not be an installable app"))
    if abis and not usable:
        blocking.append(
            _(
                "this app ships only %(abis)s libraries and this machine is %(host)s. "
                "Android apps can only run here through Waydroid, which Zient does not install yet."
            )
            % {"abis": ", ".join(sorted(abis)), "host": host}
        )
    elif not abis:
        blocking.append(
            _(
                "this app carries no native libraries, so its CPU support cannot be checked here. "
                "Android apps need Waydroid on Zient, and Waydroid is not installed yet."
            )
        )

    waydroid = shutil.which("waydroid")
    if not blocking and not waydroid:
        blocking.append(_("Waydroid is not installed, so this Android app cannot run on Zient yet"))

    return {
        "kind": "apk",
        "name": Path(path).stem,
        "details": [
            (_("android package"), Path(path).name),
            (_("abis"), ", ".join(sorted(abis)) or _("none")),
            (_("this machine"), host),
            (_("waydroid"), _("installed") if waydroid else _("not installed")),
        ],
        "blocking": blocking,
        "warnings": warnings,
        "action": {"kind": "waydroid", "argv": [waydroid or "waydroid", "install", str(path)]},
    }


def inspect_flatpakref(path):
    parser = configparser.ConfigParser()
    try:
        parser.read_string(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, configparser.Error) as error:
        return {"kind": "flatpakref", "blocking": [_("this .flatpakref cannot be read: %s") % error]}

    section = parser["Flatpak Ref"] if parser.has_section("Flatpak Ref") else {}
    name = section.get("Name", Path(path).stem)
    url = section.get("Url", "")
    blocking = []
    if not shutil.which("flatpak"):
        blocking.append(_("flatpak is not installed on this machine"))
    return {
        "kind": "flatpakref",
        "name": name,
        "details": [
            (_("app id"), name),
            (_("source"), url or _("unknown")),
            (_("branch"), section.get("Branch", _("default"))),
        ],
        "blocking": blocking,
        "warnings": [],
        "action": {"kind": "flatpak", "argv": ["flatpak", "install", "-y", "--from", str(path)]},
    }


def inspect_appimage(path):
    try:
        with open(path, "rb") as handle:
            head = handle.read(20)
    except OSError as error:
        return {"kind": "appimage", "blocking": [_("this file cannot be read: %s") % error]}

    if not head.startswith(b"\x7fELF"):
        return {"kind": "appimage", "blocking": [_("this is not an AppImage, it is an ELF file without the AppImage marker")]}

    is_appimage = head[8:11] in (b"AI\x01", b"AI\x02")
    blocking = [] if is_appimage else [_("this file has no AppImage marker; it may be a plain binary")]
    machine = struct.unpack("<H", head[18:20])[0] if len(head) >= 20 else 0
    arch = ELF_ARCH.get(machine)
    if arch and arch != host_arch():
        blocking.append(_("this AppImage is built for %s and this machine is %s") % (arch, host_arch()))

    return {
        "kind": "appimage",
        "name": Path(path).stem,
        "details": [
            (_("file"), Path(path).name),
            (_("architecture"), arch or _("unknown")),
            (_("size"), _("%s MB") % round(Path(path).stat().st_size / 1024 / 1024, 1)),
        ],
        "blocking": blocking,
        "warnings": [],
        "action": {"kind": "appimage", "argv": [str(path)]},
    }


def find_recipe(filename, recipe_dirs=RECIPE_DIRS):
    """Match an .exe to a recipe by the installer file name the recipe names."""
    import json

    for directory in recipe_dirs:
        base = Path(directory)
        if not base.is_dir():
            continue
        for recipe_path in sorted(base.glob("*.json")):
            try:
                recipe = json.loads(recipe_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            install = recipe.get("install") or {}
            if install.get("filename") == filename:
                return recipe
    return None


def inspect_exe(path, recipe_dirs=RECIPE_DIRS):
    recipe = find_recipe(Path(path).name, recipe_dirs)
    if recipe is None:
        return {
            "kind": "exe",
            "name": Path(path).stem,
            "details": [
                (_("file"), Path(path).name),
                (_("recipe"), _("none yet")),
            ],
            "blocking": [],
            "warnings": [
                _(
                    "Zient has no tested recipe for this program. It will install into a "
                    "Windows folder of its own and appear in the menu, marked as not tested."
                )
            ],
            "action": {"kind": "wine-install",
                       "argv": ["zient-wine", "install-file", str(path)]},
        }
    return {
        "kind": "exe",
        "name": recipe.get("name", Path(path).stem),
        "details": [
            (_("file"), Path(path).name),
            (_("recipe"), recipe.get("id")),
            (_("runtime"), recipe.get("runtime")),
            (_("status"), recipe.get("status")),
        ],
        "blocking": [],
        "warnings": [],
        "action": {"kind": "recipe", "argv": ["zient-wine", "install", recipe["id"], "--yes"]},
    }


def inspect(path, recipe_dirs=RECIPE_DIRS):
    """The one entry point every front-end uses."""
    path = Path(path)
    if not path.exists():
        return {"kind": "missing", "path": str(path), "blocking": [_("this file does not exist")]}

    kind = classify(path)
    suffix = path.suffix.lower()

    if kind == "deb":
        result = inspect_deb(path)
    elif kind == "zip" and suffix == ".apk":
        result = inspect_apk(path)
    elif kind == "flatpakref":
        result = inspect_flatpakref(path)
    elif kind == "elf":
        # A plain ELF binary and an AppImage start with the same four bytes;
        # inspect_appimage checks the marker and says which one this is.
        result = inspect_appimage(path)
    elif kind == "exe":
        result = inspect_exe(path, recipe_dirs)
    elif kind == "zip":
        result = {"kind": "zip", "blocking": [_("this is a zip archive, not something Zient can install")]}
    else:
        result = {"kind": kind, "blocking": [_("Zient does not know what this file is")]}

    result.setdefault("name", path.stem)
    result.setdefault("details", [])
    result.setdefault("blocking", [])
    result.setdefault("warnings", [])
    result["path"] = str(path)
    return result


def summary_lines(result):
    """Plain text for the command line and for a log."""
    lines = [_("%s: %s") % (result.get("kind", "?"), result.get("name", "?"))]
    for label, value in result.get("details", []):
        lines.append(f"  {label}: {value}")
    for warning in result.get("warnings", []):
        lines.append("  " + _("note: %s") % warning)
    for problem in result.get("blocking", []):
        lines.append("  " + _("cannot install: %s") % problem)
    if not result.get("blocking"):
        lines.append("  " + _("ready to install"))
    return "\n".join(lines)
