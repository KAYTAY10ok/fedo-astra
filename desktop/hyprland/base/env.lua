-- Environment of the Hyprland session. Plasma keeps its own: nothing here is set globally.

hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")

hl.env("XCURSOR_THEME", "breeze_cursors")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")

hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")
hl.env("QT_WAYLAND_DISABLE_WINDOWDECORATION", "1")
hl.env("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
hl.env("GDK_BACKEND", "wayland,x11,*")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
hl.env("MOZ_ENABLE_WAYLAND", "1")
-- Dolphin builds its "open with" list from plasma-applications.menu; without the prefix it is empty.
hl.env("XDG_MENU_PREFIX", "plasma-")

-- The NVIDIA variables break other drivers, and on hybrid laptops they would force every
-- program onto the discrete GPU. They are set only when all GPUs use the proprietary driver.
local function nvidia_only()
  if not noctis.exists("/proc/driver/nvidia/version") then return false end
  local nvidia, other = 0, 0
  for card = 0, 7 do
    local vendor = noctis.read("/sys/class/drm/card" .. card .. "/device/vendor")
    if vendor then
      if vendor:match("0x10de") then nvidia = nvidia + 1 else other = other + 1 end
    end
  end
  return nvidia > 0 and other == 0
end

noctis.nvidia = nvidia_only()
if noctis.nvidia then
  hl.env("LIBVA_DRIVER_NAME", "nvidia")
  hl.env("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
  hl.env("NVD_BACKEND", "direct")
end
