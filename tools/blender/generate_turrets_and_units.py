"""Generate deterministic stylized low-poly turrets, units, and temple GLB assets.

Outputs (relative to repository root):
  - godot/assets/models/turret_cannon.glb      (< 2,500 tris)
  - godot/assets/models/turret_disc.glb        (< 2,500 tris)
  - godot/assets/models/turret_sun.glb         (< 2,500 tris)
  - godot/assets/models/turret_rain.glb        (< 2,500 tris)
  - godot/assets/models/turret_wind.glb        (< 2,500 tris)
  - godot/assets/models/unit_harvester.glb     (< 1,200 tris)
  - godot/assets/models/unit_high_priest.glb   (< 1,200 tris)
  - godot/assets/models/temple.glb             (< 2,500 tris)
  - tools/blender/previews/turrets_and_units.png (1280x720 ortho isometric lineup)

Coordinate convention:
  - 1.0m per grid tile.
  - Blender +Z up -> glTF/Godot +Y up (export_yup=True).
  - Blender +Y forward -> glTF/Godot -Z forward.
  - Asset origin sits at tile base center (z = 0 in Blender -> y = 0 in Godot).

Usage:
  blender --background --python tools/blender/generate_turrets_and_units.py
"""

from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "godot" / "assets" / "models"
PREVIEW_PATH = REPO_ROOT / "tools" / "blender" / "previews" / "turrets_and_units.png"


def clear_scene() -> None:
    """Reset Blender scene to a clean empty state."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_object_mode() -> None:
    """Ensure Blender is in OBJECT mode if an active object exists."""
    active = bpy.context.view_layer.objects.active
    if active is not None and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float = 0.78,
    metallic: float = 0.0,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Create a Principled BSDF material compatible with Blender 4.x and 5.x."""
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
    """Return shared cohesive NetStorm material palette."""
    return {
        "stone": make_material("Mat_SlateStone", (0.29, 0.33, 0.40, 1.0), roughness=0.76),
        "stone_light": make_material("Mat_LightStone", (0.46, 0.49, 0.52, 1.0), roughness=0.78),
        "ivory": make_material("Mat_IvoryStone", (0.76, 0.72, 0.63, 1.0), roughness=0.68),
        "dark_iron": make_material("Mat_DarkIron", (0.18, 0.20, 0.24, 1.0), roughness=0.45, metallic=0.68),
        "bronze": make_material("Mat_BronzeTrim", (0.58, 0.45, 0.25, 1.0), roughness=0.40, metallic=0.68),
        "gold": make_material("Mat_GoldAccent", (0.86, 0.67, 0.22, 1.0), roughness=0.30, metallic=0.85),
        "steel": make_material("Mat_DiscSteel", (0.72, 0.78, 0.85, 1.0), roughness=0.25, metallic=0.88),
        "robe": make_material("Mat_PriestRobe", (0.16, 0.25, 0.46, 1.0), roughness=0.80),
        "glow_cyan": make_material(
            "Mat_GlowCyan",
            (0.08, 0.78, 0.98, 1.0),
            roughness=0.18,
            metallic=0.10,
            emission_color=(0.06, 0.82, 1.0, 1.0),
            emission_strength=2.2,
        ),
        "glow_amber": make_material(
            "Mat_GlowAmber",
            (1.0, 0.62, 0.08, 1.0),
            roughness=0.16,
            metallic=0.08,
            emission_color=(1.0, 0.56, 0.06, 1.0),
            emission_strength=2.6,
        ),
        "glow_rain": make_material(
            "Mat_GlowStormBlue",
            (0.14, 0.46, 1.0, 1.0),
            roughness=0.18,
            metallic=0.12,
            emission_color=(0.12, 0.44, 1.0, 1.0),
            emission_strength=2.4,
        ),
        "glow_teal": make_material(
            "Mat_GlowTeal",
            (0.08, 0.86, 0.68, 1.0),
            roughness=0.18,
            metallic=0.10,
            emission_color=(0.08, 0.90, 0.70, 1.0),
            emission_strength=2.2,
        ),
    }


def apply_smart_uv(obj: bpy.types.Object) -> None:
    """Recalculate outward normals and generate non-overlapping Smart UVs."""
    ensure_object_mode()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def apply_bevel(obj: bpy.types.Object, width: float = 0.02, segments: int = 1) -> None:
    """Apply scale/rotation transforms and a clamped bevel modifier."""
    ensure_object_mode()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = width
        bev.segments = segments
        bev.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=bev.name)


def finalize_object(
    obj: bpy.types.Object,
    material: bpy.types.Material | None = None,
    bevel_width: float = 0.0,
    bevel_segments: int = 1,
) -> bpy.types.Object:
    """Apply transforms, optional bevel, material, outward normals, and Smart UVs."""
    apply_bevel(obj, width=bevel_width, segments=bevel_segments)
    if material is not None and material.name not in [m.name for m in obj.data.materials]:
        obj.data.materials.append(material)
    apply_smart_uv(obj)
    return obj


def create_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.02,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled box primitive centered at location."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return finalize_object(obj, material=material, bevel_width=bevel_width)


def create_cylinder(
    name: str,
    vertices: int,
    radius: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.015,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled cylinder primitive centered at location."""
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
    return finalize_object(obj, material=material, bevel_width=bevel_width)


def create_cone(
    name: str,
    vertices: int,
    radius1: float,
    radius2: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    bevel_width: float = 0.0,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a frustum/cone primitive centered at location."""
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
    return finalize_object(obj, material=material, bevel_width=bevel_width)


def create_icosphere(
    name: str,
    subdivisions: int,
    radius: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    """Create a low-poly icosphere."""
    ensure_object_mode()
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=subdivisions,
        radius=radius,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    return finalize_object(obj, material=material, bevel_width=0.0)


def create_bmesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Convert a BMesh into a scene object with consistent outward normals and Smart UVs."""
    ensure_object_mode()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    return finalize_object(obj, material=material, bevel_width=0.0)


def create_torus_ring(
    name: str,
    major_radius: float,
    minor_radius: float,
    major_segments: int,
    minor_segments: int,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a deterministic low-poly torus ring via BMesh."""
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for i in range(major_segments):
        theta = (2.0 * math.pi * i) / major_segments
        ct, st = math.cos(theta), math.sin(theta)
        loop: list[bmesh.types.BMVert] = []
        for j in range(minor_segments):
            phi = (2.0 * math.pi * j) / minor_segments
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_radius + minor_radius * cp
            x = r * ct
            y = r * st
            z = minor_radius * sp
            loop.append(bm.verts.new((x, y, z)))
        rings.append(loop)

    for i in range(major_segments):
        ni = (i + 1) % major_segments
        for j in range(minor_segments):
            nj = (j + 1) % minor_segments
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


def create_octa_crystal(
    name: str,
    radius: float,
    height: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    sides: int = 6,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a faceted double-pointed crystal centered at location."""
    bm = bmesh.new()
    half_h = height * 0.5
    top_v = bm.verts.new((0.0, 0.0, half_h))
    bot_v = bm.verts.new((0.0, 0.0, -half_h))
    mid_ring = [
        bm.verts.new(
            (
                radius * math.cos(2.0 * math.pi * i / sides),
                radius * math.sin(2.0 * math.pi * i / sides),
                0.0,
            )
        )
        for i in range(sides)
    ]
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((mid_ring[i], mid_ring[ni], top_v))
        bm.faces.new((mid_ring[ni], mid_ring[i], bot_v))

    return create_bmesh_object(name, bm, location, material, rotation=rotation)


def create_curved_buttress(
    name: str,
    start_r: float,
    end_r: float,
    height: float,
    width: float,
    thickness: float,
    angle_z: float,
    material: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a swept stone arch/buttress curving inward along radial angle_z."""
    bm = bmesh.new()
    steps = 5
    sections: list[list[bmesh.types.BMVert]] = []
    hw = width * 0.5
    ht = thickness * 0.5

    for s in range(steps + 1):
        t = s / steps
        # Gentle parabolic inward arch
        r = start_r + (end_r - start_r) * (t ** 0.72)
        z = height * math.sin(t * math.pi * 0.5)
        pts = [
            Vector((r - ht, -hw, z)),
            Vector((r + ht, -hw, z)),
            Vector((r + ht, hw, z)),
            Vector((r - ht, hw, z)),
        ]
        rot = Matrix.Rotation(angle_z, 3, "Z")
        sections.append([bm.verts.new(rot @ p) for p in pts])

    for s in range(steps):
        for j in range(4):
            nj = (j + 1) % 4
            bm.faces.new((sections[s][j], sections[s][nj], sections[s + 1][nj], sections[s + 1][j]))
    bm.faces.new(list(reversed(sections[0])))
    bm.faces.new(sections[-1])

    return create_bmesh_object(name, bm, location, material)


def create_octagonal_pedestal(
    prefix: str,
    pal: dict[str, bpy.types.Material],
    base_radius: float = 0.40,
    base_height: float = 0.18,
    collar_radius: float = 0.30,
    collar_height: float = 0.05,
) -> list[bpy.types.Object]:
    """Build a standard beveled octagonal stone base + bronze collar grounded at z=0."""
    objs: list[bpy.types.Object] = []
    base = create_cylinder(
        f"{prefix}_Base",
        vertices=8,
        radius=base_radius,
        depth=base_height,
        location=(0.0, 0.0, base_height * 0.5),
        material=pal["stone"],
        bevel_width=0.025,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(base)

    collar = create_cylinder(
        f"{prefix}_Collar",
        vertices=8,
        radius=collar_radius,
        depth=collar_height,
        location=(0.0, 0.0, base_height + collar_height * 0.5 - 0.005),
        material=pal["bronze"],
        bevel_width=0.01,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(collar)
    return objs


# ---------------------------------------------------------------------------
# 1. Cannon Turret
# ---------------------------------------------------------------------------
def build_turret_cannon() -> list[bpy.types.Object]:
    """Beveled octagonal base, armored turret housing, twin stout barrels pointing +Y."""
    pal = get_palette()
    objs = create_octagonal_pedestal("Cannon", pal, base_radius=0.41, base_height=0.18, collar_radius=0.31, collar_height=0.05)

    # Armored turret body
    body = create_box(
        "Cannon_Body",
        size=(0.44, 0.48, 0.24),
        location=(0.0, -0.04, 0.34),
        material=pal["stone_light"],
        bevel_width=0.03,
    )
    objs.append(body)

    # Rear bronze breech counterweight (-Y)
    breech = create_box(
        "Cannon_Breech",
        size=(0.30, 0.14, 0.18),
        location=(0.0, -0.28, 0.35),
        material=pal["bronze"],
        bevel_width=0.018,
    )
    objs.append(breech)

    # Side bronze armor cheeks
    for sx in (-0.24, 0.24):
        cheek = create_box(
            f"Cannon_Cheek_{sx:+.0f}",
            size=(0.07, 0.34, 0.16),
            location=(sx, -0.03, 0.33),
            material=pal["bronze"],
            bevel_width=0.012,
        )
        objs.append(cheek)

    # Top armored hatch
    hatch = create_cylinder(
        "Cannon_Hatch",
        vertices=8,
        radius=0.13,
        depth=0.06,
        location=(0.0, -0.06, 0.48),
        material=pal["dark_iron"],
        bevel_width=0.01,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(hatch)

    # Twin cannon barrels pointing +Y (Blender forward / Godot -Z)
    for bx in (-0.10, 0.10):
        barrel = create_cylinder(
            f"Cannon_Barrel_{bx:+.0f}",
            vertices=12,
            radius=0.058,
            depth=0.38,
            location=(bx, 0.30, 0.36),
            material=pal["dark_iron"],
            bevel_width=0.008,
            rotation=(math.radians(90.0), 0.0, 0.0),
        )
        objs.append(barrel)

        muzzle = create_cylinder(
            f"Cannon_Muzzle_{bx:+.0f}",
            vertices=12,
            radius=0.076,
            depth=0.06,
            location=(bx, 0.46, 0.36),
            material=pal["bronze"],
            bevel_width=0.01,
            rotation=(math.radians(90.0), 0.0, 0.0),
        )
        objs.append(muzzle)

    return objs


# ---------------------------------------------------------------------------
# 2. Disc Thrower Turret
# ---------------------------------------------------------------------------
def build_turret_disc() -> list[bpy.types.Object]:
    """Beveled pedestal, rotating launcher cradle, and sleek floating metallic disc."""
    pal = get_palette()
    objs = create_octagonal_pedestal("Disc", pal, base_radius=0.40, base_height=0.17, collar_radius=0.29, collar_height=0.05)

    # Rotating turret yoke base
    yoke = create_box(
        "Disc_Yoke",
        size=(0.38, 0.34, 0.14),
        location=(0.0, -0.04, 0.28),
        material=pal["dark_iron"],
        bevel_width=0.02,
    )
    objs.append(yoke)

    # Twin emitter jaws angled slightly upward toward +Y
    jaw_pitch = math.radians(10.0)
    for sx in (-0.23, 0.23):
        jaw = create_box(
            f"Disc_Jaw_{sx:+.0f}",
            size=(0.09, 0.52, 0.11),
            location=(sx, 0.09, 0.39),
            material=pal["bronze"],
            bevel_width=0.015,
            rotation=(jaw_pitch, 0.0, 0.0),
        )
        objs.append(jaw)

        rail = create_box(
            f"Disc_Rail_{sx:+.0f}",
            size=(0.025, 0.42, 0.035),
            location=(sx * 0.80, 0.10, 0.40),
            material=pal["glow_cyan"],
            bevel_width=0.005,
            rotation=(jaw_pitch, 0.0, 0.0),
        )
        objs.append(rail)

    # Rear capacitor coil
    coil = create_cylinder(
        "Disc_Capacitor",
        vertices=10,
        radius=0.11,
        depth=0.16,
        location=(0.0, -0.18, 0.38),
        material=pal["stone_light"],
        bevel_width=0.012,
    )
    objs.append(coil)

    # Sleek metallic floating disc inside the emitter jaws
    disc = create_cylinder(
        "Disc_Projectile",
        vertices=16,
        radius=0.17,
        depth=0.035,
        location=(0.0, 0.15, 0.41),
        material=pal["steel"],
        bevel_width=0.012,
        rotation=(jaw_pitch, 0.0, 0.0),
    )
    objs.append(disc)

    disc_core = create_cylinder(
        "Disc_CoreGlow",
        vertices=12,
        radius=0.075,
        depth=0.045,
        location=(0.0, 0.15, 0.41),
        material=pal["glow_cyan"],
        bevel_width=0.005,
        rotation=(jaw_pitch, 0.0, 0.0),
    )
    objs.append(disc_core)

    return objs


# ---------------------------------------------------------------------------
# 3. Sun Turret
# ---------------------------------------------------------------------------
def build_turret_sun() -> list[bpy.types.Object]:
    """Tall slender stylized obelisk tower with golden solar rings and glowing amber sun orb."""
    pal = get_palette()
    objs = create_octagonal_pedestal("Sun", pal, base_radius=0.39, base_height=0.18, collar_radius=0.28, collar_height=0.05)

    # Tapered 4-sided obelisk spire
    spire = create_cone(
        "Sun_ObeliskSpire",
        vertices=4,
        radius1=0.24,
        radius2=0.09,
        depth=0.72,
        location=(0.0, 0.0, 0.58),
        material=pal["ivory"],
        bevel_width=0.015,
        rotation=(0.0, 0.0, math.radians(45.0)),
    )
    objs.append(spire)

    # Four vertical bronze ribs
    for angle in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        rx = 0.14 * math.cos(angle)
        ry = 0.14 * math.sin(angle)
        rib = create_box(
            f"Sun_Rib_{angle:.2f}",
            size=(0.045, 0.045, 0.62),
            location=(rx, ry, 0.52),
            material=pal["bronze"],
            bevel_width=0.008,
            rotation=(0.0, 0.0, angle),
        )
        objs.append(rib)

    # Crown cradle cap
    crown = create_cylinder(
        "Sun_Crown",
        vertices=8,
        radius=0.12,
        depth=0.06,
        location=(0.0, 0.0, 0.94),
        material=pal["gold"],
        bevel_width=0.01,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(crown)

    # Crossed golden solar rings framing the sun orb
    ring_a = create_torus_ring(
        "Sun_SolarRingA",
        major_radius=0.22,
        minor_radius=0.018,
        major_segments=18,
        minor_segments=6,
        location=(0.0, 0.0, 1.12),
        material=pal["gold"],
        rotation=(math.radians(62.0), 0.0, math.radians(25.0)),
    )
    objs.append(ring_a)

    ring_b = create_torus_ring(
        "Sun_SolarRingB",
        major_radius=0.18,
        minor_radius=0.015,
        major_segments=16,
        minor_segments=6,
        location=(0.0, 0.0, 1.12),
        material=pal["gold"],
        rotation=(math.radians(-62.0), math.radians(20.0), math.radians(-30.0)),
    )
    objs.append(ring_b)

    # Glowing amber sun orb at apex
    orb = create_icosphere(
        "Sun_Orb",
        subdivisions=2,
        radius=0.12,
        location=(0.0, 0.0, 1.12),
        material=pal["glow_amber"],
    )
    objs.append(orb)

    return objs


# ---------------------------------------------------------------------------
# 4. Rain Turret
# ---------------------------------------------------------------------------
def build_turret_rain() -> list[bpy.types.Object]:
    """Arched stone-and-slate reservoir spire topped with storm-blue crystal dish and cloud ring."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Reservoir basin base
    basin = create_cylinder(
        "Rain_Basin",
        vertices=10,
        radius=0.40,
        depth=0.20,
        location=(0.0, 0.0, 0.10),
        material=pal["stone"],
        bevel_width=0.02,
    )
    objs.append(basin)

    # Glowing reservoir pool
    pool = create_cylinder(
        "Rain_Pool",
        vertices=10,
        radius=0.26,
        depth=0.04,
        location=(0.0, 0.0, 0.20),
        material=pal["glow_rain"],
        bevel_width=0.0,
    )
    objs.append(pool)

    # 4 arched buttress ribs rising toward central collector column
    for idx in range(4):
        ang = math.radians(45.0 + idx * 90.0)
        arch = create_curved_buttress(
            f"Rain_Arch_{idx}",
            start_r=0.33,
            end_r=0.12,
            height=0.68,
            width=0.09,
            thickness=0.075,
            angle_z=ang,
            material=pal["stone_light"],
            location=(0.0, 0.0, 0.16),
        )
        objs.append(arch)

    # Central slender bronze conduit
    conduit = create_cylinder(
        "Rain_Conduit",
        vertices=8,
        radius=0.085,
        depth=0.66,
        location=(0.0, 0.0, 0.52),
        material=pal["bronze"],
        bevel_width=0.01,
    )
    objs.append(conduit)

    # Upper collector dish
    dish = create_cone(
        "Rain_Dish",
        vertices=10,
        radius1=0.13,
        radius2=0.30,
        depth=0.12,
        location=(0.0, 0.0, 0.88),
        material=pal["dark_iron"],
        bevel_width=0.01,
    )
    objs.append(dish)

    # Storm-blue glowing cloud/energy ring around top dish
    cloud_ring = create_torus_ring(
        "Rain_CloudRing",
        major_radius=0.28,
        minor_radius=0.032,
        major_segments=16,
        minor_segments=6,
        location=(0.0, 0.0, 0.96),
        material=pal["glow_rain"],
    )
    objs.append(cloud_ring)

    # Central storm crystal cluster
    crystal = create_octa_crystal(
        "Rain_Crystal",
        radius=0.11,
        height=0.30,
        location=(0.0, 0.0, 1.03),
        material=pal["glow_rain"],
        sides=6,
    )
    objs.append(crystal)

    return objs


# ---------------------------------------------------------------------------
# 5. Wind Turret
# ---------------------------------------------------------------------------
def build_turret_wind() -> list[bpy.types.Object]:
    """Tall bronze-and-ivory wind vane/turbine pylon with angled curved rotor blades and teal core."""
    pal = get_palette()
    objs = create_octagonal_pedestal("Wind", pal, base_radius=0.38, base_height=0.18, collar_radius=0.27, collar_height=0.05)

    # Ivory tapered pylon
    pylon = create_cone(
        "Wind_Pylon",
        vertices=8,
        radius1=0.19,
        radius2=0.10,
        depth=0.66,
        location=(0.0, 0.0, 0.54),
        material=pal["ivory"],
        bevel_width=0.012,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(pylon)

    # Horizontal turbine nacelle aligned along Y (+Y front rotor, -Y tail vane)
    nacelle = create_cylinder(
        "Wind_Nacelle",
        vertices=10,
        radius=0.11,
        depth=0.38,
        location=(0.0, -0.02, 0.92),
        material=pal["bronze"],
        bevel_width=0.015,
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    objs.append(nacelle)

    # Tail vane fin (-Y)
    tail_fin = create_box(
        "Wind_TailVane",
        size=(0.035, 0.24, 0.26),
        location=(0.0, -0.26, 0.98),
        material=pal["gold"],
        bevel_width=0.008,
        rotation=(math.radians(-12.0), 0.0, 0.0),
    )
    objs.append(tail_fin)

    # Teal energy core glowing at the front hub & pylon collar
    hub_core = create_icosphere(
        "Wind_TealCore",
        subdivisions=2,
        radius=0.09,
        location=(0.0, 0.19, 0.92),
        material=pal["glow_teal"],
    )
    objs.append(hub_core)

    throat_ring = create_torus_ring(
        "Wind_ThroatGlow",
        major_radius=0.13,
        minor_radius=0.022,
        major_segments=14,
        minor_segments=6,
        location=(0.0, 0.0, 0.78),
        material=pal["glow_teal"],
    )
    objs.append(throat_ring)

    # 3 angled curved rotor blades rotating around the Y axis at y = +0.18, z = 0.92
    for idx in range(3):
        blade_angle = math.radians(idx * 120.0 + 18.0)
        bm = bmesh.new()
        steps = 4
        sections: list[list[bmesh.types.BMVert]] = []
        for s in range(steps + 1):
            t = s / steps
            radial = 0.06 + 0.34 * t
            chord = 0.085 * (1.0 - 0.35 * t)
            sweep_x = 0.05 * (t ** 1.6)
            pitch = math.radians(24.0 + 14.0 * t)
            local_pts = [
                Vector((-chord * 0.5, -0.012, 0.0)),
                Vector((chord * 0.5, -0.012, 0.0)),
                Vector((chord * 0.5, 0.012, 0.0)),
                Vector((-chord * 0.5, 0.012, 0.0)),
            ]
            pitch_mat = Matrix.Rotation(pitch, 3, "Z")
            blade_rot = Matrix.Rotation(blade_angle, 3, "Y")
            ring: list[bmesh.types.BMVert] = []
            for p in local_pts:
                pp = pitch_mat @ p
                world_p = blade_rot @ Vector((pp.x + sweep_x, pp.y, radial))
                ring.append(bm.verts.new(world_p))
            sections.append(ring)

        for s in range(steps):
            for j in range(4):
                nj = (j + 1) % 4
                bm.faces.new((sections[s][j], sections[s][nj], sections[s + 1][nj], sections[s + 1][j]))
        bm.faces.new(list(reversed(sections[0])))
        bm.faces.new(sections[-1])

        blade_obj = create_bmesh_object(
            f"Wind_Blade_{idx}",
            bm,
            location=(0.0, 0.18, 0.92),
            material=pal["ivory"],
        )
        objs.append(blade_obj)

    return objs


# ---------------------------------------------------------------------------
# 6. Harvester Unit
# ---------------------------------------------------------------------------
def build_unit_harvester() -> list[bpy.types.Object]:
    """Compact stylized collector cart with glowing cyan storm-power tank and bronze trim."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Main cart chassis
    chassis = create_box(
        "Harvester_Chassis",
        size=(0.38, 0.48, 0.15),
        location=(0.0, 0.0, 0.17),
        material=pal["stone"],
        bevel_width=0.02,
    )
    objs.append(chassis)

    # Bronze front bumper/cowling (+Y)
    bumper = create_box(
        "Harvester_Bumper",
        size=(0.42, 0.10, 0.10),
        location=(0.0, 0.25, 0.14),
        material=pal["bronze"],
        bevel_width=0.015,
    )
    objs.append(bumper)

    # Twin collector prongs pointing +Y
    for px in (-0.13, 0.13):
        prong = create_box(
            f"Harvester_Prong_{px:+.0f}",
            size=(0.055, 0.18, 0.055),
            location=(px, 0.34, 0.12),
            material=pal["gold"],
            bevel_width=0.008,
        )
        objs.append(prong)

    # 4 grounded wheels touching z = 0.0 (radius 0.105 at z = 0.105)
    for wx in (-0.23, 0.23):
        for wy in (-0.16, 0.16):
            wheel = create_cylinder(
                f"Harvester_Wheel_{wx:+.0f}_{wy:+.0f}",
                vertices=10,
                radius=0.105,
                depth=0.075,
                location=(wx, wy, 0.105),
                material=pal["dark_iron"],
                bevel_width=0.012,
                rotation=(0.0, math.radians(90.0), 0.0),
            )
            objs.append(wheel)

    # Glowing cyan Storm Power tank mounted on the rear deck
    tank = create_cylinder(
        "Harvester_StormTank",
        vertices=12,
        radius=0.125,
        depth=0.28,
        location=(0.0, -0.08, 0.36),
        material=pal["glow_cyan"],
        bevel_width=0.015,
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    objs.append(tank)

    # Bronze tank straps
    for sy in (-0.15, -0.01):
        strap = create_cylinder(
            f"Harvester_TankStrap_{sy:+.2f}",
            vertices=12,
            radius=0.138,
            depth=0.04,
            location=(0.0, sy, 0.36),
            material=pal["bronze"],
            bevel_width=0.006,
            rotation=(math.radians(90.0), 0.0, 0.0),
        )
        objs.append(strap)

    # Front cab sensor hood
    cab = create_box(
        "Harvester_Cab",
        size=(0.24, 0.15, 0.12),
        location=(0.0, 0.14, 0.29),
        material=pal["bronze"],
        bevel_width=0.018,
    )
    objs.append(cab)

    return objs


# ---------------------------------------------------------------------------
# 7. High Priest Unit
# ---------------------------------------------------------------------------
def build_unit_high_priest() -> list[bpy.types.Object]:
    """Heroic stylized robed figure with layered mantle, golden halo/headdress, and glowing staff."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Grounded ceremonial plinth / flared lower robe
    robe_lower = create_cone(
        "Priest_RobeLower",
        vertices=10,
        radius1=0.24,
        radius2=0.15,
        depth=0.46,
        location=(0.0, 0.0, 0.23),
        material=pal["robe"],
        bevel_width=0.012,
    )
    objs.append(robe_lower)

    # Golden hem belt
    belt = create_cylinder(
        "Priest_Belt",
        vertices=10,
        radius=0.16,
        depth=0.06,
        location=(0.0, 0.0, 0.45),
        material=pal["gold"],
        bevel_width=0.008,
    )
    objs.append(belt)

    # Upper torso & layered ivory mantle
    torso = create_cone(
        "Priest_Torso",
        vertices=10,
        radius1=0.15,
        radius2=0.18,
        depth=0.26,
        location=(0.0, 0.0, 0.58),
        material=pal["ivory"],
        bevel_width=0.012,
    )
    objs.append(torso)

    # Broad ceremonial pauldrons/shoulders
    shoulders = create_box(
        "Priest_Shoulders",
        size=(0.44, 0.22, 0.10),
        location=(0.0, 0.0, 0.67),
        material=pal["gold"],
        bevel_width=0.02,
    )
    objs.append(shoulders)

    # Ceremonial front stole
    stole = create_box(
        "Priest_Stole",
        size=(0.10, 0.05, 0.34),
        location=(0.0, 0.15, 0.45),
        material=pal["gold"],
        bevel_width=0.008,
    )
    objs.append(stole)

    # Hooded head
    head = create_icosphere(
        "Priest_Head",
        subdivisions=2,
        radius=0.105,
        location=(0.0, 0.01, 0.81),
        material=pal["ivory"],
    )
    objs.append(head)

    # Golden ceremonial headdress / halo arc behind head
    halo = create_torus_ring(
        "Priest_Halo",
        major_radius=0.17,
        minor_radius=0.020,
        major_segments=14,
        minor_segments=6,
        location=(0.0, -0.05, 0.85),
        material=pal["gold"],
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    objs.append(halo)

    crown_crest = create_octa_crystal(
        "Priest_CrownCrest",
        radius=0.05,
        height=0.14,
        location=(0.0, 0.01, 0.96),
        material=pal["gold"],
        sides=4,
    )
    objs.append(crown_crest)

    # Ceremonial staff on right side (+X, slightly +Y)
    staff_shaft = create_cylinder(
        "Priest_StaffShaft",
        vertices=8,
        radius=0.022,
        depth=0.94,
        location=(0.24, 0.08, 0.49),
        material=pal["gold"],
        bevel_width=0.0,
    )
    objs.append(staff_shaft)

    staff_orb = create_octa_crystal(
        "Priest_StaffCrystal",
        radius=0.075,
        height=0.18,
        location=(0.24, 0.08, 1.01),
        material=pal["glow_cyan"],
        sides=6,
    )
    objs.append(staff_orb)

    return objs


# ---------------------------------------------------------------------------
# 8. Temple
# ---------------------------------------------------------------------------
def build_temple() -> list[bpy.types.Object]:
    """Grand tiered NetStorm temple on 1.0m footprint with 4 pillars, arched roof, and hovering crystal core."""
    pal = get_palette()
    objs: list[bpy.types.Object] = []

    # Stepped beveled stone dais (2 tiers)
    dais_lower = create_box(
        "Temple_DaisLower",
        size=(0.96, 0.96, 0.12),
        location=(0.0, 0.0, 0.06),
        material=pal["stone"],
        bevel_width=0.02,
    )
    objs.append(dais_lower)

    dais_upper = create_box(
        "Temple_DaisUpper",
        size=(0.82, 0.82, 0.10),
        location=(0.0, 0.0, 0.16),
        material=pal["stone_light"],
        bevel_width=0.018,
    )
    objs.append(dais_upper)

    # Front ceremonial step (+Y)
    front_step = create_box(
        "Temple_FrontStep",
        size=(0.36, 0.14, 0.08),
        location=(0.0, 0.44, 0.10),
        material=pal["bronze"],
        bevel_width=0.012,
    )
    objs.append(front_step)

    # Inner altar ring on dais
    altar_ring = create_cylinder(
        "Temple_AltarRing",
        vertices=12,
        radius=0.19,
        depth=0.06,
        location=(0.0, 0.0, 0.23),
        material=pal["bronze"],
        bevel_width=0.01,
    )
    objs.append(altar_ring)

    # 4 corner stone pillars with bronze capitals
    for px in (-0.32, 0.32):
        for py in (-0.32, 0.32):
            pillar = create_box(
                f"Temple_Pillar_{px:+.0f}_{py:+.0f}",
                size=(0.12, 0.12, 0.62),
                location=(px, py, 0.52),
                material=pal["ivory"],
                bevel_width=0.015,
            )
            objs.append(pillar)

            cap = create_box(
                f"Temple_Capital_{px:+.0f}_{py:+.0f}",
                size=(0.16, 0.16, 0.07),
                location=(px, py, 0.84),
                material=pal["bronze"],
                bevel_width=0.012,
            )
            objs.append(cap)

    # Arched / vaulted sanctuary roof entablature + stepped pagoda dome
    roof_frame = create_box(
        "Temple_RoofFrame",
        size=(0.86, 0.86, 0.11),
        location=(0.0, 0.0, 0.91),
        material=pal["stone"],
        bevel_width=0.025,
    )
    objs.append(roof_frame)

    roof_tier1 = create_cone(
        "Temple_RoofTier1",
        vertices=8,
        radius1=0.48,
        radius2=0.30,
        depth=0.16,
        location=(0.0, 0.0, 1.04),
        material=pal["bronze"],
        bevel_width=0.015,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(roof_tier1)

    roof_tier2 = create_cone(
        "Temple_RoofTier2",
        vertices=8,
        radius1=0.28,
        radius2=0.09,
        depth=0.16,
        location=(0.0, 0.0, 1.18),
        material=pal["stone_light"],
        bevel_width=0.012,
        rotation=(0.0, 0.0, math.radians(22.5)),
    )
    objs.append(roof_tier2)

    finial = create_octa_crystal(
        "Temple_Finial",
        radius=0.06,
        height=0.18,
        location=(0.0, 0.0, 1.33),
        material=pal["gold"],
        sides=4,
    )
    objs.append(finial)

    # Hovering glowing crystal core inside sanctuary
    core = create_octa_crystal(
        "Temple_CoreCrystal",
        radius=0.16,
        height=0.38,
        location=(0.0, 0.0, 0.56),
        material=pal["glow_cyan"],
        sides=6,
    )
    objs.append(core)

    core_ring = create_torus_ring(
        "Temple_CoreRing",
        major_radius=0.21,
        minor_radius=0.016,
        major_segments=16,
        minor_segments=6,
        location=(0.0, 0.0, 0.56),
        material=pal["gold"],
        rotation=(math.radians(25.0), math.radians(15.0), 0.0),
    )
    objs.append(core_ring)

    return objs


# ---------------------------------------------------------------------------
# Export, Verification & Lineup Preview
# ---------------------------------------------------------------------------
def count_tris(objs: list[bpy.types.Object]) -> tuple[int, int]:
    """Return total vertex and triangle counts across mesh objects."""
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
    """Validate triangle budget and export selected mesh objects to GLB."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ensure_object_mode()
    verts, tris = count_tris(objs)
    print(f"[turrets_and_units] {filename}: verts={verts}, tris={tris} (budget < {tri_budget})")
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
    print(f"[turrets_and_units] exported {out_path}")


def shift_objects(objs: list[bpy.types.Object], dx: float, dy: float) -> None:
    """Translate a list of asset objects on the horizontal grid plane."""
    for obj in objs:
        obj.location.x += dx
        obj.location.y += dy


def render_lineup_preview(preview_path: Path) -> None:
    """Render a 1280x720 ortho isometric lineup of all 8 assets."""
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
    cam_data.ortho_scale = 7.4
    cam_obj = bpy.data.objects.new(name="PreviewCam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    cam_pos = Vector((6.2, -6.2, 5.6))
    cam_target = Vector((0.0, 0.0, 0.48))
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (cam_target - cam_pos).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    key_data = bpy.data.lights.new(name="KeyLight", type="SUN")
    key_data.energy = 3.2
    key_obj = bpy.data.objects.new(name="KeyLight", object_data=key_data)
    scene.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(45.0), math.radians(15.0), math.radians(30.0))

    fill_data = bpy.data.lights.new(name="FillLight", type="SUN")
    fill_data.energy = 0.9
    fill_obj = bpy.data.objects.new(name="FillLight", object_data=fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(60.0), 0.0, math.radians(-120.0))

    bpy.ops.render.render(write_still=True)
    print(f"[turrets_and_units] preview rendered to {preview_path}")


ASSET_SPECS = [
    ("turret_cannon.glb", 2500, build_turret_cannon),
    ("turret_disc.glb", 2500, build_turret_disc),
    ("turret_sun.glb", 2500, build_turret_sun),
    ("turret_rain.glb", 2500, build_turret_rain),
    ("turret_wind.glb", 2500, build_turret_wind),
    ("unit_harvester.glb", 1200, build_unit_harvester),
    ("unit_high_priest.glb", 1200, build_unit_high_priest),
    ("temple.glb", 2500, build_temple),
]


def main() -> None:
    """Build and export all 8 GLB assets, then render the 2-row isometric lineup."""
    for filename, tri_budget, builder in ASSET_SPECS:
        clear_scene()
        objs = builder()
        export_objects_glb(objs, filename, tri_budget=tri_budget)

    # Arrange all 8 assets cleanly in two camera-aligned rows (zero isometric overlap)
    clear_scene()
    cam_right = Vector((math.cos(math.radians(45.0)), math.sin(math.radians(45.0)), 0.0))
    cam_up_xy = Vector((-math.sin(math.radians(45.0)), math.cos(math.radians(45.0)), 0.0))
    cols = (-2.25, -0.75, 0.75, 2.25)
    rows = (1.45, -1.35)

    for idx, (_filename, _budget, builder) in enumerate(ASSET_SPECS):
        row = idx // 4
        col = idx % 4
        pos = cam_right * cols[col] + cam_up_xy * rows[row]
        objs = builder()
        shift_objects(objs, pos.x, pos.y)

    render_lineup_preview(PREVIEW_PATH)


if __name__ == "__main__":
    main()
