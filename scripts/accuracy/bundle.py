"""Measures a train from photos: solves every camera and every marked point
together, from the photos alone, so that what comes out can check our model.

    python3 scripts/accuracy/bundle.py solve 1996 [--between door_t.L door_b.L] [--drop-point NAME] [--once]
    python3 scripts/accuracy/bundle.py overlay 1996 s73 s89 --train 1996-LT [--raw]
    python3 scripts/accuracy/bundle.py check 1996 --train 1996-LT [--tolerance 2]

The marks are in classes/<code>/points.json, and CONTRIBUTING.md, "Measure
from photos", says what goes in it. `solve` also leaves each photo out in
turn (not with --once) and gives each number's range over those runs.
`overlay` draws the model's edges over photos from their solved cameras.
A photo's focal length is its lens data's (lens.py: classes/<code>/lens.json,
or else the entry's "f35"), held within lens.ALLOWED. A photo with none is
named, with how uncertain its solved focal length is, and `solve` fails
unless what it marks reaches lens.LONG_M along the train.
`check` says, mark by mark, how far the finished model is from the photos
(check.py says how a mark names its place on the model).

Frame: x across (positive to the right seen from the front), y up from the
rail head, z out of the front towards the viewer, z = 0 at the "zero" point.
A point seen as "L" is the mirror of the same point seen as "R". "fits" are
edges with no point to match: a smooth curve along one axis, fitted to pixels
traced along them.

Needs NumPy, SciPy, OpenCV and Pillow.
"""

import os

# The solver's matrices are small, and BLAS threads only fight over them
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import argparse
import hashlib
import json
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import least_squares

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check  # noqa: E402
import even  # noqa: E402
import lens  # noqa: E402
from match import blender_camera, edges  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
# Between the centres of the two rail heads: standard gauge plus one BS95R head (70 mm)
RAIL_CENTRES = 1.505
# Camera parameters: rvec, tvec, f, cx, cy, k1, then the track under it: x0, height, yaw, pitch
NCAM = 14
MIRROR = {"L": np.array([-1.0, 1.0, 1.0]), "R": np.ones(3), "C": np.ones(3)}
AXES = {"x": 0, "y": 1, "z": 2}


def project(cam, X, size):
    R = cv2.Rodrigues(cam[:3])[0]
    p = X @ R.T + cam[3:6]
    xy = p[:, :2] / np.maximum(p[:, 2:], 0.1)
    r2 = (xy ** 2).sum(1, keepdims=True)
    return xy * (1 + cam[9] * r2) * cam[6] + np.array([size[0] / 2 + cam[7], size[1] / 2 + cam[8]])


def focal(ph):
    """The focal length in pixels that the photo's lens data gives, the least it can be where that's a
    range, or None with no data. A crop keeps the pixels of the full sensor frame."""
    if "lens" in ph:
        return ph["lens"][0]
    if not ph.get("f35"):
        return None
    return ph["f35"] * ph.get("zoom", 1) * np.hypot(*ph.get("native", ph["size"])) / np.hypot(36, 24)


def held(ph):
    """The range a camera's focal length is held to, in pixels."""
    least, most = ph["lens"] if "lens" in ph else (focal(ph), focal(ph))
    if least is None:
        return 1.0, np.inf
    return least * (1 - lens.ALLOWED), (most * (1 + lens.ALLOWED) if most else np.inf)


def read_lenses(data, code):
    """Gives each photo's entry the focal length lens.json records for it."""
    for k, ph in data["photos"].items():
        _, rec = lens.record(code, ph.get("commons"), ph.get("title"), ph.get("file"))
        if not rec:
            continue
        got = lens.for_copy(rec, ph["size"])
        if got["f"] is None:
            continue
        # A crop listed with its camera's whole frame ("native") isn't a guess
        if "native" in ph and got["guessed"]:
            got = lens.for_copy({**rec, "frame": [v * rec["size"][0] / ph["size"][0] for v in ph["native"]]}, ph["size"])
        said = focal({k: v for k, v in ph.items() if k != "lens"})
        if said and abs(lens.miss(said, got)) > lens.LIMIT:
            print(f'WARNING: {k}: the entry\'s "f35" is {lens.miss(said, got):+.0%} off its lens data, which is used', file=sys.stderr)
        ph["lens"] = [got["f"], got["high"]]


def rail_depths(prob, p, k):
    """The z (m) at which each of a photo's rail picks meets the rail head, and that pick's pixel error."""
    idx = [i for i, o in enumerate(prob.rails) if o[0] == k]
    if not idx:
        return [], []
    c = prob.cam(p, k)
    R = cv2.Rodrigues(c[:3])[0]
    size = prob.photos[k]["size"]
    rays = (prob.rail_uv[idx] - [size[0] / 2 + c[7], size[1] / 2 + c[8]]) / c[6]
    rays = np.c_[rays, np.ones(len(rays))] @ R
    C = centre(c)
    z = C[2] + (c[11] - C[1]) / rays[:, 1] * rays[:, 2]
    return list(z), list(np.abs(prob.rail_distance(p)[idx]))


def reach(prob, p, k):
    """How far along the train the points a photo marks reach, in metres."""
    z = [prob.point(p, o[1])[2] for o in prob.points if o[0] == k]
    z += [prob.point(p, n)[2] for o in prob.curves if o[0] == k for n in prob.fits[o[1]]["ends"]]
    z += rail_depths(prob, p, k)[0]
    return float(np.ptp(z))


def front_and_back(prob, p, k):
    """A photo's pixel errors, of what's on the front and of what runs lens.LONG_M or more back along the train."""
    nose = max(prob.point(p, n)[2] for n in prob.names)
    is_back = lambda z: z <= nose - lens.LONG_M
    e = np.linalg.norm(prob.reprojection(p), axis=1)
    front, back = [], []
    for o, d in zip(prob.points, e):
        if o[0] == k:
            (back if is_back(prob.point(p, o[1])[2]) else front).append(float(d))
    for o, d in zip(prob.curves, prob.curve_distance(p) if prob.curves else []):
        if o[0] == k:
            fit = prob.fits[o[1]]
            z = prob.span(p, o[1])[0] if fit.get("along", "x") == "z" else min(prob.point(p, n)[2] for n in fit["ends"])
            (back if is_back(z) else front).append(float(abs(d)))
    for z, d in zip(*rail_depths(prob, p, k)):
        (back if is_back(z) else front).append(float(d))
    return front, back


def focal_sigmas(prob, res):
    """1 sigma of each camera's focal length, as a fraction, from the fit's covariance."""
    J = res.jac
    scale = np.linalg.norm(J, axis=0)
    scale[scale == 0] = 1
    spread = max(float(np.median(np.abs(res.fun[:len(prob.pixels(res.x))]))) / 0.6745, 1.0)
    cov = np.linalg.pinv((J / scale).T @ (J / scale)) / np.outer(scale, scale) * spread ** 2
    return {k: float(np.sqrt(abs(cov[i, i])) / res.x[i]) for k in prob.cams for i in [NCAM * prob.cams.index(k) + 6]}


def centre(c):
    return -cv2.Rodrigues(c[:3])[0].T @ c[3:6]


class Problem:
    def __init__(self, data, drop_photo=None, drop_points=()):
        self.photos = {k: v for k, v in data["photos"].items() if k != drop_photo}
        self.front = data["front"]
        self.data = data
        keep = lambda o: o[0] in self.photos
        self.points = [o for o in data["points"] if keep(o) and o[1] not in drop_points]
        self.names = sorted({o[1] for o in self.points})
        self.fits = data.get("fits", {})
        unknown = {o[1] for o in data.get("curves", [])} - set(self.fits)
        if unknown:
            raise SystemExit(f'curves with no entry under "fits": {", ".join(sorted(unknown))}')
        self.curves = [o for o in data.get("curves", []) if keep(o) and set(self.fits[o[1]]["ends"]) <= set(self.names)]
        self.rails = [o for o in data.get("rails", []) if keep(o)]
        self.cams = list(self.photos)
        self.curve_groups = self.groups(self.curves, lambda o: (o[0], o[1], o[2]))
        self.curve_uv = np.array([o[3:5] for o in self.curves], float)
        self.rail_groups = self.groups(self.rails, lambda o: (o[0], o[1]))
        self.rail_uv = np.array([o[2:4] for o in self.rails], float)
        self.curve_names = sorted({o[1] for o in self.curves})
        self.centre = {o[1] for o in self.points if o[2] == "C"}
        self.ip = NCAM * len(self.cams)
        self.ic = self.ip + 3 * len(self.names)
        self.at, n = {}, self.ic
        for name in self.curve_names:
            size = 2 * (self.fits[name].get("degree", 2) + 1)
            self.at[name] = slice(n, n + size)
            n += size
        self.n = n

    def cam(self, p, k):
        i = NCAM * self.cams.index(k)
        return p[i:i + NCAM]

    def point(self, p, name):
        i = self.ip + 3 * self.names.index(name)
        X = p[i:i + 3].copy()
        if name in self.centre:
            X[0] = 0.0
        return X

    def curve(self, p, name, t):
        """The curve's points where its own axis is at t: the other two coordinates are polynomials in t."""
        a = AXES[self.fits[name].get("along", "x")]
        c = p[self.at[name]].reshape(2, -1)
        u = t - 1.0
        out = np.empty((len(t), 3))
        out[:, a] = t
        for row, j in zip(c, [j for j in range(3) if j != a]):
            out[:, j] = np.polynomial.polynomial.polyval(u, row)
        return out

    def span(self, p, name):
        """The stretch over which a curve can be matched: a little past its two end points."""
        a = AXES[self.fits[name].get("along", "x")]
        ends = [self.point(p, n)[a] for n in self.fits[name]["ends"]]
        return min(ends) - 0.08, max(ends) + 0.08

    def reprojection(self, p):
        """Pixel errors of every picked point, as an (n, 2) array."""
        out = np.empty((len(self.points), 2))
        for k in self.cams:
            idx = [i for i, o in enumerate(self.points) if o[0] == k]
            X = np.array([self.point(p, self.points[i][1]) * MIRROR[self.points[i][2]] for i in idx]).reshape(-1, 3)
            uv = project(self.cam(p, k), X, self.photos[k]["size"])
            out[idx] = uv - np.array([self.points[i][3:5] for i in idx], float).reshape(-1, 2)
        return out

    def groups(self, obs, key):
        out = {}
        for i, o in enumerate(obs):
            out.setdefault(key(o), []).append(i)
        return out

    def curve_distance(self, p):
        """Signed pixel distance of each traced pixel from its projected curve."""
        out = np.empty(len(self.curves))
        for (k, name, side), idx in self.curve_groups.items():
            t = np.linspace(*self.span(p, name), 60)
            uv = project(self.cam(p, k), self.curve(p, name, t) * MIRROR[side], self.photos[k]["size"])
            a, ab = uv[:-1], np.diff(uv, axis=0)
            q = self.curve_uv[idx]
            s = np.clip(((q[:, None] - a) * ab).sum(2) / (ab ** 2).sum(1), 0, 1)
            d = q[:, None] - (a + s[..., None] * ab)
            j = np.argmin((d ** 2).sum(2), axis=1)
            d = d[np.arange(len(idx)), j]
            side_of = d[:, 1] * ab[j, 0] - d[:, 0] * ab[j, 1]
            out[idx] = np.copysign(np.linalg.norm(d, axis=1), side_of)
        return out

    def rail_distance(self, p):
        out = np.empty(len(self.rails))
        for (k, side), idx in self.rail_groups.items():
            c = self.cam(p, k)
            x0, h, yaw, pitch = c[10:14]
            x = x0 + (RAIL_CENTRES / 2) * (1 if side == "R" else -1)
            z = np.array([0.5, 2.5])
            a, b = project(c, np.stack([x + yaw * z, h + pitch * z, z], 1), self.photos[k]["size"])
            d = (b - a) / np.linalg.norm(b - a)
            q = self.rail_uv[idx] - a
            out[idx] = d[0] * q[:, 1] - d[1] * q[:, 0]
        return out

    def priors(self, p):
        r = []
        for j, k in enumerate(self.cams):
            c, ph = self.cam(p, k), self.photos[k]
            w = ph["size"][0]
            if focal(ph):
                r.append((c[6] / np.clip(c[6], *(np.array(held(ph)) / [1 - lens.ALLOWED, 1 + lens.ALLOWED])) - 1) / 0.03)
            # A crop may have been taken anywhere in the frame, which moves the centre
            off = (np.subtract(ph.get("native", ph["size"]), ph["size"]) / 2 + 0.01 * w)
            r += [c[7] / off[0], c[8] / off[1], c[9] / 0.03]
            # The train stands square on its track, give or take its suspension
            r += [c[10] / 0.02, c[11] / (1e-4 if j == 0 else 0.015), c[12] / 0.004, c[13] / 0.004]
        if self.front["zero"] in self.names:
            r.append(self.point(p, self.front["zero"])[2] / 1e-4)
        for name, axis, value, sigma, *_ in self.data.get("priors", []):
            if name in self.names:
                r.append((self.point(p, name)[axis] - value) / sigma)
        for name in self.curve_names:
            if self.fits[name].get("through"):
                a = AXES[self.fits[name].get("along", "x")]
                for end in self.fits[name]["ends"]:
                    X = self.point(p, end)
                    r += list(np.delete(self.curve(p, name, X[a:a + 1])[0] - X, a) / 0.005)
        return np.array(r)

    def pixels(self, p):
        """The residuals of everything marked on the photos."""
        parts = [(self.reprojection(p) / np.array([o[5] for o in self.points], float)[:, None]).ravel(),
                 self.curve_distance(p) / np.array([o[5] for o in self.curves], float)]
        if self.rails:
            parts.append(self.rail_distance(p) / np.array([o[4] for o in self.rails], float))
        return np.concatenate(parts)

    def residuals(self, p):
        return np.r_[self.pixels(p), self.priors(p)]

    def jacobian(self):
        """A finite-difference Jacobian that moves together the parameters no pixel residual shares,
        which is some ten times quicker than moving one at a time."""
        cam = {k: range(NCAM * i, NCAM * (i + 1)) for i, k in enumerate(self.cams)}
        point = lambda n: range(self.ip + 3 * self.names.index(n), self.ip + 3 * self.names.index(n) + 3)
        rows = []
        for o in self.points:
            rows += [[*cam[o[0]], *point(o[1])]] * 2
        for o in self.curves:
            ends = [i for n in self.fits[o[1]]["ends"] for i in point(n)]
            rows.append([*cam[o[0]], *range(self.n)[self.at[o[1]]], *ends])
        rows += [[*cam[o[0]]] for o in self.rails]
        used = np.zeros((len(rows), self.n), bool)
        for i, cols in enumerate(rows):
            used[i, cols] = True
        groups = []
        for j in range(self.n):
            for g in groups:
                if not (g[0] & used[:, j]).any():
                    g[0] |= used[:, j]
                    g[1].append(j)
                    break
            else:
                groups.append([used[:, j].copy(), [j]])

        def jac(p):
            h = 1.5e-8 * np.maximum(1, np.abs(p))
            base, prior = self.pixels(p), self.priors(p)
            J = np.zeros((len(base) + len(prior), self.n))
            for _, cols in groups:
                q = p.copy()
                q[cols] += h[cols]
                d = self.pixels(q) - base
                for j in cols:
                    J[:len(base), j] = np.where(used[:, j], d / h[j], 0)
            for j in range(self.n):
                q = p.copy()
                q[j] += h[j]
                J[len(base):, j] = (self.priors(q) - prior) / h[j]
            return J

        return jac

    def reference(self):
        """The photo to start from, and what it shows: the one named, or else another that can stand in."""
        name, _ = self.front["width"]
        for k in [self.front["reference"], *self.cams]:
            if k not in self.cams:
                continue
            seen = {(o[1], o[2]): np.array(o[3:5], float) for o in self.points if o[0] == k}
            zero = [v for (n, _), v in seen.items() if n == self.front["zero"]]
            if (name, "L") in seen and (name, "R") in seen and zero:
                return seen, zero[0][1]
        raise SystemExit(f'no photo shows both sides of "{name}" and the "zero" point')

    def start(self):
        """A flat front read off the most head-on photo, and each camera posed on it."""
        seen, foot = self.reference()
        name, width = self.front["width"]
        mid = np.mean([seen[(name, "L")], seen[(name, "R")]], axis=0)
        px = (seen[(name, "R")][0] - seen[(name, "L")][0]) / width
        side = self.front.get("side_points", {})
        rough = set(side)
        p = np.zeros(self.n)
        for name in self.names:
            i = self.ip + 3 * self.names.index(name)
            if name in side:
                p[i:i + 3] = side[name]
                continue
            q = seen.get((name, "R"), seen.get((name, "C")))
            if q is None and (name, "L") in seen:
                q = seen[(name, "L")] * [-1, 1] + [2 * mid[0], 0]
            if q is None:
                rough.add(name)
                p[i:i + 3] = [0 if name in self.centre else 0.5, 2.0, -0.3]
                continue
            x = 0 if name in self.centre else (q[0] - mid[0]) / px
            p[i:i + 3] = [x, (foot - q[1]) / px + 1.0, -0.25 * max(x * x - 0.15, 0)]
        for name in self.curve_names:
            a = AXES[self.fits[name].get("along", "x")]
            first, last = (self.point(p, n) for n in self.fits[name]["ends"])
            c = p[self.at[name]].reshape(2, -1)
            for row, j in zip(c, [j for j in range(3) if j != a]):
                slope = (last[j] - first[j]) / ((last[a] - first[a]) or 1)
                row[:2] = first[j] + slope * (1.0 - first[a]), slope
        for k in self.cams:
            ph = self.photos[k]
            w, h = ph["size"]
            mine = [o for o in self.points if o[0] == k]
            obs = [o for o in mine if o[1] not in rough]
            if len(obs) < 4:
                obs = mine
            if len(obs) < 4:
                raise SystemExit(f"{k}: fewer than 4 points marked")
            X = np.array([self.point(p, o[1]) * MIRROR[o[2]] for o in obs])
            uv = np.array([o[3:5] for o in obs], float)
            guesses = [focal(ph)] if focal(ph) else np.geomspace(w, 6 * w, 20 if "from" not in ph else 6)
            if "from" in ph:
                self.cam(p, k)[:] = self.look_at(X, uv, (w, h), guesses, np.radians(ph["from"]), width)
                continue
            best = None
            for f in guesses:
                K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
                ok, rv, tv = cv2.solvePnP(X, uv, K, None, flags=cv2.SOLVEPNP_SQPNP)
                c = np.r_[rv.ravel(), tv.ravel(), f, 0, 0, 0, 0, 0, 0, 0]
                e = np.median(np.linalg.norm(project(c, X, (w, h)) - uv, axis=1))
                if best is None or e < best[0]:
                    best = (e, c)
            self.cam(p, k)[:] = best[1]
        return p

    def look_at(self, X, uv, size, guesses, azimuth, width):
        """A pose started from the side the camera stood: a long lens sees so little depth that the fit can mirror it."""
        best = None
        for f in guesses:
            spread = np.ptp(uv[:, 0]) / max(np.ptp(X[:, 0]), width)
            C = f / spread * np.array([np.sin(azimuth), 0, np.cos(azimuth)]) + [0, 2.5, 0]
            fw = np.array([0, 2.0, 0]) - C
            fw /= np.linalg.norm(fw)
            rt = np.cross(fw, [0, 1, 0])
            rt /= np.linalg.norm(rt)
            R = np.stack([rt, np.cross(fw, rt), fw])
            c = np.r_[cv2.Rodrigues(R)[0].ravel(), -R @ C, f, np.zeros(NCAM - 7)]

            def miss(q):
                d = np.r_[q, c[7:]]
                return np.r_[((project(d, X, size) - uv) / (0.01 * size[0])).ravel(), (q[6] / f - 1) / 0.05]

            fit = least_squares(miss, c[:7], loss="soft_l1", x_scale=[.05, .05, .05, .2, .2, 1, 100], max_nfev=100)
            if best is None or fit.cost < best[0]:
                best = (fit.cost, np.r_[fit.x, c[7:]])
        return best[1]

    def solve(self):
        scale = np.ones(self.n)
        for k in self.cams:
            self.cam(scale, k)[:] = [.05, .05, .05, .2, .2, 1, 100, 20, 20, .01, .01, .01, .002, .002]
        # A bound, not a prior: many pixel residuals outvote a prior
        low, high = np.full(self.n, -np.inf), np.full(self.n, np.inf)
        for k in self.cams:
            self.cam(low, k)[6], self.cam(high, k)[6] = held(self.photos[k])
        return least_squares(self.residuals, np.clip(self.start(), low, high), jac=self.jacobian(), loss="soft_l1",
                             f_scale=1.5, x_scale=scale, bounds=(low, high), max_nfev=200)

    def views(self, p, name):
        """How many photos show a point, how many views of it those give with mirrored ones, and the widest angle between two."""
        seen = [o for o in self.points if o[1] == name]
        X = self.point(p, name)
        d = np.array([centre(self.cam(p, o[0])) * MIRROR[o[2]] - X for o in seen])
        d /= np.linalg.norm(d, axis=1)[:, None]
        angle = float(np.degrees(np.arccos(np.clip(d @ d.T, -1, 1))).max())
        return len({o[0] for o in seen}), len({(o[0], o[2]) for o in seen}), angle


def quantities(prob, p, between):
    """Every number the solve gives: {label: metres}, leaving out what only one view shows."""
    fixed = {n for n in prob.names if prob.views(p, n)[1] > 1}
    out = {}
    for name in sorted(fixed):
        for axis, v in zip("xyz", prob.point(p, name)):
            out[name, axis] = v
    for pair in between:
        ends = [(n.rsplit(".", 1) + ["R"])[:2] for n in pair]
        if all(n in fixed for n, _ in ends):
            a, b = (prob.point(p, n) * MIRROR[s] for n, s in ends)
            label = " to ".join(pair)
            out.update({(label, axis): v for axis, v in zip("xyz", b - a)})
            out[label, "length"] = np.linalg.norm(b - a)
    for name in prob.curve_names:
        a = AXES[prob.fits[name].get("along", "x")]
        lo, hi = prob.span(p, name)
        t = np.linspace(lo + 0.11, hi - 0.11, 3)
        for k, X in enumerate(prob.curve(p, name, t)):
            for j, axis in enumerate("xyz"):
                if j != a:
                    out[f"{name} at {'xyz'[a]} {['low', 'mid', 'high'][k]}", axis] = X[j]
    return out


def scaled(prob):
    return bool(prob.rails) or any(name in prob.names for name, *_ in prob.data.get("priors", []))


def placed(prob, p):
    """A run's points that more than one view places, and which fits it could make."""
    return {"points": {n: prob.point(p, n).tolist() for n in prob.names if prob.views(p, n)[1] > 1},
            "angles": {n: float(prob.views(p, n)[2]) for n in prob.names},
            "fits": {n: p[prob.at[n]].tolist() for n in prob.curve_names}}


def fingerprint(data, args):
    told = [data.get(k) for k in ("front", "photos", "points", "rails", "priors", "fits", "curves")]
    return hashlib.sha256(json.dumps([told, args.drop_point], sort_keys=True).encode()).hexdigest()


def solve(data, args):
    prob = Problem(data, drop_points=args.drop_point)
    if not scaled(prob):
        print('WARNING: nothing sets the scale: trace the "rails", or give a published size under "priors"')
    res = prob.solve()
    p = res.x
    e = np.linalg.norm(prob.reprojection(p), axis=1)
    print(f"{len(prob.cams)} photos, {len(prob.names)} points, {len(e)} point picks, "
          f"{len(prob.curves)} curve picks, {len(prob.rails)} rail picks")
    print("point picks: median %.1f px, rms %.1f px" % (np.median(e), np.sqrt((e ** 2).mean())))
    print("camera      height  distance      f px  lens data  rms px  clipped  worst pick")
    for k in prob.cams:
        ph, c = prob.photos[k], prob.cam(p, k)
        m = np.array([o[0] == k for o in prob.points])
        C = centre(c)
        worst = max((i for i in range(len(e)) if m[i]), key=lambda i: e[i])
        path, clip = photo_path(args.code, ph), "-"
        if os.path.exists(path):
            uv = np.array([o[3:5] for o in prob.points if o[0] == k], float)
            image = Image.open(path).crop((*uv.min(0).astype(int), *uv.max(0).astype(int)))
            clip = f"{even.clipped(image):.0%}"
            if not focal(ph) and Image.open(path).getexif().get_ifd(0x8769).get(0xA405):
                print(f'  {k}: its EXIF gives a focal length: add "f35": {Image.open(path).getexif().get_ifd(0x8769)[0xA405]}'
                      " (a digital zoom in the EXIF is applied on top of it)")
        exif = f"{focal(ph):.0f}" if focal(ph) else "NONE"
        print(f"  {k:8s} {C[1]:7.2f} {np.linalg.norm(C - [0, 1.8, 0]):9.1f}  {c[6]:8.0f}  {exif:>9s}  {np.sqrt((e[m] ** 2).mean()):6.1f}  {clip:>7s}"
              f"  {prob.points[worst][1]}.{prob.points[worst][2]} {e[worst]:.0f}")
    rms = lambda d: f"{np.sqrt(np.mean(np.square(d))):.1f} px over {len(d)}" if d else "nothing marked"
    print(f"error by camera, on the front and {lens.LONG_M:.0f} m or more back along the train")
    unaimed = []
    for k in prob.cams:
        front, back = front_and_back(prob, p, k)
        print(f"  {k:8s} front {rms(front):18s} along the train {rms(back)}")
        if not back:
            unaimed.append(k)
    if unaimed:
        print(f"WARNING: {', '.join(unaimed)}: nothing marked well back along the train, so nothing holds the aim "
              "along it, whatever the lens: mark points, or trace lines or rails, further back")
    sigmas, short = focal_sigmas(prob, res), []
    for k in prob.cams:
        ph = prob.photos[k]
        least, most = ph.get("lens", [focal(ph), focal(ph)])
        if least and most and most < least * (1 + 2 * lens.ALLOWED):
            continue
        far = reach(prob, p, k)
        print(f"WARNING: {k}: {'NO LENS DATA' if not least else 'its lens data only bounds the focal length'}; "
              f"solved focal length known to {sigmas[k]:.0%} (1 sigma), from marks reaching {far:.1f} m along the train")
        if not least and far < lens.LONG_M:
            short.append(k)
    full = quantities(prob, p, args.between)
    runs, kept = {}, [placed(prob, p)]
    for k in [] if args.once else prob.cams:
        rest = Problem(data, drop_photo=k, drop_points=args.drop_point)
        if not scaled(rest) or rest.front["zero"] not in rest.names:
            print(f'without {k} nothing sets the scale or the "zero" point, so that run is skipped')
            continue
        print(f"solving without {k}", file=sys.stderr, flush=True)
        x = rest.solve().x
        runs[k] = quantities(rest, x, args.between)
        kept.append(placed(rest, x))
    os.makedirs(os.path.join(ROOT, "out", "photo"), exist_ok=True)
    cameras = {k: prob.cam(p, k).tolist() for k in prob.cams}
    json.dump({"of": fingerprint(data, args), "cameras": cameras, "runs": kept}, open(solution_path(args.code), "w"))

    def spread(key):
        got = {k: (run[key] - full[key]) * 100 for k, run in runs.items() if key in run}
        if not got:
            return ""
        lo, hi = min([0, *got.values()]), max([0, *got.values()])
        most = max(got, key=lambda k: abs(got[k]))
        return f"  {lo:+6.1f} to {hi:+5.1f} cm   most without {most}"

    print('\nin metres' + ("" if args.once else ", then how far it moves as each photo is left out"))
    last = None
    for (label, axis), v in full.items():
        note = ""
        if label != last and label in prob.names:
            n, _, angle = prob.views(p, label)
            weak = "  WEAK" if n < 3 or angle < 15 else ""
            note = f"   in {n} photos, widest angle {angle:.0f} deg{weak}"
        last = label
        print(f"  {label:24s} {axis:6s} {v:7.3f}{spread((label, axis))}{note}")
    lost = [n for n in prob.names if prob.views(p, n)[1] < 2]
    if lost:
        print("seen from one view only, so not placed:", ", ".join(lost))
    if short:
        print(f"FAIL: {', '.join(short)}: no lens data, and nothing marked {lens.LONG_M:.0f} m or more apart along the train, "
              "so the focal length is a guess: trace long lines or rails, mark points further back, or use a photo with its lens data")
    return not short


def check_model(data, args):
    saved = json.load(open(solution_path(args.code))) if os.path.exists(solution_path(args.code)) else {}
    if saved.get("of") != fingerprint(data, args) or len(saved["runs"]) < 2:
        solve(data, args)
        saved = json.load(open(solution_path(args.code)))
    priors = data.get("priors", [])
    print(f"\nCameras solved from {len(data['points'])} marks, {len(data.get('rails', []))} rail picks and {len(priors)} "
          "published sizes; nothing is read from the model.")
    for name, axis, value, _, *source in priors:
        print(f"  size: {name} {'xyz'[axis]} = {value} from {source[0] if source else 'NO SOURCE GIVEN: never from our model'}")
    if not priors:
        print("  no real size given: scale rests on the rail picks and can be 10% out, so nothing is judged; "
              "put a published width or length in priors")
    model = check.Model(args.train, os.path.join(ROOT, "out", "photo", args.train))
    check.report(data, model, saved["runs"], nose_offset(data, model, saved["runs"][0]), args.tolerance)


def nose_offset(data, model, run):
    """How far back from our model's nose tip the "zero" point is: from the model where the mark names a place."""
    zero = data["front"]["zero"]
    spec = data.get("model", {}).get(zero)
    if spec:
        x, y, z = run["points"][zero]
        sides = {o[2] for o in data["points"] if o[1] == zero}
        side = "C" if "C" in sides else "L" if sides == {"L"} else "R"
        got = model.place(spec, np.array([-x if side == "L" else x, y, z]), side)
        if got is not None:
            return got[2] + z
    if "zero_x" not in data["front"]:
        raise SystemExit(f'name the place of "{zero}" under "model", or give front "zero_x", how far back from the nose tip it is')
    return data["front"]["zero_x"]


def solution_path(code):
    return os.path.join(ROOT, "out", "photo", f"{code}.json")


def photo_path(code, ph):
    """A photo is either kept with the class, or an original that stays out of the repository."""
    kept = os.path.join(ROOT, "classes", code, "refs", ph["file"])
    return kept if os.path.exists(kept) else os.path.join(ROOT, "out", "photos", code, ph["file"])


def overlay(data, args):
    """Renders the model from each photo's solved camera, and draws its edges and the marks over the photo."""
    if not os.path.exists(solution_path(args.code)):
        raise SystemExit(f"run solve {args.code} first")
    saved = json.load(open(solution_path(args.code)))
    solved = saved["cameras"]
    zero_x = nose_offset(data, check.Model(args.train, os.path.join(ROOT, "out", "photo", args.train)), saved["runs"][0])
    # Our model's axes (x back from the tip, y across, z up) from the solve's (x across, y up, z forward)
    turn = np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]])
    views, shots = {}, {}
    for k in args.photos:
        ph, c = data["photos"][k], np.array(solved[k])
        low, high = held(ph)
        if not low * (1 - lens.LIMIT) <= c[6] <= high * (1 + lens.LIMIT):
            print(f"WARNING: {k}: its solved focal length is over {lens.LIMIT:.0%} off its lens data: run solve again")
        w, h = ph["size"]
        K = np.array([[c[6], 0, w / 2 + c[7]], [0, c[6], h / 2 + c[8]], [0, 0, 1]])
        R = cv2.Rodrigues(c[:3])[0] @ turn.T
        t = c[3:6] - R @ [zero_x, 0, 0]
        matrix, lens_mm, shift = blender_camera(K, cv2.Rodrigues(R)[0], t, w, h)
        rw = min(2400, w)
        size = [rw, round(h * rw / w)]
        views[f"photo-{k}"] = {"matrix": matrix, "lens": lens_mm, "shift": shift, "size": size, "flat": True}
        shots[k] = (ph, K, c[9], size, c)
    out = os.path.join(ROOT, "out", "photo")
    cameras = os.path.join(out, f"{args.code}-cameras.json")
    json.dump(views, open(cameras, "w"))
    subprocess.run(["bun", os.path.join(ROOT, "scripts", "render-all.ts"), "--only", args.train, "--views", ",".join(views),
                    "--cameras", cameras, "--out", os.path.join(out, "renders"), "--force"], check=True)
    for k, (ph, K, k1, size, c) in shots.items():
        image = Image.open(photo_path(args.code, ph)).convert("RGB")
        if list(image.size) != ph["size"]:
            raise SystemExit(f"{k}: the file is {image.size}, the marks were made on {ph['size']}")
        flat = Image.open(os.path.join(out, "renders", f"{args.train}-photo-{k}.png")).convert("RGBA")
        edge, alpha = edges(np.asarray(flat.resize(size, Image.NEAREST)).astype(np.int32))
        # A render has no lens distortion, so it's taken out of the photo and its marks
        dist = np.array([k1, 0, 0, 0, 0])
        image = Image.fromarray(cv2.undistort(np.asarray(image), K, dist)).resize(size, Image.LANCZOS)
        clip = even.clipped(image, alpha)
        if not args.raw:
            image = even.evened(image)
        drawn = np.asarray(image).copy()
        drawn[edge] = (0, 255, 255)
        image = Image.fromarray(drawn)
        d = ImageDraw.Draw(image)
        scale = size[0] / ph["size"][0]
        picks = [o for o in data["points"] if o[0] == k]
        uv = cv2.undistortPoints(np.array([o[3:5] for o in picks], float).reshape(-1, 1, 2), K, dist, P=K).reshape(-1, 2) * scale
        for u, v in uv:
            d.ellipse([u - 4, v - 4, u + 4, v + 4], outline=(255, 255, 0), width=2)
        ys, xs = np.nonzero(alpha)
        lo = np.minimum(uv.min(0), [xs.min(), ys.min()] if len(xs) else uv.min(0))
        hi = np.maximum(uv.max(0), [xs.max(), ys.max()] if len(xs) else uv.max(0))
        lo, hi = np.maximum(lo - 40, 0), np.minimum(hi + 40, size)
        image = image.crop((*lo.astype(int), *hi.astype(int)))
        note = "lines added" + ("" if args.raw else ", brightness evened")
        credit = f"{ph['author']}, {ph['licence']}, Wikimedia Commons (cropped, {note})"
        font = ImageFont.load_default(max(14, image.width // 70))
        sheet = Image.new("RGB", (image.width, image.height + 2 * font.size), "black")
        sheet.paste(image, (0, 0))
        ImageDraw.Draw(sheet).text((8, image.height + font.size // 2), credit, fill="white", font=font)
        path = os.path.join(out, f"{args.code}-{k}.png")
        sheet.save(path)
        print(f"{k}: {clip:.0%} of the train clipped to black or white -> {path}")


def zoomed(data, code):
    """Takes a phone's digital zoom from its file, unless the entry says "zoom" itself."""
    for k, ph in data["photos"].items():
        path = photo_path(code, ph)
        if "lens" in ph or "zoom" in ph or not ph.get("f35") or not os.path.exists(path):
            continue
        zoom = float(Image.open(path).getexif().get_ifd(0x8769).get(0xA404) or 0)
        if zoom > 1:
            ph["zoom"] = zoom
            print(f'{k}: EXIF says {zoom:g}x digital zoom, so the lens length counts {zoom:g} times; '
                  'put "zoom": 1 in its entry if f35 already includes it', file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["solve", "overlay", "check"])
    ap.add_argument("code", help="the class, or a path to a points file")
    ap.add_argument("photos", nargs="*", help="overlay: which photos")
    ap.add_argument("--train", help="overlay, check: the train, as 1996-LT")
    ap.add_argument("--raw", action="store_true", help="overlay: leave the photo's brightness alone")
    ap.add_argument("--between", nargs=2, action="append", default=[], metavar="POINT", help="solve: also give the size from one point to another")
    ap.add_argument("--drop-point", action="append", default=[], help="solve: without this point")
    ap.add_argument("--once", action="store_true", help="solve: without leaving photos out, while checking marks")
    ap.add_argument("--tolerance", type=float, default=2.0, help="check: cm a point may be off")
    args = ap.parse_args()
    path = args.code
    if os.path.isfile(path):
        args.code = os.path.splitext(os.path.basename(path))[0]
        if args.code == "points":
            args.code = os.path.basename(os.path.dirname(os.path.abspath(path)))
    else:
        path = os.path.join(ROOT, "classes", args.code, "points.json")
    data = json.load(open(path))
    read_lenses(data, args.code)
    zoomed(data, args.code)
    if args.command == "solve":
        if not solve(data, args):
            sys.exit(1)
    elif args.command == "check":
        if not args.train:
            ap.error("check needs --train")
        check_model(data, args)
    elif not (args.train and args.photos):
        ap.error("overlay needs photos and --train")
    else:
        overlay(data, args)


if __name__ == "__main__":
    main()
