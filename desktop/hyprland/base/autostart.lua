-- Programs started once per session. Hyprland itself exports the environment to systemd and
-- D-Bus, then starts hyprland-session.target.

local shell = noctis.root:gsub("/hypr$", "") .. "/shell"

-- The authentication dialogs of KDE (package polkit-kde); its path changed with KDE Frameworks 6.
local polkit_agents = {
  "/usr/libexec/kf6/polkit-kde-authentication-agent-1",
  "/usr/libexec/polkit-kde-authentication-agent-1",
}

hl.on("hyprland.start", function()
  -- "prepare" renders the generated files on first login, before anything reads them.
  hl.exec_cmd(string.format(
    "noctis session prepare; noctis wallpaperd & qs -p '%s' & exec noctis session start", shell))

  -- Creates Documents, Pictures... in the user's language; nothing else does it outside Plasma.
  hl.exec_cmd("xdg-user-dirs-update")

  for _, agent in ipairs(polkit_agents) do
    if noctis.exists(agent) then
      hl.exec_cmd(agent)
      break
    end
  end

  -- -u: the hypridle of another account does not watch this session.
  hl.exec_cmd('pgrep -u "$(id -u)" -x hypridle >/dev/null || exec hypridle')
  -- cliphist skips entries that password managers flag as sensitive.
  hl.exec_cmd("wl-paste --type text --watch cliphist store")
  hl.exec_cmd("wl-paste --type image --watch cliphist store")
end)
