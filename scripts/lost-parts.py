#!/usr/bin/env python3
"""Lists what a class's spec had on main and has lost or visibly shrunk here: `lost-parts.py B92 [base]`.

A score can't see a part that goes missing where the photo's edges are faint, so this reads the specs themselves.
Areas of the front are what's left showing once the layers over them are drawn, so glass grown over its frame counts.
It sees shapes and sizes, not colours. Needs numpy and OpenCV (the scoring venv has them).
"""

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CELL = 0.004
# Bottom to top, as the front is drawn.
LAYERS = ("shapes", "dark", "screens", "grilles", "pockets", "blocks", "lamps")


def mask_of(item):
    """The area of the front one of its items takes, seen from ahead, or None if it has none."""
    canvas = np.zeros((int(4.5 / CELL), int(3.6 / CELL)), np.uint8)
    outline = item.get("poly") or item.get("housing") or item.get("outline")
    box = item.get("box")
    if isinstance(outline, dict):
        item, outline, box = outline, outline.get("poly"), outline.get("box")
    if outline:
        points = [(p[0], p[1]) for p in outline]
    elif box:
        z0, y0, z1, y1 = box[:4]
        points = [(z0, y0), (z1, y0), (z1, y1), (z0, y1)]
    else:
        return None
    for side in (1, -1) if item.get("mirror") else (1,):
        cv2.fillPoly(canvas, [np.array([((side * z + 1.8) / CELL, y / CELL) for z, y in points], np.int32)], 1)
    return canvas > 0


def front(spec):
    """[(layer, index, item, whole mask, showing mask)]."""
    face = spec["model"].get("face", {})
    items = []
    for layer in LAYERS:
        value = face.get(layer) or []
        for i, item in enumerate(value if isinstance(value, list) else []):
            mask = mask_of(item) if isinstance(item, dict) else None
            if mask is not None:
                items.append((layer, i, item, mask))
    out, covered = [], None
    for layer, i, item, mask in reversed(items):
        covered = np.zeros_like(mask) if covered is None else covered
        out.append((layer, i, item, mask, mask & ~covered))
        covered = covered | mask
    return out[::-1]


def where(mask):
    ys, zs = np.nonzero(mask)
    return f"z {zs.min() * CELL - 1.8:+.2f}..{zs.max() * CELL - 1.8:+.2f}, y {ys.min() * CELL:.2f}..{ys.max() * CELL:.2f}"


def lost_front(was, now, ratio):
    now_items = front(now)
    for layer, i, _, mask, showing in front(was):
        area = showing.sum() * CELL**2
        if area < 0.002:
            continue
        # Matched by place, not order: items get added and reordered.
        same = [(np.logical_and(mask, m).sum() / np.logical_or(mask, m).sum(), s) for other, _, _, m, s in now_items if other == layer]
        overlap, kept = max(same, key=lambda q: q[0], default=(0, None))
        if overlap < 0.2:
            yield f"face.{layer}[{i}] gone ({area:.3f} m2, {where(mask)})"
        elif kept.sum() < ratio * showing.sum():
            yield f"face.{layer}[{i}] shows {kept.sum() * CELL**2:.3f} m2 of {area:.3f} ({kept.sum() / showing.sum():.0%}), {where(mask)}"


def extent(part):
    """(centre, size) as (along, up, across) of one of a car's parts, on the near side where it's on both."""
    if "box" in part:
        x0, x1, y0, y1, z0, z1 = part["box"]
        points = [(x0, y0, z0), (x1, y1, z1)]
    elif "rod" in part or "points" in part:
        r = part.get("r", 0)
        points = [(p[0] + s * r, p[1] + s * r, p[2] + s * r) for p in part.get("rod") or part["points"] for s in (-1, 1)]
    elif "prism" in part:
        if part.get("axis") == "z":
            points = [(x, y, z) for x, y in part["prism"] for z in (part["from"], part["to"])]
        elif part.get("axis") == "y":
            points = [(x, y, z) for x, z in part["prism"] for y in (part["from"], part["to"])]
        else:
            points = [(x, y, z) for z, y in part["prism"] for x in (part["from"], part["to"])]
    else:
        return None
    points = np.array(points, float)
    if part.get("sides") == "across":
        half = np.abs(points[:, 2]).max()
        points = np.vstack([points, points * (1, 1, 0) + (0, 0, half), points * (1, 1, 0) - (0, 0, half)])
    low, high = points.min(0), points.max(0)
    return (low + high) / 2, high - low


def face_area(size):
    """The biggest face of a thing that size, which is about what's seen of it."""
    a = np.sort(np.maximum(size, 0.005))
    return a[1] * a[2]


def lost_parts(was, now, ratio):
    cars = lambda spec: [("cab", spec["model"].get("cab", {})), ("next", spec["model"].get("next", {}))] + [
        (f"more[{i}]", car) for i, car in enumerate(spec["model"].get("more", []))
    ]
    new_cars = dict(cars(now))
    for name, car in cars(was):
        other = new_cars.get(name, {})
        there = [e for e in map(extent, other.get("parts", [])) if e]
        for i, part in enumerate(car.get("parts", [])):
            e = extent(part)
            if not e or face_area(e[1]) < 0.001:
                continue
            centre, size = e
            near = [s for c, s in there if np.all(np.abs(c - centre) <= size / 2 + 0.06)]
            kept = sum(face_area(s) for s in near)
            if kept < ratio * face_area(size):
                what = "gone" if not near else f"down to {kept / face_area(size):.0%}"
                at = ", ".join(f"{a} {v:.2f}" for a, v in zip("xyz", centre))
                yield f"{name}.parts[{i}] {what}: {part.get('color', 'body')} {'x'.join(f'{v * 100:.0f}' for v in size)} cm at {at}"
        for key, value in car.items():
            if key == "parts":
                continue
            if key not in other:
                yield f"{name}.{key} gone"
            elif isinstance(value, list) and len(other[key]) < len(value):
                yield f"{name}.{key} has {len(other[key])} of {len(value)}"


def lost_keys(was, now, path):
    for key, value in was.items():
        if key not in now:
            yield f"{path}{key} gone"
        elif isinstance(value, dict) and isinstance(now[key], dict):
            yield from lost_keys(value, now[key], f"{path}{key}.")
        elif isinstance(value, list) and isinstance(now[key], list) and len(now[key]) < len(value) and key not in ("parts",):
            yield f"{path}{key} has {len(now[key])} of {len(value)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("cls", metavar="class")
    parser.add_argument("base", nargs="?", help="what to compare with (default: where this branch left origin/main)")
    parser.add_argument("--ratio", type=float, default=0.6, help="report what's below this share of its old size")
    args = parser.parse_args()
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    base = args.base or git("merge-base", "HEAD", "origin/main").strip()
    path = f"classes/{args.cls}/spec.json"
    was, now = json.loads(git("show", f"{base}:{path}")), json.loads((ROOT / path).read_text())
    found = [*lost_front(was, now, args.ratio), *lost_parts(was, now, args.ratio)]
    found += [line for line in lost_keys({k: v for k, v in was.items() if k in ("model", "livery")}, now, "") if ".cab." not in line and ".next." not in line]
    print(f"{args.cls} against {base[:7]}: {len(found)} lost or shrunk")
    for line in found:
        print(f"  {line}")


if __name__ == "__main__":
    main()
