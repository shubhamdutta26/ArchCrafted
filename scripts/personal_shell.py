#!/usr/bin/env python3
"""Personal Bash defaults, managed without replacing unrelated user settings."""
import os
from pathlib import Path
import tempfile

from desktop_prompt import atomic_file, read_file, safe_path, verify_bash

BEGIN = b'# >>> arch-desktop personal shell >>>'
END = b'# <<< arch-desktop personal shell <<<'
BLOCK = BEGIN + b'''
if [[ $- == *i* && -z ${_ARCH_DESKTOP_SHELL_READY:-} ]]; then
    _ARCH_DESKTOP_SHELL_READY=1
    # Keep existing settings; never change non-interactive shells.
    if command -v nvim >/dev/null 2>&1; then
        export EDITOR="${EDITOR:-nvim}" VISUAL="${VISUAL:-nvim}"
    fi
    if ! declare -F _completion_loader >/dev/null && [[ -r /usr/share/bash-completion/bash_completion ]]; then
        source /usr/share/bash-completion/bash_completion
    fi
    if command -v fzf >/dev/null 2>&1 && ! declare -F __fzf_history__ >/dev/null; then
        eval "$(fzf --bash)"
    fi
    if command -v zoxide >/dev/null 2>&1 && ! declare -F z >/dev/null && ! alias z >/dev/null 2>&1; then
        eval "$(zoxide init bash)"
    fi
    if command -v eza >/dev/null 2>&1; then
        type -t ll >/dev/null || alias ll='eza -lh --icons=auto --group-directories-first'
        type -t la >/dev/null || alias la='eza -lah --icons=auto --group-directories-first'
        type -t lt >/dev/null || alias lt='eza --tree --level=2 --icons=auto'
    fi
    if command -v bat >/dev/null 2>&1; then
        type -t bcat >/dev/null || alias bcat='bat'
    fi
    if command -v fastfetch >/dev/null 2>&1; then
        type -t ff >/dev/null || alias ff='fastfetch'
    fi
fi
''' + END + b'\n'


def personal_entry(existing):
    old, mode = existing or (b'', 0o600)
    if BEGIN in old or END in old:
        if old.count(BEGIN) != 1 or old.count(END) != 1 or BLOCK not in old:
            raise ValueError('Modified personal shell managed block; review ~/.bashrc manually.')
        return existing
    return (old + (b'\n' if old and not old.endswith(b'\n') else b'') + b'\n' + BLOCK, mode)


def main():
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user, not sudo.')
    home = Path.home()
    path = safe_path(home, '.bashrc')
    old = read_file(path)
    new = personal_entry(old)
    verify_bash(new)
    if old == new:
        print('Personal shell already configured.')
        return
    state = safe_path(home, '.local/state/arch-desktop')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = Path(tempfile.mkdtemp(prefix='personal-shell-', dir=state))
    if old is None:
        (backup / 'bashrc-was-absent').touch(mode=0o600)
    else:
        atomic_file(backup / 'bashrc', (old[0], 0o600))
    atomic_file(path, new)
    print(f'Personal shell configured. Previous configuration: {backup}')


if __name__ == '__main__':
    main()
