#!/usr/bin/env python3
"""Scores a train's renders against two photographs of it, pixel by pixel.

    python scripts/score.py CR4000-TM [--out out/score/CR4000-TM] [--renders <dir>] [--threads 6]
    python scripts/score.py CR4000-TM --baseline [ref]     # the model at ref, in today's scenes

Once there's a baseline, each run also writes <scene>-comparison.png: photo, old model, new model and heatmap,
framed alike, with both scores and the photo's credit.

Three numbers come out, each used where it was found to work by taking CR4000 apart; lower is better in all.
WHOLE: the pixel difference (below), on the whole-train photographs only. It catches large parts (a pantograph
gone), not small ones: head lamps gone made it better, as paint a shade off outweighs them.
DETAIL: on the close-ups only. Canny's edges are found alike in photo and render, and each of the photo's costs
more the further the nearest render edge running the same way is: nothing within 1.5 cm on the train, all of it
at 5 cm. That is "missing"; "extra" is the same the other way, edges the photo lacks. A gain is less missing by
more than the nudge without extra getting worse by more than its own. Median of nine runs on full-size crops (nudges of
2, 3, 4 cm, three thresholds), missing moved, over the nudge: 13 for the sign removed, 3.4 a cab door, 2.3 the head
lamps, 1.2 the lamps on the held-out photo (0.8 to 3.5, so not reliably). No measure
tried could tell black grooves from real gaps, which stay on the checklist. Edge strength (Sobel) was the first
choice at the copies' size; on full-size crops it dropped the door below twice the nudge, so Canny replaced it.
A scene with "detail": false is left out (its edges match no better than chance).
COLOUR: the colour difference (CIE76) of the flat paint.
"glass" (reflections) and "number" (the photo's train is another one), polygons as for "train", are left out of
DETAIL and COLOUR. A change no bigger than the nudge (the same render moved 3 cm, printed beside each number)
doesn't count. What none of them sees is judged by eye, in classes/<code>/score/parts.md, one row a part:

    | part | right, wrong, missing or black | photograph | what's wrong |

"right" means its shape as well as its being there, judged from the close-ups; "black" is a gap or shadow drawn
as a black line or patch. The comparison picture prints how many are right.

Where the full-size photograph is sharper than the copy kept, a close-up keeps its own crop of it:
    python scripts/score.py CR4000-TM --cut <scene> <full-size photo>

Needs NumPy, Pillow and opencv-python-headless, and BLENDER for the renders.

Each scene is classes/<code>/score/<name>.json, frozen once it has a baseline:

    {"ref": "<ref id in evidence.json>",
     "view": "match-<photo>",           # the camera scripts/accuracy/match.py solved, in spec.json `views`
     "train": [[[x, y], ...]],          # polygons round the train, in the photo's own pixels
     "hidden": [[[x, y], ...]],         # what stands in front of it, or isn't to be scored
     "tolerant": [[[x, y], ...]],       # where the outline may differ by more (the pantograph)
     "crop": [x0, y0, x1, y1],          # a close-up: only this part of the photo, at the photo's own resolution
     "of": "<name>",                    # and the scene whose ref, view, polygons and backdrop it takes
     "sharp": "refs/close/<name>.jpg",  # the crop from the full-size photo, written by --cut
     "glass", "number": polygons,       # left out of DETAIL and COLOUR
     "detail": false,                   # left out of DETAIL
     "source": true,                    # not scored itself: only close-ups are cut from it
     "held": true,                      # kept out of the set, scored with --held to see the set isn't overfitted
     "regions": {"<name>": [polygons]}, # where each pixel's difference is counted too: the first that holds it
     "backdrop": {"sky": "#hex", "ground": "#hex", "horizon": y}}

The pixel difference of an image is its appearance plus its outline.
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
import math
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
METRIC = 3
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
WIRE_SLACK = 30
# Canny's two thresholds, the same for photo and render.
CANNY = (40, 100)
# A close-up leaving out more than this, or counting fewer of its photo's edges than that, is warned about.
MOSTLY, FEW_EDGES = 0.5, 0.25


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
        size = list(Image.open(os.path.join(ROOT, "classes", code, scene["sharp"])).size) if "sharp" in scene else [w, h]
        view = {**whole, "lens": k[0, 0] / w * 36.0, "shift": [(w / 2 - (k[0, 2] - x0)) / w, ((k[1, 2] - y0) - h / 2) / w], "size": size}
        if spec["views"].get(scene["view"]) != view:
            spec["views"][scene["view"]] = view
            changed = True
            print(f"wrote {scene['view']} into {path}: commit it")
    if changed:
        open(path, "w").write(json.dumps(spec, indent=1, ensure_ascii=False) + ("\n" if text.endswith("\n") else ""))


def cut(code, name, original):
    """A close-up's crop from the photograph at its full size, straightened, kept beside the scene."""
    scene = dict(scenes(code))[name]
    ref = json.load(open(os.path.join(ROOT, "classes", code, "evidence.json")))["refs"][scene["ref"]]["file"]
    photo = np.asarray(Image.open(original).convert("RGB"))
    grown = photo.shape[1] / Image.open(os.path.join(ROOT, "classes", code, ref)).width
    k1, k = lens_bend(code, scene)
    if k1:
        photo = cv2.undistort(photo, np.diag([grown, grown, 1.0]) @ k, np.array([k1, 0, 0, 0, 0.0]))
    box = [round(v * grown) for v in scene["crop"]]
    os.makedirs(os.path.join(ROOT, "classes", code, "refs", "close"), exist_ok=True)
    Image.fromarray(photo[box[1]:box[3], box[0]:box[2]]).save(os.path.join(ROOT, "classes", code, "refs", "close", f"{name}.jpg"), quality=95)
    path = os.path.join(ROOT, "classes", code, "score", f"{name}.json")
    own = json.load(open(path))
    own["sharp"] = f"refs/close/{name}.jpg"
    open(path, "w").write(json.dumps(own, separators=(",", ":")) + "\n")


def version(code, scene):
    """Which scene a score is from."""
    spec = json.load(open(os.path.join(ROOT, "classes", code, "spec.json")))
    view = spec.get("views", {}).get(scene["view"])
    # The scene's code too: a stored baseline lit by older code isn't compared with.
    drawn = [open(os.path.join(ROOT, "pipeline", f)).read() for f in ("train.py", os.path.join("blender", "studio.py"))]
    if "sharp" in scene:
        drawn.append(hashlib.sha256(open(os.path.join(ROOT, "classes", code, scene["sharp"]), "rb").read()).hexdigest())
    what = json.dumps([drawn, METRIC, scene, lens_bend(code, scene)[0], view, RENDER, BLUR, SHIFT, CAP, EDGE_WEIGHT, LIGHTNESS_WEIGHT, LEVEL, CAST, SLACK, WIRE_SLACK, CANNY], sort_keys=True)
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
    k1, k = lens_bend(code, scene)
    bend = np.array([k1, 0, 0, 0, 0])
    if "sharp" in scene:
        x0, y0, x1, y1 = scene["crop"]
        photo, wide = Image.open(os.path.join(base, scene["sharp"])).convert("RGB"), x1 - x0
    else:
        photo = np.asarray(Image.open(os.path.join(base, evidence["refs"][scene["ref"]]["file"])).convert("RGB"))
        if k1:
            photo = cv2.undistort(photo, k, bend)
        height, width = photo.shape[:2]
        x0, y0, x1, y1 = scene.get("crop", [0, 0, width, height])
        photo, wide = Image.fromarray(photo[y0:y1, x0:x1]), x1 - x0
    render = Image.open(render_path).convert("RGBA")
    size, scale = render.size, render.size[0] / wide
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


def camera(code, scene):
    """(render pixels per metre where the picture's middle meets the train, photo-to-picture area filler)."""
    view = json.load(open(os.path.join(ROOT, "classes", code, "spec.json")))["views"][scene["view"]]
    (w, h), m = view["size"], np.array(view["matrix"])
    f = view["lens"] / 36 * w
    ray = m[:3, :3] @ np.array([view["shift"][0] * w / f, view["shift"][1] * w / f, -1.0])
    eye = m[:3, 3]
    # The nose plane, or else the side the camera is on.
    nose = -eye[0] / ray[0] if ray[0] else -1
    if nose > 0 and abs(eye[1] + nose * ray[1]) <= 1.35:
        away = nose
    else:
        away = (math.copysign(1.2, eye[1]) - eye[1]) / ray[1]
    return float(f / abs(away))


def marked(code, scene, key, size):
    """The scene's polygons of `key`, traced on the photo, as a mask of the picture."""
    polygons = scene.get(key, [])
    if not polygons:
        return np.zeros((size[1], size[0]), bool)
    k1, k = lens_bend(code, scene)
    if k1:
        polygons = [cv2.undistortPoints(np.float64(p).reshape(-1, 1, 2), k, np.array([k1, 0, 0, 0, 0.0]), P=k).reshape(-1, 2) for p in polygons]
    if "crop" in scene:
        x0, y0, x1, _ = scene["crop"]
    else:
        ref = json.load(open(os.path.join(ROOT, "classes", code, "evidence.json")))["refs"][scene["ref"]]["file"]
        x0, y0, x1 = 0, 0, Image.open(os.path.join(ROOT, "classes", code, ref)).width
    scale = size[0] / (x1 - x0)
    return filled([[(x - x0, y - y0) for x, y in p] for p in polygons], size, scale)


def strength(image):
    grey = cv2.GaussianBlur(cv2.cvtColor(image.astype(np.float32), cv2.COLOR_RGB2GRAY), (0, 0), 1.0)
    return cv2.magnitude(cv2.Sobel(grey, cv2.CV_32F, 1, 0), cv2.Sobel(grey, cv2.CV_32F, 0, 1))


def edges(image):
    """(Canny's edges, which of eight ways each runs)."""
    grey = cv2.cvtColor((np.clip(image, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    grey = cv2.GaussianBlur(grey, (0, 0), 1.0)
    angle = np.arctan2(cv2.Sobel(grey, cv2.CV_32F, 0, 1), cv2.Sobel(grey, cv2.CV_32F, 1, 0)) % np.pi
    return cv2.Canny(grey, *CANNY, L2gradient=True) > 0, (angle / np.pi * 8).astype(int) % 8


def unmatched(a, b, where, near, far):
    """The cost, 0 to 100, of a's edges against b's running about the same way: nothing within `near` pixels, all of it at `far`."""
    (ea, way_a), (eb, way_b) = a, b
    apart = np.full((8, *ea.shape), 1e6, np.float32)
    for k in range(8):
        alike = eb & ((way_b == k) | (way_b == (k + 1) % 8) | (way_b == (k - 1) % 8))
        if alike.any():
            apart[k] = cv2.distanceTransform((~alike).astype(np.uint8), cv2.DIST_L2, 5)
    d = np.take_along_axis(apart, way_a[None], 0)[0][ea & where]
    return 100 * float(np.clip((d - near) / (far - near), 0, 1).mean()) if d.size else 0.0


def detail(photo, render, where, ppm):
    """(missing, extra): the photo's edges the render lacks, and the render's that the photo lacks, by how far the
    nearest is, 1.5 to 5 cm on the train."""
    a, b = edges(photo), edges(render)
    near, far = max(1.0, 0.015 * ppm), max(3.0, 0.05 * ppm)
    return unmatched(a, b, where, near, far), unmatched(b, a, where, near, far)


def colour(photo, render, where):
    """The colour difference (CIE76) of the flat paint: the render's flat areas in four colours, each against the photo there."""
    flat = where & (strength(photo) < 0.12) & (strength(render) < 0.12)
    flat = cv2.erode(flat.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    if flat.sum() < 50:
        return None
    lp, lr = (cv2.cvtColor(x.astype(np.float32), cv2.COLOR_RGB2Lab)[flat] for x in (photo, render))
    cv2.setRNGSeed(1)
    _, label, _ = cv2.kmeans(lr, 4, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    label = label.ravel()
    apart = [(float((label == k).mean()), float(np.linalg.norm(np.median(lp[label == k], axis=0) - np.median(lr[label == k], axis=0)))) for k in range(4) if (label == k).any()]
    return sum(share * d for share, d in apart)


def averaged(diff, mask, regions):
    """(the mean of the regions' mean differences, each region's)."""
    counted = np.zeros(mask.shape, bool)
    parts = {}
    for region, where in [*regions.items(), ("rest", mask)]:
        here = mask & where & ~counted
        counted |= here
        share = float(here.sum() / mask.sum())
        if here.any() and (region != "rest" or share > 0.02):
            parts[region] = {"difference": round(float(diff[here].mean()), 2), "share": round(share, 3)}
    return float(np.mean([v["difference"] for v in parts.values()])), parts


def coverage(photo, where):
    """(share of a close-up left out, share of the photo's edges in it that are counted)."""
    found = edges(photo)[0] > 0
    return float(1 - where.mean()), float(found[where].sum() / max(found.sum(), 1))


def numbers(all_scenes):
    """Each number's scenes, and what's left out of it: {key in a scene's result: (names, left out)}."""
    kept = {n: s for n, s in all_scenes if not s.get("held")}
    close = [n for n, s in kept.items() if "crop" in s]
    return {
        "difference": ([n for n in kept if n not in close], []),
        "detail": ([n for n in close if kept[n].get("detail", True)], [n for n in close if not kept[n].get("detail", True)]),
        "extra": ([n for n in close if kept[n].get("detail", True)], []),
        "colour": (list(kept), []),
    }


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
    d.text((16, 12), f"{train}, \"{name}\": {"edge detail" if "crop" in scene else "difference"} from the photo {was:.2f} before, {now:.2f} now{counted}", font=big, fill=white)
    d.text((16, 56), "Lower is better (0 would be identical to the photo). " + ("How far the photo's edges are from the model's, where it has them at all." if "crop" in scene else "Edges and colour on each part of the train, plus how far its outline is out."), font=small, fill=grey)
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
    ap.add_argument("--cut", nargs=2, metavar=("scene", "original"), help="keep a close-up's crop of the full-size photograph")
    args = ap.parse_args()
    code = args.train.rsplit("-", 1)[0]
    if args.cut:
        return cut(code, *args.cut)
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
        appearance, parts = averaged(diff, mask, regions)
        off = [round(float(100 * m.sum() / mask.sum()), 2) for m in (missing, extra)]
        result["scenes"][name] = {"scene": version(code, scene), "difference": round(appearance + sum(off), 3), "appearance": round(appearance, 3),
                                  "outline": {"missing": off[0], "extra": off[1]}, "regions": parts, "gain": [round(float(g), 3) for g in gain]}
        size = (mask.shape[1], mask.shape[0])
        # Reflections can't be modelled, and the photo's train is not the numbered one.
        where = mask & ~marked(code, scene, "glass", size) & ~marked(code, scene, "number", size)
        ppm = camera(code, scene)
        flat = colour(photo, render, where)
        found = detail(photo, render, where, ppm) if "crop" in scene else None
        if found:
            ignored, counted_edges = coverage(photo, where)
            result["scenes"][name].update(ignored=round(ignored, 2), edges_counted=round(counted_edges, 2))
        # What the same render moved 3 cm along the train or up does to each number: less than that is no change.
        step = max(1, round(0.03 * ppm))
        moved = [np.roll(render, step, axis) for axis in (0, 1)]
        nudge = {
            "difference": None if "crop" in scene else float(np.mean([abs(averaged(difference(photo, r), mask, regions)[0] - appearance) for r in moved])),
            "detail": None,
            "extra": None,
            "colour": None if flat is None else float(np.mean([abs(colour(photo, r, where) - flat) for r in moved])),
        }
        if found:
            shifted = [detail(photo, r, where, ppm) for r in moved]
            for i, key in enumerate(("detail", "extra")):
                nudge[key] = float(np.mean([abs(v[i] - found[i]) for v in shifted]))
        rounded = lambda v: None if v is None else round(v, 2)
        result["scenes"][name].update(detail=rounded(found[0] if found else None), extra=rounded(found[1] if found else None), colour=rounded(flat), nudge={k: rounded(v) for k, v in nudge.items()})
        pictures(out, name, photo, render, diff, mask, missing, extra)
        masks[name] = mask
    for number, (names, _) in numbers(all_scenes).items():
        have = [n for n in names if result["scenes"][n][number] is not None]
        if have:
            key = "whole" if number == "difference" else number
            result[key] = round(float(np.mean([result["scenes"][n][number] for n in have])), 2)
            result.setdefault("nudge", {})[key] = round(float(np.mean([result["scenes"][n]["nudge"][number] for n in have])), 2)
    json.dump(result, open(os.path.join(out, "score.json"), "w"), indent=1)
    base_path = os.path.join(default, "baseline", "score.json")
    base = json.load(open(base_path)) if args.baseline is None and os.path.exists(base_path) else None
    if base and base["model"] != git("rev-parse", "--short", git("merge-base", "HEAD", "origin/main")):
        print(f"the baseline is of {base['model']}, not what was last merged from origin/main: run --baseline")
        base = None
    for name, here in result["scenes"].items():
        scene = dict(all_scenes)[name]
        was = base and base["scenes"].get(name)
        same = was and was["scene"] == here["scene"]
        key = "detail" if "crop" in scene else "difference"
        if same:
            comparison(os.path.join(out, f"{name}-comparison.png"), code, args.train, name, scene, masks[name], here[key], was[key], out, os.path.dirname(base_path))
        shown = f"difference {here['difference']:.2f}" if key == "difference" else f"detail {here['detail']:.2f}"
        if key == "detail":
            shown = f"detail {here['detail']:.2f} missing, {here['extra']:.2f} extra"
        note = f" (baseline {was[key]:.2f})" if same else " (baseline is of another scene version: run --baseline)" if was else ""
        if "ignored" in here:
            note += f", {here['ignored']:.0%} ignored"
        print(f"{name} [scene {here['scene']}]: {shown}{note}, colour {here['colour']}" + (" [held out]" if scene.get("held") else ""))
        if "ignored" in here and (here["ignored"] > MOSTLY or here["edges_counted"] < FEW_EDGES):
            print(f"  WARNING: {name} leaves out {here['ignored']:.0%} of the close-up and counts {here['edges_counted']:.0%} of the photo's edges: "
                  "check its polygons (`glass` and `number` come from its photo's scene unless it has its own)")
    print(f"model {model}. Lower is better; a change no bigger than the nudge (the render moved 3 cm) doesn't count.")
    comparable = base and all(base["scenes"].get(n, {}).get("scene") == result["scenes"][n]["scene"] for names, _ in numbers(all_scenes).values() for n in names)
    titles = {"difference": ("whole", "WHOLE (pixel score, whole-train photos)"), "detail": ("detail", "DETAIL (photo edges missing, close-ups)"), "extra": ("extra", "  edges the photo lacks"), "colour": ("colour", "COLOUR (flat paint)")}
    for number, (names, left) in numbers(all_scenes).items():
        key, title = titles[number]
        if key not in result:
            continue
        line = f"{title}: {result[key]:.2f}, nudge {result['nudge'][key]:.2f}"
        if comparable:
            gain = base[key] - result[key]
            line += f", baseline {base[key]:.2f}: " + ("better" if gain > result["nudge"][key] else "worse" if -gain > result["nudge"][key] else "no change that counts")
            # Less missing by adding clutter isn't a gain.
            if key == "detail" and gain > result["nudge"][key] and result["extra"] - base["extra"] > result["nudge"]["extra"]:
                line += ", but not a gain: the edges the photo lacks got worse"
        print(line + (f"; left out, edges match no better than chance: {', '.join(left)}" if left else ""))


if __name__ == "__main__":
    sys.exit(main())
