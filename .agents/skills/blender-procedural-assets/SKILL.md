---
name: blender-procedural-assets
description: >-
  Generates deterministic, low-poly modular 3D assets (floating island blocks,
  Tetris bridges, geyser pedestals, turrets, temples) using headless Blender
  (`bpy`) Python scripts and exports grid-snapped `.glb` files with preview
  renders. Use when creating or iterating on procedural 3D meshes in
  `tools/blender/` or exporting models into `godot/assets/models/`.
---

# Blender Procedural Assets (`bpy`)

## Coordinate, Grid & Style Standards

- **Tile Unit:** `1.0m` per grid cell (`X`/`Z` horizontal in Godot, `+Y` up). Blender is Z-up; use glTF export's default `export_yup=True` so exported `.glb` assets align cleanly with Godot.
- **Origin / Pivot:** Place mesh origin at the tile base center (`z = 0` in Blender, mapping to `y = 0` in Godot) so assets snap to the grid without manual offsets.
- **Bevels & Cohesion:** Apply consistent chamfer/bevel widths (e.g., `0.03m`–`0.05m`, 1–2 segments) so directional lighting catches stylized edges consistently across all assets.
- **Triangle Budgets:**
  - Terrain / island blocks: `< 300` tris
  - Modular bridge segments: `< 400` tris
  - Turrets / geyser pedestals / structures: `< 2,500` tris
- **Clean Geometry:** Recalculate normals outward, apply scale/rotation transforms, create non-overlapping UVs (smart UV project or box projection scaled to `1.0m` world units), and assign named material slots matching Godot `.tres` materials.

## Workflow

1. Start from [export_glb_template.py](./scripts/export_glb_template.py) when creating a new script under `tools/blender/<asset_name>.py`.
2. Run Blender headlessly to produce both the `.glb` export and an isometric preview PNG:
   ```bash
   blender --background --python tools/blender/<asset_name>.py -- \
     --out godot/assets/models/<asset_name>.glb \
     --preview tools/blender/previews/<asset_name>.png
   ```
3. Keep preview renders in `tools/blender/previews/` (gitignored).
4. Record vertex/triangle counts printed by the script and confirm they stay within budget.
5. Visually inspect the rendered PNG (silhouette, bevels, normals, proportions, grounding at `z = 0`) and compare against `docs/reference/` if available.

## Validation

- Confirm the `.glb` exists, is non-empty, and respects the triangle budget.
- Visually inspect the isometric preview image before wiring the asset into a Godot `.tscn` scene.
- Verify the script runs cleanly end-to-end with `--background` and zero unhandled tracebacks.
