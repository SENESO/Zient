#!/usr/bin/env python3
"""What would stop the image build, before it takes twenty minutes to find out.

Two kinds of check:

* this repository: every file the config points at exists, every unit parses,
  every desktop file is valid, the gschema override compiles, the scripts are
  executable, the Python compiles.
* this machine: mkosi, root or user namespaces, free space, the archive
  keyrings, and network to the repositories the build needs.

Nothing here builds anything. It answers one question: if you ran the build
now, what would fail, and why.

    tools/preflight.py                  everything, including the network checks
    tools/preflight.py --offline        skip the network and the package index
    tools/preflight.py --repository-only  this repository, and nothing about the machine
    tools/preflight.py --json           machine readable
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
MIN_MKOSI = 26
MIN_FREE_GB = 40
ARCHIVE = "http://archive.ubuntu.com/ubuntu"
DISTS = "resolute"


class Report:
    def __init__(self):
        self.checks = []

    def add(self, name, ok, detail="", fatal=False):
        self.checks.append({"check": name, "ok": bool(ok), "detail": detail, "fatal": fatal})
        return ok

    @property
    def failures(self):
        return [check for check in self.checks if not check["ok"] and check["fatal"]]

    @property
    def warnings(self):
        return [check for check in self.checks if not check["ok"] and not check["fatal"]]

    def as_json(self):
        return {"checks": self.checks,
                "ok": not self.failures,
                "failures": len(self.failures), "warnings": len(self.warnings)}


# --- the repository ---------------------------------------------------------
def package_names():
    """Every package name in the mkosi lists, with the file it came from."""
    names = {}
    for path in sorted((ROOT / "mkosi.conf.d").glob("*.conf")):
        inside = False
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("Packages="):
                inside = True
                continue
            if inside:
                if not stripped:
                    inside = False
                    continue
                if stripped.startswith("#"):
                    continue
                if stripped.startswith("["):
                    inside = False
                    continue
                names[stripped] = path.name
    return names


def check_files(report):
    required = [
        "mkosi.conf", "mkosi.version", "mkosi.postinst.chroot",
        "mkosi.repart/00-esp.conf", "mkosi.repart/10-root.conf",
        "mkosi.extra/usr/lib/os-release",
        "mkosi.extra/etc/zient/release",
        "mkosi.extra/etc/dconf/profile/user",
        "mkosi.extra/etc/dconf/db/local.d/00-zient-keys",
        "mkosi.extra/usr/share/zient/store/catalog.json",
        "mkosi.extra/usr/share/zient/store/schema/catalog-1.json",
        "mkosi.extra/usr/share/zient/hardware/devices.json",
        "mkosi.extra/usr/share/zient/keys/profiles/windows.json",
        "mkosi.extra/usr/share/zient/keys/profiles/command.json",
    ]
    missing = [name for name in required if not (ROOT / name).exists()]
    report.add("files the config names exist", not missing, ", ".join(missing), fatal=True)

    programs = [
        "zient-hwd", "zient-firstboot", "zient-wine", "zient-files", "zient-firstrun",
        "zient-update", "zient-snapshot", "zient-rollback", "zient-store", "zient-preview",
        "zient-launcher", "zient-notes", "zient-backup", "zient-shot", "zient-phone",
        "zient-keys", "zient-system-monitor", "zient-settings",
    ]
    not_executable = []
    for program in programs:
        matches = list(EXTRA.rglob(program))
        if not matches:
            not_executable.append(program + " (missing)")
        elif not (matches[0].stat().st_mode & 0o111):
            not_executable.append(program + " (not executable)")
    report.add("every Zient command is present and executable", not not_executable,
               ", ".join(not_executable), fatal=True)


def check_desktop_files(report):
    validator = shutil.which("desktop-file-validate")
    if not validator:
        report.add("desktop files are valid", True, "desktop-file-validate not installed here")
        return
    broken = []
    for path in sorted(EXTRA.rglob("*.desktop")):
        result = subprocess.run([validator, str(path)], capture_output=True, text=True)
        if result.returncode != 0:
            broken.append("%s: %s" % (path.name, result.stdout.strip().splitlines()[0] if result.stdout else ""))
    report.add("desktop files are valid", not broken, "; ".join(broken), fatal=True)


def check_units(report):
    analyzer = shutil.which("systemd-analyze")
    units = sorted(EXTRA.rglob("*.service")) + sorted(EXTRA.rglob("*.timer"))
    if not analyzer:
        report.add("systemd units parse", True, "systemd-analyze not installed here")
        return
    broken = []
    for unit in units:
        result = subprocess.run([analyzer, "verify", str(unit)], capture_output=True, text=True)
        text = (result.stderr or "") + (result.stdout or "")
        # A unit pointing at a program that ships inside the image is not
        # broken here; the program is simply not on this host.
        text = "\n".join(line for line in text.splitlines()
                         if "is not executable: No such file or directory" not in line
                         and "Failed to load" not in line)
        if "Invalid" in text or "Unknown key" in text or "Missing" in text:
            broken.append("%s: %s" % (unit.name, text.strip().splitlines()[0] if text.strip() else ""))
    report.add("systemd units parse", not broken, ", ".join(broken), fatal=True)


def check_schemas(report):
    compiler = shutil.which("glib-compile-schemas")
    overrides = sorted(EXTRA.rglob("*.gschema.override"))
    if not compiler or not overrides:
        report.add("the gsettings override compiles", True, "nothing to compile here")
        return
    with tempfile.TemporaryDirectory() as workdir:
        for override in overrides:
            target = Path(workdir) / "override.ini"
            target.write_text(override.read_text(encoding="utf-8"), encoding="utf-8")
            result = subprocess.run([compiler, "--strict", workdir], capture_output=True, text=True)
            report.add("the gsettings override compiles", result.returncode == 0,
                       result.stderr.strip(), fatal=True)


def check_extra_clean(report):
    """mkosi.extra is copied into the image byte for byte.

    So a __pycache__ left behind by running the tools here, or an editor's
    backup file, is shipped to every user. Nothing in it is dangerous, and all
    of it is noise in a filesystem people are supposed to be able to read.
    """
    junk = []
    for path in EXTRA.rglob("*"):
        if not path.is_file():
            continue
        name = path.name
        if "__pycache__" in path.parts or name.endswith((".pyc", ".pyo", "~", ".orig",
                                                          ".rej", ".swp", ".bak")):
            junk.append(str(path.relative_to(ROOT)))
    report.add("mkosi.extra carries no build junk", not junk,
               "%d files, e.g. %s" % (len(junk), ", ".join(junk[:3])) if junk else "", fatal=True)


def check_python(report):
    broken = []
    for path in sorted(EXTRA.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix == ".py" or (path.stat().st_mode & 0o111 and _is_python(path)):
            result = subprocess.run([sys.executable, "-m", "py_compile", str(path)],
                                    capture_output=True, text=True)
            if result.returncode != 0:
                broken.append(path.name)
    report.add("every Python file compiles", not broken, ", ".join(broken), fatal=True)


def _is_python(path):
    """Only files that say they are Python; zient-system-monitor is shell."""
    try:
        with path.open("rb") as handle:
            first = handle.readline(120)
    except OSError:
        return False
    return first.startswith(b"#!") and b"python" in first


def check_grub_config(report):
    cfg = EXTRA / "usr/share/zient/boot/grub.cfg"
    if not cfg.exists():
        report.add("the grub config loads the environment block", False, "grub.cfg missing", fatal=True)
        return
    body = cfg.read_text(encoding="utf-8")
    ok = "load_env" in body and "grubenv" in body and "snapshots.cfg" in body
    report.add("the grub config loads the environment block", ok,
               "" if ok else "load_env, grubenv or snapshots.cfg is not referenced", fatal=True)


# --- this machine -----------------------------------------------------------
def check_mkosi(report):
    version = None
    try:
        result = subprocess.run(["mkosi", "--version"], capture_output=True, text=True)
        if result.returncode == 0:
            match = re.search(r"(\d+)", result.stdout)
            version = int(match.group(1)) if match else None
    except (FileNotFoundError, PermissionError, OSError):
        pass
    if version is None:
        report.add("mkosi %d or newer is installed" % MIN_MKOSI, False,
                   "mkosi is not on PATH; sudo apt install mkosi", fatal=True)
        return
    report.add("mkosi %d or newer is installed" % MIN_MKOSI, version >= MIN_MKOSI,
               "found %d" % version, fatal=True)


def check_root(report):
    if os.geteuid() == 0:
        report.add("the build can get root", True, "running as root")
        return
    userns = Path("/proc/sys/kernel/unprivileged_userns_clone")
    allowed = (not userns.exists()) or userns.read_text().strip() == "1"
    report.add("the build can get root", allowed,
               "" if allowed else "not root, and unprivileged user namespaces are off; run the build with sudo",
               fatal=True)


def check_space(report):
    free = shutil.disk_usage(str(ROOT)).free / 1e9
    report.add("%d GB free for the build" % MIN_FREE_GB, free >= MIN_FREE_GB,
               "%.0f GB free" % free, fatal=True)


def check_keyrings(report):
    missing = [name for name in ("/usr/share/keyrings/debian-archive-keyring.gpg",
                                 "/usr/share/keyrings/ubuntu-archive-keyring.gpg")
               if not Path(name).exists()]
    report.add("the archive keyrings are installed", not missing, ", ".join(missing), fatal=True)


def check_network(report):
    for url in (ARCHIVE + "/dists/%s/Release" % DISTS,
                "https://packages.mozilla.org/apt/dists/mozilla/Release"):
        try:
            with urllib.request.urlopen(url, timeout=15) as response:
                ok = response.status == 200
        except Exception as error:
            report.add("reach %s" % url.split("/")[2], False, str(error), fatal=True)
            continue
        report.add("reach %s" % url.split("/")[2], ok, "" if ok else "no 200")


def check_package_names(report):
    """Every name in the lists, against the real index the build will read."""
    names = package_names()
    available = set()
    try:
        for component in ("main", "restricted", "universe", "multiverse"):
            url = "%s/dists/%s/%s/binary-amd64/Packages.gz" % (ARCHIVE, DISTS, component)
            with urllib.request.urlopen(url, timeout=120) as response:
                import gzip
                data = gzip.decompress(response.read()).decode("utf-8", "replace")
            for line in data.splitlines():
                if line.startswith("Package: "):
                    available.add(line[9:].strip())
    except Exception as error:
        report.add("package names exist in the archive", False,
                   "could not read the index: %s" % error, fatal=True)
        return
    unknown = {name: source for name, source in names.items() if name not in available}
    report.add("package names exist in the archive", not unknown,
               "; ".join("%s (%s)" % (name, source) for name, source in unknown.items()),
               fatal=True)
    report.add("%d package names checked" % len(names), True, "%d in the index" % len(available))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="preflight", description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--repository-only", action="store_true",
                        help="skip every check about the machine, so this can run anywhere")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = Report()
    for check in (check_files, check_desktop_files, check_units, check_schemas,
                  check_extra_clean, check_python, check_grub_config):
        check(report)
    if not args.repository_only:
        for check in (check_mkosi, check_root, check_space, check_keyrings):
            check(report)
    if not args.offline and not args.repository_only:
        check_network(report)
        check_package_names(report)

    if args.json:
        print(json.dumps(report.as_json(), indent=2))
    else:
        for check in report.checks:
            mark = "ok  " if check["ok"] else ("FAIL" if check["fatal"] else "warn")
            print("%s %-48s %s" % (mark, check["check"], check["detail"]))
        print()
        if report.failures:
            print("%d checks would stop the build" % len(report.failures))
        else:
            print("nothing here would stop the build")
    return 0 if not report.failures else 1


if __name__ == "__main__":
    sys.exit(main())
