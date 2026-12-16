#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/scripts" "$tmp/profiles/personal/packages" "$tmp/bin"
cp "$root/scripts/r-system-dependencies.sh" "$tmp/scripts/"
cp "$root/profiles/personal/packages/r-system-dependencies.txt" "$tmp/profiles/personal/packages/"
script="$tmp/scripts/r-system-dependencies.sh"
manifest="$tmp/profiles/personal/packages/r-system-dependencies.txt"
cat > "$tmp/bin/pacman" <<'MOCK'
#!/usr/bin/env bash
[[ $# == 3 && $1 == -Q && $2 == -- ]] || exit 99
printf '%s\n' "$3" >> "$CALL_LOG"
[[ $3 != "${MISSING:-}" ]]
MOCK
chmod +x "$tmp/bin/pacman"
export PATH="$tmp/bin:$PATH" CALL_LOG="$tmp/calls"
bash "$script" --plan > "$tmp/plan"
grep -q 'Plan only' "$tmp/plan"
[[ ! -e $CALL_LOG ]]
bash "$script" --check > "$tmp/check"
grep -q '0 missing system targets' "$tmp/check"
if MISSING=libgit2 bash "$script" --check > "$tmp/check"; then exit 1; fi
grep -q '^\[MISSING\] libgit2$' "$tmp/check"
grep -q '1 missing system targets' "$tmp/check"
if bash "$script" --bad >/dev/null 2>&1; then exit 1; fi
if bash "$script" --check --install >/dev/null 2>&1; then exit 1; fi
printf '%s\n' '--overwrite' >> "$manifest"
if bash "$script" --plan >/dev/null 2>&1; then exit 1; fi
cp "$root/profiles/personal/packages/r-system-dependencies.txt" "$manifest"
printf '%s\n' r >> "$manifest"
if bash "$script" --plan >/dev/null 2>&1; then exit 1; fi
printf '%s\n' 'PASS: offline R system plan, local checks, missing targets, invalid CLI, option injection and duplicate rejection.'
