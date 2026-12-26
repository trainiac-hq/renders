"""What's been built so far. A part that's put in place ends where it meets one that's
already there, and one that nothing holds is given a bracket to what's nearest."""

import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from body import WHOLE, box, link
from common import SCENE
from forms import mirrored, pin
from solid import Shape, baked, common, corners, cross, faults, fit, pieces, shared, triangles, volume

# Two parts touch that are nearer than this, and this much of one may be in another (cubic centimetres): what rounding makes of it.
TOUCH, ROUNDING = 0.005, 0.1
# What's left of a part that's been cut, and is smaller than this, isn't a part: in all (cubic metres), in length, in thickness.
CRUMB, SHORT, THIN = 4e-6, 0.02, 0.0012
# How far what's on the body stands off it: a joint's thickness.
JOINT = 0.0004


class Built:
    def __init__(self):
        # Every part, and the body: what it's made of, and the same a joint's thickness fatter, which is what's cut away for it.
        self.shapes, self.bodies = [], []

    def __contains__(self, obj):
        return any(s.obj is obj for s in self.shapes)

    def add(self, obj):
        self.shapes.append(Shape(obj))
        return obj

    def body(self, obj):
        """A car's body, which parts are put on and under."""
        own, fat = Shape(obj), Shape(bpy.data.objects.new("fat", _fattened(baked(obj))))
        # It's all one, however many pieces there are to it.
        own._piece = np.zeros(len(own.v), np.int64)
        # What's cut out for it is it before anything was cut out of it, if that doesn't come out clean.
        fat.whole = bpy.data.objects.new("fat", _fattened(WHOLE[obj.name].copy())) if obj.name in WHOLE else fat.obj
        self.bodies.append((own, fat))

    def meets(self, shape, leave=(), any_=False):
        """Those that a part goes into, or so much as touches if `any_`."""
        out = []
        for other in self.shapes:
            if other.obj in leave or not shape.near(other):
                continue
            if shape.tree.overlap(other.tree):
                if any_ or shared(shape.obj, other.obj) > ROUNDING:
                    out.append(other)
            elif other.holds(shape.v[shape.f[0]].mean(0)) or shape.holds(other.v[other.f[0]].mean(0)):
                out.append(other)
        return out

    def put(self, obj, leave=(), clear=0.0, whole=None, small=False):
        """Puts a part in place, without what of it is inside others, or not so far `clear` of them: `whole` is what's cut from those that come after, if that isn't what it is; `small` if it's a bracket, and what's left of it may be too. Gives it back, or nothing if that's all of it."""
        shape = Shape(obj)
        hit = self.meets(shape, leave, small)
        body = [fat for _, fat in self.bodies if shape.near(fat) and (shape.tree.overlap(fat.tree) or fat.holds(shape.v[shape.f[0]].mean(0)))]
        if hit:
            obj = swept(fit(obj, *(h.whole for h in hit), clear=clear), small)
        if body and obj:
            # As it was, for what's cut to it: its face on the body is where theirs will be.
            whole = whole or bpy.data.objects.new("whole", baked(obj))
            obj = self._off(obj, body, small)
        if obj:
            self.add(obj)
            self.shapes[-1].whole = whole or obj
        return obj

    def _off(self, obj, body, small=False):
        """Cuts a part to end at the body: a little further off it, or off what it was before anything was cut out of it, where that doesn't come out clean."""
        name, best, least = obj.name.split(".")[0], None, None
        own = [o for o, fat in self.bodies if fat in body]
        for clear in (0.0, 0.0012, 0.003, 0.006) if not small else (0.0, 0.0012):
            for kind in ("obj", "whole"):
                made = swept(fit(link(obj.copy()), *(getattr(fat, kind) for fat in body), clear=clear), small)
                # One that's all inside it when it was whole is in what's been cut out of it: that's where it goes.
                if made is None and kind == "whole" and best:
                    continue
                s = made and Shape(made)
                wrong = (faults(made.data), sum(len(s.tree.overlap(o.tree)) for o in own), ragged(s)) if made else ((0, 0), 0, False)
                if least is None or wrong < least:
                    best, least, made = made, wrong, best
                if made:
                    bpy.data.objects.remove(made, do_unlink=True)
                if least == ((0, 0), 0, False):
                    break
            # One that came out ragged is tried a little further off too.
            if least == ((0, 0), 0, False) or least[:2] == ((0, 0), 0) and clear > 0.0025:
                break
        bpy.data.objects.remove(obj, do_unlink=True)
        if best:
            best.name = name
        return best

    def settle(self, obj):
        """Adds a part that's already in place, without what of it would be in the body."""
        shape = Shape(obj)
        hit = [fat for _, fat in self.bodies if shape.near(fat) and shape.tree.overlap(fat.tree)]
        if hit:
            obj = self._off(obj, hit)
            shape = obj and Shape(obj)
        if obj:
            self.shapes.append(shape)
        return obj

    def recut(self, obj, *against, clear=0.0):
        """Cuts a part that's already in place, so far `clear` of what cuts it, or square round that where it would come out ragged. Gives it back as it is now, or nothing if there's nothing left of it."""
        k, was = next(i for i, s in enumerate(self.shapes) if s.obj is obj), link(obj.copy())
        obj = swept(fit(obj, *against, clear=clear))
        for reach in (0.06, 0.2) if obj and ragged(Shape(obj)) else ():
            other = squared(link(was.copy()), against, reach)
            if other and not ragged(Shape(other)):
                bpy.data.objects.remove(obj, do_unlink=True)
                obj = other
                break
            if other:
                bpy.data.objects.remove(other, do_unlink=True)
        bpy.data.objects.remove(was, do_unlink=True)
        self.shapes[k : k + 1] = [Shape(obj)] if obj else []
        return obj

    def roof(self, x, y):
        """How high the body's top is at a place, or nothing if there's none."""
        hits = [h[0].z for h in (own.tree.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1))) for own, _ in self.bodies if own.lo[0] < x < own.hi[0]) if h[0] is not None]
        return max(hits, default=0.0)

    def side(self, x0, x1, z0, z1):
        """How far out the body's side is at most between two places along it and two heights, or nothing if there's none of it there."""
        spots = [(x0 + (x1 - x0) * i / 8, z0 + (z1 - z0) * j / 5) for i in range(9) for j in range(6)]
        hits = [h[0].y for x, z in spots for h in (own.tree.ray_cast(Vector((x, 4, z)), Vector((0, -1, 0)), 4) for own, _ in self.bodies if own.lo[0] < x < own.hi[0]) if h[0] is not None]
        return max(hits, default=0.0)

    def floor(self, x, y):
        """How high the body's underside is over a place, or nothing if there's none."""
        hits = [h[0].z for h in (own.tree.ray_cast(Vector((x, y, -1)), Vector((0, 0, 1))) for own, _ in self.bodies if own.lo[0] < x < own.hi[0]) if h[0] is not None]
        return min(hits, default=0.0)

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

    def hold(self, root, material, reach=0.7, name="bracket", half=False, only=None):
        """Gives a bracket to each part that nothing holds, all the way to the body or one of `root`; with `half`, only on the near side of the middle (y from 0 up), where the far one's a copy of it; `only` those that some of these are among. Gives back the brackets."""
        web, out = Web(self, root), []
        # On the near side, and the same on the far one; then what's left.
        # Once or twice is enough for what's small.
        rounds = 1 if only is not None else 3
        for near in (True,) * rounds if half else (True,) * rounds + (False,) * rounds:
            for lot in web.loose():
                if only is not None and not any(n[0].obj in only for n in lot):
                    continue
                for a, b, node, other in web.ways(lot, reach, near):
                    if os.environ.get("TRAIN_SOLIDS"):
                        print("HOLD", sorted({n[0].obj.name for n in lot})[:4], "by", other[0].obj.name, tuple(round(q, 2) for q in a))
                    made = self._brace(name, a, b, node, other, material)
                    for obj in (made, made and not half and (self.shapes[-1].lo[1] > 0 or self.shapes[-1].hi[1] < 0) and self.put(mirrored(made), small=True)):
                        if obj:
                            out.append(obj)
                            web.take(next(s for s in self.shapes if s.obj is obj))
        # One that still doesn't reach isn't one.
        loose = {n[0].obj for lot in web.loose() for n in lot}
        for obj in [o for o in out if o in loose]:
            out.remove(obj)
            self.shapes = [s for s in self.shapes if s.obj is not obj]
            bpy.data.objects.remove(obj, do_unlink=True)
        return out


    def try_(self, kinds, clear=0.0):
        """Puts the first of several in place that doesn't come out ragged, or with a face where another thing's is, or none of them."""
        for make in kinds:
            obj = make()
            obj = obj and self.put(obj, clear=clear)
            if not obj or faults(obj.data) == (0, 0) and not ragged(self.shapes[-1]) and not self.flush(self.shapes[-1]):
                return obj
            self.shapes.pop()
            bpy.data.objects.remove(obj, do_unlink=True)

    def flush(self, s):
        """Whether a part has a face where another one has."""
        return flush(s, self.shapes)

    def _brace(self, name, a, b, node, other, material):
        """Puts a stay between two parts: thinner, or a little way along, where it would come out ragged or going through itself, whichever's least wrong."""
        ways = ((1, 0), (0.75, 0), (1, 0.012), (1, -0.012), (0.9, 0.006), (0.85, -0.006), (0.6, 0.02), (0.6, -0.02), (0.65, 0), (0.5, 0.0))
        best = None
        for thin, along in ways:
            made = self.put(_bracket(name, a, b, node, other, material, thin, along), small=True)
            if not made:
                continue
            wrong = self.flush(self.shapes[-1]), ragged(self.shapes[-1]), faults(made.data)
            if wrong == (False, False, (0, 0)):
                return made
            if best is None or wrong < best[0]:
                best = wrong, thin, along
            self.shapes.pop()
            bpy.data.objects.remove(made, do_unlink=True)
        return best and self.put(_bracket(name, a, b, node, other, material, *best[1:]), small=True)


_TRAIN = []


def train():
    """The train that's being built, with its cars' bodies: what's put on and under them is put there."""
    if not _TRAIN:
        _TRAIN.append(Built())
        for car in SCENE["cars"]:
            _TRAIN[0].body(bpy.data.objects[car["mesh"]])
    return _TRAIN[0]


class Web:
    """What touches what: each piece of every part, and which of them are joined, all the way to what holds them."""

    def __init__(self, built, root):
        self.nodes, self.up, self.held, self.bodies = [], [], set(), [own for own, _ in built.bodies]
        # Each node's box, together: nearly every pair of pieces is told apart by these.
        self.lo, self.hi = np.empty((0, 3)), np.empty((0, 3))
        for own, _ in built.bodies:
            self.held.add(self.take(own)[0])
        for s in built.shapes:
            mine = self.take(s)
            if s.obj in root:
                # The biggest piece of it.
                self.held.add(max(mine, key=lambda i: float(np.prod(self.nodes[i][3] - self.nodes[i][2]))))

    def top(self, i):
        while self.up[i] != i:
            self.up[i] = self.up[self.up[i]]
            i = self.up[i]
        return i

    def take(self, s):
        """Adds a part, and what it touches. Gives its pieces."""
        lab, used = s.piece, np.unique(s.f)
        mine = []
        for k in np.unique(lab[used]):
            v = s.v[used[lab[used] == k]]
            i, n = len(self.nodes), max(1, len(v) // 200)
            # Some of its corners, and others, so that what's seen to touch doesn't only by chance: the checker looks at about as many.
            self.nodes.append((s, v[::n], v.min(0), v.max(0), v[n // 2 :: n], v[n // 2 :: n]))
            self.up.append(i)
            mine.append(i)
            a = self.nodes[i]
            apart = (a[2] - TOUCH > self.hi).any(1) | (self.lo - TOUCH > a[3]).any(1)
            self.lo, self.hi = np.vstack([self.lo, a[2]]), np.vstack([self.hi, a[3]])
            for j in np.nonzero(~apart)[0].tolist():
                b = self.nodes[j]
                if b[0] is s or self.top(i) == self.top(j):
                    continue
                near = lambda pts, t: any(t.tree.find_nearest(Vector(p), TOUCH)[0] is not None for p in pts)
                if all(near(a[k], b[0]) or near(b[k], a[0]) for k in (1, 4, 5)):
                    self.up[self.top(i)] = self.top(j)
        return mine

    def loose(self):
        """The lots of pieces that aren't held."""
        held, lots = {self.top(i) for i in self.held}, {}
        for i, n in enumerate(self.nodes):
            if self.top(i) not in held:
                lots.setdefault(self.top(i), []).append(n)
        return list(lots.values()) if held else []

    def ways(self, lot, reach, half):
        """Where to hold a lot of pieces by: a place on it, the nearest on what's held, and the piece. Two, where it's long."""
        held = {self.top(i) for i in self.held}
        fixed = [n for i, n in enumerate(self.nodes) if self.top(i) in held]
        lo, hi = min(n[2][0] for n in lot), max(n[3][0] for n in lot)
        third = (hi - lo) / 3
        sides = [(lo, lo + third), (hi - third, hi)] if hi - lo > 0.7 else [(lo, hi)]
        out = []
        for a, b in sides:
            best = None
            for s, pts, lo1, hi1, *_ in lot:
                for t, qts, lo2, hi2, *_ in fixed:
                    # What hangs from the body itself rather than from something else that does, unless that's much nearer.
                    more = 1.0 if t in self.bodies or not self.bodies else 2.5
                    far = (best[0] if best else reach) / more
                    if (lo1 - far > hi2).any() or (lo2 - far > hi1).any():
                        continue
                    for here, there, flip in ((pts, t, False), (qts, s, True)):
                        for p in here:
                            if half and p[1] < 0:
                                continue
                            at, _, _, d = there.tree.find_nearest(Vector(p), far)
                            if at is None or best and d * more >= best[0] or half and at.y < 0:
                                continue
                            mine = at if flip else Vector(p)
                            if a - 1e-6 <= mine.x <= b + 1e-6:
                                best = (d * more, mine, Vector(p) if flip else at, (s, pts, lo1, hi1), (t, qts, lo2, hi2))
                                far = d
            if best:
                out.append(best[1:])
        return out


def flush(s, others):
    """Whether a part has a face where another one has, facing the same way: neither's in front."""
    n = np.cross(s.v[s.f[:, 1]] - s.v[s.f[:, 0]], s.v[s.f[:, 2]] - s.v[s.f[:, 0]])
    size = np.linalg.norm(n, axis=1) / 2
    n /= np.maximum(2 * size, 1e-15)[:, None]
    at = s.v[s.f].mean(1)
    for other in others:
        if other is not s and s.near(other, 0.0005):
            hits = (other.tree.find_nearest(Vector(q), 3e-4) for q in at)
            if sum(a for h, m, a in zip(hits, n, size) if h[0] is not None and h[1].dot(Vector(m)) > 0.97) > 5e-5:
                return True
    return False


def dots(a, b):
    """Of rows, rounded as `@` rounds one pair (np.vecdot would need numpy 2, which an older Blender hasn't)."""
    return (a * b).sum(1)


def ragged(s, near_it=True):
    """Whether a part that's been cut came out ragged, or near it: with an edge that goes in and out, and in and out again, or a curve that's all corners."""
    # What counts is what the checker counts (kit/check.py `_jagged`).
    flat, least, tooth, turned, deep, (slight, most, ratio, off) = (0.88, 0.0015, 0.085, 0.38, 0.002, (0.11, 0.87, 2.1, 0.0023)) if near_it else (0.9, 0.002, 0.08, 0.42, 0.0025, (0.12, 0.85, 2.0, 0.0025))
    v, f = s.v, s.f
    n = cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-15)[:, None]
    ends, edge, many = np.unique(np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1), axis=0, return_inverse=True, return_counts=True)
    of = np.argsort(edge.ravel(), kind="stable") // 3
    first = (np.cumsum(many) - many)[many == 2]
    a, b = ends[many == 2][dots(n[of[first]], n[of[first + 1]]) < 0.94].T
    # Where each corner's sharp edges go.
    from_, to = np.concatenate([a, b]), np.concatenate([b, a])
    by = np.argsort(from_, kind="stable")
    from_, to = from_[by], to[by]
    count = np.bincount(from_, minlength=len(v))
    near = np.full((len(v), 5), -1)
    nth = np.arange(len(from_)) - (np.cumsum(count) - count)[from_]
    near[from_[nth < 5], nth[nth < 5]] = to[nth < 5]
    y = v[b] - v[a]
    long = np.sqrt(dots(y, y))
    good = ~(long < least) & (count[a] <= 5) & (count[b] <= 5)
    a, b, y, long = a[good], b[good], y[good], long[good]
    p, q = np.broadcast_arrays(near[a][:, :, None], near[b][:, None, :])
    e, i, j = np.nonzero((p >= 0) & (q >= 0) & (p != b[:, None, None]) & (p != q) & (q != a[:, None, None]))
    p, q, y = p[e, i, j], q[e, i, j], y[e]
    x, z = v[a[e]] - v[p], v[q] - v[b[e]]
    c, d = cross(x, y), cross(y, z)
    lx, lz, lc, ld = (np.sqrt(dots(w, w)) for w in (x, z, c, d))
    cd = dots(c, d)
    # The way on, in the same plane.
    level = ~(np.minimum(lx, lz) < 1e-6) & ~(np.minimum(lc, ld) < 1e-12) & ~(np.abs(cd) < flat * lc * ld)
    e, x, y, z, lx, lz, lc, ld, cd = (w[level] for w in (e, x, y, z, lx, lz, lc, ld, cd))
    tx, tz = np.arctan2(lc, dots(x, y)), np.arctan2(ld, dots(z, y))
    long = long[e]
    tooth_at = (cd < 0) & (long < tooth) & (np.minimum(tx, tz) > turned) & (np.minimum(lc / lx, ld / lz) > deep)
    with np.errstate(divide="ignore", invalid="ignore"):
        corner = (cd > 0) & (slight < np.minimum(tx, tz)) & (np.maximum(tx, tz) < most) & (1 / ratio < tx / tz) & (tx / tz < ratio) & (long * (tx + tz) / 16 > off)
    teeth = set(zip(a[e[tooth_at]].tolist(), b[e[tooth_at]].tolist()))
    corners = np.unique(e[corner])
    at = {}
    for e in teeth:
        for w in e:
            at.setdefault(w, set()).add(e)
    # A step is one tooth, and a saw has three together.
    return len(corners) > 2 or any(len(es) > 2 or len(es) > 1 and any(len(at[w] - es) for e in es for w in e) for es in at.values())


def squared(obj, others, reach=0.06, gap=0.005):
    """A part with room made for others, with square sides: a box round each place where one goes into it, or round those that are close together. One that only just touches it takes no more than that."""
    rooms, touches = [], []
    for other in others:
        v, f = common(obj, other)
        of = pieces(len(v), f)[f[:, 0]] if len(f) else np.zeros(0)
        for k in np.unique(of):
            lo, hi = v[f[of == k]].min((0, 1)), v[f[of == k]].max((0, 1))
            thin = (hi - lo).min() < 0.003
            by = 0.0006 if thin else gap
            (touches if thin else rooms).append((lo - by, hi + by))
    near = lambda a, b: (a[0] - reach <= b[1]).all() and (b[0] - reach <= a[1]).all()
    while pair := next(((i, j) for j in range(len(rooms)) for i in range(j) if near(rooms[i], rooms[j])), None):
        b, a = rooms.pop(pair[1]), rooms.pop(pair[0])
        rooms.append((np.minimum(a[0], b[0]), np.maximum(a[1], b[1])))
    boxes = [box("room", lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], obj.data.materials[0], bevel=0) for lo, hi in rooms + touches]
    bpy.context.view_layer.update()
    made = swept(fit(obj, *boxes)) if boxes else obj
    for q in boxes:
        bpy.data.objects.remove(q, do_unlink=True)
    return made


def _bracket(name, a, b, node, other, material, thin=1.0, along=0.0):
    """The stay between a part and what holds it, from inside one to inside the other."""
    way = (b - a).normalized() if (b - a).length > 1e-6 else Vector((0, 0, 1))
    ends = []
    for at, out, (_, _, lo, hi, *_) in ((a, way, node), (b, -way, other)):
        size = sorted(hi - lo)
        # Away from its edges, towards its middle.
        middle = Vector(np.clip(np.array(at), (lo + hi) / 2 - (hi - lo) / 4, (lo + hi) / 2 + (hi - lo) / 4))
        inward = (middle - at).normalized() * min(0.022, (middle - at).length) if (middle - at).length > 1e-6 else Vector()
        ends.append(at + inward - out * min(0.012, size[0] * 0.3))
    size = sorted(node[3] - node[2])
    if max(abs(q.y) for q in ends) < 0.05:
        # On the middle, it's right on it.
        for q in ends:
            q.y = 0.0
    return pin(name, *(q + Vector((along, 0, 0)) for q in ends), thin * max(0.007, min(0.017, size[0] / 2.6)), material)


def _fattened(me):
    """A body's mesh, a joint's thickness bigger all round."""
    at, out = corners(me.vertices)
    me.vertices.foreach_set("co", (at + out * JOINT).ravel())
    me.update()
    return me


def swept(obj, small=False):
    """A part that's been cut, without its crumbs, which are smaller of a `small` one. Gives back nothing if that's all there is."""
    if obj is None:
        return None
    v, f = triangles(obj.data)
    lab = pieces(len(v), f)
    of = lab[f[:, 0]]

    def counts(k):
        own = f[of == k]
        size, skin = abs(volume(v, own)), np.linalg.norm(np.cross(v[own[:, 1]] - v[own[:, 0]], v[own[:, 2]] - v[own[:, 0]]), axis=1).sum() / 2
        long = np.ptp(v[np.unique(own)], axis=0).max()
        return size > CRUMB / (20 if small else 1) and long > SHORT / (8 if small else 1) and 2 * size / skin > THIN

    keep = [k for k in np.unique(of) if counts(k)]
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
