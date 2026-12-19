"""Generate high-detail sculpted modular GLB assets for NetStorm: Islands at War.

Outputs (relative to repository root):
  - godot/assets/models/island_tile.glb     (~2,500 - 4,400 tris, 2 materials)
  - godot/assets/models/bridge_tile.glb     (~2,000 - 3,800 tris, BridgeDeck + GothicBronze)
  - godot/assets/models/geyser_pedestal.glb (~2,200 - 4,200 tris, AltarRuneStone + GothicBronze + GeyserCrystal)
  - tools/blender/previews/starter_kit.png  (isometric lineup preview)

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
    """Deterministic stratified rocky crag displacement matching floating basalt mountains."""
    n1 = math.sin(x * 7.5 + z * 4.2) * math.cos(y * 7.1 - z * 3.8)
    n2 = math.sin((x + y) * 14.3 + z * 11.7) * 0.45
    n3 = math.cos(x * 23.0 - y * 19.0 + z * 17.0) * 0.20
    strata = math.sin(z * 19.0 + n1 * 1.1) * 0.42
    # Sharp ridge folding for geological basalt planes
    ridge = 1.0 - abs(math.sin((x * 5.2 - y * 4.7) + z * 3.1))
    return (n1 * 0.48 + n2 + n3 + strata * 0.55 + (ridge - 0.5) * 0.45)


def build_island_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """High-detail 1.0m x 1.0m floating island block.

    Surface 0: IslandMossTop (beveled flagstone deck + mossy perimeter border stones)
    Surface 1: IslandCliffRock (stratified sculpted basalt crag spire down to y = -1.75)
    """
    mat_top = make_material("IslandMossTop", (0.28, 0.36, 0.25, 1.0), roughness=0.84)
    mat_rock = make_material("IslandCliffRock", (0.20, 0.21, 0.25, 1.0), roughness=0.90)

    bm = bmesh.new()

    # --- Surface 0: Subdivided beveled flagstone top deck (z = -0.14 .. 0.0) ---
    grid_n = 4
    step = 1.0 / grid_n
    slab_gap = 0.008
    rng = random.Random(1997)
    for gx in range(grid_n):
        for gy in range(grid_n):
            x0 = -0.5 + gx * step + slab_gap
            x1 = -0.5 + (gx + 1) * step - slab_gap
            y0 = -0.5 + gy * step + slab_gap
            y1 = -0.5 + (gy + 1) * step - slab_gap
            cx = (x0 + x1) * 0.5
            cy = (y0 + y1) * 0.5
            sx = x1 - x0
            sy = y1 - y0
            # Keep walkable surface tightly flush at z = 0.0 (micro variation <= 0.006m)
            dz = rng.uniform(-0.005, 0.002)
            mat_loc = bmesh.ops.create_cube(bm, size=1.0)["verts"]
            for v in mat_loc:
                v.co.x = cx + v.co.x * sx
                v.co.y = cy + v.co.y * sy
                v.co.z = (-0.075 + v.co.z * 0.15) + dz
            slab_edges = list({e for v in mat_loc for e in v.link_edges})
            bmesh.ops.bevel(
                bm,
                geom=slab_edges,
                offset=0.014,
                segments=2,
                affect="EDGES",
                clamp_overlap=True,
            )

    # Mark all slab faces as surface 0 (except underside)
    for f in bm.faces:
        f.material_index = 0 if f.calc_center_median().z > -0.125 else 1

    # Add mossy corner/edge rim pebbles tucked along outer 0.44..0.50 band
    for _ in range(12):
        side = rng.randint(0, 3)
        t = rng.uniform(-0.42, 0.42)
        if side == 0:
            px, py = t, -0.475 + rng.uniform(-0.02, 0.03)
        elif side == 1:
            px, py = t, 0.475 + rng.uniform(-0.03, 0.02)
        elif side == 2:
            px, py = -0.475 + rng.uniform(-0.02, 0.03), t
        else:
            px, py = 0.475 + rng.uniform(-0.03, 0.02), t
        rad = rng.uniform(0.035, 0.068)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
        for v in res["verts"]:
            v.co.x *= rng.uniform(0.9, 1.4)
            v.co.y *= rng.uniform(0.9, 1.3)
            v.co.z *= rng.uniform(0.45, 0.65)
            v.co += Vector((px, py, -0.018))
            for f in v.link_faces:
                f.material_index = 0

    # --- Surface 1: High-detail sculpted floating mountain underside (z = -0.12 .. -1.75) ---
    rings = 18
    segs = 32
    ring_verts: list[list[bmesh.types.BMVert]] = []
    for ri in range(rings):
        u = ri / (rings - 1)  # 0 at rim (-0.12), 1 near tip (-1.62)
        z_base = -0.12 - (u ** 1.08) * 1.50
        # Transition smoothly from square-rounded rim (u=0) to craggy tapered spire (u=1)
        taper = (1.0 - u) ** 0.88
        r_ring = 0.50 * (0.06 + 0.94 * taper)
        row: list[bmesh.types.BMVert] = []
        for si in range(segs):
            ang = (si / segs) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            if u < 0.25:
                # Blend toward square corners near top deck so neighboring tiles lock tightly
                sq_blend = 1.0 - (u / 0.25)
                denom = max(abs(ca), abs(sa), 1e-4)
                sq_x, sq_y = ca / denom * 0.50, sa / denom * 0.50
                px = ca * r_ring * (1.0 - sq_blend) + sq_x * sq_blend
                py = sa * r_ring * (1.0 - sq_blend) + sq_y * sq_blend
            else:
                px = ca * r_ring
                py = sa * r_ring

            disp_amp = 0.018 + 0.135 * math.sin(u * math.pi)
            d = _pseudo_strata(px, py, z_base) * disp_amp
            # Subtle vertical ledge overhangs in upper third
            overhang = 1.0 + (0.07 if (ri in (2, 5, 8) and si % 2 == 0) else 0.0)
            wx = px * overhang + ca * d
            wy = py * overhang + sa * d
            wz = z_base + _pseudo_strata(py + 1.3, px - 0.7, z_base) * (0.032 * u)
            row.append(bm.verts.new((wx, wy, wz)))
        ring_verts.append(row)

    v_tip = bm.verts.new((0.03, -0.02, -1.75))

    # Top rim cap ring (closes under the slabs cleanly)
    v_cap_center = bm.verts.new((0.0, 0.0, -0.12))
    for si in range(segs):
        nsi = (si + 1) % segs
        f_cap = bm.faces.new((v_cap_center, ring_verts[0][nsi], ring_verts[0][si]))
        f_cap.material_index = 1

    for ri in range(rings - 1):
        for si in range(segs):
            nsi = (si + 1) % segs
            f = bm.faces.new((
                ring_verts[ri][si],
                ring_verts[ri + 1][si],
                ring_verts[ri + 1][nsi],
                ring_verts[ri][nsi],
            ))
            f.material_index = 1

    for si in range(segs):
        nsi = (si + 1) % segs
        f_tip = bm.faces.new((ring_verts[-1][si], v_tip, ring_verts[-1][nsi]))
        f_tip.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("IslandTileMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("IslandTile", mesh)
    obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat_top)
    obj.data.materials.append(mat_rock)

    # Smooth organic faces while preserving crisp beveled flagstone tops
    for poly in obj.data.polygons:
        poly.use_smooth = (poly.material_index == 1)
    obj.data.update()

    apply_smart_uv(obj, angle_deg=60.0)
    return [obj]


def _add_beveled_box(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    bevel_w: float = 0.01,
    bevel_segs: int = 1,
    mat_idx: int = 0,
    rot_z: float = 0.0,
) -> None:
    res = bmesh.ops.create_cube(bm, size=1.0)
    ca, sa = math.cos(rot_z), math.sin(rot_z)
    for v in res["verts"]:
        lx = v.co.x * size[0]
        ly = v.co.y * size[1]
        lz = v.co.z * size[2]
        v.co.x = center[0] + lx * ca - ly * sa
        v.co.y = center[1] + lx * sa + ly * ca
        v.co.z = center[2] + lz
    edges = list({e for v in res["verts"] for e in v.link_edges})
    faces_before = set(bm.faces)
    if bevel_w > 0.0:
        bev_res = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
        for f in bev_res.get("faces", []):
            if f.is_valid:
                f.material_index = mat_idx
    for f in bm.faces:
        if f.is_valid and f not in faces_before:
            f.material_index = mat_idx


def _add_pointed_arch_rib(
    bm: bmesh.types.BMesh,
    angle_z: float,
    steps: int = 10,
    hw: float = 0.056,
    ht: float = 0.044,
    mat_idx: int = 0,
) -> None:
    ca, sa = math.cos(angle_z), math.sin(angle_z)
    sections: list[list[bmesh.types.BMVert]] = []
    for i in range(steps + 1):
        t = i / steps  # 0 at outer corbel (r=0.45, z=-0.46) -> 1 at crown (r=0.05, z=-0.16)
        r = 0.45 * (1.0 - t) + 0.05 * t
        # Gothic pointed arch curve
        z = -0.46 + 0.30 * (math.sin(t * math.pi * 0.5) ** 0.72)
        local_pts = [
            (r - ht, -hw, z),
            (r + ht, -hw, z),
            (r + ht, hw, z),
            (r - ht, hw, z),
        ]
        ring = []
        for lx, ly, lz in local_pts:
            ring.append(bm.verts.new((lx * ca - ly * sa, lx * sa + ly * ca, lz)))
        sections.append(ring)

    for s in range(steps):
        for j in range(4):
            nj = (j + 1) % 4
            f = bm.faces.new((sections[s][j], sections[s][nj], sections[s + 1][nj], sections[s + 1][j]))
            f.material_index = mat_idx
    bm.faces.new(list(reversed(sections[0]))).material_index = mat_idx
    bm.faces.new(sections[-1]).material_index = mat_idx


def build_bridge_tile(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """High-detail 1.0m x 1.0m gothic vaulted stone bridge with ornate patinated bronze rails.

    Mesh names preserved for GameWorld.cs material hooks:
      - BridgeDeck   (carved stone cobblestones, kerb blocks, pointed gothic vault + keystone)
      - GothicBronze (low parapet filigree rails <= 0.14m tall, corner finials, rivets)
    """
    mat_deck = make_material("BridgeDeckMat", (0.48, 0.42, 0.34, 1.0), roughness=0.72)
    mat_bronze = make_material("GothicBronzeMat", (0.52, 0.40, 0.23, 1.0), roughness=0.38, metallic=0.80)

    # --- 1) BridgeDeck ---
    bm_deck = bmesh.new()
    # Main flush stone slab
    _add_beveled_box(bm_deck, (0.0, 0.0, -0.075), (0.98, 0.98, 0.15), bevel_w=0.018, bevel_segs=2)

    # Individual carved top kerb blocks forming subtle walking grid channels
    for gx in (-0.32, 0.0, 0.32):
        for gy in (-0.32, 0.0, 0.32):
            _add_beveled_box(bm_deck, (gx, gy, -0.010), (0.295, 0.295, 0.028), bevel_w=0.011, bevel_segs=2)

    # Outer corbel pilasters & sculpted gothic pointed-arch vault ribs underneath
    for i in range(4):
        ang = i * math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        _add_beveled_box(bm_deck, (ca * 0.42, sa * 0.42, -0.29), (0.14, 0.22, 0.32), bevel_w=0.016, bevel_segs=2, rot_z=ang)
        _add_pointed_arch_rib(bm_deck, ang, steps=12, hw=0.068, ht=0.046)
        # Diagonal secondary gothic cross-ribs
        _add_pointed_arch_rib(bm_deck, ang + math.pi * 0.25, steps=10, hw=0.040, ht=0.032)

    # Central sculpted octagonal vault keystone pendant
    res_k = bmesh.ops.create_cone(
        bm_deck,
        cap_ends=True,
        cap_tris=False,
        segments=8,
        radius1=0.055,
        radius2=0.145,
        depth=0.22,
    )
    for v in res_k["verts"]:
        v.co.z -= 0.255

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

    # --- 2) GothicBronze (low decorative corner finials, rivet studs, and lancet rail trims) ---
    bm_br = bmesh.new()
    for sx in (-0.43, 0.43):
        for sy in (-0.43, 0.43):
            # Stepped gothic corner bollard/finial (height <= 0.135m)
            _add_beveled_box(bm_br, (sx, sy, 0.035), (0.095, 0.095, 0.07), bevel_w=0.012, bevel_segs=2)
            _add_beveled_box(bm_br, (sx, sy, 0.088), (0.068, 0.068, 0.042), bevel_w=0.008, bevel_segs=2)
            res_fin = bmesh.ops.create_cone(bm_br, cap_ends=True, segments=6, radius1=0.032, radius2=0.006, depth=0.048)
            for v in res_fin["verts"]:
                v.co += Vector((sx, sy, 0.118))

    # Recessed metallic trim bands along all 4 deck skirts + tiny bronze rivets
    for i in range(4):
        ang = i * math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        _add_beveled_box(bm_br, (ca * 0.492, sa * 0.492, -0.055), (0.022, 0.84, 0.048), bevel_w=0.005, bevel_segs=1, rot_z=ang)
        for rv in (-0.30, -0.15, 0.0, 0.15, 0.30):
            rx = ca * 0.504 - sa * rv
            ry = sa * 0.504 + ca * rv
            res_rv = bmesh.ops.create_icosphere(bm_br, subdivisions=1, radius=0.013)
            for v in res_rv["verts"]:
                v.co += Vector((rx, ry, -0.055))

    # Underside hanging bronze boss rosette beneath the keystone
    res_boss = bmesh.ops.create_uvsphere(bm_br, u_segments=12, v_segments=8, radius=0.048)
    for v in res_boss["verts"]:
        v.co.z = v.co.z * 0.8 - 0.375

    bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)
    br_mesh = bpy.data.meshes.new("GothicBronzeMesh")
    bm_br.to_mesh(br_mesh)
    bm_br.free()
    br_obj = bpy.data.objects.new("GothicBronze", br_mesh)
    br_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(br_obj)
    br_obj.data.materials.append(mat_bronze)
    set_smooth(br_obj, True)
    apply_smart_uv(br_obj)

    return [deck_obj, br_obj]


def build_geyser_pedestal(offset_x: float = 0.0) -> list[bpy.types.Object]:
    """High-detail octagonal sanctuary geyser pedestal with bronze containment claws and storm crystal.

    Mesh names preserved for GameWorld.cs material hooks:
      - AltarRuneStone
      - GothicBronze
      - GeyserCrystal
    """
    mat_stone = make_material("AltarRuneStoneMat", (0.24, 0.25, 0.30, 1.0), roughness=0.68)
    mat_bronze = make_material("GothicBronzeMat", (0.56, 0.42, 0.24, 1.0), roughness=0.34, metallic=0.84)
    mat_crystal = make_material(
        "GeyserCrystalMat",
        (0.16, 0.86, 1.0, 1.0),
        roughness=0.14,
        metallic=0.15,
        emission_color=(0.18, 0.88, 1.0, 1.0),
        emission_strength=4.2,
    )

    # --- 1) AltarRuneStone (3-tier octagonal rune basin) ---
    bm_st = bmesh.new()
    tiers = [
        (0.47, 0.44, 0.10, 0.05),
        (0.40, 0.37, 0.11, 0.145),
        (0.35, 0.33, 0.07, 0.225),
    ]
    for r1, r2, h, zc in tiers:
        res = bmesh.ops.create_cone(bm_st, cap_ends=True, segments=8, radius1=r1, radius2=r2, depth=h)
        for v in res["verts"]:
            # Rotate 22.5 deg for flat cardinal faces
            ang = math.radians(22.5)
            nx = v.co.x * math.cos(ang) - v.co.y * math.sin(ang)
            ny = v.co.x * math.sin(ang) + v.co.y * math.cos(ang)
            v.co = Vector((nx, ny, v.co.z + zc))
    bmesh.ops.bevel(bm_st, geom=bm_st.edges, offset=0.012, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)

    st_mesh = bpy.data.meshes.new("AltarRuneStoneMesh")
    bm_st.to_mesh(st_mesh)
    bm_st.free()
    st_obj = bpy.data.objects.new("AltarRuneStone", st_mesh)
    st_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(st_obj)
    st_obj.data.materials.append(mat_stone)
    set_smooth(st_obj, False)
    apply_smart_uv(st_obj)

    # --- 2) GothicBronze (8 inward-arching ornate containment claws + ring collar) ---
    bm_br = bmesh.new()
    # Collar ring framing the crystal well
    segs = 24
    r_maj = 0.295
    r_min = 0.028
    torus_rings: list[list[bmesh.types.BMVert]] = []
    for i in range(segs):
        phi = i * math.tau / segs
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for j in range(8):
            th = j * math.tau / 8
            ct, st = math.cos(th), math.sin(th)
            rr = r_maj + r_min * ct
            ring.append(bm_br.verts.new((rr * cp, rr * sp, 0.265 + r_min * st)))
        torus_rings.append(ring)
    for i in range(segs):
        ni = (i + 1) % segs
        for j in range(8):
            nj = (j + 1) % 8
            bm_br.faces.new((torus_rings[i][j], torus_rings[ni][j], torus_rings[ni][nj], torus_rings[i][nj]))

    # 8 curved gothic claws reaching around the glowing crystal
    for k in range(8):
        ang = k * math.tau / 8
        ca, sa = math.cos(ang), math.sin(ang)
        claw_steps = 8
        claw_rings: list[list[bmesh.types.BMVert]] = []
        for s in range(claw_steps + 1):
            t = s / claw_steps
            rad = 0.42 - 0.17 * math.sin(t * math.pi * 0.65)
            z = 0.08 + t * 0.56
            w = 0.036 * (1.0 - 0.62 * t)
            th = 0.026 * (1.0 - 0.55 * t)
            pts = [
                (rad - th, -w, z),
                (rad + th, -w, z),
                (rad + th, w, z),
                (rad - th, w, z),
            ]
            claw_rings.append([bm_br.verts.new((lx * ca - ly * sa, lx * sa + ly * ca, lz)) for lx, ly, lz in pts])
        for s in range(claw_steps):
            for j in range(4):
                nj = (j + 1) % 4
                bm_br.faces.new((claw_rings[s][j], claw_rings[s][nj], claw_rings[s + 1][nj], claw_rings[s + 1][j]))
        bm_br.faces.new(list(reversed(claw_rings[0])))
        bm_br.faces.new(claw_rings[-1])

    bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)
    br_mesh = bpy.data.meshes.new("GothicBronzeGeyserMesh")
    bm_br.to_mesh(br_mesh)
    bm_br.free()
    br_obj = bpy.data.objects.new("GothicBronze", br_mesh)
    br_obj.location = (offset_x, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(br_obj)
    br_obj.data.materials.append(mat_bronze)
    set_smooth(br_obj, True)
    apply_smart_uv(br_obj)

    # --- 3) GeyserCrystal (faceted main spire + 4 angled shard crystals) ---
    bm_cr = bmesh.new()
    shards = [
        (0.0, 0.0, 0.44, 0.16, 0.02, 0.56, 0.0, 0.0),
        (0.11, 0.07, 0.34, 0.075, 0.01, 0.32, 0.24, -0.18),
        (-0.10, 0.08, 0.33, 0.068, 0.01, 0.29, -0.22, -0.20),
        (0.06, -0.11, 0.32, 0.065, 0.01, 0.27, 0.18, 0.26),
        (-0.08, -0.09, 0.35, 0.072, 0.01, 0.31, -0.20, 0.22),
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

    return [st_obj, br_obj, cr_obj]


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
    light_data.energy = 3.6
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
