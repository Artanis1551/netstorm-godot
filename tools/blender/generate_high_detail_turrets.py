"""Generate authentic 1997 NetStorm high-detail procedural turret GLB assets.

Outputs (relative to repository root):
  - godot/assets/models/turret_cannon.glb  (2,500-6,500 tris, <= 0.92m, Thunder Cannon)
  - godot/assets/models/turret_disc.glb    (2,500-6,500 tris, <= 0.92m, Sun Disc Thrower)
  - godot/assets/models/turret_sun.glb     (2,500-6,500 tris, <= 0.88m, Sun Tower)
  - godot/assets/models/turret_rain.glb    (2,500-6,500 tris, <= 0.88m, Rain / Ice Tower)
  - godot/assets/models/turret_wind.glb    (2,500-6,500 tris, <= 0.90m, Wind Tower)
  - godot/assets/models/crossbow.glb       (2,500-6,500 tris, <= 0.92m, Wind Crossbow)
  - godot/assets/models/whirlibase.glb     (2,500-6,500 tris, <= 0.94m, Whirlibase Sky-Dock)
  - godot/assets/models/sun_blocker.glb    (2,500-6,500 tris, <= 0.94m, Sun Blocker Bastion)
  - tools/blender/previews/high_detail_turrets.png (1600x900 4x2 sunlit studio lineup)

Coordinate convention:
  - 1.0m per grid tile.
  - Blender +Z up -> glTF/Godot +Y up (export_yup=True).
  - Origin at base center (0, 0, 0), min_z == 0.0000.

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
MAX_TRIS = 6500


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
    """Return exact Godot-bound 1997 NetStorm sunlit material palette."""
    return {
        "stone": make_material(
            "Mat_AltarRuneStone",
            (0.70, 0.57, 0.40, 1.0),
            roughness=0.78,
            metallic=0.0,
        ),
        "bronze": make_material(
            "Mat_GothicBronze",
            (0.72, 0.50, 0.24, 1.0),
            roughness=0.32,
            metallic=0.82,
        ),
        "steel": make_material(
            "Mat_StormSteel",
            (0.26, 0.28, 0.32, 1.0),
            roughness=0.36,
            metallic=0.80,
        ),
        "moss": make_material(
            "Mat_IslandMoss",
            (0.28, 0.52, 0.22, 1.0),
            roughness=0.86,
            metallic=0.0,
        ),
        "timber": make_material(
            "Mat_TimberOak",
            (0.42, 0.26, 0.14, 1.0),
            roughness=0.72,
            metallic=0.0,
        ),
        "canvas": make_material(
            "Mat_CanvasCream",
            (0.92, 0.88, 0.76, 1.0),
            roughness=0.84,
            metallic=0.0,
        ),
        "cyan": make_material(
            "Mat_Crystal_Cyan",
            (0.15, 0.90, 1.0, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(0.15, 0.90, 1.0, 1.0),
            emission_strength=4.8,
        ),
        "gold": make_material(
            "Mat_Crystal_Gold",
            (1.0, 0.78, 0.16, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(1.0, 0.78, 0.16, 1.0),
            emission_strength=4.8,
        ),
        "emerald": make_material(
            "Mat_Crystal_Emerald",
            (0.16, 0.92, 0.74, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(0.16, 0.92, 0.74, 1.0),
            emission_strength=4.8,
        ),
        "azure": make_material(
            "Mat_Crystal_Azure",
            (0.45, 0.84, 1.0, 1.0),
            roughness=0.12,
            metallic=0.08,
            emission_color=(0.45, 0.84, 1.0, 1.0),
            emission_strength=4.8,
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
    bevel_width: float = 0.010,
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
    bevel_width: float = 0.003,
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


def make_strut(
    name: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    radius: float,
    vertices: int,
    material: bpy.types.Material,
    bevel_width: float = 0.0,
) -> bpy.types.Object:
    """Create a beam/cylinder connecting two 3D points p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    vec = v1 - v0
    mid = (v0 + v1) * 0.5
    rot = vec.to_track_quat("Z", "Y").to_euler()
    return make_cyl(
        name,
        vertices=vertices,
        radius=radius,
        depth=vec.length,
        location=tuple(mid),
        material=material,
        bevel_width=bevel_width,
        rotation=tuple(rot),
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
    """Create a cogged brass/steel gear wheel."""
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
    taper: float = 0.90,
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
        r_lo = radius * (0.94 if i % 2 else 1.04)
        r_hi = r_lo * taper
        upper_ring.append(bm.verts.new((r_hi * math.cos(ang), r_hi * math.sin(ang), body_h)))
        lower_ring.append(bm.verts.new((r_lo * math.cos(ang), r_lo * math.sin(ang), -body_h)))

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
    subdivisions: int = 1,
) -> bpy.types.Object:
    """Create a flat-shaded multi-faceted gem-cut sphere/orb."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=radius, location=location)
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


def make_sandstone_turret_base(
    prefix: str,
    base_r: float,
    drum_r: float,
    height: float,
    pal: dict[str, bpy.types.Material],
    turntable_mat_key: str = "steel",
    buttress_mat_key: str = "stone",
) -> list[bpy.types.Object]:
    """Build a stepped warm sandstone octagonal bastion plinth with bronze collar and turntable."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Stepped warm sandstone plinth
    objs.append(
        make_cone(
            f"{prefix}_PlinthLower",
            vertices=8,
            radius1=base_r,
            radius2=base_r * 0.92,
            depth=0.08,
            location=(0.0, 0.0, 0.04),
            material=pal["stone"],
            bevel_width=0.010,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            f"{prefix}_PlinthMid",
            vertices=8,
            radius1=base_r * 0.87,
            radius2=drum_r * 1.03,
            depth=0.07,
            location=(0.0, 0.0, 0.11),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )

    drum_h = max(0.14, height - 0.17)
    drum_z = 0.14 + drum_h * 0.5
    objs.append(
        make_cyl(
            f"{prefix}_SandstoneDrum",
            vertices=8,
            radius=drum_r,
            depth=drum_h,
            location=(0.0, 0.0, drum_z),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )

    # 8 corner stone/timber buttress piers + bronze base shoes
    for i in range(8):
        ang = math.radians(22.5 + i * 45.0)
        px = drum_r * 0.97 * math.cos(ang)
        py = drum_r * 0.97 * math.sin(ang)
        objs.append(
            make_box(
                f"{prefix}_Pier_{i}",
                size=(0.062, 0.072, drum_h + 0.02),
                location=(px, py, drum_z),
                material=pal[buttress_mat_key],
                bevel_width=0.007,
                rotation=(0.0, 0.0, ang),
            )
        )
        objs.append(
            make_box(
                f"{prefix}_PierBracket_{i}",
                size=(0.074, 0.084, 0.036),
                location=(px, py, 0.145),
                material=pal["bronze"],
                bevel_width=0.0,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Upper sandstone coping ledge & hammered bronze collar ring
    objs.append(
        make_cyl(
            f"{prefix}_Coping",
            vertices=8,
            radius=drum_r * 1.05,
            depth=0.048,
            location=(0.0, 0.0, height - 0.024),
            material=pal["stone"],
            bevel_width=0.008,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_torus(
            f"{prefix}_BronzeRing",
            major_r=drum_r * 0.98,
            minor_r=0.017,
            major_segs=24,
            minor_segs=8,
            location=(0.0, 0.0, height - 0.006),
            material=pal["bronze"],
        )
    )

    # Brass azimuth gear ring + rotating deck turntable
    objs.append(
        make_gear_wheel(
            f"{prefix}_AzimuthGear",
            outer_r=drum_r * 0.89,
            root_r=drum_r * 0.80,
            hub_r=drum_r * 0.62,
            thickness=0.034,
            teeth=16,
            material=pal["bronze"],
            location=(0.0, 0.0, height + 0.020),
        )
    )
    objs.append(
        make_cyl(
            f"{prefix}_Turntable",
            vertices=20,
            radius=drum_r * 0.77,
            depth=0.052,
            location=(0.0, 0.0, height + 0.058),
            material=pal[turntable_mat_key],
            bevel_width=0.007,
        )
    )
    objs.extend(
        make_rivet_ring(
            f"{prefix}_Deck",
            radius=drum_r * 0.71,
            z=height + 0.084,
            count=12,
            rivet_r=0.012,
            material=pal["bronze"],
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 1. turret_cannon.glb — Thunder Cannon
# ---------------------------------------------------------------------------
def build_turret_cannon(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Stepped sandstone octagon base, squat heavy dark-iron & copper Tesla Thunder Cannon, twin glowing cyan coil rings & lightning prongs."""
    objs = make_sandstone_turret_base(
        "Cannon",
        base_r=0.45,
        drum_r=0.38,
        height=0.38,
        pal=pal,
        turntable_mat_key="steel",
    )

    # Heavy riveted dark-iron trunnion carriage cheeks + bronze axle caps
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_box(
                f"Cannon_Cheek_{tag}",
                size=(0.072, 0.34, 0.25),
                location=(sx * 0.195, -0.03, 0.56),
                material=pal["steel"],
                bevel_width=0.009,
            )
        )
        objs.append(
            make_box(
                f"Cannon_CheekGusset_{tag}",
                size=(0.088, 0.18, 0.12),
                location=(sx * 0.195, -0.09, 0.50),
                material=pal["bronze"],
                bevel_width=0.006,
            )
        )
        objs.append(
            make_cyl(
                f"Cannon_TrunnionCap_{tag}",
                vertices=12,
                radius=0.062,
                depth=0.055,
                location=(sx * 0.24, -0.01, 0.62),
                material=pal["bronze"],
                bevel_width=0.007,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )

    # Squat, heavy dark-iron & copper Tesla Thunder Cannon barrel tilted 18 deg up (+Y forward)
    tilt = math.radians(90.0 - 18.0)
    pivot = Vector((0.0, -0.02, 0.64))
    barrel_rot = (-tilt, 0.0, 0.0)
    rot_m = Euler(barrel_rot, "XYZ").to_matrix()

    barrel_profile = [
        (0.115, -0.22),
        (0.158, -0.19),
        (0.172, -0.09),
        (0.160, 0.06),
        (0.140, 0.21),
        (0.130, 0.31),
        (0.168, 0.36),
        (0.178, 0.40),
        (0.105, 0.40),
        (0.098, 0.22),
    ]
    objs.append(
        make_lathe(
            "Cannon_Barrel",
            barrel_profile,
            segments=20,
            material=pal["steel"],
            location=tuple(pivot),
            rotation=barrel_rot,
            cap_bottom=True,
            cap_top=False,
        )
    )

    # Flared copper/bronze muzzle crown + heavy bronze bands with rivets
    band_specs = [
        (-0.16, 0.168, 0.024),
        (-0.02, 0.162, 0.022),
        (0.365, 0.176, 0.026),
    ]
    for idx, (z_off, maj_r, min_r) in enumerate(band_specs):
        bpos = pivot + rot_m @ Vector((0.0, 0.0, z_off))
        objs.append(
            make_torus(
                f"Cannon_BarrelBand_{idx}",
                major_r=maj_r,
                minor_r=min_r,
                major_segs=20,
                minor_segs=8,
                location=tuple(bpos),
                material=pal["bronze"],
                rotation=barrel_rot,
            )
        )
        objs.extend(
            make_rivet_ring(
                f"Cannon_Band_{idx}",
                radius=maj_r + min_r * 0.65,
                z=z_off,
                count=8,
                rivet_r=0.012,
                material=pal["bronze"],
                axis_rot=barrel_rot,
                center=tuple(pivot),
            )
        )

    # Rear bronze breech dome & crank wheel
    breech_pos = pivot + rot_m @ Vector((0.0, 0.0, -0.25))
    objs.append(
        make_cone(
            "Cannon_BreechCap",
            vertices=14,
            radius1=0.118,
            radius2=0.055,
            depth=0.07,
            location=tuple(breech_pos),
            material=pal["bronze"],
            bevel_width=0.006,
            rotation=(barrel_rot[0] + math.pi, 0.0, 0.0),
        )
    )
    wheel_pos = pivot + rot_m @ Vector((0.0, 0.0, -0.295))
    objs.append(
        make_torus(
            "Cannon_BreechWheel",
            major_r=0.072,
            minor_r=0.013,
            major_segs=16,
            minor_segs=6,
            location=tuple(wheel_pos),
            material=pal["bronze"],
            rotation=barrel_rot,
        )
    )

    # TWIN prominent glowing electric-cyan Tesla copper coil rings encircling forward barrel
    for idx, (z_off, coil_r) in enumerate(((0.09, 0.184), (0.23, 0.172))):
        cpos = pivot + rot_m @ Vector((0.0, 0.0, z_off))
        # Glowing cyan energy coil core ring
        objs.append(
            make_torus(
                f"Cannon_TeslaGlowCoil_{idx}",
                major_r=coil_r,
                minor_r=0.018,
                major_segs=20,
                minor_segs=8,
                location=tuple(cpos),
                material=pal["cyan"],
                rotation=barrel_rot,
            )
        )
        # Flanking hammered bronze insulator clamp collars
        for side_z, s_tag in ((-0.025, "A"), (0.025, "B")):
            rpos = pivot + rot_m @ Vector((0.0, 0.0, z_off + side_z))
            objs.append(
                make_torus(
                    f"Cannon_CopperCoilCollar_{idx}_{s_tag}",
                    major_r=coil_r - 0.010,
                    minor_r=0.014,
                    major_segs=20,
                    minor_segs=6,
                    location=tuple(rpos),
                    material=pal["bronze"],
                    rotation=barrel_rot,
                )
            )

    # Glowing electric-cyan core recessed inside the heavy flared muzzle bore
    bore_pos = pivot + rot_m @ Vector((0.0, 0.0, 0.31))
    objs.append(
        make_crystal_orb_cut(
            "Cannon_MuzzleCore",
            radius=0.068,
            material=pal["cyan"],
            location=tuple(bore_pos),
            subdivisions=1,
        )
    )

    # 3 swept copper/steel Tesla lightning prongs projecting past the muzzle
    prong_angles = (0.0, 128.0, 232.0)  # top dorsal + left/right lower flanks
    for idx, deg in enumerate(prong_angles):
        rad = math.radians(deg)
        # Note: barrel_rot = (-72 deg, 0, 0), so local -Y points upward (+Z/+Y)
        nx, ny = math.sin(rad), -math.cos(rad)
        p_pts = [
            tuple(pivot + rot_m @ Vector((nx * 0.165, ny * 0.165, 0.11))),
            tuple(pivot + rot_m @ Vector((nx * 0.24, ny * 0.24, 0.25))),
            tuple(pivot + rot_m @ Vector((nx * 0.22, ny * 0.22, 0.40))),
            tuple(pivot + rot_m @ Vector((nx * 0.145, ny * 0.145, 0.47))),
        ]
        objs.append(
            make_swept_beam(
                f"Cannon_LightningProng_{idx}",
                points=p_pts,
                widths=[0.034, 0.028, 0.022, 0.014],
                thicks=[0.034, 0.028, 0.022, 0.014],
                material=pal["steel"],
                bevel_width=0.0,
            )
        )
        tip_pos = Vector(p_pts[-1])
        tip_dir = (Vector(p_pts[-1]) - Vector(p_pts[-2])).normalized()
        tip_rot = tip_dir.to_track_quat("Z", "Y").to_euler()
        objs.append(
            make_crystal_prism(
                f"Cannon_ProngTip_{idx}",
                radius=0.024,
                height=0.082,
                sides=5,
                material=pal["cyan"],
                location=tuple(tip_pos + tip_dir * 0.028),
                rotation=tuple(tip_rot),
            )
        )

    return objs


# ---------------------------------------------------------------------------
# 2. turret_disc.glb — Sun Disc Thrower
# ---------------------------------------------------------------------------
def build_turret_disc(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Stepped warm sandstone plinth, twin arched brass launcher arms with gears, LARGE ~0.68m blazing-gold spoked Sun Disc."""
    objs = make_sandstone_turret_base(
        "Disc",
        base_r=0.43,
        drum_r=0.35,
        height=0.28,
        pal=pal,
        turntable_mat_key="steel",
    )

    # 4 heavy stepped sandstone buttress feet
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Disc_FootButtress_{i}",
                points=[
                    (0.42 * ca, 0.42 * sa, 0.04),
                    (0.38 * ca, 0.38 * sa, 0.14),
                    (0.32 * ca, 0.32 * sa, 0.24),
                ],
                widths=[0.10, 0.085, 0.070],
                thicks=[0.09, 0.075, 0.060],
                material=pal["stone"],
                bevel_width=0.005,
            )
        )

    # Twin arched brass launcher arms + large toothed brass gear wheels
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_cyl(
                f"Disc_TorsionDrum_{tag}",
                vertices=16,
                radius=0.10,
                depth=0.095,
                location=(sx * 0.29, -0.02, 0.47),
                material=pal["bronze"],
                bevel_width=0.008,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )
        objs.append(
            make_gear_wheel(
                f"Disc_GearWheel_{tag}",
                outer_r=0.148,
                root_r=0.120,
                hub_r=0.046,
                thickness=0.032,
                teeth=14,
                material=pal["bronze"],
                location=(sx * 0.365, -0.02, 0.47),
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )
        objs.append(
            make_cyl(
                f"Disc_GearAxle_{tag}",
                vertices=10,
                radius=0.032,
                depth=0.055,
                location=(sx * 0.385, -0.02, 0.47),
                material=pal["steel"],
                bevel_width=0.004,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
        )
        # Bold arched brass launcher arm cradling the large Sun Disc
        objs.append(
            make_swept_beam(
                f"Disc_ArchArm_{tag}",
                points=[
                    (sx * 0.24, -0.04, 0.37),
                    (sx * 0.34, -0.08, 0.52),
                    (sx * 0.38, 0.04, 0.72),
                    (sx * 0.34, 0.18, 0.88),
                    (sx * 0.25, 0.26, 0.96),
                ],
                widths=[0.072, 0.080, 0.070, 0.056, 0.040],
                thicks=[0.062, 0.070, 0.060, 0.046, 0.032],
                material=pal["bronze"],
                bevel_width=0.004,
            )
        )
        # Steel diagonal brace strut
        objs.append(
            make_strut(
                f"Disc_Brace_{tag}",
                (sx * 0.17, -0.18, 0.38),
                (sx * 0.31, -0.05, 0.62),
                radius=0.024,
                vertices=8,
                material=pal["steel"],
                bevel_width=0.0,
            )
        )

    # Inclined steel launch rail carriage tilted 26 deg upward (+Y forward)
    rail_tilt = math.radians(26.0)
    rail_rot = (rail_tilt, 0.0, 0.0)
    rail_pivot = Vector((0.0, 0.01, 0.61))
    rail_m = Euler(rail_rot, "XYZ").to_matrix()

    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        r_pos = rail_pivot + rail_m @ Vector((sx * 0.14, 0.02, 0.0))
        objs.append(
            make_box(
                f"Disc_Rail_{tag}",
                size=(0.038, 0.60, 0.046),
                location=tuple(r_pos),
                material=pal["steel"],
                bevel_width=0.004,
                rotation=rail_rot,
            )
        )
    for idx, ry in enumerate((-0.20, -0.04, 0.12, 0.26)):
        tie_pos = rail_pivot + rail_m @ Vector((0.0, ry, -0.018))
        objs.append(
            make_box(
                f"Disc_RailTie_{idx}",
                size=(0.31, 0.042, 0.030),
                location=tuple(tie_pos),
                material=pal["bronze"],
                bevel_width=0.003,
                rotation=rail_rot,
            )
        )
    piston_pos = rail_pivot + rail_m @ Vector((0.0, -0.24, 0.045))
    objs.append(
        make_box(
            "Disc_StrikerBlock",
            size=(0.19, 0.11, 0.09),
            location=tuple(piston_pos),
            material=pal["steel"],
            bevel_width=0.006,
            rotation=rail_rot,
        )
    )

    # LARGE tilted blazing-gold spoked Sun Disc chakram (diameter ~0.68m -> outer_r = 0.34m!)
    disc_pos = rail_pivot + rail_m @ Vector((0.0, 0.04, 0.132))
    bm = bmesh.new()
    teeth = 16
    steps = teeth * 2
    outer_r = 0.342  # 0.684m diameter!
    inner_r = 0.232
    hz = 0.021
    mid_out: list[bmesh.types.BMVert] = []
    top_out: list[bmesh.types.BMVert] = []
    bot_out: list[bmesh.types.BMVert] = []
    top_in: list[bmesh.types.BMVert] = []
    bot_in: list[bmesh.types.BMVert] = []
    for i in range(steps):
        ang = (2.0 * math.pi * i) / steps
        ro = outer_r if i % 2 == 0 else outer_r * 0.81
        rb = ro * 0.88
        cx, cy = math.cos(ang), math.sin(ang)
        mid_out.append(bm.verts.new((ro * cx, ro * cy, 0.0)))
        top_out.append(bm.verts.new((rb * cx, rb * cy, hz)))
        bot_out.append(bm.verts.new((rb * cx, rb * cy, -hz)))
        top_in.append(bm.verts.new((inner_r * cx, inner_r * cy, hz * 0.90)))
        bot_in.append(bm.verts.new((inner_r * cx, inner_r * cy, -hz * 0.90)))

    for i in range(steps):
        ni = (i + 1) % steps
        bm.faces.new((mid_out[i], mid_out[ni], top_out[ni], top_out[i]))
        bm.faces.new((bot_out[i], bot_out[ni], mid_out[ni], mid_out[i]))
        bm.faces.new((top_out[i], top_out[ni], top_in[ni], top_in[i]))
        bm.faces.new((bot_in[i], bot_in[ni], bot_out[ni], bot_out[i]))
        bm.faces.new((bot_in[i], top_in[i], top_in[ni], bot_in[ni]))

    objs.append(
        make_bmesh_part(
            "Disc_ChakramGoldRim",
            bm,
            pal["gold"],
            location=tuple(disc_pos),
            rotation=rail_rot,
        )
    )

    # Bronze inner collar ring + 8 bronze spokes + central blazing sun boss
    objs.append(
        make_torus(
            "Disc_BronzeInnerRing",
            major_r=0.226,
            minor_r=0.022,
            major_segs=24,
            minor_segs=8,
            location=tuple(disc_pos),
            material=pal["bronze"],
            rotation=rail_rot,
        )
    )
    objs.append(
        make_torus(
            "Disc_BronzeHubRing",
            major_r=0.076,
            minor_r=0.025,
            major_segs=18,
            minor_segs=8,
            location=tuple(disc_pos),
            material=pal["bronze"],
            rotation=rail_rot,
        )
    )
    for i in range(8):
        ang = math.radians(i * 45.0)
        ca, sa = math.cos(ang), math.sin(ang)
        p0 = disc_pos + rail_m @ Vector((0.068 * ca, 0.068 * sa, 0.0))
        p1 = disc_pos + rail_m @ Vector((0.230 * ca, 0.230 * sa, 0.0))
        objs.append(
            make_strut(
                f"Disc_Spoke_{i}",
                tuple(p0),
                tuple(p1),
                radius=0.021,
                vertices=8,
                material=pal["bronze"],
            )
        )
    objs.append(
        make_crystal_prism(
            "Disc_SunCoreBoss",
            radius=0.062,
            height=0.075,
            sides=8,
            material=pal["gold"],
            location=tuple(disc_pos),
            rotation=rail_rot,
            body_ratio=0.40,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 3. crossbow.glb — Wind Crossbow
# ---------------------------------------------------------------------------
def build_crossbow(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Sandstone-and-timber turntable, oversized oak-timber & brass repeating siege crossbow, dual brass torsion drums, cyan bowstring & glowing azure fletched bolt."""
    objs = make_sandstone_turret_base(
        "Crossbow",
        base_r=0.44,
        drum_r=0.35,
        height=0.30,
        pal=pal,
        turntable_mat_key="timber",
        buttress_mat_key="timber",
    )

    # Heavy oak-timber saddle yoke + brass elevation axle
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_box(
                f"Crossbow_TimberYoke_{tag}",
                size=(0.062, 0.24, 0.24),
                location=(sx * 0.115, -0.04, 0.49),
                material=pal["timber"],
                bevel_width=0.008,
            )
        )
        objs.append(
            make_box(
                f"Crossbow_YokeBrace_{tag}",
                size=(0.072, 0.14, 0.055),
                location=(sx * 0.115, -0.04, 0.40),
                material=pal["bronze"],
                bevel_width=0.004,
            )
        )
    objs.append(
        make_cyl(
            "Crossbow_ElevationAxle",
            vertices=12,
            radius=0.040,
            depth=0.32,
            location=(0.0, -0.04, 0.58),
            material=pal["bronze"],
            bevel_width=0.005,
            rotation=(0.0, math.radians(90.0), 0.0),
        )
    )

    # Oversized oak-timber & brass repeating siege crossbow tilted 20 deg upward (+Y forward)
    tilt = math.radians(20.0)
    b_rot = (tilt, 0.0, 0.0)
    b_pivot = Vector((0.0, 0.0, 0.61))
    b_m = Euler(b_rot, "XYZ").to_matrix()

    def to_b(x: float, y: float, z: float) -> tuple[float, float, float]:
        return tuple(b_pivot + b_m @ Vector((x, y, z)))

    # Massive varnished oak-timber tiller stock + slotted dark-steel guide rails
    objs.append(
        make_box(
            "Crossbow_TimberStock",
            size=(0.13, 0.74, 0.088),
            location=to_b(0.0, -0.01, -0.015),
            material=pal["timber"],
            bevel_width=0.009,
            rotation=b_rot,
        )
    )
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_box(
                f"Crossbow_GuideRail_{tag}",
                size=(0.032, 0.74, 0.036),
                location=to_b(sx * 0.044, 0.01, 0.040),
                material=pal["steel"],
                bevel_width=0.004,
                rotation=b_rot,
            )
        )
    # Brass stock straps
    for idx, sy in enumerate((-0.24, 0.02, 0.24)):
        objs.append(
            make_box(
                f"Crossbow_StockStrap_{idx}",
                size=(0.145, 0.042, 0.098),
                location=to_b(0.0, sy, -0.015),
                material=pal["bronze"],
                bevel_width=0.004,
                rotation=b_rot,
            )
        )

    # Repeating timber & brass bolt hopper + rear brass windlass crank & ratchet gear
    objs.append(
        make_box(
            "Crossbow_RepeaterHopper",
            size=(0.155, 0.24, 0.115),
            location=to_b(0.0, -0.21, 0.075),
            material=pal["timber"],
            bevel_width=0.007,
            rotation=b_rot,
        )
    )
    objs.append(
        make_box(
            "Crossbow_RepeaterCap",
            size=(0.168, 0.255, 0.028),
            location=to_b(0.0, -0.21, 0.132),
            material=pal["bronze"],
            bevel_width=0.004,
            rotation=b_rot,
        )
    )
    objs.append(
        make_torus(
            "Crossbow_WindlassWheel",
            major_r=0.088,
            minor_r=0.015,
            major_segs=16,
            minor_segs=6,
            location=to_b(0.12, -0.26, 0.01),
            material=pal["bronze"],
            rotation=(tilt, math.radians(90.0), 0.0),
        )
    )
    objs.append(
        make_gear_wheel(
            "Crossbow_RatchetGear",
            outer_r=0.082,
            root_r=0.064,
            hub_r=0.026,
            thickness=0.024,
            teeth=12,
            material=pal["bronze"],
            location=to_b(-0.115, -0.25, 0.01),
            rotation=(tilt, math.radians(90.0), 0.0),
        )
    )

    # Heavy brass & timber prod crosshead + dual brass torsion drums
    objs.append(
        make_box(
            "Crossbow_ProdCrossbeam",
            size=(0.39, 0.13, 0.092),
            location=to_b(0.0, 0.26, 0.01),
            material=pal["timber"],
            bevel_width=0.008,
            rotation=b_rot,
        )
    )
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_cyl(
                f"Crossbow_TorsionDrum_{tag}",
                vertices=16,
                radius=0.072,
                depth=0.20,
                location=to_b(sx * 0.165, 0.27, 0.025),
                material=pal["bronze"],
                bevel_width=0.007,
                rotation=b_rot,
            )
        )
        objs.append(
            make_gear_wheel(
                f"Crossbow_TorsionCap_{tag}",
                outer_r=0.082,
                root_r=0.064,
                hub_r=0.026,
                thickness=0.024,
                teeth=10,
                material=pal["bronze"],
                location=to_b(sx * 0.165, 0.27, 0.135),
                rotation=b_rot,
            )
        )

        # Wide recurved oak-timber bow limbs (total span ~0.88m <= 0.92m)
        limb_local = [
            (sx * 0.16, 0.27, 0.025),
            (sx * 0.29, 0.24, 0.035),
            (sx * 0.40, 0.14, 0.048),
            (sx * 0.435, 0.01, 0.058),
            (sx * 0.41, -0.08, 0.062),
        ]
        limb_world = [to_b(*p) for p in limb_local]
        objs.append(
            make_swept_beam(
                f"Crossbow_TimberLimb_{tag}",
                points=limb_world,
                widths=[0.064, 0.056, 0.046, 0.036, 0.026],
                thicks=[0.056, 0.048, 0.038, 0.028, 0.020],
                material=pal["timber"],
                bevel_width=0.004,
            )
        )
        # Brass limb collar & nock tip
        objs.append(
            make_cyl(
                f"Crossbow_LimbNock_{tag}",
                vertices=10,
                radius=0.025,
                depth=0.052,
                location=to_b(sx * 0.41, -0.08, 0.062),
                material=pal["bronze"],
                bevel_width=0.004,
                rotation=b_rot,
            )
        )

        # Taut glowing cyan bowstring pulled back to trigger latch
        tip_v = Vector(to_b(sx * 0.41, -0.08, 0.062))
        latch_v = Vector(to_b(0.0, -0.17, 0.072))
        mid_v = (tip_v + latch_v) * 0.5
        vec = latch_v - tip_v
        str_rot = vec.to_track_quat("Z", "Y").to_euler()
        objs.append(
            make_cyl(
                f"Crossbow_CyanBowstring_{tag}",
                vertices=8,
                radius=0.006,
                depth=vec.length,
                location=tuple(mid_v),
                material=pal["cyan"],
                bevel_width=0.0,
                rotation=tuple(str_rot),
            )
        )

    # Front bronze foot stirrup
    objs.append(
        make_swept_beam(
            "Crossbow_Stirrup",
            points=[
                to_b(-0.08, 0.36, -0.01),
                to_b(-0.07, 0.44, -0.03),
                to_b(0.07, 0.44, -0.03),
                to_b(0.08, 0.36, -0.01),
            ],
            widths=[0.022] * 4,
            thicks=[0.022] * 4,
            material=pal["bronze"],
            bevel_width=0.002,
        )
    )

    # Heavy glowing azure fletched bolt loaded on the slotted rail
    objs.append(
        make_cyl(
            "Crossbow_BoltShaft",
            vertices=8,
            radius=0.018,
            depth=0.55,
            location=to_b(0.0, 0.11, 0.075),
            material=pal["azure"],
            bevel_width=0.0,
            rotation=(tilt + math.radians(90.0), 0.0, 0.0),
        )
    )
    objs.append(
        make_crystal_prism(
            "Crossbow_BoltBroadhead",
            radius=0.048,
            height=0.16,
            sides=4,
            material=pal["azure"],
            location=to_b(0.0, 0.41, 0.075),
            rotation=(tilt - math.radians(90.0), 0.0, 0.0),
            body_ratio=0.18,
        )
    )
    # 3 angled glowing azure fletching vanes at rear of bolt
    for i, vang in enumerate((0.0, 120.0, 240.0)):
        rad = math.radians(vang)
        vx = math.sin(rad) * 0.032
        vz = math.cos(rad) * 0.032
        objs.append(
            make_box(
                f"Crossbow_BoltFletch_{i}",
                size=(0.010, 0.10, 0.042),
                location=to_b(vx, -0.11, 0.075 + vz),
                material=pal["azure"],
                bevel_width=0.0,
                rotation=(tilt, -rad, 0.0),
            )
        )

    return objs


# ---------------------------------------------------------------------------
# 4. turret_sun.glb — Sun Tower
# ---------------------------------------------------------------------------
def build_turret_sun(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Warm carved stepped sandstone obelisk wrapped in bronze bands, crowned with a LARGE ornate 12-ray gilded sun-burst halo ring focusing a blazing golden solar orb."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Stepped warm sandstone sanctuary base
    objs.append(
        make_cone(
            "Sun_Plinth",
            vertices=8,
            radius1=0.41,
            radius2=0.35,
            depth=0.13,
            location=(0.0, 0.0, 0.065),
            material=pal["stone"],
            bevel_width=0.010,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            "Sun_Pedestal",
            vertices=8,
            radius1=0.32,
            radius2=0.25,
            depth=0.15,
            location=(0.0, 0.0, 0.195),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )

    # Tall carved tapered warm sandstone obelisk shaft
    objs.append(
        make_cone(
            "Sun_ObeliskSpire",
            vertices=8,
            radius1=0.225,
            radius2=0.115,
            depth=0.68,
            location=(0.0, 0.0, 0.60),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )

    # 4 carved sandstone corner buttress ribs flanking lower obelisk
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Sun_Buttress_{i}",
                points=[
                    (0.37 * ca, 0.37 * sa, 0.08),
                    (0.32 * ca, 0.32 * sa, 0.28),
                    (0.24 * ca, 0.24 * sa, 0.52),
                    (0.16 * ca, 0.16 * sa, 0.74),
                ],
                widths=[0.082, 0.072, 0.060, 0.048],
                thicks=[0.095, 0.082, 0.068, 0.052],
                material=pal["stone"],
                bevel_width=0.006,
            )
        )
        objs.append(
            make_cone(
                f"Sun_ButtressFinial_{i}",
                vertices=4,
                radius1=0.040,
                radius2=0.006,
                depth=0.11,
                location=(0.33 * ca, 0.33 * sa, 0.36),
                material=pal["bronze"],
                bevel_width=0.003,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Bronze girdle bands wrapping the sandstone obelisk
    for idx, (bz, br) in enumerate(((0.27, 0.245), (0.56, 0.195), (0.85, 0.145))):
        objs.append(
            make_torus(
                f"Sun_BronzeBand_{idx}",
                major_r=br,
                minor_r=0.017,
                major_segs=20,
                minor_segs=8,
                location=(0.0, 0.0, bz),
                material=pal["bronze"],
            )
        )

    # Ornate bronze crescent/fork pedestal at obelisk capital (z = 0.94..1.10)
    objs.append(
        make_cone(
            "Sun_Capital",
            vertices=8,
            radius1=0.125,
            radius2=0.185,
            depth=0.10,
            location=(0.0, 0.0, 0.96),
            material=pal["bronze"],
            bevel_width=0.007,
            rotation=oct_rot,
        )
    )
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(
            make_swept_beam(
                f"Sun_HaloCradle_{tag}",
                points=[
                    (sx * 0.11, 0.0, 0.99),
                    (sx * 0.21, 0.0, 1.09),
                    (sx * 0.24, 0.0, 1.24),
                ],
                widths=[0.042, 0.036, 0.028],
                thicks=[0.046, 0.038, 0.030],
                material=pal["bronze"],
                bevel_width=0.003,
            )
        )

    # LARGE ornate gilded sun-burst rayed halo ring (12 radiating solar rays!)
    # Tilted slightly backward (80 deg around X) so it faces forward (+Y) and slightly upward toward isometric viewer
    halo_ctr = Vector((0.0, 0.0, 1.28))
    halo_rot = (math.radians(82.0), 0.0, 0.0)
    halo_m = Euler(halo_rot, "XYZ").to_matrix()

    objs.append(
        make_torus(
            "Sun_HaloOuterRing",
            major_r=0.228,
            minor_r=0.025,
            major_segs=32,
            minor_segs=8,
            location=tuple(halo_ctr),
            material=pal["bronze"],
            rotation=halo_rot,
        )
    )
    objs.append(
        make_torus(
            "Sun_HaloInnerRing",
            major_r=0.148,
            minor_r=0.017,
            major_segs=24,
            minor_segs=8,
            location=tuple(halo_ctr),
            material=pal["bronze"],
            rotation=halo_rot,
        )
    )

    # 12 radiating gilded bronze solar rays around the halo ring (diameter across tips ~0.82m <= 0.88m)
    for i in range(12):
        ang = math.radians(i * 30.0)
        ca, sa = math.cos(ang), math.sin(ang)
        is_major = (i % 2 == 0)
        r_start = 0.225
        r_tip = 0.415 if is_major else 0.345
        base_rad = 0.048 if is_major else 0.034
        p_base = halo_ctr + halo_m @ Vector((r_start * ca, r_start * sa, 0.0))
        p_tip = halo_ctr + halo_m @ Vector((r_tip * ca, r_tip * sa, 0.0))
        mid = (p_base + p_tip) * 0.5
        ray_dir = (p_tip - p_base).normalized()
        ray_rot = ray_dir.to_track_quat("Z", "Y").to_euler()
        objs.append(
            make_cone(
                f"Sun_HaloRay_{i}",
                vertices=4,
                radius1=base_rad,
                radius2=0.004,
                depth=(p_tip - p_base).length,
                location=tuple(mid),
                material=pal["bronze"],
                bevel_width=0.0,
                rotation=tuple(ray_rot),
            )
        )
        # Inner bridge strut connecting inner ring to outer ring
        p_in = halo_ctr + halo_m @ Vector((0.148 * ca, 0.148 * sa, 0.0))
        objs.append(
            make_strut(
                f"Sun_HaloBridge_{i}",
                tuple(p_in),
                tuple(p_base),
                radius=0.015,
                vertices=6,
                material=pal["bronze"],
            )
        )

    # Blazing golden faceted solar orb focused at the center of the sun-burst halo
    objs.append(
        make_crystal_orb_cut(
            "Sun_SolarOrb",
            radius=0.098,
            material=pal["gold"],
            location=tuple(halo_ctr),
            subdivisions=2,
        )
    )
    objs.append(
        make_crystal_prism(
            "Sun_SolarFlareRing",
            radius=0.118,
            height=0.042,
            sides=12,
            material=pal["gold"],
            location=tuple(halo_ctr),
            rotation=halo_rot,
            body_ratio=0.35,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 5. turret_rain.glb — Rain / Ice Tower
# ---------------------------------------------------------------------------
def build_turret_rain(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Pale weathered sandstone spire with mossy rim, crowned with 6 tall jagged frosted aqua-blue ice crystal fins fanning outward around a glowing turquoise rain core."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Pale weathered sandstone stepped sanctuary plinth
    objs.append(
        make_cone(
            "Rain_Plinth",
            vertices=8,
            radius1=0.41,
            radius2=0.35,
            depth=0.13,
            location=(0.0, 0.0, 0.065),
            material=pal["stone"],
            bevel_width=0.010,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            "Rain_Pedestal",
            vertices=8,
            radius1=0.32,
            radius2=0.25,
            depth=0.13,
            location=(0.0, 0.0, 0.19),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )

    # Mossy rim blocks & weathered moss shoulders around base
    for i in range(8):
        ang = math.radians(i * 45.0)
        mr = 0.355 if i % 2 == 0 else 0.305
        mz = 0.145 if i % 2 == 0 else 0.215
        objs.append(
            make_box(
                f"Rain_MossRim_{i}",
                size=(0.135, 0.105, 0.055),
                location=(mr * math.cos(ang), mr * math.sin(ang), mz),
                material=pal["moss"],
                bevel_width=0.010,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Tapered weathered sandstone spire column + 4 stone buttresses
    objs.append(
        make_cone(
            "Rain_SandstoneSpire",
            vertices=8,
            radius1=0.23,
            radius2=0.145,
            depth=0.66,
            location=(0.0, 0.0, 0.56),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Rain_Buttress_{i}",
                points=[
                    (0.36 * ca, 0.36 * sa, 0.11),
                    (0.30 * ca, 0.30 * sa, 0.34),
                    (0.21 * ca, 0.21 * sa, 0.62),
                    (0.16 * ca, 0.16 * sa, 0.84),
                ],
                widths=[0.088, 0.075, 0.060, 0.048],
                thicks=[0.095, 0.080, 0.065, 0.050],
                material=pal["stone"],
                bevel_width=0.006,
            )
        )
        objs.append(
            make_box(
                f"Rain_ButtressMoss_{i}",
                size=(0.085, 0.095, 0.040),
                location=(0.29 * ca, 0.29 * sa, 0.38),
                material=pal["moss"],
                bevel_width=0.008,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Forged iron & bronze crystal-crown cradle collar at z = 0.86..0.93
    objs.append(
        make_cone(
            "Rain_CrownCollar",
            vertices=16,
            radius1=0.155,
            radius2=0.215,
            depth=0.12,
            location=(0.0, 0.0, 0.88),
            material=pal["steel"],
            bevel_width=0.007,
        )
    )
    objs.append(
        make_torus(
            "Rain_CrownBronzeBand",
            major_r=0.210,
            minor_r=0.019,
            major_segs=24,
            minor_segs=8,
            location=(0.0, 0.0, 0.91),
            material=pal["bronze"],
        )
    )
    objs.append(
        make_torus(
            "Rain_SpireMidBand",
            major_r=0.205,
            minor_r=0.016,
            major_segs=24,
            minor_segs=8,
            location=(0.0, 0.0, 0.56),
            material=pal["bronze"],
        )
    )
    objs.extend(
        make_rivet_ring(
            "Rain_Collar",
            radius=0.212,
            z=0.91,
            count=12,
            rivet_r=0.012,
            material=pal["bronze"],
        )
    )
    # 6 iron containment claw ribs gripping the crystal crown
    for i in range(6):
        ang = math.radians(i * 60.0 + 15.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_swept_beam(
                f"Rain_CrownClaw_{i}",
                points=[
                    (0.18 * ca, 0.18 * sa, 0.78),
                    (0.24 * ca, 0.24 * sa, 0.91),
                    (0.25 * ca, 0.25 * sa, 1.04),
                    (0.22 * ca, 0.22 * sa, 1.13),
                ],
                widths=[0.032, 0.028, 0.022, 0.014],
                thicks=[0.032, 0.028, 0.022, 0.014],
                material=pal["steel"],
                bevel_width=0.002,
            )
        )

    # 6 TALL jagged translucent frosted aqua-blue ice crystal fins fanning outward!
    for i in range(6):
        ang = math.radians(i * 60.0 + 15.0)
        ca, sa = math.cos(ang), math.sin(ang)
        fin_h = 0.64 if i % 2 == 0 else 0.52
        fin_tilt = math.radians(22.0 if i % 2 == 0 else 26.0)

        # Build custom jagged asymmetric 5-sided ice crystal blade via BMesh
        bm = bmesh.new()
        r_base = 0.048
        pts_ring_b = []
        pts_ring_m = []
        pts_ring_u = []
        for s in range(5):
            sang = (2.0 * math.pi * s) / 5.0
            rx_scale = 1.45 if s in (0, 2, 3) else 0.65
            lx = r_base * math.cos(sang) * rx_scale
            ly = r_base * math.sin(sang) * 0.48
            pts_ring_b.append(bm.verts.new((lx, ly, 0.0)))
            pts_ring_m.append(bm.verts.new((lx * 1.04, ly * 0.96, fin_h * 0.48)))
            pts_ring_u.append(bm.verts.new((lx * 0.48, ly * 0.45, fin_h * 0.80)))
        apex = bm.verts.new((0.012, 0.0, fin_h))
        bot_c = bm.verts.new((0.0, 0.0, -0.04))

        for s in range(5):
            ns = (s + 1) % 5
            bm.faces.new((pts_ring_b[s], pts_ring_b[ns], pts_ring_m[ns], pts_ring_m[s]))
            bm.faces.new((pts_ring_m[s], pts_ring_m[ns], pts_ring_u[ns], pts_ring_u[s]))
            bm.faces.new((pts_ring_u[s], pts_ring_u[ns], apex))
            bm.faces.new((pts_ring_b[ns], pts_ring_b[s], bot_c))

        # Orient crystal blade radially outward and tilted outward by fin_tilt
        tilt_rot = (Euler((0.0, 0.0, ang), "XYZ").to_matrix() @ Euler((0.0, fin_tilt, 0.0), "XYZ").to_matrix()).to_euler()
        objs.append(
            make_bmesh_part(
                f"Rain_IceCrystalFin_{i}",
                bm,
                pal["emerald"],
                location=(0.155 * ca, 0.155 * sa, 0.87),
                rotation=tuple(tilt_rot),
            )
        )

        # Secondary jagged outer ice shard spur at collar base
        spur_rot = (Euler((0.0, 0.0, ang + 0.16), "XYZ").to_matrix() @ Euler((0.0, math.radians(42.0), 0.0), "XYZ").to_matrix()).to_euler()
        objs.append(
            make_crystal_prism(
                f"Rain_IceSpur_{i}",
                radius=0.032,
                height=0.22,
                sides=5,
                material=pal["emerald"],
                location=(0.215 * ca, 0.215 * sa, 0.86),
                rotation=tuple(spur_rot),
                body_ratio=0.45,
                taper=0.72,
            )
        )

    # Glowing turquoise rain core suspended in center of the 6 fanning ice crystal fins
    objs.append(
        make_crystal_orb_cut(
            "Rain_TurquoiseCore",
            radius=0.088,
            material=pal["emerald"],
            location=(0.0, 0.0, 1.12),
            subdivisions=2,
        )
    )
    objs.append(
        make_crystal_prism(
            "Rain_CoreSpire",
            radius=0.048,
            height=0.30,
            sides=6,
            material=pal["emerald"],
            location=(0.0, 0.0, 1.15),
            body_ratio=0.36,
        )
    )

    return objs


# ---------------------------------------------------------------------------
# 6. turret_wind.glb — Wind Tower
# ---------------------------------------------------------------------------
def build_turret_wind(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Warm sandstone-and-timber tapering windmill tower topped with 4 LARGE classic NetStorm cream-canvas & oak windmill sails (~0.86m span) spinning around a brass rotor hub & glowing azure core."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Warm stepped sandstone windmill foundation
    objs.append(
        make_cone(
            "Wind_Plinth",
            vertices=8,
            radius1=0.41,
            radius2=0.35,
            depth=0.13,
            location=(0.0, 0.0, 0.065),
            material=pal["stone"],
            bevel_width=0.010,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            "Wind_BaseTier",
            vertices=8,
            radius1=0.32,
            radius2=0.27,
            depth=0.16,
            location=(0.0, 0.0, 0.20),
            material=pal["stone"],
            bevel_width=0.008,
            rotation=oct_rot,
        )
    )

    # Tapering sandstone windmill tower body
    objs.append(
        make_cone(
            "Wind_TowerBody",
            vertices=8,
            radius1=0.26,
            radius2=0.175,
            depth=0.68,
            location=(0.0, 0.0, 0.61),
            material=pal["stone"],
            bevel_width=0.008,
            rotation=oct_rot,
        )
    )

    # Exposed oak-timber frame: 8 tapered corner posts + horizontal timber collar beams
    for i in range(8):
        ang = math.radians(22.5 + i * 45.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_strut(
                f"Wind_TimberPost_{i}",
                (0.265 * ca, 0.265 * sa, 0.25),
                (0.180 * ca, 0.180 * sa, 0.96),
                radius=0.024,
                vertices=6,
                material=pal["timber"],
            )
        )
    for idx, (tz, tr) in enumerate(((0.32, 0.255), (0.62, 0.222), (0.94, 0.188))):
        objs.append(
            make_torus(
                f"Wind_TimberBelt_{idx}",
                major_r=tr,
                minor_r=0.018,
                major_segs=16,
                minor_segs=6,
                location=(0.0, 0.0, tz),
                material=pal["timber"],
            )
        )

    # Open oak-timber & brass lantern gallery housing the glowing azure core (z = 0.95..1.16)
    objs.append(
        make_cyl(
            "Wind_GalleryDeck",
            vertices=8,
            radius=0.225,
            depth=0.048,
            location=(0.0, 0.0, 0.96),
            material=pal["timber"],
            bevel_width=0.006,
            rotation=oct_rot,
        )
    )
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        objs.append(
            make_cyl(
                f"Wind_GalleryPillar_{i}",
                vertices=8,
                radius=0.024,
                depth=0.20,
                location=(0.165 * math.cos(ang), 0.165 * math.sin(ang), 1.07),
                material=pal["timber"],
                bevel_width=0.003,
            )
        )
    objs.append(
        make_crystal_prism(
            "Wind_AzureCore",
            radius=0.095,
            height=0.21,
            sides=6,
            material=pal["azure"],
            location=(0.0, 0.0, 1.07),
            body_ratio=0.52,
        )
    )

    # Timber & bronze windmill cap/nacelle housing (z = 1.18..1.34)
    objs.append(
        make_cone(
            "Wind_NacelleCap",
            vertices=8,
            radius1=0.215,
            radius2=0.115,
            depth=0.16,
            location=(0.0, 0.0, 1.24),
            material=pal["timber"],
            bevel_width=0.008,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_torus(
            "Wind_NacelleBand",
            major_r=0.205,
            minor_r=0.015,
            major_segs=16,
            minor_segs=6,
            location=(0.0, 0.0, 1.17),
            material=pal["bronze"],
        )
    )
    objs.append(
        make_crystal_prism(
            "Wind_RoofFinial",
            radius=0.042,
            height=0.12,
            sides=6,
            material=pal["azure"],
            location=(0.0, 0.0, 1.37),
        )
    )

    # Forward-tilted brass rotor shaft & hub (+Y front)
    hub_tilt = math.radians(-8.0)  # tilts shaft slightly upward (+Z as it goes +Y)
    hub_center = Vector((0.0, 0.24, 1.17))
    hub_rot = (hub_tilt, 0.0, 0.0)
    hub_m = Euler(hub_rot, "XYZ").to_matrix()

    objs.append(
        make_cyl(
            "Wind_RotorAxle",
            vertices=14,
            radius=0.046,
            depth=0.22,
            location=tuple(hub_center - hub_m @ Vector((0.0, 0.07, 0.0))),
            material=pal["bronze"],
            bevel_width=0.004,
            rotation=(math.radians(90.0) + hub_tilt, 0.0, 0.0),
        )
    )
    objs.append(
        make_cyl(
            "Wind_RotorHub",
            vertices=16,
            radius=0.076,
            depth=0.08,
            location=tuple(hub_center),
            material=pal["bronze"],
            bevel_width=0.008,
            rotation=(math.radians(90.0) + hub_tilt, 0.0, 0.0),
        )
    )
    objs.append(
        make_crystal_orb_cut(
            "Wind_HubBeacon",
            radius=0.042,
            material=pal["azure"],
            location=tuple(hub_center + hub_m @ Vector((0.0, 0.045, 0.0))),
            subdivisions=1,
        )
    )

    # 4 LARGE classic NetStorm cream-canvas & oak windmill sails (X-cross spanning ~0.86m)
    sail_pitch = math.radians(16.0)
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        # Local frame in hub X-Z plane: radial dir u_r, tangential dir u_t
        u_r = Vector((math.cos(ang), 0.0, math.sin(ang)))
        u_t = Vector((-math.sin(ang), 0.0, math.cos(ang)))
        u_n = Vector((0.0, 1.0, 0.0))

        # Apply blade pitch around u_r
        pitch_t = u_t * math.cos(sail_pitch) + u_n * math.sin(sail_pitch)
        pitch_n = -u_t * math.sin(sail_pitch) + u_n * math.cos(sail_pitch)

        def to_sail(r: float, t: float, n: float) -> tuple[float, float, float]:
            local = u_r * r + pitch_t * t + pitch_n * n
            return tuple(hub_center + hub_m @ local)

        # Long oak-timber main spar proud on both faces
        objs.append(
            make_strut(
                f"Wind_SailSpar_{i}",
                to_sail(0.05, 0.0, 0.0),
                to_sail(0.515, 0.0, 0.0),
                radius=0.019,
                vertices=8,
                material=pal["timber"],
            )
        )

        # Oak-timber lattice frame (outer edge rails + 4 crossbars proud of the canvas!)
        w_half = 0.088
        for side_s, stag in ((-1.0, "L"), (1.0, "R")):
            objs.append(
                make_strut(
                    f"Wind_SailRail_{i}_{stag}",
                    to_sail(0.135, side_s * w_half, 0.004),
                    to_sail(0.515, side_s * w_half, 0.004),
                    radius=0.012,
                    vertices=6,
                    material=pal["timber"],
                )
            )
        for j, r_bar in enumerate((0.14, 0.265, 0.39, 0.515)):
            objs.append(
                make_strut(
                    f"Wind_SailBar_{i}_{j}",
                    to_sail(r_bar, -w_half, 0.010),
                    to_sail(r_bar, w_half, 0.010),
                    radius=0.011,
                    vertices=6,
                    material=pal["timber"],
                )
            )

        # Cream-canvas windmill sail cloth stretched cleanly inside the oak lattice
        bm_c = bmesh.new()
        ru_steps = 5
        tv_steps = 4
        f_verts: list[list[bmesh.types.BMVert]] = []
        b_verts: list[list[bmesh.types.BMVert]] = []
        cloth_half_t = 0.0045
        for iu in range(ru_steps):
            u = iu / (ru_steps - 1)
            rr = 0.142 + u * 0.368
            row_f: list[bmesh.types.BMVert] = []
            row_b: list[bmesh.types.BMVert] = []
            for iv in range(tv_steps):
                v = iv / (tv_steps - 1)
                tt = (v - 0.5) * (w_half * 1.90)
                billow = math.sin(v * math.pi) * math.sin(u * math.pi) * 0.010
                p_f = Vector(to_sail(rr, tt, 0.002 + billow + cloth_half_t))
                p_b = Vector(to_sail(rr, tt, 0.002 + billow - cloth_half_t))
                row_f.append(bm_c.verts.new(p_f))
                row_b.append(bm_c.verts.new(p_b))
            f_verts.append(row_f)
            b_verts.append(row_b)

        for iu in range(ru_steps - 1):
            for iv in range(tv_steps - 1):
                bm_c.faces.new((f_verts[iu][iv], f_verts[iu + 1][iv], f_verts[iu + 1][iv + 1], f_verts[iu][iv + 1]))
                bm_c.faces.new((b_verts[iu][iv], b_verts[iu][iv + 1], b_verts[iu + 1][iv + 1], b_verts[iu + 1][iv]))
        for iu in range(ru_steps - 1):
            bm_c.faces.new((f_verts[iu][0], b_verts[iu][0], b_verts[iu + 1][0], f_verts[iu + 1][0]))
            bm_c.faces.new((f_verts[iu][-1], f_verts[iu + 1][-1], b_verts[iu + 1][-1], b_verts[iu][-1]))
        for iv in range(tv_steps - 1):
            bm_c.faces.new((f_verts[0][iv], f_verts[0][iv + 1], b_verts[0][iv + 1], b_verts[0][iv]))
            bm_c.faces.new((f_verts[-1][iv], b_verts[-1][iv], b_verts[-1][iv + 1], f_verts[-1][iv + 1]))

        objs.append(make_bmesh_part(f"Wind_CanvasSail_{i}", bm_c, pal["canvas"]))

    return objs


# ---------------------------------------------------------------------------
# 7. whirlibase.glb — Whirlibase Sky-Dock
# ---------------------------------------------------------------------------
def build_whirlibase(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Octagonal oak-timber & warm sandstone sky-dock landing pad, concentric golden brass rings, glowing azure cross landing lights, 4 brass mooring clamps & 4 timber wind-vane beacons."""
    objs: list[bpy.types.Object] = []
    oct_rot = (0.0, 0.0, math.radians(22.5))

    # Octagonal warm sandstone sky-dock foundation
    objs.append(
        make_cone(
            "Whirlibase_Plinth",
            vertices=8,
            radius1=0.46,
            radius2=0.42,
            depth=0.09,
            location=(0.0, 0.0, 0.045),
            material=pal["stone"],
            bevel_width=0.010,
            rotation=oct_rot,
        )
    )
    objs.append(
        make_cone(
            "Whirlibase_DeckTier",
            vertices=8,
            radius1=0.40,
            radius2=0.37,
            depth=0.10,
            location=(0.0, 0.0, 0.135),
            material=pal["stone"],
            bevel_width=0.009,
            rotation=oct_rot,
        )
    )

    # 8 sandstone corner skirt buttresses
    for i in range(8):
        ang = math.radians(22.5 + i * 45.0)
        objs.append(
            make_box(
                f"Whirlibase_Buttress_{i}",
                size=(0.082, 0.072, 0.14),
                location=(0.39 * math.cos(ang), 0.39 * math.sin(ang), 0.09),
                material=pal["stone"],
                bevel_width=0.007,
                rotation=(0.0, 0.0, ang),
            )
        )

    # Oak-timber cross-planked landing deck
    objs.append(
        make_cyl(
            "Whirlibase_TimberSubdeck",
            vertices=8,
            radius=0.33,
            depth=0.026,
            location=(0.0, 0.0, 0.195),
            material=pal["timber"],
            bevel_width=0.004,
            rotation=oct_rot,
        )
    )
    for idx, px in enumerate((-0.21, -0.14, -0.07, 0.0, 0.07, 0.14, 0.21)):
        plank_len = 2.0 * math.sqrt(max(0.02, 0.315 * 0.315 - px * px))
        objs.append(
            make_box(
                f"Whirlibase_OakPlank_{idx}",
                size=(0.058, plank_len, 0.018),
                location=(px, 0.0, 0.212),
                material=pal["timber"],
                bevel_width=0.003,
            )
        )

    # Concentric golden brass landing rings + rivet circle
    objs.append(
        make_torus(
            "Whirlibase_OuterBrassRing",
            major_r=0.335,
            minor_r=0.020,
            major_segs=32,
            minor_segs=8,
            location=(0.0, 0.0, 0.214),
            material=pal["bronze"],
        )
    )
    objs.append(
        make_torus(
            "Whirlibase_InnerBrassRing",
            major_r=0.175,
            minor_r=0.016,
            major_segs=24,
            minor_segs=8,
            location=(0.0, 0.0, 0.222),
            material=pal["bronze"],
        )
    )
    objs.extend(
        make_rivet_ring(
            "Whirlibase_Deck",
            radius=0.31,
            z=0.224,
            count=16,
            rivet_r=0.010,
            material=pal["bronze"],
        )
    )

    # Glowing azure cross landing lights (4 radial bars between inner & outer rings) + central compass gem
    for i in range(4):
        ang = math.radians(i * 90.0)
        objs.append(
            make_box(
                f"Whirlibase_CrossLight_{i}",
                size=(0.038, 0.115, 0.020),
                location=(0.245 * math.cos(ang), 0.245 * math.sin(ang), 0.222),
                material=pal["azure"],
                bevel_width=0.002,
                rotation=(0.0, 0.0, ang + math.pi * 0.5),
            )
        )
    objs.append(
        make_crystal_prism(
            "Whirlibase_CenterCore",
            radius=0.072,
            height=0.044,
            sides=8,
            material=pal["azure"],
            location=(0.0, 0.0, 0.226),
            body_ratio=0.40,
        )
    )

    # 4 articulated brass mooring clamps at cardinal sides
    for i in range(4):
        ang = math.radians(i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(
            make_box(
                f"Whirlibase_ClampMount_{i}",
                size=(0.082, 0.105, 0.088),
                location=(0.35 * ca, 0.35 * sa, 0.222),
                material=pal["steel"],
                bevel_width=0.006,
                rotation=(0.0, 0.0, ang),
            )
        )
        objs.append(
            make_swept_beam(
                f"Whirlibase_ClampJaw_{i}",
                points=[
                    (0.37 * ca, 0.37 * sa, 0.235),
                    (0.36 * ca, 0.36 * sa, 0.335),
                    (0.28 * ca, 0.28 * sa, 0.365),
                    (0.23 * ca, 0.23 * sa, 0.315),
                ],
                widths=[0.052, 0.048, 0.040, 0.030],
                thicks=[0.046, 0.040, 0.032, 0.024],
                material=pal["bronze"],
                bevel_width=0.003,
            )
        )

    # 4 slender oak-timber wind-vane beacon posts at diagonal corners
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ca, sa = math.cos(ang), math.sin(ang)
        mx, my = 0.385 * ca, 0.385 * sa
        objs.append(
            make_cyl(
                f"Whirlibase_PostCollar_{i}",
                vertices=8,
                radius=0.042,
                depth=0.12,
                location=(mx, my, 0.17),
                material=pal["bronze"],
                bevel_width=0.005,
            )
        )
        objs.append(
            make_cyl(
                f"Whirlibase_TimberPost_{i}",
                vertices=8,
                radius=0.024,
                depth=0.30,
                location=(mx, my, 0.35),
                material=pal["timber"],
                bevel_width=0.003,
            )
        )
        # Cream canvas / brass wind-vane pennant
        objs.append(
            make_box(
                f"Whirlibase_VaneArm_{i}",
                size=(0.072, 0.010, 0.046),
                location=(mx + 0.028 * ca, my + 0.028 * sa, 0.435),
                material=pal["canvas"],
                bevel_width=0.002,
                rotation=(0.0, 0.0, ang),
            )
        )
        objs.append(
            make_crystal_prism(
                f"Whirlibase_Beacon_{i}",
                radius=0.036,
                height=0.095,
                sides=6,
                material=pal["azure"],
                location=(mx, my, 0.515),
            )
        )

    return objs


# ---------------------------------------------------------------------------
# 8. sun_blocker.glb — Sun Blocker Bastion
# ---------------------------------------------------------------------------
def build_sun_blocker(pal: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    """Thick imposing curved warm sandstone bastion shield wall with heavy buttress feet and a GIANT radiant gilded-gold Sun-Face / sunburst relief across its entire front face."""
    objs: list[bpy.types.Object] = []

    # Curved thick warm sandstone bastion shield wall facing +Y
    bm_wall = bmesh.new()
    arc_segs = 14
    z_levels = [
        (0.00, 0.25, -0.17),
        (0.14, 0.24, -0.15),
        (0.50, 0.20, -0.11),
        (0.88, 0.16, -0.08),
        (0.96, 0.17, -0.09),
    ]
    half_angle = math.radians(48.0)
    arc_radius = 0.50
    arc_cy = -0.28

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
            arch_z = zv + (0.060 * math.sin(t * math.pi) if iz >= 3 else 0.0)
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

    objs.append(make_bmesh_part("Blocker_ShieldWall", bm_wall, pal["stone"], bevel_width=0.007, smooth_angle_deg=26.0))

    # Heavy sandstone buttress feet & bronze ground clamps
    buttress_specs = [
        ("FrontL", -0.35, 0.25, -0.31, 0.14),
        ("FrontR", 0.35, 0.25, 0.31, 0.14),
        ("RearL", -0.23, -0.28, -0.18, -0.06),
        ("RearR", 0.23, -0.28, 0.18, -0.06),
        ("RearMid", 0.0, -0.33, 0.0, -0.06),
    ]
    for tag, x0, y0, x1, y1 in buttress_specs:
        objs.append(
            make_swept_beam(
                f"Blocker_Buttress_{tag}",
                points=[
                    (x0, y0, 0.04),
                    ((x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.28),
                    (x1, y1, 0.60),
                ],
                widths=[0.115, 0.092, 0.072],
                thicks=[0.125, 0.098, 0.072],
                material=pal["stone"],
                bevel_width=0.006,
            )
        )
        objs.append(
            make_box(
                f"Blocker_FootClamp_{tag}",
                size=(0.135, 0.125, 0.055),
                location=(x0, y0, 0.032),
                material=pal["bronze"],
                bevel_width=0.005,
            )
        )

    # GIANT radiant gilded-gold Sun-Face / sunburst relief across entire front face!
    hub = Vector((0.0, 0.268, 0.51))
    # Large sculpted bronze solar disk medallion
    objs.append(
        make_cyl(
            "Blocker_SunFaceDisk",
            vertices=24,
            radius=0.165,
            depth=0.055,
            location=tuple(hub),
            material=pal["bronze"],
            bevel_width=0.008,
            rotation=(math.radians(82.0), 0.0, 0.0),
        )
    )
    objs.append(
        make_torus(
            "Blocker_SunFaceOuterRing",
            major_r=0.168,
            minor_r=0.024,
            major_segs=24,
            minor_segs=8,
            location=(hub.x, hub.y + 0.012, hub.z),
            material=pal["bronze"],
            rotation=(math.radians(82.0), 0.0, 0.0),
        )
    )
    # Sculpted Sun-Face brow, nose ridge, and cheek plates on the bronze medallion
    objs.append(
        make_box(
            "Blocker_SunBrow",
            size=(0.140, 0.036, 0.030),
            location=(0.0, hub.y + 0.038, hub.z + 0.058),
            material=pal["bronze"],
            bevel_width=0.004,
        )
    )
    objs.append(
        make_box(
            "Blocker_SunNose",
            size=(0.034, 0.040, 0.075),
            location=(0.0, hub.y + 0.044, hub.z + 0.012),
            material=pal["bronze"],
            bevel_width=0.004,
        )
    )

    # Blazing golden core jewel centered on the Sun-Face medallion
    objs.append(
        make_crystal_prism(
            "Blocker_SolarCoreGem",
            radius=0.082,
            height=0.080,
            sides=8,
            material=pal["gold"],
            location=(0.0, hub.y + 0.028, hub.z - 0.010),
            rotation=(math.radians(82.0), 0.0, 0.0),
            body_ratio=0.45,
        )
    )

    # 12 bold, thick gilded-bronze sunburst rays radiating across the curved front wall
    for i in range(12):
        deg = -150.0 + i * 30.0
        rad = math.radians(deg)
        is_major = (i % 2 == 0)
        ray_len = 0.375 if is_major else 0.315
        tx = math.sin(rad) * ray_len
        tz = math.cos(rad) * ray_len
        # Follow curvature of the front sandstone wall cleanly without clipping
        ty = -0.052 * (tx * tx / 0.14)
        p0 = (hub.x + tx * 0.36, hub.y + ty * 0.35 + 0.008, hub.z + tz * 0.36)
        p1 = (hub.x + tx * 0.72, hub.y + ty * 0.70 - 0.006, hub.z + tz * 0.72)
        p2 = (hub.x + tx, hub.y + ty - 0.018, hub.z + tz)
        w0 = 0.052 if is_major else 0.038
        objs.append(
            make_swept_beam(
                f"Blocker_SunRay_{i}",
                points=[p0, p1, p2],
                widths=[w0, w0 * 0.72, 0.015],
                thicks=[0.040, 0.030, 0.015],
                material=pal["bronze"],
                bevel_width=0.002,
            )
        )

    # Curved bronze parapet coping & steel ward finials along top ridge
    objs.append(
        make_swept_beam(
            "Blocker_ParapetTrim",
            points=[
                (-0.37, 0.05, 0.95),
                (-0.20, 0.19, 1.00),
                (0.0, 0.23, 1.02),
                (0.20, 0.19, 1.00),
                (0.37, 0.05, 0.95),
            ],
            widths=[0.046] * 5,
            thicks=[0.038] * 5,
            material=pal["bronze"],
            bevel_width=0.0,
        )
    )
    for i in range(5):
        t = i / 4.0
        ang = math.pi * 0.5 - math.radians(38.0) + t * math.radians(76.0)
        sx = 0.48 * math.cos(ang)
        sy = arc_cy + 0.48 * math.sin(ang)
        sz = 0.96 + 0.055 * math.sin(t * math.pi)
        spike_h = 0.105 if i in (1, 2, 3) else 0.085
        objs.append(
            make_cone(
                f"Blocker_ParapetFinial_{i}",
                vertices=4,
                radius1=0.028,
                radius2=0.004,
                depth=spike_h,
                location=(sx, sy, sz + spike_h * 0.42),
                material=pal["bronze"],
                bevel_width=0.002,
                rotation=(0.0, 0.0, math.radians(45.0)),
            )
        )

    # Rear bronze horizontal brace band
    objs.append(
        make_swept_beam(
            "Blocker_RearBrace",
            points=[
                (-0.30, -0.05, 0.58),
                (-0.15, -0.02, 0.58),
                (0.0, -0.01, 0.58),
                (0.15, -0.02, 0.58),
                (0.30, -0.05, 0.58),
            ],
            widths=[0.044] * 5,
            thicks=[0.036] * 5,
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
    joined.data.calc_loop_triangles()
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
    """Render a 1600x900 4x2 3/4 isometric studio lineup with bright sunlit sky-blue backdrop."""
    clear_scene()
    scene = bpy.context.scene
    configure_render_engine(scene)
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.78

    # Bright sunlit studio sky-blue world backdrop
    world = bpy.data.worlds.new("StudioSkyWorld")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.36, 0.64, 0.94, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    # Bright sunlit sky-blue matte studio floor + slate-stone plinth discs
    floor_mat = make_material("StudioFloorMat", (0.48, 0.70, 0.94, 1.0), roughness=0.92)
    bpy.ops.mesh.primitive_plane_add(size=26.0, location=(0.0, 0.0, -0.04))
    floor = bpy.context.active_object
    floor.data.materials.append(floor_mat)

    plinth_mat = make_material("StudioPlinthMat", (0.30, 0.36, 0.44, 1.0), roughness=0.72)

    # Front-3/4 isometric camera from (+X, +Y, +Z) so forward (+Y) turrets face viewer
    cam_pos_dir = Vector((0.62, 0.78, 0.72)).normalized()
    horiz_dir = Vector((cam_pos_dir.x, cam_pos_dir.y, 0.0)).normalized()
    cam_right = Vector((-horiz_dir.y, horiz_dir.x, 0.0))
    cam_up_xy = horiz_dir
    cols = (-2.30, -0.77, 0.77, 2.30)
    rows = (1.32, -1.28)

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

    # Bright sunlit studio three-point lighting
    key_d = bpy.data.lights.new("KeySun", type="SUN")
    key_d.energy = 3.1
    key_d.color = (1.0, 0.95, 0.86)
    key_d.angle = math.radians(4.5)
    key = bpy.data.objects.new("KeySun", key_d)
    scene.collection.objects.link(key)
    key.rotation_euler = (math.radians(-42.0), math.radians(18.0), math.radians(140.0))

    fill_d = bpy.data.lights.new("FillArea", type="AREA")
    fill_d.energy = 190.0
    fill_d.size = 6.5
    fill_d.color = (0.78, 0.90, 1.0)
    fill = bpy.data.objects.new("FillArea", fill_d)
    scene.collection.objects.link(fill)
    fill.location = (-3.5, 4.5, 4.2)
    fill.rotation_euler = (Vector((0.0, 0.0, 0.5)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    rim_d = bpy.data.lights.new("RimArea", type="AREA")
    rim_d.energy = 260.0
    rim_d.size = 6.0
    rim_d.color = (1.0, 0.94, 0.84)
    rim = bpy.data.objects.new("RimArea", rim_d)
    scene.collection.objects.link(rim)
    rim.location = (-2.0, -5.8, 4.4)
    rim.rotation_euler = (Vector((0.0, 0.0, 0.6)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    # 3/4 isometric orthographic camera aligned to grid axes
    cam_d = bpy.data.cameras.new("LineupCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 6.65
    cam = bpy.data.objects.new("LineupCam", cam_d)
    scene.collection.objects.link(cam)
    cam_target = Vector((0.0, 0.0, 0.62))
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
    ("turret_wind.glb", 0.90, build_turret_wind),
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
