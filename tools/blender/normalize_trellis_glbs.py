#!/usr/bin/env python3
"""Normalize, grid-snap, polish materials, and export all 8 Wave 1 TRELLIS hero GLBs.

Reads:  tools/trellis/raw_glbs/<name>.glb
Writes: godot/assets/models/<name>.glb
Render: docs/screenshots/12a_realistic_trellis_lineup.png (4x2 studio Cycles OPTIX sheet)

Usage:
  blender --background --python tools/blender/normalize_trellis_glbs.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "tools" / "trellis" / "raw_glbs"
OUT_DIR = REPO_ROOT / "godot" / "assets" / "models"
LINEUP_PATH = REPO_ROOT / "docs" / "screenshots" / "20a_netstorm_authentic_trellis_lineup.png"

# (name, target_max_footprint_m, target_max_height_m)
TARGETS: list[tuple[str, float, float]] = [
    ("temple", 0.98, 1.90),
    ("altar", 0.98, 1.32),
    ("sun_workshop", 0.96, 1.48),
    ("unit_high_priest", 0.60, 0.96),
    ("golem", 0.74, 0.94),
    ("unit_harvester", 0.64, 0.80),
    ("whirligig", 0.84, 0.54),
    ("sun_balloon", 1.08, 1.60),
]


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mesh_objects() -> list[bpy.types.Object]:
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and len(obj.data.vertices) > 0]


def compute_world_bbox(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for obj in objs:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def clamp_bsdf_roughness(objs: list[bpy.types.Object]) -> None:
    visited: set[int] = set()
    for obj in objs:
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None or id(mat) in visited or mat.node_tree is None:
                continue
            visited.add(id(mat))
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf is None:
                continue
            rough_in = bsdf.inputs.get("Roughness")
            if rough_in is not None and not rough_in.is_linked:
                if rough_in.default_value < 0.28:
                    rough_in.default_value = 0.42
            # Subtle specular balance for baked albedo stone/cloth/bronze models
            spec_in = bsdf.inputs.get("Specular IOR Level")
            if spec_in is not None and not spec_in.is_linked:
                spec_in.default_value = min(spec_in.default_value, 0.48)


def normalize_one(name: str, max_footprint: float, max_height: float) -> dict[str, object] | None:
    raw_path = RAW_DIR / f"{name}.glb"
    out_existing = OUT_DIR / f"{name}.glb"
    if not raw_path.is_file():
        if out_existing.is_file():
            print(f"[normalize_trellis] KEEP sculpted GLB: {out_existing}")
            return {"name": name, "path": str(out_existing), "tris": 0, "kb": out_existing.stat().st_size / 1024.0}
        print(f"[normalize_trellis] MISSING raw GLB: {raw_path}", file=sys.stderr)
        return None

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(raw_path))
    objs = get_mesh_objects()
    if not objs:
        print(f"[normalize_trellis] ERROR: No mesh objects in {raw_path}", file=sys.stderr)
        return None

    # Clear parent transforms safely while keeping world transform, then apply
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bb_min, bb_max = compute_world_bbox(objs)
    size = bb_max - bb_min
    footprint = max(size.x, size.y, 1e-4)
    height = max(size.z, 1e-4)
    scale_factor = min(max_footprint / footprint, max_height / height)

    center_x = (bb_min.x + bb_max.x) * 0.5
    center_y = (bb_min.y + bb_max.y) * 0.5
    min_z = bb_min.z

    for obj in objs:
        obj.location = Vector((-center_x, -center_y, -min_z))
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    for obj in objs:
        obj.scale = Vector((scale_factor, scale_factor, scale_factor))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Re-snap min_z cleanly to 0.0 after scale
    bb_min2, bb_max2 = compute_world_bbox(objs)
    cx2 = (bb_min2.x + bb_max2.x) * 0.5
    cy2 = (bb_min2.y + bb_max2.y) * 0.5
    for obj in objs:
        obj.location += Vector((-cx2, -cy2, -bb_min2.z))
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Surgical bmesh studio-plinth trimmer for grounded figures with baked base discs
    if name in ("unit_high_priest", "golem"):
        import bmesh
        from collections import defaultdict

        trimmed_faces = 0
        removed_verts = 0
        for obj in objs:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            mw = obj.matrix_world

            faces_to_del = []
            for f in bm.faces:
                ws = [mw @ v.co for v in f.verts]
                if name == "unit_high_priest":
                    if all(w.z < 0.075 for w in ws):
                        faces_to_del.append(f)
                else:
                    max_r = max(math.hypot(w.x, w.y) for w in ws)
                    if (
                        all(w.z < 0.036 for w in ws)
                        or (all(w.z < 0.060 for w in ws) and max_r > 0.21)
                        or (all(w.z < 0.042 for w in ws) and max_r > 0.16)
                    ):
                        faces_to_del.append(f)

            if faces_to_del:
                trimmed_faces += len(faces_to_del)
                bmesh.ops.delete(bm, geom=faces_to_del, context="FACES")

            # For golem, also strip disconnected studio-base pebbles/debris without welding UVs
            if name == "golem" and len(bm.faces) > 0:
                bm.faces.ensure_lookup_table()
                key_to_faces: dict[tuple[int, int, int], list[int]] = defaultdict(list)
                face_keys: list[list[tuple[int, int, int]]] = []
                face_max_z: list[float] = []
                for idx, f in enumerate(bm.faces):
                    keys = []
                    mz = -1e9
                    for v in f.verts:
                        w = mw @ v.co
                        if w.z > mz:
                            mz = w.z
                        k = (round(w.x * 500.0), round(w.y * 500.0), round(w.z * 500.0))
                        keys.append(k)
                        key_to_faces[k].append(idx)
                    face_keys.append(keys)
                    face_max_z.append(mz)

                visited_f = [False] * len(bm.faces)
                debris_faces = []
                for start_idx in range(len(bm.faces)):
                    if visited_f[start_idx]:
                        continue
                    stack = [start_idx]
                    visited_f[start_idx] = True
                    comp = []
                    comp_max_z = -1e9
                    while stack:
                        cur = stack.pop()
                        comp.append(cur)
                        if face_max_z[cur] > comp_max_z:
                            comp_max_z = face_max_z[cur]
                        for k in face_keys[cur]:
                            for nb in key_to_faces[k]:
                                if not visited_f[nb]:
                                    visited_f[nb] = True
                                    stack.append(nb)
                    if len(comp) < 1500 and comp_max_z < 0.15:
                        debris_faces.extend(bm.faces[i] for i in comp)

                if debris_faces:
                    trimmed_faces += len(debris_faces)
                    bmesh.ops.delete(bm, geom=debris_faces, context="FACES")

            orphan_verts = [v for v in bm.verts if not v.link_faces]
            if orphan_verts:
                removed_verts += len(orphan_verts)
                bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")

            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()

        bb_min3, bb_max3 = compute_world_bbox(objs)
        cx3 = (bb_min3.x + bb_max3.x) * 0.5
        cy3 = (bb_min3.y + bb_max3.y) * 0.5
        for obj in objs:
            obj.location += Vector((-cx3, -cy3, -bb_min3.z))
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
        bb_min2, bb_max2 = compute_world_bbox(objs)
        print(
            f"[normalize_trellis] Trimmed plinth on {name}: "
            f"faces={trimmed_faces}, orphan_verts={removed_verts}, new_min_z={bb_min2.z:.4f}"
        )

    # Attach sleek brass rotor cap + 4 thin crossed warm-oak-and-brass rotor blades to whirligig
    if name == "whirligig":
        import bmesh
        from mathutils import Matrix

        def _make_mat(mname: str, rgba: tuple[float, float, float, float], metallic: float, roughness: float):
            m = bpy.data.materials.new(mname)
            if bpy.app.version < (5, 0, 0):
                m.use_nodes = True
            b = m.node_tree.nodes.get("Principled BSDF")
            if b is not None:
                b.inputs["Base Color"].default_value = rgba
                b.inputs["Metallic"].default_value = metallic
                b.inputs["Roughness"].default_value = roughness
            return m

        mat_brass = _make_mat("WhirligigRotorBrass", (0.78, 0.58, 0.25, 1.0), 0.88, 0.30)
        mat_oak = _make_mat("WhirligigRotorOak", (0.44, 0.27, 0.14, 1.0), 0.05, 0.62)

        # Estimate mast horizontal center from vertices in the upper 18% of the model
        top_z_thresh = bb_max2.z - max(0.06, (bb_max2.z - bb_min2.z) * 0.18)
        top_pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices if (o.matrix_world @ v.co).z >= top_z_thresh]
        if top_pts:
            mast_x = sum(p.x for p in top_pts) / len(top_pts)
            mast_y = sum(p.y for p in top_pts) / len(top_pts)
        else:
            mast_x, mast_y = 0.0, 0.0
        rotor_z = bb_max2.z - 0.015

        bm_hub = bmesh.new()
        bmesh.ops.create_cone(
            bm_hub, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.038, radius2=0.026, depth=0.044,
            matrix=Matrix.Translation((mast_x, mast_y, rotor_z)),
        )
        # Small brass blade collars near hub
        for i in range(4):
            ang = i * (math.pi / 2.0) + math.radians(22.0)
            tf = Matrix.Translation((mast_x, mast_y, rotor_z + 0.002)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0.065, 0.0, 0.0)) @ Matrix.Diagonal((0.095, 0.024, 0.011, 1.0))
            bmesh.ops.create_cube(bm_hub, size=1.0, matrix=tf)
        bmesh.ops.recalc_face_normals(bm_hub, faces=bm_hub.faces)
        hub_mesh = bpy.data.meshes.new("WhirligigRotorHub")
        bm_hub.to_mesh(hub_mesh)
        bm_hub.free()
        hub_obj = bpy.data.objects.new("WhirligigRotorHub", hub_mesh)
        hub_obj.data.materials.append(mat_brass)
        bpy.context.scene.collection.objects.link(hub_obj)

        bm_blades = bmesh.new()
        blade_len = 0.38
        for i in range(4):
            ang = i * (math.pi / 2.0) + math.radians(22.0)
            tf = (
                Matrix.Translation((mast_x, mast_y, rotor_z + 0.002))
                @ Matrix.Rotation(ang, 4, "Z")
                @ Matrix.Translation((blade_len * 0.5 + 0.025, 0.0, 0.0))
                @ Matrix.Rotation(math.radians(6.0), 4, "X")
                @ Matrix.Diagonal((blade_len, 0.042, 0.008, 1.0))
            )
            bmesh.ops.create_cube(bm_blades, size=1.0, matrix=tf)
        bmesh.ops.recalc_face_normals(bm_blades, faces=bm_blades.faces)
        blades_mesh = bpy.data.meshes.new("WhirligigRotorBlades")
        bm_blades.to_mesh(blades_mesh)
        bm_blades.free()
        blades_obj = bpy.data.objects.new("WhirligigRotorBlades", blades_mesh)
        blades_obj.data.materials.append(mat_oak)
        bpy.context.scene.collection.objects.link(blades_obj)

        objs.extend([hub_obj, blades_obj])
        print(f"[normalize_trellis] Attached 4-blade overhead rotor to whirligig at ({mast_x:.3f}, {mast_y:.3f}, {rotor_z:.3f})")

    # Smooth shading & material roughness polish
    verts = 0
    tris = 0
    for obj in objs:
        mesh = obj.data
        if len(mesh.polygons) > 0:
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
            mesh.update()
        mesh.calc_loop_triangles()
        verts += len(mesh.vertices)
        tris += len(mesh.loop_triangles)
    clamp_bsdf_roughness(objs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{name}.glb"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)

    try:
        bpy.ops.export_scene.gltf(
            filepath=str(out_path),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_image_format="JPEG",
            export_jpeg_quality=90,
        )
    except TypeError:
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

    final_min, final_max = compute_world_bbox(objs)
    f_size = final_max - final_min
    kb = out_path.stat().st_size / 1024.0
    print(
        f"[normalize_trellis] OK {name}: verts={verts} tris={tris} "
        f"size=({f_size.x:.2f}x{f_size.y:.2f}x{f_size.z:.2f}m) min_z={final_min.z:.4f} file={kb:.1f} KiB"
    )
    return {"name": name, "path": str(out_path), "tris": tris, "kb": kb}


def configure_cycles_optix(scene: bpy.types.Scene) -> None:
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    if "CYCLES" in engines:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "GPU"
        scene.cycles.samples = 48
        scene.cycles.use_denoising = True
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for dev in prefs.devices:
                dev.use = True
        except Exception:
            scene.cycles.device = "CPU"


def render_lineup(exported: list[dict[str, object]]) -> None:
    clear_scene()
    scene = bpy.context.scene
    configure_cycles_optix(scene)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = "AgX"

    # Soft studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.34, 0.52, 0.74, 1.0)
        bg.inputs["Strength"].default_value = 1.15

    # Dark stone studio pedestals arranged in a 4x2 grid
    ped_mat = bpy.data.materials.new("PedestalMat")
    if bpy.app.version < (5, 0, 0):
        ped_mat.use_nodes = True
    bsdf = ped_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.20, 0.23, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72

    cols = 4
    spacing_x = 1.65
    spacing_y = 2.05

    for idx, entry in enumerate(exported):
        col = idx % cols
        row = idx // cols
        px = (col - 1.5) * spacing_x
        py = (0.5 - row) * spacing_y

        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.62, depth=0.14, location=(px, py, -0.07))
        ped = bpy.context.active_object
        ped.data.materials.append(ped_mat)

        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(entry["path"]))
        imported = [o for o in bpy.context.scene.objects if o not in before]
        for o in imported:
            if o.parent is None:
                o.location += Vector((px, py, 0.0))

    # Three-point lighting
    key_d = bpy.data.lights.new("Key", type="SUN")
    key_d.energy = 4.2
    key_d.color = (1.0, 0.94, 0.85)
    key = bpy.data.objects.new("Key", key_d)
    scene.collection.objects.link(key)
    key.rotation_euler = (math.radians(50), math.radians(10), math.radians(32))

    rim_d = bpy.data.lights.new("Rim", type="AREA")
    rim_d.energy = 600.0
    rim_d.size = 6.0
    rim_d.color = (0.55, 0.78, 1.0)
    rim = bpy.data.objects.new("Rim", rim_d)
    scene.collection.objects.link(rim)
    rim.location = (-3.5, 5.0, 4.2)
    rim.rotation_euler = (math.radians(-125), 0.0, math.radians(-20))

    cam_d = bpy.data.cameras.new("LineupCam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("LineupCam", cam_d)
    scene.collection.objects.link(cam)
    cam.location = (0.0, -7.8, 4.8)
    direction = Vector((0.0, 0.0, 0.65)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    LINEUP_PATH.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(LINEUP_PATH)
    bpy.ops.render.render(write_still=True)
    print(f"[normalize_trellis] Rendered lineup to {LINEUP_PATH}")


def main() -> None:
    exported = []
    for name, fp, ht in TARGETS:
        res = normalize_one(name, fp, ht)
        if res is not None:
            exported.append(res)

    if not exported:
        print("[normalize_trellis] No assets normalized!", file=sys.stderr)
        sys.exit(1)

    render_lineup(exported)


if __name__ == "__main__":
    main()
