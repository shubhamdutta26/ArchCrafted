#!/usr/bin/env bash
# All package-manager, privileged and build operations are mocked.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/greeter.sh
source "$ROOT/modules/greeter.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
LOG_FILE=''
GREETER_FINGERPRINT_FILE="$TMP/stamp"
cp -a "$ROOT/packages" "$ROOT/profiles" "$ROOT/modules" "$TMP/"
ROOT=$TMP
cat > "$TMP/inventory" <<'PACKAGES'
noctalia-greeter 1.7.3-1.2
base-devel 1-1
git 1-1
meson 1-1
ninja 1-1
gnupg 1-1
nlohmann-json 1-1
stb 1-1
wayland-protocols 1-1
tomlplusplus 1-1
libngtcp2 1.27.0-1
seatd 0.9.3-1
glibc 1-1
libgcc 1-1
brave-bin 1-1
PACKAGES
pactree() {
    [[ $* == '-lu -- noctalia-greeter' ]] || return 1
    case ${TREE_MODE:-yes} in
        no) return 127 ;;
        broken) return 1 ;;
        empty) return 0 ;;
        unrelated) printf '%s\n' brave-bin; return 0 ;;
    esac
    printf '%s\n' noctalia-greeter glibc libgcc libngtcp2 seatd tomlplusplus
}
# Direct pacman calls are mocked here; privileged calls use the separate sudo mock.
# shellcheck disable=SC2032
pacman() {
    [[ $1 == -Q ]] || return 99
    [[ ${INVENTORY_FAILURE:-no} != yes ]] || return 1
    shift
    if (( $# == 0 )); then return 99; fi
    if [[ $1 == -- ]]; then shift; fi
    local target
    for target in "$@"; do
        grep -E "^$target " "$TMP/inventory" || return 1
    done
}
base=$(greeter_build_fingerprint)
[[ $base =~ ^[a-f0-9]{64}$ ]]
base_inputs=$(greeter_build_inputs)
[[ $(greeter_build_fingerprint 1.7.3-2 1.7.3-2.2) != "$base" ]]
grep -Fxq 'reviewed 1.7.3-2 1.7.3-2.2' <<< "$(greeter_build_inputs 1.7.3-2 1.7.3-2.2)"
[[ $(greeter_input_digest "$base_inputs") == "$base" ]]

# The original regression: updating build tools or unrelated applications must
# not change the fingerprint of an already built greeter.
for package in base-devel git meson ninja gnupg brave-bin glibc libgcc; do
    sed -i "s/^$package 1-1$/$package 2-1/" "$TMP/inventory"
    [[ $(greeter_build_fingerprint) == "$base" ]]
    sed -i "s/^$package 2-1$/$package 1-1/" "$TMP/inventory"
done
# Changes to compiled-in inputs still require a build.
for package in "${GREETER_COMPILED_INPUTS[@]}"; do
    sed -i "s/^$package 1-1$/$package 2-1/" "$TMP/inventory"
    [[ $(greeter_build_fingerprint) != "$base" ]]
    sed -i "s/^$package 2-1$/$package 1-1/" "$TMP/inventory"
done
[[ $(greeter_build_fingerprint) == "$base" ]]
for package in "${GREETER_COMPILED_INPUTS[@]}"; do
    [[ $package != tomlplusplus ]] || continue
    grep -Fxq "$package" "$ROOT/profiles/personal/packages/greeter-build.txt"
done
printf '\n# fixture comment\n' >> "$ROOT/modules/greeter.sh"
printf '\n# fixture comment\n' >> "$ROOT/profiles/personal/packages/greeter-build.txt"
[[ $(greeter_build_fingerprint) == "$base" ]]
printf '\n# fixture change\n' >> "$ROOT/packages/custom/noctalia-greeter/noctalia-greeter-square-corners.patch"
[[ $(greeter_build_fingerprint) != "$base" ]]
base=$(greeter_build_fingerprint)
base_inputs=$(greeter_build_inputs)
printf '\n# fixture recipe change\n' >> "$ROOT/packages/custom/noctalia-greeter/PKGBUILD"
[[ $(greeter_build_fingerprint) != "$base" ]]
# An incomplete dependency inventory must not authorize a skip.
for mode in no broken empty unrelated; do
    if TREE_MODE=$mode greeter_build_fingerprint >/dev/null 2>&1; then exit 1; fi
done
sed -i '/^stb /d' "$TMP/inventory"
if greeter_build_fingerprint >/dev/null 2>&1; then exit 1; fi
printf '%s\n' 'stb 1-1' >> "$TMP/inventory"
if INVENTORY_FAILURE=yes greeter_build_fingerprint >/dev/null 2>&1; then exit 1; fi
printf '%s\n' 'PASS: build tool and unrelated changes skipped; tracked runtime, compiled input, recipe and inventory guards'

# Mock root ownership while using real isolated files for atomic record tests.
# shellcheck disable=SC2317,SC2329
sudo() {
    [[ $1 == -n ]] || return 99
    shift
    case "$1" in
        test) shift; [[ ${*: -1} == "$TMP/"* ]] || return 99; test "$@" ;;
        stat) printf '%s:%s\n' "${STAMP_OWNER:-0:0}" "$(stat -c %a -- "$GREETER_FINGERPRINT_FILE")" ;;
        cat) [[ ${*: -1} == "$GREETER_FINGERPRINT_FILE" ]] || return 99; cat "$GREETER_FINGERPRINT_FILE" ;;
        mktemp) mktemp "$TMP/new.XXXXXXXX" ;;
        tee) [[ $2 == "$TMP/new."* ]] || return 99; tee "$2" ;;
        chown) : ;; # Fixtures must also run as a normal user.
        chmod) [[ ${*: -1} == "$TMP/new."* ]] || return 99; chmod 600 -- "${@: -1}" ;;
        mv) [[ $4 == "$TMP/new."* && $5 == "$GREETER_FINGERPRINT_FILE" ]] || return 99; mv -T -- "$4" "$5" ;;
        rm) [[ ${*: -1} == "$TMP/"* ]] || return 99; rm -f -- "${@: -1}" ;;
        env) [[ $* == 'env LC_ALL=C pacman -Qkk -- noctalia-greeter' ]] || return 99; printf 'noctalia-greeter: 33 total files, %s altered files\n' "${ALTERED:-0}"; return "${INTEGRITY_STATUS:-0}" ;;
        pacman) printf '%s\n' "$*" >> "$TMP/build-calls"; die 'fixture reached build dependency transaction' ;;
        *) return 99 ;;
    esac
}
record=$(printf '%s\n%s\n' "$base" "$base_inputs")
if greeter_fingerprint_matches "$record" >/dev/null; then exit 1; fi
# A legacy record must not authorize a skip or be reissued as a new record.
if greeter_record_fingerprint "$base"; then exit 1; fi
printf '%s\n' "$base" > "$GREETER_FINGERPRINT_FILE"
chmod 600 "$GREETER_FINGERPRINT_FILE"
if greeter_fingerprint_matches "$record" > "$TMP/result"; then exit 1; fi
grep -Fq 'legacy or invalid format' "$TMP/result"
printf '%s\n' "${record/fingerprint-v3/fingerprint-v2}" > "$GREETER_FINGERPRINT_FILE"
if greeter_fingerprint_matches "$record" > "$TMP/result"; then exit 1; fi
grep -Fq 'legacy or invalid format' "$TMP/result"
greeter_record_fingerprint "$record"
greeter_fingerprint_matches "$record"
[[ $(cat "$GREETER_FINGERPRINT_FILE") == "$record" ]]
# The detailed record reports exact changed package versions, while a changed
# executable stamp with unchanged inputs gets its own message.
changed_inputs=${base_inputs/package stb 1-1/package stb 2-1}
changed_record=$(printf '%s\n%s\n' "$base" "$changed_inputs")
if greeter_fingerprint_matches "$changed_record" > "$TMP/result"; then exit 1; fi
grep -Fq -- '-package stb 1-1' "$TMP/result"
grep -Fq -- '+package stb 2-1' "$TMP/result"
changed_record=$(printf '%064d\n%s\n' 1 "$base_inputs")
if greeter_fingerprint_matches "$changed_record" > "$TMP/result"; then exit 1; fi
grep -Fq 'installed executable fingerprint changed' "$TMP/result"
chmod 644 "$GREETER_FINGERPRINT_FILE"
if greeter_fingerprint_matches "$record" >/dev/null; then exit 1; fi
chmod 600 "$GREETER_FINGERPRINT_FILE"
STAMP_OWNER=1000:1000
if greeter_fingerprint_matches "$record" >/dev/null; then exit 1; fi
STAMP_OWNER=0:0
mv "$GREETER_FINGERPRINT_FILE" "$TMP/real"
ln -s "$TMP/real" "$GREETER_FINGERPRINT_FILE"
if greeter_fingerprint_matches "$record" >/dev/null || greeter_record_fingerprint "$record"; then exit 1; fi
rm "$GREETER_FINGERPRINT_FILE"
# Exercise the real package integrity predicate.
greeter_package_intact >/dev/null
ALTERED=1
if greeter_package_intact >/dev/null; then exit 1; fi
ALTERED=0
INTEGRITY_STATUS=1
if greeter_package_intact >/dev/null 2>&1; then exit 1; fi
INTEGRITY_STATUS=0
printf '%s\n' 'PASS: root-owned atomic stamp, missing/unsafe record and altered package checks'

# Exercise the actual skip/rebuild decision with the real input snapshot, record
# matching and integrity checks. Only executable hashing and system calls are
# mocked; the sudo pacman mock stops before the first build transaction.
# shellcheck disable=SC2317,SC2329
greeter_repository_version() { printf '%s\n' "${REPO_VERSION:-$GREETER_BASE_VERSION}"; }
personal_official_download() { :; }
vercmp() { printf '%s\n' "${COMPARISON:-0}"; }
greeter_installed_stamp() {
    [[ ${STAMP_FAILURE:-no} != yes ]] || return 1
    printf '%s\n' "${BINARY_STAMP:-$1}"
}
record=$(greeter_installed_record "$(greeter_build_inputs)")
greeter_record_fingerprint "$record"
: > "$TMP/build-calls"
greeter_relocations() {
    printf '%s\n' "$1" >> "$TMP/checked"
    printf '%s\n' 'libc.so.6 => /usr/lib/libc.so.6 (0x1234)'
    if [[ $1 == /usr/bin/noctalia-greeter-compositor ]]; then
        case ${LINK_MODE:-ok} in
            missing) echo 'libseat.so.1 => not found' ;;
            symbol) echo 'undefined symbol: seat_open' >&2 ;;
            version) echo 'version LIB_2 not found' >&2 ;;
            failed) return 1 ;;
        esac
    fi
}
# Reproduce both runtime upgrades from the December 28 update.
sed -i 's/libngtcp2 1.27.0-1/libngtcp2 1.27.1-1/;s/seatd 0.9.3-1/seatd 0.9.3-2/' "$TMP/inventory"
greeter_update > "$TMP/result"
grep -Fq 'skipping rebuild' "$TMP/result"
[[ ! -s $TMP/build-calls && $(sort -u "$TMP/checked" | wc -l) == 3 ]]
for mode in missing symbol version failed; do
    if (LINK_MODE=$mode; greeter_update) > "$TMP/result" 2>&1; then exit 1; fi
    grep -Fq 'runtime linkage check failed for /usr/bin/noctalia-greeter-compositor' "$TMP/result"
    grep -Fq 'fixture reached build dependency transaction' "$TMP/result"
done
: > "$TMP/build-calls"
printf '%s\n' 'PASS: libngtcp2 and seatd update skip, unresolved libraries, symbols, versions and failed probes'
# Test the exact Meson update that caused unnecessary compilation.
sed -i 's/^meson 1-1$/meson 2-1/' "$TMP/inventory"
greeter_update > "$TMP/result"
grep -Fq 'skipping rebuild' "$TMP/result"
[[ ! -s $TMP/build-calls ]]
for scenario in missing changed binary damaged inventory executable legacy version; do
    greeter_record_fingerprint "$record"
    (
        case "$scenario" in
            missing) rm "$GREETER_FINGERPRINT_FILE" ;;
            changed) sed -i 's/^stb 1-1$/stb 2-1/' "$TMP/inventory" ;;
            binary) BINARY_STAMP=$(printf '%064d' 2) ;;
            damaged) ALTERED=1 ;;
            inventory) TREE_MODE=broken ;;
            executable) STAMP_FAILURE=yes ;;
            legacy) printf '%s\n' "$base" > "$GREETER_FINGERPRINT_FILE" ;;
            version) sed -i "s/^noctalia-greeter .*/noctalia-greeter $GREETER_BASE_VERSION/" "$TMP/inventory" ;;
        esac
        greeter_install_custom update
    ) > "$TMP/result" 2>&1 && exit 1
    case "$scenario" in
        missing) reason='verified fingerprint is missing or unsafe' ;;
        changed) reason='tracked dependency versions changed' ;;
        binary) reason='installed executable fingerprint changed' ;;
        damaged) reason='package integrity check failed' ;;
        inventory) reason='tracked dependency inventory unavailable' ;;
        executable) reason='installed executable fingerprint unavailable' ;;
        legacy) reason='legacy or invalid format' ;;
        version) reason='does not match reviewed custom version' ;;
    esac
    grep -Fq "$reason" "$TMP/result"
    grep -Fq 'rebuilding' "$TMP/result"
    grep -Fq 'fixture reached build dependency transaction' "$TMP/result"
    # File mutations in a subshell persist; reset for the next scenario.
    sed -i 's/^stb 2-1$/stb 1-1/' "$TMP/inventory"
    sed -i "s/^noctalia-greeter .*/noctalia-greeter $GREETER_CUSTOM_VERSION/" "$TMP/inventory"
done
[[ $(wc -l < "$TMP/build-calls") == 8 ]]
: > "$TMP/build-calls"
if (greeter_install_custom update force) > "$TMP/result" 2>&1; then exit 1; fi
grep -Fq 'explicitly requested' "$TMP/result"
grep -Fq 'fixture reached build dependency transaction' "$TMP/result"
[[ $(wc -l < "$TMP/build-calls") == 1 ]]
: > "$TMP/build-calls"
REPO_VERSION=1.7.4-1 greeter_update force > "$TMP/result"
grep -Fq 'retaining the official upgrade' "$TMP/result"
[[ ! -s $TMP/build-calls ]]
if (COMPARISON=-1; greeter_install_custom update force) > "$TMP/result" 2>&1; then exit 1; fi
grep -Fq 'Refusing greeter downgrade' "$TMP/result"
[[ ! -s $TMP/build-calls ]]
(
    REPO_VERSION=1.7.3-2
    sed -i 's/^noctalia-greeter .*/noctalia-greeter 1.7.3-2.2/' "$TMP/inventory"
    greeter_record_fingerprint "$(greeter_installed_record "$(greeter_build_inputs 1.7.3-2 1.7.3-2.2)")"
    greeter_update > "$TMP/result"
    grep -Fq 'Reviewed personal greeter 1.7.3-2.2 is current; skipping rebuild.' "$TMP/result"
    [[ ! -s $TMP/build-calls ]]
    greeter_record_fingerprint "$record"
    if greeter_install_custom update > "$TMP/result" 2>&1; then exit 1; fi
    grep -Fq 'tracked dependency versions changed' "$TMP/result"
    grep -Fq 'fixture reached build dependency transaction' "$TMP/result"
)
printf '%s\n' 'PASS: Meson update skip, explained rebuild triggers, unsupported upstream and downgrade guard'
