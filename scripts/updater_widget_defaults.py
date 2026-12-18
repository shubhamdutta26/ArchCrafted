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
    # Keep the widget a notifier and interactive launcher. Do not scan /etc,
    # offer the optional Polkit rule, or query an extra package-size estimate.
    'config_review': False,
    'config_auto_remove_identical': False,
    'hide_polkit_hint': True,
    'show_download_size': False,
}
