"""Generate deterministic starter modular GLB assets for NetStorm: Islands at War.

Outputs (relative to repository root):
  - godot/assets/models/island_tile.glb     (< 300 tris)
  - godot/assets/models/bridge_tile.glb     (< 400 tris)
  - godot/assets/models/geyser_pedestal.glb (< 800 tris)
  - tools/blender/previews/starter_kit.png  (isometric lineup preview)

Usage:
  blender --background --python tools/blender/generate_starter_assets.py
"""

from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "godot" / "assets" / "models"
PREVIEW_PATH = REPO_ROOT / "tools" / "blender" / "previews" / "starter_kit.png"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float = 0.78,
    metallic: float = 0.0,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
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


def apply_smart_uv(obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def count_tris(objs: list[bpy.types.Object]) -> tuple[int, int]:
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


def export_objects_glb(objs: list[bpy.types.Object], filename: str, tri_budget: int) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    verts, tris = count_tris(objs)
    print(f"[starter_assets] {filename}: verts={verts}, tris={tris} (budget < {tri_budget})")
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
    print(f"[starter_assets] exported {out_path}")


def build_island_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """1.0m x 1.0m floating island block with top walkable surface at z = 0."""
    mat_top = make_material("Mat_IslandTop", (0.42, 0.48, 0.39, 1.0), roughness=0.86)
    mat_rock = make_material("Mat_IslandRock", (0.28, 0.29, 0.34, 1.0), roughness=0.92)

    mesh = bpy.data.meshes.new("IslandTileMesh")
    obj = bpy.data.objects.new("IslandTile", mesh)
    obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat_top)
    obj.data.materials.append(mat_rock)

    bm = bmesh.new()
    # Top slab: z from 0.0 down to -0.22 (1.0m x 1.0m)
    top_hw = 0.50
    mid_hw = 0.47
    bot_hw = 0.26

    v_top = [
        bm.verts.new((-top_hw, -top_hw, 0.0)),
        bm.verts.new((top_hw, -top_hw, 0.0)),
        bm.verts.new((top_hw, top_hw, 0.0)),
        bm.verts.new((-top_hw, top_hw, 0.0)),
    ]
    v_mid = [
        bm.verts.new((-top_hw, -top_hw, -0.18)),
        bm.verts.new((top_hw, -top_hw, -0.18)),
        bm.verts.new((top_hw, top_hw, -0.18)),
        bm.verts.new((-top_hw, top_hw, -0.18)),
    ]
    v_lower = [
        bm.verts.new((-mid_hw, -mid_hw, -0.44)),
        bm.verts.new((mid_hw, -mid_hw, -0.44)),
        bm.verts.new((mid_hw, mid_hw, -0.44)),
        bm.verts.new((-mid_hw, mid_hw, -0.44)),
    ]
    v_tip = [
        bm.verts.new((-bot_hw, -bot_hw, -0.78)),
        bm.verts.new((bot_hw, -bot_hw, -0.78)),
        bm.verts.new((bot_hw, bot_hw, -0.78)),
        bm.verts.new((-bot_hw, bot_hw, -0.78)),
    ]

    f_top = bm.faces.new(v_top)
    f_top.material_index = 0
    for i in range(4):
        ni = (i + 1) % 4
        f1 = bm.faces.new((v_top[i], v_mid[i], v_mid[ni], v_top[ni]))
        f1.material_index = 1
        f2 = bm.faces.new((v_mid[i], v_lower[i], v_lower[ni], v_mid[ni]))
        f2.material_index = 1
        f3 = bm.faces.new((v_lower[i], v_tip[i], v_tip[ni], v_lower[ni]))
        f3.material_index = 1

    f_bot = bm.faces.new(list(reversed(v_tip)))
    f_bot.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    top_edges = list(f_top.edges)
    bmesh.ops.bevel(
        bm,
        geom=top_edges,
        offset=0.035,
        segments=1,
        affect="EDGES",
        clamp_overlap=True,
    )
    bm.to_mesh(mesh)
    bm.free()

    apply_smart_uv(obj)
    return [obj]


def build_bridge_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """1.0m x 1.0m stylized floating bridge deck with stone center and bronze corner caps."""
    mat_deck = make_material("Mat_BridgeDeck", (0.52, 0.44, 0.34, 1.0), roughness=0.72)
    mat_trim = make_material("Mat_BridgeBronze", (0.58, 0.45, 0.25, 1.0), roughness=0.42, metallic=0.65)

    objs: list[bpy.types.Object] = []

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(offset_x, 0.0, -0.08))
    deck = bpy.context.active_object
    deck.name = "BridgeDeck"
    deck.scale = (0.96, 0.96, 0.16)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bev = deck.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.03
    bev.segments = 1
    bpy.ops.object.modifier_apply(modifier=bev.name)
    deck.data.materials.append(mat_deck)
    apply_smart_uv(deck)
    objs.append(deck)

    # Four subtle bronze corner studs framing the modular bridge cell
    for sx in (-0.41, 0.41):
        for sy in (-0.41, 0.41):
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(offset_x + sx, sy, 0.025),
            )
            stud = bpy.context.active_object
            stud.name = f"BridgeStud_{sx:+.0f}_{sy:+.0f}"
            stud.scale = (0.11, 0.11, 0.05)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            sbev = stud.modifiers.new(name="Bevel", type="BEVEL")
            sbev.width = 0.012
            sbev.segments = 1
            bpy.ops.object.modifier_apply(modifier=sbev.name)
            stud.data.materials.append(mat_trim)
            apply_smart_uv(stud)
            objs.append(stud)

    return objs


def build_geyser_pedestal(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """Beveled octagonal Storm Power geyser ring pedestal and glowing crystal core at z = 0."""
    mat_stone = make_material("Mat_GeyserStone", (0.29, 0.33, 0.40, 1.0), roughness=0.72)
    mat_crystal = make_material(
        "Mat_GeyserCrystal",
        (0.18, 0.85, 0.98, 1.0),
        roughness=0.18,
        metallic=0.15,
        emission_color=(0.18, 0.88, 1.0, 1.0),
        emission_strength=3.5,
    )

    objs: list[bpy.types.Object] = []

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=8,
        radius=0.40,
        depth=0.22,
        location=(offset_x, 0.0, 0.11),
    )
    ring = bpy.context.active_object
    ring.name = "GeyserPedestal"
    ring.rotation_euler = (0.0, 0.0, math.radians(22.5))
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    bev = ring.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.03
    bev.segments = 1
    bpy.ops.object.modifier_apply(modifier=bev.name)
    ring.data.materials.append(mat_stone)
    apply_smart_uv(ring)
    objs.append(ring)

    # Central crystal spire
    bpy.ops.mesh.primitive_cone_add(
        vertices=6,
        radius1=0.18,
        radius2=0.05,
        depth=0.52,
        location=(offset_x, 0.0, 0.40),
    )
    crystal = bpy.context.active_object
    crystal.name = "GeyserCrystal"
    crystal.data.materials.append(mat_crystal)
    apply_smart_uv(crystal)
    objs.append(crystal)

    return objs


def render_lineup_preview(preview_path: Path) -> None:
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.film_transparent = True
    scene.render.filepath = str(preview_path)

    cam_data = bpy.data.cameras.new(name="PreviewCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 4.6
    cam_obj = bpy.data.objects.new(name="PreviewCam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (4.2, -4.2, 3.6)
    cam_obj.rotation_euler = (math.radians(55.0), 0.0, math.radians(45.0))
    scene.camera = cam_obj

    light_data = bpy.data.lights.new(name="KeyLight", type="SUN")
    light_data.energy = 3.2
    light_obj = bpy.data.objects.new(name="KeyLight", object_data=light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(45.0), math.radians(15.0), math.radians(30.0))

    bpy.ops.render.render(write_still=True)
    print(f"[starter_assets] preview rendered to {preview_path}")


def main() -> None:
    # Export each asset centered at origin (0, 0, 0)
    clear_scene()
    island = build_island_tile(0.0)
    export_objects_glb(island, "island_tile.glb", tri_budget=300)

    clear_scene()
    bridge = build_bridge_tile(0.0)
    export_objects_glb(bridge, "bridge_tile.glb", tri_budget=400)

    clear_scene()
    geyser = build_geyser_pedestal(0.0)
    export_objects_glb(geyser, "geyser_pedestal.glb", tri_budget=800)

    # Lineup preview for quick human/agent inspection
    clear_scene()
    build_island_tile(-1.4)
    build_bridge_tile(0.0)
    build_island_tile(1.4)
    build_geyser_pedestal(1.4)
    render_lineup_preview(PREVIEW_PATH)


if __name__ == "__main__":
    main()
