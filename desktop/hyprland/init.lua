-- Noctis entry point for Hyprland (0.57+, Lua configuration).
-- Installed read-only as /usr/share/noctis/hypr/init.lua and replaced by updates.
-- Personal settings belong in ~/.config/hypr/user.lua, which is loaded last.

local root = debug.getinfo(1, "S").source:match("^@(.*)/init%.lua$") or "/usr/share/noctis/hypr"

local function env(name)
  local value = os.getenv(name)
  if value == "" then return nil end
  return value
end

local config_home = env("XDG_CONFIG_HOME") or ((env("HOME") or "") .. "/.config")

-- Global on purpose: user.lua can reuse these helpers.
noctis = {
  root = root,
  config_home = config_home,
  generated = config_home .. "/noctis/generated/hypr",
  terminal = "kitty",
  browser = "firefox",
  files = "dolphin",
  problems = {},
  -- Set by "noctis profile apply" and "noctis config validate": errors must surface
  -- instead of being absorbed, otherwise --verify-config would accept a broken file.
  strict = env("NOCTIS_VERIFY") == "1",
}

function noctis.exists(path)
  local handle = io.open(path, "r")
  if not handle then return false end
  handle:close()
  return true
end

function noctis.read(path)
  local handle = io.open(path, "r")
  if not handle then return nil end
  local text = handle:read("a")
  handle:close()
  return text
end

-- Runs a Lua file. A failure is recorded and reported on screen, it never stops the session.
function noctis.load(path, required)
  if not noctis.exists(path) then
    if required then noctis.problems[#noctis.problems + 1] = path .. " : fichier absent" end
    return nil
  end
  local ok, result = xpcall(dofile, function(message) return debug.traceback(tostring(message), 2) end, path)
  if ok then return result end
  if noctis.strict then error(result, 0) end
  noctis.problems[#noctis.problems + 1] = tostring(result):match("^[^\n]*")
  return nil
end

for _, name in ipairs({ "env", "input", "look", "animations", "rules", "binds", "autostart" }) do
  noctis.load(root .. "/base/" .. name .. ".lua", true)
end

-- Data-only tables rendered by "noctis profile apply" and "noctis theme".
noctis.profile = noctis.load(noctis.generated .. "/profile.lua")
noctis.colors = noctis.load(noctis.generated .. "/colors.lua")
noctis.load(root .. "/base/profile.lua", true)

noctis.load(config_home .. "/hypr/user.lua")
if noctis.follow_lid then noctis.follow_lid() end

if #noctis.problems > 0 then
  local report = "Noctis : configuration partiellement chargée\n" .. table.concat(noctis.problems, "\n")
  local function show()
    hl.notification.create({ text = report, timeout = 15000, icon = "warning" })
  end
  hl.on("hyprland.start", show)
  hl.on("config.reloaded", show)
end
