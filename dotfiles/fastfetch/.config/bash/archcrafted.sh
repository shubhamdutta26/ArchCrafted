# ArchCrafted Fastfetch for interactive Bash.
if [[ $- == *i* ]] && command -v fastfetch >/dev/null 2>&1; then
    if ! type -t ff >/dev/null || [[ ${BASH_ALIASES[ff]:-} == fastfetch ]]; then
        _archcrafted_ff() {
            local config="$HOME/.config/fastfetch/archcrafted.jsonc"
            local logo=arch width=14
            if [[ ! -f $config || ! -r $config ]]; then
                command fastfetch "$@"
                return
            fi
            if [[ ! -t 1 ]]; then width=0; fi
            if [[ ! -t 1 ]] || (( ${COLUMNS:-80} < 68 )); then
                logo=none
            elif (( ${COLUMNS:-80} < 96 )); then
                logo=arch_small
            fi
            command fastfetch --config "$config" --logo "$logo" --key-width "$width" "$@"
        }
        alias ff='_archcrafted_ff'
    fi
fi
