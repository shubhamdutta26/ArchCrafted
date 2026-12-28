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
    # Accept only ordinary integer Arch pkgrel bumps for the reviewed tag.
    # Reject upstream changes, epochs and fractional releases (which could
    # collide with our custom pkgrel or require a different release scheme).
    [[ ${1%-*} == "${GREETER_BASE_VERSION%-*}" && ${1##*-} =~ ^[1-9][0-9]*$ ]]
}

greeter_custom_version() {
    greeter_version_supported "$1" || return 1
    printf '%s.%s\n' "$1" "${GREETER_CUSTOM_VERSION##*.}"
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

# Track headers and generated code by version, including tomlplusplus from
# depends. Check dynamic linkage separately against the installed binaries.
GREETER_COMPILED_INPUTS=(nlohmann-json stb tomlplusplus wayland-protocols)

greeter_dependency_inventory() {
    local tree inventory package
    local -a dependencies
    tree=$(LC_ALL=C pactree -lu -- noctalia-greeter) || return 1
    grep -Fxq noctalia-greeter <<< "$tree" || return 1
    grep -Fxq glibc <<< "$tree" || return 1
    mapfile -t dependencies <<< "$tree"
    # Keep the installed-tree guard without recording transitive versions.
    LC_ALL=C pacman -Q -- "${dependencies[@]}" >/dev/null || return 1
    inventory=$(LC_ALL=C pacman -Q -- "${GREETER_COMPILED_INPUTS[@]}") || return 1
    for package in "${GREETER_COMPILED_INPUTS[@]}"; do
        grep -Eq "^$package [^[:space:]]+$" <<< "$inventory" || return 1
    done
    printf '%s\n' "$inventory" | LC_ALL=C sort -u | awk '{print "package " $0}'
}

# Only inspect verified installed ELF programs, never a downloaded artifact.
# Run as the updating user without session library overrides.
greeter_relocations() {
    /usr/bin/env -i PATH=/usr/bin LC_ALL=C /usr/bin/ldd -r "$1"
}

greeter_runtime_compatible() {
    local binary report
    for binary in /usr/bin/noctalia-greeter /usr/bin/noctalia-greeter-compositor \
        /usr/bin/noctalia-greeter-apply-appearance; do
        # ldd can return success even for missing libraries or symbols.
        if ! report=$(greeter_relocations "$binary" 2>&1) ||
            [[ $report != *' => /'* ]] ||
            grep -Eiq 'not found|undefined symbol|symbol lookup error|relocation error|cannot open|wrong ELF|no version information|different size' <<< "$report"; then
            log "Greeter runtime linkage check failed for $binary."
            log_detail "$report"
            return 1
        fi
    done
}

# The fingerprint describes the actual build inputs, not the updater source
# or tool manifest. Bump the schema if build semantics change outside PKGBUILD.
# Retain a canonical snapshot so the next update can explain what changed.
greeter_build_inputs() (
    local recipe inventory base=${1:-$GREETER_BASE_VERSION} custom=${2:-$GREETER_CUSTOM_VERSION}
    recipe=$(cd -- "$ROOT" && sha256sum -- \
        packages/custom/noctalia-greeter/PKGBUILD \
        packages/custom/noctalia-greeter/noctalia-greeter-square-corners.patch \
        packages/custom/noctalia-greeter/noctalia-greeter-theme-wallpapers.patch \
        packages/custom/noctalia-greeter/noctalia-greeter-session-theme.patch) || return 1
    inventory=$(greeter_dependency_inventory) || return 1
    [[ -n $inventory ]] || return 1
    printf '%s\n' 'archcrafted-greeter-fingerprint-v3' \
        "reviewed $base $custom" "$recipe" "$inventory"
)

greeter_input_digest() (
    local digest
    digest=$(printf '%s\n' "$1" | sha256sum) || return 1
    printf '%s\n' "${digest%% *}"
)

# Read-only diagnostic; no build-tool arguments are required.
greeter_build_fingerprint() (
    local inputs
    inputs=$(greeter_build_inputs "$@") || return 1
    greeter_input_digest "$inputs"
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

# Keep the original digest binding the inputs to the installed executables.
# Add the input snapshot in the same atomic, root-owned record for diagnostics.
greeter_installed_record() (
    local inputs=$1 digest stamp
    digest=$(greeter_input_digest "$inputs") || return 1
    stamp=$(greeter_installed_stamp "$digest") || return 1
    printf '%s\n%s\n' "$stamp" "$inputs"
)

greeter_record_valid() {
    local digest=${1%%$'\n'*} inputs=${1#*$'\n'}
    [[ $digest =~ ^[a-f0-9]{64}$ &&
        $inputs == archcrafted-greeter-fingerprint-v3$'\n'* ]]
}

greeter_fingerprint_matches() {
    local expected=$1 metadata stored previous_inputs current_inputs
    if ! greeter_record_valid "$expected"; then
        log 'Greeter expected fingerprint is invalid; rebuilding.'
        return 1
    fi
    if ! sudo -n test -f "$GREETER_FINGERPRINT_FILE" || sudo -n test -L "$GREETER_FINGERPRINT_FILE"; then
        log 'Greeter verified fingerprint is missing or unsafe; rebuilding.'
        return 1
    fi
    if ! metadata=$(sudo -n stat -c '%u:%g:%a' -- "$GREETER_FINGERPRINT_FILE"); then
        log 'Greeter fingerprint metadata is unreadable; rebuilding.'
        return 1
    fi
    if [[ $metadata != 0:0:600 ]]; then
        log 'Greeter fingerprint ownership or permissions are invalid; rebuilding.'
        return 1
    fi
    if ! stored=$(sudo -n cat -- "$GREETER_FINGERPRINT_FILE"); then
        log 'Greeter verified fingerprint is unreadable; rebuilding.'
        return 1
    fi
    if ! greeter_record_valid "$stored"; then
        log 'Greeter fingerprint uses a legacy or invalid format; rebuilding.'
        return 1
    fi
    if [[ $stored == "$expected" ]]; then return 0; fi

    previous_inputs=${stored#*$'\n'}
    current_inputs=${expected#*$'\n'}
    if [[ $previous_inputs != "$current_inputs" ]]; then
        log 'Greeter recipe or tracked dependency versions changed; rebuilding. Changes:'
        # The root-owned record is explanatory as well as an exact-match guard.
        # diff returns 1 for differences, which is expected here.
        run_logged diff -u --label 'previous verified inputs' --label 'current inputs' \
            <(printf '%s\n' "$previous_inputs") <(printf '%s\n' "$current_inputs") || true
    else
        log 'Greeter installed executable fingerprint changed; rebuilding.'
    fi
    return 1
}

# Only a completed, verified package build may publish a new root-owned stamp.
# Atomic replacement means an interrupted write cannot authorize a future skip.
greeter_record_fingerprint() (
    local record=$1 temporary
    greeter_record_valid "$record" || return 1
    if sudo -n test -L "$GREETER_FINGERPRINT_FILE"; then return 1; fi
    temporary=$(sudo -n mktemp -- /var/lib/.archcrafted-greeter.XXXXXXXX) || return 1
    trap 'sudo -n rm -f -- "$temporary"' EXIT
    printf '%s\n' "$record" | sudo -n tee "$temporary" >/dev/null || return 1
    sudo -n chown root:root -- "$temporary" || return 1
    sudo -n chmod 600 -- "$temporary" || return 1
    sudo -n mv -T -- "$temporary" "$GREETER_FINGERPRINT_FILE" || return 1
)

greeter_package_intact() {
    local output intact='^noctalia-greeter: [1-9][0-9]* total files, 0 altered files$'
    output=$(sudo -n env LC_ALL=C pacman -Qkk -- noctalia-greeter 2>&1) || {
        log "$output" >&2
        return 1
    }
    if [[ $output =~ $intact ]]; then log_detail "$output"; else log "$output"; fi
    grep -Eq "$intact" <<< "$output"
}

# Only failures before a custom package write are recoverable on an update.
# Keep a distinct status so version, safety and package-write errors stay fatal.
greeter_build_failed() {
    local mode=$1
    shift
    if [[ $mode == update ]]; then
        log "WARNING: $*"
        exit 10
    fi
    die "$*"
}

greeter_install_custom() (
    local mode=$1 repo custom installed id state recipe artifact candidate item comparison status inputs='' after='' record=''
    repo=$(greeter_checked_repository_version) || exit 1
    [[ -z ${3:-} || $repo == "$3" ]] || die 'Official greeter version changed; stop and inspect.'
    if ! custom=$(greeter_custom_version "$repo"); then
        if [[ $mode == update ]]; then
            log "WARNING: Official greeter $repo is outside the reviewed custom recipe; retaining the official upgrade. Custom appearance features may be unavailable. Review and rebase the recipe."
            return 0
        fi
        die "Official greeter $repo is outside the reviewed upstream version ${GREETER_BASE_VERSION%-*}. Update the custom recipe before installing the personal profile."
    fi
    # The full upgrade has already completed in the combined/update workflow.
    # Never refresh databases again while compiling against those libraries.
    local entries
    local -a build_packages
    entries=$(package_targets "$ROOT/profiles/personal/packages/greeter-build.txt") || die 'Cannot collect greeter build tools.'
    [[ -n $entries ]] || die 'Missing greeter build tools.'
    mapfile -t build_packages <<< "$entries"
    installed=$(pacman -Q noctalia-greeter) || die 'Official greeter must be installed first.'
    comparison=$(vercmp "$custom" "${installed#* }") || die 'Cannot compare greeter versions.'
    [[ $comparison == 0 || $comparison == 1 ]] || die 'Refusing greeter downgrade.'
    if [[ $mode == update && ${2:-} != force && $installed == "noctalia-greeter $custom" ]]; then
        if ! inputs=$(greeter_build_inputs "$repo" "$custom"); then
            log 'Greeter recipe or tracked dependency inventory unavailable; rebuilding.'
        elif ! record=$(greeter_installed_record "$inputs"); then
            log 'Greeter installed executable fingerprint unavailable; rebuilding.'
        elif ! greeter_package_intact; then
            log 'Greeter package integrity check failed; rebuilding.'
        elif ! greeter_fingerprint_matches "$record"; then
            : # The fingerprint check logged the rebuild reason.
        elif ! greeter_runtime_compatible; then
            log 'Greeter runtime linkage could not be verified; rebuilding.'
        else
            log_detail "Reviewed personal greeter $custom is current; skipping rebuild."
            if [[ ${update_display:-false} == true ]]; then
                log "Login screen verified. ArchCrafted uses a custom version ($custom), so Pacman may report it as newer than $repo."
            fi
            return 0
        fi
    elif [[ $mode == update ]]; then
        if [[ ${2:-} == force ]]; then
            log 'Greeter rebuild explicitly requested; rebuilding.'
        else
            log "Installed greeter does not match reviewed custom version $custom; rebuilding."
        fi
    fi
    if [[ ${2:-} == prepared ]]; then
        required_package_stage prepared "$ROOT/profiles/personal/packages/greeter-build.txt" ||
            die 'Greeter build dependencies missing.'
        pacman -Q -- base-devel git >/dev/null || die 'Missing core greeter build tools.'
    elif [[ $mode == update ]]; then
        if ! personal_official_download -S base-devel git "${build_packages[@]}"; then
            greeter_build_failed "$mode" 'Greeter build dependency downloads or resolution failed.'
        fi
        package_pacman -S --needed --noconfirm -- base-devel git "${build_packages[@]}" ||
            die 'Greeter build dependency transaction failed; stop and inspect.'
    else
        die 'Greeter build requires a completed full package upgrade.'
    fi
    # Record the inputs after any build dependency installation. If either
    # snapshot fails, keep rebuilding on later updates rather than assume safety.
    inputs=$(greeter_build_inputs "$repo" "$custom") || inputs=''
    # Invalidate any earlier success before starting a replacement build.
    sudo -n rm -f -- "$GREETER_FINGERPRINT_FILE" || die 'Cannot invalidate previous greeter build fingerprint.'
    id=$(cut -c1-18 /proc/sys/kernel/random/uuid) || die 'Cannot generate greeter build account ID.'
    [[ $id =~ ^[0-9a-f-]{18}$ ]] || die 'Invalid greeter build account ID.'
    id="adgreeter-$id"
    state="/var/lib/$id"
    recipe="$state-recipe"
    if ! sudo -n test ! -e "$state" || ! sudo -n test ! -L "$state"; then
        die 'Unsafe greeter build state.'
    fi
    if ! sudo -n test ! -e "$recipe" || ! sudo -n test ! -L "$recipe"; then
        die 'Unsafe greeter recipe state.'
    fi
    sudo -n useradd --system --user-group --no-create-home --home-dir "$state" --shell /usr/bin/nologin "$id" ||
        die 'Cannot create isolated greeter build account.'
    trap 'sudo -n systemctl stop "$id.service" >/dev/null 2>&1 || true; sudo -n rm -rf -- "$state" "$recipe" || die "Cannot clean greeter build state."; sudo -n userdel "$id" || die "Cannot remove greeter build account."' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    sudo -n install -d -o root -g root -m 755 -- "$recipe" ||
        die 'Cannot create isolated greeter recipe directory.'
    for item in PKGBUILD noctalia-greeter-square-corners.patch noctalia-greeter-theme-wallpapers.patch noctalia-greeter-session-theme.patch; do
        sudo -n install -o root -g root -m 644 -- "$ROOT/packages/custom/noctalia-greeter/$item" "$recipe/$item" ||
            die 'Cannot stage reviewed greeter recipe.'
    done
    # Isolated greeter build: no build access to the caller's home or sudo.
    # shellcheck disable=SC2016
    run_logged sudo -n systemd-run --unit="$id" --wait --pipe --collect --expand-environment=no \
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
            # Derive only pkgrel in the private copy of the reviewed recipe;
            # no executable input is taken from repository version metadata.
            [[ $2 =~ ^[1-9][0-9]*[.][0-9]+$ ]]
            [[ $(grep -c "^pkgrel=" PKGBUILD) == 1 ]]
            grep -Fxq "pkgrel=$3" PKGBUILD
            sed -i "s/^pkgrel=.*/pkgrel=$2/" PKGBUILD
            grep -Fxq "pkgrel=$2" PKGBUILD
            curl --fail --silent --show-error --location --proto "=https" --proto-redir "=https" --max-time 90 --max-filesize 1048576 https://github.com/ly-sec.gpg -o "$STATE_DIRECTORY/signer.gpg"
            gpg --batch --import "$STATE_DIRECTORY/signer.gpg"
            gpg --batch --list-keys 5ED4FA03AA76CA17D2D50CEC19AE90196D0BA986 >/dev/null
            # makepkg checks the full fingerprint against validpgpkeys and all source hashes.
            makepkg --verifysource --noconfirm
            makepkg --cleanbuild --noconfirm
        ' _ "$recipe" "${custom##*-}" "${GREETER_CUSTOM_VERSION##*-}" </dev/null || {
            status=$?
            # An explicit interruption is not permission to start a new transaction.
            if [[ $status == 130 || $status == 143 ]]; then exit "$status"; fi
            greeter_build_failed "$mode" "Isolated custom greeter build failed (status $status)."
        }
    artifact="$state/out/noctalia-greeter-$custom-x86_64.pkg.tar.zst"
    if ! sudo -n test -f "$artifact" || ! sudo -n test ! -L "$artifact"; then
        greeter_build_failed "$mode" 'Missing or unsafe greeter package.'
    fi
    candidate=$(sudo -n pacman -Qp -- "$artifact") || greeter_build_failed "$mode" 'Cannot read built greeter package.'
    [[ $candidate == "noctalia-greeter $custom" ]] || greeter_build_failed "$mode" 'Unexpected greeter package name/version.'
    # Do not install an artifact for stale sync metadata if a competing update
    # changed the selected official release during the isolated build.
    [[ $(greeter_checked_repository_version) == "$repo" ]] || die 'Official greeter version changed; stop and inspect.'
    # A changed fingerprint may require reinstalling the same version for ABI compatibility.
    package_pacman -U --noconfirm -- "$artifact" ||
        die 'Custom greeter package transaction failed; stop and inspect.'
    [[ $(pacman -Q noctalia-greeter) == "$candidate" ]] || die 'Custom greeter installation failed.'
    greeter_package_intact || die 'Custom greeter package integrity check failed.'
    greeter_runtime_compatible || die 'Installed greeter linkage could not be verified. Inspect the log before logging out.'
    after=$(greeter_build_inputs "$repo" "$custom") || after=''
    if [[ -z $inputs || -z $after ]]; then
        log 'WARNING: Greeter input inventory unavailable; verified fingerprint not recorded.'
    elif [[ $inputs != "$after" ]]; then
        log 'WARNING: Greeter tracked inputs changed during build; verified fingerprint not recorded.'
        run_logged diff -u --label 'before build' --label 'after build' \
            <(printf '%s\n' "$inputs") <(printf '%s\n' "$after") || true
    elif ! record=$(greeter_installed_record "$after"); then
        log 'WARNING: Greeter executable fingerprint unavailable; verified fingerprint not recorded.'
    elif ! greeter_record_fingerprint "$record"; then
        log 'WARNING: Could not safely save greeter fingerprint; a later update will rebuild.'
    else
        log 'Recorded verified greeter build fingerprint.'
    fi
    log "Installed reviewed personal greeter $custom."
)

# The required full upgrade has already succeeded. Restore only the signed
# official version from the existing sync databases; never refresh them here.
greeter_restore_official() {
    local repo custom installed
    personal_check_database
    repo=$(greeter_checked_repository_version) || die 'Cannot determine fallback greeter version.'
    [[ -z ${1:-} || $repo == "$1" ]] || die 'Official greeter version changed; stop and inspect.'
    custom=$(greeter_custom_version "$repo") || die 'Official greeter version changed; stop and inspect.'
    installed=$(pacman -Q noctalia-greeter) || die 'Cannot determine installed greeter version.'
    # The one allowed downgrade is the reviewed custom pkgrel to its official
    # base. Do not replace an unrelated or newer installed greeter.
    [[ $installed == "noctalia-greeter $custom" ||
       $installed == "noctalia-greeter $repo" ]] || die 'Unexpected installed greeter version; refusing fallback.'
    sudo -n rm -f -- "$GREETER_FINGERPRINT_FILE" || die 'Cannot invalidate previous greeter build fingerprint.'
    log "WARNING: Reinstalling signed official noctalia-greeter $repo after failed custom build."
    # No --needed: reinstall even if the official package is already present.
    package_pacman -S --noconfirm -- noctalia-greeter ||
        die 'Official greeter fallback transaction failed; stop and inspect. Do not reboot until greeter recovery is complete.'
    personal_check_database
    [[ $(pacman -Q noctalia-greeter) == "noctalia-greeter $repo" ]] ||
        die 'Official greeter fallback version verification failed; stop and inspect.'
    greeter_package_intact || die 'Official greeter fallback integrity check failed; stop and inspect.'
    log "WARNING: Official greeter $repo restored. Custom appearance features may be unavailable; continuing updates. A later update will retry the reviewed custom build."
}

greeter_update() {
    local status repo
    repo=$(greeter_checked_repository_version) || return 1
    # Testing a shell function in a conditional disables implicit errexit even
    # inside its subshell; greeter_install_custom explicitly guards each write.
    if greeter_install_custom update "${1:-}" "$repo"; then
        return 0
    else
        status=$?
    fi
    if [[ $status != 10 ]]; then return "$status"; fi
    greeter_restore_official "$repo"
}
