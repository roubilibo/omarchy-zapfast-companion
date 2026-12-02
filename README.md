# ZapFast Plus Widget

An Omarchy bar plugin for ZapFast Plus.

- Uses the WhatsApp brand icon.
- Left-click or `Super+Shift+W` shows/focuses ZapFast; when focused, the
  shortcut closes its window to the tray.
- Right-click offers **Close WhatsApp** (quit ZapFast Plus) and
  **Restart WhatsApp** (quit and relaunch ZapFast).
- Toggle and restart always launch the ZapFast Plus AUR binary at
  `/usr/bin/zapfast`.
- Does not use a special workspace or Chromium extensions.
- Shows ZapFast's unread badge on the bar icon from its Unity LauncherEntry
  D-Bus update signals, with the StatusNotifierItem icon as the initial fallback.
  Signal counts display up to `99+`; the icon fallback mirrors ZapFast's `1`–`9`,
  then `9+` display.

## Install ZapFast Plus

Install ZapFast Plus from AUR before enabling this widget:

```bash
yay -S zapfast-plus-bin
```

The widget uses `/usr/bin/zapfast` from that package. Any AppImage in
`~/Applications` is ignored.

## Install the widget in Omarchy

Install and enable the widget with Omarchy's plugin manager:

```bash
omarchy plugin add https://github.com/roubilibo/omarchy-zapfast-companion.git --enable
```

Choose a bar section when prompted. The default is `centerEnd`.

## Enable the `Super+Shift+W` shortcut

Add this loader to `~/.config/hypr/bindings.lua`:

```lua
-- BEGIN roubilibo.zapfastplus-widget
do
  local home = os.getenv("HOME") or ""
  local plugin = home
    .. "/.config/omarchy/plugins/roubilibo.zapfastplus-widget/plugin/hypr/plugin.lua"
  local file = io.open(plugin, "r")
  if file then
    file:close()
    pcall(dofile, plugin)
  end
end
-- END roubilibo.zapfastplus-widget
```

Run `hyprctl reload` after adding or changing the shortcut loader.

## Remove

Remove the widget with Omarchy's plugin manager:

```bash
omarchy plugin remove roubilibo.zapfastplus-widget
```

If you added the `Super+Shift+W` loader, also remove its marked block from
`~/.config/hypr/bindings.lua` and run `hyprctl reload`.
