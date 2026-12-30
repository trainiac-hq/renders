"""Splits dots traced in order along an outline into straight lines and single
curves, and draws the clean outline made of only those.

    python3 scripts/accuracy/pieces.py dots.json [--closed] [--noise 1.5] [--out pieces.json] [--svg outline.svg]

dots.json is [[x, y], ...] in order along the outline, in pixels or metres,
or {"points": [...], "closed": true}. --noise is how far off a traced dot
typically is, in the same units; left out, it's estimated from the dots, and
never taken as less than a 500th of the outline's size.

Each piece is a straight line, a circular arc or a curve (a quadratic, which
can't change the direction it bends). Joins are sharp, smooth, or a rounded
corner with its radius. Dots more than 3.5 times the noise from their piece
are strays and count for nothing. Hand traces wander together over several
dots, so give --noise when the estimate splits more than the shape does.
Needs NumPy and SciPy.
"""

import argparse
import json

import numpy as np
from scipy.optimize import least_squares

KINDS = ("line", "arc", "curve")
FEWEST = {"line": 3, "arc": 4, "curve": 6}
# What a piece costs on top of 4 ln(dots), in squared noises: a line wins unless a bend is clearly better.
EXTRA = {"line": 0.0, "arc": 7.0, "curve": 14.0}
STRAY = 3.5
# An arc or curve standing less than this many noises off its chord is a straight line.
BOWED = 2.5
BASE = 4.0
SMOOTH = np.radians(15)
# What a sharp join costs when weighed against rounding it off, in squared noises.
SHARP = 8.0
CORNER_TURN = np.radians(20)
# A curve's sharpest bend over its gentlest: more than this is two pieces, not one sweep.
CURVE_RANGE = 4.0


def estimate_noise(points, closed=False):
    p = np.asarray(points, float)
    n, w = len(p), min(7, len(p))
    extent = np.ptp(p, axis=0).max()
    if w < 5:
        return extent * 1e-3
    starts = np.arange(n if closed else n - w + 1)
    q = p[(starts[:, None] + np.arange(w)) % n]
    u, v = _frame(q, np.ones(q.shape[:2]))[:2]
    a = np.stack([u * u, u, np.ones_like(u)], -1)
    fit = a @ (np.linalg.pinv(a) @ v[..., None])
    rms = np.sqrt(((v[..., None] - fit) ** 2).sum((1, 2)) / (w - 3))
    # the median of a chi with w - 3 degrees of freedom sits below the noise
    return max(float(np.median(rms)) / np.sqrt(1 - 2 / (9 * (w - 3))) ** 3, extent * 1e-4)


def _frame(q, weight):
    """Each run of dots along (u) and across (v) its own best line, with that line's middle and direction."""
    w = weight[..., None]
    mid = (q * w).sum(1) / w.sum(1)
    d = q - mid[:, None]
    _, vec = np.linalg.eigh(np.einsum("bi,bij,bik->bjk", weight, d, d))
    t = vec[:, :, 1]
    t = t * np.where(((q[:, -1] - q[:, 0]) * t).sum(1) < 0, -1, 1)[:, None]
    normal = np.stack([-t[:, 1], t[:, 0]], 1)
    return (d * t[:, None]).sum(2), (d * normal[:, None]).sum(2), mid, t


def _fit_line(q, weight):
    return np.abs(_frame(q, weight)[1]), np.ones(len(q), bool)


def _fit_arc(q, weight):
    # Taubin's circle, kept as A(x2+y2)+Bx+Cy+D so a nearly straight run stays well behaved
    w = weight[..., None]
    mid = (q * w).sum(1) / w.sum(1)
    d = q - mid[:, None]
    scale = np.sqrt((weight * (d**2).sum(2)).sum(1) / weight.sum(1)) + 1e-12
    d = d / scale[:, None, None]
    z = (d**2).sum(2)
    zm = (weight * z).sum(1) / weight.sum(1)
    m = np.stack([(z - zm[:, None]) / (2 * np.sqrt(zm))[:, None], d[..., 0], d[..., 1]], -1)
    _, vec = np.linalg.eigh(np.einsum("bi,bij,bik->bjk", weight, m, m))
    a0, b, c = vec[:, :, 0].T
    a = a0 / (2 * np.sqrt(zm))
    e = -zm * a
    norm = np.sqrt(np.maximum(b * b + c * c - 4 * a * e, 1e-12))
    a, b, c, e = a / norm, b / norm, c / norm, e / norm
    value = a[:, None] * z + b[:, None] * d[..., 0] + c[:, None] * d[..., 1] + e[:, None]
    off = 2 * value / (1 + np.sqrt(np.maximum(1 + 4 * a[:, None] * value, 0)))
    return np.abs(off) * scale[:, None], np.ones(len(q), bool)


def _fit_curve(q, weight):
    u, v, _, _ = _frame(q, weight)
    scale = np.abs(u).max(1)[:, None] + 1e-12
    s = u / scale
    a = np.stack([s * s, s, np.ones_like(s)], -1)
    lhs = np.einsum("bi,bij,bik->bjk", weight, a, a) + 1e-9 * np.eye(3)
    k = np.linalg.solve(lhs, np.einsum("bi,bij,bi->bj", weight, a, v)[..., None])[..., 0]
    slope = (2 * k[:, 0:1] * s + k[:, 1:2]) / scale
    off = np.abs(v - (a * k[:, None]).sum(2)) / np.sqrt(1 + slope**2)
    steep = 1 + slope**2
    ends = np.stack([slope.min(1), slope.max(1)], 1)
    flattest = np.where(ends[:, 0] * ends[:, 1] <= 0, 1, steep.min(1))
    return off, (steep.max(1) / flattest) ** 1.5 <= CURVE_RANGE


FITS = {"line": _fit_line, "arc": _fit_arc, "curve": _fit_curve}


def _segment_costs(p, noise, closed):
    """cost[start, length] of the best single piece over those dots, and which kind it is."""
    n = len(p)
    cost = np.full((n, n + 1), np.inf)
    kind = np.zeros((n, n + 1), int)
    base = BASE * np.log(n)
    for length in range(min(FEWEST.values()), n + 1):
        starts = np.arange(n if closed else n - length + 1)
        index = (starts[:, None] + np.arange(length)) % n
        q = p[index]
        u, v = _frame(q, np.ones(index.shape))[:2]
        half = np.ptp(u, axis=1) / 2 + 1e-12
        a = np.stack([(u / half[:, None]) ** 2, u / half[:, None], np.ones_like(u)], -1)
        bowed = np.abs((np.linalg.pinv(a) @ v[..., None])[:, 0, 0]) >= BOWED * noise
        for k, name in enumerate(KINDS):
            if length < FEWEST[name]:
                continue
            weight = np.ones(index.shape)
            for _ in range(3):
                off, allowed = FITS[name](q, weight)
                new = np.where(off <= STRAY * noise, 1.0, 1e-6)
                if (new == weight).all():
                    break
                weight = new
            out = off > STRAY * noise
            loss = np.minimum((off / noise) ** 2, STRAY**2).sum(1)
            # three strays running are not strays but a part the piece doesn't fit
            run = (out[:, 2:] & out[:, 1:-1] & out[:, :-2]).any(1)
            ok = allowed & ~run & ((~out).sum(1) >= FEWEST[name]) & (bowed | (name == "line"))
            total = np.where(ok, loss + base + EXTRA[name], np.inf)
            better = total < cost[starts, length]
            cost[starts[better], length] = total[better]
            kind[starts[better], length] = k
    return cost, kind


def segment(points, noise, closed=False):
    """[(kind, indices of its dots)] in order: the split with the least misfit plus cost per piece."""
    p = np.asarray(points, float)
    n = len(p)
    cost, kind = _segment_costs(p, noise, closed)
    # a closed outline's split may begin at any dot, so try them all
    starts = np.arange(n if closed else 1)
    best = np.full((len(starts), n + 1), np.inf)
    best[:, 0] = 0
    back = np.zeros((len(starts), n + 1), int)
    for end in range(1, n + 1):
        js = np.arange(end)
        total = best[:, :end] + cost[(starts[:, None] + js) % n, end - js]
        back[:, end] = total.argmin(1)
        best[:, end] = total[np.arange(len(starts)), back[:, end]]
    s = int(best[:, n].argmin())
    if not np.isfinite(best[s, n]):
        raise ValueError("no split fits: too few dots, or the noise is set far too small")
    pieces, end = [], n
    while end:
        begin = back[s, end]
        first = (s + begin) % n
        pieces.append((KINDS[kind[first, end - begin]], (first + np.arange(end - begin)) % n))
        end = begin
    return pieces[::-1]


def _left(v):
    return np.array([-v[1], v[0]])


def _unit(v):
    return v / (np.linalg.norm(v) + 1e-12)


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


class _Shape:
    """A piece from a to b. An arc's extra is how far its middle stands left of the chord, a curve's its control point."""

    def __init__(self, kind, a, b, extra):
        self.kind, self.a, self.b, self.extra = kind, a, b, extra

    def circle(self):
        chord = self.b - self.a
        half = np.linalg.norm(chord) / 2
        h = self.extra[0]
        h = np.copysign(max(abs(h), half * 1e-5), h)
        up = _left(_unit(chord))
        centre = (self.a + self.b) / 2 + up * (h * h - half * half) / (2 * h)
        return centre, (h * h + half * half) / (2 * abs(h)), h

    def tangent(self, end):
        """The way it's heading at its start (0) or end (1)."""
        if self.kind == "line":
            return _unit(self.b - self.a)
        if self.kind == "curve":
            return _unit(self.extra - self.a if end == 0 else self.b - self.extra)
        centre, _, h = self.circle()
        return _left(_unit((self.a, self.b)[end] - centre)) * (-1 if h > 0 else 1)

    def sample(self, count=200):
        t = np.linspace(0, 1, count)[:, None]
        if self.kind == "line":
            return self.a + (self.b - self.a) * t
        if self.kind == "curve":
            return (1 - t) ** 2 * self.a + 2 * t * (1 - t) * self.extra + t * t * self.b
        centre, radius, h = self.circle()
        from_, to = (np.arctan2(*(e - centre)[::-1]) for e in (self.a, self.b))
        sweep = (to - from_) % (2 * np.pi)
        if h > 0:
            sweep -= 2 * np.pi
        angle = from_ + sweep * t[:, 0]
        return centre + radius * np.stack([np.cos(angle), np.sin(angle)], 1)

    def offsets(self, q):
        if self.kind == "line":
            return (q - self.a) @ _left(_unit(self.b - self.a))
        if self.kind == "arc":
            centre, radius, _ = self.circle()
            return np.linalg.norm(q - centre, axis=1) - radius
        s = self.sample()
        # carried on past its ends, so a dot by a join isn't measured to the end point
        span = np.linalg.norm(self.b - self.a)
        s = np.vstack([s[0] - self.tangent(0) * span, s, s[-1] + self.tangent(1) * span])
        e = np.diff(s, axis=0)
        r = q[:, None] - s[:-1]
        t = np.clip((r * e).sum(2) / ((e * e).sum(1) + 1e-30), 0, 1)
        gap = r - t[..., None] * e
        near = (gap**2).sum(2).argmin(1)
        row = np.arange(len(q))
        side = np.sign(e[near, 0] * gap[row, near, 1] - e[near, 1] * gap[row, near, 0])
        return np.linalg.norm(gap[row, near], axis=1) * np.where(side == 0, 1, side)


def _start_shape(kind, q):
    u, v, mid, t = (x[0] for x in _frame(q[None], np.ones((1, len(q)))))
    normal = _left(t)
    if kind == "line":
        return mid + t * u[0], mid + t * u[-1], np.zeros(0)
    k = np.polyfit(u, v, 2)
    ya, yb = np.polyval(k, [u[0], u[-1]])
    a, b = mid + t * u[0] + normal * ya, mid + t * u[-1] + normal * yb
    half = (u[-1] - u[0]) / 2
    if kind == "arc":
        return a, b, np.array([-k[0] * half**2])
    lean = 2 * k[0] * u[0] + k[1]
    return a, b, mid + t * (u[0] + half) + normal * (ya + lean * half)


def _own_loss(p, kind, index, noise):
    q = p[index][None]
    weight = np.ones(q.shape[:2])
    for _ in range(3):
        off = FITS[kind](q, weight)[0]
        weight = np.where(off <= STRAY * noise, 1.0, 1e-6)
    return float(np.minimum((off / noise) ** 2, STRAY**2).sum())


def _side(dots, kind):
    """A side as [heading, how far left of its dots' middle, curvature], and that middle."""
    u, v, mid, t = (x[0] for x in _frame(dots[None], np.ones((1, len(dots)))))
    heading = np.arctan2(t[1], t[0])
    if kind == "line":
        return [heading, 0.0, 0.0], mid
    a, b, c = np.polyfit(u, v, 2)
    return [heading + np.arctan(b), c * np.cos(np.arctan(b)), 2 * a / (1 + b * b) ** 1.5], mid


def _from_side(q, side, mid):
    """How far left of the side each point is, and which way left is there."""
    heading, offset, bend = side
    t = np.array([np.cos(heading), np.sin(heading)])
    normal = _left(t)
    d = q - mid - offset * normal
    value = d @ normal - bend / 2 * (d * d).sum(-1)
    root = np.sqrt(np.maximum(1 - 2 * bend * value, 1e-12))
    grad = normal - bend * d
    return 2 * value / (1 + root), grad / (np.linalg.norm(grad, axis=-1)[..., None] + 1e-12)


def _fillet(q, a, b, noise):
    """Two sides joined by a circle touching both, fitted to the dots: (loss, which of the three each dot is on).
    a and b are (dots, kind) and say where the two sides start out."""
    (start_a, mid_a), (start_b, mid_b) = _side(*a), _side(*b)

    def heading(side, mid, at):
        _, g = _from_side(at, side, mid)
        return np.array([g[1], -g[0]])

    da, db = heading(start_a, mid_a, a[0][-1]), heading(start_b, mid_b, b[0][0])
    turn = np.arctan2(_cross(da, db), da @ db)
    if not CORNER_TURN < abs(turn) < np.radians(160):
        return None
    way = np.sign(turn)
    limit = np.log(np.ptp(q, axis=0).max() * 100)
    curved = [a[1] != "line", b[1] != "line"]
    free = [True, True, curved[0], True, True, curved[1], True]
    scale = 1 / np.ptp(q, axis=0).max()

    def touch(x):
        radius = np.exp(min(x[6], limit))
        sides = (x[:3], mid_a), (x[3:6], mid_b)
        # where the two sides would cross, pulled in by the radius, then stepped onto both
        centre = (a[0][-1] + b[0][0]) / 2 + way * radius * _left(_unit(da + db))
        for _ in range(8):
            (fa, ga), (fb, gb) = (_from_side(centre, *s) for s in sides)
            jacobian = np.array([ga, gb])
            if abs(np.linalg.det(jacobian)) < 1e-6:
                break
            centre = centre - np.linalg.solve(jacobian, np.array([fa, fb]) - way * radius)
        ends = []
        for side, mid in sides:
            _, g = _from_side(centre, side, mid)
            ends.append((centre - way * radius * g, np.array([g[1], -g[0]])))
        return sides, radius, centre, ends

    def offsets(x):
        sides, radius, centre, ((ta, ha), (tb, hb)) = touch(x)
        before, after = (q - ta) @ ha <= 0, (q - tb) @ hb >= 0
        round_ = np.abs(np.linalg.norm(q - centre, axis=1) - radius)
        away = np.stack([np.where(before, np.abs(_from_side(q, *sides[0])[0]), np.inf),
                         np.where(~before & ~after, round_, np.inf),
                         np.where(after, np.abs(_from_side(q, *sides[1])[0]), np.inf)])
        lost = np.isinf(away.min(0))
        away[1, lost] = round_[lost]
        return away

    x = np.array([*start_a, *start_b, 0.0])
    spread = np.ptp(q, axis=0).max()
    units = np.array([1, spread, scale, 1, spread, scale, 1])

    def whole(part):
        full = x.copy()
        full[free] = part
        return full

    def misfit(radius):
        x[6] = np.log(radius)
        return np.minimum((offsets(x).min(0) / noise) ** 2, STRAY**2).sum()

    best = None
    # the fit only finds a radius it starts near
    for radius in sorted(spread * np.geomspace(0.01, 0.4, 16), key=misfit)[:2]:
        x[6] = np.log(radius)
        got = least_squares(lambda part: offsets(whole(part)).min(0) / noise, x[free], loss="cauchy",
                            f_scale=STRAY / 2, x_scale=units[free], max_nfev=60)
        full = whole(got.x)
        away = offsets(full)
        _, round_radius, centre, ends = touch(full)
        # a rounding is tighter than what it joins, and touches both
        tight = all(round_radius * abs(full[i]) < 0.7 for i in (2, 5))
        touching = all(abs(_from_side(t, full[i:i + 3], m)[0]) < noise for (t, _), i, m in zip(ends, (0, 3), (mid_a, mid_b)))
        loss = float(np.minimum((away.min(0) / noise) ** 2, STRAY**2).sum())
        if tight and touching and (best is None or loss < best[0]):
            best = loss, away.argmin(0)
    return best


def _round_corners(p, split, noise, closed):
    """A round corner sampled by a few dots fits a short chord about as well, so where two pieces have little
    between them, one circle touching both is tried in its place."""
    base = BASE * np.log(len(p))
    rounded = []
    while True:
        n, best = len(split), None
        for i in range(n):
            for between in range(3):
                if between + 2 > (n if closed else n - i):
                    continue
                at = [(i + k) % n for k in range(between + 2)]
                (first, a), *run, (last, b) = [split[k] for k in at]
                inside = sum(len(index) for _, index in run)
                if inside > min(len(a), len(b)) or set(at) & set(rounded):
                    continue
                dots = np.concatenate([a, *[index for _, index in run], b])
                got = _fillet(p[dots], (p[a], first), (p[b], last), noise)
                if got is None:
                    continue
                loss, on = got
                parts = [dots[on == k] for k in range(3)]
                if len(parts[0]) < FEWEST[first] or len(parts[2]) < FEWEST[last] or len(parts[1]) < FEWEST["arc"] - 1:
                    continue
                now = sum(_own_loss(p, kind, index, noise) for kind, index in (split[k] for k in at))
                now += sum(base + EXTRA[kind] for kind, _ in run) + SHARP * (between + 1)
                gain = now - (loss + base + EXTRA["arc"])
                if gain > 0 and (best is None or gain > best[0]):
                    best = gain, at, parts
        if best is None:
            return split, rounded
        _, at, parts = best
        new = [(split[at[0]][0], parts[0]), ("arc", parts[1]), (split[at[-1]][0], parts[2])]
        kept = [k for k in range(n) if k not in at]
        # kept in order round the outline, the three new ones where the old ones were
        order = [(k, split[k]) for k in kept] + [(at[0] + j / 4, piece) for j, piece in enumerate(new)]
        order.sort(key=lambda x: x[0])
        where = {key: j for j, (key, _) in enumerate(order)}
        rounded = [where[k] for k in rounded] + [where[at[0] + 0.25]]
        split = [piece for _, piece in order]


def _refine(p, split, noise, closed, rounded=()):
    """The pieces refitted together, so that they share their ends and smooth joins are tangent."""
    n = len(split)
    starts = [_start_shape(kind, p[index]) for kind, index in split]
    joints = n if closed else n + 1
    ends = [(i, (i + 1) % joints) for i in range(n)]
    seed = np.zeros((joints, 2))
    for j in range(joints):
        near = []
        if closed or j > 0:
            near.append(starts[(j - 1) % n][1])
        if closed or j < n:
            near.append(starts[j % n][0])
        seed[j] = np.mean(near, axis=0)
    x0 = np.concatenate([seed.ravel(), *[s[2] for s in starts]])
    pairs = [(i, (i + 1) % n) for i in range(n if closed else n - 1)] if n > 1 else []

    def build(x):
        at, o, shapes = x[: 2 * joints].reshape(-1, 2), 2 * joints, []
        for (kind, _), start, (i, j) in zip(split, starts, ends):
            size = len(start[2])
            a, b, extra = at[i], at[j], x[o : o + size]
            if n == 1 and closed:
                a, b = start[0], start[1]
            shapes.append(_Shape(kind, a, b, extra))
            o += size
        return shapes

    def residuals(x, smooth):
        shapes = build(x)
        out = [shape.offsets(p[index]) / noise for shape, (_, index) in zip(shapes, split)]
        angles = []
        for i, j in pairs:
            a, b = shapes[i].tangent(1), shapes[j].tangent(0)
            angles.append(np.arctan2(_cross(a, b), a @ b) / np.radians(0.3) if (i, j) in smooth else 0.0)
        # holds a join where the dots left it when two nearly parallel pieces would let it slide
        hold = (x[: 2 * joints] - x0[: 2 * joints]) / (noise * 20)
        return np.concatenate([*out, angles, hold])

    def solve(x, smooth):
        return least_squares(residuals, x, args=(smooth,), loss="cauchy", f_scale=STRAY / 2, x_scale=noise, max_nfev=60).x

    x = solve(x0, set())
    shapes = build(x)
    smooth = {(i, j) for i, j in pairs if np.arccos(np.clip(shapes[i].tangent(1) @ shapes[j].tangent(0), -1, 1)) < SMOOTH
              or i in rounded or j in rounded}
    if smooth:
        x = solve(x, smooth)
    return build(x), pairs, smooth


def _turn(shape):
    a, b = shape.tangent(0), shape.tangent(1)
    return np.arctan2(_cross(a, b), a @ b)


def fit(points, closed=False, noise=None):
    p = np.asarray(points, float)
    if closed and np.allclose(p[0], p[-1]):
        p = p[:-1]
    estimated = noise is None
    # an edge found to a tenth of a pixel still isn't a ruled line: a lens and a curved body bow it
    noise = max(estimate_noise(p, closed), np.ptp(p, axis=0).max() / 500) if estimated else float(noise)
    split = segment(p, noise, closed)
    if closed and len(split) == 1:
        closed = False
    split, rounded = _round_corners(p, split, noise, closed)
    shapes, pairs, smooth = _refine(p, split, noise, closed, set(rounded))

    lengths = [float(np.linalg.norm(np.diff(s.sample(), axis=0), axis=1).sum()) for s in shapes]
    n = len(shapes)
    corner = set()
    for i, shape in enumerate(shapes):
        if shape.kind != "arc" or n < 3 or not (closed or 0 < i < n - 1):
            continue
        before, after = (i - 1) % n, (i + 1) % n
        if (before, i) in smooth and (i, after) in smooth and abs(_turn(shape)) > CORNER_TURN:
            if lengths[i] < min(lengths[before], lengths[after]):
                corner.add(i)

    # Which side of a piece is outside: by the way round a closed outline runs.
    out_is_left = None
    if closed:
        ring = np.vstack([s.sample()[:-1] for s in shapes])
        out_is_left = _cross_sum(ring) < 0

    pieces = []
    for i, (shape, (_, index)) in enumerate(zip(shapes, split)):
        off = np.abs(shape.offsets(p[index]))
        fitted = off[off <= STRAY * noise]
        piece = {
            "type": shape.kind,
            "start": shape.a.tolist(),
            "end": shape.b.tolist(),
            "length": lengths[i],
            "dots": index.tolist(),
            "worst": float(fitted.max()) if len(fitted) else 0.0,
            "strays": index[off > STRAY * noise].tolist(),
        }
        if shape.kind != "line":
            chord = _left(_unit(shape.b - shape.a))
            stand = (shape.sample() - shape.a) @ chord
            stand = stand[np.abs(stand).argmax()]
            piece["bend"] = float(abs(stand))
            piece["turn_degrees"] = float(np.degrees(abs(_turn(shape))))
            if out_is_left is not None:
                piece["bulges"] = "out" if (stand > 0) == out_is_left else "in"
        if shape.kind == "arc":
            piece["radius"] = float(shape.circle()[1])
        if shape.kind == "curve":
            piece["control"] = shape.extra.tolist()
        if i in corner:
            piece["rounds_a_corner"] = True
        pieces.append(piece)

    joins = []
    for i, j in pairs:
        if j in corner:
            after = (j + 1) % n
            a, b = shapes[i].tangent(1), shapes[after].tangent(0)
            joins.append({"between": [i, after], "kind": "rounded", "radius": float(shapes[j].circle()[1]),
                          "turn_degrees": float(np.degrees(np.arccos(np.clip(a @ b, -1, 1)))), "piece": j})
        elif i not in corner:
            a, b = shapes[i].tangent(1), shapes[j].tangent(0)
            joins.append({"between": [i, j], "kind": "smooth" if (i, j) in smooth else "sharp", "at": shapes[i].b.tolist(),
                          "turn_degrees": float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))})

    return {"noise": noise, "noise_estimated": estimated, "closed": closed, "pieces": pieces, "joins": joins,
            "outline": [xy for s in shapes for xy in s.sample(60).tolist()], "path": _path(shapes, closed)}


def _cross_sum(ring):
    x, y = ring.T
    return float((x * np.roll(y, -1) - y * np.roll(x, -1)).sum())


def _path(shapes, closed):
    def at(v):
        return f"{v[0]:.6g} {v[1]:.6g}"

    d = f"M{at(shapes[0].a)}"
    for s in shapes:
        if s.kind == "line":
            d += f"L{at(s.b)}"
        elif s.kind == "curve":
            d += f"Q{at(s.extra)} {at(s.b)}"
        else:
            _, radius, h = s.circle()
            d += f"A{radius:.6g} {radius:.6g} 0 {int(abs(_turn_of(s)) > np.pi)} {int(h < 0)} {at(s.b)}"
    return d + ("Z" if closed else "")


def _turn_of(arc):
    centre, radius, h = arc.circle()
    half = np.linalg.norm(arc.b - arc.a) / 2
    sweep = 2 * np.arcsin(min(half / radius, 1))
    return 2 * np.pi - sweep if abs(h) > radius else sweep


def describe(result):
    lines = [f"noise {result['noise']:.3g} ({'estimated' if result['noise_estimated'] else 'given'}), "
             f"{'closed' if result['closed'] else 'open'}"]
    names = {}
    for i, piece in enumerate(result["pieces"]):
        if piece.get("rounds_a_corner"):
            continue
        names[i] = len(names) + 1
        text = f"{names[i]}. {piece['type']}, {piece['length']:.3g} long"
        if "radius" in piece:
            text += f", radius {piece['radius']:.3g}"
        if "bend" in piece:
            text += f", turns {piece['turn_degrees']:.0f} deg, stands {piece['bend']:.3g} off its chord"
            text += f" ({'hollow' if piece.get('bulges') == 'in' else 'bulging'})" if "bulges" in piece else ""
        text += f"; {len(piece['dots'])} dots, worst {piece['worst']:.3g} off"
        if piece["strays"]:
            text += f", {len(piece['strays'])} stray"
        lines.append(text)
    for join in result["joins"]:
        a, b = (names[i] for i in join["between"])
        text = f"{a}-{b}: {join['kind']}"
        if join["kind"] == "rounded":
            text += f" corner, radius {join['radius']:.3g}"
        text += f", turns {join['turn_degrees']:.0f} deg"
        lines.append(text)
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("dots")
    parser.add_argument("--closed", action="store_true")
    parser.add_argument("--noise", type=float)
    parser.add_argument("--out")
    parser.add_argument("--svg")
    args = parser.parse_args()
    with open(args.dots) as f:
        data = json.load(f)
    closed = args.closed
    if isinstance(data, dict):
        closed = closed or data.get("closed", False)
        data = data["points"]
    result = fit(data, closed, args.noise)
    print(describe(result))
    if args.out:
        with open(args.out, "w") as f:
            json.dump(result, f)
    if args.svg:
        p = np.asarray(data, float)
        lo, size = p.min(0), np.ptp(p, axis=0)
        pad = size.max() * 0.05
        with open(args.svg, "w") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lo[0] - pad} {lo[1] - pad} {size[0] + 2 * pad} {size[1] + 2 * pad}">'
                    f'<path d="{result["path"]}" fill="none" stroke="black" stroke-width="{size.max() / 300}"/></svg>\n')


if __name__ == "__main__":
    main()
