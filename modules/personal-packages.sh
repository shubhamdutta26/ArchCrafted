#!/usr/bin/env bash
# Personal packages: trusted official repositories and explicitly reviewed AUR recipes.
personal_package_dir() { printf '%s\n' "$ROOT/profiles/personal/packages"; }
personal_aur_supported() {
    case "$1" in quarto-cli-bin|rstudio-desktop-bin|positron-ide-bin) return 0 ;; *) return 1 ;; esac
}
personal_aur_pin_current() {
    local package=$1 commit=$2 remote
    personal_aur_supported "$package" || return 1
    [[ $commit =~ ^[0-9a-f]{40}$ ]] || return 1
    remote=$(timeout 90 git ls-remote --exit-code "https://aur.archlinux.org/$package.git" refs/heads/master) || return 1
    [[ $remote == "$commit"$'\trefs/heads/master' ]]
}
personal_aur_guard() {
    local package commit
    while IFS= read -r package || [[ -n $package ]]; do
        [[ -z $package || $package == \#* ]] && continue
        personal_aur_supported "$package" || die "Unsupported personal AUR recipe: $package"
        commit=$(read_reviewed_commit "$ROOT/sources/$package.commit") || die "Reviewed AUR pin required: $package"
        personal_aur_pin_current "$package" "$commit" || die "Personal AUR pin stale or unavailable: $package; review required."
    done < "$(personal_package_dir)/aur.txt"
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
verify_personal_packages() {
    local directory package file
    directory=$(personal_package_dir)
    for file in official aur; do
        while IFS= read -r package || [[ -n $package ]]; do
            [[ -z $package || $package == \#* ]] && continue
            pacman -Q -- "$package" >/dev/null || die "Personal $file package missing: $package"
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
personal_aur_install() {
    local package commit
    while IFS= read -r package || [[ -n $package ]]; do
        [[ -z $package || $package == \#* ]] && continue
        personal_aur_supported "$package" || die "Unsupported personal AUR recipe: $package"
        commit=$(read_reviewed_commit "$ROOT/sources/$package.commit") || die "Reviewed AUR pin required: $package"
        personal_aur_build_install "$package" "$commit" || die "Personal AUR installation failed: $package"
    done < "$(personal_package_dir)/aur.txt"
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
    if (( ${#packages[@]} )) || [[ ${1:-} == update ]]; then
        # Deduplicate overlapping official/dependency entries.
        local -A seen=()
        local -a unique=()
        for package in "${packages[@]}"; do
            if [[ ! ${seen[$package]+present} ]]; then unique+=("$package"); seen[$package]=1; fi
        done
        sudo -n pacman -Syu --needed --noconfirm -- "${unique[@]}" || die 'Personal official package transaction failed.'
    fi
}
personal_packages_install() {
    validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    personal_aur_guard
    personal_official_install
    personal_aur_install
    verify_personal_packages
    log 'Personal official and reviewed AUR packages installed.'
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
)
