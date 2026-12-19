"""Headless Microsoft TRELLIS image-to-3D GLB generator and CUDA runtime checker.

Runs inside the localhost/netstorm-trellis:latest container.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def run_check() -> int:
    import torch

    print(f"[trellis-check] PyTorch: {torch.__version__} (CUDA build: {torch.version.cuda})")
    if not torch.cuda.is_available():
        print("[trellis-check] ERROR: torch.cuda.is_available() is False", file=sys.stderr)
        return 1

    props = torch.cuda.get_device_properties(0)
    print(
        f"[trellis-check] GPU: {props.name} | "
        f"SM {props.major}.{props.minor} | "
        f"VRAM {props.total_memory / (1024 ** 3):.2f} GiB"
    )

    modules = [
        "trellis.pipelines",
        "xformers",
        "spconv",
        "kaolin",
        "nvdiffrast.torch",
        "diffoctreerast",
        "diff_gaussian_rasterization",
    ]
    for mod in modules:
        __import__(mod)
        print(f"[trellis-check] import OK: {mod}")

    from trellis.pipelines import TrellisImageTo3DPipeline  # noqa: F401
    import nvdiffrast.torch as dr

    # Quick CUDA compute + nvdiffrast context sanity check
    a = torch.randn((512, 512), device="cuda", dtype=torch.float16)
    b = a @ a
    torch.cuda.synchronize()
    print(f"[trellis-check] CUDA matmul OK: shape={tuple(b.shape)} dtype={b.dtype}")

    glctx = dr.RasterizeCudaContext()
    del glctx
    print("[trellis-check] nvdiffrast RasterizeCudaContext OK")
    print("[trellis-check] ALL CHECKS PASSED")
    return 0


def run_generate(args: argparse.Namespace) -> int:
    if not args.image or not args.out:
        print("[trellis] ERROR: --image and --out are required unless --check is set", file=sys.stderr)
        return 2

    image_path = Path(args.image)
    out_path = Path(args.out)
    if not image_path.is_file():
        print(f"[trellis] ERROR: Input image not found: {image_path}", file=sys.stderr)
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)

    import torch
    from PIL import Image
    from trellis.pipelines import TrellisImageTo3DPipeline
    from trellis.utils import postprocessing_utils

    if not torch.cuda.is_available():
        print("[trellis] ERROR: CUDA is not available inside the container", file=sys.stderr)
        return 1

    print(f"[trellis] Loading pipeline: {args.model}")
    pipeline = TrellisImageTo3DPipeline.from_pretrained(args.model)
    pipeline.cuda()

    print(f"[trellis] Running image-to-3D on {image_path} (seed={args.seed})")
    image = Image.open(image_path)
    outputs = pipeline.run(image, seed=args.seed)

    print(
        f"[trellis] Exporting GLB to {out_path} "
        f"(simplify={args.simplify}, texture_size={args.texture_size})"
    )
    glb = postprocessing_utils.to_glb(
        outputs["gaussian"][0],
        outputs["mesh"][0],
        simplify=args.simplify,
        texture_size=args.texture_size,
    )
    glb.export(str(out_path))

    verts = len(glb.vertices) if hasattr(glb, "vertices") else 0
    faces = len(glb.faces) if hasattr(glb, "faces") else 0
    size_kb = out_path.stat().st_size / 1024.0
    print(f"[trellis] Export complete: {out_path} ({size_kb:.1f} KiB, verts={verts}, faces={faces})")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Containerized Microsoft TRELLIS GLB generator.")
    parser.add_argument("--check", action="store_true", help="Verify CUDA, GPU, and all TRELLIS extensions.")
    parser.add_argument("--image", help="Input PNG/JPG path.")
    parser.add_argument("--out", help="Output .glb path.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42).")
    parser.add_argument(
        "--simplify",
        type=float,
        default=0.95,
        help="Mesh decimation ratio (default: 0.95 for low-poly NetStorm budgets).",
    )
    parser.add_argument(
        "--texture-size",
        type=int,
        default=512,
        help="Baked texture resolution (default: 512 for 12 GB VRAM safety).",
    )
    parser.add_argument(
        "--model",
        default="microsoft/TRELLIS-image-large",
        help="HuggingFace model ID (default: microsoft/TRELLIS-image-large).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.check:
        return run_check()
    return run_generate(args)


if __name__ == "__main__":
    raise SystemExit(main())
