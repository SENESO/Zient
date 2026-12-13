#!/bin/sh
# Generate the key that signs Zient's repository, and nothing else.
#
# The private key is created inside $GNUPGHOME (default /srv/zient-repo/gnupg,
# mode 0700) and never leaves it. It is not in git, it is not in the image, and
# nothing in this repository can read it. Back it up offline; if it is lost, the
# repository cannot be signed and every installed system stops trusting updates.
#
# Usage:
#   repo/scripts/zient-repo-key.sh                 # create the key
#   repo/scripts/zient-repo-key.sh --show          # print fingerprint and stop
#   repo/scripts/zient-repo-key.sh --export DIR    # write the public keyring
#
# Environment:
#   GNUPGHOME      where the key lives (default /srv/zient-repo/gnupg)
#   ZIENT_KEY_UID  key identity (default "Zient Archive Signing Key <repo@zient.io>")

set -eu

GNUPGHOME=${GNUPGHOME:-/srv/zient-repo/gnupg}
UID_STRING=${ZIENT_KEY_UID:-"Zient Archive Signing Key <repo@zient.io>"}
PUBLIC_DIR=${PUBLIC_DIR:-/srv/zient-repo/public}

say() { printf 'zient-repo-key: %s\n' "$*" >&2; }

fingerprint() {
    gpg --homedir "$GNUPGHOME" --list-keys --with-colons "$UID_STRING" 2>/dev/null \
        | awk -F: '/^fpr:/ {print $10; exit}'
}

case "${1:-}" in
    --show)
        fp=$(fingerprint || true)
        if [ -z "${fp:-}" ]; then
            say "no key for $UID_STRING"
            exit 1
        fi
        echo "$fp"
        exit 0
        ;;
    --export)
        [ -n "${2:-}" ] || { say "--export needs a directory"; exit 2; }
        PUBLIC_DIR=$2
        ;;
esac

umask 077
mkdir -p "$GNUPGHOME"
chmod 700 "$GNUPGHOME"

if [ -n "$(fingerprint || true)" ]; then
    say "a key for $UID_STRING already exists; refusing to make a second one"
    say "fingerprint: $(fingerprint)"
    exit 1
fi

say "generating a signing key for $UID_STRING"
gpg --homedir "$GNUPGHOME" --batch --quiet --passphrase '' \
    --quick-generate-key "$UID_STRING" rsa4096 sign never

fp=$(fingerprint)
[ -n "$fp" ] || { say "the key was not created"; exit 1; }

mkdir -p "$PUBLIC_DIR"
gpg --homedir "$GNUPGHOME" --armor --export "$fp" > "$PUBLIC_DIR/zient-archive-keyring.asc"
gpg --homedir "$GNUPGHOME" --export "$fp" > "$PUBLIC_DIR/zient-archive-keyring.gpg"
chmod 644 "$PUBLIC_DIR/zient-archive-keyring.asc" "$PUBLIC_DIR/zient-archive-keyring.gpg"

say "fingerprint: $fp"
say "public key:  $PUBLIC_DIR/zient-archive-keyring.gpg"
say "private key stays in $GNUPGHOME; back that directory up offline"
