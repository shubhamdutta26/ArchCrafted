#!/usr/bin/env bash
# Build a private, disposable profile tree; never deploy to the live desktop.
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
if (( $# != 0 )); then
    printf 'Usage: bash scripts/stage-desktop-profile.sh\n' >&2
    exit 2
fi
exec python3 -B "$ROOT/scripts/export-dotfiles.py" --stage-profile
