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
    """1.0m x 1.0m floating island block with flat top at z = 0 and jagged spire to z = -1.05."""
    mat_top = make_material("Mat_IslandTop", (0.42, 0.48, 0.39, 1.0), roughness=0.86)
    mat_rock = make_material("Mat_IslandRock", (0.28, 0.29, 0.34, 1.0), roughness=0.92)

    mesh = bpy.data.meshes.new("IslandTileMesh")
    obj = bpy.data.objects.new("IslandTile", mesh)
    obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat_top)
    obj.data.materials.append(mat_rock)

    bm = bmesh.new()
    top_hw = 0.50

    # Walkable flat top square (z = 0.0) and flush upper cliff rim (z = -0.17)
    v_top = [
        bm.verts.new((-top_hw, -top_hw, 0.0)),
        bm.verts.new((top_hw, -top_hw, 0.0)),
        bm.verts.new((top_hw, top_hw, 0.0)),
        bm.verts.new((-top_hw, top_hw, 0.0)),
    ]
    v_band = [
        bm.verts.new((-top_hw, -top_hw, -0.17)),
        bm.verts.new((top_hw, -top_hw, -0.17)),
        bm.verts.new((top_hw, top_hw, -0.17)),
        bm.verts.new((-top_hw, top_hw, -0.17)),
    ]

    # 8-vertex asymmetric rocky tiers tapering into a jagged floating-mountain spire
    shelf_coords = [
        (-0.46, -0.45, -0.34),
        (0.03, -0.44, -0.42),
        (0.47, -0.44, -0.32),
        (0.42, 0.04, -0.40),
        (0.44, 0.46, -0.35),
        (-0.04, 0.45, -0.43),
        (-0.45, 0.44, -0.31),
        (-0.43, -0.03, -0.41),
    ]
    mid_coords = [
        (-0.27, -0.31, -0.58),
        (0.06, -0.38, -0.68),
        (0.35, -0.25, -0.55),
        (0.28, 0.07, -0.65),
        (0.26, 0.34, -0.60),
        (-0.05, 0.27, -0.69),
        (-0.34, 0.24, -0.54),
        (-0.38, -0.06, -0.66),
    ]
    lower_coords = [
        (-0.12, -0.17, -0.83),
        (0.07, -0.22, -0.91),
        (0.21, -0.11, -0.80),
        (0.15, 0.06, -0.88),
        (0.12, 0.19, -0.82),
        (-0.03, 0.13, -0.92),
        (-0.18, 0.11, -0.79),
        (-0.20, -0.05, -0.87),
    ]

    v_shelf = [bm.verts.new(c) for c in shelf_coords]
    v_mid = [bm.verts.new(c) for c in mid_coords]
    v_lower = [bm.verts.new(c) for c in lower_coords]
    v_tip = bm.verts.new((0.05, -0.04, -1.05))

    f_top = bm.faces.new(v_top)
    f_top.material_index = 0

    # Upper vertical cliff band
    for i in range(4):
        ni = (i + 1) % 4
        f_cliff = bm.faces.new((v_top[i], v_band[i], v_band[ni], v_top[ni]))
        f_cliff.material_index = 1

    # Transition from 4-corner rim to 8-facet rocky shelf
    for i in range(4):
        ni = (i + 1) % 4
        s_curr = 2 * i
        s_mid = 2 * i + 1
        s_next = (2 * i + 2) % 8
        for tri in (
            (v_band[i], v_shelf[s_curr], v_shelf[s_mid]),
            (v_band[i], v_shelf[s_mid], v_band[ni]),
            (v_band[ni], v_shelf[s_mid], v_shelf[s_next]),
        ):
            f_tr = bm.faces.new(tri)
            f_tr.material_index = 1

    # Multi-faceted crag ribs down to spire tip
    for i in range(8):
        ni = (i + 1) % 8
        # Alternating diagonal triangulation creates sharp rocky facets
        if i % 2 == 0:
            tris = (
                (v_shelf[i], v_mid[i], v_mid[ni]),
                (v_shelf[i], v_mid[ni], v_shelf[ni]),
                (v_mid[i], v_lower[i], v_lower[ni]),
                (v_mid[i], v_lower[ni], v_mid[ni]),
            )
        else:
            tris = (
                (v_shelf[i], v_mid[i], v_shelf[ni]),
                (v_shelf[ni], v_mid[i], v_mid[ni]),
                (v_mid[i], v_lower[i], v_mid[ni]),
                (v_mid[ni], v_lower[i], v_lower[ni]),
            )
        for tri in tris:
            f_rib = bm.faces.new(tri)
            f_rib.material_index = 1

        f_spire = bm.faces.new((v_lower[i], v_tip, v_lower[ni]))
        f_spire.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    top_edges = list(f_top.edges)
    bmesh.ops.bevel(
        bm,
        geom=top_edges,
        offset=0.032,
        segments=1,
        affect="EDGES",
        clamp_overlap=True,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for face in bm.faces:
        face.material_index = 0 if face.normal.z > 0.90 else 1

    bm.to_mesh(mesh)
    bm.free()

    apply_smart_uv(obj)
    return [obj]


def _make_chamfered_stud(
    name: str,
    location: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Create a low-poly beveled square bronze stud in BMesh (18 tris)."""
    bm = bmesh.new()
    hw_bot = 0.058
    hw_top = 0.042
    h_base = 0.028
    h_top = 0.046

    bot = [
        bm.verts.new((-hw_bot, -hw_bot, 0.0)),
        bm.verts.new((hw_bot, -hw_bot, 0.0)),
        bm.verts.new((hw_bot, hw_bot, 0.0)),
        bm.verts.new((-hw_bot, hw_bot, 0.0)),
    ]
    mid = [
        bm.verts.new((-hw_bot, -hw_bot, h_base)),
        bm.verts.new((hw_bot, -hw_bot, h_base)),
        bm.verts.new((hw_bot, hw_bot, h_base)),
        bm.verts.new((-hw_bot, hw_bot, h_base)),
    ]
    top = [
        bm.verts.new((-hw_top, -hw_top, h_top)),
        bm.verts.new((hw_top, -hw_top, h_top)),
        bm.verts.new((hw_top, hw_top, h_top)),
        bm.verts.new((-hw_top, hw_top, h_top)),
    ]

    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((bot[i], bot[ni], mid[ni], mid[i]))
        bm.faces.new((mid[i], mid[ni], top[ni], top[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    apply_smart_uv(obj)
    return obj


def _make_gothic_arch_rib(
    name: str,
    location: tuple[float, float, float],
    angle_z: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Create a gothic stone corbel + arched rib tucked cleanly under the bridge deck."""
    bm = bmesh.new()
    steps = 3
    hw = 0.050
    ht = 0.040
    sections: list[list[bmesh.types.BMVert]] = []
    ca, sa = math.cos(angle_z), math.sin(angle_z)

    # Start right against the outer deck underside (corbel drop) and arch inward to center
    profile = [
        (0.41, -0.14),
        (0.41, -0.32),
        (0.26, -0.24),
        (0.08, -0.16),
    ]

    for r, z in profile:
        local_pts = [
            (r - ht, -hw, z),
            (r + ht, -hw, z),
            (r + ht, hw, z),
            (r - ht, hw, z),
        ]
        ring = []
        for lx, ly, lz in local_pts:
            wx = lx * ca - ly * sa
            wy = lx * sa + ly * ca
            ring.append(bm.verts.new((wx, wy, lz)))
        sections.append(ring)

    for s in range(steps):
        for j in range(4):
            nj = (j + 1) % 4
            bm.faces.new((sections[s][j], sections[s][nj], sections[s + 1][nj], sections[s + 1][j]))
    bm.faces.new(list(reversed(sections[0])))
    bm.faces.new(sections[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    apply_smart_uv(obj)
    return obj


def build_bridge_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """1.0m x 1.0m gothic bridge deck with bronze corner studs and arched stone/timber under-bracing."""
    mat_deck = make_material("Mat_BridgeDeck", (0.52, 0.44, 0.34, 1.0), roughness=0.72)
    mat_trim = make_material("Mat_BridgeBronze", (0.58, 0.45, 0.25, 1.0), roughness=0.42, metallic=0.65)
    mat_stone = make_material("Mat_BridgeStone", (0.30, 0.32, 0.38, 1.0), roughness=0.84)
    mat_timber = make_material("Mat_BridgeTimber", (0.31, 0.22, 0.14, 1.0), roughness=0.86)

    objs: list[bpy.types.Object] = []

    # Preserve BridgeDeck node name and top surface at z = 0.0
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(offset_x, 0.0, -0.075))
    deck = bpy.context.active_object
    deck.name = "BridgeDeck"
    deck.scale = (0.96, 0.96, 0.15)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bev = deck.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.025
    bev.segments = 1
    bpy.ops.object.modifier_apply(modifier=bev.name)
    deck.data.materials.append(mat_deck)
    apply_smart_uv(deck)
    objs.append(deck)

    # Four beveled bronze corner studs framing the modular bridge cell
    for sx in (-0.41, 0.41):
        for sy in (-0.41, 0.41):
            tag = f"{'P' if sx > 0 else 'N'}_{'P' if sy > 0 else 'N'}"
            objs.append(_make_chamfered_stud(f"BridgeStud_{tag}", (offset_x + sx, sy, 0.0), mat_trim))

    # Timber under-deck cross beams supporting the stone slab
    for idx, rot_z in enumerate((0.0, math.pi * 0.5)):
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(offset_x, 0.0, -0.175),
            rotation=(0.0, 0.0, rot_z),
        )
        beam = bpy.context.active_object
        beam.name = f"BridgeTimberBeam_{idx}"
        beam.scale = (0.88, 0.11, 0.065)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        beam.data.materials.append(mat_timber)
        apply_smart_uv(beam)
        objs.append(beam)

    # 4 gothic arched stone corbel ribs curving into central pendant keystone
    for idx in range(4):
        ang = idx * math.pi * 0.5
        objs.append(_make_gothic_arch_rib(f"BridgeArchRib_{idx}", (offset_x, 0.0, 0.0), ang, mat_stone))

    # Central gothic keystone pendant beneath the arch convergence
    bpy.ops.mesh.primitive_cone_add(
        vertices=6,
        radius1=0.04,
        radius2=0.11,
        depth=0.14,
        location=(offset_x, 0.0, -0.24),
    )
    keystone = bpy.context.active_object
    keystone.name = "BridgeKeystone"
    keystone.data.materials.append(mat_trim)
    apply_smart_uv(keystone)
    objs.append(keystone)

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
