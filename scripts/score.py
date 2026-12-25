#!/usr/bin/env python3
"""Scores a train's renders against two photographs of it, pixel by pixel.

    python scripts/score.py CR4000-TM [--out out/score/CR4000-TM] [--renders <dir>] [--threads 6]
    python scripts/score.py CR4000-TM --baseline [ref]     # the model at ref, in today's scenes

Once there's a baseline, each run also writes <scene>-comparison.png: photo, old model, new model and heatmap,
framed alike, with both scores and the photo's credit.

What the score can be trusted for (version 2, tried on CR4000 by breaking one thing at a time): it is good for
shape, outline and large parts (a pantograph gone or lowered moves it about 1 to 2); weak on the destination sign
(0.1 to 1.2); blind to lamps and other small parts (head lamps gone: 0.00 to 0.05), and to anything neither
photograph shows (the far end). Repeat renders score the same. Those parts are judged by eye instead, in
classes/<code>/score/parts.md, one row a part:

    | part | right, wrong, missing or black | photograph | what's wrong |

"right" means its shape as well as its being there, judged from the close-ups; "black" is a gap or shadow drawn
as a black line or patch.

and the comparison picture prints how many are right.

Needs NumPy, Pillow and opencv-python-headless, and BLENDER for the renders.

Each scene is classes/<code>/score/<name>.json, frozen once it has a baseline:

    {"ref": "<ref id in evidence.json>",
     "view": "match-<photo>",           # the camera scripts/accuracy/match.py solved, in spec.json `views`
     "train": [[[x, y], ...]],          # polygons round the train, in the photo's own pixels
     "hidden": [[[x, y], ...]],         # what stands in front of it, or isn't to be scored
     "tolerant": [[[x, y], ...]],       # where the outline may differ by more (the pantograph)
     "crop": [x0, y0, x1, y1],          # a close-up: only this part of the photo, at the photo's own resolution
     "of": "<name>",                    # and the scene whose ref, view, polygons and backdrop it takes
     "source": true,                    # not scored itself: only close-ups are cut from it
     "held": true,                      # kept out of the set, scored with --held to see the set isn't overfitted
     "regions": {"<name>": [polygons]}, # where each pixel's difference is counted too: the first that holds it
     "backdrop": {"sky": "#hex", "ground": "#hex", "horizon": y}}

Each class has a set of images: two whole-train photographs and close-ups of its intricate parts. Each is scored
alone; the train's score is their plain average, and the worst is named. A gain counts only if the average improves
and no image gets clearly worse. An image's difference is its appearance plus its outline; lower is better.
Appearance: each pixel's edges (strength and direction, counted most), hue and (counted less) brightness, against
the closest pixel within SHIFT, averaged in each region and then the regions equally, so a lamp counts as much as
a whole side. Before that the render's train (never the backdrop) takes the photo's exposure and, within CAST, its
colour cast. Outline: the percentage of the photo's train that the model leaves uncovered or covers beyond it,
past SLACK pixels, not counting what's hidden; about the pantograph (`tolerant`) past WIRE_SLACK.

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
import re
import shutil
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The render settings, part of each scene: a change to them needs a new baseline.
METRIC = 2
RENDER = {"TRAIN_QUICK": "1", "TRAIN_STRICT": "0", "TRAIN_MASK": "1"}
# For --quick: grainy wherever a dim interior is behind clear glass, so its scores only compare with each other.
QUICK = {"TRAIN_SUPERSAMPLE": "1", "TRAIN_SAMPLES": "32"}
BLUR = 1.2
SHIFT = 3
CAP = 50.0
EDGE_WEIGHT = 2.0
LIGHTNESS_WEIGHT = 0.4
# How far evening may take the train's exposure, and each channel from the three's mean.
LEVEL = (0.5, 2.0)
CAST = 1.1
# Outline pixels let by, and more about the pantograph.
SLACK = 5
# An image this much worse than the baseline's undoes a gain in the average.
CLEARLY = 0.5
WIRE_SLACK = 30


def rgb(hexed):
    return np.array([int(hexed[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def scenes(code):
    paths = sorted(glob.glob(os.path.join(ROOT, "classes", code, "score", "*.json")))
    if not paths:
        raise SystemExit(f"no scenes in classes/{code}/score")
    found = {os.path.splitext(os.path.basename(p))[0]: json.load(open(p)) for p in paths}
    for name, scene in found.items():
        if "of" in scene:
            whole = found[scene["of"]]
            found[name] = {**{k: v for k, v in whole.items() if k not in ("regions", "crop", "held", "source")}, **scene, "view": f"match-{name}"}
    # A "source" is only there for close-ups to be cut from.
    return [(n, s) for n, s in found.items() if not s.get("source")]


def solved(code, scene):
    """match.py's solve of the scene's photograph."""
    of = scene.get("of")
    view = json.load(open(os.path.join(ROOT, "classes", code, "score", f"{of}.json")))["view"] if of else scene["view"]
    return json.load(open(os.path.join(ROOT, "classes", code, "match", view.removeprefix("match-") + ".solved.json")))


def lens_bend(code, scene):
    """(k1, camera matrix in the photo's pixels): renders have straight lines, so the photo is straightened."""
    s = solved(code, scene)
    f, (cx, cy) = s["focalPx"], s["principal"]
    return s.get("k1", 0.0), np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]], np.float64)


def crop_cameras(code, found):
    """Writes each close-up's view into spec.json: the whole photo's camera, framed on the crop."""
    path = os.path.join(ROOT, "classes", code, "spec.json")
    text = open(path).read()
    spec = json.loads(text)
    changed = False
    for name, scene in found:
        if "crop" not in scene:
            continue
        x0, y0, x1, y1 = scene["crop"]
        _, k = lens_bend(code, scene)
        whole = spec["views"][json.load(open(os.path.join(ROOT, "classes", code, "score", f"{scene['of']}.json")))["view"]]
        w, h = x1 - x0, y1 - y0
        view = {**whole, "lens": k[0, 0] / w * 36.0, "shift": [(w / 2 - (k[0, 2] - x0)) / w, ((k[1, 2] - y0) - h / 2) / w], "size": [w, h]}
        if spec["views"].get(scene["view"]) != view:
            spec["views"][scene["view"]] = view
            changed = True
            print(f"wrote {scene['view']} into {path}: commit it")
    if changed:
        open(path, "w").write(json.dumps(spec, indent=1, ensure_ascii=False) + ("\n" if text.endswith("\n") else ""))


def version(code, scene):
    """Which scene a score is from."""
    spec = json.load(open(os.path.join(ROOT, "classes", code, "spec.json")))
    view = spec.get("views", {}).get(scene["view"])
    # The scene's code too: a stored baseline lit by older code isn't compared with.
    drawn = [open(os.path.join(ROOT, "pipeline", f)).read() for f in ("train.py", os.path.join("blender", "studio.py"))]
    what = json.dumps([drawn, METRIC, scene, lens_bend(code, scene)[0], view, RENDER, BLUR, SHIFT, CAP, EDGE_WEIGHT, LIGHTNESS_WEIGHT, LEVEL, CAST, SLACK, WIRE_SLACK], sort_keys=True)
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
    photo = np.asarray(Image.open(os.path.join(base, evidence["refs"][scene["ref"]]["file"])).convert("RGB"))
    k1, k = lens_bend(code, scene)
    bend = np.array([k1, 0, 0, 0, 0])
    if k1:
        photo = cv2.undistort(photo, k, bend)
    height, width = photo.shape[:2]
    x0, y0, x1, y1 = scene.get("crop", [0, 0, width, height])
    photo = Image.fromarray(photo[y0:y1, x0:x1])
    render = Image.open(render_path).convert("RGBA")
    size, scale = render.size, render.size[0] / photo.width
    photo = np.asarray(photo.resize(size, Image.LANCZOS), np.float32) / 255
    r = np.asarray(render, np.float32) / 255
    b = scene["backdrop"]
    back = np.empty_like(photo)
    horizon = int(np.clip((b["horizon"] - y0) * scale, 0, size[1]))
    back[:horizon], back[horizon:] = rgb(b["sky"]), rgb(b["ground"])

    def area(polygons):
        if k1 and polygons:
            polygons = [cv2.undistortPoints(np.float64(p).reshape(-1, 1, 2), k, bend, P=k).reshape(-1, 2) for p in polygons]
        return filled([[(x - x0, y - y0) for x, y in p] for p in polygons], size, scale)

    hidden = area(scene.get("hidden", []))
    mask = area(scene["train"]) & ~hidden
    regions = {n: area(p) for n, p in scene.get("regions", {}).items()}
    # Where the train itself is in the render, without its shadow.
    train = np.asarray(Image.open(render_path.removesuffix(".png") + "-train.png").convert("RGBA"))[..., 3] > 127
    render, gain = evened(photo, r[..., :3], mask, train)
    # The scene's blocks stay as rendered.
    render = np.where(train[..., None], render, r[..., :3]).astype(np.float32)
    alpha = r[..., 3:]
    missing, extra = outline(train, mask, hidden, area(scene.get("tolerant", [])))
    return photo, render * alpha + back * (1 - alpha), mask, regions, missing, extra, gain


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)


def evened(photo, render, mask, train):
    """The render's train (not its backdrop) with the photo's exposure and colour cast. The cast is held to
    CAST either way, or glare in the photo would tint the whole train."""
    lp, lr = linear(photo), linear(render)
    both = mask & train
    gain = lp[both].mean(axis=0) / np.maximum(lr[both].mean(axis=0), 1e-4)
    level = float(np.exp(np.log(np.maximum(gain, 1e-4)).mean()))
    gain = np.clip(level, *LEVEL) * np.clip(gain / level, 1 / CAST, CAST)
    return np.clip(srgb(lr * gain), 0, 1).astype(np.float32), gain


def features(image):
    lab = cv2.cvtColor(cv2.GaussianBlur(image.astype(np.float32), (0, 0), BLUR), cv2.COLOR_RGB2Lab)
    grad = [cv2.Sobel(lab[..., 0], cv2.CV_32F, *d) / 8 for d in ((1, 0), (0, 1))]
    return lab, np.dstack(grad)


def difference(photo, render):
    """Each pixel's difference, at the shift within SHIFT pixels where the two agree best: mostly its edges
    (where, how strong, which way) and its hue, with brightness counting for less."""
    (lab_p, edge_p), (lab_r, edge_r) = features(photo), features(render)
    weights = np.float32([LIGHTNESS_WEIGHT, 1, 1])
    best = np.full(photo.shape[:2], np.inf, np.float32)
    for dy in range(-SHIFT, SHIFT + 1):
        for dx in range(-SHIFT, SHIFT + 1):
            colour = np.minimum(np.linalg.norm((lab_p - np.roll(lab_r, (dy, dx), (0, 1))) * weights, axis=2), CAP)
            edge = np.minimum(np.linalg.norm(edge_p - np.roll(edge_r, (dy, dx), (0, 1)), axis=2), CAP)
            best = np.minimum(best, colour + EDGE_WEIGHT * edge)
    return best


def grown(mask, by):
    return cv2.dilate(mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * by + 1, 2 * by + 1))) > 0


def outline(train, mask, hidden, tolerant):
    """Where the model's silhouette and the photo's train part company, past SLACK pixels (WIRE_SLACK about the
    pantograph, which follows the wire): what the photo has and the model lacks, and what the model adds."""
    missing = mask & ~grown(train, SLACK)
    extra = train & ~hidden & ~grown(mask, SLACK)
    if tolerant.any():
        missing = missing & ~(tolerant & grown(train, WIRE_SLACK))
        extra = extra & ~(grown(tolerant, WIRE_SLACK) & grown(mask, WIRE_SLACK))
    return missing, extra


def pictures(out, name, photo, render, diff, mask, missing, extra):
    grey = photo.mean(axis=2, keepdims=True).repeat(3, axis=2) * 0.45
    heat = cv2.applyColorMap((np.clip(diff / 45, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO)[..., ::-1] / 255
    shown = np.where(mask[..., None], grey * 0.35 + heat * 0.65, grey)
    save = lambda a, f: Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, f))
    shown = np.where(missing[..., None], np.float32([1, 0, 1]), np.where(extra[..., None], np.float32([1, 1, 1]), shown))
    save(shown, f"{name}-heat.png")
    save(render, f"{name}-render.png")
    save(np.concatenate([photo, render], axis=1), f"{name}-compare.png")


def checklist(code):
    """(parts right, parts listed) from the class's parts.md, or None."""
    path = os.path.join(ROOT, "classes", code, "score", "parts.md")
    if not os.path.exists(path):
        return None
    rows = re.findall(r"^\|[^|\n]+\|\s*(right|wrong|missing|black)\s*\|", open(path).read(), re.M)
    return rows.count("right"), len(rows)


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
    parts = checklist(code)
    counted = f", and {parts[0]} of {parts[1]} parts right now" if parts else ""
    d.text((16, 12), f"{train}, \"{name}\": difference from the photo {was:.2f} before, {now:.2f} now{counted}", font=big, fill=white)
    d.text((16, 56), "Lower is better (0 would be identical to the photo). Edges and colour on each part of the train, plus how far its outline is out.", font=small, fill=grey)
    d.text((16, 82), "Last panel: blue is close, green to red further off; magenta is train the model lacks, white is model the photo hasn't.", font=small, fill=grey)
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
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--held", action="store_true", help="also the images kept out of the set")
    args = ap.parse_args()
    code = args.train.rsplit("-", 1)[0]
    default = os.path.join(ROOT, "out", "score", args.train)
    if args.quick:
        RENDER.update(QUICK)
        default = os.path.join(default, "quick")
    out = os.path.abspath(args.out or (os.path.join(default, "baseline") if args.baseline is not None else default))
    os.makedirs(out, exist_ok=True)
    all_scenes = [(n, s) for n, s in scenes(code) if args.held or not s.get("held")]
    crop_cameras(code, all_scenes)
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
        photo, render, mask, regions, missing, extra, gain = load(code, scene, os.path.join(renders, f"{args.train}-{scene['view']}.png"))
        diff = difference(photo, render)
        counted = np.zeros(mask.shape, bool)
        parts = {}
        for region, where in [*regions.items(), ("rest", mask)]:
            here = mask & where & ~counted
            counted |= here
            share = float(here.sum() / mask.sum())
            if here.any() and (region != "rest" or share > 0.02):
                parts[region] = {"difference": round(float(diff[here].mean()), 2), "share": round(share, 3)}
        appearance = float(np.mean([v["difference"] for v in parts.values()]))
        off = [round(float(100 * m.sum() / mask.sum()), 2) for m in (missing, extra)]
        result["scenes"][name] = {"scene": version(code, scene), "difference": round(appearance + sum(off), 3), "appearance": round(appearance, 3),
                                  "outline": {"missing": off[0], "extra": off[1]}, "regions": parts, "gain": [round(float(g), 3) for g in gain]}
        pictures(out, name, photo, render, diff, mask, missing, extra)
        masks[name] = mask
    in_set = {n: s["difference"] for n, s in result["scenes"].items() if not dict(all_scenes)[n].get("held")}
    result["average"] = round(float(np.mean(list(in_set.values()))), 3)
    result["worst"] = max(in_set, key=in_set.get)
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
        print(f"{name} [scene {s['scene']}]: {s['difference']:.3f}{note} = appearance {s['appearance']:.3f} + outline {s['outline']['missing']:.2f} missing + {s['outline']['extra']:.2f} extra\n    " + "  ".join(f"{r} {v['difference']:.1f}" for r, v in s["regions"].items()))
    held = [n for n, s in result["scenes"].items() if n not in in_set]
    print(f"average of {len(in_set)} images: {result['average']:.3f}, worst {result['worst']} ({in_set[result['worst']]:.3f}), model {model}"
          + (f"; held out: {', '.join(held)}" if held else ""))
    if base and all(base["scenes"].get(n, {}).get("scene") == result["scenes"][n]["scene"] for n in in_set):
        was = float(np.mean([base["scenes"][n]["difference"] for n in in_set]))
        worse = [f"{n} +{in_set[n] - base['scenes'][n]['difference']:.2f}" for n in in_set if in_set[n] - base["scenes"][n]["difference"] > CLEARLY]
        verdict = "a gain" if result["average"] < was and not worse else "not a gain"
        print(f"baseline average {was:.3f}: {verdict}" + (f", clearly worse: {', '.join(worse)}" if worse else ""))


if __name__ == "__main__":
    sys.exit(main())
