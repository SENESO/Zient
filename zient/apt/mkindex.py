#!/usr/bin/env python3
"""Build the apt index for Zient's package repository.

Run by publish.sh, never by hand, though it runs by hand fine:

    mkindex.py --repo DIR --layout flat

What it writes, for --layout flat (the published repository):

    Packages      one stanza per package, with the hashes apt checks
    Packages.gz   the same, compressed, which is what apt actually fetches
    Release       suite metadata plus the checksums of the two files above

and for --layout dists, the standard tree instead:

    dists/<suite>/<component>/binary-<arch>/Packages[.gz]
    dists/<suite>/Release

Why flat is the default: the repository is published as the assets of one
GitHub release, and a release cannot hold directories. apt is happy with both;
a flat repository is declared as `deb <uri> ./`. zient/apt/README.md has the
long version.

Two rules that matter more than the rest of this file:

* The hashes in Packages are computed from the bytes on disk, here, so the
  index cannot describe a file that is not there.
* Filename/Size/hashes are inserted before Description. A control file's
  Description is multi-line and its continuation lines must follow it
  directly, so appending anything after it would corrupt the stanza.

Nothing in here signs. Signing is publish.sh's job, because it is the only
place that knows whether a key was actually available.
"""
import argparse
import email.utils
import gzip
import hashlib
import os
import subprocess
import sys

# The order Debian writes these in, and the order a person reading the file
# expects to find them in.
BEFORE_DESCRIPTION = ("Filename", "Size", "MD5sum", "SHA1", "SHA256", "SHA512")


def control_fields(path):
    """The control file of a .deb, as a list of (name, value) with continuation
    lines kept as part of the value."""
    out = subprocess.run(["dpkg-deb", "-f", path], check=True,
                         capture_output=True, text=True).stdout
    fields = []
    for line in out.splitlines():
        if not line.strip():
            continue
        if line[0] in " \t" and fields:
            fields[-1] = (fields[-1][0], fields[-1][1] + "\n" + line)
        elif ":" in line:
            name, value = line.split(":", 1)
            fields.append((name.strip(), value.strip()))
        else:
            raise SystemExit("mkindex: cannot read control line %r in %s" % (line, path))
    return fields


def hashes(path):
    digests = {name: hashlib.new(name) for name in ("md5", "sha1", "sha256", "sha512")}
    size = 0
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            size += len(block)
            for digest in digests.values():
                digest.update(block)
    return size, {name: digest.hexdigest() for name, digest in digests.items()}


def stanza(path, filename):
    size, digest = hashes(path)
    fields = control_fields(path)
    extra = [
        ("Filename", filename),
        ("Size", str(size)),
        ("MD5sum", digest["md5"]),
        ("SHA1", digest["sha1"]),
        ("SHA256", digest["sha256"]),
        ("SHA512", digest["sha512"]),
    ]
    names = [name for name, _ in fields]
    if "Description" in names:
        at = names.index("Description")
        fields = fields[:at] + extra + fields[at:]
    else:
        fields = fields + extra
    return "\n".join("%s: %s" % (name, value) for name, value in fields)


def field(stanza_text, name):
    for line in stanza_text.splitlines():
        if line.startswith(name + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def version_key(version):
    """Sort Debian versions without shelling out per comparison: split into the
    epoch, the upstream version and the revision, and compare the numeric runs
    numerically so 11.10 sorts above 11.9."""
    epoch = 0
    if ":" in version:
        head, version = version.split(":", 1)
        epoch = int(head) if head.isdigit() else 0
    revision = ""
    if "-" in version:
        version, revision = version.rsplit("-", 1)

    def runs(text):
        parts, number = [], ""
        for char in text:
            if char.isdigit():
                number += char
            else:
                if number:
                    parts.append((1, int(number), ""))
                    number = ""
                parts.append((0, 0, char))
        if number:
            parts.append((1, int(number), ""))
        return parts

    return (epoch, runs(version), runs(revision))


def collect(repo, layout):
    """Every .deb in the working tree, as (path, name to write in Filename)."""
    found = []
    if layout == "flat":
        for name in sorted(os.listdir(repo)):
            path = os.path.join(repo, name)
            if name.endswith(".deb") and os.path.isfile(path):
                found.append((path, name))
    else:
        pool = os.path.join(repo, "pool")
        for root, _, files in os.walk(pool):
            for name in sorted(files):
                if name.endswith(".deb"):
                    path = os.path.join(root, name)
                    found.append((path, os.path.relpath(path, repo)))
    return sorted(found, key=lambda item: os.path.basename(item[0]))


def write_release(target, suite, component, architectures, description, index_names):
    lines = [
        "Origin: Zient",
        "Label: Zient",
        "Suite: %s" % suite,
        "Codename: %s" % suite,
        "Date: %s" % email.utils.formatdate(usegmt=True),
        "Architectures: %s" % " ".join(sorted(architectures)),
        "Components: %s" % component,
        "Description: %s" % description,
    ]
    totals = {}
    for name in index_names:
        size, digest = hashes(os.path.join(target, name))
        totals[name] = (size, digest)
    for algorithm, label in (("md5", "MD5Sum"), ("sha1", "SHA1"),
                             ("sha256", "SHA256"), ("sha512", "SHA512")):
        lines.append("%s:" % label)
        for name in index_names:
            size, digest = totals[name]
            lines.append(" %s %d %s" % (digest[algorithm], size, name))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True, help="working tree of the repository")
    parser.add_argument("--layout", choices=("flat", "dists"), default="flat")
    parser.add_argument("--suite", default="stable")
    parser.add_argument("--component", default="main")
    parser.add_argument("--arch", default="amd64",
                        help="only used by --layout dists, which puts the index under binary-<arch>")
    parser.add_argument("--description", default="Zient packages")
    args = parser.parse_args()

    repo = os.path.abspath(args.repo)
    packages = collect(repo, args.layout)

    stanzas = [stanza(path, name) for path, name in packages]
    stanzas.sort(key=lambda text: (field(text, "Package"), version_key(field(text, "Version"))))
    # A blank line between stanzas is part of the format, not decoration: a
    # parser reading the file in paragraph mode sees one package per paragraph,
    # and without the separator it sees only the last one. That is exactly the
    # bug this file shipped with for an hour.
    body = "\n\n".join(stanzas) + ("\n" if stanzas else "")

    if args.layout == "flat":
        target = repo
    else:
        target = os.path.join(repo, "dists", args.suite, args.component,
                              "binary-" + args.arch)

    os.makedirs(target, exist_ok=True)

    # An empty repository publishes only the compressed index. Two things make
    # that necessary and one makes it safe:
    #   GitHub's release upload endpoint refuses a zero-byte asset, so an empty
    #   Packages cannot be published at all;
    #   apt refuses a Packages that is whitespace and nothing else
    #   ("Encountered a section with no Package: header"), so it cannot be
    #   padded to one byte either;
    # and it is safe because apt asks for the compressed index when that is what
    # the Release file lists, which is exactly what happens here. The moment
    # there is one package, both files are written and both are listed.
    written = ["Packages.gz"]
    if stanzas:
        with open(os.path.join(target, "Packages"), "w", encoding="utf-8") as handle:
            handle.write(body)
        written.insert(0, "Packages")
    elif os.path.exists(os.path.join(target, "Packages")):
        # a repository that had packages and now has none
        os.unlink(os.path.join(target, "Packages"))
    with open(os.path.join(target, "Packages.gz"), "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, compresslevel=9) as packed:
            packed.write(body.encode())

    architectures = {field(text, "Architecture") for text in stanzas}
    architectures.discard("")
    architectures.discard("all")
    if not architectures:
        architectures = {"amd64"}

    release_at = target if args.layout == "flat" else os.path.join(repo, "dists", args.suite)
    with open(os.path.join(release_at, "Release"), "w", encoding="utf-8") as handle:
        handle.write(write_release(target, args.suite, args.component, architectures,
                                   args.description, written))

    # Read the file back the way apt and dpkg read it. A file that does not
    # parse back to the packages that were put into it is not an index.
    packages_path = os.path.join(target, "Packages")
    text = open(packages_path, encoding="utf-8").read() if os.path.exists(packages_path) else ""
    paragraphs = [block for block in text.split("\n\n") if block.strip()]
    if len(paragraphs) != len(stanzas):
        raise SystemExit("mkindex: wrote %d package(s) and the file parses back as %d; "
                         "refusing to leave a broken index" % (len(stanzas), len(paragraphs)))

    print("indexed %d package(s) into %s" % (len(stanzas), os.path.relpath(target, repo)))
    for path, name in packages:
        print("   %s" % name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
