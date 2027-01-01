#!/usr/bin/env bash
set -euo pipefail
script=$(realpath -e -- "${BASH_SOURCE[0]}")
exec /usr/bin/python3 -I -B "$(dirname -- "$script")/archcrafted-menu.py" "$@"
