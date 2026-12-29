#!/usr/bin/env bash
# Put packages into Zient's apt repository and rebuild its index.
#
#   publish.sh --repo DIR --deb FILE [--deb FILE ...] --sign-with FINGERPRINT
#
# --repo is a working copy of the published repository: the workflow downloads
# the release's assets into it, this script adds packages and regenerates the
# index, and the workflow uploads the result. Keeping the GitHub calls out of
# here is what makes the script testable without a network or a token.
#
# What it refuses to do, and why each refusal exists:
#
#   publish a package whose name and version are already there with different
#     bytes. A published version has to mean one build, because a user who
#     installed it can never be told which one they have.
#   publish anything unsigned. An apt repository without a signature is not a
#     repository; --unsigned exists for tests and is never used by the workflow.
#   publish without saying what it did. It writes the order the files must be
#     uploaded in, so a client is never told about a file that is not there yet.
#
# Signing key: GNUPGHOME must already contain it. The workflow imports the
# secret into a throwaway keyring before calling this; nothing here touches a
# key on disk in the repository.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

repo=""
layout=flat
suite=stable
component=main
sign_with=""
unsigned=0
keep=0
commit=""
run_id=""
upload_order=""
delete_list=""
debs=()

while [ $# -gt 0 ]; do
  case "$1" in
    --repo)         repo=$2; shift 2 ;;
    --deb)          debs+=("$2"); shift 2 ;;
    --layout)       layout=$2; shift 2 ;;
    --suite)        suite=$2; shift 2 ;;
    --component)    component=$2; shift 2 ;;
    --sign-with)    sign_with=$2; shift 2 ;;
    --unsigned)     unsigned=1; shift ;;
    --keep)         keep=$2; shift 2 ;;
    --commit)       commit=$2; shift 2 ;;
    --run)          run_id=$2; shift 2 ;;
    --upload-order) upload_order=$2; shift 2 ;;
    --delete-list)  delete_list=$2; shift 2 ;;
    -h|--help)      sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "publish.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done

[ -n "$repo" ] || { echo "publish.sh: --repo is required" >&2; exit 2; }
mkdir -p "$repo"
repo=$(cd "$repo" && pwd)

if [ -z "$sign_with" ] && [ "$unsigned" -eq 0 ]; then
  echo "publish.sh: no --sign-with and no --unsigned. Nothing is published unsigned." >&2
  exit 2
fi

say() { echo "== $*"; }

# ---------------------------------------------------------------- what is there

# package<TAB>version<TAB>architecture<TAB>sha256, one line per published package
existing() {
  if [ -f "$repo/Packages" ]; then
    awk 'BEGIN { RS=""; FS="\n" }
         { p=""; v=""; a=""; s=""
           for (i = 1; i <= NF; i++) {
             if ($i ~ /^Package: /)      p = substr($i, 10)
             else if ($i ~ /^Version: /) v = substr($i, 10)
             else if ($i ~ /^Architecture: /) a = substr($i, 15)
             else if ($i ~ /^SHA256: /)  s = substr($i, 9)
           }
           if (p != "") print p "\t" v "\t" a "\t" s }' "$repo/Packages"
  fi
}

# where a .deb lives inside the tree
place() {
  local deb=$1 package=$2
  if [ "$layout" = flat ]; then
    printf '%s/%s\n' "$repo" "$(basename "$deb")"
  else
    printf '%s/pool/%s/%s/%s/%s\n' "$repo" "$component" "${package:0:1}" "$package" "$(basename "$deb")"
  fi
}

say "repository $repo ($layout layout)"

# Provenance is written to even when nothing is added, so the file exists for
# the upload order below and the repository always says where it came from.
[ -f "$repo/zient-provenance.txt" ] || printf '# package version architecture sha256 source-commit run published-at\n' > "$repo/zient-provenance.txt"
before=$(existing)
added=()
skipped=()
rebuilt=()

for deb in "${debs[@]}"; do
  [ -f "$deb" ] || { echo "publish.sh: no such package: $deb" >&2; exit 2; }
  package=$(dpkg-deb -f "$deb" Package)
  version=$(dpkg-deb -f "$deb" Version)
  arch=$(dpkg-deb -f "$deb" Architecture)
  [ -n "$package" ] && [ -n "$version" ] && [ -n "$arch" ] \
    || { echo "publish.sh: $deb has no Package, Version or Architecture" >&2; exit 2; }
  digest=$(sha256sum "$deb" | cut -d' ' -f1)

  # the same name and version, twice
  match=$(printf '%s\n' "$before" | awk -F'\t' -v p="$package" -v v="$version" -v a="$arch" \
            '$1 == p && $2 == v && $3 == a { print $4 }' | sed -n '1,1p' || true)
  if [ -n "$match" ]; then
    if [ "$match" = "$digest" ]; then
      echo "   $package $version $arch is already published with these exact bytes"
      skipped+=("$package $version $arch")
      continue
    fi
    # The same version, built again, with different bytes. A .deb is not
    # reproducible - it carries build timestamps and file order - so this is what
    # a rebuild of an unchanged version looks like, and refusing it stops a
    # publish for no user-visible reason: apt needs one build of a version, and
    # the published one already serves it. So the published bytes win, the rebuild
    # is named in full, and the publish carries on. What this check was written to
    # catch - a code change shipped under a reused version - cannot be told apart
    # from a rebuild by a digest; that is what bumping ZIENT_PACKAGE_REVISION is
    # for, and zient-provenance.txt records which commit produced what is live.
    # Different bytes is not yet a verdict. Two builds of the same tree can differ
    # only by their timestamps - the package build now pins those, but a build
    # from before that change is still on the release - so the contents are
    # compared, not the digests. Identical contents are a rebuild and are skipped;
    # different contents under a version that is already published are a real
    # defect and stop the publish, because that is a change users would never
    # receive.
    published_path=$(find "$repo" -name "${package}_${version}_*.deb" -print 2>/dev/null | sed -n '1,1p')
    contents_same=0
    if [ -n "$published_path" ]; then
      was=$(mktemp -d); now=$(mktemp -d)
      if dpkg-deb -x "$published_path" "$was" 2>/dev/null && dpkg-deb -x "$deb" "$now" 2>/dev/null; then
        diff -r -q "$was" "$now" > /tmp/publish-contents.$$ 2>&1 && contents_same=1
      fi
      rm -rf "$was" "$now"
    fi
    if [ "$contents_same" -eq 1 ]; then
      echo "   $package $version $arch is a rebuild: the same contents, different bytes"
      echo "     published: $match"
      echo "     this one:  $digest  (skipped, the published build stays)"
      rebuilt+=("$package $version $arch")
      skipped+=("$package $version $arch")
      continue
    fi
    # The versions printed here are the two this comparison actually saw, not a
    # remembered pair: the published one is read from the package in the
    # repository, the new one from the package handed in. A refusal that names
    # the wrong revision sends the next person to bump a number that is already
    # published, so nothing in this message is hardcoded.
    published_version=$(dpkg-deb -f "$published_path" Version 2>/dev/null || printf '%s' "$version")
    case "$package" in
      zient-wine) revision_file="ZIENT_PACKAGE_REVISION in zient/windows/wine/version.mk" ;;
      *)          revision_file="the package's own revision, in the same commit as the change" ;;
    esac
    cat >&2 <<ZE_COLLISION
publish.sh: $package $arch is already published at $published_version with different contents.
  published: $match   ($package $published_version $arch)
  this one:  $digest   ($package $version $arch)
The files inside the two packages differ, so this is a change shipped under a
version that is already out - apt will never deliver it to anyone. Nothing was
written. Give this build a version nobody has installed: bump
  $revision_file
and publish that instead.
ZE_COLLISION
    sed -n '1,20p' /tmp/publish-contents.$$ >&2 || true
    rm -f /tmp/publish-contents.$$
    exit 1
  fi

  destination=$(place "$deb" "$package")
  mkdir -p "$(dirname "$destination")"
  if [ "$(cd "$(dirname "$deb")" && pwd)/$(basename "$deb")" != "$destination" ]; then
    cp "$deb" "$destination"
  fi
  echo "   added $package $version $arch  $(du -h "$destination" | cut -f1)"
  added+=("$destination")

  # provenance: which build produced this package
  printf '%s %s %s %s %s %s %s\n' "$package" "$version" "$arch" "$digest" \
    "${commit:-unknown}" "${run_id:-local}" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    >> "$repo/zient-provenance.txt"
done

# ---------------------------------------------------------------- the index
#
# Index first, then prune, then index again if anything went. Pruning from the
# index rather than from the files means it can only ever drop a version the
# repository actually published.

say "index"
index() {
  python3 "$here/mkindex.py" --repo "$repo" --layout "$layout" \
    --suite "$suite" --component "$component" --description "Zient packages"
}
index

# versions oldest first, compared the way dpkg compares them, not the way sort
# compares strings
oldest_first() {
  local sorted=() version index_at
  while read -r version; do
    [ -n "$version" ] || continue
    index_at=${#sorted[@]}
    for i in "${!sorted[@]}"; do
      if dpkg --compare-versions "$version" lt "${sorted[$i]}"; then
        sorted=("${sorted[@]:0:$i}" "$version" "${sorted[@]:$i}")
        index_at=-1
        break
      fi
    done
    if [ "$index_at" -ne -1 ]; then sorted+=("$version"); fi
  done
  if [ "${#sorted[@]}" -gt 0 ]; then printf '%s\n' "${sorted[@]}"; fi
}

if [ "$keep" -gt 0 ]; then
  say "keeping $keep version(s) of each package"
  pruned=0
  while read -r package; do
    [ -n "$package" ] || continue
    mapfile -t versions < <(existing | awk -F'\t' -v p="$package" '$1 == p { print $2 }' | sort -u)
    [ "${#versions[@]}" -gt "$keep" ] || continue
    mapfile -t ordered < <(printf '%s\n' "${versions[@]}" | oldest_first)
    drop_count=$(( ${#ordered[@]} - keep ))
    for version in "${ordered[@]:0:$drop_count}"; do
      while read -r name; do
        [ -n "$name" ] || continue
        find "$repo" -name "$name" -delete
        echo "   dropped $package $version ($name)"
        [ -n "$delete_list" ] && echo "$name" >> "$delete_list"
        pruned=$(( pruned + 1 ))
      done < <(find "$repo" -name "${package}_${version}_*.deb" -printf '%f\n' 2>/dev/null)
    done
  done < <(existing | cut -f1 | sort -u)
  if [ "$pruned" -gt 0 ]; then
    say "index again, without what was dropped"
    index
  fi
fi

# ---------------------------------------------------------------- signature

release_at=$repo
[ "$layout" = dists ] && release_at=$repo/dists/$suite

if [ "$unsigned" -eq 1 ]; then
  say "signature: skipped (--unsigned, tests only)"
else
  say "signature"
  pass=${ZIENT_APT_SIGNING_KEY_PASSPHRASE:-}
  sign() {
    gpg --batch --yes --pinentry-mode loopback --passphrase "$pass" \
      --local-user "$sign_with" "$@"
  }
  ( cd "$release_at" && sign --clearsign -o InRelease Release )
  ( cd "$release_at" && sign --detach-sign -o Release.gpg Release )
  ( cd "$release_at" && gpg --batch --verify InRelease >/dev/null 2>&1 ) \
    || { echo "publish.sh: the signature it just made does not verify" >&2; exit 1; }
  echo "   InRelease and Release.gpg written, InRelease verifies"
fi

# ------------------------------------------------------------------ upload order

if [ -n "$upload_order" ]; then
  : > "$upload_order"
  # the packages first: a client that reads a new index before its package is
  # there gets a hash mismatch, and the other order costs nothing.
  for path in "${added[@]}"; do echo "$path" >> "$upload_order"; done
  # Only files that are there: an empty repository publishes the compressed
  # index alone, because a zero-byte asset is refused by the upload endpoint.
  for path in "$repo/Packages.gz" "$repo/Packages" "$release_at/Release"; do
    [ -f "$path" ] && echo "$path" >> "$upload_order"
  done
  for path in "$release_at/Release.gpg" "$release_at/InRelease" "$repo/zient-provenance.txt"; do
    [ -f "$path" ] && echo "$path" >> "$upload_order"
  done
fi

say "done"
echo "   added ${#added[@]}, unchanged ${#skipped[@]}, rebuilds skipped ${#rebuilt[@]}"
if [ -f "$repo/Packages" ]; then
  echo "   the repository now holds:"
  awk -F': ' '/^Package: /{p=$2} /^Version: /{printf "     %s %s\n", p, $2}' "$repo/Packages"
fi
