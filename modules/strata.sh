#!/usr/bin/env bash
strata_lock_path() { printf '%s\n' "$ROOT/sources/strata-release.json"; }
strata_lock_guard() {
    local lock
    lock=$(strata_lock_path)
    [[ -f $lock && ! -L $lock && -s $lock ]] || die 'Reviewed Strata release lock required; see docs/STRATA.md.'
    # Minimal Arch may not yet have Python. Structural presence is checked
    # before package changes; parse the exact lock after prerequisites too.
    if command -v python3 >/dev/null 2>&1; then
        python3 -I "$ROOT/modules/strata_verify.py" tag --lock "$lock" >/dev/null || die 'Invalid Strata release lock.'
    fi
}
strata_fetch() {
    # Ignore user curlrc. No trust/key downloads or HTTP fallback in install.
    curl -q --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --connect-timeout 15 --retry 2 --retry-delay 2 --retry-max-time "$2" \
        --max-filesize "$1" --max-time "$2" "$3" -o "$4"
}
strata_fetch_metadata() {
    local work=$1 tag=$2
    [[ $tag =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] || return 1
    local base="https://github.com/lgse/strata/releases/download/$tag"
    mkdir -p -- "$work" || return 1
    strata_fetch 32768 120 "$base/strata-update-manifest.json" "$work/manifest.json" || return 1
    strata_fetch 8192 120 "$base/strata-update-manifest.signatures.json" "$work/signatures.json"
}
strata_fetch_archive() {
    local work=$1 tag=$2 name=$3 size=$4
    [[ $tag =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ &&
        $name == "strata-${tag#v}-x86_64-unknown-linux-gnu.tar.gz" &&
        $size =~ ^[1-9][0-9]{0,8}$ ]] || return 1
    (( size <= 134217728 )) || return 1
    strata_fetch "$size" 600 "https://github.com/lgse/strata/releases/download/$tag/$name" "$work/$name"
}
strata_prepare() {
    local work=$1 lock tag metadata name size evidence="$ROOT/sources/strata-release-evidence" archive=${ARCHCRAFTED_STRATA_ARCHIVE:-}
    lock=$(strata_lock_path)
    tag=$(python3 -I "$ROOT/modules/strata_verify.py" tag --lock "$lock") || die 'Reviewed Strata lock missing or invalid.'
    # Exact signed public metadata is already committed with the lock.
    # Verify the original bytes again; do not depend on two more CDN requests.
    mkdir -p -- "$work" || die 'Cannot create Strata staging directory.'
    for name in manifest.json signatures.json; do
        [[ -f $evidence/$name && ! -L $evidence/$name ]] || die 'Missing reviewed Strata signature evidence.'
        cp -- "$evidence/$name" "$work/$name" || die 'Cannot stage Strata signature evidence.'
    done
    metadata=$(python3 -I "$ROOT/modules/strata_verify.py" asset "$work" --lock "$lock") || die 'Strata metadata does not match the reviewed signature and lock.'
    read -r name size <<< "$metadata"
    if [[ -n $archive ]]; then
        [[ -f $archive && ! -L $archive && $(stat -c %s -- "$archive") == "$size" ]] ||
            die 'Local Strata archive is missing or has the wrong size.'
        cp -- "$archive" "$work/$name" || die 'Cannot stage local Strata archive.'
    else
        log "Downloading locked Strata $tag archive (bounded retries)."
        strata_fetch_archive "$work" "$tag" "$name" "$size" ||
            die 'Pinned Strata archive download failed. Retry when online or supply ARCHCRAFTED_STRATA_ARCHIVE; see docs/STRATA.md.'
    fi
    python3 -I "$ROOT/modules/strata_verify.py" extract "$work" --lock "$lock" || die 'Pinned Strata archive verification failed.'
    log "Verified exact reviewed Strata archive: $name"
}
strata_install() {
    local files=$1 bin=$HOME/.local/bin/strata share=$HOME/.local/share id=io.github.lgse.Strata
    local desktop=$files/$id.desktop service=$files/$id.FileManager1.service
    # Restrict HOME to ordinary paths before embedding an absolute path in desktop/D-Bus files.
    [[ $HOME =~ ^/[a-zA-Z0-9_./-]+$ ]] || die 'Unsupported HOME path for desktop integration.'
    grep -Eq '^Exec=strata( |$)' "$desktop" || die 'Unexpected Strata desktop entry.'
    grep -Eq '^Exec=/usr/bin/strata( |$)' "$service" || die 'Unexpected Strata service entry.'
    sed -Ei "s@^Exec=strata( |$)@Exec=$bin\1@" "$desktop"
    sed -Ei "s@^Exec=/usr/bin/strata( |$)@Exec=$bin\1@" "$service"
    install_new "$files/strata" "$bin" 755
    install_new "$desktop" "$share/applications/$id.desktop" 644
    install_new "$files/$id.svg" "$share/icons/hicolor/scalable/apps/$id.svg" 644
    install_new "$service" "$share/dbus-1/services/$id.FileManager1.service" 644
    update-desktop-database "$share/applications"
    # Do not execute third-party binaries while the installer holds sudo authorization.
}

# Use the signed installed binary, never a downloaded setup script. The full
# installer invokes this only after its sudo timestamp has been invalidated.
strata_configure_portal() {
    local bin=$HOME/.local/bin/strata config=$HOME/.config/xdg-desktop-portal/hyprland-portals.conf
    local share=$HOME/.local/share
    [[ -x $bin && ! -L $bin ]] || die 'Expected installed Strata executable.'
    # Fresh installs run from a TTY; target the intended graphical desktop.
    XDG_CURRENT_DESKTOP=Hyprland "$bin" --install-portal || die 'Strata portal setup failed.'
    [[ -s $config && -s $share/xdg-desktop-portal/portals/strata.portal && -s $share/dbus-1/services/org.freedesktop.impl.portal.desktop.strata.service ]] || die 'Strata portal registration files missing.'
    grep -Eq '^org\.freedesktop\.impl\.portal\.FileChooser=strata(;|$)' "$config" || die 'Strata is not the preferred Hyprland file chooser.'
    log 'Strata file chooser configured; verify after graphical login.'
}
