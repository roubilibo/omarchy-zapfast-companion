# ZapFast Companion

An Omarchy bar plugin for ZapFast Plus.

- Uses the WhatsApp brand icon.
- Left-click or `Super+Shift+W` shows/focuses ZapFast; when focused, the
  shortcut closes its window to the tray.
- Right-click offers **Close WhatsApp** (quit ZapFast Plus) and
  **Restart WhatsApp** (quit and relaunch ZapFast).
- Toggle and restart prefer the newest executable `~/Applications/zapfast-*.AppImage`,
  falling back to `zapfast` on `PATH` only when no AppImage is present.
- Does not use a special workspace or Chromium extensions.
- Shows ZapFast's unread badge on the bar icon from its Unity LauncherEntry
  D-Bus update signals, with the StatusNotifierItem icon as the initial fallback.
  Signal counts display up to `99+`; the icon fallback mirrors ZapFast's `1`–`9`,
  then `9+` display.

Add this loader to `~/.config/hypr/bindings.lua`:

```lua
-- BEGIN roubilibo.zapfast-companion
do
  local home = os.getenv("HOME") or ""
  local plugin = home
    .. "/.config/omarchy/plugins/roubilibo.zapfast-companion/plugin/hypr/plugin.lua"
  local file = io.open(plugin, "r")
  if file then
    file:close()
    pcall(dofile, plugin)
  end
end
-- END roubilibo.zapfast-companion
```

Run `hyprctl reload` after adding or changing the shortcut loader.
