"""Small areas of a matched render beside the same areas of its photo, each scored.

    python3 scripts/accuracy/cropmatch.py <code> <photo id> <render.png> <out dir> [--train 345-XR] [--slack 2] [--height 600]

The render is a `match-<photo>` view with its .camera.json beside it, as for
edgematch.py. classes/<code>/crops.json names the areas:

    {"areas": [{"name": "near headlamp", "box": [[x0, x1], [z0, z1], [y0, y1]]}, ...]}

Each box is in model coordinates: x back from the nose tip, z across (the
near side negative), y up from the rail. So one list serves every matched
photo: a box is projected by the render's camera, and an area that falls
outside the picture, or comes out smaller than MIN pixels, is skipped.

For each area it writes, upscaled to about --height pixels tall:

    <code>-<photo>-<slug>-pair.png   the photo's crop | the render's crop, the same box
    <code>-<photo>-<slug>-edges.png  the edge match of just that crop (colours as edgematch.py)

and one <code>-<photo>-crops.json with each area's shape score (recall,
precision, F1 of the edges inside the box) and colour score (median CIE76),
and the whole train's and the face's scores, as edgematch.py gives them (a
fix to one area counts only if those don't drop),
and one <code>-<photo>-crops.png contact sheet of every area, worst F1 first.
"""

import json
import os
import re
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from edgematch import GREEN, ORANGE, PINK, colour, overlay, prepare, project, scores  # noqa: E402
from match import class_dir  # noqa: E402

# An area smaller than this (pixels, on its short side) says too little to score.
MIN = 12
# How much is shown round a box, as a share of its size.
PAD = 0.12
# Contact sheet rows: how tall, and how wide at most (a wide area's row is shrunk to fit).
ROW = 220
WIDE = 1600


def boxes(cam, areas, size):
    """Each area's pixel box [x0, y0, x1, y1] in the render, or None where it can't be seen."""
    w, h = size
    out = []
    for a in areas:
        (x0, x1), (z0, z1), (y0, y1) = a["box"]
        corners = [[x, z, y] for x in (x0, x1) for z in (z0, z1) for y in (y0, y1)]
        uv = project(cam, corners)
        u0, v0 = uv.min(axis=0)
        u1, v1 = uv.max(axis=0)
        pu, pv = (u1 - u0) * PAD, (v1 - v0) * PAD
        b = [int(max(0, u0 - pu)), int(max(0, v0 - pv)), int(min(w, u1 + pu)), int(min(h, v1 + pv))]
        out.append(b if min(b[2] - b[0], b[3] - b[1]) >= MIN else None)
    return out


def up(img, height, nearest=False):
    h, w = img.shape[:2]
    k = height / h
    return np.asarray(Image.fromarray(img).resize((max(1, round(w * k)), height), Image.NEAREST if nearest else Image.LANCZOS))


def label(img, text):
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 8 + 7 * len(text), 16], fill=(0, 0, 0))
    d.text((4, 2), text, fill=(255, 255, 255))
    return np.asarray(im)


def main():
    args = sys.argv[1:]
    opt = lambda name, default: args[args.index(name) + 1] if name in args else default
    code, photo, render_path, outdir = args[:4]
    train = opt("--train", None)
    slack = int(opt("--slack", "2"))
    height = int(opt("--height", "600"))
    areas = json.load(open(os.path.join(class_dir(code), "crops.json")))["areas"]
    side = json.load(open(os.path.join(class_dir(code), "match", f"{photo}.json"))).get("side", "near")

    d = prepare(code, photo, render_path, train)
    ph, render, alpha, keep, paint, ep, er = (d[k] for k in ("photo", "render", "alpha", "keep", "paint", "ep", "er"))
    green, pink, orange, whole = scores(ep, er, keep, slack)
    overall = {"train": {"shape": whole, "colour": colour(ph, render, paint)}}
    if d["face_box"]:
        fx0, fy0, fx1, fy1 = d["face_box"]
        fbox = np.zeros(keep.shape, bool)
        fbox[fy0:fy1 + 1, fx0:fx1 + 1] = True
        overall["face"] = {"shape": scores(ep, er, keep & fbox, slack)[3], "colour": colour(ph, render, paint & fbox)}
    edges = overlay(ph, d["screens"], ((green, GREEN), (pink, PINK), (orange, ORANGE)))
    # The render over a mid grey, so its outline shows against nothing.
    a = alpha[..., None]
    shown = np.where(a, render, 60).astype(np.uint8)

    os.makedirs(outdir, exist_ok=True)
    results = []
    for area, b in zip(areas, boxes(d["cam"], areas, (ph.shape[1], ph.shape[0]))):
        slug = re.sub(r"[^a-z0-9]+", "-", area["name"].lower()).strip("-")
        if b is None or area.get("side", side) != side:
            results.append({"name": area["name"], "slug": slug, "seen": False})
            continue
        x0, y0, x1, y1 = b
        box = np.zeros(keep.shape, bool)
        box[y0:y1, x0:x1] = True
        shape = scores(ep, er, keep & box, slack)[3]
        col = colour(ph, render, paint & box)
        stem = os.path.join(outdir, f"{code}-{photo}-{slug}")
        pair = np.hstack([up(ph[y0:y1, x0:x1], height), np.full((height, 6, 3), 255, np.uint8), up(shown[y0:y1, x0:x1], height)])
        Image.fromarray(pair).save(stem + "-pair.png")
        Image.fromarray(up(edges[y0:y1, x0:x1], height, nearest=True)).save(stem + "-edges.png")
        results.append({"name": area["name"], "slug": slug, "seen": True, "box": b, "shape": shape, "colour": col,
                        "pair": stem + "-pair.png", "edges": stem + "-edges.png"})

    seen = sorted((r for r in results if r["seen"]), key=lambda r: r["shape"]["f1"])
    rows = []
    for r in seen:
        x0, y0, x1, y1 = r["box"]
        cells = [up(ph[y0:y1, x0:x1], ROW), up(shown[y0:y1, x0:x1], ROW), up(edges[y0:y1, x0:x1], ROW, nearest=True)]
        gap = np.full((ROW, 4, 3), 255, np.uint8)
        row = np.hstack([cells[0], gap, cells[1], gap, cells[2]])
        if row.shape[1] > WIDE:
            row = np.asarray(Image.fromarray(row).resize((WIDE, round(ROW * WIDE / row.shape[1])), Image.LANCZOS))
        dE = r["colour"]["medianDeltaE"]
        rows.append(label(row, f"{r['name']}  F1 {r['shape']['f1']:.2f}  dE {dE if dE is not None else '-'}"))
    if rows:
        width = max(r.shape[1] for r in rows)
        sheet = np.vstack([np.pad(r, ((0, 4), (0, width - r.shape[1]), (0, 0)), constant_values=255) for r in rows])
        Image.fromarray(sheet).save(os.path.join(outdir, f"{code}-{photo}-crops.png"))
    out = {"code": code, "photo": photo, "render": os.path.abspath(render_path), "slack": slack, **overall,
           "worstFirst": [r["name"] for r in seen], "areas": results}
    with open(os.path.join(outdir, f"{code}-{photo}-crops.json"), "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    for r in seen:
        print(f"{r['shape']['f1']:.3f}  dE {r['colour']['medianDeltaE']}  {r['name']}")
    for k, v in overall.items():
        print(f"{v['shape']['f1']:.3f}  dE {v['colour']['medianDeltaE']}  [{k}]")
    for r in results:
        if not r["seen"]:
            print(f"  not seen: {r['name']}")


if __name__ == "__main__":
    main()
