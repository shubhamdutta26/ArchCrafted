#!/usr/bin/env bash
set -Eeuo pipefail
# Fixtures create directories that the code under test rejects if group-writable.
umask 022
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$ROOT"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
export HOME="$TMP/home" XDG_STATE_HOME="$TMP/state"
mkdir -p "$HOME"
passed=0
pass() { printf 'PASS: %s\n' "$1"; passed=$((passed + 1)); }
fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }
expect_failure() {
    if "$@" >"$TMP/failure.out" 2>&1; then fail "unexpected success: $*"; fi
}
for script in install.sh modules/*.sh scripts/*.sh tests/*.sh; do bash -n "$script"; done
pass 'Bash syntax'
python3 -B tests/test-quiet-boot.py
pass 'Quiet Boot migration, session and recovery guards'
python3 -B tests/test-xdg-autostart.py
pass "XDG session activation and desktop entry filtering"
python3 tests/test-export-dotfiles.py
pass 'Committed dotfiles export, exact allowlist and destination guards'
python3 tests/test-hypr-stow.py
pass 'Opt-in Hyprland Stow ownership, conflict guards and recovery'
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -x install.sh modules/*.sh scripts/*.sh tests/*.sh
    pass 'ShellCheck'
else
    printf 'SKIP: ShellCheck not installed\n'
fi
help_output=$(bash install.sh --help)
grep -Fxq "ArchCrafted Installer ($(cat VERSION))" <<< "$help_output"
if grep -Eiq 'phase[[:space:]]+[0-9]+' <<< "$help_output"; then fail 'obsolete development label in help'; fi
pass 'help'
[[ $(bash install.sh --version) == "$(cat VERSION)" ]]
grep -Fxq "## $(cat VERSION)" CHANGELOG.md
pass 'version'
python3 tests/test-documentation.py
pass 'documentation links, CLI options and release instructions'
bash install.sh --plan > "$TMP/plan.out"
grep -q 'noctalia-greeter' "$TMP/plan.out"
grep -q 'kitty' "$TMP/plan.out"
grep -q 'brave-bin' "$TMP/plan.out"
for package in gthumb celluloid baobab btop gnome-calculator adw-gtk-theme gtk4 gsettings-desktop-schemas; do
    grep -Eq "^[[:space:]]+$package$" "$TMP/plan.out"
done
grep -Fq 'fstrim.timer' "$TMP/plan.out"
grep -Fq 'paccache.timer' "$TMP/plan.out"
if grep -Eiq 'phase[[:space:]]+[0-9]+' "$TMP/plan.out"; then fail 'obsolete development label in plan'; fi
if grep -Eq '^  (brave-debloater|hyprpolkitagent|tuigreet|sddm|gdm|lightdm|hyprlock)$' "$TMP/plan.out"; then
    fail 'excluded package in plan'
fi
[[ ! -e $XDG_STATE_HOME ]]
pass 'plan is non-mutating and honors exclusions'
grep -Fxq 'Desktop profile: vanilla' "$TMP/plan.out"
grep -Fq 'Fresh updater setup: Weather, World Clock and Arch Updater' "$TMP/plan.out"
if grep -Fq 'Personal widgets:' "$TMP/plan.out"; then fail 'vanilla plan includes personal widgets'; fi
bash install.sh --plan --profile personal > "$TMP/personal-plan.out"
for package in gthumb celluloid baobab btop gnome-calculator adw-gtk-theme gtk4 gsettings-desktop-schemas; do
    grep -Eq "^[[:space:]]+$package$" "$TMP/personal-plan.out"
done
grep -Fxq 'Desktop profile: personal' "$TMP/personal-plan.out"
grep -Eq '^[[:space:]]+fcitx5$' "$TMP/personal-plan.out"
if grep -Eq '^[[:space:]]+fcitx5$' "$TMP/plan.out"; then fail 'vanilla plan includes personal input method'; fi
grep -Fq 'fstrim.timer' "$TMP/personal-plan.out"
grep -Fq 'paccache.timer' "$TMP/personal-plan.out"
grep -Fq 'Personal widgets: Tailscale and Home Assistant' "$TMP/personal-plan.out"
grep -Fq 'Personal greeter:' "$TMP/personal-plan.out"
if grep -Fq 'Personal greeter:' "$TMP/plan.out"; then fail 'vanilla plan includes personal greeter'; fi
for plan in "$TMP/plan.out" "$TMP/personal-plan.out"; do
    grep -Fxq 'Shared app theming: Noctalia GTK 3/4 and btop templates.' "$plan"
done
grep -Fq 'Restore and validate the tracked desktop profile' "$TMP/personal-plan.out"
if grep -Fq 'Restore and validate the tracked desktop profile' "$TMP/plan.out"; then fail 'vanilla plan deploys personal profile'; fi
[[ ! -e $XDG_STATE_HOME ]]
expect_failure bash install.sh --plan --profile unknown
expect_failure bash install.sh --install --profile
expect_failure bash install.sh --update --profile personal
expect_failure bash install.sh --check --profile personal
expect_failure bash install.sh --plan --profile personal --install
pass 'optional profile CLI validates before mutation'

expect_failure bash install.sh --unknown
pass 'unknown argument rejected'
expect_failure bash install.sh --plan --check
pass 'multiple arguments rejected'
expect_failure bash install.sh --install --plan
pass 'full installation cannot be combined with plan'
expect_failure bash install.sh --install-desktop --plan
pass 'mutating action cannot be combined with plan'
mkdir "$TMP/manifests"
cp packages/*.txt "$TMP/manifests/"
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/preflight.sh
source "$ROOT/modules/preflight.sh"
validate_manifests "$TMP/manifests" >/dev/null
pass 'valid manifests'
printf 'hyprland\n' >> "$TMP/manifests/aur.txt"
# shellcheck disable=SC2016
expect_failure bash -c 'source modules/common.sh; source modules/manifests.sh; validate_manifests "$1"' _ "$TMP/manifests"
grep -q 'Duplicate package' "$TMP/failure.out"
pass 'duplicate rejected'
cp packages/aur.txt "$TMP/manifests/aur.txt"
printf '%s\n' '--noconfirm' >> "$TMP/manifests/aur.txt"
# shellcheck disable=SC2016
expect_failure bash -c 'source modules/common.sh; source modules/manifests.sh; validate_manifests "$1"' _ "$TMP/manifests"
grep -q 'Invalid package' "$TMP/failure.out"
pass 'option injection rejected'
rm "$TMP/manifests/aur.txt"
# shellcheck disable=SC2016
expect_failure bash -c 'source modules/common.sh; source modules/manifests.sh; validate_manifests "$1"' _ "$TMP/manifests"
grep -q 'Missing manifest' "$TMP/failure.out"
pass 'missing manifest rejected'
printf 'ID=arch\n' > "$TMP/os"
is_arch "$TMP/os"
printf 'ID="arch"\n' > "$TMP/os"
is_arch "$TMP/os"
printf 'ID=ubuntu\nID_LIKE=arch\n' > "$TMP/os"
if is_arch "$TMP/os"; then fail 'non-Arch detected as Arch'; fi
pass 'OS fixture detection'
init_log
log 'test message' >/dev/null
[[ $(stat -c %a "$LOG_FILE") == 600 ]]
[[ $(stat -c %a "$(dirname "$LOG_FILE")") == 700 ]]
grep -q 'test message' "$LOG_FILE"
first_log=$LOG_FILE
init_log
[[ $LOG_FILE != "$first_log" ]]
pass 'private unique logs'
if (( EUID == 0 )); then
    expect_failure bash install.sh --check
    grep -q 'not root' "$TMP/failure.out"
    pass 'root execution rejected'
elif ! is_arch /etc/os-release; then
    expect_failure bash install.sh --check
    grep -q 'Arch Linux installation is required' "$TMP/failure.out"
    pass 'non-Arch check rejected'
fi
# shellcheck source=modules/hyprland.sh
source "$ROOT/modules/hyprland.sh"
# shellcheck source=modules/desktop.sh
source "$ROOT/modules/desktop.sh"
render_hyprland tests/fixtures/hyprland.lua dotfiles/hypr/.config/hypr/arch-desktop/integration.lua "$TMP/hyprland.lua"
grep -Fq 'local terminal = "kitty"' "$TMP/hyprland.lua"
grep -Fq 'noctalia msg panel-toggle session' "$TMP/hyprland.lua"
grep -Fq 'noctalia msg panel-toggle launcher' "$TMP/hyprland.lua"
grep -Fq 'noctalia dmenu -p "Keyboard Shortcuts"' "$TMP/hyprland.lua"
if grep -Fq 'kenn/keybind-cheatsheet' "$TMP/hyprland.lua"; then fail 'legacy plugin in fresh desktop'; fi
grep -Fq 'hl.exec_cmd("noctalia")' "$TMP/hyprland.lua"
grep -Fq 'gaps_in = 5' "$TMP/hyprland.lua"
if grep -Eq 'dolphin|hyprlauncher|hyprshutdown' "$TMP/hyprland.lua"; then fail 'alternate app retained'; fi
pass 'upstream default config integration'
expect_failure render_hyprland /dev/null dotfiles/hypr/.config/hypr/arch-desktop/integration.lua "$TMP/invalid.lua"
pass 'unexpected upstream template rejected'
grep -Fxq 'polkit_agent = true' config/noctalia/arch-desktop.toml
grep -Fxq 'setup_wizard_enabled = false' config/noctalia/arch-desktop.toml
grep -Fxq 'command = "/usr/bin/noctalia-greeter-session"' config/greetd/config.toml
if grep -q 'initial_session' config/greetd/config.toml; then fail 'autologin configured'; fi
pass 'native agent, greeter and no autologin'
desktop_guard_user "$HOME/.config" "$TMP/desktop-state"
mkdir -p "$HOME/.config/hypr"
printf 'personal config\n' > "$HOME/.config/hypr/hyprland.lua"
# shellcheck disable=SC2016
expect_failure bash -c 'ROOT=$1; source modules/common.sh; source modules/desktop.sh; desktop_guard_user "$HOME/.config" "$2"' _ "$ROOT" "$TMP/desktop-state"
grep -q 'unmanaged Hyprland' "$TMP/failure.out"
grep -Fxq 'personal config' "$HOME/.config/hypr/hyprland.lua"
pass 'existing unmanaged config protected'
# shellcheck source=modules/sources.sh
source "$ROOT/modules/sources.sh"
# shellcheck source=modules/apps.sh
source "$ROOT/modules/apps.sh"
# Test the parser independently from the actual pins (which maintainers will populate).
printf '# not reviewed\n' > "$TMP/pin"
expect_failure read_reviewed_commit "$TMP/pin"
printf '%040d\n' 1 > "$TMP/pin"
[[ $(read_reviewed_commit "$TMP/pin") == "$(printf '%040d' 1)" ]]
printf 'bad\n' >> "$TMP/pin"
expect_failure read_reviewed_commit "$TMP/pin"
pass 'reviewed source pin validation'
expect_failure bash install.sh --install-apps --plan
pass 'application install cannot be combined with plan'
printf 'expected\n' > "$TMP/new-source"
install_new "$TMP/new-source" "$TMP/new-target" 600
install_new "$TMP/new-source" "$TMP/new-target" 600
printf 'modified\n' > "$TMP/new-target"
# shellcheck disable=SC2016
expect_failure bash -c 'source modules/common.sh; source modules/apps.sh; install_new "$1" "$2" 600' _ "$TMP/new-source" "$TMP/new-target"
grep -Fxq modified "$TMP/new-target"
pass 'unmanaged application file protected'
(
    # shellcheck disable=SC2030
    export HOME="$TMP/package-browser-home"
    mkdir -p "$HOME"
    target="$HOME/.local/share/archcrafted/package-browser.sh"
    apps_install_package_browser
    apps_install_package_browser
    cmp "$ROOT/scripts/archcrafted-packages.sh" "$target"
    [[ $(stat -c %a "$target") == 700 && -x $target ]]
    printf 'local custom launcher\n' > "$target"
    if (apps_install_package_browser) > "$TMP/browser-install-error" 2>&1; then
        fail 'unmanaged package browser overwritten'
    fi
    grep -Fxq 'local custom launcher' "$target"
)
pass 'fresh package browser deployment and unmanaged launcher protection'
python3 tests/test_strata.py
pass 'Strata signature, checksum and extraction tests'
# shellcheck source=modules/strata.sh
source "$ROOT/modules/strata.sh"
(
    # shellcheck disable=SC2030,SC2031
    export HOME="$TMP/portal-home"
    mkdir -p "$HOME/.local/bin"
    cat > "$HOME/.local/bin/strata" <<'MOCK'
#!/usr/bin/env bash
set -eu
[[ $XDG_CURRENT_DESKTOP == Hyprland && $# == 1 && $1 == --install-portal ]]
mkdir -p "$HOME/.config/xdg-desktop-portal" "$HOME/.local/share/xdg-desktop-portal/portals" "$HOME/.local/share/dbus-1/services"
printf '[preferred]\ndefault=hyprland;gtk\norg.freedesktop.impl.portal.FileChooser=strata;hyprland;gtk;\n' > "$HOME/.config/xdg-desktop-portal/hyprland-portals.conf"
printf 'fixture\n' > "$HOME/.local/share/xdg-desktop-portal/portals/strata.portal"
printf 'fixture\n' > "$HOME/.local/share/dbus-1/services/org.freedesktop.impl.portal.desktop.strata.service"
MOCK
    chmod +x "$HOME/.local/bin/strata"
    XDG_CURRENT_DESKTOP="tty" strata_configure_portal
    # Even a successful command must not silently omit its registration files.
    printf '#!/usr/bin/env bash\nexit 0\n' > "$HOME/.local/bin/strata"
    rm "$HOME/.local/share/xdg-desktop-portal/portals/strata.portal"
    if (strata_configure_portal) > "$TMP/portal-error" 2>&1; then fail 'missing portal registration accepted'; fi
    grep -Fq 'registration files missing' "$TMP/portal-error"
    printf '#!/usr/bin/env bash\nexit 1\n' > "$HOME/.local/bin/strata"
    if (strata_configure_portal) > "$TMP/portal-error" 2>&1; then fail 'failed portal setup accepted'; fi
    grep -Fq 'portal setup failed' "$TMP/portal-error"
)
pass 'Strata portal TTY selection and registration failure guards'

python3 tests/test-user-path.py
pass 'user PATH setup tests'
python3 tests/test-default-apps.py
pass 'application defaults, GTK and btop templates, and preservation of existing choices'
python3 tests/test-personal-shell.py
pass 'personal Bash integration and preservation tests'
python3 tests/test-lazyvim-theme.py
python3 tests/test-app-compat.py
python3 tests/test-fcitx5-startup.py
python3 tests/test-personal-dotfiles.py
bash tests/test-lazyvim-profile.sh
pass 'personal LazyVim and Strata startup template recovery'
if command -v nvim >/dev/null 2>&1; then
    nvim --headless -u NONE -l tests/test-nord-fallback.lua
    pass 'offline Nord fallback and delayed Noctalia adoption'
elif command -v lua >/dev/null 2>&1; then
    lua tests/test-nord-fallback.lua
    pass 'offline Nord fallback and delayed Noctalia adoption'
elif command -v texlua >/dev/null 2>&1; then
    texlua tests/test-nord-fallback.lua
    pass 'offline Nord fallback and delayed Noctalia adoption'
else
    printf 'SKIP: Lua interpreter unavailable for Nord fallback test\n'
fi
# The shared module is used by both vanilla and personal profiles.
if command -v nvim >/dev/null 2>&1; then
    nvim --headless -u NONE -l tests/test-nouveau-cursor.lua
elif command -v lua >/dev/null 2>&1; then
    lua tests/test-nouveau-cursor.lua
elif command -v texlua >/dev/null 2>&1; then
    texlua tests/test-nouveau-cursor.lua
else
    printf 'SKIP: Lua interpreter unavailable for Nouveau cursor test\n'
fi
python3 tests/test-proton-startup.py
python3 tests/test-greetd-keyring.py
pass 'Proton VPN graphical environment and Secret Service readiness'
python3 tests/test-strata-preferences.py
pass 'Strata preferences and Noctalia defaults'
python3 - <<'PYTEST'
import json
with open('config/brave/desktop.json') as f:
    policies = json.load(f)
assert policies['BraveRewardsDisabled'] is True
assert policies['BraveWalletDisabled'] is True
assert policies['BraveAIChatEnabled'] is False
assert policies['BraveP3AEnabled'] is False
assert not any('Sandbox' in k or 'SafeBrowsing' in k or 'Shields' in k for k in policies)
PYTEST
pass 'Brave policy values and security defaults'
grep -Fq 'hl.bind("SUPER + E",' dotfiles/hypr/.config/hypr/arch-desktop/applications.lua
grep -Fq 'hl.bind("SUPER + B",' dotfiles/hypr/.config/hypr/arch-desktop/applications.lua
pass 'application keybindings'
python3 tests/test-package-browser.py
python3 tests/test-bookmarks.py
pass 'package browser search, cancellation, interactive install and authorization guards'
# shellcheck source=modules/hardware.sh
source "$ROOT/modules/hardware.sh"
mkdir -p "$TMP/pci"
[[ $(hardware_packages "$TMP/pci") == vulkan-swrast ]]
pass 'unknown GPU fallback'
fixture_pci() {
    mkdir -p "$TMP/pci/$1"
    printf '%s\n' "$2" > "$TMP/pci/$1/vendor"
    printf '%s\n' "$3" > "$TMP/pci/$1/class"
}
fixture_pci intel 0x8086 0x030000
fixture_pci intel-audio 0x8086 0x040100
fixture_pci amd 0x1002 0x030200
fixture_pci amd2 0x1002 0x030000
fixture_pci nvidia 0x10de 0x030000
fixture_pci network 0x10de 0x020000
fixture_pci vm 0x1af4 0x030000
expected=$'vulkan-intel\nintel-media-driver\nvulkan-radeon\nvulkan-nouveau\nvulkan-swrast\nsof-firmware'
[[ $(hardware_packages "$TMP/pci") == "$expected" ]]
hardware_nvidia_present "$TMP/pci"
rm -r "$TMP/pci/nvidia"
if hardware_nvidia_present "$TMP/pci"; then fail 'non-GPU NVIDIA device matched'; fi
pass 'hybrid GPU, VM, firmware and deduplication fixtures'
expect_failure bash install.sh --install-integration --plan
pass 'integration cannot be combined with plan'
# shellcheck source=modules/services.sh
source "$ROOT/modules/services.sh"
# Use mock service manager; never modify actual system or user units.
(
    sudo() { printf '%s\n' "$*" >> "$TMP/service-calls"; }
    # Successful verification in this fixture; sudo is also mocked above.
    # shellcheck disable=SC2032
    systemctl() { printf '%s\n' "$*" >> "$TMP/service-calls"; return 0; }
    services_enable
)
grep -Fxq -- '-n systemctl enable NetworkManager.service bluetooth.service fstrim.timer paccache.timer' "$TMP/service-calls"
grep -Fxq -- '--user enable pipewire.socket pipewire-pulse.socket wireplumber.service xdg-user-dirs.service' "$TMP/service-calls"
if grep -Eq -- '--now|(^| )(start|restart|stop|disable)( |$)' "$TMP/service-calls"; then fail 'live service changed'; fi
for unit in NetworkManager.service bluetooth.service fstrim.timer paccache.timer; do
    grep -Fxq -- "is-enabled --quiet $unit" "$TMP/service-calls"
done
for unit in pipewire.socket pipewire-pulse.socket wireplumber.service xdg-user-dirs.service; do
    grep -Fxq -- "--user is-enabled --quiet $unit" "$TMP/service-calls"
done
pass 'service enablement is deferred until reboot'
for disabled_timer in fstrim.timer paccache.timer; do
    (
        sudo() { return 0; }
        systemctl() {
            if [[ $* == "is-enabled --quiet $disabled_timer" ]]; then return 1; fi
            return 0
        }
        if (services_enable) >"$TMP/failure.out" 2>&1; then fail "disabled $disabled_timer accepted"; fi
    )
    grep -Fq "System unit not enabled: $disabled_timer" "$TMP/failure.out"
done
pass 'disabled maintenance timers are rejected during integration'
(
    systemctl() {
        if [[ $* == 'is-active --quiet systemd-networkd.service' ]]; then return 0; fi
        return 1
    }
    if (services_guard) >"$TMP/failure.out" 2>&1; then fail "conflicting service accepted"; fi
)
grep -q 'Conflicting service: systemd-networkd.service' "$TMP/failure.out"
pass 'conflicting network manager rejected'
grep -Fq 'dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP' dotfiles/hypr/.config/hypr/arch-desktop/services.lua
if grep -Fq -- '--all' dotfiles/hypr/.config/hypr/arch-desktop/services.lua; then fail 'unrestricted session environment import'; fi
pass 'portal environment integration'
# shellcheck source=modules/security.sh
source "$ROOT/modules/security.sh"
security_signature_ok $'PackageRequired\nPackageTrustedOnly\nDatabaseOptional'
expect_failure security_signature_ok 'PackageOptional PackageTrustedOnly'
expect_failure security_signature_ok 'PackageRequired PackageTrustAll'
expect_failure security_signature_ok 'PackageNever'
pass 'trusted package signature policy fixtures'
(
    pacman-conf() {
        case "$*" in
            SigLevel) printf '%s\n' PackageRequired PackageTrustedOnly DatabaseOptional ;;
            --repo-list) printf '%s\n' core extra ;;
            '--repo core SigLevel'|'--repo extra SigLevel') printf '%s\n' PackageRequired PackageTrustedOnly ;;
            *) return 1 ;;
        esac
    }
    security_package_policy
    pacman-conf() {
        case "$*" in
            SigLevel) printf '%s\n' PackageRequired PackageTrustedOnly ;;
            --repo-list) printf '%s\n' core extra ;;
            '--repo core SigLevel') printf '%s\n' PackageRequired PackageTrustedOnly ;;
            '--repo extra SigLevel') printf '%s\n' PackageOptional PackageTrustedOnly ;;
            *) return 1 ;;
        esac
    }
    if (security_package_policy) >"$TMP/failure.out" 2>&1; then fail 'weak repository override accepted'; fi
)
grep -q 'Weak package signature policy: extra' "$TMP/failure.out"
pass 'effective repository signature override rejected'
security_guard_config "$TMP/nonexistent-security" config/security/90-arch-desktop.conf
cp config/security/90-arch-desktop.conf "$TMP/security"
security_guard_config "$TMP/security" config/security/90-arch-desktop.conf
printf 'local settings\n' > "$TMP/security"
if (security_guard_config "$TMP/security" config/security/90-arch-desktop.conf) >"$TMP/failure.out" 2>&1; then fail 'unmanaged security config accepted'; fi
ln -s "$TMP/security" "$TMP/security-link"
if (security_guard_config "$TMP/security-link" config/security/90-arch-desktop.conf) >"$TMP/failure.out" 2>&1; then fail 'symlink accepted'; fi
pass 'security configuration protection'
python3 tests/test-fingerprint.py
python3 tests/test-fingerprint-docked.py
pass 'fingerprint PAM integration, conflict guards, idempotence and recovery'
grep -Fq 'hook input priority filter; policy drop;' config/security/nftables.conf
grep -Fq 'hook forward priority filter; policy drop;' config/security/nftables.conf
grep -Fq 'hook output priority filter; policy accept;' config/security/nftables.conf
grep -Fq 'meta l4proto ipv6-icmp accept' config/security/nftables.conf
if grep -Eq '^[[:space:]]*flush ruleset' config/security/nftables.conf; then fail 'global firewall flush'; fi
pass 'firewall default policy and IPv6 fixtures (static)'
[[ $(security_rules_file vanilla) == "$ROOT/config/security/nftables.conf" ]]
[[ $(security_rules_file personal) == "$ROOT/config/security/nftables-personal.conf" ]]
if (security_rules_file invalid) >"$TMP/failure.out" 2>&1; then fail 'invalid firewall profile accepted'; fi
# Assert that the personal exception is absent in vanilla and limited to a LAN chain.
if grep -Fq 53317 config/security/nftables.conf; then fail 'vanilla exposes LocalSend'; fi
for iface in 'en*' 'eth*' 'wl*'; do
    grep -Fxq "        iifname \"$iface\" jump localsend_lan" config/security/nftables-personal.conf
done
for proto in tcp udp; do
    grep -Fxq "        ip saddr { 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16 } $proto dport 53317 counter accept" config/security/nftables-personal.conf
done
sed -e '/# LocalSend uses standard Ethernet/d' -e '/jump localsend_lan/d' -e '/    chain localsend_lan {/,/^    }/d' config/security/nftables-personal.conf > "$TMP/firewall-base"
cmp -s "$TMP/firewall-base" config/security/nftables.conf
if grep -Fq 'LocalSend: TCP/UDP' "$TMP/plan.out"; then fail 'vanilla plan includes LocalSend exception'; fi
grep -Fq 'LocalSend: TCP/UDP' "$TMP/personal-plan.out"
pass 'personal LocalSend firewall scope and vanilla isolation (static)'
bash tests/test-firewall-live.sh
pass 'live firewall policy and boot dependency guards'
expect_failure bash install.sh --install-security --plan
pass 'security install cannot be combined with plan'
# shellcheck source=modules/greeter.sh
source "$ROOT/modules/greeter.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
(
    sudo_keepalive_start() { :; }
    sudo_keepalive_stop() { :; }
    sudo_forget() { :; }
    workflow_required_packages() { printf 'required:%s\n' "$1"; }
    desktop_install() { printf 'desktop:%s\n' "$1"; }
    apps_install() { printf 'apps:%s\n' "$1"; }
    integration_install() { printf 'integration:%s\n' "$1"; }
    security_install() { printf 'security:%s:%s\n' "$1" "$2"; }
    security_configure_fingerprint() { printf 'fingerprint\n'; }
    workflow_steps
) > "$TMP/stages"
printf '%s\n' 'Stage 1: full Arch upgrade and required package installation.' 'required:vanilla' 'Stage 2: desktop configuration.' 'desktop:prepared' 'Stage 3: applications and reviewed packages.' 'apps:defer-lazyvim' 'Stage 4: hardware, services and security.' 'integration:prepared' 'security:vanilla:prepared' 'fingerprint' > "$TMP/expected-stages"
cmp -s "$TMP/stages" "$TMP/expected-stages"
pass 'combined workflow order and deferred plugin bootstrap'
(
    sudo_keepalive_start() { :; }
    sudo_keepalive_stop() { :; }
    sudo_forget() { :; }
    workflow_required_packages() { printf 'required:%s\n' "$1"; }
    desktop_install() { printf 'desktop:%s\n' "$1"; }
    apps_install() { printf 'apps:%s\n' "$1"; }
    integration_install() { printf 'integration:%s\n' "$1"; }
    security_install() { printf 'security:%s:%s\n' "$1" "$2"; }
    security_configure_fingerprint() { printf 'fingerprint\n'; }
    sudo() { printf '%s\n' "$*"; }
    greeter_repository_version() { printf '1.7.3-1\n'; }
    greeter_version_supported() { [[ $1 == 1.7.3-1 ]]; }
    # This fixture mocks direct pacman calls; sudo is mocked separately.
    # shellcheck disable=SC2032
    pacman() { printf 'noctalia-greeter 1.7.3-1\n'; }
    greeter_prepare_build_dependencies() { :; }
    greeter_install_custom() { printf 'custom-greeter:%s:%s:%s\n' "$1" "$2" "$3"; }
    personal_packages_install() { printf 'personal-packages:%s\n' "$1"; }
    workflow_steps personal
) > "$TMP/personal-stages"
printf '%s\n' 'Stage 1: full Arch upgrade and required package installation.' 'required:personal' 'Stage 2: desktop configuration.' 'desktop:prepared' 'Stage 3: applications and reviewed packages.' 'apps:defer-lazyvim' 'personal-packages:prepared' "-n /usr/bin/python3 -I -B $ROOT/scripts/setup-greetd-keyring.py" 'Stage 4: hardware, services and security.' 'integration:prepared' 'security:personal:prepared' 'custom-greeter:install:prepared:1.7.3-1' "-n /usr/bin/python3 -I -B $ROOT/scripts/install-personal-greeter.py" "-n /usr/bin/noctalia-greeter passwordless-sync enable $(id -un)" 'fingerprint' > "$TMP/expected-personal-stages"
cmp -s "$TMP/personal-stages" "$TMP/expected-personal-stages"
pass 'personal workflow uses prepared packages and preserves configuration ordering'
(
    sudo_keepalive_start() { :; }
    sudo_keepalive_stop() { :; }
    sudo_forget() { :; }
    workflow_required_packages() { printf 'required:%s\n' "$1"; }
    desktop_install() { printf 'desktop:%s\n' "$1"; }
    apps_install() { printf 'apps:%s\n' "$1"; }
    integration_install() { printf 'integration:%s\n' "$1"; }
    security_install() { printf 'security:%s:%s\n' "$1" "$2"; }
    security_configure_fingerprint() { printf 'fingerprint\n'; }
    personal_packages_install() { printf 'personal-packages:%s\n' "$1"; }
    greeter_repository_version() { printf '1.7.4-1\n'; }
    pacman() { [[ $* == '-Q noctalia-greeter' ]] || return 1; printf 'noctalia-greeter 1.7.4-1\n'; }
    greeter_prepare_build_dependencies() { fail 'unexpected build dependency preparation for unsupported greeter'; }
    sudo() { [[ $* == "-n /usr/bin/python3 -I -B $ROOT/scripts/setup-greetd-keyring.py" ]] || fail 'unexpected privileged greeter customization'; }
    greeter_install_custom() { fail 'unexpected custom greeter build'; }
    workflow_steps personal
    # workflow_steps sets this variable in the same fixture subshell.
    # shellcheck disable=SC2031
    [[ $WORKFLOW_GREETER_MODE == official-fallback ]]
    pacman() { printf 'noctalia-greeter 1.7.3-1\n'; }
    if (workflow_steps personal) > "$TMP/fallback-error" 2>&1; then fail 'mismatched installed greeter accepted'; fi
    grep -Fq 'Installed greeter does not match' "$TMP/fallback-error"
    # Called indirectly by the workflow or dependency helper under test.
    # shellcheck disable=SC2317,SC2329
    greeter_repository_version() { return 1; }
    if (workflow_steps personal) > "$TMP/fallback-error" 2>&1; then fail 'failed greeter query accepted'; fi
    grep -Fq 'Cannot determine official greeter version' "$TMP/fallback-error"
    # Called indirectly by the workflow or dependency helper under test.
    # shellcheck disable=SC2317,SC2329
    greeter_repository_version() { printf '\n'; }
    if (workflow_steps personal) > "$TMP/fallback-error" 2>&1; then fail 'empty greeter version accepted'; fi
    grep -Fq 'Invalid official greeter version' "$TMP/fallback-error"
    greeter_repository_version() { printf '1.7.3-1\n'; }
    greeter_prepare_build_dependencies() { return 1; }
    workflow_steps personal
    # workflow_steps sets this variable in the same fixture subshell.
    # shellcheck disable=SC2031
    [[ $WORKFLOW_GREETER_MODE == official-fallback ]]
) > "$TMP/fallback-stages"
grep -Fxq 'security:personal:prepared' "$TMP/fallback-stages"
grep -Fxq 'personal-packages:prepared' "$TMP/fallback-stages"
grep -Fq 'skipping personal greeter appearance' "$TMP/fallback-stages"
pass 'fresh personal workflow falls back only to matching official greeter'
(
    # Called indirectly by the workflow or dependency helper under test.
    # shellcheck disable=SC2317,SC2329
    personal_official_download() { return 1; }
    personal_check_database() { :; }
    # Called indirectly by the workflow or dependency helper under test.
    # shellcheck disable=SC2317,SC2329
    personal_pacman() { fail 'unexpected package write after download failure'; }
    expect_failure greeter_prepare_build_dependencies
    personal_official_download() { :; }
    personal_pacman() { return 1; }
    if (greeter_prepare_build_dependencies) > "$TMP/fallback-error" 2>&1; then fail 'failed build dependency transaction accepted'; fi
    grep -Fq 'Greeter build dependency transaction failed' "$TMP/fallback-error"
)
pass 'greeter build dependency download fallback and fatal write guard'
(
    python3() { printf 'python:%s\n' "${1##*/}"; }
    bash() { printf 'bash:%s:%s%s\n' "${1##*/}" "$2" "${3:+:$3}"; }
    LOG_FILE=''
    workflow_user_setup vanilla
) > "$TMP/vanilla-user-setup"
printf '%s\n' 'python:desktop_preferences.py' 'python:desktop_prompt.py' 'bash:setup-git.sh:--apply' 'python:install-updater.py' > "$TMP/expected-user-setup"
cp "$TMP/expected-user-setup" "$TMP/expected-vanilla-user-setup"
printf '%s\n' 'python:provision-updater-widget.py' >> "$TMP/expected-vanilla-user-setup"
cmp -s "$TMP/vanilla-user-setup" "$TMP/expected-vanilla-user-setup"
(
    python3() { printf 'python:%s\n' "${1##*/}"; }
    bash() { printf 'bash:%s:%s%s\n' "${1##*/}" "$2" "${3:+:$3}"; }
    LOG_FILE=''
    WORKFLOW_GREETER_MODE=custom
    workflow_user_setup personal
) > "$TMP/personal-user-setup"
printf '%s\n' 'python:install-personal-fonts.py' 'python:install-personal-cursor.py' 'Applying personal desktop profile before first login.' 'bash:apply-desktop.sh:--apply:--require-lazyvim' 'python:personal-dotfiles.py' 'python:app-compat.py' 'python:provision-updater-widget.py' >> "$TMP/expected-user-setup"
cmp -s "$TMP/personal-user-setup" "$TMP/expected-user-setup"
(
    python3() { :; }
    bash() { printf '%s\n' "$*"; }
    WORKFLOW_GREETER_MODE=official-fallback
    workflow_user_setup personal
) > "$TMP/fallback-user-setup"
grep -Fq 'apply-desktop.sh --apply --no-greeter-sync --require-lazyvim' "$TMP/fallback-user-setup"
pass 'combined user setup selects personal profile only when requested'
python3 tests/test-personal-cursor.py
pass 'pinned cursor archive extraction and existing theme guards'
python3 tests/test-personal-greeter.py
pass 'personal greeter assets and declarative configuration guards'
bash -n packages/custom/noctalia-greeter/PKGBUILD
(
    cd packages/custom/noctalia-greeter
    # Inspect recipe metadata without executing any packaging code.
    grep -Fxq "pkgver=${GREETER_CUSTOM_VERSION%-*}" PKGBUILD
    grep -Fxq "pkgrel=${GREETER_CUSTOM_VERSION##*-}" PKGBUILD
    mapfile -t sums < <(sed -nE "s/^[[:space:]]*'([a-f0-9]{64})'$/\\1/p" PKGBUILD)
    [[ ${#sums[@]} == 4 ]]
    printf '%s  %s\n' "${sums[1]}" noctalia-greeter-square-corners.patch "${sums[2]}" noctalia-greeter-theme-wallpapers.patch "${sums[3]}" noctalia-greeter-session-theme.patch | sha256sum -c -
)
greeter_version_supported 1.7.3-1
expect_failure greeter_version_supported 1.7.4-1
expect_failure greeter_version_supported 1.7.2-2
greeter_version_supported 1.7.3-2
[[ $(greeter_custom_version 1.7.3-2) == 1.7.3-2.2 ]]
[[ $(greeter_custom_version 1.7.3-12) == 1.7.3-12.2 ]]
expect_failure greeter_version_supported 1.7.3-2.1
expect_failure greeter_version_supported 1:1.7.3-2
expect_failure greeter_version_supported 1.7.3-0
expect_failure greeter_version_supported 1.7.3-02
expect_failure greeter_version_supported '1.7.3-2; echo unsafe'
expect_failure greeter_version_supported "$GREETER_CUSTOM_VERSION"
(
    LOG_FILE=''
    # Called indirectly by greeter_install_custom.
    # shellcheck disable=SC2317,SC2329
    greeter_repository_version() { printf '1.7.4-1\n'; }
    sudo() { fail 'unexpected privileged call for unreviewed greeter'; }
    greeter_install_custom update
    expect_failure greeter_install_custom install
)
pass 'custom greeter recipe integrity and upgrade version guard'
(
    # Called indirectly by the checked repository lookup.
    # shellcheck disable=SC2317,SC2329
    greeter_repository_version() { printf '1.7.4-1\n'; }
    [[ $(greeter_checked_repository_version) == 1.7.4-1 ]]
    greeter_repository_version() { printf '1.7.4-1\n1.7.5-1\n'; }
    if (greeter_checked_repository_version) > "$TMP/greeter-version-error" 2>&1; then fail 'ambiguous greeter version accepted'; fi
    grep -Fq 'Invalid official greeter version' "$TMP/greeter-version-error"
    if (greeter_install_custom update) > "$TMP/greeter-version-error" 2>&1; then fail 'ambiguous greeter version accepted during update'; fi
    grep -Fq 'Invalid official greeter version' "$TMP/greeter-version-error"
    # Called indirectly by greeter_install_custom.
    # shellcheck disable=SC2317,SC2329
    greeter_repository_version() { printf '1.7.4-1\n'; return 1; }
    if (greeter_install_custom update) > "$TMP/greeter-version-error" 2>&1; then fail 'failed greeter query accepted during update'; fi
    grep -Fq 'Cannot determine official greeter version' "$TMP/greeter-version-error"
)
pass 'shared greeter repository version validation'
bash tests/test-greeter-updater.sh
pass 'smart greeter build fingerprints and rebuild decisions'
bash tests/test-greeter-fallback.sh
bash tests/test-noctalia-maintenance.sh
pass 'failed custom greeter rebuild recovery and AUR continuation'
python3 tests/test-arch-news.py
pass 'official news review, acknowledgement and config-file reporting'
python3 tests/test-snapshot-setup.py
pass 'opt-in snapshot layout, boot backup and guarded fstab fixtures'

if (( EUID != 0 )); then
    python3 tests/test-greeter-theme-handoff.py
    pass 'greeter session theme handoff and restart guards'
else
    printf 'SKIP: greeter session handoff tests require a normal user\n'
fi
# Exercise the same pipefail/errexit conditions as the full installer. Never run actual scripts.
# shellcheck disable=SC2016
expect_failure bash -c 'set -Eeuo pipefail; ROOT=$PWD; source modules/common.sh; source modules/workflow.sh; python3() { return 0; }; bash() { if [[ $1 == */apply-desktop.sh ]]; then return 19; fi; }; workflow_user_setup personal | cat; echo SHOULD_NOT_REACH'
if grep -Fq SHOULD_NOT_REACH "$TMP/failure.out"; then fail 'profile failure did not stop combined install'; fi
pass 'profile restoration failure aborts combined installation'

bash tests/test-aur.sh
pass 'Yay bootstrap, allowed targets and transaction failure handling'
python3 tests/test-yay-recovery.py
pass 'Yay source recovery and failure guards'
python3 tests/test-aur-security.py
pass 'AUR authorization boundaries, interactive review and non-caching sudo'
expect_failure bash install.sh --update --plan
expect_failure bash scripts/bootstrap.sh invalid "v$(cat VERSION)" /nonexistent
expect_failure bash scripts/sign-release.sh v1.0.0 0123456789012345678901234567890123456789
pass 'update argument and release signing guards'
acceptance_help=$(bash tests/acceptance.sh --help)
grep -Fq 'Manual acceptance' <<< "$acceptance_help"
expect_failure bash tests/acceptance.sh --invalid
pass 'acceptance helper argument validation'
# Barebones regression: mock every privileged call; never touch /var/backups.
(
    fixture_parent=$TMP/backup-parent
    fixture_owner=0
    fixture_mode=755
    sudo() {
        case "$*" in
            '-n test -L /var/backups') test -L "$fixture_parent" ;;
            '-n test ! -e /var/backups') test ! -e "$fixture_parent" ;;
            '-n test -d /var/backups') test -d "$fixture_parent" ;;
            '-n mkdir -p -m 0755 -- /var/backups') mkdir -p "$fixture_parent" && chmod 755 "$fixture_parent" ;;
            '-n stat -c %u %a -- /var/backups') printf '%s %s\n' "$fixture_owner" "$fixture_mode" ;;
            '-n mktemp -d -- /var/backups/arch-desktop-greetd.XXXXXXXX') mktemp -d "$fixture_parent/arch-desktop-greetd.XXXXXXXX" ;;
            '-n mktemp -d -- /var/backups/arch-desktop-firewall.XXXXXXXX') mktemp -d "$fixture_parent/arch-desktop-firewall.XXXXXXXX" ;;
            *) return 99 ;;
        esac
    }
    [[ ! -e $fixture_parent ]]
    backup=$(create_system_backup greeter)
    [[ -d $backup && $backup == "$fixture_parent/arch-desktop-greetd."* && $(stat -c %a "$backup") == 700 ]]
    backup=$(create_system_backup firewall)
    [[ -d $backup && $backup == "$fixture_parent/arch-desktop-firewall."* ]]
    fixture_mode=777
    if (create_system_backup greeter) > "$TMP/backup-error" 2>&1; then fail 'unsafe greeter backup accepted'; fi
    fixture_mode=755
    fixture_owner=1000
    if (create_system_backup firewall) > "$TMP/backup-error" 2>&1; then fail 'unsafe firewall backup accepted'; fi
    fixture_owner=0
    mv "$fixture_parent" "$fixture_parent.real"
    ln -s "$fixture_parent.real" "$fixture_parent"
    if (create_system_backup greeter) > "$TMP/backup-error" 2>&1; then fail 'unsafe greeter backup accepted'; fi
)
pass 'system backups: missing directory, reuse and unsafe paths'
bash tests/test-package-transactions.sh
pass 'consolidated package transactions, standalone stages and fail-closed prepared mode'
python3 tests/test-pacman-terminal.py
pass 'native Pacman progress streams and exact transaction status logging'
mkdir "$TMP/mock-pacman"
cat > "$TMP/mock-pacman/pacman" <<'MOCK'
#!/usr/bin/env bash
[[ $# == 3 && $1 == -Q && $2 == -- && $3 != "${MISSING_PACKAGE:-}" ]]
MOCK
chmod 755 "$TMP/mock-pacman/pacman"
(
    export PATH="$TMP/mock-pacman:$PATH"
    verify_manifest_packages
    export MISSING_PACKAGE=xdg-utils
    if (verify_manifest_packages) > "$TMP/missing-package" 2>&1; then fail 'missing planned package accepted'; fi
    grep -Fq 'Planned package missing: xdg-utils' "$TMP/missing-package"
)
pass 'complete installation requires all manifest packages'
if ! bash tests/test-personal-packages.sh > "$TMP/personal-packages.out" 2>&1; then
    cat "$TMP/personal-packages.out" >&2
    fail 'personal packages tests'
fi
pass 'personal packages manifest, plan, transaction and failure guards'
bash tests/test-smart-package-updater.sh
pass 'smart package updates, version filtering and AUR metadata fallback'
if command -v lua >/dev/null 2>&1; then
    lua tests/test-appearance.lua "$ROOT/dotfiles/hypr/.config/hypr"
    pass 'personal window appearance and inherited scratchpad styling'
elif command -v texlua >/dev/null 2>&1; then
    texlua tests/test-appearance.lua "$ROOT/dotfiles/hypr/.config/hypr"
    pass 'personal window appearance and inherited scratchpad styling'
else
    printf 'SKIP: Lua interpreter unavailable for personal appearance test\n'
fi
python3 tests/test-migrations.py
pass 'profile-aware package, timer and desktop migrations'
python3 tests/test-updater-safety.py
python3 tests/test-update-summary.py
pass 'restart guidance, pending desktop review and partial results'
python3 tests/test-update-confirmation.py
pass 'interactive full upgrade confirmation and decline guards'
python3 tests/test-unmanaged-aur.py
pass 'additional installed AUR upgrades and read-only detection'
bash tests/test-updater-cli.sh
python3 tests/test-updater-launchers.py
pass 'native updater CLI, read-only checks and launcher ownership'
bash tests/test-archcrafted-menu.sh
pass "ArchCrafted tools menu and standalone migration"
python3 tests/test-doctor.py
pass 'read-only doctor, profiles, diagnostics and JSON output'
python3 tests/test-update-inhibitor.py
pass 'shared update inhibitor, interactive CLI, fail-closed behavior and exit status'
python3 tests/test-repository-updates.py
pass 'GitHub metadata, repository history and deduplicated notifications'
python3 tests/test-updater-widget.py
pass 'Noctalia updater settings, explicit opt-in and recovery'
python3 tests/test-shortcut-picker.py
python3 tests/test-fresh-updater-widget.py
pass 'fresh Noctalia plugin defaults, profile separation and notification timer'
printf '\n%d checks passed.\n' "$passed"
