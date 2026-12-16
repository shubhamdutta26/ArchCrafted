#!/usr/bin/env bash
# The manifests are declarative; never eval or source their contents.
MANIFEST_NAMES=(base desktop apps aur security)
validate_manifests() {
    local directory=$1 personal=${2:-} name file line number count=0
    local -A seen=()
    local -a files=()
    for name in "${MANIFEST_NAMES[@]}"; do files+=("$directory/$name.txt"); done
    if [[ -n $personal ]]; then
        files+=("$personal/desktop-required.txt" "$personal/greeter-build.txt" "$personal/official.txt" "$personal/aur.txt")
    fi
    for file in "${files[@]}"; do
        [[ -f $file && -r $file ]] || die "Missing manifest: $file"
        number=0
        while IFS= read -r line || [[ -n $line ]]; do
            number=$((number + 1))
            [[ -z $line || $line == \#* ]] && continue
            [[ $line =~ ^[a-z0-9][a-z0-9@._+-]*$ ]] || die "Invalid package in $file:$number"
            [[ ! ${seen[$line]+present} ]] || die "Duplicate package: $line ($file:$number)"
            seen[$line]=1
            count=$((count + 1))
        done < "$file"
    done
    [[ $(package_targets "$directory/aur.txt") == brave-bin ]] || die 'Core AUR manifest must contain brave-bin only.'
    if [[ -n $personal ]]; then
        while IFS= read -r line; do
            [[ -z $line ]] && continue
            case "$line" in quarto-cli-bin|rstudio-desktop-bin|positron-ide-bin|localsend-bin|r-air-bin) ;; *) die "Unsupported personal AUR target: $line" ;; esac
        done < <(package_targets "$personal/aur.txt")
    fi
    (( count > 0 )) || die 'Package manifests are empty.'
    log "PASS: $count unique package names across selected manifests (syntax only)."
}
show_plan() {
    local directory=$1 name line
    for name in "${MANIFEST_NAMES[@]}"; do
        printf '\n[%s]\n' "$name"
        while IFS= read -r line || [[ -n $line ]]; do
            [[ -z $line || $line == \#* ]] && continue
            printf '  %s\n' "$line"
        done < "$directory/$name.txt"
    done
    printf '\n[upstream applications]\n  Strata (lgse/strata)\n  LazyVim (LazyVim/starter)\n'
    printf '\n[Noctalia integrations]\n  Greeter, native Polkit agent, bar, notifications, launcher, lock, logout, wallpaper, clipboard\n'
    printf '\nPlan only. No packages or services were changed.\n'
}

# Collect explicit targets from validated manifests and deduplicate overlapping
# hardware or shared stage requirements. Never source package lists.
package_targets() {
    local file line
    local -A seen=()
    for file in "$@"; do
        [[ -f $file && -r $file ]] || die "Cannot read package targets: $file"
        while IFS= read -r line || [[ -n $line ]]; do
            [[ -z $line || $line == \#* ]] && continue
            [[ $line =~ ^[a-z0-9][a-z0-9@._+-]*$ ]] || die "Invalid package target: $file"
            if [[ ! ${seen[$line]+present} ]]; then
                printf '%s\n' "$line"
                seen[$line]=1
            fi
        done < "$file"
    done
}

# Retry only download preparation; callers decide whether failure is fatal.
# The runner preserves the caller's existing logging behavior.
# shellcheck disable=SC2329 # Invoked indirectly by package_download_retry.
package_pacman() { sudo -n pacman "$@"; }
package_download_retry() {
    local runner=$1 action=$2 attempt
    shift 2
    [[ $action == -S || $action == -Syu ]] || die 'Invalid package download action.'
    for attempt in 1 2 3; do
        if "$runner" "$action" --downloadonly --needed --noconfirm -- "$@"; then return 0; fi
        (( attempt < 3 )) || return 1
        log "Download preparation failed (attempt $attempt/3); retrying with the existing pacman cache."
        sleep "$(( attempt * 5 ))"
    done
}

# Only a combined workflow uses prepared mode. Standalone stages always run
# a full upgrade. A failed required transaction is never replayed blindly.
required_package_stage() {
    local mode=$1 entries package
    shift
    local -a packages
    entries=$(package_targets "$@") || die 'Cannot collect package targets.'
    [[ -n $entries ]] || die 'No required package targets.'
    mapfile -t packages <<< "$entries"
    case "$mode" in
        standalone) sudo -n pacman -Syu --needed --noconfirm -- "${packages[@]}" || die 'Required official package transaction failed; stop and inspect.' ;;
        combined)
            # Retry only download-only preparation. Never replay a failed write,
            # and never refresh databases between preparation and the full upgrade.
            package_download_retry package_pacman -Syu "${packages[@]}" || die 'Required package downloads failed after three attempts; stop and inspect.'
            sudo -n pacman -Su --needed --noconfirm -- "${packages[@]}" || die 'Required official package transaction failed; stop and inspect.' ;;
        prepared)
            for package in "${packages[@]}"; do
                pacman -Q -- "$package" >/dev/null || die "Planned package missing: $package"
            done ;;
        *) die 'Invalid package stage mode.' ;;
    esac
}

# Do not mark a full installation complete if a planned package was omitted.
verify_manifest_packages() {
    local name
    local -a files=()
    for name in "${MANIFEST_NAMES[@]}"; do files+=("$ROOT/packages/$name.txt"); done
    required_package_stage prepared "${files[@]}"
}
