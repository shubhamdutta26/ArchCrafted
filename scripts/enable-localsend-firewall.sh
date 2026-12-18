#!/usr/bin/env bash
# Backward-compatible entry point; the reversible helper now checks ownership,
# validates exact live rules, asks for consent and preserves foreign tables.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
(( $# == 0 )) || { echo 'Usage: bash scripts/enable-localsend-firewall.sh' >&2; exit 2; }
exec bash "$ROOT/scripts/localsend-firewall.sh" --enable
