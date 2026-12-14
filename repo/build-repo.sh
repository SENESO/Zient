#!/bin/sh
# Build Zient's apt repository: the packages in repo/packages/, indexed,
# described and signed with the key in $GNUPGHOME.
#
#   repo/build-repo.sh --out mkosi.output/repo/www/apt --version 26.04.1
#
# What comes out, and why each part exists:
#   pool/main/...                 the .deb files, built from repo/packages/*
#   dists/resolute/Release        the index of the index: sizes and hashes of
#                                 everything apt is about to trust
#   dists/resolute/InRelease      that file, signed (apt's first choice)
#   dists/resolute/Release.gpg    that file, signed separately (older apt)
#   dists/resolute/main/binary-amd64/Packages[.gz]
#
# apt refuses an unsigned repository, and so does Zient: a machine that takes
# its updates from here has no other way to know the package it is installing
# came from us.
#
# The signing key is never in this repository. repo/scripts/zient-repo-key.sh
# creates it in $GNUPGHOME (default /srv/zient-repo/gnupg); CI creates a
# throwaway one per run, which is why the keyring it exports has to travel with
# the image that trusts it.
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=${OUT:-/srv/zient-repo/public}
VERSION=$(tr -d '[:space:]' < "$ROOT/mkosi.version" 2>/dev/null || echo 26.04)
SERIES=${SERIES:-resolute}
COMPONENT=${COMPONENT:-main}
ARCH=${ARCH:-amd64}
GNUPGHOME=${GNUPGHOME:-/srv/zient-repo/gnupg}
export GNUPGHOME

say() { printf 'zient-repo: %s\n' "$*"; }
die() { printf 'zient-repo: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --out) OUT=$2; shift 2 ;;
        --version) VERSION=$2; shift 2 ;;
        --series) SERIES=$2; shift 2 ;;
        -h|--help) sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

for tool in dpkg-deb gzip sha256sum; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool is not installed"
done
# apt-ftparchive is in apt-utils; dpkg-scanpackages is in dpkg-dev. Either one
# writes the same file, so the script takes whichever this host has.
if command -v apt-ftparchive >/dev/null 2>&1; then
    INDEXER=apt-ftparchive
elif command -v dpkg-scanpackages >/dev/null 2>&1; then
    INDEXER=dpkg-scanpackages
else
    die "neither apt-ftparchive (apt-utils) nor dpkg-scanpackages (dpkg-dev) is installed"
fi

DIST="$OUT/dists/$SERIES"
BINARY="$DIST/$COMPONENT/binary-$ARCH"
POOL="$OUT/pool/$COMPONENT"

mkdir -p "$BINARY" "$POOL"

# --- the packages ----------------------------------------------------------
# Each directory under repo/packages is one package: control.in with @VERSION@
# in it, and a files/ tree that becomes the package's contents. No debhelper, no
# rules file: these are Zient's own small packages and dpkg-deb is the whole
# build.
built=0
for source in "$ROOT"/repo/packages/*/; do
    [ -d "$source" ] || continue
    name=$(basename "$source")
    [ -f "$source/control.in" ] || die "$name has no control.in"

    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT INT TERM
    if [ -d "$source/files" ]; then
        cp -a "$source/files/." "$work/"
    fi
    # @VERSION@ in a file's contents is how the package says which release it
    # is; /usr/share/zient/release is what an installed machine shows.
    find "$work" -type f -exec sed -i "s/@VERSION@/$VERSION/g" {} +

    mkdir -p "$work/DEBIAN"
    sed -e "s/@VERSION@/$VERSION/g" -e "s/@ARCH@/all/g" "$source/control.in" > "$work/DEBIAN/control"
    # Every package here is a metapackage or a file drop, so "all" is honest;
    # a package with binaries sets Architecture: in its own control.in.
    if grep -q '^Architecture: all' "$work/DEBIAN/control"; then :; fi

    letter=$(printf '%s' "$name" | cut -c1)
    mkdir -p "$POOL/$letter/$name"
    deb="$POOL/$letter/$name/${name}_${VERSION}_all.deb"
    dpkg-deb --build --root-owner-group "$work" "$deb" >/dev/null \
        || die "dpkg-deb could not build $name"
    say "built $(basename "$deb")"
    built=$((built + 1))
    rm -rf "$work"
    trap - EXIT INT TERM
done
[ "$built" -gt 0 ] || die "repo/packages has no packages in it"

# --- the index -------------------------------------------------------------
# Run from $OUT so every Filename: in Packages is a path relative to the
# repository root, which is what apt expects to append to the source URL.
cd "$OUT"
if [ "$INDEXER" = "apt-ftparchive" ]; then
    apt-ftparchive packages "pool" > "$BINARY/Packages"
    apt-ftparchive contents "pool" > "$DIST/$COMPONENT/Contents-$ARCH" 2>/dev/null || true
else
    dpkg-scanpackages --arch "$ARCH" pool > "$BINARY/Packages"
fi
gzip -9 -k -f "$BINARY/Packages"

cat > "$BINARY/Release" <<EOF
Archive: $SERIES
Component: $COMPONENT
Origin: Zient
Label: Zient
Architecture: $ARCH
EOF

# --- the Release file ------------------------------------------------------
# Written here rather than generated, because every field apt checks has to be
# present and a generator that leaves one out produces a repository apt refuses
# with a message nobody can act on.
release_hashes() {
    cd "$DIST"
    for file in "$COMPONENT/binary-$ARCH/Packages" \
                "$COMPONENT/binary-$ARCH/Packages.gz" \
                "$COMPONENT/binary-$ARCH/Release"; do
        [ -f "$file" ] || continue
        size=$(stat -c %s "$file")
        printf ' %s %s %s\n' "$(md5sum "$file" | cut -d' ' -f1)" "$size" "$file"
    done
    cd - >/dev/null
}
md5s=$(release_hashes)
cd "$DIST"
sha1s=$(for f in "$COMPONENT/binary-$ARCH/Packages" "$COMPONENT/binary-$ARCH/Packages.gz" "$COMPONENT/binary-$ARCH/Release"; do
    [ -f "$f" ] && printf ' %s %s %s\n' "$(sha1sum "$f" | cut -d' ' -f1)" "$(stat -c %s "$f")" "$f"
done)
sha256s=$(for f in "$COMPONENT/binary-$ARCH/Packages" "$COMPONENT/binary-$ARCH/Packages.gz" "$COMPONENT/binary-$ARCH/Release"; do
    [ -f "$f" ] && printf ' %s %s %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$(stat -c %s "$f")" "$f"
done)
cd "$OUT"

{
    printf 'Origin: Zient\n'
    printf 'Label: Zient\n'
    printf 'Suite: %s\n' "$SERIES"
    printf 'Codename: %s\n' "$SERIES"
    printf 'Version: %s\n' "$VERSION"
    printf 'Architectures: %s\n' "$ARCH"
    printf 'Components: %s\n' "$COMPONENT"
    printf 'Description: Zient OS %s for Ubuntu %s\n' "$VERSION" "$SERIES"
    printf 'Date: %s\n' "$(date -u '+%a, %d %b %Y %H:%M:%S UTC')"
    printf 'MD5Sum:\n%s\n' "$md5s"
    printf 'SHA1:\n%s\n' "$sha1s"
    printf 'SHA256:\n%s\n' "$sha256s"
} > "$DIST/Release"

# --- the signature ---------------------------------------------------------
# InRelease is a clearsigned Release: apt reads one file and verifies the
# signature inside it. Release.gpg is the detached form older apt wants. Both
# are written, or neither is: an unsigned repository is not a repository.
if [ -n "${GNUPGHOME:-}" ] && [ -d "$GNUPGHOME" ]; then
    gpg --batch --yes --quiet --armor --digest-algo SHA256 \
        --clearsign -o "$DIST/InRelease" "$DIST/Release" \
        || die "gpg could not clearsign Release"
    gpg --batch --yes --quiet --armor --digest-algo SHA256 \
        --detach-sign -o "$DIST/Release.gpg" "$DIST/Release" \
        || die "gpg could not sign Release"
    say "signed $DIST/Release"
else
    say "WARNING: no GNUPGHOME at $GNUPGHOME; the repository is unsigned and apt will refuse it"
fi

say "repository: $OUT"
say "packages:   $(find "$POOL" -name '*.deb' | wc -l)"
say "index:      $(wc -l < "$BINARY/Packages") lines"
say "version:    $VERSION"
