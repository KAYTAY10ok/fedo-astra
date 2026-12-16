-- Applies the two generated data tables: noctis.profile (graphics profile) and noctis.colors.

local profile = type(noctis.profile) == "table" and noctis.profile or {}
local colors = type(noctis.colors) == "table" and noctis.colors or {}
local look = type(profile.hyprland) == "table" and profile.hyprland or {}

-- Copies only the keys that are present, so the baseline of look.lua stays for the others.
local function pick(source, names)
  local result = {}
  for key, name in pairs(names) do
    if type(source) == "table" and source[name] ~= nil then result[key] = source[name] end
  end
  return result
end

local general = pick(look, {
  layout = "layout", gaps_in = "gaps_in", gaps_out = "gaps_out", border_size = "border_size",
})
local decoration = pick(look, {
  rounding = "rounding", active_opacity = "active_opacity", inactive_opacity = "inactive_opacity",
  fullscreen_opacity = "fullscreen_opacity", dim_inactive = "dim_inactive",
})
decoration.blur = pick(look.blur, {
  enabled = "enabled", size = "size", passes = "passes", noise = "noise", contrast = "contrast",
  brightness = "brightness", vibrancy = "vibrancy", variant = "variant",
})
decoration.shadow = pick(look.shadow, { enabled = "enabled", range = "range", render_power = "render_power" })

if colors.border_active then
  general.col = { active_border = colors.border_active, inactive_border = colors.border_inactive }
end
if colors.shadow then decoration.shadow.color = colors.shadow end
hl.config({ general = general, decoration = decoration })

if colors.background then
  hl.config({
    misc = { background_color = colors.background },
    group = {
      col = { border_active = colors.border_active, border_inactive = colors.border_inactive },
      groupbar = {
        text_color = colors.text, text_color_inactive = colors.text_dim,
        col = { active = colors.border_active, inactive = colors.border_inactive },
      },
    },
  })
end

noctis.animations(look.animations or "smooth")

if look.float_by_default then
  -- Dialogs already float and size themselves; only ordinary windows get the default size.
  hl.window_rule({
    name = "noctis-freeform", match = { class = "negative:^(noctis-.*)$", float = false, modal = false },
    float = true, size = "(monitor_w*0.56) (monitor_h*0.62)", persistent_size = true,
  })
end
