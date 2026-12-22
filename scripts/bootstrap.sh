#!/usr/bin/env bash
# Run a locally trusted copy of this script; never pipe an unverified remote script into bash.
set -Eeuo pipefail
umask 077
[[ $# == 3 || ( $# == 4 && $4 == --legacy-layout ) ]] || { echo 'Usage: bash bootstrap.sh OWNER/REPO TAG TRUSTED-KEYRING.gpg [--legacy-layout]' >&2; exit 2; }
repo=$1 tag=$2 keyring=$3
layout=archcrafted
if [[ ${4:-} == --legacy-layout ]]; then layout=arch-desktop; fi
[[ $repo =~ ^[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+$ && $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-dev|-rc\.[1-9][0-9]*)?$ ]] || { echo 'Invalid repository or version.' >&2; exit 2; }
[[ $keyring == /* && -f $keyring && ! -L $keyring ]] || { echo 'An independently trusted absolute keyring path is required.' >&2; exit 2; }
(( EUID != 0 )) || { echo 'Run as normal user.' >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
base="https://github.com/$repo/releases/download/$tag"
name="$layout-$tag.tar.gz"
for file in "$name" "$name.sig"; do
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --max-time 120 --max-filesize 16777216 "$base/$file" -o "$work/$file"
done
# The keyring must be provisioned independently and contain only trusted release keys.
gpgv --keyring "$keyring" "$work/$name.sig" "$work/$name"
# The installed updater commands link into this checkout, so it must persist.
releases=${XDG_DATA_HOME:-$HOME/.local/share}/archcrafted-releases
[[ $releases == /* ]] || { echo 'XDG_DATA_HOME must be an absolute path.' >&2; exit 1; }
mkdir -p -- "$releases"
src=$(mktemp -d -- "$releases/$tag.XXXXXXXX")
keep=''
trap 'rm -rf -- "$work"; if [[ -z $keep ]]; then rm -rf -- "$src"; fi' EXIT
tar --extract --gzip --file "$work/$name" --directory "$src" --no-same-owner --no-same-permissions
[[ -f $src/$layout/install.sh && ! -L $src/$layout/install.sh ]] || { echo 'Invalid release layout.' >&2; exit 1; }
[[ $(cat "$src/$layout/VERSION") == "${tag#v}" ]] || { echo 'Signed release version mismatch.' >&2; exit 1; }
keep=1
echo "Release checkout (keep it): $src/$layout"
bash "$src/$layout/install.sh" --install
