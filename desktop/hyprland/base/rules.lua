-- Window and layer rules.
--
-- Transparency is applied in exactly one place per application, because two layers of opacity
-- multiply and make text unreadable:
--   * kitty (and the noctis-tile-* terminals): kitty's own background_opacity, rendered from
--     "terminal_opacity" of the graphics profile, which keeps glyphs fully opaque. The compositor
--     opacity is therefore pinned to 1.0 here.
--   * bar, panels, dock and settings of the Noctis interface: the alpha of their own background.
--     Layer surfaces never receive a compositor opacity, they only get the blur at the end of this file.
--   * every other application: the compositor opacity of the active graphics profile.
--   * video, pictures, browsers, games, virtual machines: always opaque, colours must stay true.

local OPAQUE = "1.0 override 1.0 override 1.0 override"

local function rule(name, match, effects)
  effects.name, effects.match = "noctis-" .. name, match
  return hl.window_rule(effects)
end

-- Transparency ------------------------------------------------------------------------------
rule("terminals-own-opacity",
  { class = "^(kitty|noctis-.*|org\\.kde\\.konsole|foot|Alacritty|com\\.mitchellh\\.ghostty)$" },
  { opacity = OPAQUE })
rule("true-colours", {
  class = "^(firefox|org\\.mozilla\\.firefox|chromium.*|org\\.chromium\\.Chromium|brave-browser|librewolf"
    .. "|Tor Browser|tor-browser|mpv|vlc|org\\.kde\\.gwenview|imv|gimp.*|org\\.gimp\\..*|krita|org\\.kde\\.krita"
    .. "|org\\.kde\\.kdenlive|blender|com\\.obsproject\\.Studio|virt-viewer|remote-viewer|virt-manager|steam_app_.*"
    .. "|gamescope|org\\.kde\\.okular|libreoffice.*|satty|com\\.gabm\\.satty)$",
}, { opacity = OPAQUE })
rule("picture-in-picture-colours",
  { title = "^(Picture-in-Picture|Incrustation vidéo|Image dans l.image)$" }, { opacity = OPAQUE })

-- Floating windows --------------------------------------------------------------------------
rule("portals", {
  class = "^(xdg-desktop-portal-gtk|org\\.freedesktop\\.impl\\.portal\\.desktop\\.(gtk|kde|hyprland)"
    .. "|hyprland-share-picker)$",
}, { float = true, center = true, size = "(monitor_w*0.5) (monitor_h*0.62)" })
rule("file-dialogs", {
  title = "^(Open|Open File.*|Open Folder.*|Save|Save As.*|Save File.*|Select a File.*|Choose .*"
    .. "|Ouvrir|Ouvrir un fichier.*|Ouvrir le dossier.*|Enregistrer|Enregistrer sous.*|Envoi du fichier"
    .. "|Sélectionner.*|Choisir .*)$",
}, { float = true, center = true, max_size = "(monitor_w*0.8) (monitor_h*0.85)" })
rule("modal", { modal = true }, { float = true, center = true })

rule("authentication", {
  class = "^(hyprpolkitagent|org\\.hyprland\\.hyprpolkitagent|polkit-kde-authentication-agent-1"
    .. "|org\\.kde\\.polkit-kde-authentication-agent-1|pinentry.*|org\\.gnupg\\.pinentry.*|gcr-prompter"
    .. "|org\\.kde\\.ksshaskpass)$",
}, { float = true, center = true, pin = true, stay_focused = true, dim_around = true, no_screen_share = true, opacity = OPAQUE })

rule("settings-panels", {
  class = "^(org\\.pulseaudio\\.pavucontrol|pavucontrol|blueman-manager|\\.blueman-manager-wrapped|nm-connection-editor"
    .. "|nm-applet|nm-openconnect-auth-dialog|qt6ct|qt5ct|kvantummanager|nwg-look|system-config-printer"
    .. "|org\\.kde\\.kcalc|org\\.gnome\\.Calculator|btrfs-assistant)$",
}, { float = true, center = true, size = "(monitor_w*0.45) (monitor_h*0.6)" })
-- Windows of the Noctis interface (settings, welcome assistant) draw their own translucent background.
rule("shell-windows", { class = "^(org\\.quickshell)$" }, { float = true, center = true, opacity = OPAQUE })
rule("small-dialogs", {
  title = "^(About .*|À propos .*|Confirm.*|Propriétés.*|Properties.*|Copie.*|Déplacement.*|Copying.*|Moving.*"
    .. "|Suppression.*|Deleting.*|Extraction.*|Progression.*|File Operation Progress)$",
}, { float = true, center = true })
rule("screenshot-editor", { class = "^(satty|com\\.gabm\\.satty)$" },
  { float = true, center = true, size = "(monitor_w*0.8) (monitor_h*0.8)" })

rule("picture-in-picture", { title = "^(Picture-in-Picture|Incrustation vidéo|Image dans l.image)$" }, {
  float = true, pin = true, keep_aspect_ratio = true, size = "(monitor_w*0.26) (monitor_h*0.26)",
  move = "(monitor_w*0.72) (monitor_h*0.70)", no_initial_focus = true,
})

-- Privacy: these windows are blanked in screenshots and screen sharing.
rule("secrets", { class = "^(org\\.keepassxc\\.KeePassXC|keepassxc|org\\.kde\\.kwalletmanager|org\\.gnome\\.seahorse\\.Application)$" },
  { no_screen_share = true, opacity = OPAQUE })

-- Scratchpad terminal.
rule("scratchpad", { class = "^noctis-scratch$" }, { workspace = "special:scratch" })

-- Behaviour ---------------------------------------------------------------------------------
rule("ignore-maximize-requests", { class = ".*" }, { suppress_event = "maximize" })
rule("stay-awake-fullscreen", { fullscreen = true }, { idle_inhibit = "fullscreen" })
rule("games", { content = "game" }, { immediate = true, no_blur = true, no_shadow = true, idle_inhibit = "focus" })

-- XWayland: empty helper windows steal the pointer during drags, menus must not be decorated.
rule("xwayland-drag", {
  class = "^$", title = "^$", xwayland = true, float = true, fullscreen = false, pin = false,
}, { no_focus = true })
rule("xwayland-menus", { class = "^$", title = "^$", xwayland = true }, {
  no_blur = true, no_shadow = true, border_size = 0, rounding = 0,
})
rule("xwayland-video-bridge", { class = "^(xwaylandvideobridge)$" }, {
  opacity = "0.0 override", no_anim = true, no_initial_focus = true, no_focus = true, max_size = "1 1", no_blur = true,
})

-- Layers ------------------------------------------------------------------------------------
local function layer(name, namespace, effects)
  effects.name, effects.match = "noctis-" .. name, { namespace = namespace }
  return hl.layer_rule(effects)
end

-- Every Noctis shell surface uses a "noctis-*" namespace. Pixels below the threshold (margins,
-- drop shadows, empty overlay) are left untouched so that only the visible cards are frosted.
layer("shell-blur", "^noctis-.*", { blur = true, blur_popups = true, ignore_alpha = 0.22 })
layer("launcher-blur", "^rofi$", { blur = true, ignore_alpha = 0.22, dim_around = true })
layer("notifications-blur", "^notifications$", { blur = true, ignore_alpha = 0.22 })
-- Screenshot and colour pickers must not be captured half-faded.
layer("pickers", "^(hyprpicker|selection|slurp)$", { no_anim = true })
layer("wallpapers", "^((swww|awww)-daemon.*|mpvpaper|hyprpaper)$", { no_anim = true })
