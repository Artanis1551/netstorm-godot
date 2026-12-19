# netstorm-godot

A modernized 3D isometric remake of ***NetStorm: Islands at War*** built with **Godot 4.8 `.NET` (C# / .NET 10)** on Linux, designed around an agentic workflow using procedural Blender (`bpy`) assets, custom GLSL shaders, Antigravity workspace skills, and Godot/Blender MCP servers.

See [docs/technical-agentic-guide.md](docs/technical-agentic-guide.md) for the full founding technical guide and architecture rationale.

---

## Current Status

Playable vertical foundation bootstrapped and verified:
- **`src/NetStorm.Core/`** (`net10.0`, zero Godot dependencies): `GridCoord`, `GridTile`, `IslandGrid`, `BridgePiece` / `BridgePlacementValidator`, `StormEconomy`, and `TurretStateMachine`.
- **`tests/NetStorm.Core.Tests/`**: 11 passing xUnit tests covering bridge math, placement validation, Storm Power economy ticks, and turret state transitions.
- **`tools/blender/generate_starter_assets.py`**: Headless Blender 5.3.1 generator exporting `island_tile.glb` (36 tris), `bridge_tile.glb` (220 tris), and `geyser_pedestal.glb` (112 tris).
- **`godot/`**: Godot 4.8 `.NET` project (`NetStorm.Godot`) with custom `.gdshader` effects (`cloud_abyss`, `storm_geyser`, `bridge_ghost`), `AStarGrid2D` syncing, interactive Tetris bridge placement, and Storm Power HUD.

### Quick Start (Build, Test & Run)

```bash
# Build all C# projects and run simulation tests
dotnet build NetStorm.sln
dotnet test tests/NetStorm.Core.Tests/NetStorm.Core.Tests.csproj

# Regenerate starter modular GLB assets via headless Blender
blender --background --python tools/blender/generate_starter_assets.py

# Import assets headlessly and launch Godot 4.8 .NET
godot --headless --path godot --import --quit
godot --path godot
```

**Controls:** `LMB` place bridge · `R` / `RMB` rotate 90° · `Tab` or `1`–`7` switch Tetris shape · `WASD`/Arrows pan · Mouse Wheel zoom.

---

## Prerequisites & Installation (Linux / Fedora)

Run the environment checker at any time:

```bash
chmod +x scripts/check-env.sh && ./scripts/check-env.sh
```

### Required Tools

| Tool | Requirement | Install Notes (Fedora / Linux) |
| :--- | :--- | :--- |
| **Godot 4.8 `.NET` (Mono)** | Official Linux x86_64 `.NET` zip (**avoid Flatpak**) | Download `Godot_v4.8-stable_mono_linux.x86_64.zip` from [godotengine.org/download](https://godotengine.org/download) or [Godot GitHub Releases](https://github.com/godotengine/godot/releases). Extract to `~/.local/opt/godot` and symlink the binary to `~/.local/bin/godot`. |
| **.NET 10 SDK** | Required by Godot 4.8 `.NET` | `sudo dnf install dotnet-sdk-10.0` |
| **Blender** | Native CLI binary (**avoid Flatpak**) | `sudo dnf install blender`, **or** extract the official Linux tarball from [blender.org](https://www.blender.org/download/) to `~/.local/opt/blender` and symlink `~/.local/bin/blender` |
| **Git & GitHub CLI** | VCS & repository operations | `sudo dnf install git` and [cli.github.com](https://cli.github.com/) |

> **Why avoid Flatpak for Godot & Blender?**
> Flatpak sandboxing interferes with Godot finding the system `.NET 10` SDK and complicates headless Blender CLI execution against workspace paths.

### Optional / Recommended Tooling

- **MCP Runners:** `node` / `npx` (for `@coding-solo/godot-mcp`) and `uv` / `uvx` (for `mcp-for-blender`).
- **Interactive Blender MCP Add-on:** After installing Blender, run:
  ```bash
  uvx mcp-for-blender setup
  ```
  Then enable **MCP for Blender** in Blender under **Edit → Preferences → Add-ons** and start the server in the 3D Viewport sidebar (`N` key).
- **Texture & Media Utilities:** `ImageMagick` (`magick`), `ffmpeg`, and `vulkan-tools` (`vulkaninfo`).
- **Neural 3D & Texture Generation (Optional):** For organic props (High Priest, statues) and seamless albedo textures, use a cloud plugin like **Tripo 3D** or local open-weight tools (**TRELLIS**, **ComfyUI**, or `stable-diffusion.cpp`).
- **Visual Reference Material:** Add 3–5 original *NetStorm* screenshots and wiki balance notes into [docs/reference/](docs/reference/README.md).

---

## Repository Structure

```text
netstorm-godot/
├── AGENTS.md                           # Project-wide engineering & asset rules for agents
├── README.md                           # This file
├── docs/
│   ├── technical-agentic-guide.md      # Founding engine comparison & workflow guide
│   └── reference/                      # Visual screenshots & community balance notes
├── scripts/
│   └── check-env.sh                    # Prerequisite check script
├── .agents/
│   ├── skills/
│   │   ├── godot-csharp-architecture/  # Decoupled NetStorm.Core + Godot 4.8 C# patterns
│   │   ├── blender-procedural-assets/  # Headless bpy modeling, budgets & .glb template
│   │   ├── pbr-shader-pipeline/        # Seamless textures, PBR .tres & .gdshader workflows
│   │   └── godot-visual-verification/  # Scene wiring, screenshot capture & visual audit
│   └── plugins/
│       ├── netstorm-mcp/               # Workspace MCP plugin (Godot & Blender servers)
│       └── linux-computer-use/         # KDE Wayland computer-use MCP (kwin-mcp) & skill
├── NetStorm.sln                        # Solution tying Core, Tests & Godot projects
├── src/NetStorm.Core/                  # Pure C# simulation library (net10.0, zero Godot refs)
├── tests/NetStorm.Core.Tests/          # xUnit simulation test suite
├── godot/                              # Godot 4.8 .NET project, scenes, scripts, shaders & .glb assets
└── tools/blender/                      # Headless bpy procedural asset generator scripts
```

---

## Agentic Workflow (Skills & MCP)

### Workspace Skills (`.agents/skills/`)

- **`godot-csharp-architecture`** — Bootstraps and evolves `NetStorm.Core` (zero Godot dependencies) and the Godot 4.8 `.NET` project (`Dictionary<Vector2I, GridTile>`, Tetris bridge rotation `(x, y) -> (-y, x)`, `AStarGrid2D`, Storm Power economy, turret state machines).
- **`blender-procedural-assets`** — Generates modular, beveled `.glb` meshes via headless Blender (`bpy`) with preview renders and includes a starter [export_glb_template.py](.agents/skills/blender-procedural-assets/scripts/export_glb_template.py).
- **`pbr-shader-pipeline`** — Builds seamless tileable albedo textures, derived normal/roughness/AO maps, `.tres` `StandardMaterial3D` resources, and custom `.gdshader` effects (clouds, geysers, lightning, bridge ghosts).
- **`godot-visual-verification`** — Runs the end-to-end scene-wiring and visual inspection loop (import → `.tscn` wiring → screenshot capture → review against `docs/reference/`).

### Workspace MCP Plugin (`.agents/plugins/netstorm-mcp/`)

The bundled plugin configures two stdio MCP servers:
- **`netstorm-godot`** — `npx -y @coding-solo/godot-mcp` (auto-detects `godot` on `$PATH`; override via `GODOT_PATH` env var if installed elsewhere).
- **`netstorm-blender`** — `uvx mcp-for-blender` (connects to the Blender add-on on localhost port `9876`).

The plugin is enabled by default for this workspace now that Godot 4.8 `.NET` and Blender are installed. Manage **NetStorm Godot & Blender MCP** anytime in Antigravity Customizations, and see [.agents/plugins/netstorm-mcp/README.md](.agents/plugins/netstorm-mcp/README.md) for details.

### Linux Computer Use Plugin (`.agents/plugins/linux-computer-use/`)

For interactive GUI testing and visual verification on **KDE Plasma 6 Wayland**, this workspace includes:
- **`linux-computer-use-kwin`** (`kwin-mcp`) — stdio MCP server supporting isolated virtual `kwin_wayland --virtual` sessions (default) and optional live session attachment.
- **`linux-desktop-automation`** skill — safe workflow for launching Godot/Blender, injecting mouse/keyboard input, reading AT-SPI2 trees/app logs, and capturing screenshots.

See [.agents/plugins/linux-computer-use/README.md](.agents/plugins/linux-computer-use/README.md) for installation and setup details.
