# Rebuilding *NetStorm: Islands at War* on Linux

This guide summarizes engine options, architecture mapping, rendering capabilities, and an agentic asset-generation workflow for building a modernized remake of *NetStorm: Islands at War* on Linux.

---

## 1. Engine Comparison on Linux

### Unreal Engine 5

* **Official Support:** Supported natively on Linux (primarily tested on Ubuntu 22.04 and Rocky Linux 8) with pre-compiled binaries or source builds.
* **Tooling:** Visual Studio Code or JetBrains Rider with Unreal's custom Clang toolchain; uses **Vulkan** (8 GB+ VRAM recommended; NVIDIA 570+ or AMD RADV 24.2.8+).
* **Pros for *NetStorm*:** Grid-based isometric gameplay avoids heavy Nanite/Lumen bottlenecks and marketplace plugin dependencies. Core logic can live in C++ with visuals/VFX in Blueprints.
* **Caveats:** No native Epic Games Launcher (Fab/Quixel asset management requires workarounds), many third-party plugins are Windows-only, and cross-compiling Windows `.exe` builds from Linux requires extra setup.

### Godot 4 (Recommended)

* **First-Class Linux Citizen:** Lightweight binary (< 100 MB), instant startup, and widely developed on Linux by core maintainers.
* **Workflow:** Official **.NET build** (Godot 4.8 as of December 2026) pairs cleanly with VS Code or Rider. Core simulation can live in pure C# (even a separate zero-dependency class library for testing/dedicated server).
* **Cross-Platform Exporting:** Export templates download directly inside the editor to build for Linux, Windows, and Web from Linux (note: C#/.NET Web exports carry extra caveats compared to GDScript).
* **Version Control:** Scenes (`.tscn`), resources (`.tres`), and scripts are clean, human-readable text files.
* **Linux Setup Tip:** Download the official Godot `.NET` zip directly from `godotengine.org` rather than using Flatpak, as Flatpak sandboxing can interfere with locating your system .NET SDK.

---

## 2. Mapping *NetStorm* Systems to Godot 4

| *NetStorm* System | Godot 4 Implementation |
| :--- | :--- |
| **Floating Island Grid** | A C# `Dictionary<Vector2I, GridTile>` holding occupancy, ownership, and geyser states. Rendered with `GridMap` or `MultiMeshInstance3D` (or `TileMapLayer` for 2D isometric). |
| **Tetris-Shaped Bridges** | Array of relative `Vector2I` offsets rotated by 90° on keypress: $(x, y) \to (-y, x)$. Preview with a translucent ghost mesh before validating against the grid dictionary. |
| **Harvesters & High Priest** | Built-in `AStarGrid2D` class—handles dynamic obstacles out of the box so adding/destroying bridge tiles updates pathfinding immediately without rebaking a NavMesh. |
| **Storm Power & Turrets** | Lightweight `Node` manager running on a `Timer` or `_PhysicsProcess` tick for economy, plus simple state machines for Cannons, Disc Throwers, and Sun/Rain/Wind turrets. |

---

## 3. Godot's Next-Gen Rendering Roadmap

* **Ray Tracing & Path Tracing (In Progress):**
  * **Mainline Vulkan RT:** Foundational vendor-agnostic Vulkan ray-tracing plumbing began landing in Godot 4.7.
  * **NVIDIA Path-Traced Fork:** At GDC 2026, NVIDIA released an MIT-licensed fork (`NVIDIA-RTX/godot`) adding real-time path tracing and DLSS Ray Reconstruction via Vulkan.
* **Nanite Equivalent:** Not on the mainline roadmap. For stylized/isometric 3D games, automatic mesh LODs and GPU instancing (`MultiMeshInstance3D`) remain far lighter and more efficient.
* **Global Illumination:** Uses **SDFGI** (real-time dynamic GI), **VoxelGI**, and **LightmapGI**, with ongoing work on a next-gen successor (**HDDAGI**).

---

## 4. Agentic Asset-Generation Workflow

Because *NetStorm* relies on modular floating islands, repeating bridges, and stylized turrets rather than photorealistic humans, it is ideal for an automated AI-assisted asset pipeline:

### 3D Models

* **Procedural Modeling via Headless Blender (`bpy`):** Best for bridges, island blocks, geyser pedestals, and mechanical turrets. Coding agents write Python scripts, execute Blender via CLI, render preview images, and export clean `.glb` files with exact grid-snapping dimensions, low triangle counts, and clean UVs.
* **Neural Text/Image-to-3D via MCP:** Best for organic props, statues, and the High Priest. Agents connect to a 3D-generation MCP server (or local open-weight models like **TRELLIS**), trigger automatic remeshing for a low-poly budget, and save textured `.glb` files directly into `res://assets/`.

### Seamless Textures & Shaders

* **Tileable Albedo Maps:** Generated via local diffusion runners (e.g., `stable-diffusion.cpp` or ComfyUI) or APIs with seamless/circular tiling enabled and flat diffuse prompts (`"orthographic top-down view, even flat diffuse lighting, no shadows"`).
* **PBR Material Bundling:** Scripts derive normal, roughness, and ambient occlusion maps and bundle them into Godot `.tres` `StandardMaterial3D` resources.
* **Custom Shaders (`.gdshader`):** Swirling clouds beneath islands, glowing storm-power geysers, lightning arcs, and translucent bridge-placement ghosts can be written directly as lightweight GLSL shaders.

### End-to-End MCP Loop

1. **Asset Generation:** Agent produces `.glb` meshes and seamless PNG textures into `res://assets/`.
2. **Scene Wiring:** Using a Godot MCP server connected to the live editor, the agent creates `.tscn` scenes, attaches collision shapes, assigns materials/shaders, and wires up C# scripts.
3. **Visual Verification:** Agent captures screenshots from the editor/game window to inspect scale, normals, and lighting, iterating as needed.

---

## 5. Visual Quality & Reference Material

* **Better Than the Original:** The 1997 original used pre-rendered 256-color 2D isometric sprites at low resolution. A modern Godot 4 build effortlessly surpasses it with real-time directional lighting, dynamic shadows, custom shaders, and 1440p/4K resolution independence.
* **Maintaining Cohesion:** Enforce a strict color palette, consistent bevel/chamfer rules in Blender scripts, and a unified master shader so AI-assisted assets feel deliberately stylized.
* **No Original Installation Required:** Web screenshots, gameplay videos, and fan wikis provide ample reference for silhouettes, colors, and UI. Placing 3–5 reference screenshots directly in a `docs/reference/` folder gives multimodal agents concrete targets. Community wikis and open-source reverse-engineering notes cover balance numbers (Storm Power costs, build timers, turret stats) without needing to extract legacy binaries.