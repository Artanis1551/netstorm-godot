"""Resumable batch Microsoft TRELLIS image-to-3D GLB generator (12 GB VRAM optimized).

Loads the TRELLIS pipeline once and keeps inactive sub-models on CPU between stages
so peak VRAM stays ~4-5 GB on an RTX 4070 (with full 1024x1024 baked textures).
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch TRELLIS image-to-3D GLB generator.")
    parser.add_argument("--manifest", required=True, help="Path to manifest.json.")
    parser.add_argument("--model", default="microsoft/TRELLIS-image-large", help="HF model ID.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument("--simplify", type=float, default=0.88, help="Mesh decimation ratio.")
    parser.add_argument("--texture-size", type=int, default=1024, help="Baked texture resolution.")
    parser.add_argument("--min-existing-bytes", type=int, default=50_000, help="Skip existing outputs larger than this.")
    return parser.parse_args()


def move_models(pipeline, active_keys: set[str]) -> None:
    import torch

    for k, m in pipeline.models.items():
        if k in active_keys:
            m.cuda()
        else:
            m.cpu()
    if hasattr(pipeline, "device"):
        pass
    torch.cuda.synchronize()
    torch.cuda.empty_cache()


def run_low_vram(pipeline, image, seed: int, ss_cfg: float = 7.5):
    import torch

    torch.manual_seed(seed)
    pre = pipeline.preprocess_image(image)

    # Stage 1: image conditioning
    move_models(pipeline, {"image_cond_model"})
    with torch.no_grad():
        cond = pipeline.get_cond([pre])

    # Stage 2: sparse structure flow sampling + decoding
    move_models(pipeline, {"sparse_structure_flow_model", "sparse_structure_decoder"})
    with torch.no_grad():
        coords = pipeline.sample_sparse_structure(
            cond,
            num_samples=1,
            sampler_params={"steps": 12, "cfg_strength": ss_cfg},
        )
    print(f"[trellis-batch]   sparse voxels: {coords.shape[0]} (seed={seed}, ss_cfg={ss_cfg})", flush=True)

    # Stage 3: structured latent flow sampling
    move_models(pipeline, {"slat_flow_model"})
    with torch.no_grad():
        slat = pipeline.sample_slat(cond, coords)

    # Stage 4: decode ONLY gaussian + mesh one decoder at a time (huge VRAM saving)
    del cond, coords, pre
    gc.collect()

    outputs = {}
    # Decode mesh FIRST while VRAM is empty of Gaussian splat tensors (flexicubes peaks highest)
    move_models(pipeline, {"slat_decoder_mesh"})
    with torch.no_grad():
        outputs["mesh"] = pipeline.models["slat_decoder_mesh"](slat)
    move_models(pipeline, set())
    gc.collect()
    torch.cuda.synchronize()
    torch.cuda.empty_cache()

    move_models(pipeline, {"slat_decoder_gs"})
    with torch.no_grad():
        outputs["gaussian"] = pipeline.models["slat_decoder_gs"](slat)
    move_models(pipeline, set())
    del slat
    gc.collect()
    torch.cuda.synchronize()
    torch.cuda.empty_cache()
    return outputs


def main() -> int:
    args = parse_args()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        print(f"[trellis-batch] ERROR: Manifest not found: {manifest_path}", file=sys.stderr)
        return 2

    items = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(items, list) or not items:
        print("[trellis-batch] ERROR: Manifest must be a non-empty JSON list", file=sys.stderr)
        return 2

    pending = []
    for entry in items:
        out_path = Path(entry["out"])
        if out_path.is_file() and out_path.stat().st_size >= args.min_existing_bytes:
            print(f"[trellis-batch] SKIP existing: {entry['name']} ({out_path.stat().st_size / 1024:.1f} KiB)")
            continue
        pending.append(entry)

    if not pending:
        print("[trellis-batch] All assets already generated!")
        return 0

    import torch
    from PIL import Image
    from trellis.pipelines import TrellisImageTo3DPipeline
    from trellis.utils import postprocessing_utils

    if not torch.cuda.is_available():
        print("[trellis-batch] ERROR: CUDA unavailable", file=sys.stderr)
        return 1

    props = torch.cuda.get_device_properties(0)
    print(f"[trellis-batch] GPU: {props.name} ({props.total_memory / (1024**3):.2f} GiB)")
    print(f"[trellis-batch] Loading pipeline once (CPU staged for low VRAM): {args.model}")
    t_load = time.perf_counter()
    pipeline = TrellisImageTo3DPipeline.from_pretrained(args.model)
    # Pipeline.device otherwise inspects the first dict entry (which may be staged on CPU)
    TrellisImageTo3DPipeline.device = property(lambda self: torch.device("cuda"))
    pipeline.models.pop("slat_decoder_rf", None)
    if hasattr(pipeline, "image_cond_model"):
        pipeline.image_cond_model = pipeline.image_cond_model.cpu()
        pipeline.models["image_cond_model"] = pipeline.image_cond_model
    move_models(pipeline, set())
    print(f"[trellis-batch] Pipeline loaded in {time.perf_counter() - t_load:.1f}s")

    total = len(pending)
    skipped: list[str] = []
    for idx, entry in enumerate(pending, start=1):
        name = entry["name"]
        image_path = Path(entry["image"])
        out_path = Path(entry["out"])
        seed = int(entry.get("seed", args.seed))
        simplify = float(entry.get("simplify", args.simplify))
        tex_size = int(entry.get("texture_size", args.texture_size))

        if not image_path.is_file():
            print(f"[trellis-batch] ERROR: Missing input image for {name}: {image_path}", file=sys.stderr)
            return 2

        out_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"[trellis-batch] [{idx}/{total}] Generating {name} (seed={seed}, simplify={simplify}, tex={tex_size})...", flush=True)
        t0 = time.perf_counter()
        image = Image.open(image_path)
        outputs = None
        for attempt_seed, ss_cfg in ((seed, 7.5), (seed + 17, 5.0), (seed + 99, 3.8)):
            try:
                outputs = run_low_vram(pipeline, image, seed=attempt_seed, ss_cfg=ss_cfg)
                break
            except (torch.cuda.OutOfMemoryError, RuntimeError) as exc:
                if "out of memory" not in str(exc).lower():
                    raise
                print(
                    f"[trellis-batch] [{idx}/{total}] OOM on {name} (seed={attempt_seed}, ss_cfg={ss_cfg}); freeing VRAM and retrying...",
                    flush=True,
                )
                move_models(pipeline, set())
                gc.collect()
                torch.cuda.synchronize()
                torch.cuda.empty_cache()
        if outputs is None:
            print(f"[trellis-batch] WARN: skipping {name} after OOM", flush=True)
            skipped.append(name)
            del image
            continue
        glb = postprocessing_utils.to_glb(
            outputs["gaussian"][0],
            outputs["mesh"][0],
            simplify=simplify,
            texture_size=tex_size,
        )
        glb.export(str(out_path))

        verts = len(glb.vertices) if hasattr(glb, "vertices") else 0
        faces = len(glb.faces) if hasattr(glb, "faces") else 0
        size_kb = out_path.stat().st_size / 1024.0
        dt = time.perf_counter() - t0
        print(f"[trellis-batch] [{idx}/{total}] OK {name}: {size_kb:.1f} KiB | verts={verts} faces={faces} | {dt:.1f}s", flush=True)

        del glb, outputs, image
        gc.collect()
        torch.cuda.synchronize()
    torch.cuda.empty_cache()

    if skipped:
        print(f"[trellis-batch] DONE with skipped assets: {', '.join(skipped)}")
        return 3
    print(f"[trellis-batch] COMPLETE! Generated {total} assets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
