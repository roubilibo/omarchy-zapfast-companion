-- ZapFast Plus Hyprland shortcut.
if rawget(_G, "__roubilibo_zapfast_companion_loaded") then
  return true
end
_G.__roubilibo_zapfast_companion_loaded = true

local home = os.getenv("HOME") or ""
local plugin_dir = home .. "/.config/omarchy/plugins/roubilibo.zapfastplus-widget/plugin/hypr"

hl.unbind("SUPER + SHIFT + W")
o.bind("SUPER + SHIFT + W", "Toggle ZapFast", plugin_dir .. "/toggle-zapfast")
