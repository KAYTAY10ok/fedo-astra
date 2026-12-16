-- Loads the Noctis configuration tree with a recording stand-in for Hyprland's "hl" table, then
-- prints every shortcut as "keys<TAB>description<TAB>kind". Usage: lua fake_hl.lua <hypr directory>

local anything
anything = setmetatable({}, {
  __index = function() return anything end,
  __call = function() return anything end,
})

hl = setmetatable({
  bind = function(keys, action, options)
    local kind = type(action) == "function" and "function" or "dispatcher"
    print(table.concat({ keys, (options or {}).description or "", kind }, "\t"))
    return anything
  end,
}, { __index = function() return anything end })

dofile(arg[1] .. "/init.lua")
for _, problem in ipairs(noctis.problems) do print("PROBLEM\t" .. problem) end
