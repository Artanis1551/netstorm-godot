#!/usr/bin/env python3
"""Deterministic pure-Python + Pillow generator for seamless 512x512 PBR texture sets.

Generates albedo, OpenGL (+Y) tangent-space normal, roughness, and ambient occlusion
maps under godot/assets/textures/ for:
  - island_stone
  - bridge_deck
  - turret_metal

Every layer uses periodic/modulo coordinate math and wrapped padding so all 4 maps
per material align pixel-for-pixel and tile seamlessly with zero edge discontinuities.
"""

from __future__ import annotations

import array
import math
import os
import random
from pathlib import Path
from PIL import Image, ImageFilter

SIZE = 512
ROOT_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT_DIR / "godot" / "assets" / "textures"


def clamp01(v: float) -> float:
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def clamp255(v: float) -> int:
    if v <= 0.0:
        return 0
    if v >= 255.0:
        return 255
    return int(round(v))


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = clamp01((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_rgb(
    c0: tuple[float, float, float],
    c1: tuple[float, float, float],
    t: float,
) -> tuple[float, float, float]:
    return (
        c0[0] + (c1[0] - c0[0]) * t,
        c0[1] + (c1[1] - c0[1]) * t,
        c0[2] + (c1[2] - c0[2]) * t,
    )


def hash2i(a: int, b: int, seed: int) -> float:
    """Deterministic hash in [0, 1) for integer coordinates."""
    n = (a * 374761393 + b * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return n / 4294967296.0


def periodic_noise(seed: int, gx: int, gy: int, size: int = SIZE) -> array.array:
    """Generate a seamlessly tileable [0, 1] bicubic noise layer of shape (size, size)."""
    if size % gx != 0 or size % gy != 0:
        raise ValueError(f"Grid ({gx}, {gy}) must divide size {size} for exact periodicity.")

    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(gx)] for _ in range(gy)]
    pad = 4
    w_in = gx + 2 * pad
    h_in = gy + 2 * pad
    sx = size // gx
    sy = size // gy

    padded = array.array("f")
    for y in range(-pad, gy + pad):
        row = grid[y % gy]
        for x in range(-pad, gx + pad):
            padded.append(row[x % gx])

    im = Image.new("F", (w_in, h_in))
    im.frombytes(padded.tobytes())
    resized = im.resize((w_in * sx, h_in * sy), Image.Resampling.BICUBIC)
    cropped = resized.crop((pad * sx, pad * sy, pad * sx + size, pad * sy + size))
    raw = array.array("f", cropped.tobytes())
    for i, val in enumerate(raw):
        if val < 0.0:
            raw[i] = 0.0
        elif val > 1.0:
            raw[i] = 1.0
    return raw


def periodic_fbm(
    seed: int,
    octaves: list[tuple[int, int, float]],
    size: int = SIZE,
) -> array.array:
    """Combine weighted periodic noise octaves into a normalized [0, 1] fBm array."""
    n_px = size * size
    acc = array.array("f", [0.0]) * n_px
    total_w = 0.0
    for idx, (gx, gy, weight) in enumerate(octaves):
        layer = periodic_noise(seed + idx * 1013, gx, gy, size=size)
        for i in range(n_px):
            acc[i] += layer[i] * weight
        total_w += weight

    inv = 1.0 / total_w if total_w > 0.0 else 1.0
    for i in range(n_px):
        acc[i] = clamp01(acc[i] * inv)
    return acc


def periodic_gaussian_blur_l(
    values: array.array,
    radius: float,
    size: int = SIZE,
) -> array.array:
    """Periodically padded Pillow GaussianBlur returning float [0, 1] values."""
    pad = max(8, int(math.ceil(radius * 3.0)) + 2)
    padded_size = size + 2 * pad
    src_bytes = bytearray(clamp255(v * 255.0) for v in values)
    pad_bytes = bytearray(padded_size * padded_size)

    for py in range(padded_size):
        sy = (py - pad) % size
        src_row_off = sy * size
        dst_row_off = py * padded_size
        for px in range(padded_size):
            sx = (px - pad) % size
            pad_bytes[dst_row_off + px] = src_bytes[src_row_off + sx]

    im = Image.frombytes("L", (padded_size, padded_size), bytes(pad_bytes))
    blurred = im.filter(ImageFilter.GaussianBlur(radius=radius))
    cropped = blurred.crop((pad, pad, pad + size, pad + size))
    out_bytes = cropped.tobytes()
    inv = 1.0 / 255.0
    return array.array("f", (b * inv for b in out_bytes))


def derive_normal_image(
    height: array.array,
    strength: float,
    size: int = SIZE,
) -> Image.Image:
    """Derive OpenGL (+Y) tangent-space normal map using periodic 3x3 Sobel gradients."""
    out = bytearray(size * size * 3)
    for y in range(size):
        ym = ((y - 1) % size) * size
        yc = y * size
        yp = ((y + 1) % size) * size
        for x in range(size):
            xm = (x - 1) % size
            xp = (x + 1) % size

            tl = height[ym + xm]
            tc = height[ym + x]
            tr = height[ym + xp]
            ml = height[yc + xm]
            mr = height[yc + xp]
            bl = height[yp + xm]
            bc = height[yp + x]
            br = height[yp + xp]

            # Image +x is +U (right); image +y is down (-V in OpenGL).
            # OpenGL +Y normal convention: ny = -dH/dV_up = +dH/dy_img.
            gx = (tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl)
            gy = (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr)

            nx = -gx * strength
            ny = gy * strength
            nz = 1.0
            inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            nx *= inv_len
            ny *= inv_len
            nz *= inv_len

            idx = (yc + x) * 3
            out[idx] = clamp255((nx * 0.5 + 0.5) * 255.0)
            out[idx + 1] = clamp255((ny * 0.5 + 0.5) * 255.0)
            out[idx + 2] = clamp255((nz * 0.5 + 0.5) * 255.0)

    return Image.frombytes("RGB", (size, size), bytes(out))


def derive_ao_image(
    height: array.array,
    cavity_strength: float = 1.35,
    broad_strength: float = 0.75,
    recess_floor: float = 0.45,
    min_ao: float = 0.42,
    size: int = SIZE,
) -> Image.Image:
    """Derive seamless grayscale ambient occlusion from multi-scale blurred height."""
    blur_fine = periodic_gaussian_blur_l(height, radius=5.0, size=size)
    blur_broad = periodic_gaussian_blur_l(height, radius=16.0, size=size)

    out = bytearray(size * size)
    for i in range(size * size):
        h = height[i]
        cav_fine = max(0.0, blur_fine[i] - h)
        cav_broad = max(0.0, blur_broad[i] - h)
        recess = max(0.0, recess_floor - h)
        occ = cav_fine * cavity_strength + cav_broad * broad_strength + recess * 0.55
        ao = clamp01(1.0 - occ)
        ao = min_ao + (1.0 - min_ao) * ao
        out[i] = clamp255(ao * 255.0)

    return Image.frombytes("L", (size, size), bytes(out))


def save_material_set(
    name: str,
    albedo_rgb: bytearray,
    height: array.array,
    roughness_vals: array.array,
    normal_strength: float,
    ao_params: tuple[float, float, float, float],
    size: int = SIZE,
) -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    albedo_img = Image.frombytes("RGB", (size, size), bytes(albedo_rgb))
    normal_img = derive_normal_image(height, strength=normal_strength, size=size)
    rough_bytes = bytes(clamp255(r * 255.0) for r in roughness_vals)
    rough_img = Image.frombytes("L", (size, size), rough_bytes)
    ao_img = derive_ao_image(
        height,
        cavity_strength=ao_params[0],
        broad_strength=ao_params[1],
        recess_floor=ao_params[2],
        min_ao=ao_params[3],
        size=size,
    )

    paths = [
        OUT_DIR / f"{name}_albedo.png",
        OUT_DIR / f"{name}_normal.png",
        OUT_DIR / f"{name}_roughness.png",
        OUT_DIR / f"{name}_ao.png",
    ]
    albedo_img.save(paths[0], format="PNG")
    normal_img.save(paths[1], format="PNG")
    rough_img.save(paths[2], format="PNG")
    ao_img.save(paths[3], format="PNG")
    return paths


def generate_island_stone(size: int = SIZE) -> list[Path]:
    """Stylized weathered slate-gray ashlar flagstones with subtle moss/dust."""
    warp_u = periodic_fbm(101, [(4, 4, 0.65), (8, 8, 0.35)], size)
    warp_v = periodic_fbm(202, [(4, 4, 0.65), (8, 8, 0.35)], size)
    stone_med = periodic_fbm(303, [(8, 8, 0.40), (16, 16, 0.35), (32, 32, 0.25)], size)
    stone_fine = periodic_fbm(
        404, [(32, 32, 0.30), (64, 64, 0.30), (128, 128, 0.25), (256, 256, 0.15)], size
    )
    moss_noise = periodic_fbm(505, [(4, 4, 0.45), (8, 8, 0.35), (16, 16, 0.20)], size)
    pit_noise = periodic_noise(606, 128, 128, size)

    rows = [
        (0.00, [0.38, 0.29, 0.33]),
        (0.47, [0.34, 0.36, 0.30]),
        (0.18, [0.31, 0.35, 0.34]),
        (0.66, [0.35, 0.30, 0.35]),
    ]
    row_h = 0.25

    n_px = size * size
    albedo = bytearray(n_px * 3)
    height = array.array("f", [0.0]) * n_px
    roughness = array.array("f", [0.0]) * n_px

    inv_size = 1.0 / size
    base_slate = (118.0, 126.0, 136.0)
    mortar_col = (64.0, 70.0, 78.0)
    moss_col = (84.0, 104.0, 82.0)
    dust_col = (138.0, 140.0, 136.0)

    for y in range(size):
        v = y * inv_size
        row_off = y * size
        for x in range(size):
            i = row_off + x
            u = x * inv_size

            uw = (u + (warp_u[i] - 0.5) * 0.010) % 1.0
            vw = (v + (warp_v[i] - 0.5) * 0.010) % 1.0

            row_f = vw * 4.0
            row_idx = int(row_f) % 4
            ry = row_f - int(row_f)
            dy = min(ry, 1.0 - ry) * row_h

            offset, widths = rows[row_idx]
            u_shifted = (uw - offset) % 1.0

            cum = 0.0
            b_idx = 0
            b_start = 0.0
            b_width = widths[0]
            for bi, bw in enumerate(widths):
                if u_shifted < cum + bw or bi == len(widths) - 1:
                    b_idx = bi
                    b_start = cum
                    b_width = bw
                    break
                cum += bw

            u_local = u_shifted - b_start
            dx = min(u_local, b_width - u_local)

            # Slight organic edge chipping
            chip = (stone_fine[i] - 0.5) * 0.0038 + (stone_med[i] - 0.5) * 0.0028
            edge_dist = min(dx, dy) + chip

            # Crisp bevel and recessed mortar seam
            seam_mask = smoothstep(0.0035, 0.0145, edge_dist)
            bevel_band = smoothstep(0.0035, 0.015, edge_dist) * (1.0 - smoothstep(0.015, 0.032, edge_dist))

            h_rnd = hash2i(row_idx, b_idx, 77)
            c_rnd = hash2i(row_idx, b_idx, 199)
            tilt_x = (hash2i(row_idx, b_idx, 311) - 0.5) * 0.07
            tilt_y = (hash2i(row_idx, b_idx, 419) - 0.5) * 0.07

            cx_norm = (u_local / b_width) - 0.5
            cy_norm = ry - 0.5
            block_h = 0.68 + (h_rnd - 0.5) * 0.09 + cx_norm * tilt_x + cy_norm * tilt_y
            micro_h = (stone_med[i] - 0.5) * 0.11 + (stone_fine[i] - 0.5) * 0.07
            pit = -0.055 * smoothstep(0.14, 0.02, pit_noise[i])

            h_val = lerp(0.18 + (stone_fine[i] - 0.5) * 0.04, clamp01(block_h + micro_h + pit), seam_mask)
            height[i] = h_val

            # Albedo
            tone_shift = (c_rnd - 0.5) * 18.0
            warm_cool = (hash2i(row_idx, b_idx, 521) - 0.5) * 8.0
            grain_delta = (stone_med[i] - 0.5) * 16.0 + (stone_fine[i] - 0.5) * 14.0
            stone_rgb = (
                base_slate[0] + tone_shift + warm_cool + grain_delta,
                base_slate[1] + tone_shift + grain_delta,
                base_slate[2] + tone_shift - warm_cool + grain_delta,
            )

            # Subtle dust on higher exposed facets
            dust_t = smoothstep(0.62, 0.90, stone_med[i]) * seam_mask * 0.28
            stone_rgb = lerp_rgb(stone_rgb, dust_col, dust_t)

            # Subtle moss/lichen near mortar crevices & damp pockets
            near_seam = 1.0 - smoothstep(0.004, 0.048, edge_dist)
            moss_t = clamp01(
                near_seam * smoothstep(0.45, 0.78, moss_noise[i]) * 0.52
                + (1.0 - seam_mask) * smoothstep(0.54, 0.85, moss_noise[i]) * 0.35
            )
            col = lerp_rgb(mortar_col, stone_rgb, seam_mask)
            col = lerp_rgb(col, moss_col, moss_t)

            p = i * 3
            albedo[p] = clamp255(col[0])
            albedo[p + 1] = clamp255(col[1])
            albedo[p + 2] = clamp255(col[2])

            # Roughness (normalized for .tres roughness = 0.9)
            r_stone = 0.82 + (stone_fine[i] - 0.5) * 0.14 - bevel_band * 0.12
            r_val = lerp(0.95, r_stone, seam_mask) + moss_t * 0.08
            roughness[i] = clamp01(r_val)

    return save_material_set(
        "island_stone",
        albedo,
        height,
        roughness,
        normal_strength=2.35,
        ao_params=(1.45, 0.80, 0.45, 0.45),
        size=size,
    )


def generate_bridge_deck(size: int = SIZE) -> list[Path]:
    """Stylized warm sandstone/timber planked bridge decking with recessed joints and bronze rivets."""
    # Long horizontal grain (low gx, high gy) + subtle sandstone speckle
    grain_long = periodic_fbm(
        1101, [(4, 64, 0.45), (8, 128, 0.30), (16, 256, 0.15), (32, 256, 0.10)], size
    )
    grain_med = periodic_fbm(1202, [(8, 32, 0.55), (16, 64, 0.45)], size)
    surface_fine = periodic_fbm(1303, [(32, 32, 0.55), (64, 64, 0.45)], size)

    num_planks = 6
    plank_h = 1.0 / num_planks
    # 2 butt joints per row separated by 0.5 in U
    row_offsets = [0.08, 0.41, 0.73, 0.24, 0.58, 0.89]

    n_px = size * size
    albedo = bytearray(n_px * 3)
    height = array.array("f", [0.0]) * n_px
    roughness = array.array("f", [0.0]) * n_px

    inv_size = 1.0 / size
    base_plank = (166.0, 136.0, 96.0)
    seam_col = (76.0, 60.0, 44.0)
    bronze_col = (188.0, 144.0, 78.0)
    bronze_rim = (68.0, 52.0, 36.0)

    # Precompute periodic rivet positions in (u, v) space
    rivets: list[tuple[float, float]] = []
    for r_idx, off in enumerate(row_offsets):
        v_top = (r_idx + 0.29) * plank_h
        v_bot = (r_idx + 0.71) * plank_h
        for j in range(2):
            ju = (off + j * 0.5) % 1.0
            for du in (-0.024, 0.024):
                ru = (ju + du) % 1.0
                rivets.append((ru, v_top))
                rivets.append((ru, v_bot))

    # Bucket rivets by plank row for O(1) lookup per pixel
    rivets_by_row: list[list[tuple[float, float]]] = [[] for _ in range(num_planks)]
    for ru, rv in rivets:
        r_idx = int(rv * num_planks) % num_planks
        rivets_by_row[r_idx].append((ru, rv))

    for y in range(size):
        v = y * inv_size
        row_f = v * num_planks
        row_idx = int(row_f) % num_planks
        ry = row_f - int(row_f)
        dy = min(ry, 1.0 - ry) * plank_h
        off = row_offsets[row_idx]
        row_rivets = rivets_by_row[row_idx]
        row_off = y * size

        for x in range(size):
            i = row_off + x
            u = x * inv_size

            # Locate segment along U (2 segments of width 0.5 each)
            u_rel = (u - off) % 1.0
            seg_idx = 0 if u_rel < 0.5 else 1
            u_seg = u_rel if seg_idx == 0 else (u_rel - 0.5)
            dx = min(u_seg, 0.5 - u_seg)

            edge_dist = min(dx, dy)
            seam_mask = smoothstep(0.0038, 0.0155, edge_dist)
            bevel_band = smoothstep(0.004, 0.016, edge_dist) * (1.0 - smoothstep(0.016, 0.032, edge_dist))

            # Sample grain with per-plank periodic phase offset in X/Y
            px_off = int(hash2i(row_idx, seg_idx, 911) * size)
            py_off = int(hash2i(row_idx, seg_idx, 977) * size)
            gi = ((y + py_off) % size) * size + ((x + px_off) % size)

            g_val = grain_long[gi] * 0.65 + grain_med[gi] * 0.35
            f_val = surface_fine[i]

            plank_rnd = hash2i(row_idx, seg_idx, 131)
            plank_height = 0.65 + (plank_rnd - 0.5) * 0.06
            h_plank = plank_height + (g_val - 0.5) * 0.08 + (f_val - 0.5) * 0.04
            h_val = lerp(0.18, h_plank, seam_mask)

            # Check nearby rivets in this plank row
            rivet_head = 0.0
            rivet_collar = 0.0
            for ru, rv in row_rivets:
                du = abs(u - ru)
                if du > 0.5:
                    du = 1.0 - du
                if du < 0.014:
                    dv = abs(v - rv)
                    if dv < 0.014:
                        dist = math.sqrt(du * du + dv * dv)
                        if dist < 0.0115:
                            # Recessed collar ring around domed head
                            collar_ring = smoothstep(0.0115, 0.009, dist) * (1.0 - smoothstep(0.0085, 0.0068, dist))
                            head = smoothstep(0.0082, 0.0055, dist)
                            dome = math.sqrt(max(0.0, 1.0 - (dist / 0.0080) ** 2))
                            h_val = h_val - collar_ring * 0.14 + head * dome * 0.22
                            rivet_head = max(rivet_head, head)
                            rivet_collar = max(rivet_collar, collar_ring)

            height[i] = clamp01(h_val)

            # Albedo
            tone = (plank_rnd - 0.5) * 20.0
            warmth = (hash2i(row_idx, seg_idx, 251) - 0.5) * 10.0
            grain_col = (g_val - 0.5) * 22.0 + (f_val - 0.5) * 10.0
            plank_rgb = (
                base_plank[0] + tone + warmth + grain_col,
                base_plank[1] + tone + grain_col * 0.9,
                base_plank[2] + tone - warmth + grain_col * 0.7,
            )

            col = lerp_rgb(seam_col, plank_rgb, seam_mask)
            col = lerp_rgb(col, bronze_rim, rivet_collar * 0.85)
            # Subtle domed bronze tonal variation
            col = lerp_rgb(col, bronze_col, rivet_head)

            p = i * 3
            albedo[p] = clamp255(col[0])
            albedo[p + 1] = clamp255(col[1])
            albedo[p + 2] = clamp255(col[2])

            # Roughness (normalized for .tres roughness = 0.78)
            r_plank = 0.82 + (0.5 - g_val) * 0.14 - bevel_band * 0.08
            r_val = lerp(0.96, r_plank, seam_mask)
            r_val = lerp(r_val, 0.42, rivet_head)
            roughness[i] = clamp01(r_val)

    return save_material_set(
        "bridge_deck",
        albedo,
        height,
        roughness,
        normal_strength=2.15,
        ao_params=(1.35, 0.70, 0.42, 0.46),
        size=size,
    )


def generate_turret_metal(size: int = SIZE) -> list[Path]:
    """Brushed muted steel/gunmetal paneling with recessed seams, corner bolts, and patina."""
    brush = periodic_fbm(2101, [(8, 128, 0.45), (16, 256, 0.40), (4, 64, 0.15)], size)
    patina = periodic_fbm(2202, [(8, 8, 0.50), (16, 16, 0.35), (32, 32, 0.15)], size)
    micro = periodic_noise(2303, 128, 128, size)

    # Periodic modular armor plate layout:
    # Column 0: u in [0.0, 0.5), rows split at [0.0, 0.42, 0.76]
    # Column 1: u in [0.5, 1.0), rows split at [0.16, 0.58] (wrapping across v=0/1)
    col0_splits = [0.0, 0.42, 0.76]
    col1_splits = [0.16, 0.58]

    def find_plate_v(v: float, splits: list[float]) -> tuple[int, float, float]:
        n = len(splits)
        for idx in range(n):
            v0 = splits[idx]
            v1 = splits[(idx + 1) % n]
            span = (v1 - v0) % 1.0
            dv = (v - v0) % 1.0
            if dv <= span or idx == n - 1:
                dist = min(dv, span - dv)
                return idx, dist, span
        return 0, 0.0, 1.0

    # Precompute corner bolt centers inside each plate
    bolts: list[tuple[float, float]] = []
    inset = 0.032
    for col_u0, col_u1, splits in [
        (0.0, 0.5, col0_splits),
        (0.5, 1.0, col1_splits),
    ]:
        n = len(splits)
        for idx in range(n):
            v0 = splits[idx]
            v1 = splits[(idx + 1) % n]
            for bu in (col_u0 + inset, col_u1 - inset):
                for bv in ((v0 + inset) % 1.0, (v1 - inset) % 1.0):
                    bolts.append((bu, bv))

    n_px = size * size
    albedo = bytearray(n_px * 3)
    height = array.array("f", [0.0]) * n_px
    roughness = array.array("f", [0.0]) * n_px

    inv_size = 1.0 / size
    base_steel = (118.0, 126.0, 136.0)
    seam_col = (46.0, 52.0, 60.0)
    patina_col = (94.0, 104.0, 106.0)
    bolt_col = (138.0, 146.0, 156.0)

    for y in range(size):
        v = y * inv_size
        row_off = y * size
        for x in range(size):
            i = row_off + x
            u = x * inv_size

            if u < 0.5:
                col_idx = 0
                u_local = u
                u_span = 0.5
                splits = col0_splits
            else:
                col_idx = 1
                u_local = u - 0.5
                u_span = 0.5
                splits = col1_splits

            dx = min(u_local, u_span - u_local)
            p_idx, dy, _ = find_plate_v(v, splits)
            edge_dist = min(dx, dy)

            seam_mask = smoothstep(0.0032, 0.0115, edge_dist)
            bevel_band = smoothstep(0.0035, 0.0115, edge_dist) * (1.0 - smoothstep(0.0115, 0.022, edge_dist))

            plate_rnd = hash2i(col_idx, p_idx, 613)
            h_plate = 0.72 + (plate_rnd - 0.5) * 0.05 + (brush[i] - 0.5) * 0.03 + (micro[i] - 0.5) * 0.015
            h_val = lerp(0.18, h_plate, seam_mask)

            # Corner fasteners
            bolt_head = 0.0
            bolt_recess = 0.0
            for bu, bv in bolts:
                du = abs(u - bu)
                if du > 0.5:
                    du = 1.0 - du
                if du < 0.013:
                    dv = abs(v - bv)
                    if dv > 0.5:
                        dv = 1.0 - dv
                    if dv < 0.013:
                        dist = math.sqrt(du * du + dv * dv)
                        if dist < 0.0115:
                            recess_ring = smoothstep(0.0115, 0.009, dist) * (1.0 - smoothstep(0.0075, 0.0055, dist))
                            head = smoothstep(0.0068, 0.0048, dist)
                            h_val = h_val - recess_ring * 0.24 + head * 0.08
                            bolt_head = max(bolt_head, head)
                            bolt_recess = max(bolt_recess, recess_ring)

            height[i] = clamp01(h_val)

            # Albedo
            panel_tone = (plate_rnd - 0.5) * 14.0
            streak = (brush[i] - 0.5) * 14.0 + (micro[i] - 0.5) * 6.0
            steel_rgb = (
                base_steel[0] + panel_tone + streak,
                base_steel[1] + panel_tone + streak,
                base_steel[2] + panel_tone + streak * 1.05,
            )

            # Subtle oxidation patina near seams
            near_seam = 1.0 - smoothstep(0.004, 0.055, edge_dist)
            patina_t = clamp01(
                near_seam * smoothstep(0.42, 0.78, patina[i]) * 0.50
                + smoothstep(0.68, 0.92, patina[i]) * 0.22
            )
            steel_rgb = lerp_rgb(steel_rgb, patina_col, patina_t)

            col = lerp_rgb(seam_col, steel_rgb, seam_mask)
            col = lerp_rgb(col, seam_col, bolt_recess * 0.85)
            col = lerp_rgb(col, bolt_col, bolt_head)

            p = i * 3
            albedo[p] = clamp255(col[0])
            albedo[p + 1] = clamp255(col[1])
            albedo[p + 2] = clamp255(col[2])

            # Roughness (normalized for .tres roughness = 0.45)
            r_metal = 0.74 + (0.5 - brush[i]) * 0.16 + patina_t * 0.18 - bevel_band * 0.14
            r_val = lerp(0.95, r_metal, seam_mask)
            r_val = lerp(r_val, 0.56, bolt_head)
            roughness[i] = clamp01(r_val)

    return save_material_set(
        "turret_metal",
        albedo,
        height,
        roughness,
        normal_strength=1.95,
        ao_params=(1.25, 0.65, 0.42, 0.48),
        size=size,
    )


def main() -> None:
    all_paths: list[Path] = []
    all_paths.extend(generate_island_stone())
    all_paths.extend(generate_bridge_deck())
    all_paths.extend(generate_turret_metal())
    for p in all_paths:
        print(f"Generated {p.relative_to(ROOT_DIR)} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
