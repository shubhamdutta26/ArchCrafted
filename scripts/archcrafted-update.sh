#!/usr/bin/env bash
set -Eeuo pipefail
case $# in
    0) args=(--update) ;;
    1) case $1 in
        --full|--rebuild-greeter) args=(--update "$1") ;;
        --help|-h) printf '%s\n' 'Usage: archcrafted-update [--full | --rebuild-greeter]' 'Default: full official upgrade, optimized managed and interactive additional AUR updates, conditional greeter rebuild.' '--full: recheck all managed personal and AUR targets; keep greeter fingerprint checks.' '--rebuild-greeter: force a reviewed personal greeter rebuild after the full upgrade.'; exit 0 ;;
        *) printf '%s\n' 'Invalid updater option. Use --help.' >&2; exit 1 ;;
    esac ;;
    *) printf '%s\n' 'Only one updater option is allowed.' >&2; exit 1 ;;
esac
(( EUID != 0 )) || { printf '%s\n' 'Run as your normal user.' >&2; exit 1; }
[[ -t 0 ]] || { printf '%s\n' 'Run in an interactive terminal.' >&2; exit 1; }
script=$(realpath -e -- "${BASH_SOURCE[0]}")
ROOT=$(cd -- "$(dirname -- "$script")/.." && pwd -P)
# The shared --update entry point acquires the idle/sleep inhibitor.
exec bash "$ROOT/install.sh" "${args[@]}"
