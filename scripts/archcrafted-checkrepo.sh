#!/usr/bin/env bash
set -Eeuo pipefail
script=$(realpath -e -- "${BASH_SOURCE[0]}")
exec python3 "$(dirname -- "$script")/repository_updates.py" "$@"
