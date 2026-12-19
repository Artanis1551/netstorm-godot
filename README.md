# netstorm-godot

A modernized 3D isometric remake of ***NetStorm: Islands at War*** built with **Godot 4.8 `.NET` (C# / .NET 10)** on Linux, designed around an agentic workflow using procedural Blender (`bpy`) assets, custom GLSL shaders, Antigravity workspace skills, and Godot/Blender MCP servers.

See [docs/technical-agentic-guide.md](docs/technical-agentic-guide.md) for the full founding technical guide and architecture rationale.

---

## Current Status

Playable modernized vertical slice featuring the gothic sky-realm visual overhaul, core *NetStorm* mechanics, and the 12-mission Nimbus Campaign:
- **`src/NetStorm.Core/`** (`net10.0`, zero Godot dependencies): `GridCoord`, `GridTile`, `IslandGrid` (with `TileKind.Temple` & `TryConsecrateGeyser`), `GridPathfinder`, `BridgePiece` / `BridgePlacementValidator`, `BridgeHand` (3-slot randomized Tetris hand), `StormEconomy`, `HarvesterUnit` (with path-reachability check), `HighPriestUnit`, `FuryAlignment`, `TurretStateMachine`, 11-entry `TurretCatalog` (with HP & Rain Tower self-regen), `TurretInstance`, `TurretPlacementValidator`, `CombatSystem` (bridge damage, severing & cascading collapse of disconnected bridges/turrets), `SacrificeSystem` (5-rune Altar ritual), `EnemyAiController` (multi-profile autonomous AI), and `CampaignCatalog` (12 missions across Training + Campaigns 1–3).
- **`tests/NetStorm.Core.Tests/`**: **39 passing xUnit tests** covering bridge math, placement validation, dynamic pathfinding, Harvester/Priest unit loops, Storm Power economy ticks, combat & bridge-severing cascades, 5-rune Altar sacrifice rituals, enemy AI behavior, and campaign catalog invariants.
- **`tools/blender/`**: Headless Blender 5.3.1 generators exporting **19 low-poly `.glb` models** under budget across `generate_starter_assets.py` (jagged mossy mountain islands & gothic arched bridges), `generate_turrets_and_units.py` (`geyser_pedestal`, `temple`, `turret_cannon`, `turret_disc`, `turret_sun`, `turret_rain`, `turret_wind`, `unit_harvester`, `unit_high_priest`), and `generate_netstorm_universe.py` (`altar`, `sun_workshop`, `golem`, `sun_blocker`, `crossbow`, `whirlibase`, `whirligig`, `sun_balloon`), plus **Cycles GPU (`OPTIX` / RTX 4070)** showcase scripts (`render_cycles_showcase.py`, `render_cycles_netstorm_v2.py` in `8.58s`).
- **`tools/textures/` & `godot/assets/`**: **6 seamless 512×512 PBR material sets** (`island_moss_stone`, `altar_rune_stone`, `gothic_bronze`, `island_stone`, `bridge_deck`, `turret_metal`) bundled into `godot/assets/materials/*.tres`, **7 custom `.gdshader` shaders** (`cloud_abyss`, `cloud_mist_layer`, `storm_geyser`, `bridge_ghost`, `lightning_arc`, `sacrifice_beam`, `bridge_dissolve`), plus local **ComfyUI CUDA** seamless-albedo API workflow (`comfyui_seamless_albedo.py`, `workflows/seamless_albedo_api.json`).
- **`godot/`**: Godot 4.8 `.NET` project (`NetStorm.Godot`) with **RTX 4070 Vulkan Forward+** GI/VFX (`StormVfxController`: SDFGI, SSAO, SSIL, volumetric fog, HDR bloom, dual-layer parallax storm clouds with sheet-lightning, GPU geyser/mist/impact-spark particles), `CampaignUiController` gothic-bronze HUD & **12-mission Campaign Map** (`M`, persisted to `user://campaign_progress.json`), 3-slot Bridge Hand, tech-unlocked 11-item Build Dock, `AStarGrid2D` pathfinding, Golem Priest capture → 5-rune Altar sacrifice vortex, live enemy bridge severing + cascading collapse, orbiting Whirligigs, drifting Sun Balloons, and `K` Skirmish & Sacrifice showcase.

### Quick Start (Build, Test & Run)

```bash
# Build all C# projects and run simulation tests
dotnet build NetStorm.sln
dotnet test tests/NetStorm.Core.Tests/NetStorm.Core.Tests.csproj

# Regenerate modular GLB assets & Cycles GPU (OPTIX) showcases via headless Blender
blender --background --python tools/blender/generate_starter_assets.py
blender --background --python tools/blender/generate_turrets_and_units.py
blender --background --python tools/blender/generate_netstorm_universe.py
blender --background --python tools/blender/render_cycles_showcase.py
blender --background --python tools/blender/render_cycles_netstorm_v2.py

# Regenerate seamless 512x512 PBR textures (deterministic pure Python + PIL)
python3 tools/textures/generate_pbr_textures.py

# Local ComfyUI CUDA (RTX 4070, zero nvcc needed)
./scripts/setup-comfyui.sh               # add --download-sd-turbo for compact checkpoint
comfyui                                  # serves http://127.0.0.1:8188
python3 tools/textures/comfyui_seamless_albedo.py --name rune_stone --prompt "ancient carved storm rune stone"

# Containerized local Microsoft TRELLIS (rootless Podman, CUDA 12.1, RTX 4070 SM 8.9)
./scripts/setup-trellis.sh               # builds localhost/netstorm-trellis:latest & links ~/.local/bin/trellis
trellis check                            # verifies nvidia-smi, PyTorch CUDA, xformers, spconv, kaolin, nvdiffrast
trellis generate --image docs/reference/statue.png --out godot/assets/models/statue.glb
trellis demo                             # Gradio web UI on http://127.0.0.1:7860

# Import assets headlessly and launch Godot 4.8 .NET
godot --headless --path godot --import --quit
godot --path godot
```

> **TRELLIS 12 GB VRAM Tuning:** The container defaults to `ATTN_BACKEND=xformers`, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, `--simplify 0.95`, and `--texture-size 512`. Model weights (~6 GB) download on first run into persistent `~/.cache/huggingface`. No host `nvcc` or `nvidia-container-toolkit` is required — `run-trellis.sh` dynamically bind-mounts host `/usr/lib64` NVIDIA libs into rootless Podman with `--security-opt label=disable`.

**Controls:** `B` Bridge · `T` Build · `P` Priest · `G` Train Golem · `M` Campaign Map · `K` Skirmish & Sacrifice showcase · `1`–`3` Bridge Hand · `R`/`RMB` Rotate 90° · `Tab` Cycle · `LMB` Act/Place · `WASD`/Arrows Pan · Wheel Zoom.

## Progress Screenshots

Captured at **1920×1080** on **Vulkan 1.4.357 — Forward+ (`NVIDIA GeForce RTX 4070`)** and **Blender 5.3.1 Cycles GPU (`OPTIX`, `8.58s`)**:

| Cycles GPU (`OPTIX`) v2 NetStorm Universe | Live Battle & 5-Rune Altar Sacrifice (`K`) |
| :---: | :---: |
| ![Cycles v2 Diorama](docs/screenshots/08_cycles_netstorm_universe.png) | ![Live Battle and Sacrifice](docs/screenshots/11_live_battle_and_sacrifice.png) |

| 12-Mission Campaign Archives (`M`) | Campaign Gameplay (`[C1-1] The War Begins`) |
| :---: | :---: |
| ![Campaign Map Overlay](docs/screenshots/10_campaign_map_overlay.png) | ![Campaign Gameplay](docs/screenshots/09_netstorm_campaign_gameplay.png) |

| Victory Modal & Tech Unlock | NetStorm Universe `.glb` Lineup (8 New Models) |
| :---: | :---: |
| ![Victory Modal](docs/screenshots/11b_victory_and_sacrifice_modal.png) | ![NetStorm Universe Lineup](docs/screenshots/01b_netstorm_universe_lineup.png) |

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
├── godot/                              # Godot 4.8 .NET project, scenes, scripts, shaders, PBR & .glb assets
└── tools/
    ├── blender/                        # Headless bpy procedural asset generator scripts
    ├── textures/                       # Seamless PBR texture generator & ComfyUI workflow
    └── trellis/                        # Rootless Podman CUDA 12.1 TRELLIS image-to-3D pipeline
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
