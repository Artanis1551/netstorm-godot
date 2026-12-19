"""Generate 8 iconic NetStorm: Islands at War modular low-poly GLB assets.

Outputs (relative to repository root):
  - godot/assets/models/altar.glb         (< 2,500 tris)
  - godot/assets/models/sun_workshop.glb  (< 2,500 tris)
  - godot/assets/models/golem.glb         (< 1,200 tris)
  - godot/assets/models/sun_blocker.glb   (< 1,000 tris)
  - godot/assets/models/crossbow.glb      (< 1,800 tris)
  - godot/assets/models/whirlibase.glb    (< 1,500 tris)
  - godot/assets/models/whirligig.glb     (< 1,000 tris)
  - godot/assets/models/sun_balloon.glb   (< 1,500 tris)
  - tools/blender/previews/netstorm_universe_lineup.png (1280x720 ortho isometric lineup)

Coordinate convention:
  - 1.0m per grid tile.
  - Blender +Z up -> glTF/Godot +Y up (export_yup=True).
  - Blender +Y forward -> glTF/Godot -Z forward.
  - Asset origin sits at tile base center (z = 0 in Blender -> y = 0 in Godot).

Usage:
  blender --background --python tools/blender/generate_netstorm_universe.py
"""

from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "godot" / "assets" / "models"
PREVIEW_PATH = REPO_ROOT / "tools" / "blender" / "previews" / "netstorm_universe_lineup.png"


def clear_scene() -> None:
    """Reset Blender scene to a clean empty state."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_object_mode() -> None:
    """Ensure Blender is in OBJECT mode if an active object exists."""
    active = bpy.context.view_layer.objects.active
    if active is not None and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float = 0.78,
    metallic: float = 0.0,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Create or reuse a Principled BSDF material compatible with Blender 4.x and 5.x."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission_color is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission_color
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def get_palette() -> dict[str, bpy.types.Material]:
    """Return shared cohesive NetStorm gothic-mythological material palette."""
    return {
        "altar_stone": make_material("Mat_AltarStone", (0.23, 0.24, 0.29, 1.0), roughness=0.84),
        "stone": make_material("Mat_SlateStone", (0.29, 0.33, 0.40, 1.0), roughness=0.78),
        "stone_light": make_material("Mat_LightStone", (0.46, 0.49, 0.52, 1.0), roughness=0.78),
        "ivory": make_material("Mat_IvoryStone", (0.76, 0.72, 0.63, 1.0), roughness=0.68),
        "timber": make_material("Mat_DarkTimber", (0.31, 0.21, 0.13, 1.0), roughness=0.84),
        "dark_iron": make_material("Mat_DarkIron", (0.18, 0.20, 0.24, 1.0), roughness=0.45, metallic=0.68),
        "bronze": make_material("Mat_BronzeTrim", (0.58, 0.45, 0.25, 1.0), roughness=0.40, metallic=0.68),
        "gold": make_material("Mat_GoldAccent", (0.86, 0.67, 0.22, 1.0), roughness=0.30, metallic=0.85),
        "steel": make_material("Mat_DiscSteel", (0.72, 0.78, 0.85, 1.0), roughness=0.25, metallic=0.88),
        "balloon_fabric": make_material("Mat_BalloonFabric", (0.95, 0.83, 0.50, 1.0), roughness=0.66),
        "rune_sun": make_material(
            "Mat_RuneSun",
            (1.0, 0.68, 0.05, 1.0),
            roughness=0.16,
            metallic=0.12,
            emission_color=(1.0, 0.66, 0.04, 1.0),
            emission_strength=4.2,
        ),
        "rune_wind": make_material(
            "Mat_RuneWind",
            (0.06, 0.84, 0.66, 1.0),
            roughness=0.18,
            metallic=0.10,
            emission_color=(0.06, 0.92, 0.72, 1.0),
            emission_strength=3.8,
        ),
        "rune_rain": make_material(
            "Mat_RuneRain",
            (0.08, 0.34, 0.98, 1.0),
            roughness=0.18,
            metallic=0.12,
            emission_color=(0.08, 0.38, 1.0, 1.0),
            emission_strength=4.0,
        ),
        "rune_thunder": make_material(
            "Mat_RuneThunder",
            (0.58, 0.14, 0.98, 1.0),
            roughness=0.18,
            metallic=0.12,
            emission_color=(0.62, 0.16, 1.0, 1.0),
            emission_strength=4.2,
        ),
        "rune_storm": make_material(
            "Mat_RuneStorm",
            (0.04, 0.82, 1.0, 1.0),
            roughness=0.16,
            metallic=0.12,
            emission_color=(0.04, 0.88, 1.0, 1.0),
            emission_strength=4.4,
        ),
        "glow_amber": make_material(
            "Mat_GlowAmber",
            (1.0, 0.48, 0.04, 1.0),
            roughness=0.18,
            metallic=0.08,
            emission_color=(1.0, 0.46, 0.03, 1.0),
            emission_strength=4.2,
        ),
        "glow_cyan": make_material(
            "Mat_GlowCyan",
            (0.04, 0.76, 0.98, 1.0),
            roughness=0.18,
            metallic=0.10,
            emission_color=(0.04, 0.84, 1.0, 1.0),
            emission_strength=3.8,
        ),
    }


def apply_smart_uv(obj: bpy.types.Object) -> None:
    """Recalculate outward normals and generate non-overlapping Smart UVs."""
    ensure_object_mode()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def apply_bevel(obj: bpy.types.Object, width: float = 0.02, segments: int = 1) -> None:
    """Apply scale/rotation transforms and a clamped bevel modifier."""
    ensure_object_mode()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = width
        bev.segments = segments
        bev.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=bev.name)


def finalize_object(
    obj: bpy.types.Object,
    material: bpy.types.Material | None = None,
    bevel_width: float = 0.0,
    bevel_segments: int = 1,
) -> bpy.types.Object:
    """Apply transforms, optional bevel, material, outward normals, and Smart UVs."""
    apply_bevel(obj, width=bevel_width, segments=bevel_segments)
    if material is not None and material.name not in [m.name for m in obj.data.materials]:
        obj.data.materials.append(material)
    apply_smart_uv(obj)
    return obj


def create_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.018,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled box primitive centered at location."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return finalize_object(obj, material=material, bevel_width=bevel_width)


def create_cylinder(
    name: str,
    vertices: int,
    radius: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.012,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled cylinder primitive centered at location."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    return finalize_object(obj, material=material, bevel_width=bevel_width)


def create_cone(
    name: str,
    vertices: int,
    radius1: float,
    radius2: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.0,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a frustum/cone primitive centered at location."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    return finalize_object(obj, material=material, bevel_width=bevel_width)


def create_icosphere(
    name: str,
    subdivisions: int,
    radius: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    """Create a low-poly icosphere."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=subdivisions,
        radius=radius,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    return finalize_object(obj, material=material, bevel_width=0.0)


def create_bmesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Convert a BMesh into a scene object with consistent outward normals and Smart UVs."""
    ensure_object_mode()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    return finalize_object(obj, material=material, bevel_width=0.0)


def create_torus_ring(
    name: str,
    major_radius: float,
    minor_radius: float,
    major_segments: int,
    minor_segments: int,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a deterministic low-poly torus ring via BMesh."""
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for i in range(major_segments):
        theta = (2.0 * math.pi * i) / major_segments
        ct, st = math.cos(theta), math.sin(theta)
        loop: list[bmesh.types.BMVert] = []
        for j in range(minor_segments):
            phi = (2.0 * math.pi * j) / minor_segments
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_radius + minor_radius * cp
            loop.append(bm.verts.new((r * ct, r * st, minor_radius * sp)))
        rings.append(loop)

    for i in range(major_segments):
        ni = (i + 1) % major_segments
        for j in range(minor_segments):
            nj = (j + 1) % minor_segments
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


def create_octa_crystal(
    name: str,
    radius: float,
    height: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    sides: int = 6,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a faceted double-pointed crystal centered at location."""
    bm = bmesh.new()
    half_h = height * 0.5
    top_v = bm.verts.new((0.0, 0.0, half_h))
    bot_v = bm.verts.new((0.0, 0.0, -half_h))
    mid_ring = [
        bm.verts.new(
            (
                radius * math.cos(2.0 * math.pi * i / sides),
                radius * math.sin(2.0 * math.pi * i / sides),
                0.0,
            )
        )
        for i in range(sides)
    ]
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((mid_ring[i], mid_ring[ni], top_v))
        bm.faces.new((mid_ring[ni], mid_ring[i], bot_v))

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


def create_swept_quad_strip(
    name: str,
    points: list[tuple[Vector, float, float]],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Sweep a rectangular cross-section along 3D path points [(pos, half_w, half_h), ...]."""
    bm = bmesh.new()
    sections: list[list[bmesh.types.BMVert]] = []
    n = len(points)
    for idx, (pos, hw, hh) in enumerate(points):
        if idx == 0:
            tangent = (points[1][0] - pos).normalized()
        elif idx == n - 1:
            tangent = (pos - points[-2][0]).normalized()
        else:
            tangent = (points[idx + 1][0] - points[idx - 1][0]).normalized()

        up_ref = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tangent.cross(up_ref).normalized()
        up = side.cross(tangent).normalized()

        corners = [
            pos - side * hw - up * hh,
            pos + side * hw - up * hh,
            pos + side * hw + up * hh,
            pos - side * hw + up * hh,
        ]
        sections.append([bm.verts.new(c) for c in corners])

    for i in range(n - 1):
        for j in range(4):
            nj = (j + 1) % 4
            bm.faces.new((sections[i][j], sections[i][nj], sections[i + 1][nj], sections[i + 1][j]))
    bm.faces.new(list(reversed(sections[0])))
    bm.faces.new(sections[-1])

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


def create_gothic_arch(
    name: str,
    span_width: float,
    thickness: float,
    pier_height: float,
    arch_rise: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a pointed gothic stone archway centered in X with base at z = 0."""
    hw = span_width * 0.5
    post_w = 0.085
    ht = thickness * 0.5
    # Arch profile along X-Z plane from left pier base to apex to right pier base
    outer_pts = [
        (-hw - post_w, 0.0),
        (-hw - post_w, pier_height),
        (-hw * 0.55, pier_height + arch_rise * 0.72),
        (0.0, pier_height + arch_rise + 0.09),
        (hw * 0.55, pier_height + arch_rise * 0.72),
        (hw + post_w, pier_height),
        (hw + post_w, 0.0),
    ]
    inner_pts = [
        (-hw, 0.0),
        (-hw, pier_height * 0.96),
        (-hw * 0.48, pier_height + arch_rise * 0.50),
        (0.0, pier_height + arch_rise - 0.02),
        (hw * 0.48, pier_height + arch_rise * 0.50),
        (hw, pier_height * 0.96),
        (hw, 0.0),
    ]

    bm = bmesh.new()
    front_out = [bm.verts.new((x, ht, z)) for x, z in outer_pts]
    front_in = [bm.verts.new((x, ht, z)) for x, z in inner_pts]
    back_out = [bm.verts.new((x, -ht, z)) for x, z in outer_pts]
    back_in = [bm.verts.new((x, -ht, z)) for x, z in inner_pts]

    for i in range(len(outer_pts) - 1):
        # Front, back, outer rim, inner intrados
        bm.faces.new((front_out[i], front_out[i + 1], front_in[i + 1], front_in[i]))
        bm.faces.new((back_in[i], back_in[i + 1], back_out[i + 1], back_out[i]))
        bm.faces.new((front_out[i], back_out[i], back_out[i + 1], front_out[i + 1]))
        bm.faces.new((back_in[i], front_in[i], front_in[i + 1], back_in[i + 1]))

    # Ground feet caps
    bm.faces.new((front_out[0], front_in[0], back_in[0], back_out[0]))
    bm.faces.new((front_in[-1], front_out[-1], back_out[-1], back_in[-1]))

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


def create_solar_gear_wheel(
    name: str,
    inner_r: float,
    outer_r: float,
    tooth_r: float,
    thickness: float,
    teeth: int,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a crisp low-poly bronze gear ring with radial teeth in the X-Z plane."""
    bm = bmesh.new()
    ht = thickness * 0.5
    steps = teeth * 2
    front_out: list[bmesh.types.BMVert] = []
    front_in: list[bmesh.types.BMVert] = []
    back_out: list[bmesh.types.BMVert] = []
    back_in: list[bmesh.types.BMVert] = []

    for i in range(steps):
        ang = 2.0 * math.pi * i / steps
        r_out = tooth_r if (i % 2 == 0) else outer_r
        ca, sa = math.cos(ang), math.sin(ang)
        front_out.append(bm.verts.new((r_out * ca, ht, r_out * sa)))
        back_out.append(bm.verts.new((r_out * ca, -ht, r_out * sa)))
        front_in.append(bm.verts.new((inner_r * ca, ht, inner_r * sa)))
        back_in.append(bm.verts.new((inner_r * ca, -ht, inner_r * sa)))

    for i in range(steps):
        ni = (i + 1) % steps
        bm.faces.new((front_in[i], front_out[i], front_out[ni], front_in[ni]))
        bm.faces.new((back_out[i], back_in[i], back_in[ni], back_out[ni]))
        bm.faces.new((front_out[i], back_out[i], back_out[ni], front_out[ni]))
        bm.faces.new((back_in[i], front_in[i], front_in[ni], back_in[ni]))

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


# ---------------------------------------------------------------------------
# 1. Altar (altar.glb < 2,500 tris)
# ---------------------------------------------------------------------------
def build_altar() -> list[bpy.types.Object]:
    """Monolithic gothic sacrificial platform with central slab and 5 elemental rune pillars."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Wide monolithic base platform grounded at z = 0
    base = create_cylinder(
        "Altar_Platform",
        vertices=10,
        radius=0.47,
        depth=0.14,
        location=(0.0, 0.0, 0.07),
        material=pal["altar_stone"],
        bevel_width=0.02,
    )
    objs.append(base)

    # Secondary stepped dais
    dais = create_cylinder(
        "Altar_Dais",
        vertices=10,
        radius=0.33,
        depth=0.10,
        location=(0.0, 0.0, 0.19),
        material=pal["stone_light"],
        bevel_width=0.015,
    )
    objs.append(dais)

    # Central elevated sacrificial slab & bronze framing
    slab_pedestal = create_box(
        "Altar_SlabPedestal",
        size=(0.24, 0.30, 0.12),
        location=(0.0, 0.0, 0.30),
        material=pal["altar_stone"],
        bevel_width=0.014,
    )
    objs.append(slab_pedestal)

    slab_top = create_box(
        "Altar_SacrificialSlab",
        size=(0.30, 0.36, 0.06),
        location=(0.0, 0.0, 0.39),
        material=pal["bronze"],
        bevel_width=0.014,
    )
    objs.append(slab_top)

    slab_inlay = create_box(
        "Altar_SlabRuneInlay",
        size=(0.14, 0.22, 0.02),
        location=(0.0, 0.0, 0.422),
        material=pal["rune_storm"],
        bevel_width=0.0,
    )
    objs.append(slab_inlay)

    # 5 distinct rune pillars around the perimeter: Sun, Wind, Rain, Thunder, Storm
    pillar_specs = [
        ("Sun", pal["stone"], pal["rune_sun"], 0.38),
        ("Wind", pal["ivory"], pal["rune_wind"], 0.36),
        ("Rain", pal["altar_stone"], pal["rune_rain"], 0.36),
        ("Thunder", pal["dark_iron"], pal["rune_thunder"], 0.38),
        ("Storm", pal["stone_light"], pal["rune_storm"], 0.44),
    ]

    for idx, (element, shaft_mat, rune_mat, shaft_h) in enumerate(pillar_specs):
        ang = math.radians(-90.0 + idx * 72.0)
        px = 0.38 * math.cos(ang)
        py = 0.38 * math.sin(ang)

        plinth = create_box(
            f"Altar_PillarPlinth_{element}",
            size=(0.13, 0.13, 0.08),
            location=(px, py, 0.18),
            material=pal["altar_stone"],
            bevel_width=0.01,
            rotation=(0.0, 0.0, ang),
        )
        objs.append(plinth)

        shaft = create_cone(
            f"Altar_PillarShaft_{element}",
            vertices=6,
            radius1=0.055,
            radius2=0.042,
            depth=shaft_h,
            location=(px, py, 0.22 + shaft_h * 0.5),
            material=shaft_mat,
            bevel_width=0.0,
            rotation=(0.0, 0.0, ang),
        )
        objs.append(shaft)

        cap_z = 0.22 + shaft_h
        collar = create_cylinder(
            f"Altar_PillarCollar_{element}",
            vertices=6,
            radius=0.056,
            depth=0.035,
            location=(px, py, cap_z + 0.015),
            material=pal["bronze"],
            bevel_width=0.0,
            rotation=(0.0, 0.0, ang),
        )
        objs.append(collar)

        # Element-specific glowing rune cap silhouette
        if element == "Sun":
            objs.append(
                create_torus_ring(
                    "Altar_RuneCap_Sun",
                    major_radius=0.052,
                    minor_radius=0.016,
                    major_segments=10,
                    minor_segments=4,
                    location=(px, py, cap_z + 0.10),
                    material=rune_mat,
                    rotation=(math.radians(90.0), 0.0, ang),
                )
            )
            objs.append(
                create_icosphere(
                    "Altar_RuneCore_Sun",
                    subdivisions=1,
                    radius=0.03,
                    location=(px, py, cap_z + 0.10),
                    material=rune_mat,
                )
            )
        elif element == "Wind":
            objs.append(
                create_octa_crystal(
                    "Altar_RuneCap_Wind",
                    radius=0.048,
                    height=0.14,
                    location=(px, py, cap_z + 0.10),
                    material=rune_mat,
                    sides=4,
                    rotation=(0.0, 0.0, ang),
                )
            )
            objs.append(
                create_box(
                    "Altar_WindFin",
                    size=(0.018, 0.12, 0.06),
                    location=(px, py, cap_z + 0.09),
                    material=pal["ivory"],
                    bevel_width=0.0,
                    rotation=(0.0, 0.0, ang),
                )
            )
        elif element == "Rain":
            objs.append(
                create_cone(
                    "Altar_RainChalice",
                    vertices=6,
                    radius1=0.025,
                    radius2=0.062,
                    depth=0.06,
                    location=(px, py, cap_z + 0.06),
                    material=pal["bronze"],
                )
            )
            objs.append(
                create_octa_crystal(
                    "Altar_RuneCap_Rain",
                    radius=0.045,
                    height=0.13,
                    location=(px, py, cap_z + 0.13),
                    material=rune_mat,
                    sides=6,
                )
            )
        elif element == "Thunder":
            objs.append(
                create_cone(
                    "Altar_RuneCap_Thunder",
                    vertices=4,
                    radius1=0.050,
                    radius2=0.008,
                    depth=0.17,
                    location=(px, py, cap_z + 0.115),
                    material=rune_mat,
                    rotation=(math.radians(12.0), 0.0, ang),
                )
            )
        else:  # Storm
            objs.append(
                create_octa_crystal(
                    "Altar_RuneCap_Storm",
                    radius=0.058,
                    height=0.17,
                    location=(px, py, cap_z + 0.125),
                    material=rune_mat,
                    sides=6,
                )
            )
            objs.append(
                create_torus_ring(
                    "Altar_StormHalo",
                    major_radius=0.072,
                    minor_radius=0.010,
                    major_segments=10,
                    minor_segments=4,
                    location=(px, py, cap_z + 0.125),
                    material=pal["gold"],
                    rotation=(math.radians(25.0), 0.0, ang),
                )
            )

    return objs


# ---------------------------------------------------------------------------
# 2. Sun Workshop (sun_workshop.glb < 2,500 tris)
# ---------------------------------------------------------------------------
def build_sun_workshop() -> list[bpy.types.Object]:
    """Ornate Sun forge with beveled stone archways, bronze solar gear wheel, chimney, and amber hearth."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Stepped stone foundation grounded at z = 0
    plinth = create_box(
        "Workshop_Plinth",
        size=(0.94, 0.94, 0.12),
        location=(0.0, 0.0, 0.06),
        material=pal["altar_stone"],
        bevel_width=0.018,
    )
    objs.append(plinth)

    # Open forge upper lintel + back wall so the amber hearth glows clearly through the 3 archways
    upper_collar = create_box(
        "Workshop_UpperCollar",
        size=(0.68, 0.68, 0.14),
        location=(0.0, 0.0, 0.47),
        material=pal["stone"],
        bevel_width=0.015,
    )
    objs.append(upper_collar)

    back_wall = create_box(
        "Workshop_BackWall",
        size=(0.12, 0.56, 0.34),
        location=(-0.29, 0.0, 0.29),
        material=pal["stone"],
        bevel_width=0.012,
    )
    objs.append(back_wall)

    # Corner dark iron structural buttresses
    for cx in (-0.33, 0.33):
        for cy in (-0.33, 0.33):
            buttress = create_box(
                f"Workshop_Buttress_{'P' if cx > 0 else 'N'}_{'P' if cy > 0 else 'N'}",
                size=(0.12, 0.12, 0.46),
                location=(cx, cy, 0.35),
                material=pal["dark_iron"],
                bevel_width=0.01,
            )
            objs.append(buttress)

    # Beveled gothic stone archways on front (+Y), iso-south (-Y), and east (+X) facades
    for tag, loc, rot_z in (
        ("Front", (0.0, 0.34, 0.12), 0.0),
        ("IsoSouth", (0.0, -0.34, 0.12), 0.0),
        ("East", (0.34, 0.0, 0.12), math.pi * 0.5),
    ):
        arch = create_gothic_arch(
            f"Workshop_Arch_{tag}",
            span_width=0.32,
            thickness=0.09,
            pier_height=0.18,
            arch_rise=0.15,
            location=loc,
            material=pal["ivory"],
            rotation=(0.0, 0.0, rot_z),
        )
        objs.append(arch)

    # Warm glowing amber hearth basin & central fire core visible through all open archways
    hearth_bed = create_cylinder(
        "Workshop_HearthBed",
        vertices=8,
        radius=0.21,
        depth=0.09,
        location=(0.02, 0.0, 0.165),
        material=pal["dark_iron"],
        bevel_width=0.01,
    )
    objs.append(hearth_bed)

    hearth = create_icosphere(
        "Workshop_HearthCore",
        subdivisions=2,
        radius=0.165,
        location=(0.02, 0.0, 0.26),
        material=pal["glow_amber"],
        scale=(1.0, 1.0, 0.85),
    )
    objs.append(hearth)

    anvil_slab = create_box(
        "Workshop_AnvilApse",
        size=(0.16, 0.22, 0.10),
        location=(0.0, -0.40, 0.16),
        material=pal["dark_iron"],
        bevel_width=0.01,
    )
    objs.append(anvil_slab)

    # Pitched stone-and-bronze forge roof
    roof_eave = create_box(
        "Workshop_RoofEave",
        size=(0.82, 0.82, 0.07),
        location=(0.0, 0.0, 0.575),
        material=pal["bronze"],
        bevel_width=0.012,
    )
    objs.append(roof_eave)

    roof_cap = create_cone(
        "Workshop_RoofPyramid",
        vertices=4,
        radius1=0.52,
        radius2=0.14,
        depth=0.26,
        location=(0.0, 0.0, 0.74),
        material=pal["stone_light"],
        bevel_width=0.012,
        rotation=(0.0, 0.0, math.radians(45.0)),
    )
    objs.append(roof_cap)

    roof_crest = create_box(
        "Workshop_RoofCrest",
        size=(0.24, 0.24, 0.05),
        location=(0.0, 0.0, 0.88),
        material=pal["gold"],
        bevel_width=0.01,
    )
    objs.append(roof_crest)

    # Tall stone-and-bronze chimney vent on back-left (-X, +Y) corner
    chimney = create_cylinder(
        "Workshop_Chimney",
        vertices=8,
        radius=0.10,
        depth=0.56,
        location=(-0.22, 0.22, 0.78),
        material=pal["altar_stone"],
        bevel_width=0.01,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(chimney)

    chimney_cowl = create_cone(
        "Workshop_ChimneyCowl",
        vertices=8,
        radius1=0.10,
        radius2=0.13,
        depth=0.09,
        location=(-0.22, 0.22, 1.09),
        material=pal["bronze"],
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(chimney_cowl)

    chimney_ember = create_cylinder(
        "Workshop_ChimneyEmber",
        vertices=8,
        radius=0.07,
        depth=0.03,
        location=(-0.22, 0.22, 1.125),
        material=pal["glow_amber"],
        bevel_width=0.0,
    )
    objs.append(chimney_ember)

    # Ornate bronze solar gear wheel mounted prominently on +X flank
    gear = create_solar_gear_wheel(
        "Workshop_SolarGear",
        inner_r=0.11,
        outer_r=0.19,
        tooth_r=0.24,
        thickness=0.055,
        teeth=8,
        location=(0.39, -0.02, 0.56),
        material=pal["bronze"],
        rotation=(0.0, 0.0, math.pi * 0.5),
    )
    objs.append(gear)

    gear_hub = create_cylinder(
        "Workshop_SolarGearHub",
        vertices=8,
        radius=0.075,
        depth=0.08,
        location=(0.39, -0.02, 0.56),
        material=pal["gold"],
        bevel_width=0.008,
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    objs.append(gear_hub)

    gear_jewel = create_icosphere(
        "Workshop_SolarGearGlow",
        subdivisions=1,
        radius=0.045,
        location=(0.43, -0.02, 0.56),
        material=pal["glow_amber"],
    )
    objs.append(gear_jewel)

    return objs


# ---------------------------------------------------------------------------
# 3. Golem (golem.glb < 1,200 tris)
# ---------------------------------------------------------------------------
def build_golem() -> list[bpy.types.Object]:
    """Chunky carved-stone humanoid Golem with broad sloped shoulders, carved brow, and cyan rune core."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Heavy blocky legs grounded at z = 0
    for sx, tag in ((-0.13, "L"), (0.13, "R")):
        leg = create_box(
            f"Golem_Leg_{tag}",
            size=(0.17, 0.21, 0.30),
            location=(sx, 0.0, 0.15),
            material=pal["stone"],
            bevel_width=0.018,
        )
        objs.append(leg)

        foot = create_box(
            f"Golem_Foot_{tag}",
            size=(0.19, 0.26, 0.08),
            location=(sx, 0.02, 0.04),
            material=pal["altar_stone"],
            bevel_width=0.012,
        )
        objs.append(foot)

    # Stout waist/pelvis
    pelvis = create_box(
        "Golem_Pelvis",
        size=(0.36, 0.24, 0.14),
        location=(0.0, 0.0, 0.35),
        material=pal["bronze"],
        bevel_width=0.014,
    )
    objs.append(pelvis)

    # Broad tapered torso chest (wider at shoulders)
    torso = create_cone(
        "Golem_Torso",
        vertices=4,
        radius1=0.23,
        radius2=0.31,
        depth=0.38,
        location=(0.0, 0.0, 0.59),
        material=pal["stone_light"],
        bevel_width=0.02,
        rotation=(0.0, 0.0, math.radians(45.0)),
    )
    objs.append(torso)

    # Glowing cyan chest rune core + bronze socket ring
    core_ring = create_cylinder(
        "Golem_ChestRing",
        vertices=8,
        radius=0.105,
        depth=0.05,
        location=(0.0, 0.18, 0.60),
        material=pal["bronze"],
        bevel_width=0.008,
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    objs.append(core_ring)

    core_glow = create_octa_crystal(
        "Golem_ChestCore",
        radius=0.072,
        height=0.13,
        location=(0.0, 0.205, 0.60),
        material=pal["glow_cyan"],
        sides=6,
    )
    objs.append(core_glow)

    # Back dorsal rune spine plate so Golem reads clearly from rear/isometric angles too
    back_plate = create_box(
        "Golem_BackPlate",
        size=(0.18, 0.06, 0.24),
        location=(0.0, -0.18, 0.59),
        material=pal["bronze"],
        bevel_width=0.01,
    )
    objs.append(back_plate)

    back_rune = create_box(
        "Golem_BackRune",
        size=(0.055, 0.03, 0.15),
        location=(0.0, -0.21, 0.59),
        material=pal["glow_cyan"],
        bevel_width=0.0,
    )
    objs.append(back_rune)

    # Broad sloped stone shoulders + heavy blocky arms
    for sx, tag in ((-0.29, "L"), (0.29, "R")):
        tilt = -0.22 if sx < 0 else 0.22
        shoulder = create_box(
            f"Golem_Shoulder_{tag}",
            size=(0.21, 0.24, 0.15),
            location=(sx, 0.0, 0.72),
            material=pal["altar_stone"],
            bevel_width=0.02,
            rotation=(0.0, tilt, 0.0),
        )
        objs.append(shoulder)

        arm = create_box(
            f"Golem_Arm_{tag}",
            size=(0.15, 0.17, 0.36),
            location=(sx * 1.12, 0.04, 0.46),
            material=pal["stone"],
            bevel_width=0.016,
            rotation=(math.radians(-10.0), 0.0, 0.0),
        )
        objs.append(arm)

        fist = create_box(
            f"Golem_Fist_{tag}",
            size=(0.18, 0.20, 0.14),
            location=(sx * 1.12, 0.08, 0.25),
            material=pal["bronze"],
            bevel_width=0.014,
        )
        objs.append(fist)

    # Squat carved head tucked between shoulders with heavy overhanging brow
    head = create_box(
        "Golem_Head",
        size=(0.22, 0.22, 0.18),
        location=(0.0, 0.03, 0.84),
        material=pal["stone_light"],
        bevel_width=0.016,
    )
    objs.append(head)

    brow = create_box(
        "Golem_Brow",
        size=(0.25, 0.10, 0.065),
        location=(0.0, 0.12, 0.89),
        material=pal["altar_stone"],
        bevel_width=0.01,
        rotation=(math.radians(12.0), 0.0, 0.0),
    )
    objs.append(brow)

    # Two glowing cyan eyes beneath the carved brow
    for ex, tag in ((-0.055, "L"), (0.055, "R")):
        eye = create_box(
            f"Golem_Eye_{tag}",
            size=(0.042, 0.035, 0.028),
            location=(ex, 0.14, 0.835),
            material=pal["glow_cyan"],
            bevel_width=0.0,
        )
        objs.append(eye)

    return objs


# ---------------------------------------------------------------------------
# 4. Sun Blocker (sun_blocker.glb < 1,000 tris)
# ---------------------------------------------------------------------------
def build_sun_blocker() -> list[bpy.types.Object]:
    """Fortified chunky Sun Barricade stone tower with crenellated battlements, bronze shields, gold band."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Heavy beveled square plinth grounded at z = 0
    plinth = create_box(
        "Blocker_Plinth",
        size=(0.88, 0.88, 0.15),
        location=(0.0, 0.0, 0.075),
        material=pal["altar_stone"],
        bevel_width=0.02,
    )
    objs.append(plinth)

    # Battered octagonal bastion core
    bastion = create_cone(
        "Blocker_Bastion",
        vertices=8,
        radius1=0.41,
        radius2=0.34,
        depth=0.48,
        location=(0.0, 0.0, 0.38),
        material=pal["stone_light"],
        bevel_width=0.018,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(bastion)

    # Prominent gold belt band around the upper tower waist
    gold_band = create_cylinder(
        "Blocker_GoldBand",
        vertices=8,
        radius=0.39,
        depth=0.085,
        location=(0.0, 0.0, 0.55),
        material=pal["gold"],
        bevel_width=0.008,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(gold_band)

    # 4 bronze shield plates bolted onto the cardinal flanks
    for idx in range(4):
        ang = idx * math.pi * 0.5
        sx = 0.355 * math.cos(ang)
        sy = 0.355 * math.sin(ang)
        shield = create_box(
            f"Blocker_Shield_{idx}",
            size=(0.06, 0.24, 0.30),
            location=(sx, sy, 0.34),
            material=pal["bronze"],
            bevel_width=0.012,
            rotation=(0.0, 0.0, ang),
        )
        objs.append(shield)

        boss = create_box(
            f"Blocker_ShieldBoss_{idx}",
            size=(0.03, 0.09, 0.09),
            location=(0.39 * math.cos(ang), 0.39 * math.sin(ang), 0.35),
            material=pal["gold"],
            bevel_width=0.006,
            rotation=(0.0, 0.0, ang),
        )
        objs.append(boss)

    # Overhanging parapet collar
    parapet = create_box(
        "Blocker_Parapet",
        size=(0.76, 0.76, 0.11),
        location=(0.0, 0.0, 0.675),
        material=pal["stone"],
        bevel_width=0.018,
    )
    objs.append(parapet)

    # 4 chunky corner crenellated battlements
    for cx in (-0.28, 0.28):
        for cy in (-0.28, 0.28):
            merlon = create_box(
                f"Blocker_Merlon_{'P' if cx > 0 else 'N'}_{'P' if cy > 0 else 'N'}",
                size=(0.21, 0.21, 0.16),
                location=(cx, cy, 0.80),
                material=pal["ivory"],
                bevel_width=0.015,
            )
            objs.append(merlon)

    return objs


# ---------------------------------------------------------------------------
# 5. Crossbow (crossbow.glb < 1,800 tris)
# ---------------------------------------------------------------------------
def build_crossbow() -> list[bpy.types.Object]:
    """Heavy medieval-arcane automated ballista pointing toward +Y with glowing bolt."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Octagonal stone turret pedestal grounded at z = 0
    pedestal = create_cylinder(
        "Crossbow_Pedestal",
        vertices=8,
        radius=0.40,
        depth=0.18,
        location=(0.0, 0.0, 0.09),
        material=pal["stone"],
        bevel_width=0.02,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(pedestal)

    turntable = create_cylinder(
        "Crossbow_Turntable",
        vertices=8,
        radius=0.29,
        depth=0.06,
        location=(0.0, 0.0, 0.205),
        material=pal["bronze"],
        bevel_width=0.01,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(turntable)

    # Rotating timber-and-bronze turret carriage yoke
    carriage_base = create_box(
        "Crossbow_CarriageBase",
        size=(0.30, 0.34, 0.12),
        location=(0.0, -0.02, 0.29),
        material=pal["timber"],
        bevel_width=0.014,
    )
    objs.append(carriage_base)

    for sx, tag in ((-0.15, "L"), (0.15, "R")):
        cheek = create_box(
            f"Crossbow_YokeCheek_{tag}",
            size=(0.06, 0.24, 0.20),
            location=(sx, -0.02, 0.40),
            material=pal["bronze"],
            bevel_width=0.01,
        )
        objs.append(cheek)

    # Tilted ballista stock & prod pitched slightly upward toward +Y
    pitch = math.radians(7.0)
    stock = create_box(
        "Crossbow_Stock",
        size=(0.13, 0.72, 0.09),
        location=(0.0, 0.06, 0.50),
        material=pal["timber"],
        bevel_width=0.012,
        rotation=(pitch, 0.0, 0.0),
    )
    objs.append(stock)

    # Rear bronze windlass drum (-Y)
    windlass = create_cylinder(
        "Crossbow_Windlass",
        vertices=10,
        radius=0.075,
        depth=0.22,
        location=(0.0, -0.27, 0.49),
        material=pal["dark_iron"],
        bevel_width=0.008,
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    objs.append(windlass)

    # Swept laminated bow arms curving left (-X) and right (+X) from front stirrup
    prod_mount = create_box(
        "Crossbow_ProdMount",
        size=(0.20, 0.12, 0.11),
        location=(0.0, 0.34, 0.53),
        material=pal["bronze"],
        bevel_width=0.012,
        rotation=(pitch, 0.0, 0.0),
    )
    objs.append(prod_mount)

    for sign, tag in ((-1.0, "L"), (1.0, "R")):
        arm_pts = [
            (Vector((sign * 0.06, 0.34, 0.53)), 0.036, 0.044),
            (Vector((sign * 0.24, 0.31, 0.53)), 0.030, 0.038),
            (Vector((sign * 0.38, 0.22, 0.52)), 0.024, 0.032),
            (Vector((sign * 0.44, 0.09, 0.51)), 0.018, 0.024),
        ]
        arm = create_swept_quad_strip(f"Crossbow_BowArm_{tag}", arm_pts, (0.0, 0.0, 0.0), pal["timber"])
        objs.append(arm)

        nock = create_icosphere(
            f"Crossbow_Nock_{tag}",
            subdivisions=1,
            radius=0.032,
            location=(sign * 0.44, 0.09, 0.51),
            material=pal["gold"],
        )
        objs.append(nock)

        # Bowstring drawn back to trigger catch behind bolt
        string_pts = [
            (Vector((sign * 0.44, 0.09, 0.51)), 0.008, 0.008),
            (Vector((0.0, -0.14, 0.52)), 0.008, 0.008),
        ]
        string_seg = create_swept_quad_strip(
            f"Crossbow_BowString_{tag}", string_pts, (0.0, 0.0, 0.0), pal["steel"]
        )
        objs.append(string_seg)

    # Glowing arcane bolt loaded in the rail pointing toward +Y
    bolt_shaft = create_cylinder(
        "Crossbow_BoltShaft",
        vertices=8,
        radius=0.022,
        depth=0.58,
        location=(0.0, 0.16, 0.56),
        material=pal["steel"],
        bevel_width=0.0,
        rotation=(math.radians(90.0) + pitch, 0.0, 0.0),
    )
    objs.append(bolt_shaft)

    bolt_head = create_cone(
        "Crossbow_BoltHead",
        vertices=4,
        radius1=0.055,
        radius2=0.004,
        depth=0.16,
        location=(0.0, 0.47, 0.60),
        material=pal["glow_cyan"],
        rotation=(math.radians(-90.0) + pitch, 0.0, 0.0),
    )
    objs.append(bolt_head)

    bolt_tail = create_box(
        "Crossbow_BoltFletch",
        size=(0.07, 0.10, 0.015),
        location=(0.0, -0.10, 0.53),
        material=pal["glow_cyan"],
        bevel_width=0.0,
        rotation=(pitch, 0.0, 0.0),
    )
    objs.append(bolt_tail)

    return objs


# ---------------------------------------------------------------------------
# 6. Whirlibase (whirlibase.glb < 1,500 tris)
# ---------------------------------------------------------------------------
def build_whirlibase() -> list[bpy.types.Object]:
    """Octagonal bronze-and-stone mechanical launch pad with landing rails, beacon struts, cyan ring."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Octagonal stone base grounded at z = 0
    base = create_cylinder(
        "Whirlibase_StoneBase",
        vertices=8,
        radius=0.47,
        depth=0.13,
        location=(0.0, 0.0, 0.065),
        material=pal["stone"],
        bevel_width=0.018,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(base)

    # Bronze mechanical launch deck plate
    deck = create_cylinder(
        "Whirlibase_BronzeDeck",
        vertices=8,
        radius=0.40,
        depth=0.06,
        location=(0.0, 0.0, 0.155),
        material=pal["bronze"],
        bevel_width=0.01,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(deck)

    # Recessed dark iron central gear plate
    grill = create_cylinder(
        "Whirlibase_CenterPlate",
        vertices=8,
        radius=0.22,
        depth=0.025,
        location=(0.0, 0.0, 0.185),
        material=pal["dark_iron"],
        bevel_width=0.0,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(grill)

    # Glowing cyan pad ring
    pad_ring = create_torus_ring(
        "Whirlibase_PadRing",
        major_radius=0.28,
        minor_radius=0.022,
        major_segments=16,
        minor_segments=6,
        location=(0.0, 0.0, 0.195),
        material=pal["glow_cyan"],
    )
    objs.append(pad_ring)

    # Twin parallel mechanical landing rails along Y
    for rx, tag in ((-0.19, "L"), (0.19, "R")):
        rail = create_box(
            f"Whirlibase_Rail_{tag}",
            size=(0.055, 0.56, 0.055),
            location=(rx, 0.0, 0.215),
            material=pal["dark_iron"],
            bevel_width=0.008,
        )
        objs.append(rail)

        for ry, end_tag in ((-0.26, "S"), (0.26, "N")):
            chock = create_box(
                f"Whirlibase_RailChock_{tag}_{end_tag}",
                size=(0.07, 0.07, 0.07),
                location=(rx, ry, 0.225),
                material=pal["gold"],
                bevel_width=0.008,
            )
            objs.append(chock)

    # 4 angled beacon struts around the octagonal corners
    for idx in range(4):
        ang = math.radians(45.0 + idx * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        strut_pts = [
            (Vector((0.35 * ca, 0.35 * sa, 0.16)), 0.032, 0.032),
            (Vector((0.43 * ca, 0.43 * sa, 0.36)), 0.022, 0.022),
        ]
        strut = create_swept_quad_strip(f"Whirlibase_Strut_{idx}", strut_pts, (0.0, 0.0, 0.0), pal["bronze"])
        objs.append(strut)

        beacon = create_octa_crystal(
            f"Whirlibase_Beacon_{idx}",
            radius=0.035,
            height=0.09,
            location=(0.44 * ca, 0.44 * sa, 0.40),
            material=pal["glow_cyan"],
            sides=4,
        )
        objs.append(beacon)

    return objs


# ---------------------------------------------------------------------------
# 7. Whirligig (whirligig.glb < 1,000 tris)
# ---------------------------------------------------------------------------
def build_whirligig() -> list[bpy.types.Object]:
    """Light hovering Sun aerial craft with open frame, top rotor blades, tail stabilizer, thruster orb."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Twin landing skids touching z = 0
    for sx, tag in ((-0.16, "L"), (0.16, "R")):
        skid = create_box(
            f"Whirligig_Skid_{tag}",
            size=(0.035, 0.44, 0.030),
            location=(sx, 0.02, 0.015),
            material=pal["bronze"],
            bevel_width=0.005,
        )
        objs.append(skid)

        for sy, leg_tag in ((-0.10, "Aft"), (0.12, "Fwd")):
            strut_pts = [
                (Vector((sx, sy, 0.025)), 0.014, 0.014),
                (Vector((sx * 0.55, sy, 0.16)), 0.014, 0.014),
            ]
            objs.append(
                create_swept_quad_strip(
                    f"Whirligig_Leg_{tag}_{leg_tag}", strut_pts, (0.0, 0.0, 0.0), pal["dark_iron"]
                )
            )

    # Open wooden/bronze fuselage frame pointing +Y
    keel = create_box(
        "Whirligig_Keel",
        size=(0.14, 0.46, 0.08),
        location=(0.0, 0.03, 0.19),
        material=pal["timber"],
        bevel_width=0.01,
    )
    objs.append(keel)

    prow = create_cone(
        "Whirligig_NoseProw",
        vertices=4,
        radius1=0.10,
        radius2=0.015,
        depth=0.20,
        location=(0.0, 0.34, 0.21),
        material=pal["gold"],
        rotation=(math.radians(-90.0), math.radians(45.0), 0.0),
    )
    objs.append(prow)

    # Open cockpit frame ribs
    for sx, tag in ((-0.10, "L"), (0.10, "R")):
        rib_pts = [
            (Vector((sx, 0.22, 0.21)), 0.015, 0.015),
            (Vector((sx * 1.15, 0.02, 0.31)), 0.016, 0.016),
            (Vector((sx * 0.65, -0.18, 0.24)), 0.015, 0.015),
        ]
        objs.append(create_swept_quad_strip(f"Whirligig_FrameRib_{tag}", rib_pts, (0.0, 0.0, 0.0), pal["bronze"]))

    # Glowing Sun thruster orb at rear hub
    thruster = create_icosphere(
        "Whirligig_ThrusterOrb",
        subdivisions=2,
        radius=0.075,
        location=(0.0, -0.18, 0.22),
        material=pal["glow_amber"],
    )
    objs.append(thruster)

    # Tail boom & stabilizer fins (-Y)
    tail_boom = create_cylinder(
        "Whirligig_TailBoom",
        vertices=6,
        radius=0.022,
        depth=0.30,
        location=(0.0, -0.32, 0.24),
        material=pal["timber"],
        bevel_width=0.0,
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    objs.append(tail_boom)

    v_fin = create_box(
        "Whirligig_TailFinV",
        size=(0.018, 0.14, 0.16),
        location=(0.0, -0.42, 0.31),
        material=pal["balloon_fabric"],
        bevel_width=0.0,
        rotation=(math.radians(-14.0), 0.0, 0.0),
    )
    objs.append(v_fin)

    h_fin = create_box(
        "Whirligig_TailFinH",
        size=(0.24, 0.10, 0.018),
        location=(0.0, -0.41, 0.24),
        material=pal["bronze"],
        bevel_width=0.0,
    )
    objs.append(h_fin)

    # Rotor mast and 4 spinning top rotor blades
    mast = create_cylinder(
        "Whirligig_RotorMast",
        vertices=8,
        radius=0.032,
        depth=0.22,
        location=(0.0, 0.02, 0.34),
        material=pal["bronze"],
        bevel_width=0.005,
    )
    objs.append(mast)

    spinner = create_cone(
        "Whirligig_RotorCap",
        vertices=8,
        radius1=0.065,
        radius2=0.015,
        depth=0.07,
        location=(0.0, 0.02, 0.48),
        material=pal["gold"],
    )
    objs.append(spinner)

    for idx in range(4):
        ang = math.radians(25.0 + idx * 90.0)
        blade = create_box(
            f"Whirligig_Blade_{idx}",
            size=(0.42, 0.055, 0.012),
            location=(0.24 * math.cos(ang), 0.02 + 0.24 * math.sin(ang), 0.455),
            material=pal["balloon_fabric"],
            bevel_width=0.0,
            rotation=(math.radians(8.0), 0.0, ang),
        )
        objs.append(blade)

    return objs


# ---------------------------------------------------------------------------
# 8. Sun Balloon (sun_balloon.glb < 1,500 tris)
# ---------------------------------------------------------------------------
def build_sun_balloon() -> list[bpy.types.Object]:
    """Stylized ribbed solar balloon canopy, suspension ropes, and wooden gondola (base at z = 0)."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Hanging wooden gondola grounded at z = 0
    gondola_hull = create_box(
        "Balloon_GondolaHull",
        size=(0.30, 0.40, 0.14),
        location=(0.0, 0.0, 0.07),
        material=pal["timber"],
        bevel_width=0.016,
    )
    objs.append(gondola_hull)

    gondola_rail = create_box(
        "Balloon_GondolaRail",
        size=(0.33, 0.43, 0.045),
        location=(0.0, 0.0, 0.155),
        material=pal["bronze"],
        bevel_width=0.008,
    )
    objs.append(gondola_rail)

    prow_fin = create_cone(
        "Balloon_GondolaProw",
        vertices=4,
        radius1=0.06,
        radius2=0.005,
        depth=0.14,
        location=(0.0, 0.24, 0.09),
        material=pal["gold"],
        rotation=(math.radians(-90.0), math.radians(45.0), 0.0),
    )
    objs.append(prow_fin)

    # Warm glowing Sun burner orb beneath the envelope throat
    burner = create_icosphere(
        "Balloon_BurnerOrb",
        subdivisions=2,
        radius=0.068,
        location=(0.0, 0.0, 0.36),
        material=pal["glow_amber"],
    )
    objs.append(burner)

    # 4 corner suspension ropes/struts from gondola rim up to envelope lower band
    for sx in (-0.14, 0.14):
        for sy in (-0.18, 0.18):
            tag = f"{'P' if sx > 0 else 'N'}_{'P' if sy > 0 else 'N'}"
            rope_pts = [
                (Vector((sx, sy, 0.17)), 0.011, 0.011),
                (Vector((sx * 1.45, sy * 1.15, 0.56)), 0.011, 0.011),
            ]
            objs.append(
                create_swept_quad_strip(f"Balloon_Rope_{tag}", rope_pts, (0.0, 0.0, 0.0), pal["bronze"])
            )

    # Stylized ribbed solar balloon canopy (Mat_BalloonFabric) via BMesh
    bm = bmesh.new()
    radial_segs = 16
    profile_rings = [
        (0.52, 0.15),
        (0.62, 0.28),
        (0.76, 0.38),
        (0.92, 0.43),
        (1.08, 0.40),
        (1.22, 0.31),
        (1.33, 0.17),
    ]
    rings: list[list[bmesh.types.BMVert]] = []
    for rz, rr in profile_rings:
        loop: list[bmesh.types.BMVert] = []
        for i in range(radial_segs):
            ang = 2.0 * math.pi * i / radial_segs
            # Alternating radial bulge creates crisp stylized balloon ribs
            rib_factor = 1.05 if (i % 2 == 0) else 0.94
            r = rr * rib_factor
            loop.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), rz)))
        rings.append(loop)

    for r_idx in range(len(rings) - 1):
        for i in range(radial_segs):
            ni = (i + 1) % radial_segs
            bm.faces.new(
                (rings[r_idx][i], rings[r_idx][ni], rings[r_idx + 1][ni], rings[r_idx + 1][i])
            )

    bot_pole = bm.verts.new((0.0, 0.0, 0.49))
    top_pole = bm.verts.new((0.0, 0.0, 1.38))
    for i in range(radial_segs):
        ni = (i + 1) % radial_segs
        bm.faces.new((rings[0][ni], rings[0][i], bot_pole))
        bm.faces.new((rings[-1][i], rings[-1][ni], top_pole))

    canopy = create_bmesh_object("Balloon_Canopy", bm, (0.0, 0.0, 0.0), pal["balloon_fabric"])
    objs.append(canopy)

    # Bronze structural bands around throat, equator, and upper crown
    throat_band = create_torus_ring(
        "Balloon_ThroatBand",
        major_radius=0.22,
        minor_radius=0.022,
        major_segments=12,
        minor_segments=5,
        location=(0.0, 0.0, 0.56),
        material=pal["bronze"],
    )
    objs.append(throat_band)

    equator_band = create_torus_ring(
        "Balloon_EquatorBand",
        major_radius=0.435,
        minor_radius=0.026,
        major_segments=16,
        minor_segments=5,
        location=(0.0, 0.0, 0.92),
        material=pal["bronze"],
    )
    objs.append(equator_band)

    # 4 curved bronze structural meridian straps over the solar canopy
    for idx in range(4):
        ang = math.radians(45.0 + idx * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        strap_pts = [
            (Vector((ca * r, sa * r, z)), 0.015, 0.012)
            for z, r in (
                (0.56, 0.21),
                (0.76, 0.395),
                (0.92, 0.445),
                (1.08, 0.415),
                (1.24, 0.305),
                (1.36, 0.12),
            )
        ]
        objs.append(
            create_swept_quad_strip(f"Balloon_MeridianStrap_{idx}", strap_pts, (0.0, 0.0, 0.0), pal["bronze"])
        )

    crown_cap = create_cone(
        "Balloon_CrownFinial",
        vertices=8,
        radius1=0.14,
        radius2=0.02,
        depth=0.14,
        location=(0.0, 0.0, 1.40),
        material=pal["gold"],
    )
    objs.append(crown_cap)

    return objs


# ---------------------------------------------------------------------------
# Export, Verification & Lineup Preview
# ---------------------------------------------------------------------------
def count_tris(objs: list[bpy.types.Object]) -> tuple[int, int]:
    """Return total vertex and triangle counts across mesh objects."""
    verts = 0
    tris = 0
    for obj in objs:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        verts += len(mesh.vertices)
        tris += len(mesh.loop_triangles)
    return verts, tris


def export_objects_glb(objs: list[bpy.types.Object], filename: str, tri_budget: int) -> tuple[int, int]:
    """Validate triangle budget and export selected mesh objects to GLB."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ensure_object_mode()
    verts, tris = count_tris(objs)
    print(f"[netstorm_universe] {filename}: verts={verts}, tris={tris} (budget < {tri_budget})")
    if tris >= tri_budget:
        raise RuntimeError(f"{filename} exceeded triangle budget: {tris} >= {tri_budget}")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)

    out_path = OUT_DIR / filename
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print(f"[netstorm_universe] exported {out_path}")
    return verts, tris


def shift_objects(objs: list[bpy.types.Object], dx: float, dy: float) -> None:
    """Translate a list of asset objects on the horizontal grid plane."""
    for obj in objs:
        obj.location.x += dx
        obj.location.y += dy


def render_lineup_preview(preview_path: Path) -> None:
    """Render a 1280x720 ortho isometric lineup of all 8 assets in two crisp rows."""
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.film_transparent = True
    scene.render.filepath = str(preview_path)

    cam_data = bpy.data.cameras.new(name="PreviewCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 8.4
    cam_obj = bpy.data.objects.new(name="PreviewCam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    cam_pos = Vector((6.8, -6.8, 6.0))
    cam_target = Vector((0.0, 0.0, 0.56))
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (cam_target - cam_pos).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    key_data = bpy.data.lights.new(name="KeyLight", type="SUN")
    key_data.energy = 3.2
    key_obj = bpy.data.objects.new(name="KeyLight", object_data=key_data)
    scene.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(45.0), math.radians(15.0), math.radians(30.0))

    fill_data = bpy.data.lights.new(name="FillLight", type="SUN")
    fill_data.energy = 0.9
    fill_obj = bpy.data.objects.new(name="FillLight", object_data=fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(60.0), 0.0, math.radians(-120.0))

    bpy.ops.render.render(write_still=True)
    print(f"[netstorm_universe] preview rendered to {preview_path}")


ASSET_SPECS = [
    ("altar.glb", 2500, build_altar),
    ("sun_workshop.glb", 2500, build_sun_workshop),
    ("golem.glb", 1200, build_golem),
    ("sun_blocker.glb", 1000, build_sun_blocker),
    ("crossbow.glb", 1800, build_crossbow),
    ("whirlibase.glb", 1500, build_whirlibase),
    ("whirligig.glb", 1000, build_whirligig),
    ("sun_balloon.glb", 1500, build_sun_balloon),
]


def main() -> None:
    """Build and export all 8 NetStorm universe GLB assets, then render the 2-row isometric lineup."""
    stats: list[tuple[str, int, int, int]] = []
    for filename, tri_budget, builder in ASSET_SPECS:
        clear_scene()
        objs = builder()
        verts, tris = export_objects_glb(objs, filename, tri_budget=tri_budget)
        stats.append((filename, verts, tris, tri_budget))

    # Arrange all 8 assets cleanly in two camera-aligned rows (zero isometric overlap)
    clear_scene()
    cam_right = Vector((math.cos(math.radians(45.0)), math.sin(math.radians(45.0)), 0.0))
    cam_up_xy = Vector((-math.sin(math.radians(45.0)), math.cos(math.radians(45.0)), 0.0))
    cols = (-2.55, -0.85, 0.85, 2.55)
    rows = (1.85, -1.70)

    for idx, (_filename, _budget, builder) in enumerate(ASSET_SPECS):
        row = idx // 4
        col = idx % 4
        pos = cam_right * cols[col] + cam_up_xy * rows[row]
        objs = builder()
        shift_objects(objs, pos.x, pos.y)

    render_lineup_preview(PREVIEW_PATH)

    print("\n=== NetStorm Universe Export Summary ===")
    for filename, verts, tris, budget in stats:
        print(f"  {filename:<18} verts={verts:<5} tris={tris:<5} (budget < {budget})")


if __name__ == "__main__":
    main()
