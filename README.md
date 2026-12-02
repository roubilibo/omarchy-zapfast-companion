# ZapFast Plus Widget

An Omarchy bar plugin for ZapFast Plus.

- Uses the WhatsApp brand icon.
- Left-click or `Super+Shift+W` shows/focuses ZapFast; when focused, the
  shortcut closes its window to the tray.
- Right-click offers **Close WhatsApp** (quit ZapFast Plus) and
  **Restart WhatsApp** (quit and relaunch ZapFast).
- Toggle and restart compare the installed `zapfast` package version with one
  explicit, checksum-verified AppImage at `~/Applications/zapfast-plus.AppImage`.
  They launch the newer one and prefer the package when versions match or cannot
  be determined. Other matching AppImages are never considered.
- Does not use a special workspace or Chromium extensions.
- Shows ZapFast's unread badge on the bar icon from its Unity LauncherEntry
  D-Bus update signals, with the StatusNotifierItem icon as the initial fallback.
  Signal counts display up to `99+`; the icon fallback mirrors ZapFast's `1`–`9`,
  then `9+` display.

## Install ZapFast Plus

Install ZapFast Plus before enabling this widget. Choose either option:

- **AUR (Arch Linux):** install the prebuilt package with `yay -S zapfast-plus-bin`.
- **AppImage:** download a versioned Linux AppImage from a specific
  [ZapFast Plus release](https://github.com/lucasapolinarioo/zapfast-plus/releases/tag/v0.24.1),
  then verify its SHA-256 against that release's `checksums.txt` before making
  it executable. This example pins version `0.24.1`:

  ```bash
  set -euo pipefail
  version=0.24.1
  case "$(uname -m)" in
    x86_64) arch=x86_64 ;;
    aarch64) arch=aarch64 ;;
    *) echo "Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
  esac
  asset="zapfast-${version}-${arch}.AppImage"
  release="https://github.com/lucasapolinarioo/zapfast-plus/releases/download/v${version}"
  app_dir="$HOME/Applications"
  mkdir -p "$HOME/Applications"
  curl -fL "$release/$asset" -o "$app_dir/$asset"
  curl -fsSL "$release/checksums.txt" -o "$app_dir/checksums-${version}.txt"
  expected_sha256=$(awk -v asset="$asset" '$2 == asset { print $1; exit }' "$app_dir/checksums-${version}.txt")
  [[ "$expected_sha256" =~ ^[[:xdigit:]]{64}$ ]]
  printf '%s  %s\n' "$expected_sha256" "$app_dir/$asset" | sha256sum --check --status -
  printf '%s\n' "$expected_sha256" > "$app_dir/$asset.sha256"
  chmod +x "$app_dir/$asset"
  if [[ -L "$app_dir/zapfast-plus.AppImage" ]]; then
    ln -sfnT -- "$asset" "$app_dir/zapfast-plus.AppImage"
  else
    ln -s -- "$asset" "$app_dir/zapfast-plus.AppImage"
  fi
  ```

The widget follows only the explicit `zapfast-plus.AppImage` symlink. Before
launching it, the script checks that the target has a versioned architecture
filename and that its SHA-256 matches the adjacent `.sha256` sidecar. To update
the AppImage, repeat the steps with a specific release version and update the
symlink after verifying the new artifact. When both installs are valid, the
widget compares their local versions and launches the newer one; if versions
match or cannot be determined, it runs `zapfast` from the AUR package.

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
