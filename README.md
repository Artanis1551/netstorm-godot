# netstorm-godot

A modernized 3D isometric remake of ***NetStorm: Islands at War*** built with **Godot 4.8 `.NET` (C# / .NET 10)** on Linux, designed around an agentic workflow using procedural Blender (`bpy`) assets, custom GLSL shaders, Antigravity workspace skills, and Godot/Blender MCP servers.

See [docs/technical-agentic-guide.md](docs/technical-agentic-guide.md) for the full founding technical guide and architecture rationale.

---

## Current Status

Playable modernized vertical slice featuring the **authentic 1997 *NetStorm* remastered art direction** (sunlit lush emerald meadow islands over stratified terracotta cliffs, luminous azure & billowing white cumulus sky, slender interlocking sandstone-and-timber Tetris bridges, sculpted classic turrets, and hybrid local **ComfyUI SDXL + RTX 4070 TRELLIS + Blender** hero models), the **authentic *NetStorm* game shell** (live-3D Main Menu, atmospheric procedural music/SFX, Nimbian War College tutorials, Pause/Options), core *NetStorm* mechanics, and the 12-mission Nimbus Campaign:
- **`src/NetStorm.Core/`** (`net10.0`, zero Godot dependencies): `GridCoord`, `GridTile`, `IslandGrid` (with `TileKind.Temple` & `TryConsecrateGeyser`), `GridPathfinder`, `BridgePiece` / `BridgePlacementValidator`, `BridgeHand` (3-slot randomized Tetris hand), `StormEconomy`, `HarvesterUnit` & `HighPriestUnit` (with `FrostSlow` status effects & speed scaling), `FuryAlignment`, `TurretStateMachine`, 11-entry `TurretCatalog` (with HP, Rain Tower self-regen, `FrostSlow` tick scaling, & `SunWorkshop` income/Golem cost discount), `TurretInstance`, `TurretPlacementValidator`, `CombatSystem` (bridge damage, severing & cascading collapse, **`SunBlocker` directional beam interception**, **`TryRepairBridge`**, & **load-bearing `FindHighestValueBridgeTarget` BFS scoring**), `SacrificeSystem` (5-rune Altar ritual), `EnemyAiController` (multi-profile AI + **`AiDifficulty`: Novice / HighPriest / StormLord**), `MatchStats` (post-battle telemetry), `CampaignCatalog` (12 missions + **`RivalDialogue`** lore cards), `SkirmishGenerator` (deterministic 3–6 island Fury-themed procedural archipelago), and `TutorialTracker` (interactive Nimbian War College step progression for `T1` & `T2`).
- **`tests/NetStorm.Core.Tests/`**: **60 passing xUnit tests** covering bridge math, placement validation, dynamic pathfinding, Harvester/Priest unit loops, Storm Power economy ticks, combat & bridge-severing cascades, Sun Blocker interception, bridge repair, load-bearing bridge targeting, Rain frost slow, Workshop Golem discounts, `AiDifficulty` scaling, `MatchStats`, 5-rune Altar sacrifice rituals, enemy AI behavior, campaign catalog & rival dialogue invariants, procedural `SkirmishGenerator`, and `TutorialTracker` progression.
- **`tools/audio/` & `godot/assets/audio/`**: Pure Python stdlib synthesizer (`generate_netstorm_audio.py`) creating **18 deterministic 22,050 Hz 16-bit PCM mono WAV files** (`2.1M` total): 3 seamless click-free loops (`bgm_nimbus_menu`, `bgm_battle_storm`, `amb_sky_wind`) and 15 crisp UI/combat/ritual SFX wired via `StormAudioController.cs` (persisted to `user://settings.json`).
- **`tools/blender/` & `tools/trellis/`**: **19 high-detail authentic `.glb` models** (`godot/assets/models/`, all grounded `min_z = 0.0`):
  - **3 sculpted modular tiles** via `generate_starter_assets.py` (`island_tile` 1,336t emerald grass cap overhanging warm stratified brown cliff, `bridge_tile` 1,512t slender cross-shaped sandstone-and-timber Tetris sky-bridge w/ corner pegs & struts, `geyser_pedestal` 480t rocky brown earth crater w/ 7 glowing turquoise Storm Crystals).
  - **8 sculpted high-detail authentic turrets & fortifications** via `generate_high_detail_turrets.py` (`turret_cannon` Tesla Cannon, `turret_disc` giant spoked golden Sun Disc Thrower, `turret_sun` 12-ray sunburst halo, `turret_rain` frosted aqua ice-crystal fins, `turret_wind` 4 cream-canvas windmill sails, `crossbow` oak-timber & brass, `whirlibase` oak-and-sandstone sky-dock, `sun_blocker` radiant Sun-Face bastion — `2,952`–`6,446` tris each).
  - **8 authentic hero models (hybrid TRELLIS + Blender)**: 6 local RTX 4070 **Microsoft TRELLIS** models via `trellis batch` (`batch_generate.py` CPU-staged with mesh-first decoding, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, and `(seed, ss_cfg)` OOM fallback) → `normalize_trellis_glbs.py` (`temple`, `sun_workshop`, `unit_high_priest` & `golem` **w/ studio plinth discs trimmed cleanly for grounded grass footing**, `sun_balloon`, plus `whirligig` w/ attached 4-blade oak-and-brass overhead rotor — `1024×1024` baked JPEG PBR textures), paired with 2 razor-sharp sculpted Blender hero models: `altar` (`generate_altar_authentic.py`, 8,600t stepped Mesoamerican 5-pillar Sacrificial Altar) and `unit_harvester` (`generate_harvester_authentic.py`, 4,564t oak-lotus & bronze-ring turquoise crystal cradle).
  - **Cycles GPU (`OPTIX` / RTX 4070)** showcases: `render_cycles_netstorm_v4.py` (`2.73s`, authentic sunlit Nimbus diorama) & legacy `render_cycles_netstorm_v3.py` / `render_cycles_netstorm_v2.py` / `render_cycles_showcase.py`.
- **`tools/textures/` & `godot/assets/`**: **6 seamless `2048×2048` AI PBR material sets** (`island_moss_stone` sunlit emerald grass, `island_stone` warm terracotta cliff rock, `bridge_deck` weathered buff-tan sandstone, `altar_rune_stone` travertine ashlar blocks, `gothic_bronze` hammered antique gold-bronze, `turret_metal` brushed dark forged gunmetal — 30 maps: `albedo`, `normal`, `roughness`, `ao`, `height`) synthesized via local **ComfyUI SDXL Turbo** (`comfyui_netstorm_batch.py`) and built by `build_realistic_pbr_2k.py`, bundled into `godot/assets/materials/*.tres` (world-triplanar on islands/cliffs; deep parallax heightmaps on UV-mapped bridges/structures/metals), plus **7 custom `.gdshader` shaders** (including crease-free **2D quintic gradient Perlin noise** `cloud_abyss` & `cloud_mist_layer` with `fog_disabled`, `storm_geyser`, `bridge_ghost`, `lightning_arc`, `sacrifice_beam`, `bridge_dissolve`).
- **`godot/`**: Godot 4.8 `.NET` project (`NetStorm.Godot`) with **RTX 4070 Vulkan Forward+** GI/VFX (`StormVfxController`: bright sunlit `ProceduralSkyMaterial`, SDFGI, SSAO, SSIL, airy volumetric fog, HDR bloom, live VFX toggle, dual-layer smooth cumulus clouds, GPU geyser/mist/impact-spark particles, **collapse debris chunks, muzzle flashes, golden Sun Blocker deflection waves, and frost bursts**), **living animations & distinct per-turret projectiles** (24 rad/s spinning Whirligig rotors, Wind/Disc turret motion, kickback recoil spring, floating damaged HP bars, flying golden discs, cyan bolts, clustered frost shards, wind vortex rings, sky-orb bombs, and contact shadows), **`MinimapControl` (`NIMBUS RADAR`)** with combat pings & click-to-jump, **RMB/MMB drag panning** (quick RMB rotates bridges), `GameMenuController` (**Main Menu**, **Custom Skirmish & Sandbox modal**, **Mission Briefing Scroll w/ Rival High Priest Taunts**, **Nimbian War College** tutorials, **Pause Menu**, **Options & Controls** modal w/ persistent `user://settings.json`), `CampaignUiController` gothic-bronze HUD, **Post-Battle Statistics panel**, & **12-mission Campaign Map** (`M`, persisted to `user://campaign_progress.json`), 3-slot Bridge Hand, tech-unlocked 11-item Build Dock, `AStarGrid2D` pathfinding, Golem Priest capture → 5-rune Altar sacrifice vortex, bridge repair (`E`), load-bearing bridge severing + cascading collapse, and `F4`/`K` hotkeys.

### Quick Start (Build, Test & Run)

```bash
# Build all C# projects and run simulation tests
dotnet build NetStorm.sln
dotnet test tests/NetStorm.Core.Tests/NetStorm.Core.Tests.csproj

# Regenerate procedural atmospheric music, wind ambience, and 15 SFX WAVs (Python stdlib only)
python3 tools/audio/generate_netstorm_audio.py

# Local ComfyUI CUDA (RTX 4070, zero nvcc needed) & authentic NetStorm SDXL batch
./scripts/setup-comfyui.sh               # add --download-sd-turbo for compact checkpoint
comfyui                                  # serves http://127.0.0.1:8188
python3 tools/textures/comfyui_netstorm_batch.py

# Rebuild seamless 2048x2048 PBR maps from raw AI sources (pure Python + Pillow)
python3 tools/textures/build_realistic_pbr_2k.py

# Regenerate sculpted modular tiles, authentic turrets, Altar & Crystal Harvester via headless Blender
blender --background --python tools/blender/generate_starter_assets.py
blender --background --python tools/blender/generate_high_detail_turrets.py
blender --background --python tools/blender/generate_harvester_authentic.py
blender --background --python tools/blender/generate_altar_authentic.py

# Run resumable local Microsoft TRELLIS batch (RTX 4070, CPU-staged, mesh-first decoding) & normalize
trellis batch --manifest tools/trellis/manifest.json --simplify 0.88 --texture-size 1024 --seed 42
blender --background --python tools/blender/normalize_trellis_glbs.py

# Render Cycles GPU (OPTIX) authentic sunlit NetStorm showcase diorama
blender --background --python tools/blender/render_cycles_netstorm_v4.py

# Import assets headlessly and launch Godot 4.8 .NET
godot --headless --path godot --import --quit
godot --path godot
```

> **TRELLIS 12 GB VRAM Tuning:** Single-asset generation uses `ATTN_BACKEND=xformers`, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, `--simplify 0.95`, and `--texture-size 512`. `trellis batch` stages inactive sub-models on CPU between stages, drops `slat_decoder_rf`, decodes `slat_decoder_mesh` **before** `slat_decoder_gs` (avoiding `flexicubes` peak VRAM contention), and retries across `(seed, ss_cfg)` pairs on OOM. Raw AI intermediates (`tools/textures/ai_sources/`, `tools/trellis/concepts/`, `tools/trellis/raw_glbs/`) are gitignored.

**Controls:** `F4` Center on Temple · `Esc` Pause / Back · `B` Bridge · `T` Build · `E` Repair Bridge (10 SP) · `P` Priest · `G` Train Golem · `M` Campaign Map · `K` Skirmish & Sacrifice showcase · `1`–`3` Bridge Hand · `R`/Quick `RMB` Rotate 90° · `Tab` Cycle · `LMB` Act/Place · `WASD`/Arrows or `RMB`/`MMB` Drag Pan · Wheel Zoom.

## Progress Screenshots

Captured at **1920×1080** on **Vulkan 1.4.357 — Forward+ (`NVIDIA GeForce RTX 4070`)** and **Blender 5.3.1 Cycles GPU (`OPTIX`, `2.73s`)**:

| Smooth Clouds, Bridges & `NIMBUS RADAR` (`24`) | Custom Skirmish & Sandbox Setup (`25`) |
| :---: | :---: |
| ![Smooth Clouds and Minimap](docs/screenshots/24_smooth_clouds_minimap_projectiles.png) | ![Custom Skirmish Setup](docs/screenshots/25_custom_skirmish_setup.png) |

| Rival High Priest Briefing Scroll (`26`) | Victory & Battle Statistics (`27`) |
| :---: | :---: |
| ![Rival Briefing Dialogue](docs/screenshots/26_briefing_rival_dialogue.png) | ![Victory Match Stats](docs/screenshots/27_victory_match_stats.png) |

| Cycles GPU (`OPTIX`) v4 Authentic Diorama | Authentic 8-Hero Lineup (Trimmed Plinths) |
| :---: | :---: |
| ![Cycles v4 Authentic NetStorm Diorama](docs/screenshots/20_cycles_authentic_netstorm.png) | ![Authentic Hero Lineup](docs/screenshots/20a_netstorm_authentic_trellis_lineup.png) |

| Main Menu (Live Sunlit 3D Nimbus) | Close-Up Heroes & Turrets (`[C1-2]`) |
| :---: | :---: |
| ![Main Menu Authentic](docs/screenshots/23_authentic_netstorm_main_menu.png) | ![Authentic Close-Up](docs/screenshots/22_authentic_netstorm_closeup.png) |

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
