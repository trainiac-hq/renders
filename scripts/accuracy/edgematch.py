"""Edges of a matched render against its photo, and how near its colours are.

    python3 scripts/accuracy/edgematch.py <code> <photo id> <render.png> <out dir> [--train 333-NT] [--slack 2]

The render is a `match-<photo>` view (render-all.ts --views match-<photo>),
so it was taken with the photo's solved camera. Both are run through Canny,
and one picture is drawn over the photo, dimmed:

    green   an edge in both, within --slack pixels of each other
    pink    an edge in the photo that ours hasn't: something missing or misplaced
    orange  an edge only in ours: something we have that the train hasn't, or in the wrong place

Only edges on the train count: inside the render's outline, grown by
GROW pixels so that a silhouette that's too small still shows pink. The
windscreens are masked out (they're projected from the scene with the
render's own camera), since what they reflect isn't the train's shape.

Shape and colour are scored apart, over the whole train and over the face
alone (a close-up: the box round the nose's projected points):

    shape   recall (photo edges we have), precision (our edges the photo has), and F1
    colour  the median CIE76 difference in Lab between photo and render, over the
            train's own pixels with the screens and the edges themselves left out

Writes <out>/<code>-<photo>-edgematch.png and <code>-<photo>-edgematch.json.
"""

import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landmarks import Scene  # noqa: E402
from match import ROOT, camera_matrix, class_dir, scene_for  # noqa: E402

# How far past the render's outline photo edges still count, in pixels.
GROW = 12
GREEN, PINK, ORANGE = (40, 220, 60), (255, 80, 200), (255, 150, 0)


def photo_like(code, photo, size):
    """The photo as the render sees it: undistorted by the solve's k1 and at the render's size."""
    base = class_dir(code)
    m = json.load(open(os.path.join(base, "match", f"{photo}.json")))
    solved = json.load(open(os.path.join(base, "match", f"{photo}.solved.json")))
    ev = json.load(open(os.path.join(base, "evidence.json")))
    img = Image.open(os.path.join(base, ev["refs"][m["ref"]]["file"])).convert("RGB")
    k1 = solved["camera"]["k1"]
    if abs(k1) > 1e-6:
        K = camera_matrix(solved["focalPx"], *img.size)
        K[0, 2], K[1, 2] = solved["principal"]
        img = Image.fromarray(cv2.undistort(np.asarray(img), K, np.array([k1, 0, 0, 0, 0])))
    return np.asarray(img.resize(size, Image.LANCZOS))


def project(cam, pts):
    """World points [x along, z across, y up] to pixels, by a render's camera.json."""
    w, h = cam["width"], cam["height"]
    f = cam["lens"] / cam["sensor"] * w
    M = np.array(cam["worldToCamera"])
    P = np.c_[np.asarray(pts, float), np.ones(len(pts))] @ M.T
    depth = -P[:, 2]
    u = w / 2 - cam["shift"][0] * w + f * P[:, 0] / depth
    v = h / 2 + cam["shift"][1] * w - f * P[:, 1] / depth
    return np.c_[u, v]


def on_face(sc, outline):
    """A face outline [z, y] put on the nose's surface, as landmarks are."""
    out = []
    for z, y in outline:
        x = sc.nose_x(y, z)
        if x is not None:
            out.append([x, z, y])
    return out


def canny(rgb):
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (5, 5), 0)
    return cv2.Canny(g, 40, 120) > 0


def scores(ep, er, region, slack):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * slack + 1, 2 * slack + 1))
    near_r = cv2.dilate(er.astype(np.uint8), k) > 0
    near_p = cv2.dilate(ep.astype(np.uint8), k) > 0
    ep, er = ep & region, er & region
    green = ep & near_r
    pink = ep & ~near_r
    orange = er & ~near_p
    recall = green.sum() / max(1, ep.sum())
    precision = (er & near_p).sum() / max(1, er.sum())
    f1 = 2 * recall * precision / max(1e-9, recall + precision)
    return green, pink, orange, {"recall": round(float(recall), 3), "precision": round(float(precision), 3), "f1": round(float(f1), 3)}


def colour(photo, render, where):
    a = cv2.cvtColor(photo, cv2.COLOR_RGB2LAB).astype(np.float32)
    b = cv2.cvtColor(render, cv2.COLOR_RGB2LAB).astype(np.float32)
    # OpenCV's 8-bit Lab: L is scaled to 0-255.
    for x in (a, b):
        x[..., 0] *= 100 / 255
        x[..., 1:] -= 128
    d = np.linalg.norm(a - b, axis=2)[where]
    return {"medianDeltaE": round(float(np.median(d)), 1) if d.size else None, "pixels": int(d.size)}


def fresh_scene(code, train):
    """The train's scene as the checkout now builds it, rebuilt when anything it's built from
    (the class's folder, model/, pipeline/'s TypeScript) is newer than it: a scene left from
    before a change to the windscreens would mask the old glass."""
    workdir = os.path.join(ROOT, "out", "match", train)
    built = os.path.join(workdir, "scene.json")
    if os.path.exists(built):
        when = os.path.getmtime(built)
        sources = [os.path.join(class_dir(code), "spec.json")]
        for folder in ("model", "pipeline", "classes"):
            for name in os.listdir(os.path.join(ROOT, folder)):
                if name.endswith(".ts"):
                    sources.append(os.path.join(ROOT, folder, name))
        if any(os.path.getmtime(f) > when for f in sources if os.path.exists(f)):
            os.remove(built)
    return scene_for(train, workdir)


def prepare(code, photo, render_path, train=None):
    """What both edgematch and crops.py need: the photo at the render's size, the render, its
    outline and camera, the region where edges count, the screens' mask, both images' edges,
    the face's box, and the solid paint where colour is compared."""
    rgba = Image.open(render_path).convert("RGBA")
    size = rgba.size
    render = np.asarray(rgba)[:, :, :3]
    alpha = np.asarray(rgba)[:, :, 3] > 250
    cam = json.load(open(render_path.replace(".png", ".camera.json")))
    ph = photo_like(code, photo, size)

    region = cv2.dilate(alpha.astype(np.uint8), np.ones((2 * GROW + 1, 2 * GROW + 1), np.uint8)) > 0
    screens = np.zeros(alpha.shape, np.uint8)
    face_box = None
    if train:
        sc = Scene(fresh_scene(code, train))
        face = sc.f["face"]
        for scr in face["screens"]:
            pts = on_face(sc, scr)
            if len(pts) > 2:
                cv2.fillPoly(screens, [np.round(project(cam, pts)).astype(np.int32)], 1)
        # A little past the glass's edge too: its frame's reflections.
        screens = cv2.dilate(screens, np.ones((7, 7), np.uint8))
        n = sc.f["nose"]
        grid = [[sc.nose_x(y, z), z, y] for y in np.arange(n["y0"], n["y0"] + n["ny"] * n["step"], 0.1)
                for z in np.arange(n["z0"], n["z0"] + n["nz"] * n["step"], 0.1)]
        uv = project(cam, [p for p in grid if p[0] is not None])
        x0, y0 = np.clip(uv.min(axis=0), 0, None).astype(int)
        x1, y1 = np.minimum(uv.max(axis=0), [size[0] - 1, size[1] - 1]).astype(int)
        face_box = (x0, y0, x1, y1)
    keep = region & (screens == 0)
    ep, er = canny(ph), canny(render)
    solid = cv2.erode(alpha.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    edgy = cv2.dilate((ep | er).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    paint = solid & (screens == 0) & ~edgy
    return {"photo": ph, "render": render, "alpha": alpha, "cam": cam, "keep": keep, "screens": screens,
            "ep": ep, "er": er, "face_box": face_box, "paint": paint}


def overlay(ph, screens, marks):
    """The photo dimmed, with each (mask, colour) drawn over it."""
    out = (ph * 0.3).astype(np.uint8)
    out[screens > 0] = (out[screens > 0] * 0.5).astype(np.uint8)
    k = np.ones((2, 2), np.uint8)
    for mask, c in marks:
        out[cv2.dilate(mask.astype(np.uint8), k) > 0] = c
    return out


def main():
    args = sys.argv[1:]
    opt = lambda name, default: args[args.index(name) + 1] if name in args else default
    code, photo, render_path, outdir = args[:4]
    train = opt("--train", None)
    slack = int(opt("--slack", "2"))
    d = prepare(code, photo, render_path, train)
    ph, render, face_box, keep, paint = d["photo"], d["render"], d["face_box"], d["keep"], d["paint"]
    ep, er = d["ep"], d["er"]
    green, pink, orange, shape = scores(ep, er, keep, slack)
    result = {"code": code, "photo": photo, "render": os.path.abspath(render_path), "slack": slack,
              "train": {"shape": shape, "colour": colour(ph, render, paint)}}
    if face_box:
        x0, y0, x1, y1 = face_box
        box = np.zeros(keep.shape, bool)
        box[y0:y1 + 1, x0:x1 + 1] = True
        result["face"] = {"box": [int(v) for v in face_box], "shape": scores(ep, er, keep & box, slack)[3], "colour": colour(ph, render, paint & box)}

    out = overlay(ph, d["screens"], ((green, GREEN), (pink, PINK), (orange, ORANGE)))
    if face_box:
        cv2.rectangle(out, face_box[:2], face_box[2:], (120, 120, 120), 1)
    os.makedirs(outdir, exist_ok=True)
    stem = os.path.join(outdir, f"{code}-{photo}-edgematch")
    Image.fromarray(out).save(stem + ".png")
    with open(stem + ".json", "w") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
