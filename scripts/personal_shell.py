#!/usr/bin/env python3
"""Personal Bash defaults, managed without replacing unrelated user settings."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

from desktop_prompt import atomic_file, external_bashrc, read_file, safe_path, verify_bash

BEGIN = b'# >>> arch-desktop personal shell >>>'
END = b'# <<< arch-desktop personal shell <<<'
LEGACY_BLOCK = BEGIN + b'''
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

# The exact previous managed blocks are retained only for safe migration.
NAVIGATION_BLOCK = BEGIN + b'''
if [[ $- == *i* && -z ${_ARCH_DESKTOP_SHELL_READY:-} ]]; then
    _ARCH_DESKTOP_SHELL_READY=1
    # Apply personal interactive defaults; never change non-interactive shells.
    if command -v nvim >/dev/null 2>&1; then
        export EDITOR="${EDITOR:-nvim}" VISUAL="${VISUAL:-nvim}"
    fi
    if ! declare -F _completion_loader >/dev/null && [[ -r /usr/share/bash-completion/bash_completion ]]; then
        source /usr/share/bash-completion/bash_completion
    fi
    if command -v fzf >/dev/null 2>&1 && ! declare -F __fzf_history__ >/dev/null; then
        eval "$(fzf --bash)"
    fi
    if command -v zoxide >/dev/null 2>&1 && ! declare -F __zoxide_z >/dev/null && ! declare -F cd >/dev/null && ! alias cd >/dev/null 2>&1 && ! declare -F z >/dev/null && ! alias z >/dev/null 2>&1; then
        eval "$(zoxide init bash --cmd cd)"
        type -t z >/dev/null || alias z='cd'
        type -t zi >/dev/null || alias zi='cdi'
    fi
    if command -v bat >/dev/null 2>&1; then
        type -t bcat >/dev/null || alias bcat='bat'
    fi
    if command -v fastfetch >/dev/null 2>&1; then
        type -t ff >/dev/null || alias ff='fastfetch'
    fi
fi
# Reapply these requested aliases even when an existing .bashrc is re-sourced.
if [[ $- == *i* ]] && command -v eza >/dev/null 2>&1; then
    alias ls='eza --icons=auto --group-directories-first'
    alias ll='ls -l'
    alias la='ls -la'
    type -t lt >/dev/null || alias lt='eza --tree --level=2 --icons=auto'
fi
''' + END + b'\n'


# Use one long-listing implementation for the familiar ls spellings.
LONG_LISTING_BLOCK = NAVIGATION_BLOCK.replace(
    b"    alias ls='eza --icons=auto --group-directories-first'\n"
    b"    alias ll='ls -l'\n"
    b"    alias la='ls -la'\n",
    b'''    _arch_desktop_ls() {
        case "${1:-}" in
            -l|--long) shift ;;
            -la|-al) shift; set -- -a "$@" ;;
        esac
        command eza --icons=auto --group-directories-first -l "$@"
    }
    alias ls='_arch_desktop_ls'
    alias ll='ls'
    alias la='ls -a'
''',
)


# Match cat and bcat on interactive sessions only; do not modify scripts.
CAT_BLOCK = LONG_LISTING_BLOCK.replace(
    b"    if command -v bat >/dev/null 2>&1; then\n"
    b"        type -t bcat >/dev/null || alias bcat='bat'\n"
    b"    fi\n", b"",
).replace(
    END,
    b"if [[ $- == *i* ]] && command -v bat >/dev/null 2>&1; then\n"
    b"    alias cat='bat'\n"
    b"    alias bcat='bat'\n"
    b"fi\n" + END,
)


# Historical wrapper block, recognized only for safe migration.
FORMAT_BLOCK = CAT_BLOCK.replace(
    END,
    b'''if [[ $- == *i* ]] && command -v nvim >/dev/null 2>&1; then
    if ! declare -F nvim >/dev/null && ! alias nvim >/dev/null 2>&1; then
        function nvim {
            local args=() quarto_type="" arg parse_options=1
            for arg in "$@"; do
                if (( parse_options )); then
                    case "$arg" in
                        --revealjs) quarto_type="revealjs"; continue ;;
                        --typst) quarto_type="typst"; continue ;;
                        --) parse_options=0 ;;
                    esac
                fi
                args+=("$arg")
            done
            if [[ -n "$quarto_type" ]]; then
                QUARTO_TYPE="$quarto_type" command nvim "${args[@]}"
            else
                command nvim "${args[@]}"
            fi
        }
    fi
fi
''' + END,
)


# Source portable settings from the separate Stow repository, then local settings.
PORTABLE_BLOCK = CAT_BLOCK.replace(
    END,
    b'''if [[ $- == *i* ]]; then
    # Portable dotfiles (optional). Personal identity belongs in local.sh.
    [[ ! -r "$HOME/.config/bash/personal.sh" ]] || source "$HOME/.config/bash/personal.sh"
    [[ ! -r "$HOME/.config/bash/local.sh" ]] || source "$HOME/.config/bash/local.sh"
fi
''' + END,
)


# External dotfiles need only a guarded source line. Keep personal overrides last.
FF_HOOK = b'[[ ! -r "$HOME/.config/bash/archcrafted.sh" ]] || source "$HOME/.config/bash/archcrafted.sh"'
BLOCK = PORTABLE_BLOCK.replace(
    b'    # Portable dotfiles',
    b'    ' + FF_HOOK + b'\n    # Portable dotfiles',
)

# Identify the exact temporary inline wrapper without embedding a second copy.
OLD_FF_DIGEST = "9e7e5a843ea8be99788bf3dbef169ca93400b1efdf596f02d00223066868e355"

def fastfetch_entry(existing):
    content, mode = existing
    start = b'# >>> archcrafted fastfetch >>>'
    end = b'# <<< archcrafted fastfetch <<<'
    if start in content or end in content:
        prefix, marker, tail = content.partition(start)
        if (content.count(start) != 1 or content.count(end) != 1 or FF_HOOK in content
                or hashlib.sha256(marker + tail).hexdigest() != OLD_FF_DIGEST):
            raise ValueError('Modified Fastfetch block. Review ~/.bashrc manually.')
        return prefix + FF_HOOK + b'\n', mode
    if FF_HOOK in content.splitlines() or BLOCK in content:
        return existing
    return content + b'\n' + FF_HOOK + b'\n', mode


def linked_bashrc(home):
    link = home / '.bashrc'
    if not link.is_symlink() or link.lstat().st_uid != os.getuid():
        raise ValueError('Expected a user-owned ~/.bashrc symlink.')
    target = link.resolve(strict=True)
    if not target.is_relative_to(home) or not target.is_file() or target.stat().st_nlink != 1:
        raise ValueError('Expected a regular, unshared Bash file inside your home.')
    return safe_path(home, target.relative_to(home))


def personal_entry(existing):
    old, mode = existing or (b'', 0o600)
    if BEGIN in old or END in old:
        if old.count(BEGIN) == 1 and old.count(END) == 1:
            if BLOCK in old:
                return existing
            for previous in (LEGACY_BLOCK, NAVIGATION_BLOCK, LONG_LISTING_BLOCK, CAT_BLOCK, FORMAT_BLOCK, PORTABLE_BLOCK):
                if previous in old:
                    return (old.replace(previous, BLOCK, 1), mode)
        raise ValueError('Modified personal shell managed block; review ~/.bashrc manually.')
    return (old + (b'\n' if old and not old.endswith(b'\n') else b'') + b'\n' + BLOCK, mode)


def main():
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user, not sudo.')
    home = Path.home()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linked-fastfetch', action='store_true',
                        help='Back up and add only ff to the linked Bash source under HOME.')
    args = parser.parse_args()
    if not args.linked_fastfetch and external_bashrc(home):
        print('Leaving linked ~/.bashrc to personal dotfiles. See docs/BASH-STOW.md.')
        return
    if args.linked_fastfetch and not (home / '.config/bash/archcrafted.sh').is_file():
        parser.error('Stow the fastfetch package first. Missing ~/.config/bash/archcrafted.sh')
    path = linked_bashrc(home) if args.linked_fastfetch else safe_path(home, '.bashrc')
    old = read_file(path)
    new = fastfetch_entry(old) if args.linked_fastfetch else personal_entry(old)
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
    if args.linked_fastfetch:
        if linked_bashrc(home) != path or read_file(path) != old:
            raise ValueError('Bash configuration changed during installation.')
        print(f'Updating linked Bash source: {path}')
    atomic_file(path, new)
    print(f'Personal shell configured. Previous configuration: {backup}')


if __name__ == '__main__':
    main()
