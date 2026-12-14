#!/usr/bin/env bash
# Personal packages: trusted official repositories and explicitly reviewed AUR recipes.
personal_package_dir() { printf '%s\n' "$ROOT/profiles/personal/packages"; }
personal_aur_supported() {
    case "$1" in quarto-cli-bin|rstudio-desktop-bin|positron-ide-bin|localsend-bin|r-air-bin) return 0 ;; *) return 1 ;; esac
}
personal_aur_pin_current() {
    local package=$1 commit=$2 remote
    personal_aur_supported "$package" || return 1
    [[ $commit =~ ^[0-9a-f]{40}$ ]] || return 1
    remote=$(timeout 90 git ls-remote --exit-code "https://aur.archlinux.org/$package.git" refs/heads/master) || return 1
    [[ $remote == "$commit"$'\trefs/heads/master' ]]
}
personal_package_plan() {
    local directory name file label commit
    directory=$(personal_package_dir)
    for file in official aur; do
        if [[ $file == official ]]; then label='personal official packages'; else label='personal reviewed AUR packages'; fi
        printf '\n[%s]\n' "$label"
        while IFS= read -r name || [[ -n $name ]]; do
            [[ -z $name || $name == \#* ]] && continue
            printf '  %s\n' "$name"
            if [[ $file == aur ]]; then
                if personal_aur_supported "$name" && commit=$(read_reviewed_commit "$ROOT/sources/$name.commit"); then
                    printf '    reviewed pin: %s\n' "$commit"
                else printf '    REVIEW REQUIRED\n'; fi
            fi
        done < "$directory/$file.txt"
    done
}
personal_aur_build_install() (
    local package=$1 commit=$2 id state artifact files candidate installed metadata
    personal_aur_pin_current "$package" "$commit" || die "Personal AUR pin stale or unavailable: $package"
    id="adaur-$(cut -c1-18 /proc/sys/kernel/random/uuid)"
    state="/var/lib/$id"
    sudo -n test ! -e "$state" || die 'Build state already exists.'
    sudo -n test ! -L "$state" || die 'Unsafe build state.'
    sudo -n useradd --system --user-group --no-create-home --home-dir "$state" --shell /usr/bin/nologin "$id" || die 'Cannot create isolated build account.'
    trap 'sudo -n systemctl stop "$id.service" >/dev/null 2>&1 || true; sudo -n rm -rf -- "$state"; sudo -n userdel "$id"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    # Same isolated build policy as Brave; no sudo or dependency installation inside makepkg.
    # shellcheck disable=SC2016
    sudo -n systemd-run --unit="$id" --wait --pipe --collect --expand-environment=no \
        --property="User=$id" --property="Group=$id" --property="StateDirectory=$id" \
        --property=StateDirectoryMode=0700 --property=ProtectHome=yes \
        --property=ProtectSystem=strict --property=NoNewPrivileges=yes \
        --property=PrivateTmp=yes --property=PrivateDevices=yes \
        --property=ProtectKernelTunables=yes --property=ProtectKernelModules=yes \
        --property=ProtectControlGroups=yes --property=RuntimeMaxSec=1800 \
        /usr/bin/bash -Eeuc '
            export HOME="$STATE_DIRECTORY" PKGDEST="$STATE_DIRECTORY/out"
            export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
            mkdir -p "$PKGDEST"
            cd "$STATE_DIRECTORY"
            git clone --no-checkout --single-branch --branch master -- "https://aur.archlinux.org/$1.git" recipe
            cd recipe
            git -c core.hooksPath=/dev/null checkout --detach "$2"
            test "$(git rev-parse HEAD)" = "$2"
            makepkg --verifysource --noconfirm
            makepkg --cleanbuild --noconfirm
        ' _ "$package" "$commit" </dev/null || die "Isolated build failed: $package"
    files=$(sudo -n find "$state/out" -maxdepth 1 -type f -name "$package-*.pkg.tar.zst" -print) || die 'Cannot locate built package.'
    [[ -n $files && $files != *$'\n'* ]] || die "Unexpected package output: $package"
    artifact=$files
    metadata=$(sudo -n pacman -Qp -- "$artifact") || die 'Cannot read built package metadata.'
    [[ ${metadata%% *} == "$package" && $metadata == *' '* ]] || die 'Unexpected package name.'
    candidate=${metadata#* }
    if installed=$(pacman -Q -- "$package" 2>/dev/null); then
        local comparison
        comparison=$(vercmp "$candidate" "${installed#* }") || die "Cannot compare versions: $package"
        [[ $comparison == 0 || $comparison == 1 ]] || die "Refusing downgrade: $package"
    fi
    if ! personal_pacman -U --needed --noconfirm -- "$artifact"; then
        log "ERROR: Package installation failed: $package"
        exit 70 # Mutation failed: caller must stop, not treat this as a build skip.
    fi
    pacman -Q -- "$package" || { log "ERROR: Installed package missing: $package"; exit 70; }
)
# Optional failures are kept in the calling shell until final reporting.
PERSONAL_FAILURES=()
personal_reset_failures() { PERSONAL_FAILURES=(); }
personal_failure() {
    PERSONAL_FAILURES+=("$1: $2")
    log "WARNING: $1: $2"
}
personal_failure_recorded() {
    local entry
    for entry in "${PERSONAL_FAILURES[@]}"; do
        [[ $entry == "$1: "* ]] && return 0
    done
    return 1
}
personal_check_database() {
    [[ ! -e /var/lib/pacman/db.lck ]] || die 'Pacman database is locked; stop and inspect.'
    pacman -Dk || die 'Package database consistency check failed; stop and inspect.'
}
personal_report() {
    local file package directory
    directory=$(personal_package_dir)
    for file in official aur; do
        while IFS= read -r package || [[ -n $package ]]; do
            [[ -z $package || $package == \#* ]] && continue
            if ! pacman -Q -- "$package" >/dev/null 2>&1 && ! personal_failure_recorded "$package"; then
                personal_failure "$package" 'not installed'
            fi
        done < "$directory/$file.txt"
    done
    if (( ${#PERSONAL_FAILURES[@]} )); then
        log 'Optional package failures (desktop setup can still complete):'
        for package in "${PERSONAL_FAILURES[@]}"; do log "  $package"; done
        if [[ -n ${1:-} ]]; then printf '%s\n' "${PERSONAL_FAILURES[@]}" > "$1"; fi
        log 'Retry optional packages later with --install-personal-packages after resolving the errors.'
    else
        log 'All requested personal packages are installed.'
    fi
}
personal_aur_install() {
    local package commit status
    while IFS= read -r package || [[ -n $package ]]; do
        [[ -z $package || $package == \#* ]] && continue
        if ! personal_aur_supported "$package" || ! commit=$(read_reviewed_commit "$ROOT/sources/$package.commit"); then
            personal_failure "$package" 'reviewed AUR recipe required'; continue
        fi
        if ! personal_aur_pin_current "$package" "$commit"; then
            personal_failure "$package" 'AUR pin stale or unavailable; review required'; continue
        fi
        if personal_aur_build_install "$package" "$commit"; then
            :
        else
            status=$?
            personal_check_database
            if (( status == 70 )); then die "AUR package transaction failed: $package; stop and inspect."; fi
            personal_failure "$package" 'isolated AUR installation failed'
        fi
    done < "$(personal_package_dir)/aur.txt"
}
# Preserve failure status while recording package-manager diagnostics in the private log.
personal_pacman() {
    if [[ -n $LOG_FILE ]]; then
        sudo -n pacman "$@" 2>&1 | tee -a "$LOG_FILE"
    else
        sudo -n pacman "$@"
    fi
}
# Retry download-only operations, without disabling signature checks.
personal_official_download() {
    local action=$1 attempt
    shift
    for attempt in 1 2 3; do
        if personal_pacman "$action" --downloadonly --needed --noconfirm -- "$@"; then return 0; fi
        if (( attempt < 3 )); then
            log "Download preparation failed (attempt $attempt/3); retrying with the existing pacman cache."
            sleep "$(( attempt * 5 ))"
        fi
    done
    return 1
}
personal_optional_one() {
    local package=$1
    if pacman -Q -- "$package" >/dev/null 2>&1; then return 0; fi
    if [[ $package == proton-vpn-gtk-app ]] && ! pacman -Q -- gnome-keyring >/dev/null 2>&1; then
        personal_failure "$package" 'GNOME Keyring unavailable; avoiding ChiPass fallback'; return 0
    fi
    if ! personal_official_download -S "$package"; then
        personal_check_database
        personal_failure "$package" 'downloads or dependency resolution failed'; return 0
    fi
    if ! personal_pacman -S --needed --noconfirm -- "$package"; then
        personal_check_database
        die "Optional package transaction failed: $package; stop and inspect."
    fi
}
# Resolve optional targets from the manifest and reviewed per-recipe dependencies.
personal_official_targets() {
    local directory
    local -a files
    directory=$(personal_package_dir)
    files=("$directory/official.txt")
    if grep -qvE '^(#|$)' "$directory/aur.txt"; then files+=("$directory/aur-common-deps.txt"); fi
    if grep -Fxq positron-ide-bin "$directory/aur.txt"; then files+=("$directory/aur-positron-deps.txt"); fi
    if grep -Fxq localsend-bin "$directory/aur.txt"; then files+=("$directory/aur-localsend-deps.txt"); fi
    package_targets "${files[@]}"
}
personal_official_install() {
    local mode=${1:-standalone} entries package
    local -a unique=()
    entries=$(personal_official_targets) || die 'Cannot collect optional package targets.'
    if [[ -n $entries ]]; then mapfile -t unique <<< "$entries"; fi
    case "$mode" in
        prepared) ;; # Full combined transaction has already succeeded.
        standalone|update)
            personal_official_download -Syu || die 'Required system upgrade downloads failed; cannot safely continue.'
            personal_pacman -Su --needed --noconfirm || die 'Required system upgrade failed; cannot safely continue.' ;;
        *) die 'Invalid personal package mode.' ;;
    esac
    (( ${#unique[@]} )) || return 0
    if personal_official_download -S "${unique[@]}"; then
        if ! personal_pacman -S --needed --noconfirm -- "${unique[@]}"; then
            personal_check_database
            die 'Optional package transaction failed; stop and inspect pacman output.'
        fi
    else
        personal_check_database
        log 'Optional batch downloads failed; isolating individual packages.'
        for package in "${unique[@]}"; do personal_optional_one "$package"; done
    fi
}
personal_packages_install() {
    validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    personal_reset_failures
    personal_official_install "${1:-standalone}"
    personal_aur_install
}
personal_packages_standalone() (
    local keeper=''
    security_package_policy
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    trap 'kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; sudo -k >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    personal_packages_install
    personal_report "${LOG_FILE}.optional-failures.txt"
    if (( ${#PERSONAL_FAILURES[@]} )); then exit 2; fi
)
