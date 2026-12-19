"""Generate authentic 1997 NetStorm modular GLB assets (modernized high-detail remaster).

Outputs (relative to repository root):
  - godot/assets/models/island_tile.glb     (smooth grassy meadow turf + warm stratified earth cliff)
  - godot/assets/models/bridge_tile.glb     (slender interlocking sandstone-timber Tetris sky-bridge)
  - godot/assets/models/geyser_pedestal.glb (natural rocky crater + 7-shard erupting turquoise crystal)
  - tools/blender/previews/starter_kit.png  (isometric preview)

Usage:
  blender --background --python tools/blender/generate_starter_assets.py
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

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


def set_smooth(obj: bpy.types.Object, smooth: bool = True) -> None:
    mesh = obj.data
    if isinstance(mesh, bpy.types.Mesh) and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
        mesh.update()


def apply_smart_uv(obj: bpy.types.Object, angle_deg: float = 66.0) -> None:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=0.015)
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


def export_objects_glb(objs: list[bpy.types.Object], filename: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    verts, tris = count_tris(objs)
    print(f"[starter_assets] {filename}: verts={verts}, tris={tris}")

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
    print(f"[starter_assets] exported {out_path} ({out_path.stat().st_size / 1024:.1f} KiB)")


def _pseudo_strata(x: float, y: float, z: float) -> float:
    n1 = math.sin(x * 7.2 + z * 4.5) * math.cos(y * 6.8 - z * 4.1)
    n2 = math.sin((x + y) * 13.5 + z * 10.4) * 0.42
    n3 = math.cos(x * 21.0 - y * 17.5 + z * 15.0) * 0.18
    strata = math.sin(z * 18.0 + n1 * 1.15) * 0.46
    ridge = 1.0 - abs(math.sin((x * 5.0 - y * 4.6) + z * 2.9))
    return n1 * 0.45 + n2 + n3 + strata * 0.62 + (ridge - 0.5) * 0.40


def build_island_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """Authentic NetStorm lush grassy floating island with warm stratified brown earth cliff.

    Surface 0: IslandMossTop  (continuous smooth organic meadow turf cap flush at z = 0.0)
    Surface 1: IslandCliffRock (warm terracotta-brown stratified crag underside to z = -1.65)
    """
    mat_top = make_material("IslandMossTop", (0.28, 0.52, 0.22, 1.0), roughness=0.88)
    mat_rock = make_material("IslandCliffRock", (0.42, 0.29, 0.20, 1.0), roughness=0.92)

    bm = bmesh.new()
    rng = random.Random(1997)

    # --- Surface 0: Smooth continuous meadow turf cap (no dungeon flagstone grid!) ---
    nx, ny = 10, 10
    top_verts: list[list[bmesh.types.BMVert]] = []
    lip_verts: list[list[bmesh.types.BMVert]] = []
    for ix in range(nx + 1):
        u = ix / nx
        x = -0.50 + u
        row_t = []
        row_l = []
        for iy in range(ny + 1):
            v = iy / ny
            y = -0.50 + v
            edge_dist = max(abs(x), abs(y))
            # Very subtle rolling turf relief keeping center firmly walkable near z = 0.0
            roll = math.sin(x * 5.5 + 0.4) * math.cos(y * 5.1 - 0.3) * 0.008
            # Gentle rounded sod bevel right at outer 0.44..0.50 lip
            lip_drop = -0.022 * max(0.0, (edge_dist - 0.42) / 0.08) ** 1.6
            # Slightly overhang outer grass lip over the cliff face
            swell = 1.0 + (0.032 if edge_dist > 0.48 else 0.0)
            row_t.append(bm.verts.new((x * swell, y * swell, roll + lip_drop)))
            row_l.append(bm.verts.new((x * (swell * 0.99), y * (swell * 0.99), -0.115 + lip_drop)))
        top_verts.append(row_t)
        lip_verts.append(row_l)

    for ix in range(nx):
        for iy in range(ny):
            f = bm.faces.new((
                top_verts[ix][iy],
                top_verts[ix + 1][iy],
                top_verts[ix + 1][iy + 1],
                top_verts[ix][iy + 1],
            ))
            f.material_index = 0

    # Rounded grassy turf skirt overhanging the upper earth cliff
    perim_t = (
        [top_verts[i][0] for i in range(nx)]
        + [top_verts[nx][j] for j in range(ny)]
        + [top_verts[nx - i][ny] for i in range(nx)]
        + [top_verts[0][ny - j] for j in range(ny)]
    )
    perim_l = (
        [lip_verts[i][0] for i in range(nx)]
        + [lip_verts[nx][j] for j in range(ny)]
        + [lip_verts[nx - i][ny] for i in range(nx)]
        + [lip_verts[0][ny - j] for j in range(ny)]
    )
    np_len = len(perim_t)
    for k in range(np_len):
        nk = (k + 1) % np_len
        f = bm.faces.new((perim_t[k], perim_l[k], perim_l[nk], perim_t[nk]))
        f.material_index = 0

    # Scatter a few organic low grassy earth pebbles along the perimeter corners
    for _ in range(8):
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(0.41, 0.48)
        px, py = math.cos(ang) * rad, math.sin(ang) * rad
        px = max(-0.46, min(0.46, px))
        py = max(-0.46, min(0.46, py))
        sr = rng.uniform(0.032, 0.056)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=sr)
        for v in res["verts"]:
            v.co.x *= rng.uniform(0.9, 1.35)
            v.co.y *= rng.uniform(0.9, 1.25)
            v.co.z *= rng.uniform(0.38, 0.55)
            v.co += Vector((px, py, -0.015))
            for f in v.link_faces:
                f.material_index = 0

    # --- Surface 1: Stratified warm brown earth-and-sandstone cliff underside ---
    rings = 16
    segs = 28
    ring_verts: list[list[bmesh.types.BMVert]] = []
    for ri in range(rings):
        u = ri / (rings - 1)
        z_base = -0.10 - (u ** 1.05) * 1.42
        taper = (1.0 - u) ** 0.85
        r_ring = 0.50 * (0.06 + 0.94 * taper)
        row = []
        for si in range(segs):
            ang = (si / segs) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            if u < 0.28:
                sq_blend = 1.0 - (u / 0.28)
                denom = max(abs(ca), abs(sa), 1e-4)
                sq_x, sq_y = ca / denom * 0.495, sa / denom * 0.495
                px = ca * r_ring * (1.0 - sq_blend) + sq_x * sq_blend
                py = sa * r_ring * (1.0 - sq_blend) + sq_y * sq_blend
            else:
                px = ca * r_ring
                py = sa * r_ring

            disp_amp = 0.016 + 0.13 * math.sin(u * math.pi)
            d = _pseudo_strata(px, py, z_base) * disp_amp
            ledge = 1.0 + (0.06 if (ri in (2, 5, 9) and si % 2 == 0) else 0.0)
            row.append(bm.verts.new((px * ledge + ca * d, py * ledge + sa * d, z_base + d * 0.20 * u)))
        ring_verts.append(row)

    v_tip = bm.verts.new((0.02, -0.02, -1.65))
    v_cap_center = bm.verts.new((0.0, 0.0, -0.10))
    for si in range(segs):
        nsi = (si + 1) % segs
        bm.faces.new((v_cap_center, ring_verts[0][nsi], ring_verts[0][si])).material_index = 1
    for ri in range(rings - 1):
        for si in range(segs):
            nsi = (si + 1) % segs
            bm.faces.new((
                ring_verts[ri][si],
                ring_verts[ri + 1][si],
                ring_verts[ri + 1][nsi],
                ring_verts[ri][nsi],
            )).material_index = 1
    for si in range(segs):
        nsi = (si + 1) % segs
        bm.faces.new((ring_verts[-1][si], v_tip, ring_verts[-1][nsi])).material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("IslandTileMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("IslandTile", mesh)
    obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat_top)
    obj.data.materials.append(mat_rock)
    set_smooth(obj, True)
    apply_smart_uv(obj, angle_deg=60.0)
    return [obj]


def _add_beveled_box(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    bevel_w: float = 0.01,
    bevel_segs: int = 1,
    rot_z: float = 0.0,
) -> None:
    res = bmesh.ops.create_cube(bm, size=1.0)
    ca, sa = math.cos(rot_z), math.sin(rot_z)
    for v in res["verts"]:
        lx, ly, lz = v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]
        v.co.x = center[0] + lx * ca - ly * sa
        v.co.y = center[1] + lx * sa + ly * ca
        v.co.z = center[2] + lz
    edges = list({e for v in res["verts"] for e in v.link_edges})
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_segs, affect="EDGES", clamp_overlap=True)


def build_bridge_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """Iconic NetStorm slender interlocking sandstone-and-timber Tetris sky-bridge.

    Cross-shaped slender arms (0.64m wide, flush to +-0.50m in all 4 cardinal directions)
    expose airy open sky corners around bridges so Tetris spans read unmistakably like 1997 NetStorm!

    Mesh names preserved for GameWorld.cs material hooks:
      - BridgeDeck
      - GothicBronze
    """
    mat_deck = make_material("BridgeDeckMat", (0.68, 0.56, 0.39, 1.0), roughness=0.72)
    mat_trim = make_material("GothicBronzeMat", (0.48, 0.33, 0.17, 1.0), roughness=0.52, metallic=0.45)

    # --- 1) BridgeDeck (slender interlocking sandstone cross walkway + center keystone) ---
    bm_deck = bmesh.new()
    # Central square hub (flush at z = 0.0)
    _add_beveled_box(bm_deck, (0.0, 0.0, -0.055), (0.68, 0.68, 0.11), bevel_w=0.014, bevel_segs=2)
    # 4 cardinal arms reaching +-0.50m cleanly to lock flush with neighbors/islands
    _add_beveled_box(bm_deck, (0.0, 0.0, -0.052), (1.00, 0.56, 0.104), bevel_w=0.012, bevel_segs=2)
    _add_beveled_box(bm_deck, (0.0, 0.0, -0.052), (0.56, 1.00, 0.104), bevel_w=0.012, bevel_segs=2)

    # Raised beveled sandstone stepping slabs along center & cardinal arms
    _add_beveled_box(bm_deck, (0.0, 0.0, -0.006), (0.40, 0.40, 0.018), bevel_w=0.007, bevel_segs=2)
    for ox, oy in ((0.33, 0.0), (-0.33, 0.0), (0.0, 0.33), (0.0, -0.33)):
        sx, sy = (0.28, 0.42) if abs(ox) > 0.1 else (0.42, 0.28)
        _add_beveled_box(bm_deck, (ox, oy, -0.006), (sx, sy, 0.018), bevel_w=0.007, bevel_segs=2)

    # Tapered stone under-pier cradle supporting the deck
    _add_beveled_box(bm_deck, (0.0, 0.0, -0.175), (0.44, 0.44, 0.14), bevel_w=0.015, bevel_segs=2)

    bmesh.ops.recalc_face_normals(bm_deck, faces=bm_deck.faces)
    deck_mesh = bpy.data.meshes.new("BridgeDeckMesh")
    bm_deck.to_mesh(deck_mesh)
    bm_deck.free()
    deck_obj = bpy.data.objects.new("BridgeDeck", deck_mesh)
    deck_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(deck_obj)
    deck_obj.data.materials.append(mat_deck)
    set_smooth(deck_obj, False)
    apply_smart_uv(deck_obj)

    # --- 2) GothicBronze (warm timber-and-brass corner truss rails, pegs & arched struts) ---
    bm_br = bmesh.new()
    # 4 corner timber/brass anchor pegs sitting at the inside corners of the cross
    for sx in (-0.31, 0.31):
        for sy in (-0.31, 0.31):
            _add_beveled_box(bm_br, (sx, sy, 0.042), (0.088, 0.088, 0.095), bevel_w=0.010, bevel_segs=2)
            res_cap = bmesh.ops.create_cone(bm_br, cap_ends=True, segments=6, radius1=0.036, radius2=0.008, depth=0.045)
            for v in res_cap["verts"]:
                v.co += Vector((sx, sy, 0.105))

    # Diagonal timber/bronze under-bracing trusses connecting arms down to central pier
    for i in range(4):
        ang = i * math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        # Side wooden rail curb bars along each arm
        for side in (-0.275, 0.275):
            rx = ca * 0.40 - sa * side
            ry = sa * 0.40 + ca * side
            _add_beveled_box(bm_br, (rx, ry, 0.016), (0.18, 0.045, 0.042), bevel_w=0.006, bevel_segs=1, rot_z=ang)
        # Diagonal arched under-strut from arm edge to pier base
        steps = 8
        rings: list[list[bmesh.types.BMVert]] = []
        for s in range(steps + 1):
            t = s / steps
            r = 0.46 * (1.0 - t) + 0.12 * t
            z = -0.09 - 0.19 * (t ** 0.72)
            pts = [(r, -0.042, z - 0.032), (r, 0.042, z - 0.032), (r, 0.042, z + 0.032), (r, -0.042, z + 0.032)]
            rings.append([bm_br.verts.new((lx * ca - ly * sa, lx * sa + ly * ca, lz)) for lx, ly, lz in pts])
        for s in range(steps):
            for j in range(4):
                nj = (j + 1) % 4
                bm_br.faces.new((rings[s][j], rings[s][nj], rings[s + 1][nj], rings[s + 1][j]))
        bm_br.faces.new(list(reversed(rings[0])))
        bm_br.faces.new(rings[-1])

    # Central hanging brass rosette under the bridge
    res_boss = bmesh.ops.create_cone(bm_br, cap_ends=True, segments=8, radius1=0.025, radius2=0.11, depth=0.13)
    for v in res_boss["verts"]:
        v.co.z -= 0.295

    bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)
    br_mesh = bpy.data.meshes.new("GothicBronzeMesh")
    bm_br.to_mesh(br_mesh)
    bm_br.free()
    br_obj = bpy.data.objects.new("GothicBronze", br_mesh)
    br_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(br_obj)
    br_obj.data.materials.append(mat_trim)
    set_smooth(br_obj, True)
    apply_smart_uv(br_obj)

    return [deck_obj, br_obj]


def build_geyser_pedestal(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """Natural rocky NetStorm Storm Geyser crater erupting with glowing turquoise crystals.

    Mesh names preserved for GameWorld.cs material hooks:
      - AltarRuneStone (natural jagged rocky crater mound)
      - GeyserCrystal  (7 tall faceted turquoise-cyan translucent storm crystal shards)
    """
    mat_rock = make_material("AltarRuneStoneMat", (0.44, 0.31, 0.22, 1.0), roughness=0.86)
    mat_crystal = make_material(
        "GeyserCrystalMat",
        (0.14, 0.90, 1.0, 1.0),
        roughness=0.10,
        metallic=0.12,
        emission_color=(0.16, 0.92, 1.0, 1.0),
        emission_strength=5.0,
    )

    rng = random.Random(1998)
    # --- 1) AltarRuneStone (natural jagged rocky volcanic crater ring) ---
    bm_rk = bmesh.new()
    segs = 20
    rings = [
        (0.49, 0.00),
        (0.44, 0.14),
        (0.32, 0.22),
        (0.24, 0.06),
    ]
    rv: list[list[bmesh.types.BMVert]] = []
    for ri, (rad, hz) in enumerate(rings):
        row = []
        for si in range(segs):
            ang = si * math.tau / segs
            jit = rng.uniform(-0.045, 0.045) if ri > 0 else rng.uniform(-0.02, 0.02)
            zj = rng.uniform(-0.035, 0.055) if ri in (1, 2) else 0.0
            row.append(bm_rk.verts.new((math.cos(ang) * (rad + jit), math.sin(ang) * (rad + jit), max(0.0, hz + zj))))
        rv.append(row)

    v_pit = bm_rk.verts.new((0.0, 0.0, 0.02))
    for ri in range(len(rings) - 1):
        for si in range(segs):
            nsi = (si + 1) % segs
            bm_rk.faces.new((rv[ri][si], rv[ri][nsi], rv[ri + 1][nsi], rv[ri + 1][si]))
    for si in range(segs):
        nsi = (si + 1) % segs
        bm_rk.faces.new((rv[-1][si], rv[-1][nsi], v_pit))

    # Add 10 angular fractured boulders ringing the geyser mouth
    for k in range(10):
        ang = k * math.tau / 10 + rng.uniform(-0.14, 0.14)
        rad = rng.uniform(0.30, 0.42)
        sr = rng.uniform(0.075, 0.13)
        res = bmesh.ops.create_icosphere(bm_rk, subdivisions=1, radius=sr)
        for v in res["verts"]:
            v.co.x *= rng.uniform(0.8, 1.3)
            v.co.y *= rng.uniform(0.8, 1.3)
            v.co.z *= rng.uniform(0.65, 1.15)
            v.co += Vector((math.cos(ang) * rad, math.sin(ang) * rad, 0.08 + rng.uniform(0.0, 0.08)))

    bmesh.ops.recalc_face_normals(bm_rk, faces=bm_rk.faces)
    rk_mesh = bpy.data.meshes.new("AltarRuneStoneMesh")
    bm_rk.to_mesh(rk_mesh)
    bm_rk.free()
    rk_obj = bpy.data.objects.new("AltarRuneStone", rk_mesh)
    rk_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(rk_obj)
    rk_obj.data.materials.append(mat_rock)
    set_smooth(rk_obj, False)
    apply_smart_uv(rk_obj)

    # --- 2) GeyserCrystal (dramatic 7-shard turquoise Storm Crystal eruption) ---
    bm_cr = bmesh.new()
    shards = [
        (0.00, 0.00, 0.46, 0.15, 0.015, 0.78, 0.04, -0.03),
        (0.13, 0.06, 0.34, 0.085, 0.012, 0.48, 0.28, -0.22),
        (-0.12, 0.09, 0.36, 0.082, 0.012, 0.52, -0.24, -0.25),
        (0.08, -0.13, 0.30, 0.072, 0.010, 0.40, 0.22, 0.30),
        (-0.10, -0.11, 0.33, 0.078, 0.012, 0.44, -0.28, 0.24),
        (0.02, 0.16, 0.28, 0.065, 0.010, 0.36, -0.34, 0.06),
        (-0.17, -0.01, 0.26, 0.060, 0.009, 0.32, 0.08, -0.38),
    ]
    for cx, cy, cz, r1, r2, h, rx, ry in shards:
        res = bmesh.ops.create_cone(bm_cr, cap_ends=True, segments=6, radius1=r1, radius2=r2, depth=h)
        cx_r, sx_r = math.cos(rx), math.sin(rx)
        cy_r, sy_r = math.cos(ry), math.sin(ry)
        for v in res["verts"]:
            y1 = v.co.y * cx_r - v.co.z * sx_r
            z1 = v.co.y * sx_r + v.co.z * cx_r
            x2 = v.co.x * cy_r + z1 * sy_r
            z2 = -v.co.x * sy_r + z1 * cy_r
            v.co = Vector((cx + x2, cy + y1, cz + z2))

    bmesh.ops.recalc_face_normals(bm_cr, faces=bm_cr.faces)
    cr_mesh = bpy.data.meshes.new("GeyserCrystalMesh")
    bm_cr.to_mesh(cr_mesh)
    bm_cr.free()
    cr_obj = bpy.data.objects.new("GeyserCrystal", cr_mesh)
    cr_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(cr_obj)
    cr_obj.data.materials.append(mat_crystal)
    set_smooth(cr_obj, False)
    apply_smart_uv(cr_obj)

    return [rk_obj, cr_obj]


def render_lineup_preview(preview_path: Path) -> None:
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
    cam_data.ortho_scale = 4.6
    cam_obj = bpy.data.objects.new(name="PreviewCam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (4.2, -4.2, 3.3)
    cam_obj.rotation_euler = (math.radians(56.0), 0.0, math.radians(45.0))
    scene.camera = cam_obj

    light_data = bpy.data.lights.new(name="KeyLight", type="SUN")
    light_data.energy = 3.8
    light_obj = bpy.data.objects.new(name="KeyLight", object_data=light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(48.0), math.radians(12.0), math.radians(32.0))

    bpy.ops.render.render(write_still=True)
    print(f"[starter_assets] preview rendered to {preview_path}")


def main() -> None:
    clear_scene()
    island = build_island_tile(0.0)
    export_objects_glb(island, "island_tile.glb")

    clear_scene()
    bridge = build_bridge_tile(0.0)
    export_objects_glb(bridge, "bridge_tile.glb")

    clear_scene()
    geyser = build_geyser_pedestal(0.0)
    export_objects_glb(geyser, "geyser_pedestal.glb")

    clear_scene()
    build_island_tile(-1.4)
    build_bridge_tile(0.0)
    build_island_tile(1.4)
    build_geyser_pedestal(1.4)
    render_lineup_preview(PREVIEW_PATH)


if __name__ == "__main__":
    main()
