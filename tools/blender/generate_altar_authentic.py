#!/usr/bin/env python3
"""Generate an authentic sunlit Mesoamerican 5-pillar Sacrificial Altar GLB in Blender (bpy).

Sculpts a stepped warm travertine sandstone ziggurat dais with 4 cardinal staircases,
a raised dark basalt-iron sacrificial slab with hammered bronze corner clasps and a glowing
golden solar sacrifice ring, and 5 slender carved rune obelisk pillars (72 deg apart) crowned
with bronze storm rings and faceted golden energy crystals matching SacrificeSystem.

Output:
  godot/assets/models/altar.glb

Usage:
  blender --background --python tools/blender/generate_altar_authentic.py
"""

from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = REPO_ROOT / "godot" / "assets" / "models" / "altar.glb"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.65,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission_color is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def add_mesh_object(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, smooth: bool = False) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_beveled_box(
    bm: bmesh.types.BMesh,
    size_xyz: tuple[float, float, float],
    loc_xyz: tuple[float, float, float],
    rot_z: float = 0.0,
    bevel_width: float = 0.012,
    bevel_segments: int = 2,
) -> None:
    tf = Matrix.Translation(loc_xyz) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((*size_xyz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=tf)
    edges = list({e for v in res["verts"] for e in v.link_edges})
    if bevel_width > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_width, segments=bevel_segments, affect="EDGES", clamp_overlap=True)


def add_beveled_cylinder(
    bm: bmesh.types.BMesh,
    radius1: float,
    radius2: float,
    depth: float,
    segments: int,
    loc_xyz: tuple[float, float, float],
    rot_z: float = 0.0,
    bevel_width: float = 0.010,
) -> None:
    tf = Matrix.Translation(loc_xyz) @ Matrix.Rotation(rot_z, 4, "Z")
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=tf,
    )
    edges = list({e for v in res["verts"] for e in v.link_edges})
    if bevel_width > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_width, segments=2, affect="EDGES", clamp_overlap=True)


def add_torus_ring(
    bm: bmesh.types.BMesh,
    major_r: float,
    minor_r: float,
    center_xyz: tuple[float, float, float],
    major_seg: int = 28,
    minor_seg: int = 10,
) -> None:
    cx, cy, cz = center_xyz
    rings = []
    for i in range(major_seg):
        theta = (i / major_seg) * math.tau
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_seg):
            phi = (j / minor_seg) * math.tau
            r = major_r + minor_r * math.cos(phi)
            z = cz + minor_r * math.sin(phi)
            ring.append(bm.verts.new((cx + r * ct, cy + r * st, z)))
        rings.append(ring)
    for i in range(major_seg):
        inext = (i + 1) % major_seg
        for j in range(minor_seg):
            jnext = (j + 1) % minor_seg
            bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))


def add_faceted_crystal(
    bm: bmesh.types.BMesh,
    radius: float,
    body_h: float,
    tip_h: float,
    sides: int,
    loc_xyz: tuple[float, float, float],
) -> None:
    tf = Matrix.Translation(loc_xyz)
    ring_bot = []
    ring_mid = []
    for i in range(sides):
        a = (i / sides) * math.tau
        ring_bot.append(bm.verts.new(tf @ Vector((math.cos(a) * radius * 0.72, math.sin(a) * radius * 0.72, 0.0))))
        ring_mid.append(bm.verts.new(tf @ Vector((math.cos(a) * radius, math.sin(a) * radius, body_h))))
    v_tip = bm.verts.new(tf @ Vector((0.0, 0.0, body_h + tip_h)))
    v_bot = bm.verts.new(tf @ Vector((0.0, 0.0, -0.02)))
    for i in range(sides):
        inext = (i + 1) % sides
        bm.faces.new((ring_bot[i], ring_bot[inext], ring_mid[inext], ring_mid[i]))
        bm.faces.new((ring_mid[i], ring_mid[inext], v_tip))
        bm.faces.new((ring_bot[inext], ring_bot[i], v_bot))


def build_altar() -> list[bpy.types.Object]:
    mat_stone = make_material("Mat_AltarRuneStone", (0.76, 0.64, 0.48, 1.0), metallic=0.0, roughness=0.76)
    mat_dark = make_material("Mat_StormSteel", (0.22, 0.24, 0.27, 1.0), metallic=0.45, roughness=0.48)
    mat_bronze = make_material("Mat_GothicBronze", (0.78, 0.58, 0.24, 1.0), metallic=0.88, roughness=0.30)
    mat_gold_glow = make_material(
        "Mat_Crystal_Gold",
        (1.0, 0.80, 0.22, 1.0),
        metallic=0.10,
        roughness=0.16,
        emission_color=(1.0, 0.76, 0.18, 1.0),
        emission_strength=2.6,
    )

    bm_stone = bmesh.new()
    bm_dark = bmesh.new()
    bm_bronze = bmesh.new()
    bm_glow = bmesh.new()

    # 1. Three bevelled stepped Mesoamerican ziggurat tiers
    add_beveled_cylinder(bm_stone, 0.485, 0.465, 0.11, 8, (0.0, 0.0, 0.055), rot_z=math.pi / 8.0, bevel_width=0.012)
    add_beveled_cylinder(bm_stone, 0.425, 0.405, 0.10, 8, (0.0, 0.0, 0.155), rot_z=math.pi / 8.0, bevel_width=0.012)
    add_beveled_cylinder(bm_stone, 0.360, 0.345, 0.09, 8, (0.0, 0.0, 0.245), rot_z=math.pi / 8.0, bevel_width=0.010)

    # 2. Four cardinal stepped staircases with low balustrades
    for i in range(4):
        ang = i * (math.pi / 2.0)
        rot = Matrix.Rotation(ang, 4, "Z")
        for s_idx, (dist, z_top, step_h, width) in enumerate(
            (
                (0.455, 0.075, 0.075, 0.19),
                (0.405, 0.145, 0.070, 0.18),
                (0.355, 0.215, 0.070, 0.17),
            )
        ):
            pos = rot @ Vector((dist, 0.0, z_top - step_h * 0.5))
            add_beveled_box(bm_stone, (0.095, width, step_h), (pos.x, pos.y, pos.z), rot_z=ang, bevel_width=0.006, bevel_segments=1)
        # Side cheek rails
        for side in (-1.0, 1.0):
            rail_pos = rot @ Vector((0.395, side * 0.112, 0.155))
            tf = Matrix.Translation(rail_pos) @ rot @ Matrix.Rotation(math.radians(28.0), 4, "Y") @ Matrix.Diagonal((0.22, 0.036, 0.09, 1.0))
            res = bmesh.ops.create_cube(bm_stone, size=1.0, matrix=tf)
            edges = list({e for v in res["verts"] for e in v.link_edges})
            bmesh.ops.bevel(bm_stone, geom=edges, offset=0.005, segments=1, affect="EDGES", clamp_overlap=True)

    # 3. Central sacrificial slab pedestal & dark basalt-iron altar table
    add_beveled_box(bm_stone, (0.31, 0.25, 0.14), (0.0, 0.0, 0.355), bevel_width=0.012)
    add_beveled_box(bm_dark, (0.36, 0.29, 0.068), (0.0, 0.0, 0.455), bevel_width=0.010)
    # Bronze corner clasps and inlaid rim on the sacrifice table
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_beveled_box(bm_bronze, (0.056, 0.056, 0.082), (sx * 0.165, sy * 0.130, 0.455), bevel_width=0.005, bevel_segments=1)
    add_torus_ring(bm_bronze, major_r=0.115, minor_r=0.012, center_xyz=(0.0, 0.0, 0.492), major_seg=28, minor_seg=8)
    # Glowing golden solar sacrifice rune circle
    add_torus_ring(bm_glow, major_r=0.086, minor_r=0.011, center_xyz=(0.0, 0.0, 0.494), major_seg=28, minor_seg=8)
    add_beveled_cylinder(bm_glow, 0.028, 0.022, 0.018, 12, (0.0, 0.0, 0.495), bevel_width=0.002)

    # Subtle bronze band encircling tier 2
    add_torus_ring(bm_bronze, major_r=0.398, minor_r=0.011, center_xyz=(0.0, 0.0, 0.205), major_seg=36, minor_seg=8)

    # 4. Five slender carved sandstone-and-bronze rune obelisk pillars (72 deg apart)
    pillar_radius = 0.312
    for i in range(5):
        ang = math.radians(18.0 + i * 72.0)
        px = math.cos(ang) * pillar_radius
        py = math.sin(ang) * pillar_radius
        # Stepped pedestal foot resting cleanly on tier 3 (z=0.29)
        add_beveled_cylinder(bm_stone, 0.068, 0.058, 0.065, 6, (px, py, 0.305), rot_z=ang, bevel_width=0.006)
        # Tapered hexagonal carved obelisk shaft
        add_beveled_cylinder(bm_stone, 0.050, 0.036, 0.56, 6, (px, py, 0.610), rot_z=ang, bevel_width=0.006)
        # Twin hammered bronze storm collar rings + crown cradle
        add_torus_ring(bm_bronze, major_r=0.049, minor_r=0.010, center_xyz=(px, py, 0.48), major_seg=18, minor_seg=8)
        add_torus_ring(bm_bronze, major_r=0.042, minor_r=0.010, center_xyz=(px, py, 0.77), major_seg=18, minor_seg=8)
        add_beveled_cylinder(bm_bronze, 0.042, 0.054, 0.045, 6, (px, py, 0.905), rot_z=ang, bevel_width=0.005)
        # Faceted glowing golden energy crystal finial (~1.12m total height)
        add_faceted_crystal(bm_glow, radius=0.038, body_h=0.115, tip_h=0.082, sides=6, loc_xyz=(px, py, 0.925))

        # Low stone connecting arch rail linking adjacent pillars subtly at mid-tier
        next_ang = math.radians(18.0 + ((i + 1) % 5) * 72.0)
        nx = math.cos(next_ang) * pillar_radius
        ny = math.sin(next_ang) * pillar_radius
        mx, my = (px + nx) * 0.5, (py + ny) * 0.5
        span = math.hypot(nx - px, ny - py)
        dir_ang = math.atan2(ny - py, nx - px)
        add_beveled_box(bm_bronze, (span - 0.06, 0.016, 0.016), (mx, my, 0.48), rot_z=dir_ang, bevel_width=0.002, bevel_segments=1)

    return [
        add_mesh_object("AltarStoneDais", bm_stone, mat_stone, smooth=False),
        add_mesh_object("AltarBasaltSlab", bm_dark, mat_dark, smooth=False),
        add_mesh_object("AltarBronzeWork", bm_bronze, mat_bronze, smooth=True),
        add_mesh_object("AltarGoldenRunes", bm_glow, mat_gold_glow, smooth=False),
    ]


def ground_and_unwrap(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for obj in objs:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    min_z = min(zs)
    for obj in objs:
        obj.location += Vector((-cx, -cy, -min_z))

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    for obj in objs:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for obj in objs:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def main() -> None:
    clear_scene()
    objs = build_altar()
    bb_min, bb_max = ground_and_unwrap(objs)
    size = bb_max - bb_min

    # Ensure footprint <= 0.96m and grounded min_z = 0.0
    fp = max(size.x, size.y, 1e-4)
    if fp > 0.96:
        s = 0.95 / fp
        for obj in objs:
            obj.scale = Vector((s, s, s))
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objs:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bb_min, bb_max = ground_and_unwrap(objs)
        size = bb_max - bb_min

    verts = 0
    tris = 0
    for obj in objs:
        obj.data.calc_loop_triangles()
        verts += len(obj.data.vertices)
        tris += len(obj.data.loop_triangles)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_PATH),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print(
        f"[altar] OK altar.glb: verts={verts} tris={tris} "
        f"size=({size.x:.3f}x{size.y:.3f}x{size.z:.3f}m) min_z={bb_min.z:.4f} "
        f"file={OUT_PATH.stat().st_size / 1024:.1f} KiB"
    )


if __name__ == "__main__":
    main()
