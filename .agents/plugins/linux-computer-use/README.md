# Linux Computer Use (KDE Wayland) Plugin

Bundles the **`linux-computer-use-kwin`** stdio MCP server (`kwin-mcp`) and the **`linux-desktop-automation`** skill for Antigravity on KDE Plasma 6 Wayland.

`kwin-mcp` supports two modes:
- **Virtual Session Mode (default):** Runs apps inside an isolated `kwin_wayland --virtual` compositor (`session_start` → `session_stop`) without interfering with your live desktop.
- **Live Session Mode:** Attaches directly to your active KDE Wayland session (`session_connect`).

## Prerequisites (Fedora / KDE Plasma 6 Wayland)

- KDE Plasma 6 on Wayland (`kwin_wayland`, `dbus-run-session`, `libei`, `libatspi`, `spectacle`, `wl-clipboard`)
- Python 3.12+ with `PyGObject`, `dbus-python`, and `Pillow` (already installed as Fedora system packages on Python 3.15)

## User-Space Install (No `sudo` / No `-devel` Packages Needed)

On Fedora, using `--system-site-packages` reuses the system RPMs for `PyGObject`, `dbus-python`, and `Pillow` so nothing needs to be compiled from source:

```bash
uv venv --python /usr/bin/python3 --system-site-packages ~/.local/opt/kwin-mcp-venv
uv pip install --python ~/.local/opt/kwin-mcp-venv/bin/python "mcp>=2.2.0,<3"
uv pip install --python ~/.local/opt/kwin-mcp-venv/bin/python --no-deps kwin-mcp
ln -sf ~/.local/opt/kwin-mcp-venv/bin/kwin-mcp ~/.local/bin/kwin-mcp
```

Alternative (if `-devel` headers for `dbus-1`, `cairo`, and `gobject-introspection` are installed):

```bash
uv tool install kwin-mcp
```

## Fedora Note: AT-SPI2 in Virtual Sessions

`mcp_config.json` sets `KWIN_MCP_ATSPI_DIRECT_START=1` so `kwin-mcp` starts the AT-SPI2 accessibility bus directly from its service files, avoiding `org.a11y.Bus: Permission denied` errors under D-Bus activation on Fedora.

## Verify & Manage

- Check prerequisites from the repo root: `./scripts/check-env.sh`
- Confirm MCP CLI runs: `kwin-mcp --help`
- Toggle the plugin on/off anytime in Antigravity Customizations.
