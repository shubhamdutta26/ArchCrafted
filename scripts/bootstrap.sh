#!/usr/bin/env bash
# Run a locally trusted copy of this script; never pipe an unverified remote script into bash.
set -Eeuo pipefail
umask 077
[[ $# == 3 || ( $# == 4 && $4 == --legacy-layout ) ]] || { echo 'Usage: bash bootstrap.sh OWNER/REPO TAG TRUSTED-KEYRING.gpg [--legacy-layout]' >&2; exit 2; }
repo=$1 tag=$2 keyring=$3
layout=archcrafted
if [[ ${4:-} == --legacy-layout ]]; then layout=arch-desktop; fi
[[ $repo =~ ^[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+$ && ${repo#*/} != . && ${repo#*/} != .. &&
    $tag =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-dev|-rc\.[1-9][0-9]*)?$ ]] || { echo 'Invalid repository or version.' >&2; exit 2; }
[[ $keyring == /* && -f $keyring && ! -L $keyring ]] || { echo 'An independently trusted absolute keyring path is required.' >&2; exit 2; }
(( EUID != 0 )) || { echo 'Run as normal user.' >&2; exit 1; }
# The installer requires the standard XDG data path. Match that constraint
# before downloading and never install into a symlinked home/data tree.
[[ $HOME =~ ^/[a-zA-Z0-9_./-]+$ && $(realpath -e -- "$HOME") == "$HOME" &&
    ${XDG_DATA_HOME:-$HOME/.local/share} == "$HOME/.local/share" ]] || {
    echo 'A real absolute HOME and standard XDG_DATA_HOME are required.' >&2; exit 1;
}
work=$(mktemp -d)
stage=''
# shellcheck disable=SC2329
cleanup() {
    if [[ -n $stage ]]; then rm -rf -- "$stage"; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
base="https://github.com/$repo/releases/download/$tag"
name="$layout-$tag.tar.gz"
for file in "$name" "$name.sig"; do
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --max-time 120 --max-filesize 16777216 "$base/$file" -o "$work/$file"
done
# The keyring must be provisioned independently and contain only trusted release keys.
gpgv --keyring "$keyring" "$work/$name.sig" "$work/$name"
# Promote the verified tree on the same filesystem before invoking the
# installer: its launchers resolve the source path for every later update.
# Do not replace, merge into, or follow an existing release directory.
parent="$HOME/.local/share/archcrafted/releases"
release="$parent/$tag"
for directory in "$HOME" "$HOME/.local" "$HOME/.local/share" "$HOME/.local/share/archcrafted" "$parent"; do
    if [[ ! -e $directory && ! -L $directory ]]; then mkdir -m 700 -- "$directory"; fi
    [[ -d $directory && ! -L $directory && -O $directory ]] || {
        echo "Unsafe release directory: $directory" >&2; exit 1;
    }
    mode=$(stat -c %a -- "$directory")
    (( (8#$mode & 0022) == 0 )) || {
        echo "Release directory is group/world writable: $directory" >&2; exit 1;
    }
done
[[ ! -e $release && ! -L $release ]] || {
    echo "Release already exists; refusing to overwrite or reinstall: $release" >&2; exit 1;
}
stage=$(mktemp -d -- "$parent/.stage.XXXXXXXX")
tar --extract --gzip --file "$work/$name" --directory "$stage" --no-same-owner --no-same-permissions
source_dir="$stage/$layout"
[[ -d $source_dir && ! -L $source_dir && -f $source_dir/install.sh && ! -L $source_dir/install.sh &&
    -f $source_dir/VERSION && ! -L $source_dir/VERSION &&
    ! -e $source_dir/.git && ! -L $source_dir/.git &&
    ! -e $source_dir/.archcrafted-release && ! -L $source_dir/.archcrafted-release ]] || {
    echo 'Invalid release layout.' >&2; exit 1;
}
[[ $(cat "$source_dir/VERSION") == "${tag#v}" ]] || {
    echo 'Signed release version mismatch.' >&2; exit 1;
}
# Local provenance for metadata-only checks, NOT a replacement for gpgv.
printf '%s\n' "$repo" "$tag" > "$source_dir/.archcrafted-release"
chmod 700 -- "$source_dir"
# GNU mv -n may return success when a target appears. Verify promotion.
mv -T -n -- "$source_dir" "$release"
[[ ! -e $source_dir && ! -L $source_dir && -d $release && ! -L $release ]] || {
    echo "Release promotion refused: $release" >&2; exit 1;
}
echo "Verified installer retained at: $release"
# Keep the verified source even if installation fails: some launchers or
# installation records may already refer to it. Never silently roll back.
if bash "$release/install.sh" --install; then
    exit 0
else
    status=$?
    echo "Installation exited $status; source retained at $release. Review the installation log before retrying." >&2
    exit "$status"
fi
