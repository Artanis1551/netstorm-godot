"""Starter headless Blender (bpy) script for exporting grid-snapped NetStorm GLB assets.

Usage:
    blender --background --python export_glb_template.py -- \
        --out godot/assets/models/island_tile_placeholder.glb \
        --preview tools/blender/previews/island_tile_placeholder.png
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Build and export a NetStorm GLB asset.")
    parser.add_argument("--out", required=True, help="Output .glb path")
    parser.add_argument("--preview", default="", help="Optional isometric preview .png path")
    return parser.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_island_tile_placeholder() -> bpy.types.Object:
    """Create a 1.0m x 1.0m beveled stone tile with origin at its top/base grid plane."""
    tile_size = 1.0
    tile_height = 0.35

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -tile_height / 2.0))
    obj = bpy.context.active_object
    obj.name = "IslandTile_Placeholder"
    obj.scale = (tile_size, tile_size, tile_height)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bevel = obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.04
    bevel.segments = 1
    bpy.ops.object.modifier_apply(modifier=bevel.name)

    # Generate box-like UVs for clean tiled material sampling
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    mat = bpy.data.materials.new(name="Mat_IslandStone")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.36, 0.38, 0.42, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    obj.data.materials.append(mat)

    return obj


def report_mesh_stats(obj: bpy.types.Object) -> None:
    mesh = obj.data
    mesh.calc_loop_triangles()
    print(
        f"[export_glb_template] {obj.name}: "
        f"verts={len(mesh.vertices)}, tris={len(mesh.loop_triangles)}"
    )


def render_preview(preview_path: Path) -> None:
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.film_transparent = True
    scene.render.filepath = str(preview_path)

    cam_data = bpy.data.cameras.new(name="PreviewCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.2
    cam_obj = bpy.data.objects.new(name="PreviewCam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (2.5, -2.5, 2.2)
    cam_obj.rotation_euler = (math.radians(54.7), 0.0, math.radians(45.0))
    scene.camera = cam_obj

    light_data = bpy.data.lights.new(name="KeyLight", type="SUN")
    light_data.energy = 3.0
    light_obj = bpy.data.objects.new(name="KeyLight", object_data=light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(45.0), math.radians(15.0), math.radians(30.0))

    bpy.ops.render.render(write_still=True)
    print(f"[export_glb_template] preview written to {preview_path}")


def export_glb(out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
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
    print(f"[export_glb_template] exported {out_path}")


def main() -> None:
    args = parse_args()
    clear_scene()
    obj = build_island_tile_placeholder()
    report_mesh_stats(obj)
    export_glb(Path(args.out))
    if args.preview:
        render_preview(Path(args.preview))


if __name__ == "__main__":
    main()
