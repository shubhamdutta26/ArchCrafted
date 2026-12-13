#!/usr/bin/env bash
# The manifests are declarative; never eval or source their contents.
MANIFEST_NAMES=(base desktop apps aur security)
validate_manifests() {
    local directory=$1 personal=${2:-} name file line number count=0
    local -A seen=()
    local -a files=()
    for name in "${MANIFEST_NAMES[@]}"; do files+=("$directory/$name.txt"); done
    if [[ -n $personal ]]; then
        files+=("$personal/official.txt" "$personal/aur.txt")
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

# Install common dependencies before the desktop/application stages use them.
# The caller has already validated manifests and repository signature policy.
install_base_and_packages() {
    local entries
    local -a base
    entries=$(grep -vE '^(#|$)' "$ROOT/packages/base.txt") || die 'Cannot read base package manifest.'
    mapfile -t base <<< "$entries"
    sudo -n pacman -Syu --needed --noconfirm -- "${base[@]}" "$@"
}

# Do not mark a full installation complete if a planned package was omitted.
verify_manifest_packages() {
    local name file package
    for name in "${MANIFEST_NAMES[@]}"; do
        file="$ROOT/packages/$name.txt"
        while IFS= read -r package || [[ -n $package ]]; do
            [[ -z $package || $package == \#* ]] && continue
            pacman -Q -- "$package" >/dev/null || die "Planned package missing: $package"
        done < "$file"
    done
}
