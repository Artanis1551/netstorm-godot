# NetStorm Godot & Blender MCP Plugin

Bundles two project-scoped stdio MCP servers for Antigravity:

- **`netstorm-godot`** (`npx -y @coding-solo/godot-mcp`) — Launches/runs Godot 4 projects, inspects scenes, and assists with `.tscn` scene wiring.
- **`netstorm-blender`** (`uvx mcp-for-blender`) — Connects to a running Blender instance (port `9876`) for interactive 3D modeling, material inspection, and viewport captures.

This plugin is enabled by default for the workspace once Godot 4.8 `.NET` and Blender are installed on `$PATH`.

## Setup

1. **Install Godot 4.8 `.NET` (non-Flatpak):**
   - Download `Godot_v4.8-stable_mono_linux.x86_64.zip` from `https://godotengine.org/download`.
   - Extract (e.g., to `~/.local/opt/godot`) and symlink the executable to `~/.local/bin/godot` so `@coding-solo/godot-mcp` auto-detects it on `$PATH`.
   - If you keep the binary outside `$PATH`, add `"GODOT_PATH": "/path/to/godot"` under `mcpServers.netstorm-godot.env` in `mcp_config.json` (avoid committing machine-specific paths).

2. **Install Blender & the MCP Add-on:**
   - Install native Blender on Fedora (`sudo dnf install blender`) **or** extract the official Linux tarball to `~/.local/opt/blender` and symlink `~/.local/bin/blender` (avoid Flatpak).
   - Install the companion add-on (no unrelated client configs touched):
     ```bash
     uvx mcp-for-blender install-addon
     ```
   - Open Blender → **Edit → Preferences → Add-ons**, ensure **MCP for Blender** is enabled, press `N` in the 3D Viewport, and click **Start MCP Server** (default port `9876`) when using interactive Blender MCP. Headless `bpy` scripts work without opening the GUI.

3. **Manage the Plugin:**
   - Toggle **NetStorm Godot & Blender MCP** on/off anytime in Antigravity Customizations.

4. **Check Prerequisites:**
   - From the repository root, run `./scripts/check-env.sh`.
