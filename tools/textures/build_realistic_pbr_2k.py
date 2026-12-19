#!/usr/bin/env python3
"""Build seamless 2048x2048 PBR texture sets from AI-generated raw albedo sources.

Uses pure Python + Pillow (zero numpy dependency) with wrapped padding and
C-accelerated ImageFilter.Kernel Sobel convolutions so all 6 2K PBR sets
(albedo, height, OpenGL +Y normal, roughness, AO) generate in seconds.
"""

from __future__ import annotations

import array
import math
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

SIZE = 2048
HALF = SIZE // 2
ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "tools" / "textures" / "ai_sources"
OUT_DIR = ROOT_DIR / "godot" / "assets" / "textures"


@dataclass(frozen=True)
class MaterialSpec:
    name: str
    rough_min: float
    rough_max: float
    normal_strength: float
    micro_weight: float
    mid_weight: float
    broad_weight: float
    ao_min: float
    invert_height_for_rough: bool = True
    seamless_margin: float = 0.28


MATERIALS: tuple[MaterialSpec, ...] = (
    MaterialSpec(
        name="island_moss_stone",
        rough_min=0.62,
        rough_max=0.96,
        normal_strength=3.4,
        micro_weight=0.35,
        mid_weight=0.45,
        broad_weight=0.20,
        ao_min=0.38,
    ),
    MaterialSpec(
        name="island_stone",
        rough_min=0.68,
        rough_max=0.95,
        normal_strength=4.0,
        micro_weight=0.32,
        mid_weight=0.42,
        broad_weight=0.26,
        ao_min=0.36,
    ),
    MaterialSpec(
        name="bridge_deck",
        rough_min=0.55,
        rough_max=0.88,
        normal_strength=3.6,
        micro_weight=0.30,
        mid_weight=0.46,
        broad_weight=0.24,
        ao_min=0.40,
    ),
    MaterialSpec(
        name="altar_rune_stone",
        rough_min=0.36,
        rough_max=0.78,
        normal_strength=3.8,
        micro_weight=0.36,
        mid_weight=0.42,
        broad_weight=0.22,
        ao_min=0.35,
    ),
    MaterialSpec(
        name="gothic_bronze",
        rough_min=0.24,
        rough_max=0.62,
        normal_strength=2.8,
        micro_weight=0.42,
        mid_weight=0.38,
        broad_weight=0.20,
        ao_min=0.44,
    ),
    MaterialSpec(
        name="turret_metal",
        rough_min=0.26,
        rough_max=0.58,
        normal_strength=2.6,
        micro_weight=0.45,
        mid_weight=0.35,
        broad_weight=0.20,
        ao_min=0.46,
    ),
)


def center_crop_resize_2k(img: Image.Image) -> Image.Image:
    rgb = img.convert("RGB")
    w, h = rgb.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    cropped = rgb.crop((left, top, left + side, top + side))
    if cropped.size != (SIZE, SIZE):
        cropped = cropped.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    return cropped


def make_seamless_mask(size: int, margin_frac: float) -> Image.Image:
    """Create a smooth cosine mask: 255 in center, 0 near all 4 borders.

    Compositing the unshifted image through this mask over a half-shifted copy
    guarantees exact toroidal continuity across every edge.
    """
    m = max(16, int(size * margin_frac))
    row_weights = [0.0] * size
    for i in range(size):
        d = min(i, size - 1 - i)
        if d >= m:
            row_weights[i] = 1.0
        else:
            t = d / m
            row_weights[i] = 0.5 - 0.5 * math.cos(math.pi * t)

    buf = bytearray(size * size)
    for y in range(size):
        wy = row_weights[y]
        row_off = y * size
        for x in range(size):
            # Smooth diamond-like interior preserves center while wrapping borders cleanly
            buf[row_off + x] = int(round(wy * row_weights[x] * 255.0))
    return Image.frombytes("L", (size, size), bytes(buf))


def make_seamless_rgb(img: Image.Image, margin_frac: float) -> Image.Image:
    shifted = ImageChops.offset(img, HALF, HALF)
    mask = make_seamless_mask(SIZE, margin_frac)
    return Image.composite(img, shifted, mask)


def wrap_pad_L(img: Image.Image, pad: int) -> Image.Image:
    """Tile-wrap pad a grayscale L image so filters produce zero border seams."""
    w, h = img.size
    padded = Image.new("L", (w + 2 * pad, h + 2 * pad))
    padded.paste(img, (pad, pad))
    # Edges
    padded.paste(img.crop((w - pad, 0, w, h)), (0, pad))
    padded.paste(img.crop((0, 0, pad, h)), (w + pad, pad))
    padded.paste(img.crop((0, h - pad, w, h)), (pad, 0))
    padded.paste(img.crop((0, 0, w, pad)), (pad, h + pad))
    # Corners
    padded.paste(img.crop((w - pad, h - pad, w, h)), (0, 0))
    padded.paste(img.crop((0, h - pad, pad, h)), (w + pad, 0))
    padded.paste(img.crop((w - pad, 0, w, pad)), (0, h + pad))
    padded.paste(img.crop((0, 0, pad, pad)), (w + pad, h + pad))
    return padded


def wrapped_blur_L(img: Image.Image, radius: int) -> Image.Image:
    if radius <= 0:
        return img
    pad = min(SIZE // 4, max(8, radius * 3))
    padded = wrap_pad_L(img, pad)
    blurred = padded.filter(ImageFilter.GaussianBlur(radius=radius))
    return blurred.crop((pad, pad, pad + SIZE, pad + SIZE))


def build_height_map(albedo: Image.Image) -> Image.Image:
    lum = albedo.convert("L")
    broad = wrapped_blur_L(lum, 24)
    mid = wrapped_blur_L(lum, 6)
    fine = wrapped_blur_L(lum, 1)

    # Local high-pass + mid relief gives crisp stone/moss/engraving height
    lum_b = lum.tobytes()
    broad_b = broad.tobytes()
    mid_b = mid.tobytes()
    fine_b = fine.tobytes()

    out = bytearray(len(lum_b))
    for i in range(len(lum_b)):
        base = lum_b[i] * 0.45
        hp_mid = (mid_b[i] - broad_b[i]) * 0.85 + 64.0
        hp_fine = (lum_b[i] - fine_b[i]) * 1.15 + 32.0
        val = int(round(base + hp_mid + hp_fine - 16.0))
        if val < 0:
            val = 0
        elif val > 255:
            val = 255
        out[i] = val
    height = Image.frombytes("L", (SIZE, SIZE), bytes(out))
    # Subtle contrast stretch (safe LUT)
    hist = height.histogram()
    total = SIZE * SIZE
    lo = 0
    acc = 0
    for i, c in enumerate(hist):
        acc += c
        if acc >= total * 0.01:
            lo = i
            break
    hi = 255
    acc = 0
    for i in range(255, -1, -1):
        acc += hist[i]
        if acc >= total * 0.01:
            hi = i
            break
    span = max(1, hi - lo)
    lut = [min(255, max(0, int(round((v - lo) * 255.0 / span)))) for v in range(256)]
    return height.point(lut)


def sobel_xy_float(height_L: Image.Image) -> tuple[array.array, array.array]:
    """Compute wrapped Sobel dx, dy in [-1, 1] using C-accelerated Pillow kernels."""
    pad = 2
    padded = wrap_pad_L(height_L, pad)
    # Pillow Kernel requires non-zero scale; encode signed Sobel around 128 via offset=128
    kx = (-1, 0, 1, -2, 0, 2, -1, 0, 1)
    ky = (-1, -2, -1, 0, 0, 0, 1, 2, 1)
    gx_img = padded.filter(ImageFilter.Kernel((3, 3), kx, scale=8.0, offset=128)).crop((pad, pad, pad + SIZE, pad + SIZE))
    gy_img = padded.filter(ImageFilter.Kernel((3, 3), ky, scale=8.0, offset=128)).crop((pad, pad, pad + SIZE, pad + SIZE))
    gx_b = gx_img.tobytes()
    gy_b = gy_img.tobytes()
    dx = array.array("f", ((v - 128.0) / 127.5 for v in gx_b))
    dy = array.array("f", ((v - 128.0) / 127.5 for v in gy_b))
    return dx, dy


def build_normal_map(height_L: Image.Image, spec: MaterialSpec) -> Image.Image:
    h_micro = height_L
    h_mid = wrapped_blur_L(height_L, 2)
    h_broad = wrapped_blur_L(height_L, 6)

    dx0, dy0 = sobel_xy_float(h_micro)
    dx1, dy1 = sobel_xy_float(h_mid)
    dx2, dy2 = sobel_xy_float(h_broad)

    w0, w1, w2 = spec.micro_weight, spec.mid_weight, spec.broad_weight
    s = spec.normal_strength
    n_px = SIZE * SIZE
    out = bytearray(n_px * 3)
    sqrt = math.sqrt

    for i in range(n_px):
        # OpenGL tangent-space (+Y up): image Y grows down, so invert dy
        gx = (dx0[i] * w0 + dx1[i] * w1 + dx2[i] * w2) * s
        gy = (dy0[i] * w0 + dy1[i] * w1 + dy2[i] * w2) * s
        nx = -gx
        ny = gy
        nz = 1.0
        inv = 1.0 / sqrt(nx * nx + ny * ny + nz * nz)
        o = i * 3
        out[o] = int(round((nx * inv * 0.5 + 0.5) * 255.0))
        out[o + 1] = int(round((ny * inv * 0.5 + 0.5) * 255.0))
        out[o + 2] = int(round((nz * inv * 0.5 + 0.5) * 255.0))
    return Image.frombytes("RGB", (SIZE, SIZE), bytes(out))


def build_roughness_map(height_L: Image.Image, spec: MaterialSpec) -> Image.Image:
    lo = spec.rough_min * 255.0
    hi = spec.rough_max * 255.0
    lut = []
    for v in range(256):
        t = v / 255.0
        if spec.invert_height_for_rough:
            t = 1.0 - t
        # Slight curve pushes crevices rougher and worn stone tops smoother
        r = lo + (hi - lo) * (t ** 0.85)
        lut.append(min(255, max(0, int(round(r)))))
    return height_L.point(lut)


def build_ao_map(height_L: Image.Image, ao_min: float) -> Image.Image:
    b12 = wrapped_blur_L(height_L, 12)
    b32 = wrapped_blur_L(height_L, 32)
    hb = height_L.tobytes()
    b12b = b12.tobytes()
    b32b = b32.tobytes()
    min_v = ao_min
    out = bytearray(len(hb))
    for i in range(len(hb)):
        # Negative diff means pixel sits inside a cavity/crevice
        d1 = (hb[i] - b12b[i]) / 255.0
        d2 = (hb[i] - b32b[i]) / 255.0
        cavity = min(0.0, d1 * 1.15 + d2 * 0.75)
        ao = 1.0 + cavity * (1.0 - min_v) * 1.8
        if ao < min_v:
            ao = min_v
        elif ao > 1.0:
            ao = 1.0
        out[i] = int(round(ao * 255.0))
    return Image.frombytes("L", (SIZE, SIZE), bytes(out))


def process_material(spec: MaterialSpec) -> None:
    src_path = SRC_DIR / f"{spec.name}_raw.png"
    if not src_path.is_file():
        raise FileNotFoundError(f"Missing AI raw source: {src_path}")

    t0 = time.perf_counter()
    raw = Image.open(src_path)
    base = center_crop_resize_2k(raw)
    albedo = make_seamless_rgb(base, spec.seamless_margin)
    height = build_height_map(albedo)
    normal = build_normal_map(height, spec)
    rough = build_roughness_map(height, spec)
    ao = build_ao_map(height, spec.ao_min)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    albedo.save(OUT_DIR / f"{spec.name}_albedo.png", optimize=True)
    height.save(OUT_DIR / f"{spec.name}_height.png", optimize=True)
    normal.save(OUT_DIR / f"{spec.name}_normal.png", optimize=True)
    rough.save(OUT_DIR / f"{spec.name}_roughness.png", optimize=True)
    ao.save(OUT_DIR / f"{spec.name}_ao.png", optimize=True)

    dt = time.perf_counter() - t0
    print(f"[pbr-2k] {spec.name}: wrote 5 seamless 2048x2048 maps in {dt:.2f}s")


def main() -> None:
    t_all = time.perf_counter()
    for spec in MATERIALS:
        process_material(spec)
    print(f"[pbr-2k] Done! Built {len(MATERIALS)} materials in {time.perf_counter() - t_all:.2f}s")


if __name__ == "__main__":
    main()
