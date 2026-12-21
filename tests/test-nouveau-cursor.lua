-- Exercise the actual shared integration, with no real GPU or compositor.
local source = "dotfiles/hypr/.config/hypr/arch-desktop/integration.lua"
local original_open = io.open
local function check(devices, expected)
    local opened, closed, calls = 0, 0, 0
    io.open = function(path, mode)
        local card = assert(path:match("^/sys/class/drm/card(%d+)/device/uevent$"))
        assert(mode == "r")
        local data = devices[tonumber(card)]
        if data == nil then return nil end
        opened = opened + 1
        return {
            read = function(_, format)
                assert(format == "*a")
                return data or nil -- false represents a failed read
            end,
            close = function() closed = closed + 1 end,
        }
    end
    local function noop() end
    hl = {
        config = function(settings)
            if settings.cursor then
                assert(settings.cursor.no_hardware_cursors == 1)
                calls = calls + 1
            end
        end,
        env = noop, on = noop, bind = noop, layer_rule = noop,
        dsp = { exec_cmd = noop },
    }
    local ok, err = pcall(dofile, source)
    io.open = original_open
    assert(ok, err)
    assert(opened == closed, "unclosed sysfs descriptor")
    assert(calls == expected, "unexpected software cursor configuration")
end

check({[0] = "DRIVER=nouveau\nPCI_ID=10DE:1FB9\n", [1] = "DRIVER=i915\n"}, 1)
check({[0] = "DRIVER=i915\n", [3] = "PCI_ID=10DE:1FB9\nDRIVER=nouveau"}, 1)
check({[0] = "DRIVER=nouveau\n", [1] = "DRIVER=nouveau\n"}, 1)
check({[0] = "DRIVER=i915\n"}, 0)
check({[0] = "DRIVER=amdgpu\n"}, 0)
check({[0] = "DRIVER=nvidia\n", [1] = "DRIVER=i915\n"}, 0)
check({[0] = "DRIVER=other\nMODALIAS=nouveau\n"}, 0)
check({[0] = "DRIVER=nouveau-test\n"}, 0)
check({[0] = false, [1] = "DRIVER=i915\n"}, 0)
check({[0] = false, [1] = "DRIVER=nouveau\n"}, 1)
check({}, 0)
print("PASS: Nouveau software cursor selection, hybrid GPU, other drivers and missing/unreadable DRM devices")
