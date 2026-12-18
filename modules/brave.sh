#!/usr/bin/env bash
brave_policy_path() { printf '%s\n' /etc/brave/policies/managed/arch-desktop.json; }

# All existing path components must be root-owned, non-symlink and not
# writable by unprivileged users. Check parents from the root down.
brave_policy_root_safe() {
    local metadata owner mode
    metadata=$(stat -c '%u %a' -- "$1") || return 1
    read -r owner mode <<< "$metadata"
    [[ $owner == 0 && $mode =~ ^[0-7]{3,4}$ ]] && (( (8#$mode & 022) == 0 ))
}
brave_policy_safe_parent() {
    local dir=$1
    if [[ $dir != / ]]; then
        brave_policy_safe_parent "$(dirname -- "$dir")" || return 1
    fi
    [[ ! -L $dir ]] || return 1
    if [[ -e $dir ]]; then
        [[ -d $dir && -x $dir ]] && brave_policy_root_safe "$dir"
    fi
}
brave_policy_status() {
    local policy candidate=$1 rc=0
    policy=$(brave_policy_path)
    if ! brave_policy_safe_parent "$(dirname -- "$policy")" || [[ -L $policy ]]; then
        printf 'unsafe\n'
    elif [[ ! -e $policy ]]; then
        printf 'missing\n'
    elif [[ ! -f $policy ]] || ! brave_policy_root_safe "$policy"; then
        printf 'unsafe\n'
    elif [[ ! -r $policy || ! -f $candidate || -L $candidate || ! -r $candidate ]]; then
        printf 'unreadable\n'
    else
        cmp -s -- "$candidate" "$policy" || rc=$?
        case $rc in 0) printf 'matched\n' ;; 1) printf 'different\n' ;; *) printf 'unreadable\n' ;; esac
    fi
}
brave_policy_report() {
    local status candidate
    # ROOT is assigned by install.sh (or by the standalone policy command).
    # shellcheck disable=SC2153
    candidate=$ROOT/config/brave/desktop.json
    status=$(brave_policy_status "$candidate")
    if [[ $status == matched ]]; then
        log 'Brave managed policy matches the reviewed source.'
    else
        log "WARNING: Brave managed policy is $status. Left unchanged; review with bash scripts/brave-policy.sh --check."
    fi
    if [[ -n ${UPDATE_RUN:-} ]]; then
        printf '%s\n' "$status" > "$UPDATE_RUN/brave-policy.txt" || log 'WARNING: Cannot record Brave policy status.'
    fi
}

# Validate the reviewed source before any privileged writes. No policy keys
# are changed by the updater: this validates structure, not browser support.
brave_policy_validate() {
    [[ -f $1 && ! -L $1 && -r $1 ]] || return 1
    python3 -I - "$1" <<'PY'
import json
import sys

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key: " + key)
        result[key] = value
    return result

def invalid_constant(value):
    raise ValueError("invalid JSON constant: " + value)

try:
    with open(sys.argv[1], encoding="utf-8") as source:
        data = json.load(source, object_pairs_hook=unique, parse_constant=invalid_constant)
    if not isinstance(data, dict):
        raise ValueError("policy must be a JSON object")
except (OSError, ValueError) as error:
    sys.exit(str(error))
PY
}

brave_policy_create_parent() {
    local dir=$1
    brave_policy_safe_parent "$dir" || return 1
    if [[ ! -d $dir ]]; then
        brave_policy_create_parent "$(dirname -- "$dir")" || return 1
        sudo -n mkdir -m 0755 -- "$dir" || return 1
    fi
    brave_policy_safe_parent "$dir" && [[ -d $dir ]]
}
brave_policy_original_matches() {
    local expected=$1 previous=$2 status
    status=$(brave_policy_status "$previous")
    case $expected in missing) [[ $status == missing ]] ;; different) [[ $status == matched ]] ;; *) return 1 ;; esac
}
# Use only fixed system paths, and publish atomically from a root-owned
# temporary file. Refuse an unexpected policy change after the review.
brave_policy_replace() (
    local candidate=$1 expected=$2 previous=$3 policy dir backup temp=''
    policy=$(brave_policy_path)
    dir=$(dirname -- "$policy")
    brave_policy_validate "$candidate" || die 'Invalid reviewed Brave policy.'
    brave_policy_original_matches "$expected" "$previous" || die 'Brave policy changed since review; refusing to write.'
    brave_policy_create_parent "$dir" || die 'Cannot create safe Brave policy directory.'
    if [[ $expected == different ]]; then
        backup=$(create_system_backup brave-policy) || die 'Cannot create Brave policy backup.'
        sudo -n cp -a -- "$policy" "$backup/arch-desktop.json" || die 'Cannot back up existing Brave policy.'
        sudo -n cmp -s -- "$previous" "$backup/arch-desktop.json" || die 'Brave policy changed during backup.'
        log "Original Brave policy backed up: $backup/arch-desktop.json"
    fi
    # shellcheck disable=SC2329 # Invoked by EXIT trap.
    cleanup_policy_temp() { if [[ -n $temp ]]; then sudo -n rm -f -- "$temp" || true; fi; }
    trap cleanup_policy_temp EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    temp=$(sudo -n mktemp -- "$dir/.archcrafted-brave.XXXXXXXX") || die 'Cannot stage Brave policy.'
    sudo -n install -o root -g root -m 0644 -- "$candidate" "$temp" || die 'Cannot stage Brave policy.'
    sudo -n cmp -s -- "$candidate" "$temp" || die 'Staged policy verification failed.'
    brave_policy_original_matches "$expected" "$previous" || die 'Brave policy changed since review; refusing to replace.'
    sudo -n mv -fT -- "$temp" "$policy" || die 'Cannot publish Brave policy.'
    temp=''
    [[ $(brave_policy_status "$candidate") == matched ]] || die 'Installed Brave policy verification failed.'
    log 'Reviewed Brave policy installed. Reload policies at brave://policy and inspect the result.'
)

brave_install() (
    local mode=${1:-fresh} candidate status
    case $mode in fresh|update) ;; *) die 'Invalid Brave installation mode.' ;; esac
    aur_ensure_helper
    aur_install_target brave-bin || die 'Required Brave installation failed; inspect Yay output.'
    pacman -Q brave-bin || die 'Expected Brave package missing.'
    if [[ $mode == update ]]; then
        brave_policy_report
    else
        candidate=$ROOT/config/brave/desktop.json
        status=$(brave_policy_status "$candidate")
        case $status in
            missing) brave_policy_replace "$candidate" missing "$candidate" ;;
            matched) log 'Brave managed policy matches the reviewed source.' ;;
            *) die "Existing Brave policy is $status; refusing to overwrite." ;;
        esac
    fi
)
