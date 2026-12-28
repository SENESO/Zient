# zient-apt

Zient's own apt repository: the place the image installs Zient's packages from,
and the place updates come from later.

    https://github.com/SENESO/Zient/releases/download/apt/

    deb [signed-by=/etc/apt/trusted.gpg.d/zient-archive.gpg] \
        https://github.com/SENESO/Zient/releases/download/apt/ ./

## Where it is, and why there

It is the assets of one GitHub release, tagged `apt`, on this repository.
Nothing is paid for, no domain is involved, and there is nothing to enable in
settings: the workflow creates the release on its first run.

The obvious alternative was GitHub Pages, which would have allowed the standard
`pool/` + `dists/` layout. Three facts decided against it, and all three were
tested rather than assumed:

* **apt does not accept an absolute URL in a package's `Filename:` field.** It
  joins the repository's address to the path and asks for
  `.../repo/https://elsewhere/...`. So the index and the packages have to be
  served from one place. Putting the index on Pages and the packages on Releases
  is not possible.
* **Pages caps a published site at 1 GB**, with a soft 100 GB/month of
  bandwidth, and its own limits page says Pages is not intended as free web
  hosting and names releases as the place to move large traffic. One Wine
  package is around 150 MB, so Pages stops being a repository after a handful
  of versions, and going past the cap breaks updates for people who have already
  installed.
* **A release cannot hold directories**, so the repository is flat: the index
  sits beside the packages instead of under `dists/`. apt supports this
  natively; a flat repository is declared with `./` where the suite would go.

Everything a repository needs is still there: `Packages` and `Packages.gz` list
every package with the hashes apt checks, `Release` carries the checksums of the
index, and `InRelease` is that file clearsigned. `mkindex.py --layout dists`
writes the standard `pool/` + `dists/` tree, so moving to a host that can serve
one is a change of layout flag and address, not a rewrite.

## What a publish does

`.github/workflows/apt-repo.yml` runs when a package build finishes, or by hand:

1. Downloads the `.deb` from that build. It never rebuilds anything.
2. **Runs the gate** (below) on that exact file.
3. Downloads the repository as it stands, so packages already published stay
   published.
4. Adds the new package, regenerates the index, signs it.
5. Uploads packages first, then the index, then the signature. A client that
   reads a new index before its package is there gets a hash mismatch; the other
   order costs nothing.
6. **Installs the package back from the public URL on a clean machine**, which
   is the only proof that the repository works.

Running the workflow by hand with no build behind it publishes no package and
only refreshes the index and its signature. That is how the repository exists
before the first package does, so the image is never pointed at a 404.

One thing to know about that empty state. It publishes the compressed index
alone, for two reasons that leave no alternative: GitHub's release upload
endpoint refuses a zero-byte asset, so an empty `Packages` cannot be published,
and apt refuses a `Packages` that is whitespace and nothing else
("Encountered a section with no Package: header"), so it cannot be padded to a
byte either. apt reads the compressed index happily, and prints one warning on
every update until the first package arrives:

    W: Skipping acquire of configured file 'Packages' as repository '...'
       does not seem to provide it (sources.list entry misspelt?)

That warning is the empty repository talking, not a broken address, and it goes
away the moment there is one package, because then both index files are written
and both are listed.

## The two gates

The repository is what people install from, so two things cannot happen:

* **A package whose smoke test has not passed on these bytes does not enter.**
  The build already tested its own package; the gate re-tests the file that
  arrived. An artifact can be replaced and an upload can truncate. A package
  that installs and then does nothing is the failure this catches.
* **A publish does not finish green unless the published package installs.**
  The last job is a separate machine with nothing installed on it, which trusts
  the committed public key and nothing else, runs `apt-get update`, downloads
  the package and runs its smoke test again.

A package with no conf in `packages.d/` is refused, not passed. The conf is
where a person wrote down what "this package works" means for it, and a missing
test must not read as a passed one.

A published version always means one build. Publishing the same name and version
with different bytes is refused; rebuild it as `-zient2`.

## The first real publish

Nothing here happens on its own until a package exists, and the Wine build is
what produces the first one. When its workflow goes green, `apt-repo` runs on
its own and publishes. This is the order to check it in, and what each step
proves. Do not skip to step 5.

**1. The run.** `apt-repo` in the Actions tab, or
`gh run list --workflow apt-repo --limit 1`. Two jobs have to be green, not one:
`publish` and `verify`. `verify` is the one that installs the package from the
public URL on a machine with nothing on it.

**2. The release holds a complete repository.** Open
`https://github.com/SENESO/Zient/releases/tag/apt`. It must hold, together: the
`.deb`, `Packages`, `Packages.gz`, `Release`, `Release.gpg`, `InRelease` and
`zient-provenance.txt`. `Packages` and `InRelease` both missing is the signature
of a publish that stopped before the index, which is what the first run did.

**3. The index describes a package, not an empty repository.**

    curl -sL https://github.com/SENESO/Zient/releases/download/apt/Packages

One stanza, with `Filename`, `Size` and `SHA256`. If this prints nothing, the
repository is still the empty one and everything below is meaningless.

**4. apt reads it and has nothing to say.** This is the step that decides
whether the repository is shippable, and it is where the empty-repository
warning must be gone:

    docker run --rm ubuntu:24.04 bash -c '
      apt-get update -qq &&
      apt-get install -y --no-install-recommends ca-certificates curl gnupg > /dev/null &&
      curl -fsSL https://github.com/SENESO/Zient/releases/download/apt/zient-archive.gpg \
        -o /etc/apt/trusted.gpg.d/zient-archive.gpg &&
      printf "Types: deb\nURIs: https://github.com/SENESO/Zient/releases/download/apt/\nSuites: ./\nComponents: \nSigned-By: /etc/apt/trusted.gpg.d/zient-archive.gpg\n" \
        > /etc/apt/sources.list.d/zient.sources &&
      apt-get update'

The last `apt-get update` must print no `W:` and no `E:` line for the Zient
source. `W: Skipping acquire of configured file 'Packages'` means the index is
still empty, so the publish did not carry a package.

**5. Only now, the wiring.** Patch 0002 adds `ZIENT_PKGS_URI` and
`ZIENT_PKGS_KEY` to `config/pop-os/26.04.mk` and the source block to
`mk/chroot.mk`. It must not land before step 4 passes: it points the image at
this address, and an address that answers 404, or one that makes apt warn on
every update, takes the image build with it.

**6. The real check, inside the image's own chroot.** Run the `build` workflow by
hand and read the chroot step's `apt-get update` output. It must be clean for
the Zient source. This is the only step that proves the build system writes the
source file the way this README says it does.

Then `zient-wine` can go into `DISTRO_PKGS`.

### What went wrong the first time, so it is not rediscovered

The first dispatch published no package, and failed at the upload: `HTTP 400,
Bad Content-Length`, uploading `Packages`. An empty repository produces a
zero-byte `Packages`, and GitHub's release upload endpoint refuses a zero-byte
asset. The fix was not to upload it: an empty repository publishes the
compressed index alone. That is why step 3 exists, and why the first publish
must carry a package rather than be made to work empty.

## The signing key

apt refuses an unsigned repository, so the index is signed with Zient's archive
key:

    Zient Archive Signing Key <apt@zient.invalid>
    ed25519, sign-only, no expiry

The fingerprint is in `fingerprint.txt` and the public half is
`zient-archive.gpg`, which is the file the image installs as
`/etc/apt/trusted.gpg.d/zient-archive.gpg`. Only the public half is ever in this
repository.

The private half is one GitHub Actions secret, `ZIENT_APT_SIGNING_KEY`, holding
the ASCII-armored private key, or that same key base64-encoded on one line,
which is what a field that will not take newlines needs. `apt-repo.yml` is the only file that reads it, it
imports it into a throwaway keyring on the runner, and it never writes it
anywhere. The workflow refuses to sign if the secret's fingerprint is not the
one in `fingerprint.txt`, because the key that signs has to be the key users
trust.

No expiry on purpose: an expired archive key breaks `apt update` for everyone
who has already installed, which is worse than a key rotated deliberately.

### Rotating it

1. Create the new key the same way, and add its public half to
   `zient-archive.gpg` (a keyring file can hold both keys; apt accepts a
   signature from either).
2. Publish once. `fingerprint.txt` names the key that must sign, so the workflow
   will refuse the old one; change `fingerprint.txt` and the secret in the same
   step, then publish.
3. After a release cycle, drop the old public key from the keyring and publish
   again.

## When a publish fails

The run says which of these it was:

* **The gate failed.** The package is not published, and the repository is
  untouched. Fix the package.
* **The version already exists with different bytes.** Bump the package version.
* **No signing key, or the wrong one.** `ZIENT_APT_SIGNING_KEY` is missing or
  holds a key that is not the one in `fingerprint.txt`. Nothing is published
  unsigned.
* **The verify job failed.** The package is published but does not install from
  the public URL. Check that the upload completed and that the release is
  public, then re-run.

## Adding a second package

1. Add `packages.d/<package>.conf` naming its smoke script and test dependencies.
2. Add its build workflow's name to `workflows:` in `apt-repo.yml`.
3. Add the package to `DISTRO_PKGS` in `config/pop-os/26.04.mk` if the image
   should carry it.
