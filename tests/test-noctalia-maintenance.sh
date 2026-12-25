#!/usr/bin/env bash
# shellcheck disable=SC2317,SC2329
# No compositor, network access, package writes or sudo. Exercise the real
# optional Noctalia stage, including its exact timeout/IPC arguments.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
LOG_FILE="$TMP/log"
TRACE="$TMP/trace"
export WAYLAND_DISPLAY=wayland-fixture
mkdir "$TMP/bin"
printf '#!/bin/sh\nexit 99\n' > "$TMP/bin/noctalia"
chmod +x "$TMP/bin/noctalia"
export PATH="$TMP/bin:$PATH"
sudo() {
    [[ $* == '-k' ]] || return 99
    printf 'sudo-forget\n' >> "$TRACE"
    [[ ${SCENARIO:-} != sudo-failure ]]
}
timeout() {
    printf '%s\n' "$*" >> "$TRACE"
    case "$*" in
        '--kill-after=5s 60s noctalia config validate') [[ ${SCENARIO:-} != invalid ]] ;;
        '--kill-after=5s 10s noctalia msg status') [[ ${SCENARIO:-} != offline ]] ;;
        '--kill-after=5s 120s noctalia msg plugins update official') [[ ${SCENARIO:-} != official-failure ]] ;;
        '--kill-after=5s 120s noctalia msg plugins update community') [[ ${SCENARIO:-} != community-failure ]] ;;
        *) return 99 ;;
    esac
}
expect_trace() {
    printf '%s\n' "$@" > "$TMP/expected"
    diff -u "$TMP/expected" "$TRACE"
    : > "$TRACE"
}
validate='--kill-after=5s 60s noctalia config validate'
status='--kill-after=5s 10s noctalia msg status'
official='--kill-after=5s 120s noctalia msg plugins update official'
community='--kill-after=5s 120s noctalia msg plugins update community'
workflow_noctalia_maintenance false
expect_trace "$validate" "$status" sudo-forget "$official"
workflow_noctalia_maintenance true
expect_trace "$validate" "$status" sudo-forget "$official" "$community"
WAYLAND_DISPLAY='' workflow_noctalia_maintenance true
expect_trace "$validate"
SCENARIO=invalid workflow_noctalia_maintenance true
expect_trace "$validate"
grep -Fq 'configuration validation failed' "$LOG_FILE"
SCENARIO=offline workflow_noctalia_maintenance true
expect_trace "$validate" "$status"
SCENARIO=sudo-failure workflow_noctalia_maintenance true
expect_trace "$validate" "$status" sudo-forget
SCENARIO=official-failure workflow_noctalia_maintenance true
expect_trace "$validate" "$status" sudo-forget "$official" "$community"
grep -Fq 'official plugin update failed' "$LOG_FILE"
SCENARIO=community-failure workflow_noctalia_maintenance true
expect_trace "$validate" "$status" sudo-forget "$official" "$community"
grep -Fq 'community plugin update failed' "$LOG_FILE"
(
    mkdir "$TMP/no-noctalia"
    ln -s "$(command -v date)" "$TMP/no-noctalia/date"
    PATH="$TMP/no-noctalia" workflow_noctalia_maintenance true
)
[[ ! -s $TRACE ]]
grep -Fq 'Noctalia command unavailable' "$LOG_FILE"
echo 'PASS: Noctalia validation, session gate, opt-in community, nonfatal errors and no shell restart'
