#!/usr/bin/env python3
"""Batch-generate authentic 1997 NetStorm PBR albedo textures & 3D concept renders via local ComfyUI.

Uses Python 3 stdlib only (urllib, json, time, pathlib).
Outputs:
  - tools/textures/ai_sources/<name>_raw.png   (6 flat top-down PBR albedo sources)
  - tools/trellis/concepts/<name>.png          (8 studio 3/4 white-background hero concepts)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
TEX_OUT = ROOT_DIR / "tools" / "textures" / "ai_sources"
CONCEPT_OUT = ROOT_DIR / "tools" / "trellis" / "concepts"

PBR_NEG = (
    "shadows, cast shadow, directional sunlight, highlights, glossy, specular glare, "
    "perspective, depth of field, vignette, watermark, text, border, frame, blurry, dark dungeon"
)
CONCEPT_NEG = (
    "ground plane, floor, cast shadow, dark background, grey background, scenery, landscape, "
    "multiple objects, text, watermark, signature, blurry, low quality, cropped, dark gothic, grimdark"
)

CONCEPT_SUFFIX = (
    ", AAA 3D game asset render, single complete standalone object centered in frame, "
    "3/4 elevated isometric view, completely isolated on a pure solid flat white #FFFFFF background, "
    "bright clean neutral studio lighting, zero ground plane, zero cast shadow, zero text, "
    "faithful modern high-detail remaster of 1997 NetStorm Islands at War"
)

PBR_ITEMS: list[tuple[str, str, int]] = [
    (
        "island_moss_stone",
        "flat orthographic top-down seamless game terrain PBR albedo texture of lush sunlit emerald "
        "and olive green meadow grass turf blended with natural patches of warm earthy brown soil, "
        "tiny clover and mossy limestone pebbles, bright natural even overcast diffuse lighting, "
        "ultra-detailed realistic photography, edge to edge",
        199701,
    ),
    (
        "island_stone",
        "flat orthographic top-down seamless game PBR albedo texture of warm reddish-brown terracotta "
        "cliff earth, stratified ochre sandstone rock layers, weathered canyon clay fissures, and subtle "
        "dry earthy roots, even diffuse lighting, ultra-detailed realistic photography, edge to edge",
        199702,
    ),
    (
        "bridge_deck",
        "flat orthographic top-down seamless game PBR albedo texture of warm weathered buff-tan carved "
        "sandstone paving stones framed with warm antique timber planks and tiny brass corner pegs, "
        "clean architectural sky-bridge walkway surface, even diffuse lighting, ultra-detailed photography",
        199703,
    ),
    (
        "altar_rune_stone",
        "flat orthographic top-down seamless game PBR albedo texture of sun-warmed ancient carved "
        "golden-ochre travertine and Mesoamerican sandstone temple masonry inlaid with subtle turquoise "
        "and gilded bronze geometric sun glyphs, even diffuse lighting, ultra-detailed photography",
        199704,
    ),
    (
        "gothic_bronze",
        "flat orthographic top-down seamless game PBR albedo texture of warm sunlit hammered antique "
        "golden bronze and weathered copper architectural metalwork with fine embossed solar filigree "
        "and subtle rivets, even diffuse lighting, ultra-detailed photography",
        199705,
    ),
    (
        "turret_metal",
        "flat orthographic top-down seamless game PBR albedo texture of weathered warm gunmetal "
        "bronze-iron and riveted copper mechanical plating with subtle verdigris patina in seams, "
        "even diffuse lighting, ultra-detailed photography",
        199706,
    ),
]

CONCEPT_ITEMS: list[tuple[str, str, int]] = [
    (
        "temple",
        "ancient sunlit classical Greco-Mesoamerican warm sandstone and cream-marble floating-island "
        "Temple sanctuary, stepped square stone platform, fluted stone columns around an open colonnade, "
        "carved triangular pediment roof with gilded gold trim, radiant glowing turquoise-cyan Storm Power "
        "hearth crystal floating inside the open center" + CONCEPT_SUFFIX,
        199711,
    ),
    (
        "altar",
        "ancient Mesoamerican stepped warm sandstone and dark basalt Sacrificial Altar ziggurat dais, "
        "flat carved stone sacrifice slab table in the center, five tall slender carved rune obelisk "
        "pillars arranged around the rim with gilded bronze storm rings and glowing golden energy tips"
        + CONCEPT_SUFFIX,
        199712,
    ),
    (
        "sun_workshop",
        "ancient sunlit terracotta and warm sandstone circular stepped Sun Workshop foundry building, "
        "arched classical stone doorways, warm clay tile roof trim, topped with a giant gleaming "
        "gilded-gold spoked Sun-Wheel astrolabe and brass solar gears" + CONCEPT_SUFFIX,
        199713,
    ),
    (
        "unit_high_priest",
        "regal NetStorm High Priest mystic wizard standing upright on a small round carved sandstone "
        "disc plinth, wearing vivid royal-blue and bright gold embroidered ceremonial robes, iconic tall "
        "pointed golden-and-blue ceremonial headdress mitre, holding a tall golden Staff topped with a "
        "glowing cyan-white storm orb" + CONCEPT_SUFFIX,
        199714,
    ),
    (
        "golem",
        "chunky stocky hunched NetStorm Stone Golem construct built from warm terracotta-brown and "
        "mossy-ochre carved earthen rock boulders, broad blocky stone shoulders and huge sculpted stone "
        "fists, glowing turquoise-blue Storm Crystal chunks embedded in its chest and back" + CONCEPT_SUFFIX,
        199715,
    ),
    (
        "unit_harvester",
        "arcane NetStorm Storm Crystal Harvester floating construct of warm carved sandstone, varnished "
        "timber, and hammered copper collector prongs cradling a large glowing translucent turquoise-blue "
        "Storm Crystal cluster" + CONCEPT_SUFFIX,
        199716,
    ),
    (
        "sun_balloon",
        "iconic NetStorm Sun Balloon war airship, bright sunlit golden-yellow and crimson-red vertically "
        "striped stitched silk hot-air balloon envelope wrapped in rope netting and brass rings, "
        "suspending a warm woven wooden wicker and timber gondola basket underneath" + CONCEPT_SUFFIX,
        199717,
    ),
    (
        "whirligig",
        "iconic NetStorm Whirligig Da Vinci flying gyrocopter war machine, compact varnished dark oak "
        "wood and brass armored fuselage, huge bright cream-canvas and brass overhead helicopter rotor "
        "blades, brass nose propeller, canvas tail fin" + CONCEPT_SUFFIX,
        199718,
    ),
]


def http_json(url: str, data: dict | None = None) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8") if data is not None else None,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_workflow(
    ckpt: str,
    positive: str,
    negative: str,
    seed: int,
    steps: int,
    cfg: float,
    sampler: str,
    scheduler: str,
    width: int,
    height: int,
    prefix: str,
) -> dict:
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": positive, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["2", 0],
                "negative": ["3", 0],
                "latent_image": ["4", 0],
            },
        },
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix, "images": ["6", 0]}},
    }


def generate_one(base_url: str, wf: dict, dest: Path, label: str) -> None:
    t0 = time.perf_counter()
    res = http_json(f"{base_url}/prompt", {"prompt": wf})
    prompt_id = res["prompt_id"]

    # Poll history until ComfyUI finishes this prompt
    while True:
        hist = http_json(f"{base_url}/history/{prompt_id}")
        if prompt_id in hist:
            entry = hist[prompt_id]
            outputs = entry.get("outputs", {})
            for node_out in outputs.values():
                images = node_out.get("images", [])
                if images:
                    info = images[0]
                    q = urllib.parse.urlencode(
                        {
                            "filename": info["filename"],
                            "subfolder": info.get("subfolder", ""),
                            "type": info.get("type", "output"),
                        }
                    )
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with urllib.request.urlopen(f"{base_url}/view?{q}", timeout=60) as img_resp:
                        dest.write_bytes(img_resp.read())
                    dt = time.perf_counter() - t0
                    print(f"[comfyui-ns] OK {label}: {dest.stat().st_size / 1024:.1f} KiB in {dt:.1f}s", flush=True)
                    return
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI failed on {label}: {status}")
        time.sleep(0.6)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8188")
    parser.add_argument("--ckpt", required=True, help="Checkpoint filename inside ComfyUI checkpoints/.")
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--cfg", type=float, default=2.0)
    parser.add_argument("--sampler", default="dpmpp_sde")
    parser.add_argument("--scheduler", default="karras")
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--only", choices=["all", "pbr", "concepts"], default="all")
    args = parser.parse_args()

    # Wait briefly for API readiness
    for _ in range(30):
        try:
            http_json(f"{args.url}/system_stats")
            break
        except Exception:
            time.sleep(1.0)
    else:
        print("[comfyui-ns] ERROR: ComfyUI API not reachable", file=sys.stderr)
        return 1

    if args.only in ("all", "pbr"):
        for name, prompt, seed in PBR_ITEMS:
            wf = build_workflow(
                args.ckpt, prompt, PBR_NEG, seed, args.steps, args.cfg,
                args.sampler, args.scheduler, args.size, args.size, f"ns_pbr_{name}",
            )
            generate_one(args.url, wf, TEX_OUT / f"{name}_raw.png", f"pbr/{name}")

    if args.only in ("all", "concepts"):
        for name, prompt, seed in CONCEPT_ITEMS:
            wf = build_workflow(
                args.ckpt, prompt, CONCEPT_NEG, seed, args.steps, args.cfg,
                args.sampler, args.scheduler, args.size, args.size, f"ns_concept_{name}",
            )
            generate_one(args.url, wf, CONCEPT_OUT / f"{name}.png", f"concept/{name}")

    print("[comfyui-ns] ALL DONE!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
