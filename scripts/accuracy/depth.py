"""How far things stand out of a flat surface, from two photos whose cameras
match.py has solved:

    python3 scripts/accuracy/depth.py <code> <name>

`classes/<code>/depth/<name>.json`:

    {"views": ["a", "b"],                             # the two solved cameras' names
     "points": {"corner 1": [[u, v], [u, v]], ...},   # one point, picked in each photo's own pixels
     "plane": ["corner 1", "corner 2", "corner 3"],   # three or more of them on the flat reference
     "scale": [["corner 1", "corner 2"], 0.52]}       # optional: two of them and their true distance (m)

Each point is listed with how far it stands out of the plane towards the
cameras (less than 0: sunk in), and by how much its two sight lines miss
each other, which is how far to trust it. Needs OpenCV.
"""

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lines import ROOT, ray  # noqa: E402


def meet(a, b):
    """The point nearest two sight lines, and how far apart they pass."""
    (p, u), (q, v) = a, b
    s, t = np.linalg.lstsq(np.column_stack([u, -v]), q - p, rcond=None)[0]
    x, y = p + s * u, q + t * v
    return (x + y) / 2, np.linalg.norm(x - y)


def depths(spec, cameras):
    """(baseline over distance, {point: (metres out of the plane, metres the sight lines miss by)})."""
    found = {n: meet(*(ray(uv, c) for uv, c in zip(picks, cameras))) for n, picks in spec["points"].items()}
    scale = 1.0
    if "scale" in spec:
        (a, b), metres = spec["scale"]
        scale = metres / np.linalg.norm(found[a][0] - found[b][0])
    flat = np.array([found[n][0] for n in spec["plane"]])
    middle = flat.mean(0)
    normal = np.linalg.svd(flat - middle)[2][-1]
    eyes = [np.array(c["camera"]["matrix"])[:3, 3] for c in cameras]
    if normal @ (eyes[0] - middle) < 0:
        normal = -normal
    apart = np.linalg.norm(eyes[0] - eyes[1]) / np.mean([np.linalg.norm(e - middle) for e in eyes])
    return apart, {n: (scale * (normal @ (p - middle)), scale * miss) for n, (p, miss) in found.items()}


def main(argv):
    code, name = argv
    base = os.path.join(ROOT, "classes", code)
    spec = json.load(open(os.path.join(base, "depth", f"{name}.json")))
    cameras = [json.load(open(os.path.join(base, "match", f"{v}.solved.json"))) for v in spec["views"]]
    apart, found = depths(spec, cameras)
    print(f"cameras {apart:.2f} of their distance apart" + (": too close, take another pair" if apart < 1 / 8 else ""))
    for n, (out, miss) in found.items():
        tag = "  on the plane" if n in spec["plane"] else ""
        print(f"  {n:24s} {out * 1000:+6.0f} mm  (sight lines miss by {miss * 1000:.0f} mm){tag}")


if __name__ == "__main__":
    main(sys.argv[1:])
