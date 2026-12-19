#!/usr/bin/env python3
"""Headless ComfyUI API client for seamless PBR texture generation.

Submits tools/textures/workflows/seamless_albedo_api.json to a running ComfyUI
server, downloads the generated seamless albedo PNG into godot/assets/textures/,
derives aligned OpenGL (+Y) normal, roughness, and ambient occlusion maps via
PIL (matching tools/textures/generate_pbr_textures.py), and prints the
ImageMagick 50%-roll seam-check command.
"""

from __future__ import annotations

import argparse
import array
import io
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from PIL import Image, ImageFilter

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_WORKFLOW = Path(__file__).resolve().parent / "workflows" / "seamless_albedo_api.json"
DEFAULT_OUT_DIR = ROOT_DIR / "godot" / "assets" / "textures"
FLAT_DIFFUSE_SUFFIX = "orthographic top-down view, even flat diffuse lighting, no shadows"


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


def build_flat_diffuse_prompt(prompt: str) -> str:
    lowered = prompt.lower()
    if "orthographic top-down view" in lowered and "even flat diffuse lighting" in lowered:
        return prompt
    return f"{FLAT_DIFFUSE_SUFFIX}, {prompt.strip().lstrip(',').strip()}"


def image_to_height(img: Image.Image) -> array.array:
    """Convert an RGB image into a normalized [0, 1] luminance height array."""
    rgb = img.convert("RGB")
    raw = rgb.tobytes()
    n_px = rgb.width * rgb.height
    lum = array.array("f", [0.0]) * n_px

    min_v = 1.0
    max_v = 0.0
    inv255 = 1.0 / 255.0
    for i in range(n_px):
        p = i * 3
        v = (0.299 * raw[p] + 0.587 * raw[p + 1] + 0.114 * raw[p + 2]) * inv255
        lum[i] = v
        if v < min_v:
            min_v = v
        if v > max_v:
            max_v = v

    span = max_v - min_v
    if span > 1e-5:
        inv_span = 1.0 / span
        for i in range(n_px):
            lum[i] = clamp01((lum[i] - min_v) * inv_span)
    return lum


def periodic_gaussian_blur_l(
    values: array.array,
    radius: float,
    width: int,
    height_px: int,
) -> array.array:
    """Periodically padded Pillow GaussianBlur returning float [0, 1] values."""
    pad = max(8, int(math.ceil(radius * 3.0)) + 2)
    pw = width + 2 * pad
    ph = height_px + 2 * pad
    src_bytes = bytearray(clamp255(v * 255.0) for v in values)
    pad_bytes = bytearray(pw * ph)

    for py in range(ph):
        sy = (py - pad) % height_px
        src_row_off = sy * width
        dst_row_off = py * pw
        for px in range(pw):
            sx = (px - pad) % width
            pad_bytes[dst_row_off + px] = src_bytes[src_row_off + sx]

    im = Image.frombytes("L", (pw, ph), bytes(pad_bytes))
    blurred = im.filter(ImageFilter.GaussianBlur(radius=radius))
    cropped = blurred.crop((pad, pad, pad + width, pad + height_px))
    inv = 1.0 / 255.0
    return array.array("f", (b * inv for b in cropped.tobytes()))


def derive_normal_image(
    height: array.array,
    strength: float,
    width: int,
    height_px: int,
) -> Image.Image:
    """Derive OpenGL (+Y) tangent-space normal map using periodic 3x3 Sobel gradients."""
    out = bytearray(width * height_px * 3)
    for y in range(height_px):
        ym = ((y - 1) % height_px) * width
        yc = y * width
        yp = ((y + 1) % height_px) * width
        for x in range(width):
            xm = (x - 1) % width
            xp = (x + 1) % width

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

    return Image.frombytes("RGB", (width, height_px), bytes(out))


def derive_ao_image(
    height: array.array,
    width: int,
    height_px: int,
    cavity_strength: float = 1.35,
    broad_strength: float = 0.75,
    recess_floor: float = 0.45,
    min_ao: float = 0.42,
) -> Image.Image:
    """Derive seamless grayscale ambient occlusion from multi-scale blurred height."""
    blur_fine = periodic_gaussian_blur_l(height, radius=5.0, width=width, height_px=height_px)
    blur_broad = periodic_gaussian_blur_l(height, radius=16.0, width=width, height_px=height_px)

    out = bytearray(width * height_px)
    for i in range(width * height_px):
        h = height[i]
        cav_fine = max(0.0, blur_fine[i] - h)
        cav_broad = max(0.0, blur_broad[i] - h)
        recess = max(0.0, recess_floor - h)
        occ = cav_fine * cavity_strength + cav_broad * broad_strength + recess * 0.55
        ao = clamp01(1.0 - occ)
        ao = min_ao + (1.0 - min_ao) * ao
        out[i] = clamp255(ao * 255.0)

    return Image.frombytes("L", (width, height_px), bytes(out))


def derive_roughness_image(
    height: array.array,
    width: int,
    height_px: int,
) -> Image.Image:
    """Derive seamless grayscale roughness where crevices are matte and peaks slightly smoother."""
    blur_med = periodic_gaussian_blur_l(height, radius=6.0, width=width, height_px=height_px)
    out = bytearray(width * height_px)
    for i in range(width * height_px):
        h = height[i]
        crevice = max(0.0, blur_med[i] - h)
        # Keep in a realistic stylized matte-to-satin PBR range [0.58, 0.96]
        r = clamp01(0.84 - (h - 0.5) * 0.22 + crevice * 0.35)
        out[i] = clamp255(r * 255.0)
    return Image.frombytes("L", (width, height_px), bytes(out))


def derive_pbr_maps(
    albedo_img: Image.Image,
    out_dir: Path,
    name: str,
    normal_strength: float,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rgb_img = albedo_img.convert("RGB")
    w, h = rgb_img.size
    height = image_to_height(rgb_img)

    normal_img = derive_normal_image(height, strength=normal_strength, width=w, height_px=h)
    rough_img = derive_roughness_image(height, width=w, height_px=h)
    ao_img = derive_ao_image(height, width=w, height_px=h)

    paths = [
        out_dir / f"{name}_albedo.png",
        out_dir / f"{name}_normal.png",
        out_dir / f"{name}_roughness.png",
        out_dir / f"{name}_ao.png",
    ]
    rgb_img.save(paths[0], format="PNG")
    normal_img.save(paths[1], format="PNG")
    rough_img.save(paths[2], format="PNG")
    ao_img.save(paths[3], format="PNG")
    return paths


def http_json(url: str, payload: dict | None = None, timeout: float = 30.0) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_bytes(url: str, timeout: float = 60.0) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.read()


def patch_workflow(
    workflow: dict,
    prompt: str,
    negative: str | None,
    name: str,
    checkpoint: str | None,
    steps: int | None,
    seed: int | None,
    cfg: float | None,
    size: int | None,
) -> dict:
    wf = json.loads(json.dumps(workflow))
    for node in wf.values():
        cls = node.get("class_type")
        inputs = node.get("inputs", {})
        if cls == "CheckpointLoaderSimple" and checkpoint:
            inputs["ckpt_name"] = checkpoint
        elif cls == "CLIPTextEncode":
            title = node.get("_meta", {}).get("title", "").lower()
            if "negative" in title:
                if negative is not None:
                    inputs["text"] = negative
            else:
                inputs["text"] = build_flat_diffuse_prompt(prompt)
        elif cls == "EmptyLatentImage" and size is not None:
            inputs["width"] = size
            inputs["height"] = size
        elif cls == "KSampler":
            if steps is not None:
                inputs["steps"] = steps
            if seed is not None:
                inputs["seed"] = seed
            if cfg is not None:
                inputs["cfg"] = cfg
        elif cls == "SaveImage":
            inputs["filename_prefix"] = f"netstorm_{name}"
    return wf


def submit_and_wait(
    server: str,
    workflow: dict,
    poll_interval: float = 0.5,
    timeout: float = 300.0,
) -> dict:
    base = server.rstrip("/")
    client_id = str(uuid.uuid4())
    resp = http_json(f"{base}/prompt", {"prompt": workflow, "client_id": client_id})
    prompt_id = resp.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI /prompt did not return prompt_id: {resp}")

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        history = http_json(f"{base}/history/{urllib.parse.quote(prompt_id)}")
        if prompt_id in history:
            entry = history[prompt_id]
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(status, indent=2)}")
            if entry.get("outputs"):
                return entry
        time.sleep(poll_interval)

    raise TimeoutError(f"Timed out after {timeout}s waiting for ComfyUI prompt {prompt_id}")


def extract_first_image(history_entry: dict) -> dict:
    for node_out in history_entry.get("outputs", {}).values():
        images = node_out.get("images")
        if images:
            return images[0]
    raise RuntimeError(f"No output images found in ComfyUI history: {history_entry}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a seamless albedo texture via ComfyUI API and derive PBR maps."
    )
    parser.add_argument("--prompt", required=True, help="Material description prompt")
    parser.add_argument("--name", required=True, help="Base texture name (writes <name>_*.png)")
    parser.add_argument(
        "--checkpoint",
        default="sd_turbo.safetensors",
        help="Checkpoint filename in ComfyUI models/checkpoints/ (default: sd_turbo.safetensors)",
    )
    parser.add_argument(
        "--server",
        default="http://127.0.0.1:8188",
        help="ComfyUI server URL (default: http://127.0.0.1:8188)",
    )
    parser.add_argument("--steps", type=int, default=4, help="KSampler steps (default: 4)")
    parser.add_argument("--seed", type=int, default=42, help="KSampler seed (default: 42)")
    parser.add_argument("--cfg", type=float, default=1.5, help="KSampler CFG scale (default: 1.5)")
    parser.add_argument("--size", type=int, default=512, help="Square texture resolution (default: 512)")
    parser.add_argument("--negative", default=None, help="Optional negative prompt override")
    parser.add_argument(
        "--normal-strength",
        type=float,
        default=2.2,
        help="Sobel normal strength for derived _normal.png (default: 2.2)",
    )
    parser.add_argument(
        "--workflow",
        type=Path,
        default=DEFAULT_WORKFLOW,
        help=f"ComfyUI API workflow JSON template (default: {DEFAULT_WORKFLOW})",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUT_DIR})",
    )
    parser.add_argument("--timeout", type=float, default=300.0, help="Generation timeout in seconds")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    workflow = json.loads(args.workflow.read_text(encoding="utf-8"))
    patched = patch_workflow(
        workflow=workflow,
        prompt=args.prompt,
        negative=args.negative,
        name=args.name,
        checkpoint=args.checkpoint,
        steps=args.steps,
        seed=args.seed,
        cfg=args.cfg,
        size=args.size,
    )

    try:
        entry = submit_and_wait(args.server, patched, timeout=args.timeout)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"ComfyUI HTTP error {exc.code}: {body}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"Failed to reach ComfyUI at {args.server}: {exc.reason}", file=sys.stderr)
        return 1

    img_meta = extract_first_image(entry)
    query = urllib.parse.urlencode(
        {
            "filename": img_meta["filename"],
            "subfolder": img_meta.get("subfolder", ""),
            "type": img_meta.get("type", "output"),
        }
    )
    png_bytes = http_bytes(f"{args.server.rstrip('/')}/view?{query}")
    albedo_img = Image.open(io.BytesIO(png_bytes))

    paths = derive_pbr_maps(
        albedo_img=albedo_img,
        out_dir=args.out_dir,
        name=args.name,
        normal_strength=args.normal_strength,
    )

    for p in paths:
        try:
            rel = p.relative_to(ROOT_DIR)
        except ValueError:
            rel = p
        print(f"Saved {rel} ({p.stat().st_size} bytes)")

    albedo_path = paths[0]
    try:
        albedo_rel = albedo_path.relative_to(ROOT_DIR)
    except ValueError:
        albedo_rel = albedo_path
    print("\nSeam verification command:")
    print(f"  magick {albedo_rel} -roll +50%+50% /tmp/{args.name}_seam_check.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
