-- Evaluate the actual profile settings with a minimal Hyprland API.
local calculator
local settings, scratchpad
hl = {
    config = function(options) settings = options end,
    workspace_rule = function(rule)
        if rule.workspace == "special:magic" then scratchpad = rule end
    end,
    window_rule = function(rule)
        if rule.name == "archcrafted-gnome-calculator" then calculator = rule end
        if rule.match.workspace == "special:magic" then
            assert(rule.border_size == nil and rule.border_color == nil)
        end
    end,
}
dofile(arg[1] .. "/personal/appearance.lua")
dofile(arg[1] .. "/personal/rules.lua")
assert(calculator and calculator.float and calculator.center)
assert(calculator.match.class == "^org[.]gnome[.]Calculator$")
assert(calculator.size[1] == "420" and calculator.size[2] == "600")
local geometry, decor = settings.general, settings.decoration
assert(geometry.gaps_in * 2 == geometry.gaps_out and geometry.gaps_out == 10)
assert(geometry.border_size == 2 and decor.rounding == 0)
assert(geometry.col.active_border.colors[1] == "rgba(88c0d0ff)")
assert(decor.active_opacity == 1 and decor.inactive_opacity == 1)
assert(decor.dim_inactive and decor.dim_strength == 0.06)
assert(decor.shadow.enabled and decor.shadow.color == 0x662e3440)
assert(scratchpad.gaps_out == 30 and scratchpad.border_size == nil and scratchpad.border_color == nil)
print("PASS: personal appearance, consistent gaps and inherited scratchpad border")
