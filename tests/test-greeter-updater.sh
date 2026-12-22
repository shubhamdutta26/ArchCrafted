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
base-devel 1-2
git 2-1
meson 1-1
glibc 2-1
libgcc 1-1
brave-bin 1-1
PACKAGES
pactree() {
    [[ $* == '-lu -- noctalia-greeter' ]] || return 1
    case ${TREE_MODE:-yes} in
        no) return 127 ;;
        broken) return 1 ;;
        empty) return 0 ;;
    esac
    printf '%s\n' noctalia-greeter glibc libgcc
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
base=$(greeter_build_fingerprint meson)
[[ $base =~ ^[a-f0-9]{64}$ ]]
sed -i 's/brave-bin 1-1/brave-bin 2-1/' "$TMP/inventory"
[[ $(greeter_build_fingerprint meson) == "$base" ]]
sed -i 's/glibc 2-1/glibc 3-1/' "$TMP/inventory"
[[ $(greeter_build_fingerprint meson) != "$base" ]]
sed -i 's/glibc 3-1/glibc 2-1/' "$TMP/inventory"
[[ $(greeter_build_fingerprint meson) == "$base" ]]
printf '\n# fixture change\n' >> "$ROOT/packages/custom/noctalia-greeter/noctalia-greeter-square-corners.patch"
[[ $(greeter_build_fingerprint meson) != "$base" ]]
# An incomplete dependency inventory must not authorize a skip.
for mode in no broken empty; do
    if TREE_MODE=$mode greeter_build_fingerprint meson >/dev/null 2>&1; then exit 1; fi
done
if greeter_dependency_inventory absent-tool >/dev/null 2>&1; then exit 1; fi
if INVENTORY_FAILURE=yes greeter_build_fingerprint meson >/dev/null 2>&1; then exit 1; fi
printf '%s\n' 'PASS: recipe, runtime dependency, unrelated package and fail-closed inventory fingerprints'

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
        *) return 99 ;;
    esac
}
if greeter_fingerprint_matches "$base"; then exit 1; fi
greeter_record_fingerprint "$base"
# The real function was sourced above; only the later decision fixture replaces it.
# shellcheck disable=SC2218
greeter_fingerprint_matches "$base"
chmod 644 "$GREETER_FINGERPRINT_FILE"
if greeter_fingerprint_matches "$base"; then exit 1; fi
chmod 600 "$GREETER_FINGERPRINT_FILE"
STAMP_OWNER=1000:1000
if greeter_fingerprint_matches "$base"; then exit 1; fi
STAMP_OWNER=0:0
mv "$GREETER_FINGERPRINT_FILE" "$TMP/real"
ln -s "$TMP/real" "$GREETER_FINGERPRINT_FILE"
if greeter_fingerprint_matches "$base" || greeter_record_fingerprint "$base"; then exit 1; fi
rm "$GREETER_FINGERPRINT_FILE"
# Exercise the sourced implementation before the later mock is installed.
# shellcheck disable=SC2218
greeter_package_intact >/dev/null
ALTERED=1
if greeter_package_intact >/dev/null; then exit 1; fi
ALTERED=0
INTEGRITY_STATUS=1
if greeter_package_intact >/dev/null 2>&1; then exit 1; fi
INTEGRITY_STATUS=0
printf '%s\n' 'PASS: root-owned atomic stamp, missing/unsafe record and altered package checks'

# Exercise actual skip/rebuild decision. Stop at the first build-dependency
# transaction; never run makepkg, systemd-run, or an actual package write.
# shellcheck disable=SC2317,SC2329
greeter_repository_version() { printf '%s\n' "${REPO_VERSION:-$GREETER_BASE_VERSION}"; }
vercmp() { printf '%s\n' "${COMPARISON:-0}"; }
greeter_installed_stamp() { printf '%s\n' "${BINARY_STAMP:-$1}"; }
greeter_build_fingerprint() { printf '%s\n' "${INPUT_STAMP:-$base}"; }
greeter_fingerprint_matches() { [[ ${MATCH:-yes} == yes && $1 == "$base" ]]; }
greeter_package_intact() { [[ ${INTACT:-yes} == yes ]]; }
sudo() { printf '%s\n' "$*" >> "$TMP/build-calls"; die 'fixture reached build dependency transaction'; }
: > "$TMP/build-calls"
greeter_install_custom update > "$TMP/result"
grep -Fq 'skipping rebuild' "$TMP/result"
[[ ! -s $TMP/build-calls ]]
for scenario in missing changed binary damaged; do
    (
        case "$scenario" in
            missing) MATCH=no ;;
            changed) INPUT_STAMP=$(printf '%064d' 1) ;;
            binary) BINARY_STAMP=$(printf '%064d' 2) ;;
            damaged) INTACT=no ;;
        esac
        greeter_install_custom update
    ) > "$TMP/result" 2>&1 && exit 1
    grep -Fq 'rebuilding' "$TMP/result"
    grep -Fq 'fixture reached build dependency transaction' "$TMP/result"
done
[[ $(wc -l < "$TMP/build-calls") == 4 ]]
: > "$TMP/build-calls"
if (greeter_install_custom update force) > "$TMP/result" 2>&1; then exit 1; fi
grep -Fq 'fixture reached build dependency transaction' "$TMP/result"
[[ $(wc -l < "$TMP/build-calls") == 1 ]]
: > "$TMP/build-calls"
REPO_VERSION=1.7.4-1 greeter_install_custom update force > "$TMP/result"
grep -Fq 'retaining the official upgrade' "$TMP/result"
[[ ! -s $TMP/build-calls ]]
if (COMPARISON=-1; greeter_install_custom update force) > "$TMP/result" 2>&1; then exit 1; fi
grep -Fq 'Refusing greeter downgrade' "$TMP/result"
[[ ! -s $TMP/build-calls ]]
printf '%s\n' 'PASS: unchanged skip, rebuild triggers, unsupported upstream and downgrade guard'
