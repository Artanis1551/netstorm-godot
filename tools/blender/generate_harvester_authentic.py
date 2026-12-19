#!/usr/bin/env python3
"""Generate an authentic high-detail Storm Crystal Harvester GLB in Blender (bpy).

Sculpts a stepped warm sandstone pedestal base with 4 corner stone feet, carved oak-timber
lotus cradle petals bound by two hammered antique bronze riveted collector rings, and 7 tall
faceted glowing turquoise Storm Crystal spires erupting from the center nest.

Output:
  godot/assets/models/unit_harvester.glb

Usage:
  blender --background --python tools/blender/generate_harvester_authentic.py
"""

from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = REPO_ROOT / "godot" / "assets" / "models" / "unit_harvester.glb"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.55,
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


def add_beveled_cylinder(
    bm: bmesh.types.BMesh,
    radius1: float,
    radius2: float,
    depth: float,
    segments: int,
    z_center: float,
    bevel_width: float = 0.012,
    rot_z: float = 0.0,
) -> None:
    mat = Matrix.Translation((0.0, 0.0, z_center)) @ Matrix.Rotation(rot_z, 4, "Z")
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=mat,
    )
    verts = res["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_width > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_width,
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )


def build_base_stone(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    # Lower stepped octagonal plinth
    add_beveled_cylinder(bm, 0.285, 0.265, 0.075, 8, 0.055, bevel_width=0.010, rot_z=math.pi / 8.0)
    # Upper stepped octagonal dais
    add_beveled_cylinder(bm, 0.240, 0.220, 0.068, 8, 0.120, bevel_width=0.010, rot_z=math.pi / 8.0)
    # Inner carved bowl rim
    add_beveled_cylinder(bm, 0.205, 0.175, 0.045, 12, 0.170, bevel_width=0.008)

    # 4 corner carved stone feet grounding cleanly at z = 0.0
    for i in range(4):
        angle = math.radians(45.0 + i * 90.0)
        fx = math.cos(angle) * 0.215
        fy = math.sin(angle) * 0.215
        rot = Matrix.Rotation(angle, 4, "Z")
        tf = Matrix.Translation((fx, fy, 0.042)) @ rot
        res = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=6,
            radius1=0.058,
            radius2=0.044,
            depth=0.084,
            matrix=tf,
        )
        edges = list({e for v in res["verts"] for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=0.007, segments=2, affect="EDGES", clamp_overlap=True)

    return add_mesh_object("HarvesterBaseStone", bm, mat, smooth=False)


def build_oak_petals(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    petal_count = 10
    for i in range(petal_count):
        ang = (i / petal_count) * math.tau
        is_major = i % 2 == 0
        height = 0.34 if is_major else 0.27
        base_r = 0.145 if is_major else 0.155
        tip_r = 0.255 if is_major else 0.238
        width_b = 0.048 if is_major else 0.040
        width_m = 0.068 if is_major else 0.056
        thick = 0.022 if is_major else 0.018

        rings = []
        steps = 6
        for s in range(steps):
            t = s / (steps - 1)
            r = base_r + (tip_r - base_r) * (t ** 1.18)
            z = 0.145 + height * (t ** 0.90)
            w = width_b * (1.0 - t) + width_m * math.sin(t * math.pi) * 0.92 + 0.008 * (1.0 - t)
            if s == steps - 1:
                w = 0.006
            tk = thick * (1.0 - 0.55 * t)
            pts_local = [
                Vector((r - tk * 0.5, -w, z)),
                Vector((r + tk * 0.5, -w * 0.72, z)),
                Vector((r + tk * 0.75, 0.0, z)),
                Vector((r + tk * 0.5, w * 0.72, z)),
                Vector((r - tk * 0.5, w, z)),
                Vector((r - tk * 0.72, 0.0, z)),
            ]
            rot = Matrix.Rotation(ang, 4, "Z")
            ring = [bm.verts.new(rot @ p) for p in pts_local]
            rings.append(ring)

        n = len(rings[0])
        for s in range(steps - 1):
            r0, r1 = rings[s], rings[s + 1]
            for j in range(n):
                jn = (j + 1) % n
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
        bm.faces.new(tuple(reversed(rings[0])))
        bm.faces.new(tuple(rings[-1]))

    return add_mesh_object("HarvesterOakCradle", bm, mat, smooth=True)


def add_torus_ring(
    bm: bmesh.types.BMesh,
    major_r: float,
    minor_r: float,
    z_center: float,
    major_seg: int = 32,
    minor_seg: int = 10,
) -> None:
    rings = []
    for i in range(major_seg):
        theta = (i / major_seg) * math.tau
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_seg):
            phi = (j / minor_seg) * math.tau
            r = major_r + minor_r * math.cos(phi)
            z = z_center + minor_r * math.sin(phi)
            ring.append(bm.verts.new((r * ct, r * st, z)))
        rings.append(ring)
    for i in range(major_seg):
        inext = (i + 1) % major_seg
        for j in range(minor_seg):
            jnext = (j + 1) % minor_seg
            bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))


def build_bronze_rings(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    # Lower binding ring + rivets
    add_torus_ring(bm, major_r=0.196, minor_r=0.017, z_center=0.228, major_seg=36, minor_seg=10)
    # Upper collector ring + rivets
    add_torus_ring(bm, major_r=0.236, minor_r=0.015, z_center=0.332, major_seg=36, minor_seg=10)
    # Decorative base band
    add_torus_ring(bm, major_r=0.238, minor_r=0.010, z_center=0.145, major_seg=32, minor_seg=8)

    for z_ring, r_ring, count in ((0.228, 0.211, 12), (0.332, 0.249, 10)):
        for i in range(count):
            ang = (i / count) * math.tau
            tf = Matrix.Translation((math.cos(ang) * r_ring, math.sin(ang) * r_ring, z_ring))
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.012, matrix=tf)

    # 4 curved bronze stabilizing claw brackets reaching from base up to lower ring
    for i in range(4):
        ang = math.radians(i * 90.0)
        rot = Matrix.Rotation(ang, 4, "Z")
        tf = rot @ Matrix.Translation((0.205, 0.0, 0.175)) @ Matrix.Rotation(math.radians(-18.0), 4, "Y")
        bmesh.ops.create_cube(bm, size=1.0, matrix=tf @ Matrix.Diagonal((0.028, 0.036, 0.125, 1.0)))

    return add_mesh_object("HarvesterBronzeRings", bm, mat, smooth=True)


def add_faceted_crystal(
    bm: bmesh.types.BMesh,
    radius: float,
    body_h: float,
    tip_h: float,
    sides: int,
    location: tuple[float, float, float],
    rot_deg: tuple[float, float, float],
) -> None:
    rot = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix().to_4x4()
    tf = Matrix.Translation(location) @ rot

    # Base ring slightly wider, mid-shoulder slightly narrower, sharp faceted tip
    ring_bot = []
    ring_mid = []
    for i in range(sides):
        a = (i / sides) * math.tau
        rad_jit = 0.90 + 0.18 * ((i * 37) % 5) / 4.0
        rb = radius * rad_jit
        rm = radius * 0.88 * rad_jit
        ring_bot.append(bm.verts.new(tf @ Vector((math.cos(a) * rb, math.sin(a) * rb, 0.0))))
        ring_mid.append(bm.verts.new(tf @ Vector((math.cos(a) * rm, math.sin(a) * rm, body_h))))
    v_tip = bm.verts.new(tf @ Vector((0.0, 0.0, body_h + tip_h)))
    v_bot = bm.verts.new(tf @ Vector((0.0, 0.0, -0.02)))

    for i in range(sides):
        inext = (i + 1) % sides
        bm.faces.new((ring_bot[i], ring_bot[inext], ring_mid[inext], ring_mid[i]))
        bm.faces.new((ring_mid[i], ring_mid[inext], v_tip))
        bm.faces.new((ring_bot[inext], ring_bot[i], v_bot))


def build_crystals(mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    # 7 tall faceted glowing turquoise Storm Crystal spires erupting from the center nest
    specs = [
        # (radius, body_h, tip_h, sides, location, rot_deg)
        (0.082, 0.42, 0.18, 6, (0.000, 0.000, 0.18), (2.0, -3.0, 12.0)),     # Tall hero center spire
        (0.056, 0.30, 0.14, 6, (0.095, 0.045, 0.18), (12.0, 18.0, 28.0)),
        (0.052, 0.27, 0.13, 6, (-0.098, 0.032, 0.18), (8.0, -21.0, 74.0)),
        (0.048, 0.25, 0.12, 6, (0.032, -0.096, 0.18), (-20.0, 9.0, 125.0)),
        (0.046, 0.22, 0.11, 5, (-0.068, -0.072, 0.18), (-16.0, -16.0, 210.0)),
        (0.042, 0.20, 0.10, 5, (0.074, -0.062, 0.18), (-13.0, 22.0, 310.0)),
        (0.044, 0.23, 0.11, 6, (-0.015, 0.098, 0.18), (21.0, -4.0, 48.0)),
    ]
    for radius, body_h, tip_h, sides, loc, rot in specs:
        add_faceted_crystal(bm, radius, body_h, tip_h, sides, loc, rot)
    return add_mesh_object("HarvesterStormCrystals", bm, mat, smooth=False)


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

    # Smart UV unwrap per object for crisp PBR tiling in Godot/Cycles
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
    mat_stone = make_material("Mat_AltarRuneStone", (0.76, 0.65, 0.49, 1.0), metallic=0.0, roughness=0.76)
    mat_oak = make_material("Mat_TimberOak", (0.43, 0.27, 0.14, 1.0), metallic=0.0, roughness=0.68)
    mat_bronze = make_material("Mat_GothicBronze", (0.76, 0.56, 0.25, 1.0), metallic=0.86, roughness=0.34)
    mat_crystal = make_material(
        "Mat_Crystal_Cyan",
        (0.16, 0.86, 0.96, 1.0),
        metallic=0.10,
        roughness=0.16,
        emission_color=(0.12, 0.88, 1.0, 1.0),
        emission_strength=2.6,
    )

    objs = [
        build_base_stone(mat_stone),
        build_oak_petals(mat_oak),
        build_bronze_rings(mat_bronze),
        build_crystals(mat_crystal),
    ]
    bb_min, bb_max = ground_and_unwrap(objs)
    size = bb_max - bb_min

    # Scale gently if needed so footprint <= 0.64m and height ~0.78m
    fp = max(size.x, size.y, 1e-4)
    if fp > 0.64 or size.z > 0.80:
        s = min(0.64 / fp, 0.78 / size.z)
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
        f"[harvester] OK unit_harvester.glb: verts={verts} tris={tris} "
        f"size=({size.x:.3f}x{size.y:.3f}x{size.z:.3f}m) min_z={bb_min.z:.4f} "
        f"file={OUT_PATH.stat().st_size / 1024:.1f} KiB"
    )


if __name__ == "__main__":
    main()
