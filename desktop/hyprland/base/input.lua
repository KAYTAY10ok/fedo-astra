-- Keyboard layout: the one chosen at installation, read from the system files.

local function from_xorg()
  local text = noctis.read("/etc/X11/xorg.conf.d/00-keyboard.conf")
  if not text then return nil end
  local found = {}
  for line in text:gmatch("[^\n]+") do
    local key, value = line:match('^%s*Option%s+"Xkb(%a+)"%s+"([^"]*)"')
    if key then found[key:lower()] = value end
  end
  if not found.layout or found.layout == "" then return nil end
  return found
end

-- systemd maps console keymaps ("ch-fr") to XKB layouts ("ch" + variant "fr") in this table.
local function from_console()
  local text = noctis.read("/etc/vconsole.conf")
  if not text then return nil end
  local conf = {}
  for line in text:gmatch("[^\n]+") do
    local key, value = line:match('^%s*([%w_]+)%s*=%s*"?([^"#]*)"?')
    if key then conf[key] = (value:gsub("%s+$", "")) end
  end
  if conf.XKBLAYOUT and conf.XKBLAYOUT ~= "" then
    return { layout = conf.XKBLAYOUT, variant = conf.XKBVARIANT, model = conf.XKBMODEL, options = conf.XKBOPTIONS }
  end
  if not conf.KEYMAP or conf.KEYMAP == "" then return nil end
  for line in (noctis.read("/usr/share/systemd/kbd-model-map") or ""):gmatch("[^\n]+") do
    local keymap, layout, model, variant, options = line:match("^(%S+)%s+(%S+)%s+(%S+)%s+(%S+)%s+(%S+)")
    if keymap == conf.KEYMAP then
      local function real(value) return value ~= "-" and value or nil end
      return { layout = real(layout), variant = real(variant), model = real(model), options = real(options) }
    end
  end
  return nil
end

local keyboard = from_xorg() or from_console() or { layout = "us" }

hl.config({
  input = {
    kb_layout = keyboard.layout or "us",
    kb_variant = keyboard.variant or "",
    kb_model = keyboard.model or "",
    kb_options = keyboard.options or "",

    numlock_by_default = true,
    repeat_rate = 32,
    repeat_delay = 320,
    follow_mouse = 1,
    float_switch_override_focus = 2,
    sensitivity = 0,
    accel_profile = "adaptive",

    touchpad = {
      natural_scroll = true,
      tap_to_click = true,
      tap_and_drag = true,
      drag_lock = 2,
      clickfinger_behavior = true,
      disable_while_typing = true,
      scroll_factor = 0.6,
    },
  },
  gestures = {
    workspace_swipe_distance = 320,
    workspace_swipe_cancel_ratio = 0.35,
    workspace_swipe_create_new = true,
    workspace_swipe_forever = true,
  },
  cursor = {
    no_warps = true,
    inactive_timeout = 8,
    hide_on_key_press = true,
  },
})

hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 3, direction = "up", action = function() noctis.overview() end })
hl.gesture({ fingers = 3, direction = "down", action = "special", workspace_name = "scratch" })
hl.gesture({ fingers = 4, direction = "up", action = "fullscreen" })
hl.gesture({ fingers = 4, direction = "down", action = "float" })
