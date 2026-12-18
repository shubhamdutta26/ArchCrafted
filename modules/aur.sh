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
aur_review_terminal() {
    [[ -t 0 ]] || { log 'AUR recipe review requires an interactive terminal; no build started.'; return 1; }
}
aur_review_bootstrap() {
    local revision=$1 empty response current changes
    # Show the entire freshly cloned recipe, not just the latest commit's changes.
    empty=$(git hash-object -t tree /dev/null) || return 1
    git --no-pager diff --no-color --no-ext-diff --no-textconv "$empty" "$revision" -- || return 1
    printf 'Review the entire Yay recipe, sources and install scripts above. Type yes to authorize building %s: ' "$revision" >&2
    if ! IFS= read -r response || [[ $response != yes ]]; then
        log "Yay bootstrap recipe declined: $revision"
        return 1
    fi
    # Never fetch or substitute a different recipe after the review.
    current=$(git rev-parse HEAD) || return 1
    changes=$(git status --porcelain --untracked-files=all) || return 1
    [[ $current == "$revision" && -z $changes ]] || {
        log 'Yay bootstrap checkout changed during review; refusing build.'
        return 1
    }
    log "Yay bootstrap recipe approved: $revision"
}
aur_log_build_revisions() {
    local work=$1 directory revision
    # Observed revisions for troubleshooting, not a signed approval record.
    for directory in "$work"/build/*; do
        [[ -d $directory/.git ]] || continue
        if revision=$(git -C "$directory" rev-parse --verify HEAD 2>/dev/null) && [[ $revision =~ ^[0-9a-f]{40}$ ]]; then
            log "Yay recipe observed: ${directory##*/} $revision"
        fi
    done
}
aur_bootstrap() (
    local package=$1 work revision
    case "$package" in yay|yay-bin) ;; *) die 'Invalid Yay bootstrap target.' ;; esac
    [[ $EUID != 0 ]] || die 'Yay bootstrap requires a normal user.'
    aur_review_terminal || return 1
    work=$(mktemp -d) || die 'Cannot create Yay bootstrap directory.'
    trap 'rm -rf -- "$work"' EXIT
    log "Bootstrapping $package from the current AUR recipe (normal user build)."
    git clone --depth 1 -- "https://aur.archlinux.org/$package.git" "$work/recipe" || die 'Cannot download Yay recipe.'
    cd "$work/recipe" || die 'Cannot enter Yay recipe directory.'
    revision=$(git rev-parse HEAD) || die 'Cannot identify Yay bootstrap revision.'
    [[ $revision =~ ^[0-9a-f]{40}$ ]] || die 'Invalid Yay bootstrap revision.'
    log "Yay bootstrap recipe: $revision"
    aur_review_bootstrap "$revision" || die 'Yay bootstrap recipe not approved; no build started.'
    # Use the system makepkg defaults plus a private user override, never modify sudoers
    # or the real user's makepkg configuration. Match Yay's noninteractive sudo policy.
    mkdir -p "$work/config/pacman" || die 'Cannot create private makepkg configuration.'
    printf '%s\n' 'PACMAN_AUTH=(sudo -n)' > "$work/config/pacman/makepkg.conf" || die 'Cannot write private makepkg configuration.'
    XDG_CONFIG_HOME="$work/config" MAKEPKG_CONF=/etc/makepkg.conf \
        makepkg --syncdeps --install --needed || die 'Yay bootstrap failed; inspect the package manager output (including sudo authorization).'
    if ! pacman -Q -- "$package" >/dev/null || ! aur_helper_usable; then
        die 'Yay installation verification failed.'
    fi
    log "Yay bootstrap completed: $revision"
)
aur_ensure_helper() {
    local package
    if package=$(aur_helper_package); then
        if aur_helper_usable; then return 0; fi
        log 'Installed Yay is unusable; rebuilding its existing package after the official upgrade.'
    else
        if command -v yay >/dev/null; then die 'Unmanaged Yay executable; install yay or yay-bin first.'; fi
        package=yay-bin
    fi
    run_logged aur_bootstrap "$package" || die 'Yay bootstrap failed; stop and inspect.'
}
aur_yay_install() (
    local package=$1 mode=${2:-routine} work status=0
    local -a build_flags=()
    case "$mode" in
        routine) build_flags=(--needed) ;;
        rebuild) build_flags=(--rebuild) ;;
        *) die 'Invalid Yay installation mode.' ;;
    esac
    case "$package" in yay|yay-bin) ;; *) aur_app_supported "$package" || die 'Unsupported AUR target.' ;; esac
    [[ $EUID != 0 ]] || die 'Yay requires a normal user.'
    aur_review_terminal || return 1
    work=$(mktemp -d) || die 'Cannot create private Yay configuration.'
    trap 'rm -rf -- "$work"' EXIT
    mkdir -p "$work/build" || die 'Cannot create Yay build directory.'
    # Do not read or overwrite a user's Yay config, including custom makepkg flags/hooks.
    # Keep build files separate from ordinary Yay usage; use current recipes, no DB refresh.
    # Force Yay's native full diff display for all downloaded AUR recipes,
    # including dependencies. Do not auto-confirm the subsequent installation.
    log "Review all AUR recipe diffs for $package; decline if anything is unexpected."
    XDG_CONFIG_HOME="$work" GIT_PAGER=cat yay -S --aur "${build_flags[@]}" --redownloadall \
        --answerclean None --diffmenu --answerdiff All --answeredit None --noremovemake \
        --sudoflags=-n --builddir "$work/build" -- "$package" || status=$?
    aur_log_build_revisions "$work"
    if (( status != 0 )); then
        log "Yay transaction failed or was declined: $package (exit $status)"
        return 1
    fi
    pacman -Q -- "$package" || return 1
    log "Yay transaction completed: $package"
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
aur_prepare_update_snapshot() {
    local package entries response parsed name version
    local -a targets=() args=()
    AUR_UPDATE_VERSIONS=()
    entries=$(aur_managed_targets "${1:-vanilla}") || return 1
    mapfile -t targets <<< "$entries"
    for package in "${targets[@]}"; do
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
' "${targets[@]}" <<< "$response") || return 1
    if [[ -n $parsed ]]; then
        while read -r name version; do AUR_UPDATE_VERSIONS[$name]=$version; done <<< "$parsed"
    fi
    return 0
}
aur_target_current() {
    local package=$1 installed
    [[ -n ${AUR_UPDATE_VERSIONS[$package]:-} ]] || return 1
    installed=$(LC_ALL=C pacman -Q -- "$package" 2>/dev/null) || return 1
    [[ $installed == "$package ${AUR_UPDATE_VERSIONS[$package]}" ]]
}
# Compare using Pacman's version rules, not lexical order.
aur_version_order() {
    local result
    result=$(vercmp "$1" "$2") || return 1
    [[ $result =~ ^-?[0-9]+$ ]] || return 1
    if (( result < 0 )); then printf '%s\n' remote-newer
    elif (( result > 0 )); then printf '%s\n' local-newer
    else printf '%s\n' equivalent; fi
}
aur_validate_rebuild_target() {
    local profile=$1 package=$2 targets
    [[ $package =~ ^[a-z0-9][a-z0-9@._+-]*$ ]] || return 1
    targets=$(aur_managed_targets "$profile") || return 1
    grep -Fxq -- "$package" <<< "$targets" || return 1
    pacman -Q -- "$package" >/dev/null
}
aur_rebuild_allowed() {
    local package=$1 remote installed name version extra order
    remote=${AUR_UPDATE_VERSIONS[$package]:-}
    if [[ -z $remote ]]; then
        log "Cannot rebuild $package: managed AUR metadata unavailable; review and retry."
        return 1
    fi
    installed=$(LC_ALL=C pacman -Q -- "$package") || return 1
    read -r name version extra <<< "$installed"
    [[ $name == "$package" && -n $version && -z $extra ]] || return 1
    order=$(aur_version_order "$version" "$remote") || { log "Cannot compare local and AUR versions for $package."; return 1; }
    if [[ $order == local-newer ]]; then
        log "Refusing explicit rebuild of $package: installed $version is newer than AUR metadata $remote."
        return 1
    fi
}
aur_install_target() {
    local package=$1
    case "$package" in yay|yay-bin) ;; *) aur_app_supported "$package" || die 'Unsupported AUR target.' ;; esac
    if [[ ${AUR_REBUILD_TARGET:-} == "$package" ]]; then
        aur_rebuild_allowed "$package" || return 1
        log "Explicit reviewed rebuild/reinstall of $package (other targets retain normal checks)."
        if run_logged aur_yay_install "$package" rebuild; then return 0; fi
    else
        if aur_target_current "$package"; then
            log "AUR target $package version matches metadata; skipping Yay transaction."
            return 0
        fi
        log "Installing/updating AUR target with Yay: $package"
        if run_logged aur_yay_install "$package"; then return 0; fi
    fi
    # Yay may fail at download, build or transaction time. Never replay blindly.
    personal_check_database
    return 1
}
aur_update_helper() {
    local package
    aur_ensure_helper
    package=$(aur_helper_package) || die 'Cannot identify installed Yay package.'
    aur_install_target "$package" || die 'Yay update failed; inspect before continuing.'
    aur_helper_usable || die 'Updated Yay is unusable.'
}
