"""Lays lines traced on a photo over renders from the photo's solved camera.

    python3 scripts/accuracy/lines.py <code> <photo> [old=<render.png> new=<render.png>] [--out out/lines] [--raw]

`classes/<code>/lines/<photo>.json`, where <photo> is the name of a camera
solved by match.py:

    {"crop": [x0, y0, x1, y1],          # optional, in the photo's pixels
     "lines": [{"name": "plate, lower edge",
                "points": [[u, v], ...],  # in the photo's own pixels, at full size
                "inferred": true,         # optional: the photo doesn't show the edge, so it's dashed
                "x": 0.1,                 # optional: metres back from the nose tip the line is at (default 0);
                                          # "y": 1.2 instead for a line on a side, that far across
                "ours": [[u, v], ...]}]}  # optional: the same edge on the last render, in its pixels

The sheet is the photo with the lines, each render with them, and the last
render without. With no renders it's the photo alone, for checking the trace.
Where a line has `ours`, how far that is from the line is listed in cm,
largest first. The photo's brightness is evened out unless --raw. Needs OpenCV.
"""

import json
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from even import open_photo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
PINK = (255, 0, 200)


def lens(solved):
    f, (cx, cy) = solved["focalPx"], solved["principal"]
    return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]]), np.array([solved["camera"]["k1"], 0, 0, 0, 0])


def straighten(points, solved):
    """Photo pixels as a lens without distortion, which is what renders, would have them."""
    K, dist = lens(solved)
    return cv2.undistortPoints(np.float64(points).reshape(-1, 1, 2), K, dist, P=K).reshape(-1, 2)


def ray(uv, solved):
    """The camera and the direction through a photo's pixel, in the model's metres (x back, y across, z up); one of the
    direction is one metre of depth."""
    K, _ = lens(solved)
    m = np.array(solved["camera"]["matrix"])
    u, v = straighten([uv], solved)[0]
    return m[:3, 3], m[:3, :3] @ [(u - K[0, 2]) / K[0, 0], -(v - K[1, 2]) / K[1, 1], -1.0]


def depth_of(line, solved):
    camera, way = ray(np.mean(line["points"], axis=0), solved)
    axis = 1 if "y" in line else 0
    at = np.copysign(line["y"], camera[1]) if axis else line.get("x", 0.0)
    return (at - camera[axis]) / way[axis]


def gap(point, line):
    """How far a point is from a line of straight pieces."""
    p, line = np.float64(point), np.float64(line)
    a, ab = line[:-1], np.diff(line, axis=0)
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab**2).sum(1), 1e-9), 0, 1)
    return np.linalg.norm(a + t[:, None] * ab - p, axis=1).min()


def differences(lines, solved, width):
    """[(cm, name)] for the lines traced on a render this wide too, largest first."""
    scale = width / solved["size"][0]
    out = []
    for line in lines:
        if "ours" in line:
            traced = straighten(line["points"], solved) * scale
            px = max(gap(p, traced) for p in line["ours"])
            out.append((px * depth_of(line, solved) / (solved["focalPx"] * scale) * 100, line["name"]))
    return sorted(out, reverse=True)


def draw(image, lines, points, width):
    out = image.copy()
    d = ImageDraw.Draw(out)
    for line, pts in zip(lines, points):
        for a, b in zip(pts[:-1], pts[1:]):
            n = max(int(np.linalg.norm(b - a) / (4 * width)), 1) if line.get("inferred") else 1
            for i in range(0, n, 2):
                d.line([tuple(a + (b - a) * i / n), tuple(a + (b - a) * (i + 1) / n)], fill=PINK, width=width)
    return out


def main(argv):
    out = os.path.join(ROOT, "out", "lines")
    if "--out" in argv:
        i = argv.index("--out")
        out, argv = argv[i + 1], argv[:i] + argv[i + 2 :]
    raw = "--raw" in argv
    argv = [a for a in argv if a != "--raw"]
    code, name, renders = argv[0], argv[1], [a.split("=", 1) for a in argv[2:]]
    base = os.path.join(ROOT, "classes", code)
    spec = json.load(open(os.path.join(base, "lines", f"{name}.json")))
    solved = json.load(open(os.path.join(base, "match", f"{name}.solved.json")))
    ref = json.load(open(os.path.join(base, "match", f"{name}.json")))["ref"]
    ev = json.load(open(os.path.join(base, "evidence.json")))["refs"][ref]
    photo = open_photo(os.path.join(base, ev["file"]), raw)
    w, h = photo.size
    crop = spec.get("crop", [0, 0, w, h])
    lines = spec["lines"]
    # A small crop is blown up, so that its lines can be looked at.
    k = max(1.0, 800 / (crop[2] - crop[0]))
    size = (round((crop[2] - crop[0]) * k), round((crop[3] - crop[1]) * k))

    traced = [np.float64(line["points"]) for line in lines]
    flat = photo
    if renders:
        # A render has no lens distortion, so it's taken out of the photo and its lines.
        flat = Image.fromarray(cv2.undistort(np.asarray(photo), *lens(solved)))
        traced = [straighten(line["points"], solved) for line in lines]
    wide = max(2, round(size[0] / 500))

    def panel(image, marked=True):
        cut = image.resize(size, Image.LANCZOS, box=crop)
        return draw(cut, lines, [(p - crop[:2]) * k for p in traced], wide) if marked else cut

    panels = [("photo", panel(flat))]
    for i, (label, path) in enumerate(renders):
        render = Image.open(path).convert("RGBA")
        width = render.width
        full = Image.new("RGBA", render.size, "white")
        full.alpha_composite(render)
        full = full.convert("RGB").resize((w, h), Image.LANCZOS)
        panels.append((f"{label}, lines", panel(full)))
        if i == len(renders) - 1:
            panels.append((f"{label}, no lines", panel(full, False)))

    font = ImageFont.load_default(max(14, size[0] // 45))
    head, foot = round(font.size * 1.6), round(font.size * 4.6)
    sheet = Image.new("RGB", (size[0] * len(panels) + 8 * (len(panels) - 1), head + size[1] + foot), "white")
    d = ImageDraw.Draw(sheet)
    for i, (label, panel) in enumerate(panels):
        x = i * (size[0] + 8)
        d.text((x + 8, 4), label, fill="black", font=font)
        sheet.paste(panel, (x, head))
    credit = f"Photo: {ev['author']}, {ev['licence']}.\nCropped, lines added{'' if raw else ', brightness evened'}; shared under the photo's licence.\n{ev['commons']}"
    d.multiline_text((8, head + size[1] + 6), credit, fill="black", font=font)
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{code}-{name}-lines.png")
    sheet.save(path)
    print(path)
    if renders:
        for cm, line in differences(lines, solved, width):
            print(f"  {cm:5.1f} cm  {line}")


if __name__ == "__main__":
    main(sys.argv[1:])
