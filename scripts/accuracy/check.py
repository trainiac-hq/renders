"""Compares the finished model with what the photos measured, for bundle.py check.

A mark is tied to the model by name under "model" in the points file, and its
place is read from the scene the train builds, never typed in:

    "<kind> <corner>"  a corner of the nearest outline of that kind on the mark's side:
                       top-inner, top-outer, bottom-inner, bottom-outer on the front
                       (inner is nearer the centre line), top-front, top-rear,
                       bottom-front, bottom-rear for "window", or centre
    "on <kind>"        the nearest point of such an outline, for a mark on an edge
                       with no corner of its own
    "lamp-head", "lamp-tail", "lamp-marker"   the nearest lamp of that kind
    any name from landmarks.py (door0-front-top, axlebox0, nose-tip)

Kinds: dark (the black round the windscreens), paint (other painted areas on the
front), screen, groove, grille, recess, pocket, lamp (a lamp housing) and window
(on the side). Nothing else is known by name: wipers, handrails, lettering, the
destination display, a cab's side window and whatever is only a box in the spec's
"parts" can't be checked this way.

A name on the front takes its depth from the nose's surface, so depth is never
compared for what is sunk behind it (lamps, glass, recesses, pockets).
"""

import json
import os
import re
import subprocess
from collections import Counter

import numpy as np

from landmarks import Scene, landmarks

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MIRROR = {"L": np.array([-1.0, 1.0, 1.0]), "R": np.ones(3), "C": np.ones(3)}
FACE_KINDS = ("dark", "paint", "screen", "groove", "grille", "recess", "pocket", "lamp")
# A straight edge's bow is the model's alone, so no rail or camera height blurs it
BOW_CM = 1.0
SUNK = re.compile(r"(on )?(lamp-|lamp\d|screen|recess|pocket)")
# Photos fix depth worst: it counts only from views this far apart that also hold it within the tolerance
DEPTH_ANGLE = 45


class Model:
    """A train as built, in the solve's axes: x across to the right of the front, y up, z back from the nose tip."""

    def __init__(self, train, folder):
        os.makedirs(folder, exist_ok=True)
        scene, extra = os.path.join(folder, "scene"), os.path.join(folder, "outlines.json")
        subprocess.run(["bun", os.path.join(ROOT, "pipeline", "isolated.ts"), train, scene], check=True)
        subprocess.run(["bun", os.path.join(ROOT, "scripts", "accuracy", "outlines.ts"), train, extra], check=True)
        self.path = scene
        self.scene = Scene(scene)
        face = self.scene.f["face"]
        flat = json.load(open(extra))
        self.shapes = {
            "dark": flat["dark"], "paint": flat["paint"],
            "screen": face["screens"] + face.get("screenPanes", []),
            "groove": face["grooves"], "grille": face["grilles"], "lamp": face["lamps"],
            "recess": [r.get("outline", r) if isinstance(r, dict) else r for r in face["recesses"]],
            "pocket": [r.get("outline", r) if isinstance(r, dict) else r for r in face["pockets"] or []],
        }
        self.marks = {side: landmarks(scene, side) for side in ("near", "far")}

    def on_face(self, across, y):
        """The point of the nose at [across (our model's y), height], as [x, y, depth] in the solve's axes."""
        for k in range(100):
            back = self.scene.nose_x(y, across * (1 - k * 0.005))
            if back is not None:
                return np.array([-across, y, back])
        raise SystemExit(f"nothing of the nose at height {y:.2f}")

    def outlines(self, kind, side):
        """Each outline of a kind as an (n, 2) array of [x, y], and the part of it on one side ("L", "R", or "C" for all)."""
        for shape in self.shapes[kind]:
            pts = np.array(shape, float)[:, :2] * [-1, 1]
            here = pts if side == "C" else pts[pts[:, 0] * (1 if side == "R" else -1) > 0]
            if len(here):
                yield pts, here

    def side_outlines(self):
        for pane in self.scene.f["panes"]:
            yield np.array(pane, float)[:, :2]

    def place(self, spec, mark, side):
        """Where `spec` is on the model, for a mark at `mark` (solve's axes, as seen on `side`); None if it has no such thing."""
        words = spec.split()
        if len(words) == 1 and spec.startswith("lamp-"):
            units = [u for unit in self.scene.f["face"]["lampUnits"] for u in unit if f"lamp-{u['kind']}" == spec]
            found = [self.on_face(u["x"], u["y"]) for u in units]
        elif len(words) == 1:
            got = self.marks["far" if side == "L" else "near"].get(spec)
            found = [] if got is None else [np.array([-got[1], got[2], got[0]])]
        elif words[0] == "on":
            found = []
            for _, here in self.outlines(words[1], side):
                a, b = here[:-1], np.diff(here, axis=0)
                t = np.clip(((mark[:2] - a) * b).sum(1) / np.maximum((b ** 2).sum(1), 1e-12), 0, 1)
                q = a + t[:, None] * b
                best = q[np.argmin(((q - mark[:2]) ** 2).sum(1))]
                found.append(self.on_face(-best[0], best[1]))
        elif words[0] == "window":
            found = []
            for pane in self.side_outlines():
                q = corner(pane, words[1], {"front": 0, "rear": 1}, (0, 1))
                x = self.scene.half_width(q[1]) * (-1 if side == "L" else 1)
                found.append(np.array([x, q[1], q[0]]))
        else:
            if words[0] not in FACE_KINDS:
                raise SystemExit(f'"{spec}": no kind "{words[0]}"; they are {", ".join(FACE_KINDS)}, window')
            found = []
            for _, here in self.outlines(words[0], side):
                inner = np.abs(here[:, 0])
                q = corner(np.c_[inner, here[:, 1]], words[1], {"inner": 0, "outer": 1}, (0, 1))
                found.append(self.on_face(-q[0] * np.sign(here[:, 0].mean() or 1), q[1]))
        return min(found, key=lambda q: np.linalg.norm(q - mark), default=None)


def corner(pts, name, sides, axes):
    """The point of an outline nearest a corner of its box, or the box's middle."""
    lo, hi = pts.min(0), pts.max(0)
    if name == "centre":
        return (lo + hi) / 2
    level, end = name.split("-")
    want = np.array([(lo, hi)[sides[end]][axes[0]], (lo if level == "bottom" else hi)[axes[1]]])
    return pts[np.argmin(((pts - want) ** 2).sum(1))]


def bow(outline, a, b):
    """How far the outline strays from the straight between its own points nearest a and b, going the short way round."""
    i, j = (int(np.argmin(((outline - p) ** 2).sum(1))) for p in (a, b))
    i, j = sorted((i, j))
    ways = [outline[i:j + 1], np.r_[outline[j:], outline[:i + 1]]]
    path = min(ways, key=lambda w: np.linalg.norm(np.diff(w, axis=0), axis=1).sum())
    if len(path) < 3:
        return 0.0, path
    d = path[-1] - path[0]
    off = (d[0] * (path[:, 1] - path[0, 1]) - d[1] * (path[:, 0] - path[0, 0])) / max(np.linalg.norm(d), 1e-9)
    return float(np.abs(off).max()), path


def edge(run, name, fit, at):
    """The point of a straight fit at another point's place along its own axis (bundle.Problem.curve's polynomials)."""
    a = "xyz".index(fit.get("along", "x"))
    out = np.empty(3)
    out[a] = at[a]
    for row, j in zip(np.reshape(run["fits"][name], (2, -1)), [j for j in range(3) if j != a]):
        out[j] = np.polynomial.polynomial.polyval(at[a] - 1.0, row)
    return out


def judge(values, tolerance):
    """From a difference in each run, the whole set's first: the verdict, and the runs' range."""
    d, spread = values[0], max(values) - min(values)
    if len(values) < 3:
        return "can't tell", spread
    if abs(d) > tolerance and abs(d) > spread:
        return "FAIL", spread
    if abs(d) <= tolerance and spread <= tolerance:
        return "pass", spread
    return "can't tell", spread


WORDS = (("out", "in"), ("high", "low"), ("back", "forward"))
UNSURE, UNSIZED = "can't tell", "no size"


def report(data, model, runs, zero_x, tolerance):
    """`runs` are the solves, the one with every photo first: each {"points": {name: [x, y, z]}, "fits": {...}}."""
    tied = data.get("model", {})
    full = runs[0]["points"]
    photos = {n: {o[0] for o in data["points"] if o[1] == n} for n in full}
    sides = {n: {o[2] for o in data["points"] if o[1] == n} for n in full}
    side = {n: "C" if "C" in s else "L" if s == {"L"} else "R" for n, s in sides.items()}

    def seen(run, name):
        """A mark as one run places it, on the side it was seen, z back from the tip."""
        x, y, z = run["points"][name]
        return np.array([x * MIRROR[side[name]][0], y, zero_x - z])

    zero = data["front"]["zero"]
    places = {}
    if zero in tied and zero in full:
        places[zero] = model.place(tied[zero], seen(runs[0], zero), side[zero])
    datum = places.get(zero) is not None
    # So that a camera height that is out doesn't match a mark to the outline above or below its own
    lift = np.array([0, places[zero][1] - seen(runs[0], zero)[1], 0]) if datum else 0
    for name, spec in tied.items():
        if name in full and name != zero:
            places[name] = model.place(spec, seen(runs[0], name) + lift, side[name])

    def differences(run, name):
        """Model less photo, in cm: out from the centre line, up, back."""
        p, q = seen(run, name), places[name]
        out = abs(q[0]) - abs(p[0]) if side[name] != "C" else q[0] - p[0]
        return np.array([out, q[1] - p[1], q[2] - p[2]]) * 100

    # Without one the scale can be far out, and no range shows it
    sized = any(prior[0] in full for prior in data.get("priors", []))
    tally = Counter()

    def settle(verdict):
        verdict = verdict if sized else UNSIZED
        tally[verdict] += 1
        return verdict

    def line(label, spec, rows, axes, at, depth=False, doubt=None):
        got = [judge([r[k] for r in rows], tolerance) for k in axes]
        # A point the photos hardly fix on one axis isn't fixed well enough to judge on the other
        if doubt or any(spread > 5 * tolerance for _, spread in got):
            got = [(UNSURE, spread) for _, spread in got]
        words = [f"{abs(rows[0][k]):4.1f} {WORDS[k][int(rows[0][k] < 0)]} (±{spread:.1f})"
                 for k, (_, spread) in zip(axes, got)]
        verdicts = [v for v, _ in got]
        if depth:
            d = rows[0][2]
            v, spread = judge([r[2] for r in rows], tolerance)
            said = f"{abs(d):4.1f} {WORDS[2][int(d < 0)]} (±{spread:.1f})"
            if SUNK.match(spec):
                words.append("[depth not compared: sunk]")
            elif runs[0]["angles"].get(label, 0) >= DEPTH_ANGLE and spread <= tolerance and len(rows) >= 3 and not doubt:
                words.append(said)
                verdicts.append(v)
            else:
                words.append(f"[depth {said}, not judged]")
        verdict = settle("FAIL" if "FAIL" in verdicts else UNSURE if UNSURE in verdicts else "pass")
        why = f"  ({doubt})" if doubt else ""
        print(f"  {verdict:10s} {label:12s} {spec:22s} {abs(at[0]):5.2f} out {at[1]:4.2f} up "
              f"{np.linalg.norm(rows[0][list(axes)]):5.1f} cm:  {'  '.join(words)}{why}")

    print(f"\nModel against photos, tolerance {tolerance:g} cm; ± is the range as each photo is left out. "
          "The metres are where on the model each name landed: see that it is the thing you marked.")
    if not sized:
        print("No real size given, so nothing below is passed or failed.")
    if datum:
        rows = [differences(r, zero) for r in runs if zero in r["points"]]
        print(f"Heights are taken from {zero}; its own height above the rails:")
        # One photo's rails can't be checked against anything: leaving it out leaves no rails at all
        lone = None if len({o[0] for o in data.get("rails", [])}) > 1 else "rails picked on fewer than two photos"
        line(zero, tied[zero], rows, (1,), places[zero], doubt=lone)
    for name, spec in tied.items():
        if name not in full or places[name] is None:
            why = "the photos don't place it" if name not in full else "the model has nothing of that name"
            print(f"  {settle(UNSURE):10s} {name:12s} {spec:22s} {why}")
            continue
        rows = []
        for r in runs:
            if name in r["points"] and (not datum or zero in r["points"]):
                row = differences(r, name)
                if datum:
                    row[1] -= differences(r, zero)[1]
                rows.append(row)
        if len(photos[name]) < 3:
            rows = rows[:1]
        line(name, spec, rows, (0, 1), places[name], depth=True)

    straight = {n: f for n, f in data.get("fits", {}).items() if f.get("degree", 2) == 1 and "model" in f}
    for name, fit in straight.items():
        for s in sorted({o[2] for o in data.get("curves", []) if o[1] == name}):
            traced = Counter(o[0] for o in data["curves"] if o[1] == name and o[2] == s)
            label = f"{name}.{s}"
            if max(traced.values()) < 3:
                print(f"  {settle(UNSURE):10s} {label:12s} trace three points or more along it on a photo")
                continue
            bows, offs = [], []
            for r in runs:
                if name not in r["fits"]:
                    continue
                if not set(fit["ends"]) <= set(r["points"]):
                    continue
                # The photos' line itself, between where the end marks are: the marks needn't be exact spots
                if datum and zero not in r["points"]:
                    continue
                lift = differences(r, zero)[1] / 100 if datum else 0
                ends = [edge(r, name, fit, r["points"][n])[:2] * [MIRROR[s][0], 1] + [0, lift] for n in fit["ends"]]
                mid = (ends[0] + ends[1]) / 2
                shapes = [whole for whole, _ in model.outlines(fit["model"], s)]
                if not shapes:
                    break
                outline = min(shapes, key=lambda w: np.linalg.norm(w - mid, axis=1).min())
                # Inset from the ends, where a turn into the next edge begins
                inner = [ends[0] + (ends[1] - ends[0]) * t for t in (0.08, 0.92)]
                b, path = bow(outline, *inner)
                way = (ends[1] - ends[0]) / np.linalg.norm(ends[1] - ends[0])
                off = np.abs(way[0] * (path[:, 1] - ends[0][1]) - way[1] * (path[:, 0] - ends[0][0])).max()
                bows.append(b * 100)
                offs.append(off * 100)
            if not bows:
                print(f"  {settle(UNSURE):10s} {label:12s} the model has no {fit['model']} outline on that side")
                continue
            v, spread = judge(bows, BOW_CM)
            w, moved = judge(offs, tolerance)
            verdict = settle("FAIL" if "FAIL" in (v, w) else v if v != "pass" else w)
            print(f"  {verdict:10s} {label:12s} straight on {fit['model']:10s} model bows {bows[0]:.1f} cm (±{spread:.1f}, "
                  f"allowed {BOW_CM:g}), strays {offs[0]:.1f} cm from the photos' line (±{moved:.1f})")

    if sized:
        print(f"{tally['pass']} pass, {tally['FAIL']} FAIL, {tally[UNSURE]} {UNSURE}")
    else:
        print(f"{tally[UNSIZED]} listed, none judged: no real size given")
    unchecked = sorted(set(full) - set(tied))
    if unchecked:
        print("marked but tied to nothing on the model:", ", ".join(unchecked))
