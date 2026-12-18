#!/usr/bin/env bash
# The complete offline source-check command used by both maintainers and CI.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$ROOT"

allow_missing=0
case "${1:-}" in
    '') ;;
    --allow-missing-tools) allow_missing=1 ;;
    -h|--help)
        printf '%s\n' 'Usage: bash tests/check.sh [--allow-missing-tools]' \
            'Runs all source fixtures (not native installation or recovery tests).' \
            'Default requires the CI tools; optional flag permits documented skips.'
        exit 0 ;;
    *) printf '%s\n' 'Unknown argument; see --help.' >&2; exit 2 ;;
esac
(( $# <= 1 )) || { printf '%s\n' 'Too many arguments.' >&2; exit 2; }
(( EUID != 0 )) || { printf '%s\n' 'Run as your normal user, not sudo/root.' >&2; exit 2; }

missing=()
for tool in shellcheck lua luac gpg gpgv stow; do
    if ! command -v "$tool" >/dev/null 2>&1; then missing+=("$tool"); fi
done
for tool in git python3 openssl; do
    command -v "$tool" >/dev/null 2>&1 || { printf 'Required tool missing: %s\n' "$tool" >&2; exit 2; }
done
if (( ${#missing[@]} )); then
    printf 'Missing CI tools: %s\n' "${missing[*]}" >&2
    if (( ! allow_missing )); then
        printf '%s\n' 'See docs/START-HERE.md for test-PC tools. No packages were installed.' >&2
        exit 2
    fi
    printf '%s\n' 'Running partial source checks; skipped checks are NOT passes.' >&2
fi

if [[ $(git rev-parse --show-toplevel 2>/dev/null || true) == "$ROOT" ]]; then
    git diff --check
    git diff --cached --check
else
    printf '%s\n' 'Source archive: no Git working tree to inspect.' >&2
fi

# Keep one list here, not separate drifting lists in CI and documentation.
python3 tests/test-docs.py
bash tests/run.sh
bash tests/test-desktop-profile.sh
bash tests/test-desktop-capture.sh
python3 tests/test-desktop-apply.py
python3 tests/test-git-setup.py
python3 tests/test-personal-fonts.py
python3 tests/test-release-layout.py
bash tests/test-r-system-dependencies.sh

if (( ${#missing[@]} )); then
    printf '\nPartial source checks completed; missing tools: %s\n' "${missing[*]}"
else
    printf '\nAll source-check commands completed. Review any reported skips.\n'
fi
printf '%s\n' 'Native acceptance and publishing approvals are separate: docs/RELEASE.md.'
