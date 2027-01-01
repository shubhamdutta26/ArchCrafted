#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp" PATH="$tmp/.local/bin:/usr/bin:/bin"
unset XDG_CONFIG_HOME XDG_DATA_HOME
bin=$HOME/.local/bin
lua=$HOME/.config/hypr
keys=$lua/personal/keybindings.lua
apps=$HOME/.local/share/applications
mkdir -p "$bin" "$lua/personal" "$apps"
source_file=scripts/archcrafted-menu.py
tracked=dotfiles/hypr/.config/hypr/personal/keybindings.lua
sed '/ArchCrafted tools/d' "$tracked" > "$keys"
printf '%s\n' '-- existing config' > "$lua/hyprland.lua"
# shellcheck disable=SC2016
printf '%s\n' '#!/bin/bash' 'cat >/dev/null; echo "$PICK"' > "$bin/noctalia"
# shellcheck disable=SC2016
printf '%s\n' '#!/bin/bash' 'echo "$@" > "$HOME/selected"' > "$bin/kitty"
printf '%s\n' '#!/bin/bash' 'exit 1' > "$bin/archcrafted-update"
cat > "$bin/hyprctl" <<'EOF'
#!/usr/bin/env bash
case ${2:-} in
configerrors) echo '[""]' ;;
binds)
    printf '[{"key":"A","modmask":64,"description":"Select all"},{"key":"Space","modmask":64}'
    if [[ -f $HOME/conflict ]]; then
        printf ',{"key":"M","modmask":64,"description":"Other"}'
    elif grep -q "ArchCrafted tools" "$HOME/.config/hypr/personal/keybindings.lua"; then
        printf ',{"key":"M","modmask":64,"description":"ArchCrafted tools"}'
    fi
    echo ']' ;;
esac
EOF
chmod +x "$bin"/*
touch "$HOME/conflict"
if python3 -I "$source_file" --activate; then exit 1; fi
rm "$HOME/conflict"
echo 'X-ArchCrafted-Menu-Trial=1' > "$apps/archcrafted-menu-trial-update.desktop"
touch "$apps/other.desktop"
python3 -I "$source_file" --activate
cmp "$tracked" "$keys"
test "$bin/archcrafted-menu" -ef scripts/archcrafted-menu.sh
test ! -e "$apps/archcrafted-menu-trial-update.desktop"
test -e "$apps/other.desktop"
python3 -I - "$source_file" "$lua/hyprland.lua" <<'PYTHON'
import pathlib, runpy, sys
p = pathlib.Path(sys.argv[2])
p.write_text(runpy.run_path(sys.argv[1])['block'] + p.read_text())
PYTHON
ln -sfT "$PWD/$tracked" "$keys"
python3 -I "$source_file" --activate
test -L "$keys"
test "$(cat "$lua/hyprland.lua")" = '-- existing config'
PICK='unknown' "$bin/archcrafted-menu"
test ! -e "$HOME/selected"
PICK='Preview Migrations' "$bin/archcrafted-menu"
grep -q 'run plan' "$HOME/selected"
unlink "$bin/archcrafted-menu"
echo '# customized' >> "$bin/archcrafted-menu"
if python3 -I "$source_file" --activate; then exit 1; fi
grep -q customized "$bin/archcrafted-menu"
echo 'ArchCrafted menu tests passed'
