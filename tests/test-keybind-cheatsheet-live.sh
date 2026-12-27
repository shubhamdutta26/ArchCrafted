#!/usr/bin/env bash
# Run in the graphical session, after reloading the patched configuration.
set -euo pipefail
binds=$(hyprctl binds -j)
printf '%s\n' "$binds" | jq '{total: length, described: ([.[] | select((.description // "") != "")] | length), undescribed: ([.[] | select((.description // "") == "")] | length)}'
printf '%s\n' "$binds" | jq -e '([.[] | select(.modmask == 64 and (.key | ascii_upcase) == "K" and (.submap // "") == "")] | length == 1 and .[0].description == "Show keyboard shortcuts")' >/dev/null
printf '%s\n' "$binds" | jq -e '([.[] | select(.modmask == 72 and (.key | ascii_upcase) == "P" and (.submap // "") == "")] | length == 1 and .[0].description == "Package Manager")' >/dev/null
if [[ ${1:-} == --personal ]]; then
    for description in 'Open Zettlr' 'Copy' 'Toggle centered floating window' 'Focus workspace 10'; do
        printf '%s\n' "$binds" | jq -e --arg d "$description" 'any(.[]; .description == $d)' >/dev/null
    done
    if ! printf '%s\n' "$binds" | jq -e 'all(.[]; (.description // "") != "")' >/dev/null; then
        printf 'FAIL: undescribed active bindings (including any local overrides):\n' >&2
        printf '%s\n' "$binds" | jq -r '.[] | select((.description // "") == "") | [.modmask, .key, .dispatcher] | @tsv' >&2
        exit 1
    fi
fi
printf 'PASS: native cheatsheet binding and expected descriptions are registered.\n'
printf 'Press Super+K, search for Package Manager and close with Esc. Check Super+Space separately.\n'
