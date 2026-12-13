#!/usr/bin/env bash
# Personal packages: trusted official repositories and explicitly reviewed AUR recipes.
personal_package_dir() { printf '%s\n' "$ROOT/profiles/personal/packages"; }
personal_aur_supported() {
    case "$1" in quarto-cli-bin|rstudio-desktop-bin|positron-ide-bin|localsend-bin) return 0 ;; *) return 1 ;; esac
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
    sudo -n pacman -U --needed --noconfirm -- "$artifact" || die "Package installation failed: $package"
    pacman -Q -- "$package" || die "Installed package missing: $package"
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
    local package commit
    while IFS= read -r package || [[ -n $package ]]; do
        [[ -z $package || $package == \#* ]] && continue
        if ! personal_aur_supported "$package" || ! commit=$(read_reviewed_commit "$ROOT/sources/$package.commit"); then
            personal_failure "$package" 'reviewed AUR recipe required'; continue
        fi
        if ! personal_aur_pin_current "$package" "$commit"; then
            personal_failure "$package" 'AUR pin stale or unavailable; review required'; continue
        fi
        if ! personal_aur_build_install "$package" "$commit"; then
            personal_failure "$package" 'isolated AUR installation failed'
            personal_check_database
        fi
    done < "$(personal_package_dir)/aur.txt"
}
# Retry download-only operations, without disabling signature checks.
personal_official_download() {
    local action=$1 attempt
    shift
    for attempt in 1 2 3; do
        if sudo -n pacman "$action" --downloadonly --needed --noconfirm -- "$@"; then return 0; fi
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
    if ! sudo -n pacman -S --needed --noconfirm -- "$package"; then
        personal_failure "$package" 'package transaction failed'
        personal_check_database
    fi
}
personal_official_install() {
    local directory package
    local -a packages=()
    directory=$(personal_package_dir)
    while IFS= read -r package || [[ -n $package ]]; do
        [[ -z $package || $package == \#* ]] && continue
        packages+=("$package")
    done < "$directory/official.txt"
    # Build tooling and declared AUR runtime dependencies, all from official repositories.
    if grep -qvE '^(#|$)' "$directory/aur.txt"; then
        packages+=(base-devel git bash sqlite libxkbcommon r)
    fi
    # Positron's reviewed PKGBUILD declares these runtime dependencies.
    # Install them before the isolated build; do not grant makepkg sudo access.
    if grep -Fxq positron-ide-bin "$directory/aur.txt"; then
        packages+=(alsa-lib at-spi2-core cairo dbus expat glib2 gtk3 libcups libsecret
            libx11 libxcb libxcomposite libxdamage libxext libxfixes libxkbcommon
            libxkbfile libxrandr mesa nspr nss pango systemd-libs xdg-utils)
    fi
    # LocalSend runtime dependencies from the reviewed binary recipe.
    if grep -Fxq localsend-bin "$directory/aur.txt"; then
        packages+=(fuse2 xdg-user-dirs libayatana-appindicator libayatana-indicator)
    fi
    if (( ${#packages[@]} )) || [[ ${1:-} == update ]]; then
        # Deduplicate overlapping official/dependency entries.
        local -A seen=()
        local -a unique=()
        for package in "${packages[@]}"; do
            if [[ ! ${seen[$package]+present} ]]; then unique+=("$package"); seen[$package]=1; fi
        done
        # Complete a full upgrade first; optional transactions use the same databases.
        personal_official_download -Syu || die 'Required system upgrade downloads failed; cannot safely continue.'
        sudo -n pacman -Su --needed --noconfirm || die 'Required system upgrade failed; cannot safely continue.'
        (( ${#unique[@]} )) || return 0
        if personal_official_download -S "${unique[@]}"; then
            if ! sudo -n pacman -S --needed --noconfirm -- "${unique[@]}"; then
                personal_failure 'official package batch' 'transaction failed; inspect pacman output'
                personal_check_database
                # Do not replay the batch; isolate missing packages after checking consistency.
                for package in "${unique[@]}"; do personal_optional_one "$package"; done
            fi
        else
            personal_check_database
            log 'Optional batch downloads failed; isolating individual packages.'
            for package in "${unique[@]}"; do personal_optional_one "$package"; done
        fi
    fi
}
personal_packages_install() {
    validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    personal_reset_failures
    personal_official_install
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
)
