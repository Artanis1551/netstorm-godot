#!/usr/bin/env python3
"""Render the v3 Realistic High-Detail Cycles GPU (OPTIX) showcase for NetStorm.

Combines:
  - High-detail sculpted floating mossy mountain islands & vaulted bronze bridges
  - 6 seamless 2048x2048 AI PBR material sets (albedo, normal, roughness, AO)
  - 8 local TRELLIS image-to-3D hero models (preserving baked 1024x1024 PBR textures!)
  - 8 sculpted high-detail gothic mechanical turrets & fortifications

Output: docs/screenshots/12_cycles_realistic_netstorm.png (1920x1080)

Usage:
  blender --background --python tools/blender/render_cycles_netstorm_v3.py
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import bpy
from mathutils import Euler, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = REPO_ROOT / "godot" / "assets" / "models"
TEX_DIR = REPO_ROOT / "godot" / "assets" / "textures"
OUT_PATH = REPO_ROOT / "docs" / "screenshots" / "12_cycles_realistic_netstorm.png"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_nodes(mat: bpy.types.Material) -> bpy.types.NodeTree:
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    return mat.node_tree


def configure_cycles_gpu(scene: bpy.types.Scene) -> str:
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    backend = "CPU"
    for candidate in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = candidate
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == candidate]
            if not devs:
                continue
            for d in prefs.devices:
                d.use = (d.type == candidate)
            backend = candidate
            break
        except Exception:
            continue
    scene.cycles.device = "GPU" if backend in ("OPTIX", "CUDA") else "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.012
    scene.cycles.use_denoising = True
    for dn in ("OPTIX", "OPENIMAGEDENOISE"):
        try:
            scene.cycles.denoiser = dn
            break
        except Exception:
            continue
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transparent_max_bounces = 10
    return backend


def load_img(name: str, cs: str) -> bpy.types.Image:
    p = TEX_DIR / name
    img = bpy.data.images.load(str(p), check_existing=True)
    img.colorspace_settings.name = cs
    return img


def make_pbr_mat(
    mat_name: str,
    prefix: str,
    *,
    metallic: float = 0.0,
    normal_str: float = 1.25,
    scale: float = 1.0,
    triplanar: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    nt = ensure_nodes(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object" if triplanar else "UV"], mp.inputs["Vector"])

    proj = "BOX" if triplanar else "FLAT"

    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = load_img(f"{prefix}_albedo.png", "sRGB")
    tex_col.projection = proj
    if triplanar:
        tex_col.projection_blend = 0.25
    nt.links.new(mp.outputs["Vector"], tex_col.inputs["Vector"])

    tex_ao = nt.nodes.new("ShaderNodeTexImage")
    tex_ao.image = load_img(f"{prefix}_ao.png", "Non-Color")
    tex_ao.projection = proj
    if triplanar:
        tex_ao.projection_blend = 0.25
    nt.links.new(mp.outputs["Vector"], tex_ao.inputs["Vector"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.65
    nt.links.new(tex_col.outputs["Color"], mix.inputs["A"])
    nt.links.new(tex_ao.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = load_img(f"{prefix}_roughness.png", "Non-Color")
    tex_r.projection = proj
    if triplanar:
        tex_r.projection_blend = 0.25
    nt.links.new(mp.outputs["Vector"], tex_r.inputs["Vector"])
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = load_img(f"{prefix}_normal.png", "Non-Color")
    tex_n.projection = proj
    if triplanar:
        tex_n.projection_blend = 0.25
    nt.links.new(mp.outputs["Vector"], tex_n.inputs["Vector"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = normal_str
    nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def import_glb_at(
    filename: str,
    location: tuple[float, float, float],
    rot_z_deg: float = 0.0,
    scale: float = 1.0,
    mat_map: dict[str, bpy.types.Material] | None = None,
) -> list[bpy.types.Object]:
    path = MODELS_DIR / filename
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = [o for o in bpy.context.scene.objects if o not in before]
    for o in imported:
        if o.parent is None:
            o.location += Vector(location)
            o.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")
            o.scale *= scale
        if mat_map and o.type == "MESH":
            for i, slot in enumerate(o.material_slots):
                mname = slot.material.name if slot.material else ""
                for key, replacement in mat_map.items():
                    if key in mname:
                        o.data.materials[i] = replacement
                        break
    return imported


def add_energy_beam(
    name: str,
    loc: tuple[float, float, float],
    r_bot: float,
    r_top: float,
    height: float,
    color: tuple[float, float, float, float],
    strength: float,
    alpha: float,
) -> None:
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=1.0, depth=height, end_fill_type="NOTHING", location=(loc[0], loc[1], loc[2] + height * 0.5))
    obj = bpy.context.active_object
    obj.name = name
    for v in obj.data.vertices:
        t = (v.co.z + height * 0.5) / height
        r = r_bot * (1.0 - t) + r_top * t
        v.co.x *= r
        v.co.y *= r
    mat = bpy.data.materials.new(f"{name}_Mat")
    nt = ensure_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = alpha
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    obj.data.materials.append(mat)


def setup_world_and_lighting(scene: bpy.types.Scene) -> None:
    world = bpy.data.worlds.new("NimbusDuskWorld")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky_types = {e.identifier for e in sky.bl_rna.properties["sky_type"].enum_items}
    sky.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in sky_types else "NISHITA"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(12.0)
    sky.sun_rotation = math.radians(126.0)
    if hasattr(sky, "dust_density"):
        sky.dust_density = 2.0
    elif hasattr(sky, "aerosol_density"):
        sky.aerosol_density = 2.0
    if hasattr(sky, "ozone_density"):
        sky.ozone_density = 1.8
    bg.inputs["Strength"].default_value = 0.28
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Warm moody dusk key light sculpting gothic relief
    sun_d = bpy.data.lights.new("DuskKeySun", type="SUN")
    sun_d.energy = 2.4
    sun_d.angle = math.radians(2.2)
    sun_d.color = (1.0, 0.80, 0.56)
    sun = bpy.data.objects.new("DuskKeySun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = Euler((math.radians(56), math.radians(8), math.radians(126)), "XYZ")

    # Cool sky rim light separating dark bronze silhouettes
    rim_d = bpy.data.lights.new("StormRim", type="AREA")
    rim_d.energy = 420.0
    rim_d.size = 8.0
    rim_d.color = (0.45, 0.72, 1.0)
    rim = bpy.data.objects.new("StormRim", rim_d)
    scene.collection.objects.link(rim)
    rim.location = (-5.5, 6.5, 5.2)
    rim.rotation_euler = (Vector((0.8, 0.1, 0.6)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    # Altar golden glow
    ap = bpy.data.lights.new("AltarGlow", type="POINT")
    ap.energy = 160.0
    ap.color = (1.0, 0.72, 0.22)
    ap.shadow_soft_size = 0.4
    ao = bpy.data.objects.new("AltarGlow", ap)
    scene.collection.objects.link(ao)
    ao.location = (0.0, 1.0, 1.2)

    # Geyser cyan glow
    gp = bpy.data.lights.new("GeyserGlow", type="POINT")
    gp.energy = 140.0
    gp.color = (0.18, 0.88, 1.0)
    gp.shadow_soft_size = 0.45
    go = bpy.data.objects.new("GeyserGlow", gp)
    scene.collection.objects.link(go)
    go.location = (-2.0, -1.0, 1.1)


def main() -> None:
    t0 = time.perf_counter()
    clear_scene()
    scene = bpy.context.scene
    backend = configure_cycles_gpu(scene)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.85

    setup_world_and_lighting(scene)

    # Build 2K PBR materials for sculpted modular tiles & mechanical turrets
    mat_moss = make_pbr_mat("PBR_Moss", "island_moss_stone", normal_str=1.55, scale=0.45, triplanar=True)
    mat_cliff = make_pbr_mat("PBR_Cliff", "island_stone", normal_str=1.65, scale=0.45, triplanar=True)
    mat_bridge = make_pbr_mat("PBR_Bridge", "bridge_deck", normal_str=1.25, scale=1.0, triplanar=False)
    mat_altar = make_pbr_mat("PBR_Altar", "altar_rune_stone", normal_str=1.25, scale=1.0, triplanar=False)
    mat_bronze = make_pbr_mat("PBR_Bronze", "gothic_bronze", metallic=0.84, normal_str=1.05, scale=1.0, triplanar=False)
    mat_steel = make_pbr_mat("PBR_Steel", "turret_metal", metallic=0.80, normal_str=1.05, scale=1.0, triplanar=False)

    tile_mats = {"IslandMossTop": mat_moss, "IslandCliffRock": mat_cliff}
    bridge_mats = {"BridgeDeck": mat_bridge, "GothicBronze": mat_bronze}
    geyser_mats = {"AltarRuneStone": mat_altar, "GothicBronze": mat_bronze}
    turret_mats = {
        "AltarRuneStone": mat_altar,
        "GothicBronze": mat_bronze,
        "StormSteel": mat_steel,
        "IslandMoss": mat_moss,
    }

    # Main 14-tile sanctuary island
    main_island = [
        (-2, -1), (-1, -1), (0, -1), (1, -1),
        (-2, 0), (-1, 0), (0, 0), (1, 0), (2, 0),
        (-1, 1), (0, 1), (1, 1), (2, 1),
        (0, 2),
    ]
    for x, y in main_island:
        import_glb_at("island_tile.glb", (x, y, 0.0), mat_map=tile_mats)

    # Secondary outpost isle (right foreground)
    outpost = [(4, -1), (5, -1), (4, 0), (5, 0)]
    for x, y in outpost:
        import_glb_at("island_tile.glb", (x, y, 0.0), mat_map=tile_mats)

    # Vaulted gothic bronze bridge connecting main island to outpost
    for x, y in [(2, -1), (3, -1), (3, 0)]:
        import_glb_at("bridge_tile.glb", (x, y, 0.0), mat_map=bridge_mats)

    # 1) Geyser + energy beam
    import_glb_at("geyser_pedestal.glb", (-2.0, -1.0, 0.0), mat_map=geyser_mats)
    add_energy_beam("GeyserBeam", (-2.0, -1.0, 0.35), 0.22, 0.12, 2.8, (0.18, 0.88, 1.0, 1.0), 5.2, 0.30)

    # 2) TRELLIS Hero Buildings & Units (preserve baked 1024x1024 PBR!)
    import_glb_at("temple.glb", (-1.0, 1.0, 0.0), rot_z_deg=25.0)
    import_glb_at("altar.glb", (0.0, 1.0, 0.0), rot_z_deg=15.0)
    add_energy_beam("SacrificeVortex", (0.0, 1.0, 0.25), 0.30, 0.42, 3.1, (1.0, 0.72, 0.18, 1.0), 4.8, 0.18)
    import_glb_at("sun_workshop.glb", (1.0, 1.0, 0.0), rot_z_deg=-25.0)
    import_glb_at("unit_high_priest.glb", (2.0, -1.0, 0.0), rot_z_deg=35.0)
    import_glb_at("golem.glb", (0.0, -1.0, 0.0), rot_z_deg=18.0)
    import_glb_at("unit_harvester.glb", (-1.0, -1.0, 0.15), rot_z_deg=-20.0)
    import_glb_at("whirligig.glb", (4.3, 0.2, 1.65), rot_z_deg=-35.0)
    import_glb_at("sun_balloon.glb", (-2.6, 1.5, 1.95), rot_z_deg=24.0, scale=1.22)

    # 3) Sculpted High-Detail Mechanical Turrets (bound to 2K seamless PBR!)
    import_glb_at("turret_sun.glb", (-2.0, 0.0, 0.0), rot_z_deg=20.0, mat_map=turret_mats)
    import_glb_at("turret_rain.glb", (-1.0, 0.0, 0.0), rot_z_deg=0.0, mat_map=turret_mats)
    import_glb_at("turret_wind.glb", (0.0, 0.0, 0.0), rot_z_deg=-15.0, mat_map=turret_mats)
    import_glb_at("turret_cannon.glb", (1.0, -1.0, 0.0), rot_z_deg=-35.0, mat_map=turret_mats)
    import_glb_at("turret_disc.glb", (2.0, 0.0, 0.0), rot_z_deg=-10.0, mat_map=turret_mats)
    import_glb_at("crossbow.glb", (4.0, -1.0, 0.0), rot_z_deg=145.0, mat_map=turret_mats)
    import_glb_at("sun_blocker.glb", (4.0, 0.0, 0.0), rot_z_deg=120.0, mat_map=turret_mats)
    import_glb_at("whirlibase.glb", (5.0, 0.0, 0.0), rot_z_deg=0.0, mat_map=turret_mats)

    # Hero isometric-perspective camera framing the entire diorama including Sun Balloon
    cam_d = bpy.data.cameras.new("HeroCam")
    cam_d.lens = 38.0
    cam = bpy.data.objects.new("HeroCam", cam_d)
    scene.collection.objects.link(cam)
    cam.location = (7.8, -10.8, 6.4)
    direction = Vector((0.8, 0.2, 0.85)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(OUT_PATH)
    bpy.ops.render.render(write_still=True)
    print(f"[cycles_v3] Rendered {OUT_PATH} via {backend} in {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
