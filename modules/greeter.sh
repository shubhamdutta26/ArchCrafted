#!/usr/bin/env bash
# Reviewed personal greeter recipe. Never hold back security updates or downgrade.
GREETER_BASE_VERSION=1.7.3-1
GREETER_CUSTOM_VERSION=1.7.3-1.2
GREETER_FINGERPRINT_FILE=/var/lib/archcrafted-greeter.fingerprint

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

# Use the installed dependency tree when pacman-contrib is available. Otherwise
# track every installed package (including foreign packages), conservatively.
# A failed or incomplete tree must never be mistaken for an unchanged ABI.
greeter_dependency_inventory() {
    local target tree names='' inventory
    local -a roots=(noctalia-greeter base-devel git "$@") dependencies=()
    if command -v pactree >/dev/null 2>&1; then
        for target in "${roots[@]}"; do
            if ! tree=$(pactree -lu -- "$target") || [[ -z $tree ]]; then
                names=''
                break
            fi
            names+="$tree"$'\n'
        done
        if [[ -n ${names:-} ]]; then
            mapfile -t dependencies < <(printf '%s' "$names" | LC_ALL=C sort -u)
            if inventory=$(pacman -Q -- "${dependencies[@]}") && [[ -n $inventory ]]; then
                printf 'dependency-tree\n'
                printf '%s\n' "$inventory" | LC_ALL=C sort -u | awk '$1 != "noctalia-greeter"'
                return
            fi
        fi
    fi
    inventory=$(pacman -Q) || return 1
    [[ -n $inventory ]] || return 1
    printf 'all-packages\n'
    printf '%s\n' "$inventory" | LC_ALL=C sort -u | awk '$1 != "noctalia-greeter"'
}

# Version alone cannot distinguish two builds of the same custom package.
# Include recipe contents, reviewed versions, and the installed dependency versions.
greeter_build_fingerprint() (
    local recipe inventory digest
    recipe=$(cd -- "$ROOT" && sha256sum -- \
        packages/custom/noctalia-greeter/PKGBUILD \
        packages/custom/noctalia-greeter/noctalia-greeter-square-corners.patch \
        packages/custom/noctalia-greeter/noctalia-greeter-theme-wallpapers.patch \
        packages/custom/noctalia-greeter/noctalia-greeter-session-theme.patch \
        profiles/personal/packages/greeter-build.txt modules/greeter.sh) || return 1
    inventory=$(greeter_dependency_inventory "$@") || return 1
    digest=$(printf '%s\n' 'archcrafted-greeter-fingerprint-v1' \
        "$GREETER_BASE_VERSION" "$GREETER_CUSTOM_VERSION" "$recipe" "$inventory" | sha256sum) || return 1
    printf '%s\n' "${digest%% *}"
)

# Bind the recorded inputs to the actual installed executables, not merely the
# package version; another same-version build must not inherit the skip decision.
greeter_installed_stamp() {
    local inputs=$1 binaries digest
    binaries=$(sha256sum -- /usr/bin/noctalia-greeter \
        /usr/bin/noctalia-greeter-compositor /usr/bin/noctalia-greeter-apply-appearance \
        /usr/bin/arch-desktop-greeter-apply-theme) || return 1
    digest=$(printf '%s\n' "$inputs" "$binaries" | sha256sum) || return 1
    printf '%s\n' "${digest%% *}"
}

greeter_fingerprint_matches() {
    local expected=$1 metadata stored
    [[ $expected =~ ^[a-f0-9]{64}$ ]] || return 1
    sudo -n test -f "$GREETER_FINGERPRINT_FILE" && sudo -n test ! -L "$GREETER_FINGERPRINT_FILE" || return 1
    metadata=$(sudo -n stat -c '%u:%g:%a' -- "$GREETER_FINGERPRINT_FILE") || return 1
    [[ $metadata == 0:0:600 ]] || return 1
    stored=$(sudo -n cat -- "$GREETER_FINGERPRINT_FILE") || return 1
    [[ $stored == "$expected" ]]
}

# Only a completed, verified package build may publish a new root-owned stamp.
# Atomic replacement means an interrupted write cannot authorize a future skip.
greeter_record_fingerprint() (
    local fingerprint=$1 temporary
    [[ $fingerprint =~ ^[a-f0-9]{64}$ ]] || return 1
    if sudo -n test -L "$GREETER_FINGERPRINT_FILE"; then return 1; fi
    temporary=$(sudo -n mktemp -- /var/lib/.archcrafted-greeter.XXXXXXXX) || return 1
    trap 'sudo -n rm -f -- "$temporary"' EXIT
    printf '%s\n' "$fingerprint" | sudo -n tee "$temporary" >/dev/null || return 1
    sudo -n chown root:root -- "$temporary" || return 1
    sudo -n chmod 600 -- "$temporary" || return 1
    sudo -n mv -T -- "$temporary" "$GREETER_FINGERPRINT_FILE" || return 1
)

greeter_package_intact() {
    local output
    output=$(sudo -n env LC_ALL=C pacman -Qkk -- noctalia-greeter 2>&1) || {
        printf '%s\n' "$output" >&2
        return 1
    }
    printf '%s\n' "$output"
    grep -Eq '^noctalia-greeter: [1-9][0-9]* total files, 0 altered files$' <<< "$output"
}

# The outer update journal records the final stage result. This checkpoint
# identifies the last attempted greeter operation; it is not a login test.
greeter_update_checkpoint() {
    if [[ -n ${UPDATE_RUN:-} ]]; then
        printf '%s\n' "$1" > "$UPDATE_RUN/greeter-stage.txt" || die 'Cannot record greeter update checkpoint.'
    fi
}

greeter_install_custom() (
    local mode=$1 repo installed id state recipe artifact candidate item comparison fingerprint='' after='' stamp=''
    if [[ $mode == update ]]; then greeter_update_checkpoint checking; fi
    repo=$(greeter_checked_repository_version) || exit 1
    if ! greeter_version_supported "$repo"; then
        if [[ $mode == update ]]; then
            installed=$(pacman -Q noctalia-greeter) || die 'Greeter package missing after official upgrade. See greeter recovery in docs/MAINTENANCE.md.'
            [[ $installed == "noctalia-greeter $repo" ]] || die "Greeter fallback not confirmed: installed $installed, repository $repo. Inspect the upgrade; do not blindly downgrade or log out."
            greeter_package_intact || die 'Repository-version greeter failed its package file check; inspect before logging out.'
            greeter_update_checkpoint official-fallback
            log "WARNING: Official greeter $repo is outside the reviewed custom recipe; retaining the official upgrade. Installed version and package file check match; login is not yet tested. Custom appearance features may be unavailable. Review and rebase the recipe."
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
    installed=$(pacman -Q noctalia-greeter) || die 'Official greeter must be installed first.'
    comparison=$(vercmp "$GREETER_CUSTOM_VERSION" "${installed#* }") || die 'Cannot compare greeter versions.'
    [[ $comparison == 0 || $comparison == 1 ]] || die 'Refusing greeter downgrade.'
    if [[ $mode == update && ${2:-} != force && $installed == "noctalia-greeter $GREETER_CUSTOM_VERSION" ]]; then
        if fingerprint=$(greeter_build_fingerprint "${build_packages[@]}") &&
            stamp=$(greeter_installed_stamp "$fingerprint") &&
            greeter_fingerprint_matches "$stamp" && greeter_package_intact; then
            greeter_update_checkpoint custom-unchanged
            log "Reviewed personal greeter $GREETER_CUSTOM_VERSION is current; skipping rebuild."
            return 0
        fi
        log 'Greeter build fingerprint missing or changed, or package integrity check failed; rebuilding.'
    fi
    if [[ $mode == update ]]; then greeter_update_checkpoint build-dependencies; fi
    if [[ ${2:-} == prepared ]]; then
        required_package_stage prepared "$ROOT/profiles/personal/packages/greeter-build.txt"
        pacman -Q -- base-devel git >/dev/null || die 'Missing core greeter build tools.'
    elif [[ $mode == update ]]; then
        sudo -n pacman -S --needed --noconfirm -- base-devel git "${build_packages[@]}" || die 'Greeter build dependency transaction failed; inspect the system before retrying.'
    else
        die 'Greeter build requires a completed full package upgrade.'
    fi
    # Record the inputs after any build dependency installation. If either
    # snapshot fails, keep rebuilding on later updates rather than assume safety.
    fingerprint=$(greeter_build_fingerprint "${build_packages[@]}") || fingerprint=''
    if [[ $mode == update ]]; then greeter_update_checkpoint isolated-build; fi
    # Invalidate any earlier success before starting a replacement build.
    sudo -n rm -f -- "$GREETER_FINGERPRINT_FILE" || die 'Cannot invalidate previous greeter build fingerprint.'
    id="adgreeter-$(cut -c1-18 /proc/sys/kernel/random/uuid)"
    state="/var/lib/$id"
    recipe="$state-recipe"
    if ! sudo -n test ! -e "$state" || ! sudo -n test ! -L "$state"; then
        die 'Unsafe greeter build state.'
    fi
    if ! sudo -n test ! -e "$recipe" || ! sudo -n test ! -L "$recipe"; then
        die 'Unsafe greeter recipe state.'
    fi
    sudo -n useradd --system --user-group --no-create-home --home-dir "$state" --shell /usr/bin/nologin "$id" || die 'Cannot create isolated greeter build account.'
    trap 'sudo -n systemctl stop "$id.service" >/dev/null 2>&1 || true; sudo -n rm -rf -- "$state" "$recipe"; sudo -n userdel "$id"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    sudo -n install -d -o root -g root -m 755 -- "$recipe" || die 'Cannot stage greeter build recipe.'
    for item in PKGBUILD noctalia-greeter-square-corners.patch noctalia-greeter-theme-wallpapers.patch noctalia-greeter-session-theme.patch; do
        sudo -n install -o root -g root -m 644 -- "$ROOT/packages/custom/noctalia-greeter/$item" "$recipe/$item" || die 'Cannot stage greeter build recipe file.'
    done
    # Isolated greeter build: no build access to the caller's home or sudo.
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
        ' _ "$recipe" </dev/null || die 'Isolated greeter build failed before custom package replacement; existing greeter may not work with updated libraries. See greeter recovery.'
    artifact="$state/out/noctalia-greeter-$GREETER_CUSTOM_VERSION-x86_64.pkg.tar.zst"
    if ! sudo -n test -f "$artifact" || ! sudo -n test ! -L "$artifact"; then
        die 'Missing or unsafe greeter package.'
    fi
    candidate=$(sudo -n pacman -Qp -- "$artifact") || die 'Cannot read built greeter package.'
    [[ $candidate == "noctalia-greeter $GREETER_CUSTOM_VERSION" ]] || die 'Unexpected greeter package name/version.'
    # A changed fingerprint may require reinstalling the same version for ABI compatibility.
    if [[ $mode == update ]]; then greeter_update_checkpoint package-install; fi
    sudo -n pacman -U --noconfirm -- "$artifact" || die 'Greeter package transaction failed; inspect the database and do not assume rollback.'
    if [[ $mode == update ]]; then greeter_update_checkpoint package-verify; fi
    [[ $(pacman -Q noctalia-greeter) == "$candidate" ]] || die 'Custom greeter installation failed.'
    greeter_package_intact || die 'Custom greeter package integrity check failed.'
    after=$(greeter_build_fingerprint "${build_packages[@]}") || after=''
    if [[ -n $fingerprint && $fingerprint == "$after" ]] &&
        stamp=$(greeter_installed_stamp "$after") && greeter_record_fingerprint "$stamp"; then
        log 'Recorded verified greeter build fingerprint.'
    else
        log 'WARNING: Greeter build fingerprint unavailable or changed during build; a later update will recheck/rebuild.'
    fi
    if [[ $mode == update ]]; then greeter_update_checkpoint custom-rebuilt; fi
    log "Installed reviewed personal greeter $GREETER_CUSTOM_VERSION."
)
