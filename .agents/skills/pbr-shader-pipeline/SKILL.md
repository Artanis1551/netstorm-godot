---
name: pbr-shader-pipeline
description: >-
  Guides creation and processing of seamless tileable albedo textures, derived
  normal/roughness/AO maps, Godot 4 `.tres` `StandardMaterial3D` resources, and
  custom `.gdshader` GLSL shaders (cloud abyss, glowing Storm Power geysers,
  lightning arcs, translucent bridge-placement ghosts). Use when authoring
  textures, materials, or shaders under `godot/assets/`.
---

# PBR Texture & Shader Pipeline

## Directory Conventions

- `godot/assets/textures/` — Seamless PNG source textures (`<name>_albedo.png`, `<name>_normal.png`, `<name>_roughness.png`, `<name>_ao.png`).
- `godot/assets/materials/` — Godot `.tres` `StandardMaterial3D` or `ShaderMaterial` resources.
- `godot/assets/shaders/` — Custom Godot 4 `.gdshader` GLSL shaders.

## Seamless Texture Workflow

1. **Albedo Prompt / Generation Rules:**
   - Enable seamless/circular tiling when generating with local diffusion (`stable-diffusion.cpp`, ComfyUI) or an image API.
   - Request flat, even diffuse lighting with no directional shadows or highlights:
     `"orthographic top-down view, even flat diffuse lighting, no shadows, stylized stone tile surface"`
   - Keep palette restrained and cohesive with `docs/reference/`.
2. **Derive PBR Maps:**
   - Derive grayscale height → roughness (`_roughness.png`), subtle ambient occlusion (`_ao.png`), and tangent-space normal (`_normal.png`, OpenGL `+Y` convention for Godot) via Python/NumPy/Pillow or ImageMagick (`magick`).
3. **Seam Verification:**
   - Offset the image by 50% horizontally and vertically with ImageMagick to inspect wrapping seams visually:
     ```bash
     magick input.png -roll +50%+50% /tmp/seam_check.png
     ```
   - Fix visible seams before generating derived maps.

## Material Bundling (`.tres`)

- Create reusable `StandardMaterial3D` `.tres` files referencing textures with `res://assets/textures/...` paths.
- Use consistent `uv1_scale` / `uv1_triplanar` settings so stone/metal texel density matches the `1.0m` grid unit.
- Prefer normal/roughness variation over overly noisy albedo maps for clean isometric readability.

## Custom Godot 4 Shaders (`.gdshader`)

Target stylized, lightweight `spatial` shaders:
- **`cloud_abyss.gdshader`** — Layered scrolling noise beneath floating islands with subtle altitude fog/fade.
- **`storm_geyser.gdshader`** — Animated Fresnel/emission energy pulse driven by a `power_level` uniform.
- **`lightning_arc.gdshader`** — Additive UV-scrolled bolt ribbon with flicker uniform.
- **`bridge_ghost.gdshader`** — Semi-transparent `depth_draw_never` placement preview with `is_valid` uniform switching between cool cyan/green (valid) and amber/red (blocked).

## Validation

1. Verify every texture intended to tile passes the 50% offset seam check with no hard edges.
2. Verify all `.tres` and `.gdshader` files reference valid `res://` paths.
3. Run `godot --headless --path godot --quit` (once initialized) to confirm zero shader compilation or resource import errors.
