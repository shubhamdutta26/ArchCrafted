-- Default curves and animations, see https://wiki.hypr.land/configuring/core/animations/
hl.curve("easeOutQuint",   { type = "bezier", points = { {0.23, 1},    {0.32, 1}    } })
hl.curve("easeInOutCubic", { type = "bezier", points = { {0.65, 0.05}, {0.36, 1}    } })
hl.curve("linear",         { type = "bezier", points = { {0, 0},       {1, 1}       } })
hl.curve("almostLinear",   { type = "bezier", points = { {0.5, 0.5},   {0.75, 1}    } })
hl.curve("quick",          { type = "bezier", points = { {0.15, 0},    {0.1, 1}     } })

-- Default springs
hl.curve("easy",           { type = "spring", mass = 1, stiffness = 238.1191, damping = 24.21279333 })

hl.animation({ leaf = "global",        enabled = true,  speed = 10,   bezier = "default" })
hl.animation({ leaf = "border",        enabled = true,  speed = 2.0,  bezier = "easeOutQuint" })
hl.animation({ leaf = "windows",       enabled = true,  speed = 4.79, spring = "easy" })
hl.animation({ leaf = "windowsIn",     enabled = true,  speed = 3.0,  bezier = "easeOutQuint", style = "popin 90%" })
hl.animation({ leaf = "windowsOut",    enabled = true,  speed = 2.0,  bezier = "easeInOutCubic", style = "popin 90%" })
hl.animation({ leaf = "fadeIn",        enabled = true,  speed = 3.0,  bezier = "easeOutQuint" })
hl.animation({ leaf = "fadeOut",       enabled = true,  speed = 2.0,  bezier = "easeInOutCubic" })
hl.animation({ leaf = "fade",          enabled = true,  speed = 3.03, bezier = "quick" })
-- Phase 3.6d: short compositor fades complement shell-owned transitions.
hl.animation({ leaf = "layers",        enabled = true,  speed = 2.0,  bezier = "easeOutQuint" })
hl.animation({ leaf = "layersIn",      enabled = true,  speed = 2.0,  bezier = "easeOutQuint", style = "fade" })
hl.animation({ leaf = "layersOut",     enabled = true,  speed = 1.5,  bezier = "easeInOutCubic", style = "fade" })
hl.animation({ leaf = "fadeLayersIn",  enabled = true,  speed = 2.0,  bezier = "easeOutQuint" })
hl.animation({ leaf = "fadeLayersOut", enabled = true,  speed = 1.5,  bezier = "easeInOutCubic" })
hl.animation({ leaf = "workspaces",     enabled = true,  speed = 3.0,  bezier = "easeInOutCubic", style = "slide" })
hl.animation({ leaf = "workspacesIn",   enabled = true,  speed = 3.0,  bezier = "easeInOutCubic", style = "slide" })
hl.animation({ leaf = "workspacesOut",  enabled = true,  speed = 3.0,  bezier = "easeInOutCubic", style = "slide" })
hl.animation({ leaf = "zoomFactor",    enabled = true,  speed = 7,    bezier = "quick" })

-- Phase 3.6: smooth window geometry and a top-origin scratchpad transition.
-- Keep special-workspace animations independent of normal workspace slides.
hl.animation({ leaf = "windowsMove",         enabled = true, speed = 4.0, bezier = "easeOutQuint" })
hl.animation({ leaf = "specialWorkspace",    enabled = true, speed = 3.5, bezier = "easeOutQuint", style = "slidefadevert -50%" })
hl.animation({ leaf = "specialWorkspaceIn",  enabled = true, speed = 3.5, bezier = "easeOutQuint", style = "slidefadevert -50%" })
hl.animation({ leaf = "specialWorkspaceOut", enabled = true, speed = 2.8, bezier = "easeInOutCubic", style = "slidefadevert -50%" })
