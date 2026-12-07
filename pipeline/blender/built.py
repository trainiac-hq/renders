"""What's been built so far. A part that's put in place ends where it meets one that's
already there, and one that nothing holds is given a bracket to what's nearest."""

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from forms import bar, pin
from solid import Shape, fit, shared, volume

# Two parts touch that are nearer than this, and this much of one may be in another (cubic centimetres): what rounding makes of it.
TOUCH, ROUNDING = 0.005, 0.1
# What's left of a part that's been cut, and is smaller than this, isn't a part (cubic metres).
CRUMB = 4e-6


class Built:
    def __init__(self, objects=()):
        self.shapes = []
        for obj in objects:
            self.add(obj)

    def add(self, obj):
        self.shapes.append(Shape(obj))
        return obj

    def meets(self, shape, leave=()):
        """Those that a part goes into."""
        out = []
        for other in self.shapes:
            if other.obj in leave or not shape.near(other):
                continue
            if shape.tree.overlap(other.tree):
                if shared(shape.obj, other.obj) > ROUNDING:
                    out.append(other)
            elif other.holds(shape.v[shape.f[0]].mean(0)) or shape.holds(other.v[other.f[0]].mean(0)):
                out.append(other)
        return out

    def put(self, obj, leave=()):
        """Puts a part in place, without what of it is inside others. Gives it back, or nothing if that's all of it."""
        hit = self.meets(Shape(obj), leave)
        if hit:
            obj = swept(fit(obj, *(h.obj for h in hit)))
        return obj and self.add(obj)

    def column(self, x, y, among=None):
        """What's straight up from a place: the height where each solid there starts and stops, from the lowest."""
        out = []
        for s in self.shapes:
            if among and s.obj not in among or not (s.lo[0] <= x <= s.hi[0] and s.lo[1] <= y <= s.hi[1]):
                continue
            at, hits = Vector((x, y, s.lo[2] - 0.1)), []
            for _ in range(32):
                hit = s.tree.ray_cast(at, Vector((0, 0, 1)))
                if hit[0] is None:
                    break
                hits.append(hit[0].z)
                at = hit[0] + Vector((0, 0, 1e-5))
            out += list(zip(hits[::2], hits[1::2]))
        return sorted(out)

    def gap(self, x, y, lo, hi, reach=(0.0, 9.0), among=None, around=()):
        """The room there is straight up from a place, between what's below and what's above, nearest to what's wanted (lo to hi); `around` are places near it that count too. Either end is None where nothing is there."""
        solid = sorted(c for dx, dy in ((0, 0), *around) for c in self.column(x + dx, y + dy, among))
        merged = []
        for a, b in solid:
            if merged and a <= merged[-1][1] + 1e-4:
                merged[-1][1] = max(b, merged[-1][1])
            else:
                merged.append([a, b])
        edges = [(None, reach[0])] + [(a, b) for a, b in merged] + [(reach[1], None)]
        rooms = [(below[1], above[0], k) for k, (below, above) in enumerate(zip(edges, edges[1:])) if above[0] - below[1] > 0.02]
        if not rooms:
            return None, None
        a, b, k = max(rooms, key=lambda r: min(r[1], hi) - max(r[0], lo))
        return (a if k else None), (b if k < len(edges) - 2 else None)

    def hold(self, root, material, reach=0.6, name="bracket"):
        """Gives a bracket to each part that nothing holds, all the way to one of `root`. Gives back the brackets."""
        out = []
        for _ in range(8):
            loose = self._loose(root)
            if not loose:
                break
            for nodes, held in loose:
                best = _nearest(nodes, held, reach)
                if best is None:
                    continue
                made = self.put(_bracket(name, *best, nodes[0], material))
                if made:
                    out.append(made)
        return out

    def _loose(self, root):
        """The lots of pieces that aren't held, each with those that are."""
        nodes = []
        for s in self.shapes:
            lab = s.piece
            used = np.unique(s.f)
            for k in np.unique(lab[used]):
                v = s.v[used[lab[used] == k]]
                nodes.append((s, v[:: max(1, len(v) // 200)], v.min(0), v.max(0)))
        up = list(range(len(nodes)))

        def top(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i

        lo, hi = np.array([n[2] for n in nodes]), np.array([n[3] for n in nodes])
        for i, a in enumerate(nodes):
            for j in np.nonzero(((lo[i] - TOUCH <= hi) & (lo - TOUCH <= hi[i])).all(1))[0]:
                if j <= i or top(i) == top(j):
                    continue
                b = nodes[j]
                if a[0] is b[0]:
                    continue
                if any(b[0].tree.find_nearest(Vector(p), TOUCH)[0] is not None for p in a[1]) or any(a[0].tree.find_nearest(Vector(p), TOUCH)[0] is not None for p in b[1]):
                    up[top(i)] = top(j)
        # The biggest piece of each that's said to be.
        size = lambda i: float(np.prod(nodes[i][3] - nodes[i][2]))
        held = {top(max((i for i, n in enumerate(nodes) if n[0].obj is obj), key=size)) for obj in root if any(n[0].obj is obj for n in nodes)}
        fixed = [n for i, n in enumerate(nodes) if top(i) in held]
        lots = {}
        for i, n in enumerate(nodes):
            if top(i) not in held:
                lots.setdefault(top(i), []).append(n)
        return [(lot, fixed) for lot in lots.values()] if fixed else []


def _nearest(lot, fixed, reach):
    """Where a lot of pieces is nearest to what's held: there, and on that."""
    best = None
    for s, pts, lo, hi in lot:
        for t, qts, lo2, hi2 in fixed:
            far = best[0] if best else reach
            if (lo - far > hi2).any() or (lo2 - far > hi).any():
                continue
            for p in pts:
                at, _, _, d = t.tree.find_nearest(Vector(p), far)
                if at is not None and (best is None or d < best[0]):
                    best, far = (d, Vector(p), at), d
            for q in qts:
                at, _, _, d = s.tree.find_nearest(Vector(q), far)
                if at is not None and (best is None or d < best[0]):
                    best, far = (d, at, Vector(q)), d
    return best and best[1:]


def _bracket(name, a, b, node, material):
    """What's between a part and what holds it: a boss where they're near, and a flat bar where they aren't."""
    way = (b - a).normalized()
    size = sorted(node[3] - node[2])
    deep = min(0.02, (b - a).length)
    a, b = a - way * deep, b + way * deep
    if (b - a).length < 0.12:
        return pin(name, a, b, max(0.008, min(0.028, size[0] / 2.5)), material)
    return bar(name, a, b, max(0.03, min(0.07, size[1] / 2)), 0.018, material)


def swept(obj):
    """A part that's been cut, without its crumbs. Gives back nothing if that's all there is."""
    if obj is None:
        return None
    s = Shape(obj)
    lab = s.piece
    of = lab[s.f[:, 0]]
    keep = [k for k in np.unique(of) if volume(s.v, s.f[of == k]) > CRUMB]
    if len(keep) == len(np.unique(of)):
        return obj
    if not keep:
        bpy.data.objects.remove(obj, do_unlink=True)
        return None
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    gone = [w for w in bm.verts if lab[w.index] not in keep]
    bmesh.ops.delete(bm, geom=gone, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    return obj
