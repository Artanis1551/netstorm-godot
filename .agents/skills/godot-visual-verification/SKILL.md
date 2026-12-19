---
name: godot-visual-verification
description: >-
  Runs the end-to-end Godot 4 MCP loop: importing `.glb` assets, wiring
  `.tscn` scenes (collision shapes, materials/shaders, C# scripts), capturing
  viewport screenshots, and auditing scale, normals, lighting, and grid
  snapping against `docs/reference/`. Use after generating assets, creating or
  editing scenes, or modifying shaders and lighting.
---

# Godot Scene Wiring & Visual Verification

## End-to-End Loop

1. **Asset Check:** Confirm target `.glb` meshes exist under `godot/assets/models/` and textures/materials/shaders exist under `godot/assets/`.
2. **Import & Project Refresh:** Let Godot import new assets (via the `netstorm-godot` MCP server or `godot --headless --path godot --import --quit`).
3. **Scene Wiring (`.tscn`):**
   - Prefer the `netstorm-godot` MCP server when connected to create/edit scenes, instance `.glb` meshes, attach `CollisionShape3D` nodes, assign `.tres` materials/shaders, and attach C# scripts.
   - Ensure tileable assets align strictly to `1.0m` grid spacing with base at `y = 0`.
4. **Capture Screenshots:**
   - Capture editor or running-game viewport screenshots via the Godot MCP tool or a small Godot capture script (`get_viewport().get_texture().get_image().save_png(...)`).
   - Include at least one isometric gameplay-angle shot and one closer detail shot when inspecting turrets, bridges, or shaders.
5. **Visual Audit Checklist:**
   - **Scale & Snapping:** Adjacent island tiles and bridge pieces meet cleanly with no unintended gaps or z-fighting.
   - **Normals & Bevels:** No dark/inverted faces; directional light catches chamfered edges cleanly.
   - **Lighting & Contrast:** Islands, bridges, turrets, and Harvesters separate cleanly from the swirling cloud abyss below.
   - **Reference Cohesion:** Compare silhouettes, proportions, and palette against `docs/reference/` when screenshots are present.
   - **Shaders:** Verify ghost bridge previews, geyser glows, and cloud motion look crisp without blowing out highlights.
6. **Iterate:** Fix defects in the originating Blender script, shader, material, or `.tscn` scene (avoid patching imported `.glb` internals by hand), then re-verify.
