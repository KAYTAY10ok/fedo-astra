-- Baseline look. The active graphics profile (base/profile.lua) overrides these values; they
-- stand on their own so that a missing profile still gives a complete desktop.

-- Any screen, at its native mode and at the scale its density calls for, placed left to right.
-- Exceptions for one screen go in user.lua: hl.monitor({ output = "DP-1", ... }).
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })

hl.config({
  general = {
    layout = "dwindle",
    gaps_in = 6,
    gaps_out = 14,
    gaps_workspaces = 40,
    border_size = 2,
    col = { active_border = "rgba(d8d8d8ff)", inactive_border = "rgba(2a2a2e99)" },
    resize_on_border = true,
    extend_border_grab_area = 12,
    hover_icon_on_border = true,
    allow_tearing = false,
    snap = { enabled = true, window_gap = 12, monitor_gap = 12, respect_gaps = true },
  },
  decoration = {
    rounding = 8,
    rounding_power = 2.4,
    active_opacity = 0.96,
    inactive_opacity = 0.88,
    fullscreen_opacity = 1.0,
    -- Applies to terminals too: their opacity is pinned in rules.lua, dimming is not.
    dim_inactive = true,
    dim_strength = 0.14,
    dim_special = 0.35,
    dim_around = 0.45,
    shadow = { enabled = true, range = 18, render_power = 3, color = "rgba(00000088)", offset = { 0, 3 } },
    blur = {
      enabled = true, size = 7, passes = 3, noise = 0.02, contrast = 1.0, brightness = 0.9, vibrancy = 0.15,
      new_optimizations = true, popups = true, popups_ignorealpha = 0.25, special = false,
    },
  },
  dwindle = { preserve_split = true, smart_resizing = true, force_split = 2 },
  master = { new_status = "slave", mfact = 0.56, orientation = "left" },
  scrolling = { column_width = 0.5, fullscreen_on_one_column = true, follow_focus = 1 },
  group = {
    groupbar = {
      font_family = "Inter", font_size = 11, height = 20, gradients = false, indicator_height = 2,
      render_titles = true, rounding = 4, blur = true,
    },
  },
  binds = { workspace_back_and_forth = 1, allow_workspace_cycles = true, drag_threshold = 8 },
  misc = {
    disable_hyprland_logo = true,
    disable_splash_rendering = true,
    force_default_wallpaper = 0,
    -- The optional dialog tools are not part of the payload; without this Hyprland nags at every login.
    disable_hyprland_guiutils_check = true,
    background_color = "rgb(0b0b0c)",
    font_family = "Inter",
    focus_on_activate = true,
    mouse_move_enables_dpms = true,
    key_press_enables_dpms = true,
    animate_manual_resizes = false,
    -- If the lock screen crashes it may be started again instead of leaving a dead session.
    allow_session_lock_restore = true,
    initial_workspace_tracking = 1,
    vrr = 2,
  },
  xwayland = { force_zero_scaling = true },
  layers = { allow_new_top_layers_over_existing_fullscreen = true },
  ecosystem = { no_update_news = true, no_donation_nag = true },
})

-- Scratchpad: one terminal that slides over any workspace.
hl.workspace_rule({ workspace = "special:scratch", gaps_out = 80 })
hl.on("workspace.created", function(workspace)
  if workspace.name == "special:scratch" and workspace.is_empty then
    hl.exec_cmd(noctis.terminal .. " --class noctis-scratch")
  end
end)
