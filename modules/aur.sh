#!/usr/bin/env bash
# Current AUR recipes are a deliberate trust choice. Never run makepkg or Yay as root.
aur_app_supported() {
    case "$1" in brave-bin|quarto-cli-bin|rstudio-desktop-bin|positron-ide-bin|localsend-bin|r-air-bin) return 0 ;; *) return 1 ;; esac
}
aur_helper_package() {
    if pacman -Q -- yay-bin >/dev/null 2>&1; then printf '%s\n' yay-bin
    elif pacman -Q -- yay >/dev/null 2>&1; then printf '%s\n' yay
    else return 1; fi
}
aur_helper_usable() { command -v yay >/dev/null && yay --version >/dev/null 2>&1; }
aur_require_terminal() {
    [[ $EUID != 0 && -t 0 ]] || die 'AUR builds require a normal user in an interactive terminal.'
}
aur_makepkg_config() {
    local config=$1
    # A command with sudo -k ignores the cached timestamp and does not update
    # it after authentication. Do not modify the user's real configuration.
    unset PACMAN_AUTH
    mkdir -p "$config/pacman" || die 'Cannot create private makepkg configuration.'
    printf '%s\n' 'PACMAN_AUTH=(sudo -k)' > "$config/pacman/makepkg.conf" || die 'Cannot write private makepkg configuration.'
}
aur_review_recipe() {
    local package=$1 revision=$2 answer
    log 'Review the recipe before allowing it to execute (including any listed additional files).'
    log "Recipe: https://aur.archlinux.org/cgit/aur.git/tree/?h=$package&id=$revision"
    git ls-tree -r --name-only HEAD || die 'Cannot list Yay recipe files.'
    git show HEAD:PKGBUILD || die 'Cannot display Yay PKGBUILD for review.'
    printf '\nBuild and install this reviewed Yay package? [y/N]: '
    if ! IFS= read -r answer || [[ $answer != y && $answer != Y && $answer != yes && $answer != YES ]]; then
        die 'Yay recipe declined.'
    fi
}
aur_bootstrap() (
    local package=$1 mode=${2:-install} work revision
    local -a build_flags=(--syncdeps --install)
    case "$mode" in
        install) build_flags+=(--needed) ;;
        repair)
            [[ $package == yay ]] || die 'Yay source repair requires the source package.'
            # Force a new build and reinstall even if the version is unchanged.
            build_flags+=(--force) ;;
        *) die 'Invalid Yay bootstrap mode.' ;;
    esac
    case "$package" in yay|yay-bin) ;; *) die 'Invalid Yay bootstrap target.' ;; esac
    aur_require_terminal
    work=$(mktemp -d) || die 'Cannot create Yay bootstrap directory.'
    trap 'status=$?; rm -rf -- "$work"; sudo -k || exit 1; exit "$status"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    sudo_forget
    log "Bootstrapping $package from the current AUR recipe (normal user build)."
    git clone --depth 1 -- "https://aur.archlinux.org/$package.git" "$work/recipe" || die 'Cannot download Yay recipe.'
    cd "$work/recipe" || die 'Cannot enter Yay recipe directory.'
    revision=$(git rev-parse HEAD) || die 'Cannot identify Yay bootstrap revision.'
    log "Yay bootstrap recipe: $revision"
    aur_review_recipe "$package" "$revision"
    aur_makepkg_config "$work/config"
    XDG_CONFIG_HOME="$work/config" MAKEPKG_CONF=/etc/makepkg.conf \
        makepkg "${build_flags[@]}" || die 'Yay bootstrap failed; inspect the package manager output (including sudo authorization).'
    sudo_forget
    if ! pacman -Q -- "$package" >/dev/null || ! aur_helper_usable; then
        die 'Yay installation verification failed.'
    fi
    if [[ $mode == repair && $(aur_helper_package) != yay ]]; then
        die 'Expected the source-built yay package after repair; stop and inspect.'
    fi
)
# A verified new helper does not need another self-update in the same run.
AUR_HELPER_BOOTSTRAPPED=false
aur_ensure_helper() {
    local package
    AUR_HELPER_BOOTSTRAPPED=false
    if package=$(aur_helper_package); then
        if aur_helper_usable; then return 0; fi
        # A repackaged yay-bin would still contain the same prebuilt binary.
        # Build the source recipe against the current installed libalpm instead.
        personal_check_database
        log "Installed $package is unusable; attempting source-built yay recovery against current system libraries."
        if [[ $package == yay-bin ]]; then
            log 'If Pacman asks, approve replacement of broken yay-bin by yay only after reviewing the transaction.'
        fi
        if ! aur_bootstrap yay repair; then
            personal_check_database
            die 'Yay source recovery failed or was declined; stopping before other AUR updates.'
        fi
        personal_check_database
        log 'Yay source recovery succeeded.'
    else
        if command -v yay >/dev/null; then die 'Unmanaged Yay executable; install yay or yay-bin first.'; fi
        aur_bootstrap yay-bin || die 'Yay bootstrap failed; stop and inspect.'
    fi
    AUR_HELPER_BOOTSTRAPPED=true
}
aur_yay_install() (
    local package=$1 work
    case "$package" in yay|yay-bin) ;; *) aur_app_supported "$package" || die 'Unsupported AUR target.' ;; esac
    aur_require_terminal
    work=$(mktemp -d) || die 'Cannot create private Yay configuration.'
    trap 'status=$?; rm -rf -- "$work"; sudo -k || exit 1; exit "$status"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    sudo_forget
    mkdir -p "$work/build" || die 'Cannot create Yay build directory.'
    aur_makepkg_config "$work"
    # Keep interactive recipe review, transaction approval and privilege prompts
    # on the terminal. Yay and makepkg use separate, non-caching sudo calls.
    XDG_CONFIG_HOME="$work" MAKEPKG_CONF=/etc/makepkg.conf \
        yay -S --aur --needed --redownloadall --diffmenu --nosudoloop --confirm \
        --noremovemake --sudoflags=-k --builddir "$work/build" -- "$package" || return 1
    sudo_forget
    pacman -Q -- "$package" || return 1
)
# Per-run metadata only; installations and uncertain results use Yay as before.
# No downloaded recipe is executed by this read-only optimization.
declare -A AUR_UPDATE_VERSIONS=()
aur_managed_targets() {
    local package helper entries
    local -a targets=(brave-bin)
    helper=$(aur_helper_package) || helper=yay-bin
    targets+=("$helper")
    if [[ ${1:-vanilla} == personal ]]; then
        entries=$(package_targets "$(personal_package_dir)/aur.txt") || return 1
        if [[ -n $entries ]]; then
            while IFS= read -r package; do targets+=("$package"); done <<< "$entries"
        fi
    fi
    for package in "${targets[@]}"; do
        case "$package" in yay|yay-bin) ;; *) aur_app_supported "$package" || return 1 ;; esac
        printf '%s\n' "$package"
    done
}
# Query arbitrary validated package names in bounded batches. Publish a snapshot
# only after every batch succeeds; missing names can be locally built packages.
aur_fetch_versions() {
    local package response parsed name version offset
    local -a targets=("$@") batch=() args=()
    local -A collected=()
    AUR_UPDATE_VERSIONS=()
    for ((offset=0; offset<${#targets[@]}; offset+=50)); do
        batch=("${targets[@]:offset:50}")
        args=()
        for package in "${batch[@]}"; do
            [[ $package =~ ^[a-z0-9][a-z0-9@._+-]*$ ]] || return 1
            args+=(--data-urlencode "arg[]=$package")
        done
        response=$(curl -q --fail --silent --show-error --connect-timeout 5 --max-time 12 \
            --max-filesize 1048576 --proto '=https' --get "${args[@]}" \
            https://aur.archlinux.org/rpc/v5/info) || return 1
        # Parse data, never shell code. Missing individual results are not current.
        parsed=$(python3 -I -c '
import json, re, sys
try:
    data = json.load(sys.stdin)
    if data["version"] != 5 or data["type"] != "multiinfo":
        raise ValueError("Unexpected RPC response")
    results = data["results"]
    if not isinstance(results, list) or data["resultcount"] != len(results):
        raise ValueError("Invalid result count")
    seen = set()
    rows = []
    for item in results:
        name, version = item["Name"], item["Version"]
        if name not in sys.argv[1:] or name in seen:
            raise ValueError("Unexpected or duplicate target")
        if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9@._+:~\-]+", version):
            raise ValueError("Invalid package version")
        seen.add(name)
        rows.append(f"{name} {version}")
    print("\n".join(rows))
except (ValueError, TypeError, KeyError):
    sys.exit(1)
' "${batch[@]}" <<< "$response") || return 1
        if [[ -n $parsed ]]; then
            while read -r name version; do collected[$name]=$version; done <<< "$parsed"
        fi
    done
    for name in "${!collected[@]}"; do AUR_UPDATE_VERSIONS[$name]=${collected[$name]}; done
    return 0
}
aur_prepare_update_snapshot() {
    local entries
    local -a targets=()
    AUR_UPDATE_VERSIONS=()
    entries=$(aur_managed_targets "${1:-vanilla}") || return 1
    mapfile -t targets <<< "$entries"
    aur_fetch_versions "${targets[@]}"
}
# Packages handled by earlier updater stages must not be direct targets of
# the general AUR upgrade. Protect the custom greeter even if it becomes foreign.
aur_protected_targets() {
    aur_managed_targets "$1" || return 1
    printf '%s\n' yay yay-bin noctalia-greeter
}
aur_unmanaged_targets() {
    local foreign protected package status=0
    local -A skip=() seen=()
    protected=$(aur_protected_targets "$1") || return 1
    while IFS= read -r package; do skip[$package]=1; done <<< "$protected"
    foreign=$(LC_ALL=C pacman -Qmq 2>&1) || status=$?
    # Pacman returns 1 for an empty filtered query as well as errors. Verify
    # the local database remains readable before accepting an empty result.
    if (( status != 0 )); then
        if [[ $status != 1 || -n $foreign ]] || ! pacman -Qq >/dev/null; then
            [[ -z $foreign ]] || printf '%s\n' "$foreign" >&2
            return 1
        fi
    fi
    [[ -n $foreign ]] || return 0
    while IFS= read -r package; do
        [[ $package =~ ^[a-z0-9][a-z0-9@._+-]*$ && ! ${seen[$package]+yes} ]] || return 1
        seen[$package]=1
        if [[ ! ${skip[$package]+yes} ]]; then printf '%s\n' "$package"; fi
    done <<< "$foreign"
    return 0
}
# Read-only, version-based check. Unlike explicit managed targets, new
# candidates must be installed, present in the AUR, and strictly newer.
aur_unmanaged_update_rows() {
    local package installed version comparison
    (( $# )) || return 0
    aur_fetch_versions "$@" || return 1
    for package in "$@"; do
        version=${AUR_UPDATE_VERSIONS[$package]:-}
        [[ -n $version ]] || continue
        installed=$(LC_ALL=C pacman -Q -- "$package") || return 1
        [[ $installed == "$package "* && ${installed#* } != *' '* ]] || return 1
        installed=${installed#* }
        comparison=$(vercmp "$installed" "$version") || return 1
        case $comparison in
            -1) printf '%s %s -> %s\n' "$package" "$installed" "$version" ;;
            0|1) ;;
            *) return 1 ;;
        esac
    done
    return 0
}
aur_upgrade_unmanaged() (
    local work protected ignored
    aur_require_terminal
    protected=$(aur_protected_targets "$1") || return 1
    ignored=$(sort -u <<< "$protected" | paste -sd, -) || return 1
    [[ -n $ignored ]] || return 1
    work=$(mktemp -d) || return 1
    trap 'status=$?; rm -rf -- "$work"; sudo -k || exit 1; exit "$status"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    sudo_forget
    mkdir -p "$work/build" || return 1
    aur_makepkg_config "$work"
    XDG_CONFIG_HOME="$work" MAKEPKG_CONF=/etc/makepkg.conf \
        yay -Sua --ignore "$ignored" --diffmenu --nosudoloop --confirm \
        --noremovemake --sudoflags=-k --builddir "$work/build"
)
aur_target_current() {
    local package=$1 installed
    [[ -n ${AUR_UPDATE_VERSIONS[$package]:-} ]] || return 1
    installed=$(LC_ALL=C pacman -Q -- "$package" 2>/dev/null) || return 1
    [[ $installed == "$package ${AUR_UPDATE_VERSIONS[$package]}" ]]
}
aur_install_target() {
    local package=$1
    case "$package" in yay|yay-bin) ;; *) aur_app_supported "$package" || die 'Unsupported AUR target.' ;; esac
    if aur_target_current "$package"; then
        log "AUR target $package is current; skipping Yay transaction."
        return 0
    fi
    log "Installing/updating AUR target with Yay: $package"
    if aur_yay_install "$package"; then
        log "AUR transaction verified: $package"
        return 0
    fi
    # Yay may fail at download, build or transaction time. Never replay blindly.
    personal_check_database
    return 1
}
aur_update_helper() {
    local package
    aur_ensure_helper
    package=$(aur_helper_package) || die 'Cannot identify installed Yay package.'
    if [[ $AUR_HELPER_BOOTSTRAPPED == true ]]; then
        log "Verified freshly installed $package; skipping redundant Yay self-update."
    else
        aur_install_target "$package" || die 'Yay update failed; inspect before continuing.'
        if aur_helper_usable; then return 0; fi
        log 'Yay became unusable after its update; attempting source recovery.'
        aur_ensure_helper
    fi
    aur_helper_usable || die 'Updated Yay is unusable.'
}
