"""Daylight: where one would see straight through under a train from its side, by a gap
that's only a few centimetres wide. A real one has a floor over it and beams across it,
so there's always something dark behind a gap like that: here it's given them."""

import math

import numpy as np

from body import box
from common import H, SCENE

# How big a cell of the picture is, and how wide a gap has to be to be one that's really open (metres).
CELL, OPEN = 0.005, 0.065
# Below this, among the wheels, it's open: a real one is too.
LOW = min(0.45, H["bottom"] - 0.5)


def _mark(grid, x, z):
    ok = (x >= 0) & (x < grid.shape[1]) & (z >= 0) & (z < grid.shape[0])
    grid[z[ok], x[ok]] = True


def _drawn(grid, tris):
    """Draws triangles, whose corners are in cells, on a grid."""
    size = (tris.max(1) - tris.min(1)).max(1)
    small = tris[size <= 1.5].reshape(-1, 2)
    _mark(grid, np.floor(small[:, 0]).astype(int), np.floor(small[:, 1]).astype(int))
    last = 1.5
    for n in (4, 8, 16, 32, 64):
        mine = tris[(size > last) & (size <= n / 1.5)]
        last = max(last, n / 1.5)
        u, w = (q.ravel() for q in np.meshgrid(np.arange(n + 1) / n, np.arange(n + 1) / n))
        u, w = u[u + w <= 1 + 1e-9], w[u + w <= 1 + 1e-9]
        for k in range(0, len(mine), max(1, 2000000 // len(u))):
            a, b, c = (mine[k : k + max(1, 2000000 // len(u)), i] for i in range(3))
            at = a[:, None] + (b - a)[:, None] * u[None, :, None] + (c - a)[:, None] * w[None, :, None]
            _mark(grid, np.floor(at[..., 0]).astype(int).ravel(), np.floor(at[..., 1]).astype(int).ravel())
    for t in tris[size > last]:
        lo, hi = max(0, int(t[:, 1].min())), min(grid.shape[0] - 1, int(t[:, 1].max()))
        rows = np.arange(lo, hi + 1)
        left, right = np.full(len(rows), 1e9), np.full(len(rows), -1e9)
        for i in range(3):
            # Where each edge is, all the way across a row.
            (xa, za), (xb, zb) = t[i], t[(i + 1) % 3]
            if za > zb:
                xa, za, xb, zb = xb, zb, xa, za
            for z in (rows, rows + 1.0):
                q = np.clip(z, za, zb)
                on = (rows + 1.0 >= za) & (rows <= zb)
                x = xa + (xb - xa) * (q - za) / (zb - za) if zb - za > 1e-9 else np.full(len(rows), xa)
                for x in (x, np.full(len(rows), xb) if zb - za <= 1e-9 else x):
                    left[on], right[on] = np.minimum(left, x)[on], np.maximum(right, x)[on]
        for r, a, b in zip(rows.tolist(), left.tolist(), right.tolist()):
            if b >= a:
                grid[r, max(0, int(a)) : max(0, int(b) + 1)] = True


def _between(on, most):
    """The cells that are off with one that's on both before and after them along the first axis, not more than `most` apart."""
    n = np.arange(on.shape[0])[:, None]
    before = np.maximum.accumulate(np.where(on, n, -(10**6)), 0)
    after = np.minimum.accumulate(np.where(on, n, 10**6)[::-1], 0)[::-1]
    return ~on & (after - before - 1 <= most)


def _patches(on):
    """The box round each patch of a grid that's on: its first and last row and column."""
    left, out = set(zip(*(q.tolist() for q in np.nonzero(on)))), []
    while left:
        todo, got = [left.pop()], []
        while todo:
            r, c = todo.pop()
            got.append((r, c))
            for q in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if q in left:
                    left.discard(q)
                    todo.append(q)
        rows, columns = zip(*got)
        out.append((min(rows), max(rows), min(columns), max(columns), len(got)))
    return out


class Side:
    """The underneath of the train as its side sees it: where there's something, and where there's nothing."""

    def __init__(self, built):
        self.built, self.seen = built, 0
        top, end = H["bottom"], max(c["x0"] + c["length"] for c in SCENE["cars"])
        self.grid = np.zeros((math.ceil((top + 0.04) / CELL), math.ceil(end / CELL) + 2), bool)
        # Under a car: not in front of it, nor between it and the next.
        self.here = np.zeros(self.grid.shape[1], bool)
        for k, car in enumerate(SCENE["cars"]):
            x0, x1 = car["x0"], car["x0"] + car["length"]
            self.grid[int(top / CELL) :, int(x0 / CELL) : int(x1 / CELL)] = True
            if not car.get("bare") and not car.get("open"):
                front = x0 + 0.4 if k else max(x0 + 0.5, SCENE["bogies"][0] - SCENE["wheelbase"] / 2 - SCENE["wheel"] / 2)
                self.here[int(front / CELL) : int((x1 - 0.4) / CELL)] = True

    def gaps(self):
        """Every gap that one would see through: from where to where along the train, and how high."""
        for s in self.built.shapes[self.seen :]:
            if len(s.v) == 8:
                (x0, _, z0), (x1, _, z1) = s.lo / CELL, s.hi / CELL
                self.grid[max(0, int(z0)) : int(z1) + 1, max(0, int(x0)) : int(x1) + 1] = True
            elif s.lo[2] < H["bottom"] + 0.03:
                _drawn(self.grid, s.v[s.f][:, :, [0, 2]] / CELL)
        self.seen = len(self.built.shapes)
        most = round(OPEN / CELL)
        under = np.maximum.accumulate(self.grid[::-1], 0)[::-1] & self.here[None, :]
        under[: max(0, int(LOW / CELL))] = False
        out = []
        for off in (_between(self.grid, most), _between(self.grid.T, most).T):
            out += [(c0 * CELL, (c1 + 1) * CELL, r0 * CELL, (r1 + 1) * CELL) for r0, r1, c0, c1, n in _patches(off & under) if n > 3]
        return out


def shut_out(p, built, half):
    """Puts a post behind each gap, hung from the floor: `half` is how far out from the middle it goes. It's only as wide as that, so that from in front or behind it's a post and not a panel."""
    side, deck = Side(built), H["bottom"] - 0.0012
    for k, wide in enumerate((half, half, 0.12)):
        # Along all of each, and a little more, as far down as the lowest of those that are there.
        more = 0.02 + 0.0031 * k
        found = [(x0 - more, x1 + more, z0 - 0.012) for x0, x1, z0, _ in side.gaps()]
        ends = []
        for q in sorted(q for x0, x1, _ in found for q in (x0, x1)):
            if not ends or q - ends[-1] > 0.012:
                ends.append(q)
        beams = []
        for x0, x1 in zip(ends, ends[1:]):
            low = [z for a, b, z in found if a < (x0 + x1) / 2 < b]
            if low and beams and abs(beams[-1][1] - x0) < 1e-6 and abs(beams[-1][2] - min(low)) < 0.03:
                beams[-1][1], beams[-1][2] = x1, min(beams[-1][2], *low)
            elif low:
                beams.append([x0, x1, min(low)])
        for x0, x1, z0 in beams:
            beam = lambda y, less: lambda: box("cross member", x0 + less, x1 - less, -y, y, z0, deck, p.under, bevel=0)
            built.try_([beam(y, less) for y in (wide, wide * 0.6, 0.14, 0.06) for less in (0.0001, 0.006)], clear=0.0007)
