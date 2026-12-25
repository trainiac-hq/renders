#!/usr/bin/env python3
"""Scores a train's renders against two photographs of it, pixel by pixel.

    python scripts/score.py CR4000-TM [--out out/score/CR4000-TM] [--renders <dir>] [--threads 6]
    python scripts/score.py CR4000-TM --baseline [ref]     # the model at ref, in today's scenes

Once there's a baseline, each run also writes <scene>-comparison.png: photo, old model, new model and heatmap,
framed alike, with both scores and the photo's credit.

Needs NumPy, Pillow and opencv-python-headless, and BLENDER for the renders.

Each scene is classes/<code>/score/<name>.json, frozen once it has a baseline:

    {"ref": "<ref id in evidence.json>",
     "view": "match-<photo>",           # the camera scripts/accuracy/match.py solved, in spec.json `views`
     "train": [[[x, y], ...]],          # polygons round the train, in the photo's own pixels
     "hidden": [[[x, y], ...]],         # what stands in front of it, or isn't to be scored
     "regions": {"<name>": [polygons]}, # where each pixel's difference is counted too: the first that holds it
     "backdrop": {"sky": "#hex", "ground": "#hex", "horizon": y}}

The difference of a scene is the mean, over the train's pixels, of the colour difference (CIELAB) between
photo and render, after one gain per channel has evened out exposure and colour cast, taking for each pixel
the closest within SHIFT pixels, plus the same for the edges (the gradient of lightness). Lower is better,
and a train's difference is the worse of its scenes'.

Each score says which version of its scene it came from: a hash of the scene file, the view's camera, light
and ground, the render settings and the difference's constants. A scene is only changed to match something
seen in its photograph, in a commit of its own, and then --baseline scores the old model in it again
(ref is where the branch left origin/main unless said), so a gain from the scene is never counted as the
model's. Scores of different versions aren't compared. The mask is the photograph's, never the render's, so a
model that leaves part of the train out is compared there against the backdrop.
"""

import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The render settings, part of each scene: a change to them needs a new baseline.
RENDER = {"TRAIN_QUICK": "1", "TRAIN_SUPERSAMPLE": "1", "TRAIN_SAMPLES": "32", "TRAIN_STRICT": "0"}
BLUR, SHIFT, CAP, EDGE_WEIGHT = 1.2, 3, 50.0, 0.5


def rgb(hexed):
    return np.array([int(hexed[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def scenes(code):
    paths = sorted(glob.glob(os.path.join(ROOT, "classes", code, "score", "*.json")))
    if not paths:
        raise SystemExit(f"no scenes in classes/{code}/score")
    return [(os.path.splitext(os.path.basename(p))[0], json.load(open(p))) for p in paths]


def version(code, scene):
    """Which scene a score is from."""
    spec = json.load(open(os.path.join(ROOT, "classes", code, "spec.json")))
    view = spec.get("views", {}).get(scene["view"])
    what = json.dumps([scene, view, RENDER, BLUR, SHIFT, CAP, EDGE_WEIGHT], sort_keys=True)
    return hashlib.sha256(what.encode()).hexdigest()[:8]


def git(*args, at=ROOT):
    return subprocess.run(["git", "-C", at, *args], check=True, capture_output=True, text=True).stdout.strip()


def baseline(args, code, ref, out):
    """Renders the model as it was at `ref` in today's scenes, and scores it."""
    tree = tempfile.mkdtemp(prefix="score-base-")
    git("worktree", "add", "--detach", "--force", tree, ref)
    try:
        here, there = os.path.join(ROOT, "classes", code), os.path.join(tree, "classes", code)
        for name in ("score", "match", "refs"):
            shutil.copytree(os.path.join(here, name), os.path.join(there, name), dirs_exist_ok=True)
        shutil.copy(os.path.join(here, "evidence.json"), there)
        # The scenes' cameras and light, and the code that reads them; the model stays as it was.
        spec, now = json.load(open(os.path.join(there, "spec.json"))), json.load(open(os.path.join(here, "spec.json")))
        spec.setdefault("views", {}).update({s["view"]: now["views"][s["view"]] for _, s in scenes(code)})
        json.dump(spec, open(os.path.join(there, "spec.json"), "w"), indent=1)
        for path in ("pipeline/train.py", "pipeline/blender/studio.py"):
            shutil.copy(os.path.join(ROOT, path), os.path.join(tree, path))
        subprocess.run(["bun", "install", "--silent"], cwd=tree, check=True)
        command = ["bun", "scripts/render-all.ts", "--only", args.train, "--jobs", "1", "--force", "--views", ",".join(s["view"] for _, s in scenes(code)), "--out", os.path.join(out, "renders")]
        if args.threads:
            command += ["--threads", args.threads]
        subprocess.run(command, cwd=tree, env={**os.environ, **RENDER}, check=True)
    finally:
        git("worktree", "remove", "--force", tree)


def filled(polygons, size, scale):
    im = Image.new("L", size, 0)
    d = ImageDraw.Draw(im)
    for poly in polygons:
        d.polygon([(x * scale, y * scale) for x, y in poly], fill=255)
    return np.asarray(im) > 0


def load(code, scene, render_path):
    base = os.path.join(ROOT, "classes", code)
    evidence = json.load(open(os.path.join(base, "evidence.json")))
    photo = Image.open(os.path.join(base, evidence["refs"][scene["ref"]]["file"])).convert("RGB")
    render = Image.open(render_path).convert("RGBA")
    size, scale = render.size, render.size[0] / photo.width
    photo = np.asarray(photo.resize(size, Image.LANCZOS), np.float32) / 255
    r = np.asarray(render, np.float32) / 255
    b = scene["backdrop"]
    back = np.empty_like(photo)
    horizon = int(b["horizon"] * scale)
    back[:horizon], back[horizon:] = rgb(b["sky"]), rgb(b["ground"])
    alpha = r[..., 3:]
    mask = filled(scene["train"], size, scale) & ~filled(scene.get("hidden", []), size, scale)
    regions = {n: filled(p, size, scale) for n, p in scene.get("regions", {}).items()}
    return photo, r[..., :3] * alpha + back * (1 - alpha), mask, regions


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)


def evened(photo, render, mask):
    """The render with the photo's exposure and colour cast: one gain per channel, in light."""
    lp, lr = linear(photo), linear(render)
    gain = lp[mask].mean(axis=0) / np.maximum(lr[mask].mean(axis=0), 1e-4)
    return np.clip(srgb(lr * gain), 0, 1).astype(np.float32), gain


def features(image):
    lab = cv2.cvtColor(cv2.GaussianBlur(image.astype(np.float32), (0, 0), BLUR), cv2.COLOR_RGB2Lab)
    gx, gy = cv2.Sobel(lab[..., 0], cv2.CV_32F, 1, 0), cv2.Sobel(lab[..., 0], cv2.CV_32F, 0, 1)
    return lab, np.hypot(gx, gy) / 8


def difference(photo, render):
    """Each pixel's difference, at the shift within SHIFT pixels where the two agree best."""
    (lab_p, edge_p), (lab_r, edge_r) = features(photo), features(render)
    best = np.full(photo.shape[:2], np.inf, np.float32)
    for dy in range(-SHIFT, SHIFT + 1):
        for dx in range(-SHIFT, SHIFT + 1):
            colour = np.minimum(np.linalg.norm(lab_p - np.roll(lab_r, (dy, dx), (0, 1)), axis=2), CAP)
            edge = np.minimum(np.abs(edge_p - np.roll(edge_r, (dy, dx), (0, 1))), CAP)
            best = np.minimum(best, colour + EDGE_WEIGHT * edge)
    return best


def pictures(out, name, photo, render, diff, mask):
    grey = photo.mean(axis=2, keepdims=True).repeat(3, axis=2) * 0.45
    heat = cv2.applyColorMap((np.clip(diff / 45, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO)[..., ::-1] / 255
    shown = np.where(mask[..., None], grey * 0.35 + heat * 0.65, grey)
    save = lambda a, f: Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, f))
    save(shown, f"{name}-heat.png")
    save(render, f"{name}-render.png")
    save(np.concatenate([photo, render], axis=1), f"{name}-compare.png")


def comparison(path, code, train, name, scene, mask, now, was, out, base_out):
    """One picture for someone who doesn't know the train: the photo, the model before, the model now and where
    the two still differ, all framed alike, with both scores and the photo's credit."""
    ys, xs = np.nonzero(mask)
    pad = int(0.08 * (xs.max() - xs.min()))
    box = (max(0, xs.min() - pad), max(0, ys.min() - pad), min(mask.shape[1], xs.max() + pad), min(mask.shape[0], ys.max() + pad))
    wide = 900
    high = round(wide * (box[3] - box[1]) / (box[2] - box[0]))

    def panel(file, side=None):
        im = Image.open(file).convert("RGB")
        if side == "left":
            im = im.crop((0, 0, im.width // 2, im.height))
        return im.crop(box).resize((wide, high), Image.LANCZOS)

    head, label, foot, gap = 112, 40, 76, 8
    sheet = Image.new("RGB", (2 * wide + gap, head + 2 * (label + high) + foot), (20, 20, 22))
    d = ImageDraw.Draw(sheet)
    big, mid, small = (ImageFont.load_default(size=n) for n in (32, 24, 19))
    white, grey = (240, 240, 240), (170, 170, 175)
    d.text((16, 12), f"{train}, photo scene \"{name}\": difference from the photo {was:.2f} before, {now:.2f} now", font=big, fill=white)
    d.text((16, 56), "Lower is better (0 would be identical to the photo). It compares colour and edges, pixel by pixel, on the train only.", font=small, fill=grey)
    d.text((16, 82), "The last panel shows where the new model still differs: dark blue is close, green and yellow further off, red furthest.", font=small, fill=grey)
    panels = [("1. Real photo", panel(os.path.join(out, f"{name}-compare.png"), "left")),
              (f"2. Old model ({was:.2f})", panel(os.path.join(base_out, f"{name}-render.png"))),
              (f"3. New model ({now:.2f})", panel(os.path.join(out, f"{name}-render.png"))),
              ("4. Where 3 differs from 1", panel(os.path.join(out, f"{name}-heat.png")))]
    for i, (text, im) in enumerate(panels):
        x, y = (i % 2) * (wide + gap), head + (i // 2) * (label + high)
        d.text((x + 16, y + 6), text, font=mid, fill=white)
        sheet.paste(im, (x, y + label))
    evidence = json.load(open(os.path.join(ROOT, "classes", code, "evidence.json")))["refs"][scene["ref"]]
    d.text((16, sheet.height - foot + 12), f"Photo: {evidence['author']}, {evidence['licence']}, {evidence['date']}. {evidence['commons']}", font=small, fill=grey)
    d.text((16, sheet.height - foot + 40), "Cropped to the train; panel 4 overlays colours on it. Models: plain backdrop, exposure and colour cast matched to the photo. This picture is shared under the photo's licence.", font=small, fill=grey)
    sheet.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("train")
    ap.add_argument("--out")
    ap.add_argument("--renders", help="score renders already made there, without rendering")
    ap.add_argument("--threads")
    ap.add_argument("--baseline", nargs="?", const="", metavar="ref")
    args = ap.parse_args()
    code = args.train.rsplit("-", 1)[0]
    default = os.path.join(ROOT, "out", "score", args.train)
    out = os.path.abspath(args.out or (os.path.join(default, "baseline") if args.baseline is not None else default))
    os.makedirs(out, exist_ok=True)
    all_scenes = scenes(code)
    renders = args.renders or os.path.join(out, "renders")
    model = git("describe", "--always", "--dirty")
    if args.baseline is not None:
        ref = git("rev-parse", "--short", args.baseline or git("merge-base", "HEAD", "origin/main"))
        model = ref
        if not args.renders:
            baseline(args, code, ref, out)
    elif not args.renders:
        command = ["bun", "scripts/render-all.ts", "--only", args.train, "--jobs", "1", "--force", "--views", ",".join(s["view"] for _, s in all_scenes), "--out", renders]
        if args.threads:
            command += ["--threads", args.threads]
        subprocess.run(command, cwd=ROOT, env={**os.environ, **RENDER}, check=True)
    result = {"model": model, "scenes": {}}
    masks = {}
    for name, scene in all_scenes:
        photo, render, mask, regions = load(code, scene, os.path.join(renders, f"{args.train}-{scene['view']}.png"))
        render, gain = evened(photo, render, mask)
        diff = difference(photo, render)
        counted = np.zeros(mask.shape, bool)
        parts = {}
        for region, where in regions.items():
            here = mask & where & ~counted
            counted |= here
            if here.any():
                parts[region] = {"difference": round(float(diff[here].mean()), 2), "share": round(float(here.sum() / mask.sum()), 3)}
        rest = mask & ~counted
        if regions and rest.any():
            parts["rest"] = {"difference": round(float(diff[rest].mean()), 2), "share": round(float(rest.sum() / mask.sum()), 3)}
        result["scenes"][name] = {"scene": version(code, scene), "difference": round(float(diff[mask].mean()), 3), "regions": parts, "gain": [round(float(g), 3) for g in gain]}
        pictures(out, name, photo, render, diff, mask)
        masks[name] = mask
    result["overall"] = max(s["difference"] for s in result["scenes"].values())
    json.dump(result, open(os.path.join(out, "score.json"), "w"), indent=1)
    base_path = os.path.join(default, "baseline", "score.json")
    base = json.load(open(base_path)) if args.baseline is None and os.path.exists(base_path) else None
    if base and base["model"] != git("rev-parse", "--short", git("merge-base", "HEAD", "origin/main")):
        print(f"the baseline is of {base['model']}, not what was last merged from origin/main: run --baseline")
        base = None
    for name, s in result["scenes"].items():
        was = base and base["scenes"].get(name)
        note = "" if not was else f" (baseline {was['difference']:.3f})" if was["scene"] == s["scene"] else " (baseline is of another scene version: run --baseline)"
        if was and was["scene"] == s["scene"]:
            scene = dict(all_scenes)[name]
            comparison(os.path.join(out, f"{name}-comparison.png"), code, args.train, name, scene, masks[name], s["difference"], was["difference"], out, os.path.dirname(base_path))
        print(f"{name} [scene {s['scene']}]: {s['difference']:.3f}{note}  " + "  ".join(f"{r} {v['difference']:.1f}" for r, v in s["regions"].items()))
    print(f"overall (the worse): {result['overall']:.3f}, model {model}")


if __name__ == "__main__":
    sys.exit(main())
