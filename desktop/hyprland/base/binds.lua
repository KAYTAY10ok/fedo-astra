-- Keyboard shortcuts. Every bind carries a French description: the shell lists them with
-- "hyprctl binds -j". Digits use key codes so that they work on AZERTY and Swiss layouts too.

local dsp = hl.dsp
local MOD = "SUPER"
local shell = noctis.root:gsub("/hypr$", "") .. "/shell"

-- Programs of hypr/bin. "noctis-run" runs a noctis command and tells its result in a notification.
local function tool(name) return noctis.root .. "/bin/noctis-" .. name end
local function run(message, command) return string.format("%s '%s' %s", tool("run"), message, command) end

local function bind(keys, description, action, options)
  options = options or {}
  options.description = description
  return hl.bind(keys, action, options)
end

-- Calls the Quickshell interface, or the fallback command when it is not running.
function noctis.shell(target, action, fallback)
  local command = string.format("qs -p '%s' ipc call %s %s", shell, target, action)
  if fallback then command = string.format("%s >/dev/null 2>&1 || %s", command, fallback) end
  return command
end

function noctis.overview()
  hl.exec_cmd(noctis.shell("overview", "toggle", "rofi -show window"))
end

-- Applications ------------------------------------------------------------------------------
bind(MOD .. " + Return", "Ouvrir un terminal", dsp.exec_cmd(noctis.terminal))
bind(MOD .. " + E", "Ouvrir les fichiers", dsp.exec_cmd(noctis.files))
bind(MOD .. " + B", "Ouvrir le navigateur", dsp.exec_cmd(noctis.browser))
bind(MOD .. " + D", "Lanceur d'applications", dsp.exec_cmd(noctis.shell("launcher", "toggle", "rofi -show drun")))
bind(MOD .. " + Space", "Lanceur d'applications", dsp.exec_cmd(noctis.shell("launcher", "toggle", "rofi -show drun")))

-- Noctis panels -----------------------------------------------------------------------------
bind(MOD .. " + C", "Centre de contrôle", dsp.exec_cmd(noctis.shell("controlcenter", "toggle")))
bind(MOD .. " + N", "Notifications", dsp.exec_cmd(noctis.shell("notifications", "toggle", noctis.shell("controlcenter", "toggle"))))
bind(MOD .. " + W", "Fonds d'écran", dsp.exec_cmd(noctis.shell("wallpapers", "toggle", run("Fond d’écran suivant", "wallpaper next"))))
bind(MOD .. " + SHIFT + W", "Fond d'écran suivant", dsp.exec_cmd(run("Fond d’écran suivant", "wallpaper next")))
bind(MOD .. " + S", "Centre de sécurité", dsp.exec_cmd(noctis.shell("security", "toggle")))
bind(MOD .. " + Tab", "Vue d'ensemble des fenêtres", function() noctis.overview() end)
bind(MOD .. " + P", "Menu d'alimentation", dsp.exec_cmd(noctis.shell("power", "toggle", tool("power-menu"))))
bind(MOD .. " + L", "Verrouiller la session", dsp.exec_cmd(tool("lock")))
bind(MOD .. " + V", "Historique du presse-papiers",
  dsp.exec_cmd(noctis.shell("clipboard", "toggle",
    "{ cliphist list | rofi -dmenu -i -p Presse-papiers -display-columns 2 | cliphist decode | wl-copy; }")))
bind(MOD .. " + SHIFT + V", "Vider l'historique du presse-papiers",
  dsp.exec_cmd("cliphist wipe && notify-send -a Noctis 'Presse-papiers' 'Historique effacé'"))
bind(MOD .. " + SHIFT + R", "Redémarrer l'interface Noctis",
  dsp.exec_cmd(string.format("qs -p '%s' kill; sleep 0.3; exec qs -p '%s'", shell, shell)))
bind(MOD .. " + SHIFT + Escape", "Coupure d'urgence du réseau", dsp.exec_cmd(run("Réseau coupé", "net kill")), { locked = true })

-- Screenshots -------------------------------------------------------------------------------
bind("Print", "Capture de l'écran", dsp.exec_cmd(tool("capture") .. " screen"))
bind("SHIFT + Print", "Capture d'une zone", dsp.exec_cmd(tool("capture") .. " region"))
bind(MOD .. " + Print", "Capture de la fenêtre active", dsp.exec_cmd(tool("capture") .. " window"))
bind(MOD .. " + SHIFT + S", "Capture d'une zone avec annotations", dsp.exec_cmd(tool("capture") .. " region --edit"))
bind(MOD .. " + SHIFT + C", "Pipette à couleurs", dsp.exec_cmd("hyprpicker --autocopy"))

-- Windows -----------------------------------------------------------------------------------
bind(MOD .. " + Q", "Fermer la fenêtre", dsp.window.close())
bind(MOD .. " + SHIFT + Q", "Forcer l'arrêt de la fenêtre", dsp.window.kill())
bind(MOD .. " + F", "Plein écran", dsp.window.fullscreen({ mode = "fullscreen" }))
bind(MOD .. " + M", "Agrandir la fenêtre", dsp.window.fullscreen({ mode = "maximized" }))
bind(MOD .. " + J", "Changer le sens de la division", dsp.layout("togglesplit"))
bind(MOD .. " + SHIFT + P", "Épingler la fenêtre flottante", dsp.window.pin())

local function on(window)
  return "address:" .. window.address
end

local function float_window(window)
  local monitor = window.monitor
  hl.dispatch(dsp.window.float({ action = "enable", window = on(window) }))
  if not monitor then return end
  local width = math.floor(monitor.width / monitor.scale * 0.6)
  local height = math.floor(monitor.height / monitor.scale * 0.65)
  hl.dispatch(dsp.window.resize({ x = width, y = height, window = on(window) }))
  hl.dispatch(dsp.window.center({ window = on(window) }))
end

bind(MOD .. " + G", "Basculer la fenêtre entre flottant et mosaïque", function()
  local window = hl.get_active_window()
  if not window then return end
  if window.floating then
    hl.dispatch(dsp.window.float({ action = "disable", window = on(window) }))
  else
    float_window(window)
  end
end)

bind(MOD .. " + SHIFT + G", "Basculer tout l'espace entre flottant et mosaïque", function()
  local workspace = hl.get_active_workspace()
  if not workspace then return end
  local windows, tiled = hl.get_workspace_windows(workspace), 0
  for _, window in ipairs(windows) do
    if not window.floating then tiled = tiled + 1 end
  end
  if tiled == 0 then
    for _, window in ipairs(windows) do
      if not window.pinned then hl.dispatch(dsp.window.float({ action = "disable", window = on(window) })) end
    end
    return
  end
  -- Hyprland floats a window at the size its program first asked for. The tiled boxes are read
  -- before anything moves, then given back, so that the desktop does not jump.
  local boxes = {}
  for _, window in ipairs(windows) do
    if not window.floating then
      boxes[#boxes + 1] = { on(window), window.at.x, window.at.y, window.size.x, window.size.y }
    end
  end
  for _, box in ipairs(boxes) do hl.dispatch(dsp.window.float({ action = "enable", window = box[1] })) end
  for _, box in ipairs(boxes) do
    hl.dispatch(dsp.window.resize({ x = box[4], y = box[5], window = box[1] }))
    hl.dispatch(dsp.window.move({ x = box[2], y = box[3], window = box[1] }))
  end
end)

local directions = { left = "à gauche", right = "à droite", up = "en haut", down = "en bas" }
local steps = { left = { -48, 0 }, right = { 48, 0 }, up = { 0, -48 }, down = { 0, 48 } }
for _, key in ipairs({ "left", "right", "up", "down" }) do
  local where, step = directions[key], steps[key]
  bind(MOD .. " + " .. key, "Activer la fenêtre " .. where, dsp.focus({ direction = key }))
  bind(MOD .. " + SHIFT + " .. key, "Déplacer la fenêtre " .. where, dsp.window.move({ direction = key }))
  bind(MOD .. " + CTRL + " .. key, "Redimensionner vers " .. where:gsub("^à ", "la "):gsub("^en ", "le "),
    dsp.window.resize({ x = step[1], y = step[2], relative = true }), { repeating = true })
  bind(MOD .. " + ALT + " .. key, "Activer l'écran " .. where, dsp.focus({ monitor = key:sub(1, 1) }))
  bind(MOD .. " + ALT + SHIFT + " .. key, "Envoyer l'espace sur l'écran " .. where,
    dsp.workspace.move({ monitor = key:sub(1, 1) }))
end

bind("ALT + Tab", "Fenêtre suivante", dsp.window.cycle_next({ next = true }))
bind("ALT + SHIFT + Tab", "Fenêtre précédente", dsp.window.cycle_next({ next = false }))
bind(MOD .. " + mouse:272", "Déplacer la fenêtre à la souris", dsp.window.drag(), { mouse = true })
bind(MOD .. " + mouse:273", "Redimensionner la fenêtre à la souris", dsp.window.resize(), { mouse = true })

-- Workspaces --------------------------------------------------------------------------------
for index = 1, 9 do
  local code = " + code:" .. (index + 9)
  bind(MOD .. code, "Aller à l'espace " .. index, dsp.focus({ workspace = index }))
  bind(MOD .. " + SHIFT" .. code, "Envoyer la fenêtre vers l'espace " .. index, dsp.window.move({ workspace = index }))
end
bind(MOD .. " + mouse_down", "Espace suivant", dsp.focus({ workspace = "e+1" }))
bind(MOD .. " + mouse_up", "Espace précédent", dsp.focus({ workspace = "e-1" }))
bind(MOD .. " + X", "Terminal escamotable", dsp.workspace.toggle_special("scratch"))
bind(MOD .. " + SHIFT + X", "Ranger la fenêtre dans l'espace escamotable", dsp.window.move({ workspace = "special:scratch" }))

-- Graphics profiles and layouts -------------------------------------------------------------
local profiles = {
  { "cinematic", "Cinematic Cyberpunk" }, { "mono", "Cyberpunk monochrome" }, { "freeform", "Cinématique libre" },
  { "dev", "Développement" }, { "minimal-dark", "Minimaliste sombre" }, { "minimal-light", "Minimaliste clair" },
  { "performance", "Ultra Performance" },
}
for index, entry in ipairs(profiles) do
  bind(MOD .. " + F" .. index, "Profil graphique : " .. entry[2],
    dsp.exec_cmd(run("Profil graphique : " .. entry[2], "profile apply " .. entry[1])))
end

local layouts = { "dwindle", "master", "scrolling", "monocle" }
local layout_names = {
  dwindle = "Spirale (Fibonacci)", master = "Maître et pile", scrolling = "Défilement horizontal",
  monocle = "Une fenêtre à la fois",
}
bind(MOD .. " + F10", "Changer de disposition", function()
  local current, position = hl.get_config("general.layout"), 0
  for index, name in ipairs(layouts) do
    if name == current then position = index end
  end
  local target = layouts[position % #layouts + 1]
  hl.config({ general = { layout = target } })
  hl.notification.create({ text = "Disposition : " .. layout_names[target], timeout = 1800, icon = "ok" })
end)

-- Hardware keys -----------------------------------------------------------------------------
bind("XF86AudioRaiseVolume", "Augmenter le volume", dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"), { locked = true, repeating = true })
bind("XF86AudioLowerVolume", "Baisser le volume", dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"), { locked = true, repeating = true })
bind("XF86AudioMute", "Couper le son", dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"), { locked = true })
bind("XF86AudioMicMute", "Couper le micro", dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"), { locked = true })
bind("XF86MonBrightnessUp", "Augmenter la luminosité", dsp.exec_cmd("brightnessctl -q -e4 -n2 set 5%+"), { locked = true, repeating = true })
bind("XF86MonBrightnessDown", "Baisser la luminosité", dsp.exec_cmd("brightnessctl -q -e4 -n2 set 5%-"), { locked = true, repeating = true })
bind("XF86AudioNext", "Piste suivante", dsp.exec_cmd("playerctl next"), { locked = true })
bind("XF86AudioPrev", "Piste précédente", dsp.exec_cmd("playerctl previous"), { locked = true })
bind("XF86AudioPlay", "Lecture ou pause", dsp.exec_cmd("playerctl play-pause"), { locked = true })
bind("XF86AudioPause", "Lecture ou pause", dsp.exec_cmd("playerctl play-pause"), { locked = true })

-- Docked laptop: closing the lid turns the built-in panel off. Without another screen nothing
-- is done here, logind suspends the machine and hypridle locks it first.
local function internal_panel()
  local internal, external = nil, 0
  for _, monitor in ipairs(hl.get_monitors({ all = true })) do
    if monitor.name:match("^eDP") or monitor.name:match("^LVDS") or monitor.name:match("^DSI") then
      internal = monitor.name
    else
      external = external + 1
    end
  end
  return internal, external
end
local function panel_off()
  local panel, external = internal_panel()
  if panel and external > 0 then hl.monitor({ output = panel, disabled = true }) end
end
bind("switch:on:Lid Switch", "Capot fermé", panel_off, { locked = true })
bind("switch:off:Lid Switch", "Capot ouvert", function()
  local panel = internal_panel()
  if panel then hl.monitor({ output = panel, mode = "preferred", position = "auto", scale = "auto", disabled = false }) end
end, { locked = true })

-- A reload forgets the rule above and the lid does not move again: init.lua calls this once
-- everything is loaded. The same goes for a screen plugged in while the lid is closed.
function noctis.follow_lid()
  for _, name in ipairs({ "LID", "LID0", "LID1", "LID2", "LIDD" }) do
    if (noctis.read("/proc/acpi/button/lid/" .. name .. "/state") or ""):match("closed") then return panel_off() end
  end
end
hl.on("monitor.added", noctis.follow_lid)
