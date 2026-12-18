#!/usr/bin/env bash
# Private, persistent diagnostics for the multi-stage updater. No package writes.
UPDATE_RUN=''
UPDATE_PHASE=''
UPDATE_OUTCOME=''

update_latest_run() {
    local state=$1 latest path
    latest="$state/update.latest"
    [[ -e $latest || -L $latest ]] || return 2
    [[ -f $latest && ! -L $latest && -O $latest ]] || return 1
    IFS= read -r path < "$latest" || return 1
    [[ $path == "$state"/update.* && ${path#"$state"/update.} =~ ^[A-Za-z0-9]+$ ]] || return 1
    [[ -d $path && ! -L $path && -O $path && -f $path/status && ! -L $path/status ]] || return 1
    printf '%s\n' "$path"
}
update_previous_guard() {
    local state=$1 previous rc=0 status answer
    previous=$(update_latest_run "$state") || rc=$?
    if (( rc == 2 )); then return 0; fi
    (( rc == 0 )) || die 'Invalid previous update record; inspect private state before proceeding.'
    status=$(cat "$previous/status") || die 'Cannot read previous update result.'
    case "$status" in
        complete) ;;
        optional-failures) log "Previous update had optional package failures: $previous" ;;
        running|failed|interrupted)
            log "Previous update was $status. Inspect the stage journal and inventories: $previous"
            log 'The system may already have changed. Resolve errors, verify backups and check package database consistency before retrying.'
            printf 'Type retry to confirm you have reviewed the previous failure: ' >&2
            if ! IFS= read -r answer || [[ $answer != retry ]]; then die 'Update retry not confirmed; no package changes started.'; fi ;;
        *) die 'Unknown previous update result; inspect private state before proceeding.' ;;
    esac
}
update_write_status() {
    # Atomic replacement for observers; the old status remains if writing fails.
    printf '%s\n' "$1" > "$UPDATE_RUN/.status.tmp" &&
        mv -fT -- "$UPDATE_RUN/.status.tmp" "$UPDATE_RUN/status"
}
update_record_start() {
    local profile=$1 mode=$2 state pointer
    state=$(dirname "$LOG_FILE")
    UPDATE_RUN=$(mktemp -d -- "$state/update.XXXXXXXX") || die 'Cannot create update record.'
    printf '%s\n' "$LOG_FILE" > "$UPDATE_RUN/log-path"
    printf '%s\n' "$profile" > "$UPDATE_RUN/profile"
    printf '%s\n' "$mode" > "$UPDATE_RUN/mode"
    cp -- "$ROOT/VERSION" "$UPDATE_RUN/installer-version"
    date -u +'%Y-%m-%dT%H:%M:%SZ' > "$UPDATE_RUN/start.utc"
    printf 'time_utc\tphase\tevent\texit_code\n' > "$UPDATE_RUN/stages.tsv"
    update_write_status running || die 'Cannot initialize update result.'
    pointer=$(mktemp -- "$state/.update-latest.XXXXXXXX") || die 'Cannot create update pointer.'
    if ! printf '%s\n' "$UPDATE_RUN" > "$pointer" || ! mv -fT -- "$pointer" "$state/update.latest"; then
        die 'Cannot publish update record.'
    fi
    log "Update record: $UPDATE_RUN"
}
update_event() {
    local phase=$1 event=$2 code=$3
    printf '%s\t%s\t%s\t%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$phase" "$event" "$code" >> "$UPDATE_RUN/stages.tsv"
}
update_phase_begin() {
    UPDATE_PHASE=$1
    update_event "$UPDATE_PHASE" start '-' || die 'Cannot record update stage; stopping before transaction.'
    log "Update stage: $UPDATE_PHASE"
}
update_phase_done() {
    update_event "$UPDATE_PHASE" complete 0 || die 'Cannot record update stage completion.'
    UPDATE_PHASE=''
}
update_collect_diagnostics() {
    local record=$UPDATE_RUN diff_rc=0 result=$1
    if workflow_inventory "$record" after; then
        if [[ -s $record/before.packages.txt ]]; then
            diff -u "$record/before.packages.txt" "$record/after.packages.txt" > "$record/package-changes.diff" || diff_rc=$?
            if (( diff_rc > 1 )); then printf 'Package inventory comparison failed.\n' >> "$record/diagnostic-warnings.txt"; fi
            # Heuristic, not an assertion that every running process is current.
            awk 'NR==FNR { old[$1]=$2; next }
                 { if (old[$1] != $2 && $1 ~ /^(linux($|-(lts|zen|hardened|rt)$)|linux-firmware|amd-ucode$|intel-ucode$|systemd($|-)|glibc$|mesa($|-)|nvidia|hyprland$|noctalia)/)
                     print $1, (old[$1] == "" ? "not-installed" : old[$1]), "->", $2; delete old[$1] }
                 END { for (p in old) if (p ~ /^(linux($|-(lts|zen|hardened|rt)$)|linux-firmware|amd-ucode$|intel-ucode$|systemd($|-)|glibc$|mesa($|-)|nvidia|hyprland$|noctalia)/)
                     print p, old[p], "-> removed" }' "$record/before.packages.txt" "$record/after.packages.txt" > "$record/reboot-candidates.txt" ||
                printf 'Reboot candidate comparison failed.\n' >> "$record/diagnostic-warnings.txt"
        else
            printf 'Before inventory unavailable; version comparison incomplete.\n' >> "$record/diagnostic-warnings.txt"
        fi
    else
        printf 'After inventory incomplete; inspect package database before retrying.\n' >> "$record/diagnostic-warnings.txt"
    fi
    if [[ -e /var/lib/pacman/db.lck ]]; then
        printf 'Pacman database lock exists; do not remove it or start another package manager.\n' >> "$record/diagnostic-warnings.txt"
    elif [[ $result == failed || $result == interrupted ]]; then
        if ! pacman -Dk > "$record/database-check.txt" 2>&1; then
            printf 'Package database consistency check did not pass; inspect database-check.txt.\n' >> "$record/diagnostic-warnings.txt"
        fi
    fi
    if ! command -v pacdiff >/dev/null || ! pacdiff -o > "$record/pacdiff.txt" 2> "$record/pacdiff.stderr"; then
        printf 'Pacnew/pacsave scan unavailable or incomplete; inspect manually.\n' >> "$record/diagnostic-warnings.txt"
    fi
    if ! systemctl --failed --no-pager --no-legend > "$record/failed-system-units.txt" 2> "$record/failed-system-units.stderr"; then
        printf 'System unit check unavailable or incomplete.\n' >> "$record/diagnostic-warnings.txt"
    fi
    if ! systemctl --user --failed --no-pager --no-legend > "$record/failed-user-units.txt" 2> "$record/failed-user-units.stderr"; then
        printf 'User unit check unavailable or incomplete.\n' >> "$record/diagnostic-warnings.txt"
    fi
    if [[ -s $record/pacdiff.stderr ]]; then printf 'Pacdiff emitted diagnostics; inspect pacdiff.stderr.\n' >> "$record/diagnostic-warnings.txt"; fi
    if [[ -s $record/pacdiff.txt ]]; then log "Configuration files need review: $record/pacdiff.txt"; fi
    if [[ -s $record/failed-system-units.txt || -s $record/failed-user-units.txt ]]; then log "Failed units reported; inspect $record/failed-*-units.txt"; fi
    if [[ -s $record/reboot-candidates.txt ]]; then log "Reboot recommended after resolving failures: $record/reboot-candidates.txt"; fi
    if [[ -s $record/diagnostic-warnings.txt ]]; then log "Diagnostics incomplete; inspect $record/diagnostic-warnings.txt"; fi
}
update_record_finish() {
    # Called by the EXIT trap. Preserve the original required-stage status in
    # the journal; reserve CLI exit 2 for explicitly reported optional failures.
    local raw=$1 result code
    if [[ $raw == 130 || $raw == 143 ]]; then result=interrupted; code=$raw
    elif [[ $raw == 0 && $UPDATE_OUTCOME == complete ]]; then result=complete; code=0
    elif [[ $raw == 2 && $UPDATE_OUTCOME == optional-failures ]]; then result=optional-failures; code=2
    else result=failed; code=1
    fi
    if [[ -n $UPDATE_PHASE ]]; then update_event "$UPDATE_PHASE" "$result" "$raw"; fi
    update_collect_diagnostics "$result"
    if ! date -u +'%Y-%m-%dT%H:%M:%SZ' > "$UPDATE_RUN/end.utc" ||
        ! printf '%s\n' "$raw" > "$UPDATE_RUN/stage-exit-code" ||
        ! printf '%s\n' "$code" > "$UPDATE_RUN/exit-code" ||
        ! update_write_status "$result"; then
        log 'Update result could not be persisted; inspect the journal and system.'
        return 1
    fi
    log "Update result: $result (exit $code). Record: $UPDATE_RUN"
    if [[ $result == failed || $result == interrupted ]]; then
        log 'Some changes or database refreshes may already have occurred. Inspect the record before retrying; no automatic rollback was attempted.'
        if [[ $UPDATE_PHASE == greeter ]]; then
            log 'WARNING: Greeter update failed or was interrupted. Keep your current session open, verify TTY access and follow docs/MAINTENANCE.md#greeter-recovery-from-a-local-tty before logging out or rebooting.'
        fi
    fi
    return "$code"
}
update_status() {
    local state=$1 record rc=0 status
    record=$(update_latest_run "$state") || rc=$?
    if (( rc == 2 )); then printf 'No recorded ArchCrafted update yet.\n'; return 0; fi
    (( rc == 0 )) || { printf 'Invalid update record. Inspect %s.\n' "$state" >&2; return 1; }
    status=$(cat "$record/status") || return 1
    printf 'Latest update: %s\nRecord: %s\n' "$status" "$record"
    if [[ -f $record/stages.tsv ]]; then cat "$record/stages.tsv"; fi
    if [[ -f $record/exit-code ]]; then printf 'Exit code: '; cat "$record/exit-code"; fi
    printf 'Log: '; cat "$record/log-path"
    if [[ $status == running ]]; then printf 'An update may be active, or the process was interrupted before recording its result.\n'; fi
    if [[ -s $record/greeter-stage.txt ]]; then
        printf 'Greeter checkpoint: '; cat "$record/greeter-stage.txt"
        case $(cat "$record/greeter-stage.txt") in
            official-fallback|custom-unchanged|custom-rebuilt) ;;
            *) printf 'Greeter not verified; inspect the stage/log and follow the local TTY recovery guide before logging out.\n' ;;
        esac
    fi
    if [[ -s $record/brave-policy.txt ]]; then
        printf 'Brave managed policy: '; cat "$record/brave-policy.txt"
        if [[ $(cat "$record/brave-policy.txt") != matched ]]; then
            printf 'Policy unchanged; review separately with bash scripts/brave-policy.sh --check.\n'
        fi
    fi
    if [[ -s $record/optional-failures.txt ]]; then printf '\nOptional failures:\n'; cat "$record/optional-failures.txt"; fi
    if [[ -s $record/reboot-candidates.txt ]]; then printf '\nReboot recommended; review %s/reboot-candidates.txt\n' "$record"; fi
    if [[ -s $record/pacdiff.txt ]]; then printf 'Configuration review needed: %s/pacdiff.txt\n' "$record"; fi
    if [[ -s $record/diagnostic-warnings.txt ]]; then printf 'Incomplete diagnostics: %s/diagnostic-warnings.txt\n' "$record"; fi
}
