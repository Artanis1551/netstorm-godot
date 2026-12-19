# NetStorm: Islands at War — Godot 4.8 Remake (Agent Rules)

Project-wide rules and engineering conventions for AI agents working in this repository.

## 1. Engine & Runtime

- **Engine:** Godot **4.8 `.NET`** (official non-Flatpak Linux zip build so it locates the system .NET SDK).
- **Language & SDK:** C# targeting `net10.0` with `Godot.NET.Sdk/4.8.0`:
  - `<TargetFramework>net10.0</TargetFramework>`
  - `<EnableDynamicLoading>true</EnableDynamicLoading>`
  - `<Nullable>enable</Nullable>`
  - `<LangVersion>latest</LangVersion>`
- **Platform:** Linux-first (Fedora 45 / Vulkan), with clean cross-platform code paths.

## 2. Architecture Separation

Keep game simulation strictly decoupled from Godot engine nodes so core logic is deterministic, fast, and unit-testable without launching the editor:

- `src/NetStorm.Core/` — Pure C# class library (`net10.0`, **zero Godot dependencies**): grid state, bridge math & validation, pathfinding model, Storm Power economy, unit/turret state machines, and match rules.
- `tests/NetStorm.Core.Tests/` — Unit test project (`dotnet test`) verifying simulation invariants.
- `godot/` — Godot 4.8 `.NET` project: `.tscn` scenes, `.tres` resources, `.gdshader` shaders, imported assets (`godot/assets/`), input handling, camera, audio, UI, and thin C# bridge nodes wrapping `NetStorm.Core`.
- `tools/blender/` — Deterministic headless Blender (`bpy`) Python scripts generating modular `.glb` assets.

Do not pull `Godot.*` namespaces into `src/NetStorm.Core/`.

## 3. Core NetStorm Domain Primitives

- **Floating Island Grid:** `Dictionary<Vector2I, GridTile>` holding tile occupancy, owning player/faction, terrain type, and geyser state. Render tiles via `GridMap` or `MultiMeshInstance3D`.
- **Tetris-Shaped Bridges:** Represent shapes as arrays of relative `Vector2I` offsets. Rotate 90° on keypress with `(x, y) -> (-y, x)`. Preview placements with a translucent ghost shader before validating placement against the grid dictionary.
- **Pathfinding (Harvesters & High Priest):** Use Godot's `AStarGrid2D` synced from the grid dictionary so adding or destroying bridge/island tiles updates pathability immediately without rebaking a NavMesh.
- **Storm Power & Turrets:** Run economy ticks on a fixed simulation step (`Timer` or `_PhysicsProcess` accumulator). Model Harvesters, High Priest, Cannons, Disc Throwers, and Sun/Rain/Wind turrets as explicit, testable state machines.

## 4. Asset & Visual Cohesion Standards

- **Style:** Stylized isometric 3D surpassing the 1997 256-color pre-rendered sprites with real-time directional lighting, dynamic shadows, custom shaders, and resolution independence (1440p/4K).
- **Grid Metrics:** `1.0m` per grid tile (`X`/`Z` plane in Godot, `+Y` up). Mesh origins sit at tile base center (`y = 0`) so tiles and turrets snap cleanly.
- **Procedural & Hybrid High-Detail Modeling (`bpy` + local TRELLIS):** Enforce consistent bevel/chamfer widths, clean UVs, outward normals, and RTX 4070 high-detail budgets:
  - Sculpted modular tiles (`island_tile`, `bridge_tile`, `geyser_pedestal` in `generate_starter_assets.py`): `~1,500–4,500` tris
  - Sculpted mechanical turrets & fortifications (`generate_high_detail_turrets.py`): `~2,500–7,000` tris
  - Hero structures & organic units (`altar`, `temple`, `sun_workshop`, `unit_high_priest`, `golem`, `unit_harvester`, `whirligig`, `sun_balloon`): local RTX 4070 **Microsoft TRELLIS** (`batch_generate.py` → `normalize_trellis_glbs.py`, `~30k–100k` tris, embedded `1024×1024` JPEG PBR textures, grounded `min_z = 0.0`)
- **Exports & Materials:** Export `.glb` assets to `godot/assets/models/`. Pair seamless `2048×2048` AI-synthesized albedo textures with derived normal, roughness, AO, and height maps (`tools/textures/build_realistic_pbr_2k.py`) bundled into `.tres` `StandardMaterial3D` resources under `godot/assets/materials/` (world-triplanar on islands/cliffs; deep parallax heightmaps on UV-mapped bridges, structures, and metals). Do not overwrite native TRELLIS baked PBR materials in `GameWorld.cs`.
- **Shaders:** Place custom GLSL shaders (`.gdshader`) under `godot/assets/shaders/` (cloud abyss, Storm Power geysers, lightning arcs, bridge-placement ghost).
- **References:** Check `docs/reference/` for target silhouettes, palette, and balance notes when available.

## 5. Verification & Documentation

- **Simulation Changes:** Run `dotnet build` and `dotnet test` for changes under `src/NetStorm.Core/` or `tests/`.
- **Asset / Scene / Shader Changes:** Render a Blender preview image for new procedural `.glb` meshes and run visual verification in Godot (inspect scale, normals, lighting, grid snapping, and seams).
- **Headless Godot Check:** Verify scenes/scripts load cleanly via `godot --headless --path godot --quit` once the Godot project is initialized.
- **README Maintenance:** Always update `README.md` when project structure, prerequisites, tooling, or workflows change.
