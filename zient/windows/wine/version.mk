# The one place the Wine version lives. build.sh, package.sh and the workflow
# all read this file, so a package can be traced back to an exact upstream
# release without asking anyone what was built.
#
# Why 11.0: it is the stable release of the 11 branch (2026-01-13), the one the
# distributions and Proton's base have had months of field time on. The 11.x
# snapshots (11.23 on 2026-11-27) carry fixes but are not releases, and 12.0 is
# at rc3 as of 2026-12-18 and goes final in January. Moving to 12.0 is a change
# to the four values below and a re-run of the workflow.
#
# Provenance, which the workflow checks before anything is compiled:
#   the tarball's sha256 and sha512 match the values here;
#   the sha512 also appears in WineHQ's sha512sums.asc, a clearsigned manifest
#   that gpg verifies against Alexandre Julliard's key, fetched by fingerprint.
WINE_VERSION=11.0
WINE_URL=https://dl.winehq.org/wine/source/11.0/wine-11.0.tar.xz
WINE_SHA256=c07a6857933c1fc60dff5448d79f39c92481c1e9db5aa628db9d0358446e0701
WINE_SHA512=a2c3db14f8cf0d19927466805c8f17c68ee7e93d1196d1162dd2279af497c21ec611a63f7a9de59953bbdfdb44c87d7bf55373c6533224a5d54e434c29428d1b
WINE_MANIFEST_URL=https://dl.winehq.org/wine/source/11.0/sha512sums.asc
WINE_MANIFEST_KEY=DA23579A74D4AD9AF9D3F945CEFAC8EAAF17519D

# The clock this Wine is built with, in seconds since the epoch, so the same
# source produces the same bytes whoever builds it and whenever. It is Wine
# 11.0's own release date, 2026-01-13 00:00:00 UTC - a fact about the source,
# recorded here with the rest of the pin, rather than the time of our commit
# (which changes with every commit and would make every rebuild differ) or the
# mtime of the extracted tarball (which depends on when it was extracted).
WINE_RELEASE_EPOCH=1768262400

# Our own revision of this Wine build, separate from upstream's version. It goes
# up whenever the package's contents change, because the repository refuses to
# publish the same version with different bytes: a rebuilt package is -zient2,
# not -zient1 again.
#
# Revision 6: runs 59 (4061113) and 60 (21736ed) produced the same .deb sha256 and
# byte-identical manifests, so the package is reproducible across separate
# runners and this is the first revision that can say so. The bytes are not those
# of zient5 - the packaging changed since it was published - which is exactly why
# the revision goes up rather than the package being rebuilt in place.
ZIENT_PACKAGE_REVISION=6

# Where the package installs. A directory per version, never /usr, because
# Zient will carry more than one Windows runtime (this Wine, and Proton for
# games) and the launcher picks one per program.
ZIENT_WINE_PREFIX=/opt/zient/wine
