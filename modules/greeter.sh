#!/usr/bin/env bash
# Reviewed personal greeter recipe. Never hold back security updates or downgrade.
GREETER_BASE_VERSION=1.7.3-1
GREETER_CUSTOM_VERSION=1.7.3-1.2

greeter_repository_version() {
    LC_ALL=C pacman -Si -- noctalia-greeter | awk '$1 == "Version" && $2 == ":" {print $3}'
}

# Both fresh installs and updates require a single, successful repository result.
greeter_checked_repository_version() {
    local repo
    repo=$(greeter_repository_version) || die 'Cannot determine official greeter version.'
    [[ -n $repo && $repo != *$'\n'* ]] || die 'Invalid official greeter version.'
    printf '%s\n' "$repo"
}

greeter_version_supported() {
    [[ $1 == "$GREETER_BASE_VERSION" ]]
}

# Build tools are optional for a fresh personal install. Only a failed
# download/resolution can fall back; a failed package write remains fatal.
greeter_prepare_build_dependencies() {
    local entries
    local -a packages
    entries=$(package_targets "$ROOT/profiles/personal/packages/greeter-build.txt") || die 'Cannot collect greeter build tools.'
    [[ -n $entries ]] || die 'Missing greeter build tools.'
    mapfile -t packages <<< "$entries"
    if ! personal_official_download -S "${packages[@]}"; then
        personal_check_database
        return 1
    fi
    personal_pacman -S --needed --noconfirm -- "${packages[@]}" || die 'Greeter build dependency transaction failed; stop and inspect.'
    required_package_stage prepared "$ROOT/profiles/personal/packages/greeter-build.txt"
}

greeter_install_custom() (
    local mode=$1 repo installed id state recipe artifact candidate item comparison
    repo=$(greeter_checked_repository_version) || exit 1
    if ! greeter_version_supported "$repo"; then
        if [[ $mode == update ]]; then
            log "WARNING: Official greeter $repo is outside the reviewed custom recipe; retaining the official upgrade. Custom appearance features may be unavailable. Review and rebase the recipe."
            return 0
        fi
        die "Official greeter $repo differs from reviewed $GREETER_BASE_VERSION. Update the custom recipe before installing the personal profile."
    fi
    # The full upgrade has already completed in the combined/update workflow.
    # Never refresh databases again while compiling against those libraries.
    local entries
    local -a build_packages
    entries=$(package_targets "$ROOT/profiles/personal/packages/greeter-build.txt") || die 'Cannot collect greeter build tools.'
    [[ -n $entries ]] || die 'Missing greeter build tools.'
    mapfile -t build_packages <<< "$entries"
    if [[ ${2:-} == prepared ]]; then
        required_package_stage prepared "$ROOT/profiles/personal/packages/greeter-build.txt"
        pacman -Q -- base-devel git >/dev/null || die 'Missing core greeter build tools.'
    elif [[ $mode == update ]]; then
        sudo -n pacman -S --needed --noconfirm -- base-devel git "${build_packages[@]}"
    else
        die 'Greeter build requires a completed full package upgrade.'
    fi
    installed=$(pacman -Q noctalia-greeter) || die 'Official greeter must be installed first.'
    comparison=$(vercmp "$GREETER_CUSTOM_VERSION" "${installed#* }") || die 'Cannot compare greeter versions.'
    [[ $comparison == 0 || $comparison == 1 ]] || die 'Refusing greeter downgrade.'
    id="adgreeter-$(cut -c1-18 /proc/sys/kernel/random/uuid)"
    state="/var/lib/$id"
    recipe="$state-recipe"
    if ! sudo -n test ! -e "$state" || ! sudo -n test ! -L "$state"; then
        die 'Unsafe greeter build state.'
    fi
    if ! sudo -n test ! -e "$recipe" || ! sudo -n test ! -L "$recipe"; then
        die 'Unsafe greeter recipe state.'
    fi
    sudo -n useradd --system --user-group --no-create-home --home-dir "$state" --shell /usr/bin/nologin "$id"
    trap 'sudo -n systemctl stop "$id.service" >/dev/null 2>&1 || true; sudo -n rm -rf -- "$state" "$recipe"; sudo -n userdel "$id"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    sudo -n install -d -o root -g root -m 755 -- "$recipe"
    for item in PKGBUILD noctalia-greeter-square-corners.patch noctalia-greeter-theme-wallpapers.patch noctalia-greeter-session-theme.patch; do
        sudo -n install -o root -g root -m 644 -- "$ROOT/packages/custom/noctalia-greeter/$item" "$recipe/$item"
    done
    # Same isolation as the reviewed Brave build. No build access to the caller's home or sudo.
    # shellcheck disable=SC2016
    sudo -n systemd-run --unit="$id" --wait --pipe --collect --expand-environment=no \
        --property="User=$id" --property="Group=$id" --property="StateDirectory=$id" \
        --property=StateDirectoryMode=0700 --property=ProtectHome=yes \
        --property=ProtectSystem=strict --property=NoNewPrivileges=yes \
        --property=PrivateTmp=yes --property=PrivateDevices=yes \
        --property=ProtectKernelTunables=yes --property=ProtectKernelModules=yes \
        --property=ProtectControlGroups=yes --property=RuntimeMaxSec=1800 \
        /usr/bin/bash -Eeuc '
            export HOME="$STATE_DIRECTORY" PKGDEST="$STATE_DIRECTORY/out" GNUPGHOME="$STATE_DIRECTORY/gnupg"
            export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
            mkdir -m 700 "$GNUPGHOME" "$PKGDEST" "$STATE_DIRECTORY/recipe"
            cd "$STATE_DIRECTORY/recipe"
            cp -- "$1/PKGBUILD" "$1/"*.patch .
            curl --fail --silent --show-error --location --proto "=https" --proto-redir "=https" --max-time 90 --max-filesize 1048576 https://github.com/ly-sec.gpg -o "$STATE_DIRECTORY/signer.gpg"
            gpg --batch --import "$STATE_DIRECTORY/signer.gpg"
            gpg --batch --list-keys 5ED4FA03AA76CA17D2D50CEC19AE90196D0BA986 >/dev/null
            # makepkg checks the full fingerprint against validpgpkeys and all source hashes.
            makepkg --verifysource --noconfirm
            makepkg --cleanbuild --noconfirm
        ' _ "$recipe" </dev/null
    artifact="$state/out/noctalia-greeter-$GREETER_CUSTOM_VERSION-x86_64.pkg.tar.zst"
    if ! sudo -n test -f "$artifact" || ! sudo -n test ! -L "$artifact"; then
        die 'Missing or unsafe greeter package.'
    fi
    candidate=$(sudo -n pacman -Qp -- "$artifact") || die 'Cannot read built greeter package.'
    [[ $candidate == "noctalia-greeter $GREETER_CUSTOM_VERSION" ]] || die 'Unexpected greeter package name/version.'
    # Reinstall even if the version matches, so a full update can refresh ABI dependencies.
    sudo -n pacman -U --noconfirm -- "$artifact"
    [[ $(pacman -Q noctalia-greeter) == "$candidate" ]] || die 'Custom greeter installation failed.'
    sudo -n pacman -Qkk noctalia-greeter
    log "Installed reviewed personal greeter $GREETER_CUSTOM_VERSION."
)
