#!/usr/bin/env bash
# Read-only checks: checkupdates uses a private sync database, not the live one.
updater_official_check() (
    local work output status=0
    command -v checkupdates >/dev/null || die 'Install pacman-contrib through the ArchCrafted updater first.'
    work=$(mktemp -d) || return 1
    trap 'rm -rf -- "$work"' EXIT
    output=$(LC_ALL=C CHECKUPDATES_DB="$work/db" timeout 120s checkupdates) || status=$?
    case $status in
        0) printf '%s\n' "$output" ;;
        2) [[ -z $output ]] || die 'Unexpected checkupdates output.' ;;
        *) die "Official update check failed (exit $status)." ;;
    esac
)
updater_aur_check() {
    local profile=$1 targets package installed version inventory name extra
    local -A local_versions=()
    inventory=$(LC_ALL=C pacman -Q) || die 'Cannot read installed package inventory.'
    [[ -n $inventory ]] || die 'Empty installed package inventory.'
    while read -r name installed extra; do
        [[ $name =~ ^[A-Za-z0-9][A-Za-z0-9@._+-]*$ && -n $installed && -z $extra ]] || die 'Invalid installed package inventory.'
        local_versions[$name]=$installed
    done <<< "$inventory"
    targets=$(aur_managed_targets "$profile") || return 1
    aur_prepare_update_snapshot "$profile" || die 'Managed AUR metadata check failed.'
    while IFS= read -r package; do
        version=${AUR_UPDATE_VERSIONS[$package]:-}
        [[ -n $version ]] || die "Managed AUR metadata missing for $package."
        if [[ -n ${local_versions[$package]:-} ]]; then
            installed=${local_versions[$package]}
            if [[ $installed != "$version" ]]; then printf '%s %s -> %s\n' "$package" "$installed" "$version"; fi
        else
            printf '%s not-installed -> %s\n' "$package" "$version"
        fi
    done <<< "$targets"
    return 0
}
updater_check() {
    local mode=$1 profile=$2 official='' aur=''
    case $mode in all|official|aur) ;; *) return 1 ;; esac
    # Buffer both results so a failed check is never displayed as a partial success.
    if [[ $mode != aur ]]; then official=$(updater_official_check) || return 1; fi
    if [[ $mode != official ]]; then aur=$(updater_aur_check "$profile") || return 1; fi
    if [[ -n $official ]]; then printf '%s\n' "$official"; fi
    if [[ -n $aur ]]; then printf '%s\n' "$aur"; fi
    return 0
}

# Human-readable opt-in diagnostics. Do not call this in the widget path:
# file checks can be expensive and the widget expects version rows only.
updater_package_file_check() {
    local package=$1 output rc=0 summary
    output=$(LC_ALL=C pacman -Qkk -- "$package" 2>&1) || rc=$?
    summary=${output#"$package: "}
    # A missing mtree, warning, permission error, missing summary or a modified
    # file is not a clean check, even if a particular Pacman version exits 0.
    if (( rc == 0 )) && [[ $output == "$package: "* && $summary =~ ^[0-9]+[[:space:]]total[[:space:]]files?,[[:space:]]0[[:space:]]altered[[:space:]]files?$ ]]; then
        printf '  Files: no discrepancies reported by pacman -Qkk.\n'
        return 0
    fi
    printf '  Files: review needed or check incomplete (pacman exit %s).\n' "$rc"
    if [[ -n $output ]]; then printf '%s\n' "$output"; fi
    return 1
}
updater_foreign_report() {
    local targets=$1 output rc=0 name version extra found=false
    output=$(LC_ALL=C pacman -Qm 2>&1) || rc=$?
    printf '\nUnmanaged foreign packages (relative to local sync databases):\n'
    # Pacman reports no matches with exit 1 and no output.
    if (( rc == 1 )) && [[ -z $output ]]; then
        printf '  None found.\n'
        return 0
    fi
    if (( rc != 0 )) || [[ -z $output ]]; then
        printf '  Foreign package inventory unavailable (exit %s).\n' "$rc"
        if [[ -n $output ]]; then printf '%s\n' "$output"; fi
        return 1
    fi
    # Validate the full result before reporting entries to avoid treating
    # diagnostic/warning lines as installed packages.
    while read -r name version extra; do
        if [[ ! $name =~ ^[A-Za-z0-9][A-Za-z0-9@._+-]*$ || ! $version =~ ^[A-Za-z0-9@._+:~\-]+$ || -n $extra ]]; then
            printf '  Foreign package inventory contains unexpected output; inspect pacman -Qm.\n'
            return 1
        fi
    done <<< "$output"
    while read -r name version; do
        if ! grep -Fxq -- "$name" <<< "$targets"; then
            printf '  %s %s\n' "$name" "$version"
            found=true
        fi
    done <<< "$output"
    if [[ $found == false ]]; then printf '  None found.\n'; fi
    return 0
}
updater_audit() {
    local profile=$1 targets inventory package name installed extra remote order issue=0
    local -A local_versions=()
    printf 'ArchCrafted managed AUR audit (%s profile) — read-only\n' "$profile"
    inventory=$(LC_ALL=C pacman -Q) || die 'Cannot read installed package inventory.'
    [[ -n $inventory ]] || die 'Empty installed package inventory.'
    while read -r name installed extra; do
        [[ $name =~ ^[A-Za-z0-9][A-Za-z0-9@._+-]*$ && -n $installed && -z $extra ]] || die 'Invalid installed package inventory.'
        local_versions[$name]=$installed
    done <<< "$inventory"
    targets=$(aur_managed_targets "$profile") || die 'Cannot identify managed AUR targets.'
    if ! aur_prepare_update_snapshot "$profile"; then
        AUR_UPDATE_VERSIONS=()
        printf 'Managed AUR RPC unavailable; version status is unknown. Local diagnostics continue.\n'
        issue=1
    fi
    while IFS= read -r package; do
        installed=${local_versions[$package]:-}
        remote=${AUR_UPDATE_VERSIONS[$package]:-}
        printf '\n%s (installed: %s; AUR metadata: %s)\n' "$package" "${installed:-not-installed}" "${remote:-unknown}"
        if [[ -z $remote ]]; then
            printf '  Version: metadata missing or unavailable; not verified current.\n'
            issue=1
        elif [[ -z $installed ]]; then
            printf '  Version: managed target not installed.\n'
        elif [[ $installed == "$remote" ]]; then
            printf '  Version: match only (not proof of recipe, ABI or file integrity).\n'
        elif order=$(aur_version_order "$installed" "$remote"); then
            case "$order" in
                remote-newer) printf '  Version: newer AUR version reported.\n' ;;
                local-newer) printf '  Version: installed version is newer; investigate before downgrading.\n' ;;
                equivalent) printf '  Version: equivalent ordering; version strings differ.\n' ;;
            esac
        else
            printf '  Version: comparison failed; status unknown.\n'
            issue=1
        fi
        if [[ -n $installed ]]; then
            if ! updater_package_file_check "$package"; then issue=1; fi
        else
            printf '  Files: not checked (not installed).\n'
        fi
    done <<< "$targets"
    if ! updater_foreign_report "$targets"; then issue=1; fi
    printf '\nForeign means absent from the local sync databases, not necessarily an AUR package.\n'
    printf 'The widget counts official updates and managed AUR version differences only.\n'
    printf 'File checks are not content authentication or ABI tests; investigate warnings and review rebuilds manually.\n'
    return "$issue"
}
