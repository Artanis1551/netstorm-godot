"""Render the v2 Cycles GPU (OPTIX) hero diorama for NetStorm: Islands at War.

Showcases the full visual glow-up using the upgraded GLB assets from
godot/assets/models/ and seamless 512x512 PBR texture sets from
godot/assets/textures/:
  - 14-tile irregular gothic floating island (island_moss_stone_* + jagged rock)
  - 4-tile L-shaped bridge (bridge_deck_*) + 4-tile 2x2 secondary outpost isle
  - Temple (altar_rune_stone_*), Altar with 5 glowing elemental rune pillars and
    a translucent cyan-gold sacrificial energy vortex column, Sun Workshop
    (gothic_bronze_*), Geyser Pedestal with glowing cyan Storm Power beam,
    Sun Blocker, Crossbow, Whirlibase + hovering banked Whirligig, drifting
    Sun Balloon in the upper-left sky, Golem, High Priest on the bridge, and all
    5 elemental/kinetic turrets (Cannon, Sun, Rain, Wind, Disc).

Usage:
    blender --background --python tools/blender/render_cycles_netstorm_v2.py
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler

REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = REPO_ROOT / "godot" / "assets" / "models"
TEXTURES_DIR = REPO_ROOT / "godot" / "assets" / "textures"
OUTPUT_PATH = REPO_ROOT / "docs" / "screenshots" / "08_cycles_netstorm_universe.png"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_material_nodes(mat: bpy.types.Material) -> bpy.types.NodeTree:
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    return mat.node_tree


def configure_cycles_gpu(scene: bpy.types.Scene) -> str:
    """Configure Cycles on GPU, preferring OPTIX on RTX 4070 with CUDA fallback."""
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences

    chosen_backend = "CPU"
    chosen_devices: list[str] = []

    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devices = [d for d in prefs.devices if d.type == backend]
            if not gpu_devices:
                continue
            for dev in prefs.devices:
                dev.use = dev.type == backend
            chosen_backend = backend
            chosen_devices = [dev.name for dev in gpu_devices]
            break
        except Exception as exc:
            print(f"[cycles_v2] backend {backend} unavailable: {exc}")

    if chosen_backend in ("OPTIX", "CUDA"):
        scene.cycles.device = "GPU"
    else:
        scene.cycles.device = "CPU"

    scene.cycles.samples = 64
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    for denoiser_name in ("OPTIX", "OPENIMAGEDENOISE"):
        try:
            scene.cycles.denoiser = denoiser_name
            break
        except Exception:
            continue

    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 10

    print(
        f"[cycles_v2] Cycles compute backend={chosen_backend}, "
        f"device={scene.cycles.device}, devices={chosen_devices}, "
        f"denoiser={scene.cycles.denoiser}, samples={scene.cycles.samples}"
    )
    return f"{chosen_backend} ({', '.join(chosen_devices) if chosen_devices else 'CPU'})"


def load_image_cached(filepath: Path, colorspace: str) -> bpy.types.Image:
    key = f"{filepath.name}_{colorspace}"
    for img in bpy.data.images:
        if img.name == key:
            return img
    img = bpy.data.images.load(str(filepath), check_existing=False)
    img.name = key
    img.colorspace_settings.name = colorspace
    return img


def apply_pbr_texture_set(
    mat: bpy.types.Material,
    prefix: str,
    *,
    tex_scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    ao_factor: float = 0.78,
    normal_strength: float = 0.95,
    metallic: float = 0.0,
    roughness_mult: float = 1.0,
    tint: tuple[float, float, float, float] | None = None,
    tint_factor: float = 0.45,
) -> None:
    """Wire seamless albedo, AO, roughness, and OpenGL +Y normal maps into Principled BSDF."""
    nt = ensure_material_nodes(mat)
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (680, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (360, 0)
    bsdf.inputs["Metallic"].default_value = metallic
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-920, 0)

    mapping = nodes.new("ShaderNodeMapping")
    mapping.location = (-720, 0)
    mapping.inputs["Scale"].default_value = tex_scale
    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    def add_tex(suffix: str, colorspace: str, y_pos: int) -> bpy.types.ShaderNodeTexImage:
        tex_node = nodes.new("ShaderNodeTexImage")
        tex_node.location = (-440, y_pos)
        tex_node.image = load_image_cached(TEXTURES_DIR / f"{prefix}_{suffix}.png", colorspace)
        tex_node.projection = "BOX"
        tex_node.projection_blend = 0.18
        links.new(mapping.outputs["Vector"], tex_node.inputs["Vector"])
        return tex_node

    albedo_tex = add_tex("albedo", "sRGB", 340)
    ao_tex = add_tex("ao", "Non-Color", 60)
    rough_tex = add_tex("roughness", "Non-Color", -220)
    norm_tex = add_tex("normal", "Non-Color", -500)

    ao_mix = nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.location = (-80, 260)
    ao_mix.inputs["Factor"].default_value = ao_factor
    links.new(albedo_tex.outputs["Color"], ao_mix.inputs[6])
    links.new(ao_tex.outputs["Color"], ao_mix.inputs[7])

    if tint is not None:
        tint_mix = nodes.new("ShaderNodeMix")
        tint_mix.data_type = "RGBA"
        tint_mix.blend_type = "MULTIPLY"
        tint_mix.location = (130, 260)
        tint_mix.inputs["Factor"].default_value = tint_factor
        links.new(ao_mix.outputs[2], tint_mix.inputs[6])
        tint_mix.inputs[7].default_value = tint
        links.new(tint_mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        links.new(ao_mix.outputs[2], bsdf.inputs["Base Color"])

    rough_math = nodes.new("ShaderNodeMath")
    rough_math.operation = "MULTIPLY"
    rough_math.use_clamp = True
    rough_math.location = (60, -160)
    rough_math.inputs[1].default_value = roughness_mult
    links.new(rough_tex.outputs["Color"], rough_math.inputs[0])
    links.new(rough_math.outputs["Value"], bsdf.inputs["Roughness"])

    norm_map = nodes.new("ShaderNodeNormalMap")
    norm_map.space = "TANGENT"
    norm_map.location = (60, -440)
    norm_map.inputs["Strength"].default_value = normal_strength
    links.new(norm_tex.outputs["Color"], norm_map.inputs["Color"])
    links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])


def enhance_island_rock_material(mat: bpy.types.Material) -> None:
    """Give the jagged floating island underside spikes a sculpted dark slate-basalt shader."""
    nt = ensure_material_nodes(mat)
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (560, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    bsdf.inputs["Roughness"].default_value = 0.86
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-640, 0)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-380, 40)
    noise.inputs["Scale"].default_value = 7.2
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.68
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-380, -200)
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 4.5
    links.new(tc.outputs["Object"], vor.inputs["Vector"])

    mix_tex = nodes.new("ShaderNodeMath")
    mix_tex.operation = "MULTIPLY_ADD"
    mix_tex.location = (-160, 20)
    mix_tex.inputs[1].default_value = 0.72
    links.new(noise.outputs["Fac"], mix_tex.inputs[0])
    links.new(vor.outputs["Distance"], mix_tex.inputs[2])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (20, 140)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.08, 0.11, 0.15, 1.0)
    mid = ramp.color_ramp.elements.new(0.62)
    mid.color = (0.16, 0.20, 0.25, 1.0)
    ramp.color_ramp.elements[2].position = 0.92
    ramp.color_ramp.elements[2].color = (0.25, 0.28, 0.34, 1.0)
    links.new(mix_tex.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (20, -160)
    bump.inputs["Strength"].default_value = 0.32
    bump.inputs["Distance"].default_value = 0.04
    links.new(mix_tex.outputs["Value"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def enhance_imported_materials() -> None:
    """Apply seamless PBR texture sets and boost emissives across all imported GLB materials."""
    emissive_boosts = {
        "Mat_GeyserCrystal": ((0.10, 0.88, 1.0, 1.0), 5.8),
        "Mat_GlowCyan": ((0.06, 0.86, 1.0, 1.0), 4.6),
        "Mat_GlowAmber": ((1.0, 0.42, 0.04, 1.0), 5.0),
        "Mat_GlowStormBlue": ((0.12, 0.48, 1.0, 1.0), 4.5),
        "Mat_GlowTeal": ((0.08, 0.92, 0.74, 1.0), 4.4),
        "Mat_RuneRain": ((0.08, 0.38, 1.0, 1.0), 5.4),
        "Mat_RuneStorm": ((0.04, 0.90, 1.0, 1.0), 5.8),
        "Mat_RuneSun": ((1.0, 0.68, 0.06, 1.0), 5.5),
        "Mat_RuneThunder": ((0.64, 0.16, 1.0, 1.0), 5.5),
        "Mat_RuneWind": ((0.08, 0.96, 0.76, 1.0), 5.2),
    }

    for mat in bpy.data.materials:
        base_name = mat.name.split(".")[0]

        if base_name == "Mat_IslandTop":
            apply_pbr_texture_set(
                mat,
                "island_moss_stone",
                tex_scale=(1.0, 1.0, 1.0),
                ao_factor=0.86,
                normal_strength=1.15,
                metallic=0.0,
                roughness_mult=0.94,
                tint=(0.62, 0.88, 0.68, 1.0),
                tint_factor=0.32,
            )
        elif base_name == "Mat_IslandRock":
            enhance_island_rock_material(mat)
        elif base_name == "Mat_BridgeDeck":
            apply_pbr_texture_set(
                mat,
                "bridge_deck",
                tex_scale=(1.0, 1.0, 1.0),
                ao_factor=0.82,
                normal_strength=0.95,
                metallic=0.0,
                roughness_mult=0.90,
                tint=(0.88, 0.80, 0.70, 1.0),
                tint_factor=0.26,
            )
        elif base_name == "Mat_BridgeStone":
            apply_pbr_texture_set(
                mat,
                "altar_rune_stone",
                tex_scale=(1.25, 1.25, 1.25),
                ao_factor=0.82,
                normal_strength=0.95,
                metallic=0.0,
                roughness_mult=0.92,
                tint=(0.56, 0.60, 0.68, 1.0),
                tint_factor=0.45,
            )
        elif base_name == "Mat_BridgeBronze":
            apply_pbr_texture_set(
                mat,
                "gothic_bronze",
                tex_scale=(1.6, 1.6, 1.6),
                ao_factor=0.85,
                normal_strength=0.85,
                metallic=0.84,
                roughness_mult=0.72,
                tint=(0.94, 0.80, 0.54, 1.0),
                tint_factor=0.25,
            )
        elif base_name == "Mat_BridgeTimber":
            apply_pbr_texture_set(
                mat,
                "bridge_deck",
                tex_scale=(1.4, 1.4, 1.4),
                ao_factor=0.86,
                normal_strength=0.90,
                metallic=0.0,
                roughness_mult=0.96,
                tint=(0.38, 0.27, 0.18, 1.0),
                tint_factor=0.72,
            )
        elif base_name == "Mat_AltarStone":
            apply_pbr_texture_set(
                mat,
                "altar_rune_stone",
                tex_scale=(1.35, 1.35, 1.35),
                ao_factor=0.85,
                normal_strength=1.05,
                metallic=0.0,
                roughness_mult=0.92,
                tint=(0.64, 0.67, 0.74, 1.0),
                tint_factor=0.34,
            )
        elif base_name == "Mat_SlateStone":
            apply_pbr_texture_set(
                mat,
                "altar_rune_stone",
                tex_scale=(1.4, 1.4, 1.4),
                ao_factor=0.82,
                normal_strength=0.95,
                metallic=0.0,
                roughness_mult=0.88,
                tint=(0.50, 0.55, 0.64, 1.0),
                tint_factor=0.48,
            )
        elif base_name == "Mat_LightStone":
            apply_pbr_texture_set(
                mat,
                "altar_rune_stone",
                tex_scale=(1.4, 1.4, 1.4),
                ao_factor=0.75,
                normal_strength=0.85,
                metallic=0.0,
                roughness_mult=0.86,
                tint=(0.82, 0.85, 0.89, 1.0),
                tint_factor=0.36,
            )
        elif base_name == "Mat_IvoryStone":
            apply_pbr_texture_set(
                mat,
                "altar_rune_stone",
                tex_scale=(1.5, 1.5, 1.5),
                ao_factor=0.68,
                normal_strength=0.72,
                metallic=0.0,
                roughness_mult=0.78,
                tint=(0.98, 0.94, 0.84, 1.0),
                tint_factor=0.55,
            )
        elif base_name == "Mat_GeyserStone":
            apply_pbr_texture_set(
                mat,
                "island_stone",
                tex_scale=(1.3, 1.3, 1.3),
                ao_factor=0.84,
                normal_strength=1.00,
                metallic=0.0,
                roughness_mult=0.88,
                tint=(0.56, 0.63, 0.74, 1.0),
                tint_factor=0.45,
            )
        elif base_name == "Mat_BronzeTrim":
            apply_pbr_texture_set(
                mat,
                "gothic_bronze",
                tex_scale=(1.8, 1.8, 1.8),
                ao_factor=0.84,
                normal_strength=0.90,
                metallic=0.84,
                roughness_mult=0.72,
                tint=(0.92, 0.78, 0.52, 1.0),
                tint_factor=0.25,
            )
        elif base_name == "Mat_GoldAccent":
            apply_pbr_texture_set(
                mat,
                "gothic_bronze",
                tex_scale=(2.0, 2.0, 2.0),
                ao_factor=0.72,
                normal_strength=0.70,
                metallic=0.92,
                roughness_mult=0.50,
                tint=(1.0, 0.82, 0.34, 1.0),
                tint_factor=0.66,
            )
        elif base_name == "Mat_DarkIron":
            apply_pbr_texture_set(
                mat,
                "turret_metal",
                tex_scale=(1.8, 1.8, 1.8),
                ao_factor=0.85,
                normal_strength=0.85,
                metallic=0.78,
                roughness_mult=0.80,
                tint=(0.24, 0.27, 0.34, 1.0),
                tint_factor=0.78,
            )
        elif base_name == "Mat_DiscSteel":
            apply_pbr_texture_set(
                mat,
                "turret_metal",
                tex_scale=(2.0, 2.0, 2.0),
                ao_factor=0.70,
                normal_strength=0.70,
                metallic=0.92,
                roughness_mult=0.52,
                tint=(0.84, 0.89, 0.96, 1.0),
                tint_factor=0.45,
            )
        elif base_name in emissive_boosts:
            nt = ensure_material_nodes(mat)
            bsdf = nt.nodes.get("Principled BSDF")
            if bsdf is not None:
                ecol, estrength = emissive_boosts[base_name]
                bsdf.inputs["Emission Color"].default_value = ecol
                bsdf.inputs["Emission Strength"].default_value = estrength


def import_glb_instance(
    glb_name: str,
    instance_name: str,
    location: tuple[float, float, float],
    rot_z_deg: float = 0.0,
    rot_xy_deg: tuple[float, float] = (0.0, 0.0),
    scale: float = 1.0,
) -> bpy.types.Object:
    """Import a GLB asset cleanly and parent all imported roots under a named Empty."""
    filepath = MODELS_DIR / glb_name
    if not filepath.exists():
        raise FileNotFoundError(f"Missing GLB model: {filepath}")

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(filepath))
    imported = [obj for obj in bpy.data.objects if obj not in before]

    root = bpy.data.objects.new(instance_name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = location
    root.rotation_euler = Euler(
        (
            math.radians(rot_xy_deg[0]),
            math.radians(rot_xy_deg[1]),
            math.radians(rot_z_deg),
        ),
        "XYZ",
    )
    root.scale = (scale, scale, scale)

    for obj in imported:
        if obj.parent is None:
            obj.parent = root

    return root


def build_diorama() -> None:
    """Compose the 14-tile gothic island, 4-tile L-bridge, 2x2 outpost, landmarks, turrets, and air units."""
    # Irregular 14-tile gothic floating island cluster
    main_island_tiles = [
        (-1, 3),
        (-2, 2), (-1, 2), (0, 2), (1, 2),
        (-2, 1), (-1, 1), (0, 1), (1, 1),
        (-1, 0), (0, 0), (1, 0),
        (-1, -1), (1, -1),
    ]
    for gx, gy in main_island_tiles:
        import_glb_instance("island_tile.glb", f"IslandMain_{gx}_{gy}", (float(gx), float(gy), 0.0))

    # Secondary 2x2 outpost isle across the sky gap
    secondary_island_tiles = [
        (4, -2), (5, -2),
        (4, -3), (5, -3),
    ]
    for gx, gy in secondary_island_tiles:
        import_glb_instance("island_tile.glb", f"IslandSec_{gx}_{gy}", (float(gx), float(gy), 0.0))

    # 4-tile L-shaped bridge connecting (1, 0) -> (4, -2)
    bridge_tiles = [
        (2, 0),
        (3, 0),
        (3, -1),
        (3, -2),
    ]
    for gx, gy in bridge_tiles:
        import_glb_instance("bridge_tile.glb", f"Bridge_{gx}_{gy}", (float(gx), float(gy), 0.0))

    # Iconic landmarks on main island
    import_glb_instance("temple.glb", "Hero_Temple", (-1.0, 3.0, 0.0), rot_z_deg=-140.0)
    import_glb_instance("altar.glb", "Hero_Altar", (0.0, 1.0, 0.0), rot_z_deg=-135.0)
    import_glb_instance("sun_workshop.glb", "Hero_SunWorkshop", (1.0, 1.0, 0.0), rot_z_deg=0.0)
    import_glb_instance("geyser_pedestal.glb", "Geyser_West", (-1.0, -1.0, 0.0), rot_z_deg=20.0)
    import_glb_instance("golem.glb", "Unit_Golem", (-1.0, 0.0, 0.0), rot_z_deg=-135.0)
    import_glb_instance("sun_blocker.glb", "Landmark_SunBlocker", (1.0, -1.0, 0.0), rot_z_deg=-135.0)

    # Elemental turrets on main island flanks
    import_glb_instance("turret_sun.glb", "Turret_Sun", (1.0, 2.0, 0.0), rot_z_deg=-135.0)
    import_glb_instance("turret_wind.glb", "Turret_Wind", (-2.0, 2.0, 0.0), rot_z_deg=-115.0)
    import_glb_instance("turret_rain.glb", "Turret_Rain", (-2.0, 1.0, 0.0), rot_z_deg=-140.0)

    # High Priest standing heroically on the bridge approaching the Altar
    import_glb_instance("unit_high_priest.glb", "Unit_HighPriest", (2.0, 0.0, 0.0), rot_z_deg=72.0)

    # Secondary outpost isle defenses & airbase
    import_glb_instance("crossbow.glb", "Turret_Crossbow", (4.0, -2.0, 0.0), rot_z_deg=68.0)
    import_glb_instance("whirlibase.glb", "Landmark_Whirlibase", (5.0, -2.0, 0.0), rot_z_deg=-135.0)
    import_glb_instance(
        "whirligig.glb",
        "Air_Whirligig",
        (5.0, -2.0, 0.75),
        rot_z_deg=-125.0,
        rot_xy_deg=(7.0, -10.0),
    )
    import_glb_instance("turret_cannon.glb", "Turret_Cannon", (4.0, -3.0, 0.0), rot_z_deg=-145.0)
    import_glb_instance("turret_disc.glb", "Turret_Disc", (5.0, -3.0, 0.0), rot_z_deg=-120.0)

    # Sun Balloon drifting high in the upper-left sky framing the diorama
    import_glb_instance(
        "sun_balloon.glb",
        "Air_SunBalloon",
        (-4.1, -0.4, 2.75),
        rot_z_deg=-118.0,
        rot_xy_deg=(3.0, -4.0),
    )


def create_geyser_beam() -> None:
    """Create a multi-layered translucent glowing Storm Power beam rising from (-1, -1)."""
    mat_core = bpy.data.materials.new("Mat_GeyserBeamCore")
    nt_c = ensure_material_nodes(mat_core)
    nt_c.nodes.clear()
    out_c = nt_c.nodes.new("ShaderNodeOutputMaterial")
    mix_c = nt_c.nodes.new("ShaderNodeMixShader")
    trans_c = nt_c.nodes.new("ShaderNodeBsdfTransparent")
    emit_c = nt_c.nodes.new("ShaderNodeEmission")
    emit_c.inputs["Color"].default_value = (0.12, 0.88, 1.0, 1.0)
    emit_c.inputs["Strength"].default_value = 4.6

    lw_c = nt_c.nodes.new("ShaderNodeLayerWeight")
    lw_c.inputs["Blend"].default_value = 0.45
    tex_coord = nt_c.nodes.new("ShaderNodeTexCoord")
    sep_xyz = nt_c.nodes.new("ShaderNodeSeparateXYZ")
    nt_c.links.new(tex_coord.outputs["Generated"], sep_xyz.inputs["Vector"])

    ramp_z = nt_c.nodes.new("ShaderNodeValToRGB")
    ramp_z.color_ramp.elements[0].position = 0.0
    ramp_z.color_ramp.elements[0].color = (0.88, 0.88, 0.88, 1.0)
    mid_z = ramp_z.color_ramp.elements.new(0.42)
    mid_z.color = (0.48, 0.48, 0.48, 1.0)
    ramp_z.color_ramp.elements[2].position = 0.96
    ramp_z.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)
    nt_c.links.new(sep_xyz.outputs["Z"], ramp_z.inputs["Fac"])

    inv_lw = nt_c.nodes.new("ShaderNodeMath")
    inv_lw.operation = "SUBTRACT"
    inv_lw.inputs[0].default_value = 1.0
    nt_c.links.new(lw_c.outputs["Facing"], inv_lw.inputs[1])

    edge_pow = nt_c.nodes.new("ShaderNodeMath")
    edge_pow.operation = "POWER"
    edge_pow.inputs[1].default_value = 2.2
    nt_c.links.new(inv_lw.outputs["Value"], edge_pow.inputs[0])

    fade_mul = nt_c.nodes.new("ShaderNodeMath")
    fade_mul.operation = "MULTIPLY"
    nt_c.links.new(edge_pow.outputs["Value"], fade_mul.inputs[0])
    nt_c.links.new(ramp_z.outputs["Color"], fade_mul.inputs[1])

    nt_c.links.new(fade_mul.outputs["Value"], mix_c.inputs["Fac"])
    nt_c.links.new(trans_c.outputs["BSDF"], mix_c.inputs[1])
    nt_c.links.new(emit_c.outputs["Emission"], mix_c.inputs[2])
    nt_c.links.new(mix_c.outputs["Shader"], out_c.inputs["Surface"])

    bpy.ops.mesh.primitive_cone_add(
        vertices=32,
        radius1=0.10,
        radius2=0.04,
        depth=3.7,
        location=(-1.0, -1.0, 2.20),
    )
    core_obj = bpy.context.active_object
    core_obj.name = "GeyserBeam_Core"
    core_obj.data.materials.append(mat_core)

    mat_aura = bpy.data.materials.new("Mat_GeyserBeamAura")
    nt_a = ensure_material_nodes(mat_aura)
    nt_a.nodes.clear()
    out_a = nt_a.nodes.new("ShaderNodeOutputMaterial")
    vol_a = nt_a.nodes.new("ShaderNodeVolumePrincipled")
    vol_a.inputs["Color"].default_value = (0.10, 0.85, 1.0, 1.0)
    vol_a.inputs["Emission Color"].default_value = (0.08, 0.86, 1.0, 1.0)

    tc_a = nt_a.nodes.new("ShaderNodeTexCoord")
    sep_a = nt_a.nodes.new("ShaderNodeSeparateXYZ")
    nt_a.links.new(tc_a.outputs["Generated"], sep_a.inputs["Vector"])

    sub_x = nt_a.nodes.new("ShaderNodeMath")
    sub_x.operation = "SUBTRACT"
    sub_x.inputs[1].default_value = 0.5
    nt_a.links.new(sep_a.outputs["X"], sub_x.inputs[0])

    sub_y = nt_a.nodes.new("ShaderNodeMath")
    sub_y.operation = "SUBTRACT"
    sub_y.inputs[1].default_value = 0.5
    nt_a.links.new(sep_a.outputs["Y"], sub_y.inputs[0])

    mul_x2 = nt_a.nodes.new("ShaderNodeMath")
    mul_x2.operation = "MULTIPLY"
    nt_a.links.new(sub_x.outputs["Value"], mul_x2.inputs[0])
    nt_a.links.new(sub_x.outputs["Value"], mul_x2.inputs[1])

    mul_y2 = nt_a.nodes.new("ShaderNodeMath")
    mul_y2.operation = "MULTIPLY"
    nt_a.links.new(sub_y.outputs["Value"], mul_y2.inputs[0])
    nt_a.links.new(sub_y.outputs["Value"], mul_y2.inputs[1])

    add_r2 = nt_a.nodes.new("ShaderNodeMath")
    add_r2.operation = "ADD"
    nt_a.links.new(mul_x2.outputs["Value"], add_r2.inputs[0])
    nt_a.links.new(mul_y2.outputs["Value"], add_r2.inputs[1])

    radial_ramp = nt_a.nodes.new("ShaderNodeValToRGB")
    radial_ramp.color_ramp.elements[0].position = 0.0
    radial_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    radial_ramp.color_ramp.elements[1].position = 0.22
    radial_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt_a.links.new(add_r2.outputs["Value"], radial_ramp.inputs["Fac"])

    z_ramp = nt_a.nodes.new("ShaderNodeValToRGB")
    z_ramp.color_ramp.elements[0].position = 0.0
    z_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    z_ramp.color_ramp.elements[1].position = 0.95
    z_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt_a.links.new(sep_a.outputs["Z"], z_ramp.inputs["Fac"])

    comb_mul = nt_a.nodes.new("ShaderNodeMath")
    comb_mul.operation = "MULTIPLY"
    nt_a.links.new(radial_ramp.outputs["Color"], comb_mul.inputs[0])
    nt_a.links.new(z_ramp.outputs["Color"], comb_mul.inputs[1])

    emit_scale = nt_a.nodes.new("ShaderNodeMath")
    emit_scale.operation = "MULTIPLY"
    emit_scale.inputs[1].default_value = 1.15
    nt_a.links.new(comb_mul.outputs["Value"], emit_scale.inputs[0])
    nt_a.links.new(emit_scale.outputs["Value"], vol_a.inputs["Emission Strength"])

    dens_scale = nt_a.nodes.new("ShaderNodeMath")
    dens_scale.operation = "MULTIPLY"
    dens_scale.inputs[1].default_value = 0.14
    nt_a.links.new(comb_mul.outputs["Value"], dens_scale.inputs[0])
    nt_a.links.new(dens_scale.outputs["Value"], vol_a.inputs["Density"])

    nt_a.links.new(vol_a.outputs["Volume"], out_a.inputs["Volume"])

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=0.34,
        depth=4.0,
        location=(-1.0, -1.0, 2.30),
    )
    aura_obj = bpy.context.active_object
    aura_obj.name = "GeyserBeam_Aura"
    aura_obj.data.materials.append(mat_aura)


def create_altar_vortex(altar_x: float, altar_y: float) -> None:
    """Create a dramatic translucent cyan-gold sacrificial energy vortex column above the Altar."""
    # 1. Organic swirling cyan-gold plasma funnel using seamless 3D procedural noise + LayerWeight
    mat_vortex = bpy.data.materials.new("Mat_AltarVortexSwirl")
    nt = ensure_material_nodes(mat_vortex)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (820, 0)
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    mix_sh.location = (580, 0)
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.location = (320, 140)
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.location = (320, -80)
    emit.inputs["Strength"].default_value = 5.4

    nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, 0)

    # Stretch noise vertically along Z so energy wisps rise in tall ethereal streaks
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-660, 120)
    mapping.inputs["Scale"].default_value = (4.8, 4.8, 1.2)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-440, 140)
    noise.inputs["Scale"].default_value = 1.5
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.58
    noise.inputs["Distortion"].default_value = 1.5
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    sep_gen = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_gen.location = (-440, -140)
    nt.links.new(tc.outputs["Generated"], sep_gen.inputs["Vector"])

    # Cyan base transitioning upward & across wisps into warm sacrificial gold
    col_mix_fac = nt.nodes.new("ShaderNodeMath")
    col_mix_fac.operation = "MULTIPLY_ADD"
    col_mix_fac.location = (-180, -80)
    col_mix_fac.inputs[1].default_value = 0.68
    nt.links.new(noise.outputs["Fac"], col_mix_fac.inputs[0])
    nt.links.new(sep_gen.outputs["Z"], col_mix_fac.inputs[2])

    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.location = (40, -80)
    col_ramp.color_ramp.elements[0].position = 0.25
    col_ramp.color_ramp.elements[0].color = (0.04, 0.88, 1.0, 1.0)
    mid_c = col_ramp.color_ramp.elements.new(0.58)
    mid_c.color = (0.36, 0.96, 0.86, 1.0)
    col_ramp.color_ramp.elements[2].position = 0.86
    col_ramp.color_ramp.elements[2].color = (1.0, 0.72, 0.14, 1.0)
    nt.links.new(col_mix_fac.outputs["Value"], col_ramp.inputs["Fac"])
    nt.links.new(col_ramp.outputs["Color"], emit.inputs["Color"])

    # Soft feathered silhouette + vertical fade + wispy streak alpha
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-220, -300)
    lw.inputs["Blend"].default_value = 0.42

    inv_lw = nt.nodes.new("ShaderNodeMath")
    inv_lw.operation = "SUBTRACT"
    inv_lw.location = (-40, -300)
    inv_lw.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_lw.inputs[1])

    edge_pow = nt.nodes.new("ShaderNodeMath")
    edge_pow.operation = "POWER"
    edge_pow.location = (120, -300)
    edge_pow.inputs[1].default_value = 1.8
    nt.links.new(inv_lw.outputs["Value"], edge_pow.inputs[0])

    z_ramp = nt.nodes.new("ShaderNodeValToRGB")
    z_ramp.location = (-160, 140)
    z_ramp.color_ramp.elements[0].position = 0.0
    z_ramp.color_ramp.elements[0].color = (0.35, 0.35, 0.35, 1.0)
    z_low = z_ramp.color_ramp.elements.new(0.16)
    z_low.color = (0.90, 0.90, 0.90, 1.0)
    z_mid = z_ramp.color_ramp.elements.new(0.55)
    z_mid.color = (0.52, 0.52, 0.52, 1.0)
    z_ramp.color_ramp.elements[3].position = 0.98
    z_ramp.color_ramp.elements[3].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(sep_gen.outputs["Z"], z_ramp.inputs["Fac"])

    wisp_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wisp_ramp.location = (-160, 340)
    wisp_ramp.color_ramp.elements[0].position = 0.34
    wisp_ramp.color_ramp.elements[0].color = (0.14, 0.14, 0.14, 1.0)
    wisp_ramp.color_ramp.elements[1].position = 0.72
    wisp_ramp.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1.0)
    nt.links.new(noise.outputs["Fac"], wisp_ramp.inputs["Fac"])

    mul_1 = nt.nodes.new("ShaderNodeMath")
    mul_1.operation = "MULTIPLY"
    mul_1.location = (180, 240)
    nt.links.new(wisp_ramp.outputs["Color"], mul_1.inputs[0])
    nt.links.new(z_ramp.outputs["Color"], mul_1.inputs[1])

    mul_2 = nt.nodes.new("ShaderNodeMath")
    mul_2.operation = "MULTIPLY"
    mul_2.location = (340, 240)
    nt.links.new(mul_1.outputs["Value"], mul_2.inputs[0])
    nt.links.new(edge_pow.outputs["Value"], mul_2.inputs[1])
    nt.links.new(mul_2.outputs["Value"], mix_sh.inputs["Fac"])

    # Build a gently twisted flared funnel mesh from z=0.43 (Altar slab) to z=2.55
    bm = bmesh.new()
    rings = 32
    segs = 36
    height = 2.12
    z_base = 0.43
    ring_verts: list[list[bmesh.types.BMVert]] = []

    for r_i in range(rings + 1):
        t = r_i / rings
        z = z_base + t * height
        rad = 0.08 + 0.18 * (t ** 1.25)
        twist = t * 2.2
        row: list[bmesh.types.BMVert] = []
        for s_i in range(segs):
            ang = (2.0 * math.pi * s_i) / segs + twist
            # Subtle 3-lobe organic flute in the plasma column
            flute = 1.0 + 0.12 * math.sin(3.0 * (ang - twist) + t * 5.0)
            row.append(bm.verts.new((rad * flute * math.cos(ang), rad * flute * math.sin(ang), z)))
        ring_verts.append(row)

    for r_i in range(rings):
        for s_i in range(segs):
            s_next = (s_i + 1) % segs
            bm.faces.new(
                (
                    ring_verts[r_i][s_i],
                    ring_verts[r_i][s_next],
                    ring_verts[r_i + 1][s_next],
                    ring_verts[r_i + 1][s_i],
                )
            )

    vortex_mesh = bpy.data.meshes.new("AltarVortexSwirlMesh")
    bm.to_mesh(vortex_mesh)
    bm.free()
    for p in vortex_mesh.polygons:
        p.use_smooth = True

    vortex_obj = bpy.data.objects.new("AltarVortex_Swirl", vortex_mesh)
    vortex_obj.location = (altar_x, altar_y, 0.0)
    bpy.context.scene.collection.objects.link(vortex_obj)
    vortex_obj.data.materials.append(mat_vortex)

    # 2. Inner golden-cyan volumetric core column rising directly above the rune slab
    mat_vol = bpy.data.materials.new("Mat_AltarVortexAura")
    nt_v = ensure_material_nodes(mat_vol)
    nt_v.nodes.clear()
    out_v = nt_v.nodes.new("ShaderNodeOutputMaterial")
    vol_v = nt_v.nodes.new("ShaderNodeVolumePrincipled")
    vol_v.inputs["Color"].default_value = (0.35, 0.90, 0.95, 1.0)
    vol_v.inputs["Emission Color"].default_value = (1.0, 0.78, 0.28, 1.0)

    tc_v = nt_v.nodes.new("ShaderNodeTexCoord")
    sep_v = nt_v.nodes.new("ShaderNodeSeparateXYZ")
    nt_v.links.new(tc_v.outputs["Generated"], sep_v.inputs["Vector"])

    sx = nt_v.nodes.new("ShaderNodeMath")
    sx.operation = "SUBTRACT"
    sx.inputs[1].default_value = 0.5
    nt_v.links.new(sep_v.outputs["X"], sx.inputs[0])

    sy = nt_v.nodes.new("ShaderNodeMath")
    sy.operation = "SUBTRACT"
    sy.inputs[1].default_value = 0.5
    nt_v.links.new(sep_v.outputs["Y"], sy.inputs[0])

    mx2 = nt_v.nodes.new("ShaderNodeMath")
    mx2.operation = "MULTIPLY"
    nt_v.links.new(sx.outputs["Value"], mx2.inputs[0])
    nt_v.links.new(sx.outputs["Value"], mx2.inputs[1])

    my2 = nt_v.nodes.new("ShaderNodeMath")
    my2.operation = "MULTIPLY"
    nt_v.links.new(sy.outputs["Value"], my2.inputs[0])
    nt_v.links.new(sy.outputs["Value"], my2.inputs[1])

    r2 = nt_v.nodes.new("ShaderNodeMath")
    r2.operation = "ADD"
    nt_v.links.new(mx2.outputs["Value"], r2.inputs[0])
    nt_v.links.new(my2.outputs["Value"], r2.inputs[1])

    rr = nt_v.nodes.new("ShaderNodeValToRGB")
    rr.color_ramp.elements[0].position = 0.0
    rr.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    rr.color_ramp.elements[1].position = 0.22
    rr.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt_v.links.new(r2.outputs["Value"], rr.inputs["Fac"])

    zr = nt_v.nodes.new("ShaderNodeValToRGB")
    zr.color_ramp.elements[0].position = 0.0
    zr.color_ramp.elements[0].color = (0.9, 0.9, 0.9, 1.0)
    zr.color_ramp.elements[1].position = 0.95
    zr.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt_v.links.new(sep_v.outputs["Z"], zr.inputs["Fac"])

    # Color transition from cyan base to warm golden upper crown
    ec_ramp = nt_v.nodes.new("ShaderNodeValToRGB")
    ec_ramp.color_ramp.elements[0].position = 0.05
    ec_ramp.color_ramp.elements[0].color = (0.08, 0.88, 1.0, 1.0)
    ec_ramp.color_ramp.elements[1].position = 0.72
    ec_ramp.color_ramp.elements[1].color = (1.0, 0.74, 0.16, 1.0)
    nt_v.links.new(sep_v.outputs["Z"], ec_ramp.inputs["Fac"])
    nt_v.links.new(ec_ramp.outputs["Color"], vol_v.inputs["Emission Color"])

    cm = nt_v.nodes.new("ShaderNodeMath")
    cm.operation = "MULTIPLY"
    nt_v.links.new(rr.outputs["Color"], cm.inputs[0])
    nt_v.links.new(zr.outputs["Color"], cm.inputs[1])

    es = nt_v.nodes.new("ShaderNodeMath")
    es.operation = "MULTIPLY"
    es.inputs[1].default_value = 1.45
    nt_v.links.new(cm.outputs["Value"], es.inputs[0])
    nt_v.links.new(es.outputs["Value"], vol_v.inputs["Emission Strength"])

    ds = nt_v.nodes.new("ShaderNodeMath")
    ds.operation = "MULTIPLY"
    ds.inputs[1].default_value = 0.16
    nt_v.links.new(cm.outputs["Value"], ds.inputs[0])
    nt_v.links.new(ds.outputs["Value"], vol_v.inputs["Density"])
    nt_v.links.new(vol_v.outputs["Volume"], out_v.inputs["Volume"])

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=0.28,
        depth=2.25,
        location=(altar_x, altar_y, 1.54),
    )
    aura_obj = bpy.context.active_object
    aura_obj.name = "AltarVortex_Aura"
    aura_obj.data.materials.append(mat_vol)


def create_cloud_sea() -> None:
    """Create a moody stormy golden-dusk cloud sea plane underneath at Z = -4.2."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=145.0)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        swell = (
            0.24 * math.sin(v.co.x * 0.17 + v.co.y * 0.11)
            + 0.17 * math.cos(v.co.y * 0.21 - v.co.x * 0.13)
            + 0.09 * math.sin((v.co.x + v.co.y) * 0.40)
        )
        horizon_taper = math.exp(-(r * r) / 1600.0)
        v.co.z = swell * horizon_taper

    mesh = bpy.data.meshes.new("CloudSeaMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    cloud_obj = bpy.data.objects.new("CloudSea", mesh)
    cloud_obj.location = (1.5, -0.5, -4.2)
    bpy.context.scene.collection.objects.link(cloud_obj)

    mat = bpy.data.materials.new("Mat_CloudSea")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (860, 0)

    mix_trans = nt.nodes.new("ShaderNodeMixShader")
    mix_trans.location = (640, 0)
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.location = (320, 220)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, -40)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.85
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 1.2
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.13

    nt.links.new(trans.outputs["BSDF"], mix_trans.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix_trans.inputs[2])
    nt.links.new(mix_trans.outputs["Shader"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, 0)

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-560, 140)
    noise_macro.inputs["Scale"].default_value = 0.085
    noise_macro.inputs["Detail"].default_value = 7.0
    noise_macro.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], noise_macro.inputs["Vector"])

    noise_detail = nt.nodes.new("ShaderNodeTexNoise")
    noise_detail.location = (-560, -140)
    noise_detail.inputs["Scale"].default_value = 0.26
    noise_detail.inputs["Detail"].default_value = 6.0
    noise_detail.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise_detail.inputs["Vector"])

    mix_n = nt.nodes.new("ShaderNodeMath")
    mix_n.operation = "MULTIPLY_ADD"
    mix_n.location = (-300, 60)
    mix_n.inputs[1].default_value = 0.72
    nt.links.new(noise_macro.outputs["Fac"], mix_n.inputs[0])
    nt.links.new(noise_detail.outputs["Fac"], mix_n.inputs[2])

    # Deep storm-indigo troughs rising into warm golden-dusk sunlit crests
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-40, 140)
    ramp.color_ramp.elements[0].position = 0.34
    ramp.color_ramp.elements[0].color = (0.06, 0.09, 0.19, 1.0)
    mid = ramp.color_ramp.elements.new(0.58)
    mid.color = (0.24, 0.24, 0.37, 1.0)
    ramp.color_ramp.elements[2].position = 0.86
    ramp.color_ramp.elements[2].color = (0.90, 0.60, 0.38, 1.0)
    nt.links.new(mix_n.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (60, -220)
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.35
    nt.links.new(noise_detail.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    sep_obj = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_obj.location = (-560, 380)
    nt.links.new(tc.outputs["Generated"], sep_obj.inputs["Vector"])

    sub_gx = nt.nodes.new("ShaderNodeMath")
    sub_gx.operation = "SUBTRACT"
    sub_gx.inputs[1].default_value = 0.5
    nt.links.new(sep_obj.outputs["X"], sub_gx.inputs[0])

    sub_gy = nt.nodes.new("ShaderNodeMath")
    sub_gy.operation = "SUBTRACT"
    sub_gy.inputs[1].default_value = 0.5
    nt.links.new(sep_obj.outputs["Y"], sub_gy.inputs[0])

    sq_x = nt.nodes.new("ShaderNodeMath")
    sq_x.operation = "MULTIPLY"
    nt.links.new(sub_gx.outputs["Value"], sq_x.inputs[0])
    nt.links.new(sub_gx.outputs["Value"], sq_x.inputs[1])

    sq_y = nt.nodes.new("ShaderNodeMath")
    sq_y.operation = "MULTIPLY"
    nt.links.new(sub_gy.outputs["Value"], sq_y.inputs[0])
    nt.links.new(sub_gy.outputs["Value"], sq_y.inputs[1])

    add_r = nt.nodes.new("ShaderNodeMath")
    add_r.operation = "ADD"
    nt.links.new(sq_x.outputs["Value"], add_r.inputs[0])
    nt.links.new(sq_y.outputs["Value"], add_r.inputs[1])

    fade_ramp = nt.nodes.new("ShaderNodeValToRGB")
    fade_ramp.location = (240, 380)
    fade_ramp.color_ramp.elements[0].position = 0.04
    fade_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    fade_ramp.color_ramp.elements[1].position = 0.22
    fade_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(add_r.outputs["Value"], fade_ramp.inputs["Fac"])
    nt.links.new(fade_ramp.outputs["Color"], mix_trans.inputs["Fac"])

    cloud_obj.data.materials.append(mat)

    # Subtle drifting mist wisps just beneath the jagged floating island spikes
    mat_wisp = bpy.data.materials.new("Mat_CloudWisps")
    nt_w = ensure_material_nodes(mat_wisp)
    nt_w.nodes.clear()
    out_w = nt_w.nodes.new("ShaderNodeOutputMaterial")
    vol_w = nt_w.nodes.new("ShaderNodeVolumePrincipled")
    vol_w.inputs["Color"].default_value = (0.86, 0.78, 0.80, 1.0)
    vol_w.inputs["Anisotropy"].default_value = 0.35

    tc_w = nt_w.nodes.new("ShaderNodeTexCoord")
    noise_w = nt_w.nodes.new("ShaderNodeTexNoise")
    noise_w.inputs["Scale"].default_value = 0.42
    noise_w.inputs["Detail"].default_value = 4.0
    nt_w.links.new(tc_w.outputs["Object"], noise_w.inputs["Vector"])

    sep_w = nt_w.nodes.new("ShaderNodeSeparateXYZ")
    nt_w.links.new(tc_w.outputs["Generated"], sep_w.inputs["Vector"])

    z_bell = nt_w.nodes.new("ShaderNodeValToRGB")
    z_bell.color_ramp.elements[0].position = 0.05
    z_bell.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    mid_z = z_bell.color_ramp.elements.new(0.5)
    mid_z.color = (1.0, 1.0, 1.0, 1.0)
    z_bell.color_ramp.elements[2].position = 0.95
    z_bell.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)
    nt_w.links.new(sep_w.outputs["Z"], z_bell.inputs["Fac"])

    n_ramp = nt_w.nodes.new("ShaderNodeValToRGB")
    n_ramp.color_ramp.elements[0].position = 0.48
    n_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    n_ramp.color_ramp.elements[1].position = 0.80
    n_ramp.color_ramp.elements[1].color = (0.10, 0.10, 0.10, 1.0)
    nt_w.links.new(noise_w.outputs["Fac"], n_ramp.inputs["Fac"])

    dens_mul = nt_w.nodes.new("ShaderNodeMath")
    dens_mul.operation = "MULTIPLY"
    nt_w.links.new(z_bell.outputs["Color"], dens_mul.inputs[0])
    nt_w.links.new(n_ramp.outputs["Color"], dens_mul.inputs[1])
    nt_w.links.new(dens_mul.outputs["Value"], vol_w.inputs["Density"])
    nt_w.links.new(vol_w.outputs["Volume"], out_w.inputs["Volume"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.2, -0.4, -2.9))
    wisp_box = bpy.context.active_object
    wisp_box.name = "CloudWisps"
    wisp_box.scale = (26.0, 26.0, 1.8)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    wisp_box.data.materials.append(mat_wisp)


def setup_world_and_lighting(scene: bpy.types.Scene) -> None:
    """Create moody stormy golden-dusk sky + warm sun key + cool storm-blue rim + cyan/gold point lights."""
    world = bpy.data.worlds.new("StormyGoldenDuskSky")
    scene.world = world
    nt = ensure_material_nodes(world)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (520, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (260, 0)
    bg.inputs["Strength"].default_value = 0.075
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.location = (-120, 0)
    sky_types = {item.identifier for item in sky.bl_rna.properties["sky_type"].enum_items}
    if "NISHITA" in sky_types:
        sky.sky_type = "NISHITA"
    elif "MULTIPLE_SCATTERING" in sky_types:
        sky.sky_type = "MULTIPLE_SCATTERING"
    elif "SINGLE_SCATTERING" in sky_types:
        sky.sky_type = "SINGLE_SCATTERING"
    else:
        sky.sky_type = "HOSEK_WILKIE"

    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False
    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(4.8)
    if hasattr(sky, "sun_rotation"):
        sky.sun_rotation = math.radians(142.0)
    if hasattr(sky, "altitude"):
        sky.altitude = 2400.0
    if hasattr(sky, "air_density"):
        sky.air_density = 2.1
    if hasattr(sky, "dust_density"):
        sky.dust_density = 2.2
    if hasattr(sky, "ozone_density"):
        sky.ozone_density = 4.2

    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])

    # Warm golden-dusk directional sun key raking from back-left
    sun_data = bpy.data.lights.new("SunKey", type="SUN")
    sun_data.energy = 3.9
    sun_data.color = (1.0, 0.74, 0.44)
    sun_data.angle = math.radians(2.0)
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.location = (-6.0, 5.0, 6.0)
    sun_obj.rotation_euler = Euler((math.radians(73.0), 0.0, math.radians(-132.0)), "XYZ")

    # Cool storm-blue rim light sculpting the opposite flanks and jagged rock cliffs
    rim_data = bpy.data.lights.new("StormBlueRim", type="AREA")
    rim_data.shape = "RECTANGLE"
    rim_data.size = 11.0
    rim_data.size_y = 6.0
    rim_data.energy = 140.0
    rim_data.color = (0.28, 0.56, 1.0)
    rim_obj = bpy.data.objects.new("StormBlueRim", rim_data)
    scene.collection.objects.link(rim_obj)
    rim_obj.location = (6.5, 5.5, 5.0)
    rim_obj.rotation_euler = Euler((math.radians(56.0), 0.0, math.radians(130.0)), "XYZ")

    # Soft front-right twilight sky fill so dark iron and moss crevices stay legible
    fill_data = bpy.data.lights.new("SkyFill", type="AREA")
    fill_data.shape = "RECTANGLE"
    fill_data.size = 12.0
    fill_data.size_y = 7.0
    fill_data.energy = 80.0
    fill_data.color = (0.50, 0.68, 1.0)
    fill_obj = bpy.data.objects.new("SkyFill", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.location = (8.5, -7.5, 6.0)
    fill_obj.rotation_euler = Euler((math.radians(52.0), 0.0, math.radians(42.0)), "XYZ")

    # Cyan point light at the west geyser pedestal (-1, -1)
    geyser_light = bpy.data.lights.new("GeyserCyanLight", type="POINT")
    geyser_light.energy = 175.0
    geyser_light.color = (0.08, 0.88, 1.0)
    geyser_light.shadow_soft_size = 0.28
    geyser_light_obj = bpy.data.objects.new("GeyserCyanLight", geyser_light)
    scene.collection.objects.link(geyser_light_obj)
    geyser_light_obj.location = (-1.0, -1.0, 0.95)

    # Cyan + sacrificial gold point lights illuminating the Altar (0, 1) and its 5 rune pillars
    altar_cyan = bpy.data.lights.new("AltarVortexCyanLight", type="POINT")
    altar_cyan.energy = 140.0
    altar_cyan.color = (0.16, 0.88, 1.0)
    altar_cyan.shadow_soft_size = 0.30
    altar_cyan_obj = bpy.data.objects.new("AltarVortexCyanLight", altar_cyan)
    scene.collection.objects.link(altar_cyan_obj)
    altar_cyan_obj.location = (0.0, 1.0, 1.25)

    altar_gold = bpy.data.lights.new("AltarVortexGoldLight", type="POINT")
    altar_gold.energy = 90.0
    altar_gold.color = (1.0, 0.72, 0.18)
    altar_gold.shadow_soft_size = 0.26
    altar_gold_obj = bpy.data.objects.new("AltarVortexGoldLight", altar_gold)
    scene.collection.objects.link(altar_gold_obj)
    altar_gold_obj.location = (0.0, 1.0, 0.82)

    # Warm amber glow from the Sun Turret orb (1, 2) and Sun Workshop forge (1, 1)
    sun_orb = bpy.data.lights.new("SunTowerOrbLight", type="POINT")
    sun_orb.energy = 65.0
    sun_orb.color = (1.0, 0.48, 0.06)
    sun_orb.shadow_soft_size = 0.22
    sun_orb_obj = bpy.data.objects.new("SunTowerOrbLight", sun_orb)
    scene.collection.objects.link(sun_orb_obj)
    sun_orb_obj.location = (1.0, 2.0, 1.15)

    forge_light = bpy.data.lights.new("SunWorkshopForgeLight", type="POINT")
    forge_light.energy = 45.0
    forge_light.color = (1.0, 0.46, 0.06)
    forge_light.shadow_soft_size = 0.22
    forge_obj = bpy.data.objects.new("SunWorkshopForgeLight", forge_light)
    scene.collection.objects.link(forge_obj)
    forge_obj.location = (1.0, 1.0, 0.42)


def setup_camera_and_render_settings(scene: bpy.types.Scene) -> None:
    """Configure hero isometric 3/4 35mm camera with subtle DoF (f/8.0) and 1920x1080 AgX output."""
    target = bpy.data.objects.new("CameraTarget", None)
    scene.collection.objects.link(target)
    target.location = (0.90, -0.05, 0.65)

    cam_data = bpy.data.cameras.new("HeroCamera")
    cam_data.type = "PERSP"
    cam_data.lens = 35.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 250.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = target
    cam_data.dof.aperture_fstop = 8.0

    cam_obj = bpy.data.objects.new("HeroCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (10.15, -9.80, 4.15)

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    scene.camera = cam_obj

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(OUTPUT_PATH)

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.15


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    clear_scene()
    scene = bpy.context.scene

    device_desc = configure_cycles_gpu(scene)
    build_diorama()
    enhance_imported_materials()
    create_geyser_beam()
    create_altar_vortex(0.0, 1.0)
    create_cloud_sea()
    setup_world_and_lighting(scene)
    setup_camera_and_render_settings(scene)

    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = time.perf_counter() - t0

    size_bytes = OUTPUT_PATH.stat().st_size if OUTPUT_PATH.exists() else 0
    print(
        f"[cycles_v2] Render complete in {elapsed:.2f}s | "
        f"Device={device_desc} | Output={OUTPUT_PATH} ({size_bytes} bytes)"
    )


if __name__ == "__main__":
    main()
