"""Generate high-detail procedural gothic-arcane turret GLB assets for NetStorm.

Outputs (relative to repository root):
  - godot/assets/models/turret_cannon.glb  (2,500-7,000 tris, <= 0.92m, h ~1.05m)
  - godot/assets/models/turret_disc.glb    (2,500-7,000 tris, <= 0.92m, h ~1.08m)
  - godot/assets/models/turret_sun.glb     (2,500-7,000 tris, <= 0.88m, h ~1.58m)
  - godot/assets/models/turret_rain.glb    (2,500-7,000 tris, <= 0.88m, h ~1.55m)
  - godot/assets/models/turret_wind.glb    (2,500-7,000 tris, <= 0.88m, h ~1.56m)
  - godot/assets/models/crossbow.glb       (2,500-7,000 tris, <= 0.92m, h ~1.02m)
  - godot/assets/models/whirlibase.glb     (2,500-7,000 tris, <= 0.94m, h ~0.55m)
  - godot/assets/models/sun_blocker.glb    (2,500-7,000 tris, <= 0.94m, h ~1.05m)
  - tools/blender/previews/high_detail_turrets.png (1600x900 4x2 studio lineup)

Coordinate convention:
  - 1.0m per grid tile.
  - Blender +Z up -> glTF/Godot +Y up (export_yup=True).
  - Origin at base center (0, 0, 0), min_z == 0.0.

Usage:
  blender --background --python tools/blender/generate_high_detail_turrets.py
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "godot" / "assets" / "models"
PREVIEW_PATH = REPO_ROOT / "tools" / "blender" / "previews" / "high_detail_turrets.png"

MIN_TRIS = 2500
MAX_TRIS = 7000


# ---------------------------------------------------------------------------
# Scene & Material Helpers (Blender 5.3.1 Compatible)
# ---------------------------------------------------------------------------
def clear_scene() -> None:
    """Reset Blender scene to an empty state."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_object_mode() -> None:
    """Ensure active object is in OBJECT mode."""
    active = bpy.context.view_layer.objects.active
    if active is not None and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float,
    metallic: float = 0.0,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Create or retrieve a Principled BSDF material guarded for Blender 5.x."""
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
    """Return exact Godot-bound NetStorm material palette."""
    return {
        "stone": make_material(
            "Mat_AltarRuneStone",
            (0.14, 0.15, 0.18, 1.0),
            roughness=0.65,
            metallic=0.06,
        ),
        "bronze": make_material(
            "Mat_GothicBronze",
            (0.62, 0.45, 0.21, 1.0),
            roughness=0.34,
            metallic=0.84,
        ),
        "steel": make_material(
            "Mat_StormSteel",
            (0.22, 0.25, 0.30, 1.0),
            roughness=0.36,
            metallic=0.80,
        ),
        "moss": make_material(
            "Mat_IslandMoss",
            (0.21, 0.34, 0.19, 1.0),
            roughness=0.86,
            metallic=0.0,
        ),
        "cyan": make_material(
            "Mat_Crystal_Cyan",
            (0.15, 0.88, 1.0, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(0.15, 0.88, 1.0, 1.0),
            emission_strength=4.5,
        ),
        "gold": make_material(
            "Mat_Crystal_Gold",
            (1.0, 0.72, 0.14, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(1.0, 0.72, 0.14, 1.0),
            emission_strength=4.5,
        ),
        "emerald": make_material(
            "Mat_Crystal_Emerald",
            (0.16, 0.92, 0.56, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(0.16, 0.92, 0.56, 1.0),
            emission_strength=4.5,
        ),
        "azure": make_material(
            "Mat_Crystal_Azure",
            (0.40, 0.80, 1.0, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(0.40, 0.80, 1.0, 1.0),
            emission_strength=4.5,
        ),
    }


def is_crystal_material(mat: bpy.types.Material | None) -> bool:
    """Return True if material represents a faceted emissive crystal."""
    return mat is not None and mat.name.startswith("Mat_Crystal_")


# ---------------------------------------------------------------------------
# Geometry Processing & Primitive Builders
# ---------------------------------------------------------------------------
def finalize_part(
    obj: bpy.types.Object,
    material: bpy.types.Material,
    bevel_width: float = 0.0,
    bevel_segments: int = 1,
    smooth_angle_deg: float = 40.0,
) -> bpy.types.Object:
    """Apply transforms, optional bevel, material, normals, and shading."""
    ensure_object_mode()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = bevel_segments
        bev.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=bev.name)

    if material.name not in [m.name for m in obj.data.materials]:
        obj.data.materials.append(material)

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    if is_crystal_material(material):
        bpy.ops.object.shade_flat()
    else:
        bpy.ops.object.shade_smooth_by_angle(
            angle=math.radians(smooth_angle_deg),
            keep_sharp_edges=True,
        )

    return obj


def make_bmesh_part(
    name: str,
    bm: bmesh.types.BMesh,
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel_width: float = 0.0,
    bevel_segments: int = 1,
    smooth_angle_deg: float = 40.0,
) -> bpy.types.Object:
    """Convert a BMesh into a finalized scene object."""
    ensure_object_mode()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    return finalize_part(
        obj,
        material=material,
        bevel_width=bevel_width,
        bevel_segments=bevel_segments,
        smooth_angle_deg=smooth_angle_deg,
    )


def make_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.012,
    bevel_segments: int = 1,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled box centered at location."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return finalize_part(
        obj,
        material=material,
        bevel_width=bevel_width,
        bevel_segments=bevel_segments,
    )


def make_cyl(
    name: str,
    vertices: int,
    radius: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.008,
    bevel_segments: int = 1,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled cylinder centered at location."""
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
    return finalize_part(
        obj,
        material=material,
        bevel_width=bevel_width,
        bevel_segments=bevel_segments,
    )


def make_cone(
    name: str,
    vertices: int,
    radius1: float,
    radius2: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.008,
    bevel_segments: int = 1,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled cone/frustum centered at location."""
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
    return finalize_part(
        obj,
        material=material,
        bevel_width=bevel_width,
        bevel_segments=bevel_segments,
    )


def make_torus(
    name: str,
    major_r: float,
    minor_r: float,
    major_segs: int,
    minor_segs: int,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a clean BMesh torus ring."""
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for i in range(major_segs):
        theta = (2.0 * math.pi * i) / major_segs
        ct, st = math.cos(theta), math.sin(theta)
        loop: list[bmesh.types.BMVert] = []
        for j in range(minor_segs):
            phi = (2.0 * math.pi * j) / minor_segs
            r = major_r + minor_r * math.cos(phi)
            loop.append(bm.verts.new((r * ct, r * st, minor_r * math.sin(phi))))
        rings.append(loop)

    for i in range(major_segs):
        ni = (i + 1) % major_segs
        for j in range(minor_segs):
            nj = (j + 1) % minor_segs
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    return make_bmesh_part(name, bm, material, location=location, rotation=rotation, smooth_angle_deg=70.0)


def make_lathe(
    name: str,
    profile_rz: list[tuple[float, float]],
    segments: int,
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_bottom: bool = True,
    cap_top: bool = True,
    smooth_angle_deg: float = 42.0,
) -> bpy.types.Object:
    """Revolve a list of (radius, z) profile points around local Z."""
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for r, z in profile_rz:
        loop: list[bmesh.types.BMVert] = []
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            loop.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(loop)

    for k in range(len(rings) - 1):
        r0 = rings[k]
        r1 = rings[k + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_bottom and profile_rz[0][0] > 1e-4:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and profile_rz[-1][0] > 1e-4:
        bm.faces.new(rings[-1])

    return make_bmesh_part(
        name,
        bm,
        material,
        location=location,
        rotation=rotation,
        smooth_angle_deg=smooth_angle_deg,
    )


def make_swept_beam(
    name: str,
    points: list[tuple[float, float, float]],
    widths: list[float],
    thicks: list[float],
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel_width: float = 0.004,
    chamfer_corners: bool = True,
) -> bpy.types.Object:
    """Sweep a chamfered or rectangular profile along a 3D polyline."""
    bm = bmesh.new()
    sections: list[list[bmesh.types.BMVert]] = []
    n = len(points)
    pts = [Vector(p) for p in points]

    for idx, p in enumerate(pts):
        if idx == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif idx == n - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[idx + 1] - pts[idx - 1]).normalized()

        up_ref = Vector((0.0, 0.0, 1.0))
        if abs(tangent.dot(up_ref)) > 0.94:
            up_ref = Vector((1.0, 0.0, 0.0))
        side = tangent.cross(up_ref).normalized()
        binorm = side.cross(tangent).normalized()

        hw = widths[idx] * 0.5
        ht = thicks[idx] * 0.5
        if chamfer_corners:
            cw = hw * 0.72
            ct = ht * 0.72
            offsets = [
                (-cw, -ht),
                (cw, -ht),
                (hw, -ct),
                (hw, ct),
                (cw, ht),
                (-cw, ht),
                (-hw, ct),
                (-hw, -ct),
            ]
        else:
            offsets = [(-hw, -ht), (hw, -ht), (hw, ht), (-hw, ht)]

        ring = [bm.verts.new(p + side * ox + binorm * oz) for ox, oz in offsets]
        sections.append(ring)

    m = len(sections[0])
    for idx in range(n - 1):
        s0, s1 = sections[idx], sections[idx + 1]
        for j in range(m):
            nj = (j + 1) % m
            bm.faces.new((s0[j], s0[nj], s1[nj], s1[j]))

    bm.faces.new(list(reversed(sections[0])))
    bm.faces.new(sections[-1])

    return make_bmesh_part(
        name,
        bm,
        material,
        location=location,
        rotation=rotation,
        bevel_width=bevel_width,
        smooth_angle_deg=35.0,
    )


def make_gear_wheel(
    name: str,
    outer_r: float,
    root_r: float,
    hub_r: float,
    thickness: float,
    teeth: int,
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a cogged brass/steel gear wheel with beveled teeth."""
    bm = bmesh.new()
    hz = thickness * 0.5
    steps = teeth * 4
    top_ring: list[bmesh.types.BMVert] = []
    bot_ring: list[bmesh.types.BMVert] = []
    top_hub: list[bmesh.types.BMVert] = []
    bot_hub: list[bmesh.types.BMVert] = []

    for i in range(steps):
        ang = (2.0 * math.pi * i) / steps
        phase = i % 4
        r = outer_r if phase in (1, 2) else root_r
        # Taper tooth tip slightly
        if phase == 1:
            ang -= 0.08 * (2.0 * math.pi / teeth)
        elif phase == 2:
            ang += 0.08 * (2.0 * math.pi / teeth)
        cx, cy = math.cos(ang), math.sin(ang)
        top_ring.append(bm.verts.new((r * cx, r * cy, hz)))
        bot_ring.append(bm.verts.new((r * cx, r * cy, -hz)))
        top_hub.append(bm.verts.new((hub_r * cx, hub_r * cy, hz * 0.65)))
        bot_hub.append(bm.verts.new((hub_r * cx, hub_r * cy, -hz * 0.65)))

    for i in range(steps):
        ni = (i + 1) % steps
        bm.faces.new((bot_ring[i], bot_ring[ni], top_ring[ni], top_ring[i]))
        bm.faces.new((top_hub[i], top_hub[ni], top_ring[ni], top_ring[i]))
        bm.faces.new((bot_ring[i], bot_ring[ni], bot_hub[ni], bot_hub[i]))
        bm.faces.new((bot_hub[i], top_hub[i], top_hub[ni], bot_hub[ni]))

    return make_bmesh_part(
        name,
        bm,
        material,
        location=location,
        rotation=rotation,
        bevel_width=0.0,
        smooth_angle_deg=35.0,
    )


def make_crystal_prism(
    name: str,
    radius: float,
    height: float,
    sides: int,
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    body_ratio: float = 0.52,
) -> bpy.types.Object:
    """Create a crisp flat-shaded faceted gem/quartz crystal."""
    bm = bmesh.new()
    half_h = height * 0.5
    body_h = half_h * body_ratio
    top_v = bm.verts.new((0.0, 0.0, half_h))
    bot_v = bm.verts.new((0.0, 0.0, -half_h))

    upper_ring: list[bmesh.types.BMVert] = []
    lower_ring: list[bmesh.types.BMVert] = []
    for i in range(sides):
        ang = (2.0 * math.pi * i) / sides
        r = radius * (0.94 if i % 2 else 1.04)
        upper_ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), body_h)))
        lower_ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), -body_h)))

    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((lower_ring[i], lower_ring[ni], upper_ring[ni], upper_ring[i]))
        bm.faces.new((upper_ring[i], upper_ring[ni], top_v))
        bm.faces.new((lower_ring[ni], lower_ring[i], bot_v))

    return make_bmesh_part(name, bm, material, location=location, rotation=rotation)


def make_crystal_orb_cut(
    name: str,
    radius: float,
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a flat-shaded multi-faceted gem-cut sphere/orb."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    return finalize_part(obj, material=material, bevel_width=0.0)


def make_rivet_ring(
    prefix: str,
    radius: float,
    z: float,
    count: int,
    rivet_r: float,
    material: bpy.types.Material,
    axis_rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> list[bpy.types.Object]:
    """Build a single joined BMesh containing a ring of low-poly faceted dome rivets."""
    bm = bmesh.new()
    rot_m = Euler(axis_rot, "XYZ").to_matrix().to_4x4()
    ctr = Vector(center)

    for i in range(count):
        ang = (2.0 * math.pi * i) / count
        local_pos = Vector((radius * math.cos(ang), radius * math.sin(ang), z))
        world_pos = ctr + (rot_m @ local_pos)
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=6,
            radius1=rivet_r,
            radius2=rivet_r * 0.45,
            depth=rivet_r * 1.15,
            matrix=Matrix.Translation(world_pos),
        )

    return [make_bmesh_part(f"{prefix}_Rivets", bm, material, smooth_angle_deg=45.0)]


def make_gothic_arch_trim(
    name: str,
    width: float,
    height: float,
    depth: float,
    material: bpy.types.Material,
    location: tuple[float, float, float],
    rotation_z: float,
) -> bpy.types.Object:
    """Create a pointed gothic arch hood-molding frame on a wall face."""
    hw = width * 0.5
    pts = [
        (-hw, 0.0, 0.0),
        (-hw, 0.0, height * 0.55),
        (-hw * 0.52, 0.0, height * 0.86),
        (0.0, 0.0, height),
        (hw * 0.52, 0.0, height * 0.86),
        (hw, 0.0, height * 0.55),
        (hw, 0.0, 0.0),
    ]
    return make_swept_beam(
        name,
        points=pts,
        widths=[depth] * len(pts),
        thicks=[depth * 0.85] * len(pts),
        material=material,
        location=location,
        rotation=(0.0, 0.0, rotation_z),
        bevel_width=0.0,
        chamfer_corners=False,
    )


def make_gothic_bastion_base(
    prefix: str,
    base_r: float,
    drum_r: float,
    height: float,
    pal: dict[str, bpy.types.Material],
    include_turntable: bool = True,
) -> list[bpy.types.Object]:
    """Build an octagonal gothic stone bastion with 8 corner pilasters, arches, and bronze collars."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Stepped plinth
    objs.append(
        make_cone(
            f"{prefix}_PlinthLower",
            vertices=8,
            radius1=base_r,
            radius2=base_r * 0.94,
            depth=0.09,
            location=(0.0, 0.0, 0.045),
            material=pal["stone"],
            bevel_width=0.012,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            f"{prefix}_PlinthStep",
            vertices=8,
            radius1=base_r * 0.89,
            radius2=drum_r * 1.04,
            depth=0.07,
            location=(0.0, 0.0, 0.12),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )

    drum_h = height - 0.18
    drum_z = 0.15 + drum_h * 0.5
    objs.append(
        make_cyl(
            f"{prefix}_Drum",
            vertices=8,
            radius=drum_r,
            depth=drum_h,
            location=(0.0, 0.0, drum_z),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )

    # 8 corner pilasters + bronze shoes/capitals + gothic arch moldings
    pilaster_r = drum_r * 0.98
    for i in range(8):
        ang = math.radians(22.5 + i * 45.0)
        px = pilaster_r * math.cos(ang)
        py = pilaster_r * math.sin(ang)
        objs.append(
            make_box(
                f"{prefix}_Pilaster_{i}",
                size=(0.068, 0.078, drum_h + 0.03),
                location=(px, py, drum_z),
                material=pal["stone"],
                bevel_width=0.009,
                rotation=(0.0, 0.0, ang),
            )
        )
        objs.append(
            make_box(
                f"{prefix}_PilShoe_{i}",
                size=(0.082, 0.090, 0.042),
                location=(px, py, 0.145),
                material=pal["bronze"],
                bevel_width=0.0,
                rotation=(0.0, 0.0, ang),
            )
        )
        objs.append(
            make_box(
                f"{prefix}_PilCap_{i}",
                size=(0.082, 0.090, 0.040),
                location=(px, py, height - 0.045),
                material=pal["bronze"],
                bevel_width=0.0,
                rotation=(0.0, 0.0, ang),
            )
        )

        # Arch trim centered on each flat octagonal wall face
        face_ang = math.radians(i * 45.0)
        fx = (drum_r * 0.925) * math.cos(face_ang)
        fy = (drum_r * 0.925) * math.sin(face_ang)
        objs.append(
            make_gothic_arch_trim(
                f"{prefix}_Arch_{i}",
                width=drum_r * 0.56,
                height=drum_h * 0.72,
                depth=0.024,
                material=pal["bronze"],
                location=(fx, fy, 0.17),
                rotation_z=face_ang + math.pi * 0.5,
            )
        )

    # Upper bronze filigree cornice ring
    objs.append(
        make_cyl(
            f"{prefix}_CorniceStone",
            vertices=8,
            radius=drum_r * 1.05,
            depth=0.055,
            location=(0.0, 0.0, height - 0.025),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_torus(
            f"{prefix}_BronzeBand",
            major_r=drum_r * 0.98,
            minor_r=0.018,
            major_segs=24,
            minor_segs=8,
            location=(0.0, 0.0, height - 0.01),
            material=pal["bronze"],
        )
    )

    if include_turntable:
        objs.append(
            make_gear_wheel(
                f"{prefix}_AzimuthGear",
                outer_r=drum_r * 0.88,
                root_r=drum_r * 0.79,
                hub_r=drum_r * 0.62,
                thickness=0.036,
                teeth=14,
                material=pal["bronze"],
                location=(0.0, 0.0, height + 0.02),
            )
        )
        objs.append(
            make_cyl(
                f"{prefix}_Turntable",
                vertices=24,
                radius=drum_r * 0.76,
                depth=0.055,
                location=(0.0, 0.0, height + 0.062),
                material=pal["steel"],
                bevel_width=0.008,
            )
        )
        objs.extend(
            make_rivet_ring(
                f"{prefix}_Deck",
                radius=drum_r * 0.71,
                z=height + 0.088,
                count=16,
                rivet_r=0.013,
                material=pal["steel"],
            )
        )

    return objs


# ---------------------------------------------------------------------------
# 1. turret_cannon.glb
# ---------------------------------------------------------------------------
def build_turret_cannon(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Octagonal gothic stone bastion with steel turntable, banded thunder barrel & 3 cyan coils."""
    objs = make_gothic_bastion_base(
        "Cannon",
        base_r=0.45,
        drum_r=0.38,
        height=0.54,
        pal=pal,
        include_turntable=True,
    )

    # Twin angled steel trunnion cheeks + bronze axle caps
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_box(
                f"Cannon_Cheek_{tag}",
                size=(0.065, 0.30, 0.25),
                location=(sx * 0.165, -0.02, 0.71),
                material=pal["steel"],
                bevel_width=0.01,
            )
        )
        objs.append(
            make_box(
                f"Cannon_CheekGusset_{tag}",
                size=(0.085, 0.14, 0.12),
                location=(sx * 0.165, -0.08, 0.65),
                material=pal["bronze"],
                bevel_width=0.007,
            )
        )
        objs.append(
            make_cyl(
                f"Cannon_TrunnionCap_{tag}",
                vertices=12,
                radius=0.055,
                depth=0.055,
                location=(sx * 0.205, 0.0, 0.77),
                material=pal["bronze"],
                bevel_width=0.008,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )

    # Heavy banded Thunder Cannon barrel assembly tilted 15 deg upward (+Y forward)
    tilt = math.radians(90.0 - 15.0)
    pivot = Vector((0.0, 0.02, 0.78))
    barrel_rot = (-tilt, 0.0, 0.0)

    # Profile from rear breech to muzzle crown along local Z (pointing along +Y when rotated -tilt around X)
    # Wait: rotate +Z around X by -(90-15) = -75 deg -> +Z goes to +Y*sin(75) + Z*cos(75) (forward and slightly up!)
    barrel_profile = [
        (0.085, -0.26),
        (0.122, -0.24),
        (0.132, -0.14),
        (0.126, 0.00),
        (0.112, 0.14),
        (0.098, 0.28),
        (0.092, 0.37),
        (0.116, 0.41),
        (0.122, 0.44),
        (0.068, 0.44),
        (0.065, 0.32),
    ]
    objs.append(
        make_lathe(
            "Cannon_Barrel",
            barrel_profile,
            segments=16,
            material=pal["steel"],
            location=tuple(pivot),
            rotation=barrel_rot,
            cap_bottom=True,
            cap_top=False,
        )
    )

    # Ornate bronze filigree bands & muzzle crown along the barrel
    band_specs = [
        (-0.18, 0.138, 0.022),
        (0.02, 0.128, 0.020),
        (0.22, 0.108, 0.018),
        (0.415, 0.126, 0.020),
    ]
    rot_m = Euler(barrel_rot, "XYZ").to_matrix()
    for idx, (z_off, maj_r, min_r) in enumerate(band_specs):
        bpos = pivot + rot_m @ Vector((0.0, 0.0, z_off))
        objs.append(
            make_torus(
                f"Cannon_BarrelBand_{idx}",
                major_r=maj_r,
                minor_r=min_r,
                major_segs=16,
                minor_segs=6,
                location=tuple(bpos),
                material=pal["bronze"],
                rotation=barrel_rot,
            )
        )
        if idx < 3:
            objs.extend(
                make_rivet_ring(
                    f"Cannon_Band_{idx}",
                    radius=maj_r + min_r * 0.65,
                    z=z_off,
                    count=6,
                    rivet_r=0.011,
                    material=pal["bronze"],
                    axis_rot=barrel_rot,
                    center=tuple(pivot),
                )
            )

    # Muzzle crown battlements (8 bronze teeth around muzzle lip)
    for i in range(8):
        ang = math.radians(i * 45.0)
        mpos = pivot + rot_m @ Vector((0.114 * math.cos(ang), 0.114 * math.sin(ang), 0.445))
        objs.append(
            make_box(
                f"Cannon_MuzzleTooth_{i}",
                size=(0.028, 0.026, 0.036),
                location=tuple(mpos),
                material=pal["bronze"],
                bevel_width=0.0,
                rotation=barrel_rot,
            )
        )

    # Rear breech cap & bronze locking wheel
    breech_pos = pivot + rot_m @ Vector((0.0, 0.0, -0.295))
    objs.append(
        make_cone(
            "Cannon_BreechCap",
            vertices=12,
            radius1=0.092,
            radius2=0.048,
            depth=0.075,
            location=tuple(breech_pos),
            material=pal["bronze"],
            bevel_width=0.006,
            rotation=(barrel_rot[0] + math.pi, 0.0, 0.0),
        )
    )
    wheel_pos = pivot + rot_m @ Vector((0.0, 0.0, -0.345))
    objs.append(
        make_torus(
            "Cannon_BreechWheel",
            major_r=0.068,
            minor_r=0.012,
            major_segs=14,
            minor_segs=6,
            location=tuple(wheel_pos),
            material=pal["bronze"],
            rotation=barrel_rot,
        )
    )

    # 3 glowing cyan storm-capacitor coils (1 dorsal, 2 upper angled flanks)
    # Note: barrel_rot = (-75 deg, 0, 0), so local -Y points upward (+Z/+Y).
    coil_mounts = [
        ("Top", Vector((0.0, -0.155, -0.04)), (0.0, 0.0, 0.0)),
        ("Left", Vector((-0.145, -0.085, -0.06)), (0.0, math.radians(-48.0), 0.0)),
        ("Right", Vector((0.145, -0.085, -0.06)), (0.0, math.radians(48.0), 0.0)),
    ]
    for tag, local_off, extra_rot in coil_mounts:
        c_pos = pivot + rot_m @ local_off
        c_rot = (Euler(barrel_rot, "XYZ").to_matrix() @ Euler(extra_rot, "XYZ").to_matrix()).to_euler()
        c_mat = c_rot.to_matrix()
        objs.append(
            make_crystal_prism(
                f"Cannon_CoilCrystal_{tag}",
                radius=0.042,
                height=0.20,
                sides=6,
                material=pal["cyan"],
                location=tuple(c_pos),
                rotation=tuple(c_rot),
            )
        )
        for j, cz in enumerate((-0.055, 0.0, 0.055)):
            ring_pos = c_pos + c_mat @ Vector((0.0, 0.0, cz))
            objs.append(
                make_torus(
                    f"Cannon_CoilRing_{tag}_{j}",
                    major_r=0.052,
                    minor_r=0.010,
                    major_segs=12,
                    minor_segs=6,
                    location=tuple(ring_pos),
                    material=pal["bronze"],
                    rotation=tuple(c_rot),
                )
            )

    return objs


# ---------------------------------------------------------------------------
# 2. turret_disc.glb
# ---------------------------------------------------------------------------
def build_turret_disc(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Stepped gothic pedestal, twin curved bronze torsion arms with toothed gears, steel rail, glowing gold chakram."""
    objs = make_gothic_bastion_base(
        "Disc",
        base_r=0.44,
        drum_r=0.35,
        height=0.40,
        pal=pal,
        include_turntable=True,
    )

    # 4 heavy stepped stone corner buttresses
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        objs.append(
            make_swept_beam(
                f"Disc_FootButtress_{i}",
                points=[
                    (0.42 * math.cos(ang), 0.42 * math.sin(ang), 0.03),
                    (0.39 * math.cos(ang), 0.39 * math.sin(ang), 0.16),
                    (0.32 * math.cos(ang), 0.32 * math.sin(ang), 0.32),
                ],
                widths=[0.11, 0.09, 0.075],
                thicks=[0.09, 0.075, 0.06],
                material=pal["stone"],
                bevel_width=0.007,
            )
        )

    # Twin curved hammered-bronze torsion launcher arms & toothed brass gear wheels
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        # Torsion drum housing
        objs.append(
            make_cyl(
                f"Disc_TorsionDrum_{tag}",
                vertices=16,
                radius=0.105,
                depth=0.10,
                location=(sx * 0.27, -0.02, 0.59),
                material=pal["bronze"],
                bevel_width=0.01,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )
        # Toothed brass gear wheel on outer side
        objs.append(
            make_gear_wheel(
                f"Disc_GearWheel_{tag}",
                outer_r=0.145,
                root_r=0.118,
                hub_r=0.048,
                thickness=0.032,
                teeth=14,
                material=pal["bronze"],
                location=(sx * 0.345, -0.02, 0.59),
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )
        # Steel axle cap & ratchet pawl
        objs.append(
            make_cyl(
                f"Disc_GearAxle_{tag}",
                vertices=10,
                radius=0.032,
                depth=0.055,
                location=(sx * 0.365, -0.02, 0.59),
                material=pal["steel"],
                bevel_width=0.005,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )
        # Swept S-curved bronze launcher arm
        arm_pts = [
            (sx * 0.23, -0.02, 0.48),
            (sx * 0.30, -0.06, 0.63),
            (sx * 0.32, 0.04, 0.80),
            (sx * 0.27, 0.17, 0.94),
            (sx * 0.20, 0.25, 1.01),
        ]
        objs.append(
            make_swept_beam(
                f"Disc_Arm_{tag}",
                points=arm_pts,
                widths=[0.075, 0.082, 0.072, 0.058, 0.042],
                thicks=[0.065, 0.072, 0.062, 0.048, 0.034],
                material=pal["bronze"],
                bevel_width=0.006,
            )
        )
        # Bronze filigree cheek arch linking torsion drum to rail
        objs.append(
            make_swept_beam(
                f"Disc_ArmBrace_{tag}",
                points=[
                    (sx * 0.16, -0.18, 0.50),
                    (sx * 0.22, -0.10, 0.64),
                    (sx * 0.16, 0.04, 0.72),
                ],
                widths=[0.045, 0.042, 0.038],
                thicks=[0.04, 0.036, 0.032],
                material=pal["steel"],
                bevel_width=0.004,
            )
        )

    # Inclined steel rail carriage (tilted 16 deg upward toward +Y)
    rail_tilt = math.radians(16.0)
    rail_rot = (rail_tilt, 0.0, 0.0)
    rail_pivot = Vector((0.0, 0.02, 0.68))
    rail_m = Euler(rail_rot, "XYZ").to_matrix()

    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        r_pos = rail_pivot + rail_m @ Vector((sx * 0.125, 0.02, 0.0))
        objs.append(
            make_box(
                f"Disc_Rail_{tag}",
                size=(0.036, 0.56, 0.048),
                location=tuple(r_pos),
                material=pal["steel"],
                bevel_width=0.005,
                rotation=rail_rot,
            )
        )
    for idx, ry in enumerate((-0.18, -0.04, 0.10, 0.24)):
        tie_pos = rail_pivot + rail_m @ Vector((0.0, ry, -0.015))
        objs.append(
            make_box(
                f"Disc_RailTie_{idx}",
                size=(0.28, 0.042, 0.032),
                location=tuple(tie_pos),
                material=pal["bronze"],
                bevel_width=0.004,
                rotation=rail_rot,
            )
        )
    # Rear striker piston block
    piston_pos = rail_pivot + rail_m @ Vector((0.0, -0.22, 0.04))
    objs.append(
        make_box(
            "Disc_StrikerBlock",
            size=(0.18, 0.11, 0.09),
            location=tuple(piston_pos),
            material=pal["steel"],
            bevel_width=0.008,
            rotation=rail_rot,
        )
    )

    # Glowing beveled golden solar chakram disc poised in the cradle
    disc_pos = rail_pivot + rail_m @ Vector((0.0, 0.05, 0.09))
    # Build custom faceted toothed chakram blade
    bm = bmesh.new()
    teeth = 12
    steps = teeth * 2
    outer_r = 0.235
    inner_r = 0.115
    hz = 0.018
    mid_ring_out: list[bmesh.types.BMVert] = []
    top_ring_out: list[bmesh.types.BMVert] = []
    bot_ring_out: list[bmesh.types.BMVert] = []
    top_ring_in: list[bmesh.types.BMVert] = []
    bot_ring_in: list[bmesh.types.BMVert] = []
    for i in range(steps):
        ang = (2.0 * math.pi * i) / steps
        ro = outer_r if i % 2 == 0 else outer_r * 0.84
        rb = ro * 0.82
        cx, cy = math.cos(ang), math.sin(ang)
        mid_ring_out.append(bm.verts.new((ro * cx, ro * cy, 0.0)))
        top_ring_out.append(bm.verts.new((rb * cx, rb * cy, hz)))
        bot_ring_out.append(bm.verts.new((rb * cx, rb * cy, -hz)))
        top_ring_in.append(bm.verts.new((inner_r * cx, inner_r * cy, hz * 0.85)))
        bot_ring_in.append(bm.verts.new((inner_r * cx, inner_r * cy, -hz * 0.85)))
    for i in range(steps):
        ni = (i + 1) % steps
        bm.faces.new((mid_ring_out[i], mid_ring_out[ni], top_ring_out[ni], top_ring_out[i]))
        bm.faces.new((bot_ring_out[i], bot_ring_out[ni], mid_ring_out[ni], mid_ring_out[i]))
        bm.faces.new((top_ring_out[i], top_ring_out[ni], top_ring_in[ni], top_ring_in[i]))
        bm.faces.new((bot_ring_in[i], bot_ring_in[ni], bot_ring_out[ni], bot_ring_out[i]))
        bm.faces.new((bot_ring_in[i], top_ring_in[i], top_ring_in[ni], bot_ring_in[ni]))
    objs.append(
        make_bmesh_part(
            "Disc_ChakramGold",
            bm,
            pal["gold"],
            location=tuple(disc_pos),
            rotation=rail_rot,
        )
    )
    objs.append(
        make_torus(
            "Disc_ChakramHub",
            major_r=0.095,
            minor_r=0.022,
            major_segs=18,
            minor_segs=8,
            location=tuple(disc_pos),
            material=pal["bronze"],
            rotation=rail_rot,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 3. turret_sun.glb
# ---------------------------------------------------------------------------
def build_turret_sun(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Tall tapered gothic stone obelisk spire, 4 flying buttresses, bronze filigree crown & golden lens."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Stepped gothic sanctuary base
    objs.append(
        make_cone(
            "Sun_Plinth",
            vertices=8,
            radius1=0.42,
            radius2=0.36,
            depth=0.14,
            location=(0.0, 0.0, 0.07),
            material=pal["stone"],
            bevel_width=0.012,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            "Sun_Pedestal",
            vertices=8,
            radius1=0.33,
            radius2=0.25,
            depth=0.16,
            location=(0.0, 0.0, 0.21),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )

    # Tall tapered gothic obelisk spire
    objs.append(
        make_cone(
            "Sun_ObeliskSpire",
            vertices=8,
            radius1=0.23,
            radius2=0.115,
            depth=0.80,
            location=(0.0, 0.0, 0.67),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )

    # Bronze girdle bands + gothic arch trims on lower obelisk
    for idx, (bz, br) in enumerate(((0.29, 0.245), (0.64, 0.19), (0.98, 0.14))):
        objs.append(
            make_torus(
                f"Sun_BronzeCollar_{idx}",
                major_r=br,
                minor_r=0.016,
                major_segs=24,
                minor_segs=8,
                location=(0.0, 0.0, bz),
                material=pal["bronze"],
            )
        )

    for i in range(4):
        ang = math.radians(i * 90.0)
        objs.append(
            make_gothic_arch_trim(
                f"Sun_BaseArch_{i}",
                width=0.17,
                height=0.28,
                depth=0.024,
                material=pal["bronze"],
                location=(0.205 * math.cos(ang), 0.205 * math.sin(ang), 0.28),
                rotation_z=ang + math.pi * 0.5,
            )
        )

    # 4 sculpted flying buttress fins sweeping from base corners to upper obelisk
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [
            (0.39 * ca, 0.39 * sa, 0.08),
            (0.37 * ca, 0.37 * sa, 0.30),
            (0.31 * ca, 0.31 * sa, 0.54),
            (0.22 * ca, 0.22 * sa, 0.76),
            (0.145 * ca, 0.145 * sa, 0.94),
        ]
        objs.append(
            make_swept_beam(
                f"Sun_Buttress_{i}",
                points=pts,
                widths=[0.085, 0.075, 0.065, 0.055, 0.045],
                thicks=[0.11, 0.095, 0.08, 0.065, 0.05],
                material=pal["stone"],
                bevel_width=0.008,
            )
        )
        # Bronze flying-arch rib underneath buttress + pinnacle finial
        sub_pts = [
            (0.33 * ca, 0.33 * sa, 0.26),
            (0.27 * ca, 0.27 * sa, 0.48),
            (0.18 * ca, 0.18 * sa, 0.70),
        ]
        objs.append(
            make_swept_beam(
                f"Sun_ButtressRib_{i}",
                points=sub_pts,
                widths=[0.032, 0.030, 0.026],
                thicks=[0.034, 0.030, 0.026],
                material=pal["bronze"],
                bevel_width=0.003,
            )
        )
        objs.append(
            make_cone(
                f"Sun_ButtressPinnacle_{i}",
                vertices=4,
                radius1=0.045,
                radius2=0.006,
                depth=0.14,
                location=(0.36 * ca, 0.36 * sa, 0.42),
                material=pal["bronze"],
                bevel_width=0.004,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Flared stone-and-bronze capital at z=1.06
    objs.append(
        make_cone(
            "Sun_Capital",
            vertices=8,
            radius1=0.125,
            radius2=0.195,
            depth=0.10,
            location=(0.0, 0.0, 1.09),
            material=pal["bronze"],
            bevel_width=0.008,
            rotation=oct_rot,
        )
    )

    # Ornate gilded bronze filigree crown cage (8 curved ribs + rings + apex finial)
    for i in range(8):
        ang = math.radians(i * 45.0)
        ca, sa = math.cos(ang), math.sin(ang)
        rib_pts = [
            (0.165 * ca, 0.165 * sa, 1.13),
            (0.258 * ca, 0.258 * sa, 1.24),
            (0.248 * ca, 0.248 * sa, 1.37),
            (0.140 * ca, 0.140 * sa, 1.48),
            (0.038 * ca, 0.038 * sa, 1.54),
        ]
        objs.append(
            make_swept_beam(
                f"Sun_CrownRib_{i}",
                points=rib_pts,
                widths=[0.026, 0.024, 0.020, 0.016, 0.013],
                thicks=[0.026, 0.024, 0.020, 0.016, 0.013],
                material=pal["bronze"],
                bevel_width=0.0,
            )
        )

    objs.append(
        make_torus(
            "Sun_CrownMidRing",
            major_r=0.252,
            minor_r=0.015,
            major_segs=24,
            minor_segs=6,
            location=(0.0, 0.0, 1.31),
            material=pal["bronze"],
        )
    )
    objs.append(
        make_torus(
            "Sun_CrownTopRing",
            major_r=0.118,
            minor_r=0.013,
            major_segs=20,
            minor_segs=6,
            location=(0.0, 0.0, 1.49),
            material=pal["bronze"],
        )
    )
    objs.append(
        make_cone(
            "Sun_ApexFinial",
            vertices=8,
            radius1=0.048,
            radius2=0.005,
            depth=0.10,
            location=(0.0, 0.0, 1.53),
            material=pal["bronze"],
            bevel_width=0.003,
        )
    )

    # Multi-faceted blazing golden-amber solar focus crystal lens cradled at apex
    objs.append(
        make_crystal_prism(
            "Sun_SolarCore",
            radius=0.098,
            height=0.23,
            sides=8,
            material=pal["gold"],
            location=(0.0, 0.0, 1.31),
            body_ratio=0.38,
        )
    )
    objs.append(
        make_crystal_prism(
            "Sun_SolarLensRing",
            radius=0.152,
            height=0.045,
            sides=10,
            material=pal["gold"],
            location=(0.0, 0.0, 1.31),
            rotation=(math.radians(22.0), math.radians(-18.0), 0.0),
            body_ratio=0.30,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 4. turret_rain.glb
# ---------------------------------------------------------------------------
def build_turret_rain(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Moss-accented gothic stone spire, 3 stacked bronze chalice rain basins, emerald rain orb."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Stepped gothic stone sanctuary base
    objs.append(
        make_cone(
            "Rain_Plinth",
            vertices=8,
            radius1=0.42,
            radius2=0.36,
            depth=0.13,
            location=(0.0, 0.0, 0.065),
            material=pal["stone"],
            bevel_width=0.012,
            rotation=oct_rot,
        )
    )
    # Mossy weathered stone stepped skirt blocks around plinth
    for i in range(8):
        ang = math.radians(i * 45.0)
        mr = 0.35 if i % 2 == 0 else 0.32
        mz = 0.145 if i % 2 == 0 else 0.195
        objs.append(
            make_box(
                f"Rain_MossSkirt_{i}",
                size=(0.14, 0.11, 0.065),
                location=(mr * math.cos(ang), mr * math.sin(ang), mz),
                material=pal["moss"],
                bevel_width=0.012,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Fluted gothic sanctuary column & 4 buttress piers
    objs.append(
        make_cone(
            "Rain_SanctuaryColumn",
            vertices=8,
            radius1=0.23,
            radius2=0.16,
            depth=0.58,
            location=(0.0, 0.0, 0.41),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Rain_ButtressPier_{i}",
                points=[
                    (0.37 * ca, 0.37 * sa, 0.12),
                    (0.31 * ca, 0.31 * sa, 0.34),
                    (0.21 * ca, 0.21 * sa, 0.58),
                ],
                widths=[0.095, 0.08, 0.065],
                thicks=[0.11, 0.085, 0.065],
                material=pal["stone"],
                bevel_width=0.008,
            )
        )
        objs.append(
            make_box(
                f"Rain_MossCap_{i}",
                size=(0.09, 0.10, 0.045),
                location=(0.31 * ca, 0.31 * sa, 0.38),
                material=pal["moss"],
                bevel_width=0.009,
                rotation=(0.0, 0.0, ang),
            )
        )

    # 3 stacked curved bronze chalice rain-catch basins with filigree drainage ribs
    chalice_specs = [
        # (base_z, stem_r, bowl_r, bowl_h)
        (0.60, 0.11, 0.35, 0.20),
        (0.84, 0.085, 0.28, 0.18),
        (1.06, 0.068, 0.21, 0.16),
    ]
    for idx, (bz, sr, br, bh) in enumerate(chalice_specs):
        profile = [
            (sr * 1.15, 0.0),
            (sr * 0.72, bh * 0.28),
            (br * 0.58, bh * 0.45),
            (br * 0.90, bh * 0.72),
            (br, bh * 0.92),
            (br * 1.04, bh),
            (br * 0.93, bh),
            (br * 0.80, bh * 0.72),
            (sr * 0.90, bh * 0.44),
        ]
        objs.append(
            make_lathe(
                f"Rain_Chalice_{idx}",
                profile,
                segments=16,
                material=pal["bronze"],
                location=(0.0, 0.0, bz),
            )
        )
        # Rolled rim ring
        objs.append(
            make_torus(
                f"Rain_ChaliceRim_{idx}",
                major_r=br * 1.0,
                minor_r=0.015,
                major_segs=16,
                minor_segs=6,
                location=(0.0, 0.0, bz + bh * 0.96),
                material=pal["bronze"],
            )
        )
        # 6 filigree drainage ribs & spouts around each basin
        for j in range(6):
            ang = math.radians(j * 60.0 + idx * 30.0)
            ca, sa = math.cos(ang), math.sin(ang)
            objs.append(
                make_swept_beam(
                    f"Rain_DrainRib_{idx}_{j}",
                    points=[
                        (sr * 0.95 * ca, sr * 0.95 * sa, bz + bh * 0.18),
                        (br * 0.78 * ca, br * 0.78 * sa, bz + bh * 0.56),
                        (br * 1.07 * ca, br * 1.07 * sa, bz + bh * 0.94),
                    ],
                    widths=[0.024, 0.022, 0.028],
                    thicks=[0.024, 0.022, 0.020],
                    material=pal["bronze"],
                    bevel_width=0.0,
                )
            )

    # 6 upper bronze collector prongs rising around the rain orb
    for i in range(6):
        ang = math.radians(i * 60.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Rain_OrbProng_{i}",
                points=[
                    (0.16 * ca, 0.16 * sa, 1.21),
                    (0.21 * ca, 0.21 * sa, 1.33),
                    (0.17 * ca, 0.17 * sa, 1.47),
                    (0.10 * ca, 0.10 * sa, 1.54),
                ],
                widths=[0.026, 0.022, 0.018, 0.012],
                thicks=[0.026, 0.022, 0.018, 0.012],
                material=pal["bronze"],
                bevel_width=0.0,
            )
        )

    # Hovering luminous emerald-teal rain orb + orbiting droplet shards
    objs.append(
        make_crystal_orb_cut(
            "Rain_EmeraldOrb",
            radius=0.104,
            material=pal["emerald"],
            location=(0.0, 0.0, 1.39),
        )
    )
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        objs.append(
            make_crystal_prism(
                f"Rain_OrbDroplet_{i}",
                radius=0.024,
                height=0.080,
                sides=5,
                material=pal["emerald"],
                location=(0.148 * math.cos(ang), 0.148 * math.sin(ang), 1.39 + (0.03 if i % 2 else -0.03)),
                rotation=(math.radians(15.0), 0.0, ang),
            )
        )

    return objs


# ---------------------------------------------------------------------------
# 5. turret_wind.glb
# ---------------------------------------------------------------------------
def build_turret_wind(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Slender gothic stone-and-bronze watchtower, geared brass mast, steel hub, 4 wind-catcher sails, azure core."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Stepped octagonal tower base
    objs.append(
        make_cone(
            "Wind_Plinth",
            vertices=8,
            radius1=0.41,
            radius2=0.34,
            depth=0.12,
            location=(0.0, 0.0, 0.06),
            material=pal["stone"],
            bevel_width=0.012,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            "Wind_TowerShaft",
            vertices=8,
            radius1=0.27,
            radius2=0.175,
            depth=0.68,
            location=(0.0, 0.0, 0.45),
            material=pal["stone"],
            bevel_width=0.01,
            rotation=oct_rot,
        )
    )

    # 4 corner stone buttress fins & lancet arches
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Wind_Buttress_{i}",
                points=[
                    (0.38 * ca, 0.38 * sa, 0.08),
                    (0.32 * ca, 0.32 * sa, 0.32),
                    (0.22 * ca, 0.22 * sa, 0.56),
                ],
                widths=[0.08, 0.068, 0.055],
                thicks=[0.09, 0.075, 0.06],
                material=pal["stone"],
                bevel_width=0.007,
            )
        )
        face_ang = math.radians(i * 90.0)
        objs.append(
            make_gothic_arch_trim(
                f"Wind_LancetArch_{i}",
                width=0.13,
                height=0.34,
                depth=0.022,
                material=pal["bronze"],
                location=(0.215 * math.cos(face_ang), 0.215 * math.sin(face_ang), 0.24),
                rotation_z=face_ang + math.pi * 0.5,
            )
        )

    # Stone cornice + open bronze lantern gallery housing the azure wind crystal core
    objs.append(
        make_cyl(
            "Wind_GalleryDeck",
            vertices=8,
            radius=0.23,
            depth=0.06,
            location=(0.0, 0.0, 0.80),
            material=pal["stone"],
            bevel_width=0.008,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_torus(
            "Wind_GalleryRing",
            major_r=0.22,
            minor_r=0.015,
            major_segs=20,
            minor_segs=8,
            location=(0.0, 0.0, 0.83),
            material=pal["bronze"],
        )
    )

    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        objs.append(
            make_cyl(
                f"Wind_LanternPillar_{i}",
                vertices=8,
                radius=0.024,
                depth=0.25,
                location=(0.175 * math.cos(ang), 0.175 * math.sin(ang), 0.94),
                material=pal["bronze"],
                bevel_width=0.004,
            )
        )

    # Glowing azure wind crystal core inside lantern gallery
    objs.append(
        make_crystal_prism(
            "Wind_AzureCore",
            radius=0.085,
            height=0.23,
            sides=6,
            material=pal["azure"],
            location=(0.0, 0.0, 0.94),
            body_ratio=0.55,
        )
    )

    # Upper bronze turret cap & geared brass mast
    objs.append(
        make_cone(
            "Wind_LanternCap",
            vertices=8,
            radius1=0.21,
            radius2=0.095,
            depth=0.10,
            location=(0.0, 0.0, 1.10),
            material=pal["bronze"],
            bevel_width=0.007,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cyl(
            "Wind_BrassMast",
            vertices=14,
            radius=0.042,
            depth=0.38,
            location=(0.0, 0.0, 1.31),
            material=pal["bronze"],
            bevel_width=0.005,
        )
    )
    objs.append(
        make_gear_wheel(
            "Wind_MastGearLower",
            outer_r=0.125,
            root_r=0.098,
            hub_r=0.048,
            thickness=0.030,
            teeth=14,
            material=pal["bronze"],
            location=(0.0, 0.0, 1.17),
        )
    )
    objs.append(
        make_gear_wheel(
            "Wind_MastGearUpper",
            outer_r=0.095,
            root_r=0.075,
            hub_r=0.042,
            thickness=0.025,
            teeth=12,
            material=pal["bronze"],
            location=(0.0, 0.0, 1.38),
        )
    )

    # Heavy riveted steel rotor hub
    objs.append(
        make_cyl(
            "Wind_SteelHub",
            vertices=16,
            radius=0.095,
            depth=0.11,
            location=(0.0, 0.0, 1.27),
            material=pal["steel"],
            bevel_width=0.01,
        )
    )
    objs.extend(
        make_rivet_ring(
            "Wind_Hub",
            radius=0.096,
            z=1.27,
            count=8,
            rivet_r=0.010,
            material=pal["bronze"],
        )
    )

    # 4 curved riveted wind-catcher anemometer vanes / sails
    for i in range(4):
        ang = math.radians(i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca  # tangential direction

        # Steel radial spar arm
        objs.append(
            make_swept_beam(
                f"Wind_Spar_{i}",
                points=[
                    (0.08 * ca, 0.08 * sa, 1.27),
                    (0.24 * ca, 0.24 * sa, 1.29),
                    (0.37 * ca, 0.37 * sa, 1.28),
                ],
                widths=[0.026, 0.022, 0.018],
                thicks=[0.028, 0.024, 0.018],
                material=pal["steel"],
                bevel_width=0.003,
            )
        )

        # Curved vertical anemometer sail cup (bronze sail + riveted steel frame rib)
        bm_sail = bmesh.new()
        u_steps = 5
        v_steps = 4
        grid: list[list[bmesh.types.BMVert]] = []
        grid_back: list[list[bmesh.types.BMVert]] = []
        sail_thick = 0.014
        for iu in range(u_steps):
            u = iu / (u_steps - 1)  # radial 0..1
            rad = 0.16 + u * 0.24
            curve_t = math.sin(u * math.pi) * 0.075
            row_f: list[bmesh.types.BMVert] = []
            row_b: list[bmesh.types.BMVert] = []
            for iv in range(v_steps):
                v = iv / (v_steps - 1)  # vertical -1..+1
                zv = 1.28 + (v - 0.5) * 0.24 * (0.75 + 0.25 * math.sin(u * math.pi))
                bow = math.sin(v * math.pi) * 0.032
                pos = Vector((
                    rad * ca + (curve_t + bow) * tx,
                    rad * sa + (curve_t + bow) * ty,
                    zv,
                ))
                norm = Vector((tx, ty, 0.0))
                row_f.append(bm_sail.verts.new(pos + norm * (sail_thick * 0.5)))
                row_b.append(bm_sail.verts.new(pos - norm * (sail_thick * 0.5)))
            grid.append(row_f)
            grid_back.append(row_b)

        for iu in range(u_steps - 1):
            for iv in range(v_steps - 1):
                bm_sail.faces.new((grid[iu][iv], grid[iu + 1][iv], grid[iu + 1][iv + 1], grid[iu][iv + 1]))
                bm_sail.faces.new((grid_back[iu][iv], grid_back[iu][iv + 1], grid_back[iu + 1][iv + 1], grid_back[iu + 1][iv]))
        for iu in range(u_steps - 1):
            bm_sail.faces.new((grid[iu][0], grid_back[iu][0], grid_back[iu + 1][0], grid[iu + 1][0]))
            bm_sail.faces.new((grid[iu][-1], grid[iu + 1][-1], grid_back[iu + 1][-1], grid_back[iu][-1]))
        for iv in range(v_steps - 1):
            bm_sail.faces.new((grid[0][iv], grid[0][iv + 1], grid_back[0][iv + 1], grid_back[0][iv]))
            bm_sail.faces.new((grid[-1][iv], grid_back[-1][iv], grid_back[-1][iv + 1], grid[-1][iv + 1]))

        objs.append(make_bmesh_part(f"Wind_Sail_{i}", bm_sail, pal["bronze"], bevel_width=0.002))

        # Rivet studs along sail spine
        for r_u in (0.20, 0.28, 0.36):
            objs.append(
                make_cyl(
                    f"Wind_SailRivet_{i}_{r_u:.2f}",
                    vertices=6,
                    radius=0.011,
                    depth=0.032,
                    location=(r_u * ca + 0.055 * tx, r_u * sa + 0.055 * ty, 1.28),
                    material=pal["steel"],
                    bevel_width=0.002,
                    rotation=(math.radians(90.0), 0.0, ang),
                )
            )

    # Mast apex finial + azure wind beacon tip
    objs.append(
        make_crystal_prism(
            "Wind_ApexCrystal",
            radius=0.048,
            height=0.14,
            sides=6,
            material=pal["azure"],
            location=(0.0, 0.0, 1.49),
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 6. crossbow.glb
# ---------------------------------------------------------------------------
def build_crossbow(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Octagonal stone turntable, repeating gothic steel & bronze ballista crossbow with dual torsion drums & azure bolt."""
    objs = make_gothic_bastion_base(
        "Crossbow",
        base_r=0.44,
        drum_r=0.35,
        height=0.42,
        pal=pal,
        include_turntable=True,
    )

    # Rotating steel saddle yoke
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_box(
                f"Crossbow_Yoke_{tag}",
                size=(0.055, 0.22, 0.24),
                location=(sx * 0.11, -0.04, 0.62),
                material=pal["steel"],
                bevel_width=0.008,
            )
        )
    objs.append(
        make_cyl(
            "Crossbow_ElevationAxle",
            vertices=12,
            radius=0.040,
            depth=0.30,
            location=(0.0, -0.04, 0.71),
            material=pal["bronze"],
            bevel_width=0.006,
            rotation=(0.0, math.radians(90.0), 0.0),
        )
    )

    # Ballista assembly tilted 22 deg upward (+Y forward)
    tilt = math.radians(22.0)
    b_rot = (tilt, 0.0, 0.0)
    b_pivot = Vector((0.0, 0.0, 0.74))
    b_m = Euler(b_rot, "XYZ").to_matrix()

    def to_b(x: float, y: float, z: float) -> tuple[float, float, float]:
        return tuple(b_pivot + b_m @ Vector((x, y, z)))

    # Slotted twin-rail stock & under-keel spine
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_box(
                f"Crossbow_Rail_{tag}",
                size=(0.042, 0.72, 0.055),
                location=to_b(sx * 0.042, 0.02, 0.02),
                material=pal["steel"],
                bevel_width=0.005,
                rotation=b_rot,
            )
        )
    objs.append(
        make_box(
            "Crossbow_UnderKeel",
            size=(0.082, 0.64, 0.068),
            location=to_b(0.0, -0.01, -0.032),
            material=pal["bronze"],
            bevel_width=0.007,
            rotation=b_rot,
        )
    )

    # Repeating bolt housing & rear windlass crank wheel
    objs.append(
        make_box(
            "Crossbow_RepeaterBox",
            size=(0.145, 0.24, 0.095),
            location=to_b(0.0, -0.18, 0.05),
            material=pal["steel"],
            bevel_width=0.007,
            rotation=b_rot,
        )
    )
    objs.append(
        make_torus(
            "Crossbow_WindlassWheel",
            major_r=0.082,
            minor_r=0.014,
            major_segs=16,
            minor_segs=6,
            location=to_b(0.115, -0.25, 0.02),
            material=pal["bronze"],
            rotation=(tilt, math.radians(90.0), 0.0),
        )
    )
    objs.append(
        make_gear_wheel(
            "Crossbow_RatchetGear",
            outer_r=0.075,
            root_r=0.058,
            hub_r=0.024,
            thickness=0.024,
            teeth=12,
            material=pal["bronze"],
            location=to_b(-0.105, -0.24, 0.02),
            rotation=(tilt, math.radians(90.0), 0.0),
        )
    )

    # Dual bronze torsion drums at front prod frame
    objs.append(
        make_box(
            "Crossbow_ProdFrame",
            size=(0.36, 0.12, 0.09),
            location=to_b(0.0, 0.26, 0.01),
            material=pal["steel"],
            bevel_width=0.008,
            rotation=b_rot,
        )
    )
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_cyl(
                f"Crossbow_TorsionDrum_{tag}",
                vertices=16,
                radius=0.068,
                depth=0.19,
                location=to_b(sx * 0.155, 0.27, 0.02),
                material=pal["bronze"],
                bevel_width=0.008,
                rotation=b_rot,
            )
        )
        objs.append(
            make_gear_wheel(
                f"Crossbow_TorsionCap_{tag}",
                outer_r=0.078,
                root_r=0.062,
                hub_r=0.026,
                thickness=0.024,
                teeth=10,
                material=pal["bronze"],
                location=to_b(sx * 0.155, 0.27, 0.125),
                rotation=b_rot,
            )
        )

        # Recurved laminated bow limbs extending outward within +-0.43m (<= 0.92m total width)
        limb_local = [
            (sx * 0.15, 0.27, 0.02),
            (sx * 0.27, 0.24, 0.03),
            (sx * 0.38, 0.15, 0.045),
            (sx * 0.43, 0.02, 0.06),
            (sx * 0.41, -0.06, 0.065),
        ]
        limb_world = [to_b(*p) for p in limb_local]
        objs.append(
            make_swept_beam(
                f"Crossbow_Limb_{tag}",
                points=limb_world,
                widths=[0.056, 0.048, 0.038, 0.028, 0.020],
                thicks=[0.050, 0.042, 0.034, 0.024, 0.018],
                material=pal["steel"],
                bevel_width=0.004,
            )
        )
        # Bronze limb tip nock & collar
        objs.append(
            make_cyl(
                f"Crossbow_LimbTip_{tag}",
                vertices=10,
                radius=0.022,
                depth=0.045,
                location=to_b(sx * 0.41, -0.06, 0.065),
                material=pal["bronze"],
                bevel_width=0.004,
                rotation=b_rot,
            )
        )

        # Taut bowstring cylinder from limb tip to rear trigger latch
        tip_v = Vector(to_b(sx * 0.41, -0.06, 0.065))
        latch_v = Vector(to_b(0.0, -0.18, 0.075))
        mid_v = (tip_v + latch_v) * 0.5
        vec = latch_v - tip_v
        str_rot = vec.to_track_quat("Z", "Y").to_euler()
        objs.append(
            make_cyl(
                f"Crossbow_Bowstring_{tag}",
                vertices=8,
                radius=0.007,
                depth=vec.length,
                location=tuple(mid_v),
                material=pal["bronze"],
                bevel_width=0.0,
                rotation=tuple(str_rot),
            )
        )

    # Front steel foot stirrup
    objs.append(
        make_swept_beam(
            "Crossbow_Stirrup",
            points=[
                to_b(-0.08, 0.34, 0.0),
                to_b(-0.07, 0.42, -0.03),
                to_b(0.07, 0.42, -0.03),
                to_b(0.08, 0.34, 0.0),
            ],
            widths=[0.022] * 4,
            thicks=[0.022] * 4,
            material=pal["steel"],
            bevel_width=0.003,
        )
    )

    # Glowing azure bolt loaded on the slotted rail
    objs.append(
        make_cyl(
            "Crossbow_BoltShaft",
            vertices=8,
            radius=0.015,
            depth=0.52,
            location=to_b(0.0, 0.08, 0.068),
            material=pal["azure"],
            bevel_width=0.0,
            rotation=(tilt + math.radians(90.0), 0.0, 0.0),
        )
    )
    objs.append(
        make_crystal_prism(
            "Crossbow_BoltHead",
            radius=0.042,
            height=0.14,
            sides=4,
            material=pal["azure"],
            location=to_b(0.0, 0.37, 0.068),
            rotation=(tilt - math.radians(90.0), 0.0, 0.0),
            body_ratio=0.20,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 7. whirlibase.glb
# ---------------------------------------------------------------------------
def build_whirlibase(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Circular tiered stone-and-bronze sky-hangar pad, recessed azure rune ring, 4 mooring clamps & corner beacons."""
    objs: list[bpy.types.Object] = []

    # Circular tiered gothic stone base
    objs.append(
        make_cone(
            "Whirlibase_Plinth",
            vertices=24,
            radius1=0.46,
            radius2=0.42,
            depth=0.09,
            location=(0.0, 0.0, 0.045),
            material=pal["stone"],
            bevel_width=0.01,
        )
    )
    objs.append(
        make_cone(
            "Whirlibase_DeckTier",
            vertices=24,
            radius1=0.39,
            radius2=0.36,
            depth=0.11,
            location=(0.0, 0.0, 0.14),
            material=pal["stone"],
            bevel_width=0.01,
        )
    )

    # 8 radial stone skirt buttresses
    for i in range(8):
        ang = math.radians(i * 45.0)
        objs.append(
            make_box(
                f"Whirlibase_Buttress_{i}",
                size=(0.085, 0.075, 0.14),
                location=(0.40 * math.cos(ang), 0.40 * math.sin(ang), 0.09),
                material=pal["stone"],
                bevel_width=0.008,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Concentric bronze landing rings & steel deck plate
    objs.append(
        make_cyl(
            "Whirlibase_SteelPlate",
            vertices=24,
            radius=0.31,
            depth=0.032,
            location=(0.0, 0.0, 0.205),
            material=pal["steel"],
            bevel_width=0.006,
        )
    )
    objs.append(
        make_torus(
            "Whirlibase_OuterRing",
            major_r=0.335,
            minor_r=0.020,
            major_segs=32,
            minor_segs=8,
            location=(0.0, 0.0, 0.212),
            material=pal["bronze"],
        )
    )
    objs.append(
        make_torus(
            "Whirlibase_InnerRing",
            major_r=0.165,
            minor_r=0.016,
            major_segs=24,
            minor_segs=8,
            location=(0.0, 0.0, 0.222),
            material=pal["bronze"],
        )
    )
    objs.extend(
        make_rivet_ring(
            "Whirlibase_Pad",
            radius=0.295,
            z=0.222,
            count=16,
            rivet_r=0.010,
            material=pal["bronze"],
        )
    )

    # Recessed glowing pale-azure wind rune ring (8 segmented arc crystals + central compass core)
    for i in range(8):
        ang = math.radians(i * 45.0)
        objs.append(
            make_box(
                f"Whirlibase_RuneSeg_{i}",
                size=(0.042, 0.135, 0.022),
                location=(0.242 * math.cos(ang), 0.242 * math.sin(ang), 0.222),
                material=pal["azure"],
                bevel_width=0.003,
                rotation=(0.0, 0.0, ang),
            )
        )
    objs.append(
        make_crystal_prism(
            "Whirlibase_CenterMedallion",
            radius=0.11,
            height=0.045,
            sides=8,
            material=pal["azure"],
            location=(0.0, 0.0, 0.225),
            body_ratio=0.40,
        )
    )

    # 4 articulated brass mooring clamps (at cardinal N/E/S/W)
    for i in range(4):
        ang = math.radians(i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_box(
                f"Whirlibase_ClampMount_{i}",
                size=(0.085, 0.11, 0.095),
                location=(0.35 * ca, 0.35 * sa, 0.225),
                material=pal["steel"],
                bevel_width=0.007,
                rotation=(0.0, 0.0, ang),
            )
        )
        objs.append(
            make_swept_beam(
                f"Whirlibase_ClampJaw_{i}",
                points=[
                    (0.37 * ca, 0.37 * sa, 0.24),
                    (0.36 * ca, 0.36 * sa, 0.34),
                    (0.28 * ca, 0.28 * sa, 0.37),
                    (0.23 * ca, 0.23 * sa, 0.32),
                ],
                widths=[0.055, 0.050, 0.042, 0.032],
                thicks=[0.048, 0.042, 0.034, 0.026],
                material=pal["bronze"],
                bevel_width=0.004,
            )
        )

    # 4 slender corner wind-vane beacon masts (at diagonals, footprint <= 0.94m, h ~0.55m)
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        mx, my = 0.39 * ca, 0.39 * sa
        objs.append(
            make_cyl(
                f"Whirlibase_MastBase_{i}",
                vertices=8,
                radius=0.045,
                depth=0.14,
                location=(mx, my, 0.16),
                material=pal["bronze"],
                bevel_width=0.006,
            )
        )
        objs.append(
            make_cyl(
                f"Whirlibase_MastPole_{i}",
                vertices=10,
                radius=0.020,
                depth=0.28,
                location=(mx, my, 0.34),
                material=pal["steel"],
                bevel_width=0.003,
            )
        )
        # Small bronze wind-vane fin
        objs.append(
            make_box(
                f"Whirlibase_VaneFin_{i}",
                size=(0.068, 0.008, 0.045),
                location=(mx + 0.025 * ca, my + 0.025 * sa, 0.42),
                material=pal["bronze"],
                bevel_width=0.002,
                rotation=(0.0, 0.0, ang),
            )
        )
        # Glowing azure beacon tip reaching ~0.55m
        objs.append(
            make_crystal_prism(
                f"Whirlibase_Beacon_{i}",
                radius=0.034,
                height=0.095,
                sides=6,
                material=pal["azure"],
                location=(mx, my, 0.502),
            )
        )

    return objs


# ---------------------------------------------------------------------------
# 8. sun_blocker.glb
# ---------------------------------------------------------------------------
def build_sun_blocker(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Curved thick gothic stone shield wall, gilded bronze sun-burst ribs, steel parapet spikes & amber ward crystal."""
    objs: list[bpy.types.Object] = []

    # Curved thick gothic stone bastion shield wall facing +Y
    bm_wall = bmesh.new()
    arc_segs = 12
    z_levels = [
        # (z, y_front, y_back)
        (0.00, 0.25, -0.16),
        (0.14, 0.24, -0.15),
        (0.48, 0.20, -0.12),
        (0.84, 0.16, -0.09),
        (0.92, 0.17, -0.10),
    ]
    half_angle = math.radians(48.0)
    arc_radius = 0.49  # keeps outer curved wall <= 0.88m wide (<= 0.94m)
    arc_cy = -0.27     # centers the curved wall near Y=0

    front_grid: list[list[bmesh.types.BMVert]] = []
    back_grid: list[list[bmesh.types.BMVert]] = []
    for iz, (zv, yf, yb) in enumerate(z_levels):
        f_row: list[bmesh.types.BMVert] = []
        b_row: list[bmesh.types.BMVert] = []
        for ia in range(arc_segs + 1):
            t = ia / arc_segs
            ang = math.pi * 0.5 - half_angle + t * (2.0 * half_angle)
            cx, sy = math.cos(ang), math.sin(ang)
            r_f = arc_radius + (yf - 0.18)
            r_b = arc_radius + (yb - 0.18)
            # Subtle crown arch in top parapet
            arch_z = zv + (0.045 * math.sin(t * math.pi) if iz >= 3 else 0.0)
            f_row.append(bm_wall.verts.new((r_f * cx, arc_cy + r_f * sy, arch_z)))
            b_row.append(bm_wall.verts.new((r_b * cx, arc_cy + r_b * sy, arch_z)))
        front_grid.append(f_row)
        back_grid.append(b_row)

    nz = len(z_levels)
    for iz in range(nz - 1):
        for ia in range(arc_segs):
            bm_wall.faces.new((front_grid[iz][ia], front_grid[iz][ia + 1], front_grid[iz + 1][ia + 1], front_grid[iz + 1][ia]))
            bm_wall.faces.new((back_grid[iz][ia], back_grid[iz + 1][ia], back_grid[iz + 1][ia + 1], back_grid[iz][ia + 1]))
    for ia in range(arc_segs):
        bm_wall.faces.new((front_grid[-1][ia], front_grid[-1][ia + 1], back_grid[-1][ia + 1], back_grid[-1][ia]))
        bm_wall.faces.new((back_grid[0][ia], back_grid[0][ia + 1], front_grid[0][ia + 1], front_grid[0][ia]))
    for iz in range(nz - 1):
        bm_wall.faces.new((back_grid[iz][0], front_grid[iz][0], front_grid[iz + 1][0], back_grid[iz + 1][0]))
        bm_wall.faces.new((front_grid[iz][-1], back_grid[iz][-1], back_grid[iz + 1][-1], front_grid[iz + 1][-1]))

    objs.append(make_bmesh_part("Blocker_ShieldWall", bm_wall, pal["stone"], bevel_width=0.008, smooth_angle_deg=26.0))

    # Heavy stepped buttress feet bracing front corners and rear spine
    buttress_specs = [
        ("FrontL", -0.34, 0.25, -0.30, 0.14, math.radians(-28.0)),
        ("FrontR", 0.34, 0.25, 0.30, 0.14, math.radians(28.0)),
        ("RearL", -0.22, -0.27, -0.18, -0.06, math.radians(15.0)),
        ("RearR", 0.22, -0.27, 0.18, -0.06, math.radians(-15.0)),
        ("RearMid", 0.0, -0.32, 0.0, -0.06, 0.0),
    ]
    for tag, x0, y0, x1, y1, _rot in buttress_specs:
        objs.append(
            make_swept_beam(
                f"Blocker_Buttress_{tag}",
                points=[
                    (x0, y0, 0.04),
                    ((x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.28),
                    (x1, y1, 0.58),
                ],
                widths=[0.11, 0.09, 0.07],
                thicks=[0.12, 0.095, 0.07],
                material=pal["stone"],
                bevel_width=0.008,
            )
        )
        objs.append(
            make_box(
                f"Blocker_FootClamp_{tag}",
                size=(0.13, 0.12, 0.055),
                location=(x0, y0, 0.032),
                material=pal["bronze"],
                bevel_width=0.006,
            )
        )

    # Gilded bronze sun-burst rib reliefs radiating on front face from central crystal hub
    hub = Vector((0.0, 0.245, 0.48))
    ray_angles = (-65.0, -40.0, -18.0, 0.0, 18.0, 40.0, 65.0, -115.0, -145.0, 145.0, 115.0)
    for idx, deg in enumerate(ray_angles):
        rad = math.radians(deg)
        ray_len = 0.34 if abs(deg) <= 65.0 else 0.26
        tx = math.sin(rad) * ray_len
        tz = math.cos(rad) * ray_len
        # Curve slightly back along wall curvature
        ty = -0.065 * (tx * tx / 0.12)
        objs.append(
            make_swept_beam(
                f"Blocker_SunRay_{idx}",
                points=[
                    (hub.x + tx * 0.22, hub.y + ty * 0.2, hub.z + tz * 0.22),
                    (hub.x + tx * 0.65, hub.y + ty * 0.65 - 0.015, hub.z + tz * 0.65),
                    (hub.x + tx, hub.y + ty - 0.035, hub.z + tz),
                ],
                widths=[0.032, 0.024, 0.014],
                thicks=[0.028, 0.022, 0.014],
                material=pal["bronze"],
                bevel_width=0.003,
            )
        )

    # Ornate bronze frame collar & upper parapet molding
    objs.append(
        make_torus(
            "Blocker_WardCollar",
            major_r=0.125,
            minor_r=0.022,
            major_segs=16,
            minor_segs=8,
            location=(0.0, 0.235, 0.48),
            material=pal["bronze"],
            rotation=(math.radians(82.0), 0.0, 0.0),
        )
    )
    objs.append(
        make_swept_beam(
            "Blocker_ParapetTrim",
            points=[
                (-0.36, 0.06, 0.91),
                (-0.20, 0.19, 0.945),
                (0.0, 0.23, 0.96),
                (0.20, 0.19, 0.945),
                (0.36, 0.06, 0.91),
            ],
            widths=[0.042] * 5,
            thicks=[0.036] * 5,
            material=pal["bronze"],
            bevel_width=0.0,
        )
    )

    # Forged steel parapet spikes crowning the wall (height ~1.05m)
    for i in range(7):
        t = i / 6.0
        ang = math.pi * 0.5 - math.radians(44.0) + t * math.radians(88.0)
        sx = 0.47 * math.cos(ang)
        sy = arc_cy + 0.47 * math.sin(ang)
        sz = 0.92 + 0.042 * math.sin(t * math.pi)
        spike_h = 0.11 if i in (2, 3, 4) else 0.085
        objs.append(
            make_cone(
                f"Blocker_ParapetSpike_{i}",
                vertices=4,
                radius1=0.028,
                radius2=0.004,
                depth=spike_h,
                location=(sx, sy, sz + spike_h * 0.42),
                material=pal["steel"],
                bevel_width=0.003,
                rotation=(0.0, 0.0, math.radians(45.0)),
            )
        )

    # Central recessed glowing amber ward crystal
    objs.append(
        make_crystal_prism(
            "Blocker_WardCrystal",
            radius=0.095,
            height=0.20,
            sides=6,
            material=pal["gold"],
            location=(0.0, 0.255, 0.48),
            rotation=(math.radians(82.0), 0.0, 0.0),
            body_ratio=0.35,
        )
    )

    # Rear bronze horizontal brace band for 360-degree silhouette richness
    objs.append(
        make_swept_beam(
            "Blocker_RearBrace",
            points=[
                (-0.30, -0.05, 0.56),
                (-0.15, -0.02, 0.56),
                (0.0, -0.01, 0.56),
                (0.15, -0.02, 0.56),
                (0.30, -0.05, 0.56),
            ],
            widths=[0.042] * 5,
            thicks=[0.034] * 5,
            material=pal["bronze"],
            bevel_width=0.0,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# Join, Normalize, UV Project & Export
# ---------------------------------------------------------------------------
def join_and_normalize(
    asset_name: str,
    objs: list[bpy.types.Object],
    max_footprint: float,
) -> bpy.types.Object:
    """Join asset parts into one mesh, ensure min_z == 0, smart UV, and verify bounds."""
    ensure_object_mode()
    mesh_objs = [o for o in objs if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"{asset_name}: no mesh objects generated")

    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()

    joined = bpy.context.view_layer.objects.active
    joined.name = asset_name
    joined.data.name = f"{asset_name}Mesh"

    # Compute world-space bounds and shift Z so min_z == 0.0
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = joined.evaluated_get(depsgraph)
    mesh = eval_obj.data
    xs = [(joined.matrix_world @ v.co).x for v in mesh.vertices]
    ys = [(joined.matrix_world @ v.co).y for v in mesh.vertices]
    zs = [(joined.matrix_world @ v.co).z for v in mesh.vertices]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    joined.location.z -= min_z
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Smart UV projection & consistent outward normals
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Verify bounds & polycount
    size_x = max_x - min_x
    size_y = max_y - min_y
    size_z = max_z - min_z
    joined.data.calc_loop_triangles()
    verts = len(joined.data.vertices)
    tris = len(joined.data.loop_triangles)

    if size_x > max_footprint + 1e-4 or size_y > max_footprint + 1e-4:
        raise RuntimeError(
            f"{asset_name} exceeded footprint {max_footprint:.2f}m: ({size_x:.3f}x{size_y:.3f}m)"
        )
    if tris < MIN_TRIS or tris > MAX_TRIS:
        raise RuntimeError(
            f"{asset_name} tris={tris} outside [{MIN_TRIS}, {MAX_TRIS}]"
        )

    return joined


def export_glb(obj: bpy.types.Object, out_path: Path) -> dict[str, object]:
    """Export single normalized mesh object to .glb and return metrics."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ensure_object_mode()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)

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

    verts = len(obj.data.vertices)
    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    kb = out_path.stat().st_size / 1024.0
    info = {
        "filename": out_path.name,
        "path": str(out_path),
        "verts": verts,
        "tris": tris,
        "kb": kb,
        "sx": max(xs) - min(xs),
        "sy": max(ys) - min(ys),
        "sz": max(zs) - min(zs),
        "min_z": min(zs),
    }
    print(
        f"[high_detail_turrets] {out_path.name}: verts={verts} tris={tris} "
        f"size=({info['sx']:.3f}x{info['sy']:.3f}x{info['sz']:.3f}m) "
        f"min_z={info['min_z']:.4f} file={kb:.1f} KiB"
    )
    return info


# ---------------------------------------------------------------------------
# 4x2 Studio Lineup Preview (Cycles GPU OPTIX / EEVEE Next fallback)
# ---------------------------------------------------------------------------
def configure_render_engine(scene: bpy.types.Scene) -> None:
    """Configure Cycles GPU (OPTIX) if available, else EEVEE Next."""
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "GPU"
        scene.cycles.samples = 64
        scene.cycles.use_denoising = True
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        gpu_enabled = False
        for dev in prefs.devices:
            if dev.type in ("OPTIX", "CUDA"):
                dev.use = True
                gpu_enabled = True
            else:
                dev.use = False
        if not gpu_enabled:
            scene.cycles.device = "CPU"
        for denoiser in ("OPTIX", "OPENIMAGEDENOISE"):
            try:
                scene.cycles.denoiser = denoiser
                break
            except Exception:
                continue
        print(f"[high_detail_turrets] Render engine: CYCLES ({scene.cycles.device})")
    except Exception as exc:
        engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
        scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
        print(f"[high_detail_turrets] Render engine fallback: {scene.render.engine} ({exc})")


def render_studio_lineup(exported: list[dict[str, object]], preview_path: Path) -> None:
    """Render a 1600x900 4x2 3/4 isometric studio lineup with neutral light-grey backdrop."""
    clear_scene()
    scene = bpy.context.scene
    configure_render_engine(scene)
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.65

    # Neutral light-grey studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.68, 0.70, 0.73, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    # Matte light-grey studio ground plane + dark plinth discs
    floor_mat = make_material("StudioFloorMat", (0.72, 0.74, 0.77, 1.0), roughness=0.90)
    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, -0.04))
    floor = bpy.context.active_object
    floor.data.materials.append(floor_mat)

    plinth_mat = make_material("StudioPlinthMat", (0.34, 0.36, 0.40, 1.0), roughness=0.72)

    # Front-3/4 isometric camera from (+X, +Y, +Z) so forward (+Y) turrets face viewer
    cam_pos_dir = Vector((0.62, 0.78, 0.72)).normalized()
    horiz_dir = Vector((cam_pos_dir.x, cam_pos_dir.y, 0.0)).normalized()
    cam_right = Vector((-horiz_dir.y, horiz_dir.x, 0.0))
    cam_up_xy = horiz_dir
    cols = (-2.28, -0.76, 0.76, 2.28)
    rows = (1.35, -1.25)

    for idx, entry in enumerate(exported):
        col = idx % 4
        row = idx // 4
        pos = cam_right * cols[col] + cam_up_xy * rows[row]

        bpy.ops.mesh.primitive_cylinder_add(
            vertices=32,
            radius=0.53,
            depth=0.04,
            location=(pos.x, pos.y, -0.02),
        )
        plinth = bpy.context.active_object
        plinth.data.materials.append(plinth_mat)

        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(entry["path"]))
        imported = [o for o in bpy.context.scene.objects if o not in before]
        for o in imported:
            if o.parent is None:
                o.location += Vector((pos.x, pos.y, 0.0))

    # Three-point studio lighting balanced for dark obsidian stone + bright crystals
    key_d = bpy.data.lights.new("KeySun", type="SUN")
    key_d.energy = 2.6
    key_d.color = (1.0, 0.96, 0.90)
    key_d.angle = math.radians(5.0)
    key = bpy.data.objects.new("KeySun", key_d)
    scene.collection.objects.link(key)
    key.rotation_euler = (math.radians(-42.0), math.radians(18.0), math.radians(140.0))

    fill_d = bpy.data.lights.new("FillArea", type="AREA")
    fill_d.energy = 180.0
    fill_d.size = 6.5
    fill_d.color = (0.82, 0.90, 1.0)
    fill = bpy.data.objects.new("FillArea", fill_d)
    scene.collection.objects.link(fill)
    fill.location = (-3.5, 4.5, 4.2)
    fill.rotation_euler = (Vector((0.0, 0.0, 0.5)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    rim_d = bpy.data.lights.new("RimArea", type="AREA")
    rim_d.energy = 280.0
    rim_d.size = 6.0
    rim_d.color = (1.0, 0.95, 0.88)
    rim = bpy.data.objects.new("RimArea", rim_d)
    scene.collection.objects.link(rim)
    rim.location = (-2.0, -5.8, 4.4)
    rim.rotation_euler = (Vector((0.0, 0.0, 0.6)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    # 3/4 isometric orthographic camera aligned to grid axes
    cam_d = bpy.data.cameras.new("LineupCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 6.45
    cam = bpy.data.objects.new("LineupCam", cam_d)
    scene.collection.objects.link(cam)
    cam_target = Vector((0.0, 0.0, 0.58))
    cam.location = cam_target + cam_pos_dir * 10.0
    cam.rotation_euler = (cam_target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    preview_path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(preview_path)
    bpy.ops.render.render(write_still=True)
    print(f"[high_detail_turrets] Preview rendered to {preview_path}")


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
ASSET_SPECS: list[tuple[str, float, Callable[[dict[str, bpy.types.Material]], list[bpy.types.Object]]]] = [
    ("turret_cannon.glb", 0.92, build_turret_cannon),
    ("turret_disc.glb", 0.92, build_turret_disc),
    ("turret_sun.glb", 0.88, build_turret_sun),
    ("turret_rain.glb", 0.88, build_turret_rain),
    ("turret_wind.glb", 0.88, build_turret_wind),
    ("crossbow.glb", 0.92, build_crossbow),
    ("whirlibase.glb", 0.94, build_whirlibase),
    ("sun_blocker.glb", 0.94, build_sun_blocker),
]


def main() -> None:
    """Build, validate, and export all 8 turret GLBs, then render the 4x2 lineup."""
    exported: list[dict[str, object]] = []
    for filename, max_fp, builder in ASSET_SPECS:
        clear_scene()
        pal = get_palette()
        parts = builder(pal)
        asset_name = Path(filename).stem
        joined = join_and_normalize(asset_name, parts, max_footprint=max_fp)
        info = export_glb(joined, OUT_DIR / filename)
        exported.append(info)

    render_studio_lineup(exported, PREVIEW_PATH)


if __name__ == "__main__":
    main()
