#!/usr/bin/env bash
set -Eeuo pipefail
case $# in
    0) args=(--update) ;;
    1) case $1 in
        --doctor)
            script=$(realpath -e -- "${BASH_SOURCE[0]}")
            ROOT=$(cd -- "$(dirname -- "$script")/.." && pwd -P)
            exec python3 -B "$ROOT/scripts/archcrafted-doctor.py" ;;
        --status)
            script=$(realpath -e -- "${BASH_SOURCE[0]}")
            ROOT=$(cd -- "$(dirname -- "$script")/.." && pwd -P)
            # shellcheck source=modules/update-state.sh
            source "$ROOT/modules/update-state.sh"
            update_status "${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop"
            exit $? ;;
        --full|--rebuild-greeter) args=(--update "$1") ;;
        --help|-h) printf '%s\n' 'Usage: archcrafted-update [--full | --rebuild-greeter | --rebuild-aur PACKAGE | --status | --doctor]' 'Default: full official upgrade, optimized managed AUR updates and conditional greeter rebuild.' '--full: recheck all managed personal and AUR targets; keep greeter fingerprint checks.' '--rebuild-greeter: force a reviewed personal greeter rebuild after the full upgrade.' '--rebuild-aur PACKAGE: review and reinstall one installed managed AUR package after a full upgrade.' '--status: show the last update record without making changes.' '--doctor: print the offline local health snapshot.'; exit 0 ;;
        *) printf '%s\n' 'Invalid updater option. Use --help.' >&2; exit 1 ;;
    esac ;;
    2) [[ $1 == --rebuild-aur && $2 =~ ^[a-z0-9][a-z0-9@._+-]*$ ]] || { printf '%s\n' 'Invalid updater options. Use --help.' >&2; exit 1; }
       args=(--update --rebuild-aur "$2") ;;
    *) printf '%s\n' 'Invalid updater options. Use --help.' >&2; exit 1 ;;
esac
(( EUID != 0 )) || { printf '%s\n' 'Run as your normal user.' >&2; exit 1; }
[[ -t 0 ]] || { printf '%s\n' 'Run in an interactive terminal.' >&2; exit 1; }
script=$(realpath -e -- "${BASH_SOURCE[0]}")
ROOT=$(cd -- "$(dirname -- "$script")/.." && pwd -P)
exec bash "$ROOT/install.sh" "${args[@]}"
