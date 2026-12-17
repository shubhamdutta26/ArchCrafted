"""Reviewed Arch Updater identifiers and command defaults."""
PLUGIN = 'yuuto/arch-updater'
# Set terminal first; the custom update command never receives plugin ignore flags.
SETTINGS = {
    'update_mode': 'terminal',
    'flatpak_enabled': False,
    'rollback_auto_ignore': False,
    'aur_check_cmd': '"$HOME/.local/bin/archcrafted-checkupdates" --aur',
    'update_cmd': '"$HOME/.local/bin/archcrafted-update"',
    'aur_helper': 'custom',
    'auto_check_hours': 4,
    'notify_on_updates': True,
}
