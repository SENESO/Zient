#!/usr/bin/env python3
"""Print every package the build asks apt for, and what each name resolves to.

Why this exists: the image build asked apt for a package name that does not
exist, and the first sign of it was `E: Unable to locate package` ten minutes
into a run, in a log nobody reads until it fails. The name had been replaced in
the file we were all looking at; the list apt was actually handed came from
somewhere else. Reading a file is not evidence about what the build asks for, so
this prints the merged list and the resolution, every run, from the same sources
the build uses.

    tools/package-list.py --profile live

The list is mkosi's own merge (`mkosi summary`), not a second parser of the same
files: a parser that disagrees with mkosi would be one more check that says
something untrue. Each name is then resolved against the archive indexes for the
suites and components mkosi says it will use, and printed with its version and
where it comes from.

Two things in that summary are not package names. The summary is a table of
sections, and the sections after the image's own - the initrd's packages among
them - are not this image's list, so the scan stops at the next section header.
And a line carrying regex metacharacters is a removal pattern, which mkosi
applies to the installed set and apt never sees: run 176 read four of the
initrd's libtss2 patterns as names and stopped the build for four packages that
were never going to be installed. The first of those patterns sits on the header
line itself, so the test has to cover the first value as well as the rest.
Patterns are counted and printed, not resolved.

Exit status is 1 if any name has no candidate, or if an index could not be
fetched - in that case the build must not go on, because the whole point is that
an unresolvable name is visible before apt spends ten minutes on it.
"""

import argparse
import gzip
import io
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

COMPONENTS = ("main", "restricted", "universe", "multiverse")

# A removal pattern is a regex mkosi applies to the installed set; apt never
# sees one. They arrive in the same Packages list as the names, and the first
# one arrives on the header line itself, which is how run 177 still stopped on
# ^libtss2-esys-[0-9.]+-0(t64)?$ after the continuation lines were handled.
PATTERN = re.compile(r"[\^$\[\]()?*|\\]")


def is_removal_pattern(name):
    return bool(PATTERN.search(name))


def say(msg):
    print("package-list: " + msg, flush=True)


def die(msg):
    print("package-list: " + msg, file=sys.stderr, flush=True)
    sys.exit(1)


def summary(profile):
    cmd = ["mkosi"]
    if profile:
        cmd += ["--profile", profile]
    cmd += ["summary"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        die("mkosi is not on PATH, so the package list cannot be read")
    if r.returncode != 0:
        die("`%s` failed, so the package list cannot be read:\n%s"
            % (" ".join(cmd), (r.stderr or r.stdout).strip()))
    return r.stdout


def field(text, name):
    m = re.search(r"^\s+%s:\s*(.*)$" % re.escape(name), text, re.M)
    return m.group(1).strip() if m else ""


def packages(text):
    """The merged Packages block: the names, and the removal patterns beside them."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^\s+Packages:", line):
            start = i
            break
    if start is None:
        die("mkosi summary has no Packages block, so the list cannot be read")
    first = lines[start].split("Packages:", 1)[1].strip()
    names = []
    patterns = []
    if first:
        if is_removal_pattern(first):
            patterns.append(first)
        else:
            names.append(first)
    for line in lines[start + 1:]:
        if not line.strip():
            continue
        # A new section. Its values are indented like the packages above it, so
        # only the header tells them apart, and reading past it is how the
        # initrd's removal patterns became names the image never asks for.
        if re.match(r"^\s+[A-Z][A-Za-z ()/.-]*:", line):
            break
        if not re.match(r"^\s{12,}\S", line):
            break
        name = line.strip()
        if is_removal_pattern(name):
            patterns.append(name)
        else:
            names.append(name)
    return names, patterns


def repositories(text):
    """mkosi prints one component per line after `Repositories:`."""
    out = []
    m = re.search(r"^\s+Repositories:\s*(.*)$", text, re.M)
    if m and m.group(1).strip():
        out.append(m.group(1).strip())
    idx = None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^\s+Repositories:", line):
            idx = i
            break
    if idx is not None:
        for line in lines[idx + 1:]:
            if re.match(r"^\s{20,}\S", line):
                out.append(line.strip())
            elif line.strip():
                break
    # mkosi enables "main" implicitly and never prints it, so it is added here:
    # a resolver that skipped main would report every package we take from
    # Ubuntu's main component as missing, which is most of them.
    if "main" not in out:
        out = ["main"] + out
    return [c for c in out if c in COMPONENTS] or list(COMPONENTS)


def fetch(url, cache):
    path = os.path.join(cache, re.sub(r"[^A-Za-z0-9._-]", "_", url.split("//", 1)[-1]))
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return open(path, "rb").read()
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read()
    except (urllib.error.URLError, OSError) as e:
        die("cannot read %s (%s). The package list cannot be checked, so the build "
            "stops here rather than failing later in apt." % (url, e))
    with open(path, "wb") as f:
        f.write(data)
    return data


def index(mirror, suite, component, arch, cache):
    for ext in ("gz", "xz"):
        url = "%s/dists/%s/%s/binary-%s/Packages.%s" % (mirror.rstrip("/"), suite, component, arch, ext)
        try:
            data = fetch(url, cache)
        except SystemExit:
            continue
        if ext == "gz":
            return gzip.decompress(data).decode("utf-8", "replace")
        import lzma
        return lzma.decompress(data).decode("utf-8", "replace")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="", help="mkosi profile the build uses, e.g. live")
    ap.add_argument("--arch", default="amd64")
    ap.add_argument("--cache", default="/var/tmp/zient-package-list")
    ap.add_argument("--summary-file", default="", help="read a saved `mkosi summary` instead of running mkosi")
    args = ap.parse_args()

    text = open(args.summary_file, encoding="utf-8").read() if args.summary_file else summary(args.profile)
    names, patterns = packages(text)
    if patterns:
        say("%d removal pattern(s) in the block, which apt never sees: %s"
            % (len(patterns), " ".join(patterns)))
    uniq = []
    for n in names:
        if n not in uniq:
            uniq.append(n)

    if not uniq:
        die("the merged package list is empty: mkosi read the configuration and asked "
            "apt for nothing, so there is no list to check and no image to build%s"
            % (" (the block held %d removal pattern(s) and no names)" % len(patterns) if patterns else ""))

    release = field(text, "Release")
    mirror = field(text, "Mirror")
    comps = repositories(text)
    if not release or not mirror:
        die("mkosi summary has no Release or Mirror, so there is nothing to resolve against")

    suites = [release, release + "-updates", release + "-security"]
    say("mkosi %s summary: %d lines, %d names" % (args.profile or "default", len(names), len(uniq)))
    say("resolving against %s for %s, components %s" % (mirror, ", ".join(suites), " ".join(comps)))

    os.makedirs(args.cache, exist_ok=True)
    found = {}
    for suite in suites:
        for comp in comps:
            body = index(mirror, suite, comp, args.arch, args.cache)
            if body is None:
                die("no Packages index for %s/%s/%s, so the list cannot be checked" % (suite, comp, args.arch))
            pkg = None
            for line in body.splitlines():
                if line.startswith("Package: "):
                    pkg = line[9:].strip()
                elif line.startswith("Version: ") and pkg:
                    found.setdefault(pkg, []).append((suite, comp, line[9:].strip()))

    missing = []
    for n in uniq:
        cands = found.get(n)
        if not cands:
            missing.append(n)
            print("  MISSING %s" % n, flush=True)
            continue
        suite, comp, ver = cands[-1]
        print("  %-42s %-40s %s/%s" % (n, ver, suite, comp), flush=True)

    if missing:
        die("%d of %d names do not exist in the archive: %s"
            % (len(missing), len(uniq), " ".join(missing)))
    say("all %d names resolve" % len(uniq))


if __name__ == "__main__":
    main()
