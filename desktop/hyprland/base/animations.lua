-- Loads an animation set by name; base/profile.lua calls it with the profile's choice.

local available = { cinematic = true, smooth = true, snappy = true, minimal = true, off = true }

function noctis.animations(name)
  if not available[name] then name = "smooth" end
  noctis.load(noctis.root .. "/animations/" .. name .. ".lua", true)
end
