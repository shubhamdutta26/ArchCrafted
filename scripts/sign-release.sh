#!/usr/bin/env bash
# Maintainer-only: build a deterministic source archive from a committed tag, then sign offline.
set -Eeuo pipefail
umask 077
[[ $# == 2 ]] || { echo 'Usage: bash scripts/sign-release.sh TAG SIGNING-FINGERPRINT' >&2; exit 2; }
tag=$1 key=$2
[[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-dev|-rc\.[1-9][0-9]*)?$ && $key =~ ^[A-Fa-f0-9]{40}$ ]] || { echo 'Invalid tag or fingerprint.' >&2; exit 2; }
# Stable publication intentionally gated until the release acceptance checklist is complete.
[[ $tag == *-dev || $tag =~ -rc\.[1-9][0-9]*$ ]] || { echo 'Stable signing is disabled during development.' >&2; exit 1; }
[[ $(git show "refs/tags/$tag:VERSION") == "${tag#v}" ]] || { echo 'Tag/version mismatch.' >&2; exit 1; }
mkdir -p build
out="build/archcrafted-$tag.tar.gz"
[[ ! -e $out && ! -L $out && ! -e $out.sig && ! -L $out.sig ]] || { echo 'Existing release files; refusing to overwrite.' >&2; exit 1; }
git archive --format=tar --prefix=archcrafted/ "refs/tags/$tag" | gzip -n > "$out"
gpg --local-user "$key" --detach-sign --output "$out.sig" "$out"
sha256sum "$out" "$out.sig"
