#!/bin/sh
# Install the pinned Colloid icon theme into the image, at build time.
#
# Colloid is not packaged in Ubuntu, and vendoring it put 52 MB into the
# repository, so it is fetched here instead. The version and the checksum are
# fixed, so a build either gets exactly this theme or fails.
#
# Usage: tools/colloid/install.sh <destination, e.g. the image root's /usr/share/icons>
set -eu

VERSION=2026-08-10
URL="https://github.com/vinceliuice/Colloid-icon-theme/archive/refs/tags/${VERSION}.tar.gz"
SHA256=367c3ce3ab85721e41ca9aa4fccd1761ec236d1b8cd7daf65f5e9ec88c1a8a15

DESTINATION=${1:?usage: install.sh <destination>}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

echo "colloid: fetching ${VERSION}"
# A single reset cost run 367 a whole build. Five attempts, a few seconds apart,
# and the checksum below is what decides whether the bytes are the right ones:
# a truncated download that still unpacks is worse than a failed one.
fetch_once() {
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 0 -o "$WORK/colloid.tar.gz" "$URL"
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$WORK/colloid.tar.gz" "$URL"
    else
        python3 - "$URL" "$WORK/colloid.tar.gz" <<'PYTHON'
import sys, urllib.request
urllib.request.urlretrieve(sys.argv[1], sys.argv[2])
PYTHON
    fi
}

# A tarball the runner already has, from the workflow's cache. The checksum is
# checked the same way a download is, so a corrupt cache is caught here rather
# than unpacked, and it falls through to the fetch when it does not match.
if [ -n "${ZIENT_COLLOID_TARBALL:-}" ] && [ -f "${ZIENT_COLLOID_TARBALL}" ] \
   && echo "${SHA256}  ${ZIENT_COLLOID_TARBALL}" | sha256sum -c - >/dev/null 2>&1; then
    echo "colloid: using the cached ${VERSION} tarball"
    cp "${ZIENT_COLLOID_TARBALL}" "$WORK/colloid.tar.gz"
    break_out=1
fi

attempt=1
while [ -z "${break_out:-}" ]; do
    if fetch_once; then
        if echo "${SHA256}  $WORK/colloid.tar.gz" | sha256sum -c - >/dev/null 2>&1; then
            break
        fi
        echo "colloid: attempt ${attempt} downloaded the wrong bytes" >&2
    else
        echo "colloid: attempt ${attempt} failed to download" >&2
    fi
    if [ "$attempt" -ge 5 ]; then
        echo "colloid: giving up after five attempts" >&2
        exit 1
    fi
    attempt=$((attempt + 1))
    sleep $((attempt * 2))
done

# Keep the bytes for the next build when the runner offers a cache directory.
if [ -n "${ZIENT_COLLOID_CACHE:-}" ] && [ ! -f "${ZIENT_COLLOID_CACHE}" ]; then
    mkdir -p "$(dirname "${ZIENT_COLLOID_CACHE}")" 2>/dev/null || true
    cp "$WORK/colloid.tar.gz" "${ZIENT_COLLOID_CACHE}" 2>/dev/null || true
fi
echo "${SHA256}  $WORK/colloid.tar.gz" | sha256sum -c - >/dev/null

tar xzf "$WORK/colloid.tar.gz" -C "$WORK"
cd "$WORK/Colloid-icon-theme-${VERSION}"
./install.sh -d "$WORK/out" --theme default >/dev/null 2>&1

# Only the dark variant ships. Its index.theme points seven entries at the light
# variant, which would be a broken link in the image, so those targets are
# copied in and the theme becomes self-contained.
cp -a "$WORK/out/Colloid-Dark" "$DESTINATION/Colloid-Dark"
rm -f "$DESTINATION/Colloid-Dark/icon-theme.cache"
for link in $(find "$DESTINATION/Colloid-Dark" -xtype l); do
    target=$(readlink "$link")
    case "$target" in
        ../../Colloid-Light/*)
            source="$WORK/out/Colloid-Light/${target#../../Colloid-Light/}"
            rm -f "$link"
            cp -a "$source" "$link"
            ;;
        *)
            # Upstream ships two links to a search.svg it does not provide.
            rm -f "$link"
            ;;
    esac
done

echo "colloid: installed ${VERSION} into ${DESTINATION}/Colloid-Dark"
