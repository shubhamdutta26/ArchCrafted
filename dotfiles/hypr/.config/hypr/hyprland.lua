-- Personal desktop profile. Installer integration is staged separately.
local monitors = require("personal.monitors")
require("personal.environment")
require("personal.appearance")
require("personal.animations")
require("personal.layout")
require("personal.input")
require("personal.rules")

require("arch-desktop.integration")
require("arch-desktop.applications")
require("arch-desktop.services")

-- Personal shortcuts replace shared defaults after the integration modules load.
require("personal.keybindings")

-- Noctalia generates this module; apply the palette after the base colors.
-- The first login may not have generated it yet. Ignore only a missing module.
local ok, theme = pcall(require, "noctalia")
if ok then
    require("noctalia").apply_theme()
elseif not tostring(theme):find("module 'noctalia' not found", 1, true) then
    error(theme)
end

-- Optional machine-specific overrides, installed locally and never captured.
local local_ok, local_config = pcall(require, "local")
if not local_ok and not tostring(local_config):find("module 'local' not found", 1, true) then
    error(local_config)
end

-- Machine-specific overrides must load before the lid manager takes control.
-- Still register the closed-lid rule during this parse, before workspace setup.
monitors.activate_lid()
require("personal.wallpaper_sync")

-- Apply the workspace policy after monitor and local configuration.
require("personal.workspaces")
