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
    local profile=$1 targets package installed version inventory name extra unmanaged rows
    local -a candidates=()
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
        if [[ $package == brave-bin && -z ${local_versions[$package]:-} ]]; then continue; fi
        version=${AUR_UPDATE_VERSIONS[$package]:-}
        [[ -n $version ]] || die "Managed AUR metadata missing for $package."
        if [[ -n ${local_versions[$package]:-} ]]; then
            installed=${local_versions[$package]}
            if [[ $installed != "$version" ]]; then printf '%s %s -> %s\n' "$package" "$installed" "$version"; fi
        else
            printf '%s not-installed -> %s\n' "$package" "$version"
        fi
    done <<< "$targets"
    unmanaged=$(aur_unmanaged_targets "$profile") || die 'Cannot read unmanaged package inventory.'
    if [[ -n $unmanaged ]]; then
        mapfile -t candidates <<< "$unmanaged"
        rows=$(aur_unmanaged_update_rows "${candidates[@]}") || die 'Unmanaged AUR metadata check failed.'
        if [[ -n $rows ]]; then printf '%s\n' "$rows"; fi
    fi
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
