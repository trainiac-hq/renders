"""Whether a train's model could be a real thing, part by part. Run inside Blender, on what
the pipeline built (validate/assembly_run.py), and tested by breaking a good model in
every way (validate/assembly_test.py). It says:

  open      a part that isn't a solid: an edge with nothing on its other side, faces inside out
  clips     two parts that go through each other, or one that's wholly inside another
  same      two parts whose faces are in the same place, so that neither is in front
  itself    a part that goes through itself
  floats    a piece that nothing holds, all the way to a car's body
  ends      a pipe, a cable or a rail with an end that meets nothing
  jagged    an edge like a saw's, or a curve that's all corners
  aim       a lamp that doesn't look the way the train goes
  sides     something on one side of the train that isn't on the other

A part may say what it is, in o["kind"]: frame (a car's body), panel, glass, seal, lamp,
trim, screw, decal, wiper, under, roof, inside, line, rod. Without that, it's guessed at
from its name and its materials. o["one side"] says that the other side hasn't one, and
o["free end"] that one end of it meets nothing, as an aerial's top doesn't. Nothing else
is excused: a part can't say that it isn't to be looked at.

When somebody sees something wrong that this doesn't say, it goes in assembly_test.py first."""

import math
import re

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ORDER = ("open", "clips", "same", "itself", "floats", "ends", "jagged", "aim", "sides")
# What things are, by their names, for parts that don't say.
GUESS = (
    ("screw", r"bolt|screw|rivet|nut\b"),
    ("glass", r"glass|pane|glazing|windscreen$|window$"),
    ("lamp", r"lamp|lens|led|reflector"),
    ("seal", r"seal|rubber|gasket"),
    ("wiper", r"wiper"),
    ("decal", r"branding|logo|wordmark|number|label|sticker|decal|letters"),
    ("rod", r"rod|pipe|hose|cable|wire|rail\b|handrail|grab|bar\b|pin\b"),
    ("under", r"bogie|axle|spring|wheel|damper|case|skirt|tank|engine|fins|frame|bolster|brake|coupler|buffer|plough|valance|under|sole"),
    ("roof", r"roof|pantograph|antenna|aerial|dome|pod|exhaust|cover|drum|horn"),
    ("inside", r"cab$|seat|bulkhead|lining|interior|inside|floor"),
)
# How much two solids may share before they're said to clip (cubic cm): what rounding makes of two that touch.
TOUCH = 0.3
# How far one part may go into a car's body (m): what rounding makes of two that touch.
# Three lines out from a place, none along an axis or near another, for whether it's inside a part.
WAYS = [Vector(w).normalized() for w in ((0.5773, 0.5211, 0.6286), (-0.6123, 0.4471, -0.6519), (0.3069, -0.8813, -0.3594))]
DEEP = 0.0008
# How near a thing must be to what holds it (m). The pipeline's parts stop 0.4-0.5 mm short of each other.
HELD = 0.004
# How near the end of a pipe must come to something (m).
MEETS = 0.006
# Materials that aren't there at all.
NOTHING = ("no line", "nothing", "gone")


def kind_of(o):
    if "kind" in o:
        return o["kind"]
    n = o.name.lower()
    for k, rule in GUESS:
        if re.search(rule, n):
            return k
    return "trim"


class Thing:
    """One part of the train: a whole object, its corners in the same place made one."""

    def __init__(self, name, kind, v, f, o):
        self.name, self.kind, self.v, self.f, self.o = name, kind, v, f, o
        self.lo, self.hi = v.min(0), v.max(0)
        self.tree = self.lab = self.copy = self.shut = None
        n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        self.area = np.linalg.norm(n, axis=1) / 2
        self.n = n / np.maximum(self.area * 2, 1e-15)[:, None]

    def __repr__(self):
        return self.name

    def bvh(self):
        if self.tree is None:
            self.tree = BVHTree.FromPolygons(self.v.tolist(), self.f.tolist())
        return self.tree

    def edges(self):
        """How many of its edges have one face, how many more than two, how many run the same way in two faces; and how many there are."""
        e = np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]], self.f[:, [2, 0]]])
        _, n = np.unique(np.sort(e, 1), axis=0, return_counts=True)
        _, way = np.unique(e, axis=0, return_counts=True)
        return int((n == 1).sum()), int((n > 2).sum()), int((way > 1).sum()), len(n)

    def labels(self):
        """Which piece each corner is of: those that aren't joined have different numbers."""
        if self.lab is None:
            lab = np.arange(len(self.v))
            e = np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]]])
            while True:
                low = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
                new = lab.copy()
                np.minimum.at(new, e[:, 0], low)
                np.minimum.at(new, e[:, 1], low)
                new = new[new]
                if (new == lab).all():
                    break
                lab = new
            self.lab = lab
        return self.lab

    def pieces(self):
        lab = self.labels()
        used = np.unique(self.f)
        return [used[lab[used] == k] for k in np.unique(lab[used])]

    def piece_bvh(self, p):
        """A tree of one piece's faces, for how near another piece of the same part comes to its surface, not only its corners."""
        if not hasattr(self, "_piece_trees"):
            self._piece_trees = {}
        key = (int(p[0]), len(p))
        if key not in self._piece_trees:
            f = self.f[np.isin(self.f, p).all(1)]
            self._piece_trees[key] = BVHTree.FromPolygons(self.v.tolist(), f.tolist())
        return self._piece_trees[key]

    def volume(self):
        a, b, c = (self.v[self.f[:, k]] - self.v.mean(0) for k in range(3))
        return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)

    def closed(self):
        if self.shut is None:
            loose, many, twisted, _ = self.edges()
            self.shut = loose == 0 and many == 0 and twisted == 0
        return self.shut

    def holds(self, p):
        """Whether a place is inside it: what most of three lines out from it say, each crossing the surface an odd
        number of times if it is. One line alone can graze an edge and be counted twice or not at all."""
        return sum(self._crossings(p, way) for way in WAYS) >= 2

    def _crossings(self, p, way):
        n, at = 0, Vector(p)
        for _ in range(64):
            h = self.bvh().ray_cast(at, way)
            if h[0] is None:
                return n % 2 == 1
            n += 1
            at = h[0] + way * 1e-5
        return False

    def sharp(self, cos=0.94):
        """Its edges that can be seen: where it turns, or stops. Each two corners."""
        e = np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]], self.f[:, [2, 0]]])
        k = np.tile(np.arange(len(self.f)), 3)
        s = np.sort(e, 1)
        order = np.lexsort((s[:, 1], s[:, 0]))
        s, k = s[order], k[order]
        new = np.ones(len(s), bool)
        new[1:] = (s[1:] != s[:-1]).any(1)
        first = np.nonzero(new)[0]
        count = np.diff(np.append(first, len(s)))
        two = first[count == 2]
        turn = np.einsum("ij,ij->i", self.n[k[two]], self.n[k[two + 1]])
        return np.concatenate([s[two[turn < cos]], s[first[count == 1]]])


def gather(objects, kinds=None, within=None):
    """Every part that's seen of the train. `kinds` names some by what they are; `within` is (lo, hi) of x, or None for all of it."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objects:
        if o.hide_render or o.type not in ("MESH", "CURVE") or o.name not in bpy.context.scene.objects:
            continue
        ev = o.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except RuntimeError:
            continue
        me.calc_loop_triangles()
        n, k = len(me.vertices), len(me.loop_triangles)
        if not n or not k:
            ev.to_mesh_clear()
            continue
        v = np.zeros(n * 3)
        me.vertices.foreach_get("co", v)
        m = np.array(o.matrix_world)
        v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        f, mi = np.zeros(k * 3, np.int64), np.zeros(k, np.int64)
        me.loop_triangles.foreach_get("vertices", f)
        me.loop_triangles.foreach_get("material_index", mi)
        names = [q.name if q else "" for q in me.materials]
        ev.to_mesh_clear()
        f = f.reshape(-1, 3)
        f = f[~np.isin(mi, [i for i, q in enumerate(names) if q in NOTHING])]
        if np.linalg.det(m[:3, :3]) < 0:
            f = f[:, ::-1]
        kind = (kinds or {}).get(o.name) or kind_of(o)
        if within is not None and kind != "frame":
            c = v[f].mean(1)[:, 0]
            if not ((c > within[0]) & (c < within[1])).any():
                continue
        used, inv = np.unique(f, return_inverse=True)
        w = v[used]
        # Corners in the same place are one corner. (The further along the train, the coarser its numbers.)
        _, first, back = np.unique(np.round(w, 5), axis=0, return_index=True, return_inverse=True)
        g = back.ravel()[inv.reshape(f.shape)]
        g = g[(g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 2] != g[:, 0])]
        if len(g):
            out.append(Thing(o.name, kind, w[first], g, o))
    return out


def _copy(t):
    if t.copy is None:
        me = bpy.data.meshes.new("check")
        me.from_pydata(t.v.tolist(), [], t.f.tolist())
        t.copy = bpy.data.objects.new("check", me)
        bpy.context.scene.collection.objects.link(t.copy)
    return t.copy


def shared(a, b):
    """How much two solids share, in cubic centimetres."""
    if len(b.f) < len(a.f):
        a, b = b, a
    x, y = _copy(a), _copy(b)
    m = x.modifiers.new("both", "BOOLEAN")
    m.operation, m.object, m.solver = "INTERSECT", y, "MANIFOLD"
    ev = x.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    vol = abs(bm.calc_volume()) * 1e6 if len(bm.faces) else 0.0
    bm.free()
    ev.to_mesh_clear()
    x.modifiers.remove(m)
    return vol


def _pairs(things, pad):
    """Each two things whose boxes come within pad of each other."""
    lo, hi = np.array([t.lo for t in things]), np.array([t.hi for t in things])
    for i in range(len(things)):
        for j in np.nonzero(((lo[i] - pad <= hi[i + 1 :]) & (lo[i + 1 :] - pad <= hi[i])).all(1))[0]:
            yield things[i], things[i + 1 + int(j)]


def _depth(t, into):
    """How far into a solid the surface of a thing goes, at most (m): over its corners and the middles of its faces."""
    p = np.concatenate([t.v, t.v[t.f].mean(1)])
    p = p[((p > into.lo) & (p < into.hi)).all(1)]
    p = p[:: max(1, len(p) // 3000)]
    deep, where = 0.0, None
    for q in p:
        if into.holds(q):
            d = into.bvh().find_nearest(Vector(q))[3]
            if d > deep:
                deep, where = d, q
    return deep, where


def _clipping(things, say):
    for a, b in _pairs(things, 5e-4):
        # Two faces in the same place flicker, whatever else is wrong.
        if _same(a, b, say):
            continue
        screw = (a.kind == "screw") != (b.kind == "screw")
        small, big = (a, b) if np.prod(a.hi - a.lo + 1e-6) < np.prod(b.hi - b.lo + 1e-6) else (b, a)
        pairs = a.bvh().overlap(b.bvh())
        if pairs and not screw:
            at = [(a.v[a.f[p]] if a.area[p] < b.area[q] else b.v[b.f[q]]).mean(0) for p, q in pairs[:400]]
            if not (a.closed() and b.closed()):
                say("clips", f"{a.name} goes through {b.name}, in {len(pairs)} places", a, b, at=at)
                continue
            # A car's body is too big to cut: how far into it the other goes is said instead.
            if big.kind == "frame" and len(big.f) > 20000:
                deep, where = max(_depth(small, big), _depth(big, small) if len(small.f) < 20000 else (0.0, None), key=lambda d: d[0])
                if deep > DEEP:
                    say("clips", f"{small.name} goes {deep * 1000:.1f} mm into {big.name}, at {where[0]:.2f}, {where[1]:.2f}, {where[2]:.2f}", a, b, at=at)
                    continue
            else:
                vol = shared(a, b)
                if vol > TOUCH:
                    say("clips", f"{a.name} goes into {b.name}: they share {vol:.1f} cubic cm", a, b, at=at)
                    continue
        if not pairs and big.closed() and (small.lo >= big.lo).all() and (small.hi <= big.hi).all() and big.holds(small.v[small.f[0]].mean(0)):
            say("clips", f"{small.name} is inside {big.name}", small, big, at=[small.v.mean(0)])


def _same(a, b, say):
    """Faces of two parts in the same place that face the same way, so that neither is in front."""
    lo, hi = np.maximum(a.lo, b.lo) - 5e-4, np.minimum(a.hi, b.hi) + 5e-4
    areas, at = [], []
    # Both ways: the middle of a big face is far from a little one that lies on it.
    for s, t in ((a, b), (b, a)):
        c = s.v[s.f].mean(1)
        area = 0.0
        for k in np.nonzero(((c >= lo) & (c <= hi)).all(1))[0][:6000]:
            h = t.bvh().find_nearest(Vector(c[k]), 2.5e-4)
            if h[0] is not None and abs(h[1].dot(Vector(s.n[k]))) > 0.98 and (h[1].dot(Vector(s.n[k])) > 0 or not s.closed() or not t.closed()):
                area += s.area[k]
                at.append(c[k])
        areas.append(area)
    if max(areas) > 1e-4:
        say("same", f"{a.name} and {b.name} have {max(areas) * 1e4:.0f} square cm in the same place", a, b, at=at[:200])
    return max(areas) > 1e-4


def _itself(t, say):
    if len(t.f) > 60000:
        return
    of = t.labels()[t.f[:, 0]]
    bits, through = [], []
    for i, j in t.bvh().overlap(t.bvh()):
        if i < j and not set(t.f[i].tolist()) & set(t.f[j].tolist()):
            (through if of[i] == of[j] else bits).append(t.v[t.f[i]].mean(0))
    if through:
        say("itself", f"{t.name} goes through itself, in {len(through)} places", t, at=through[:200])
    if bits:
        say("itself", f"{t.name}: its pieces go through each other, in {len(bits)} places", t, at=bits[:200])


def _nodes(things):
    """Each piece of every part, with some of its corners: hundreds of screws are looked at together."""
    nodes = []
    for t in things:
        ps = t.pieces()
        for p in ps if len(ps) <= 60 else [np.unique(t.f)]:
            w = t.v[p]
            nodes.append((t, w[:: max(1, len(w) // 200)], w.min(0), w.max(0), len(ps), p))
    return nodes


def _floating(things, nodes, say):
    """Whether each piece is held: by what's fixed to what's fixed to a car's body."""
    up = list(range(len(nodes)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    lo, hi = np.array([q[2] for q in nodes]), np.array([q[3] for q in nodes])
    for i in range(len(nodes)):
        for j in np.nonzero(((lo[i] - HELD <= hi) & (lo - HELD <= hi[i])).all(1))[0]:
            j = int(j)
            if j <= i or root(i) == root(j):
                continue
            a, b = nodes[i], nodes[j]
            if a[0] is b[0]:
                tree = a[0].piece_bvh(b[5])
                near = np.sqrt(((a[1][:, None] - b[1][None]) ** 2).sum(2)).min() < HELD or any(tree.find_nearest(Vector(w), HELD)[0] is not None for w in a[1])
            else:
                # Corners near the other, or faces that meet: two big faces can touch where neither has a corner.
                near = any(b[0].bvh().find_nearest(Vector(w), HELD)[0] is not None for w in a[1]) or any(a[0].bvh().find_nearest(Vector(w), HELD)[0] is not None for w in b[1]) or bool(a[0].bvh().overlap(b[0].bvh()))
            if near:
                up[root(i)] = root(j)
    held = {root(i) for i, q in enumerate(nodes) if q[0].kind == "frame"}
    loose = {}
    for i, q in enumerate(nodes):
        if held and root(i) not in held:
            loose.setdefault(q[0], []).append(q)
    for t, qs in loose.items():
        where = ", ".join(f"{x:.2f}" for x in qs[0][1].mean(0))
        say("floats", (f"nothing holds {t.name}" if len(qs) == qs[0][4] or qs[0][4] > 60 else f"nothing holds {len(qs)} of {t.name}'s {qs[0][4]} pieces") + f", at {where}", t, at=[q[1].mean(0) for q in qs])


def _ends(things, nodes, say):
    """A pipe, a cable or a rail runs from something to something: each of its ends has to meet a part that isn't itself."""
    for t, _, lo, hi, n, p in nodes:
        if t.kind not in ("rod", "line") or t.o.get("free end") or n > 60:
            continue
        w = t.v[p]
        if len(w) < 8:
            continue
        c = w.mean(0)
        val, vec = np.linalg.eigh(np.cov((w - c).T))
        axis = vec[:, 2]
        along = (w - c) @ axis
        across = np.sqrt(max(val[1], 1e-12)) * 2
        length = along.max() - along.min()
        # Only what's long and thin.
        if length < 6 * across or length < 0.05:
            continue
        # How far each corner is from its line: a post or a foot of the same piece stands out from it.
        out = np.linalg.norm((w - c) - along[:, None] * axis[None], axis=1)
        usual = np.median(out)
        for end, sign in ((along.min(), 1), (along.max(), -1)):
            tip = w[np.abs(along - end) < max(across * 1.5, 0.004)]
            # Or a post of the same piece, near its end, that stands out from its line to what holds it.
            post = w[(np.abs(along - end) < max(across * 3, 0.03)) & (out > usual + 0.005)]
            tip = np.concatenate([tip, post]) if len(post) else tip
            others = [u for u in things if u is not t and (u.lo - MEETS < tip.max(0)).all() and (tip.min(0) < u.hi + MEETS).all()]
            own = [q for q in nodes if q[0] is t and q[5] is not p]
            met = any(u.bvh().find_nearest(Vector(q), MEETS)[0] is not None for u in others for q in tip[:: max(1, len(tip) // 24)])
            met = met or any(t.piece_bvh(q[5]).find_nearest(Vector(c), MEETS)[0] is not None for q in own for c in tip[:: max(1, len(tip) // 24)])
            if not met:
                say("ends", f"{t.name} ends in the air, at {', '.join(f'{x:.2f}' for x in tip.mean(0))}", t, at=[tip.mean(0)])


def _jagged(t, say):
    """Edges that go in and out like a saw's, and curves that are all corners."""
    v = t.v
    near = {}
    sharp = t.sharp()
    if len(sharp) > 40000:
        return
    for a, b in sharp.tolist():
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    teeth, corners = {}, {}
    for a, b in sharp.tolist():
        y = v[b] - v[a]
        ly = np.linalg.norm(y)
        if not 0.002 < ly or len(near[a]) > 5 or len(near[b]) > 5:
            continue
        tooth = corner = False
        for p in near[a]:
            for q in near[b]:
                if p == b or q == a or p == q:
                    continue
                x, z = v[a] - v[p], v[q] - v[b]
                lx, lz = np.linalg.norm(x), np.linalg.norm(z)
                if min(lx, lz) < 1e-6:
                    continue
                c, d = np.cross(x, y), np.cross(y, z)
                lc, ld = np.linalg.norm(c), np.linalg.norm(d)
                # The way on, in the same plane: not round a corner, along another of its sides.
                if min(lc, ld) < 1e-12 or abs(c @ z) > 0.3 * lc * lz or abs(c @ d) < 0.9 * lc * ld:
                    continue
                sx, sz = lc / (lx * ly), ld / (lz * ly)
                tx, tz = math.atan2(sx, x @ y / (lx * ly)), math.atan2(sz, z @ y / (lz * ly))
                # It turns one way, and straight back the other, and by enough to be seen.
                tooth |= c @ d < 0 and min(tx, tz) > 0.42 and ly < 0.08 and ly * min(sx, sz) > 0.0025
                # It turns the same way at both ends, a little: it's meant to be round.
                corner |= c @ d > 0 and 0.12 < min(tx, tz) and max(tx, tz) < 0.85 and 0.5 < tx / tz < 2 and ly * (tx + tz) / 16 > 0.0025
        if tooth:
            teeth[(a, b)] = (v[a] + v[b]) / 2
        if corner:
            corners[(a, b)] = (v[a] + v[b]) / 2
    # A step in an edge is one tooth. A saw has one after another.
    at = {}
    for a, b in teeth:
        at.setdefault(a, set()).add((a, b))
        at.setdefault(b, set()).add((a, b))
    left, saws = set(teeth), []
    while left:
        todo, got = [left.pop()], []
        while todo:
            e = todo.pop()
            got.append(e)
            for w in e:
                for o in at[w]:
                    if o in left:
                        left.discard(o)
                        todo.append(o)
        if len(got) >= 3:
            saws += got
    if saws:
        say("jagged", f"{t.name} has an edge like a saw's: {len(saws)} teeth", t, at=[teeth[e] for e in saws])
    if len(corners) >= 3:
        say("jagged", f"{t.name} is round, and has corners: {len(corners)} of them", t, at=list(corners.values()))


def _aimed(t, say):
    """A lamp's dish is round: its axis is the way it looks, along the train."""
    if t.kind != "lamp" or not re.search(r"head|reflector|dish", t.name.lower()):
        return
    for p in t.pieces():
        w = t.v[p]
        if len(w) < 24:
            continue
        val, vec = np.linalg.eigh(np.cov((w - w.mean(0)).T))
        # Two alike, and one that's different.
        k = 0 if val[2] - val[1] < val[1] - val[0] else 2
        a, b = [val[i] for i in range(3) if i != k]
        if abs(a - b) > 0.2 * max(a, b):
            continue
        off = math.degrees(math.acos(min(1.0, abs(vec[0, k]))))
        if off > 10:
            say("aim", f"{t.name} looks {off:.0f} degrees away from where the train goes", t, at=[w.mean(0)])


def _sides(things, say):
    """What's on one side has to be on the other: a part that's the same size, in the same place, or the rest of itself. The train's centre line is y = 0."""
    size = 0.012
    allv = np.concatenate([t.v for t in things])
    cells = set(map(tuple, np.unique(np.floor(allv / size).astype(int), axis=0)))
    for t in things:
        if t.kind in ("frame", "decal") or t.o.get("one side"):
            continue
        lo, hi = np.array([t.lo[0], -t.hi[1], t.lo[2]]), np.array([t.hi[0], -t.lo[1], t.hi[2]])
        if not any(np.abs(np.concatenate([u.lo - lo, u.hi - hi])).max() < 0.006 and u.kind == t.kind for u in things):
            say("sides", f"{t.name} has nothing like it on the other side", t, at=[t.v.mean(0)])
            continue
        w = t.v[np.abs(t.v[:, 1]) > 0.02]
        w = w[:: max(1, len(w) // 300)]
        lost = [p for p in w if not any((c[0] + i, c[1] + j, c[2] + k) in cells for c in [np.floor(p * [1, -1, 1] / size).astype(int)] for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1))]
        if len(lost) > max(3, 0.2 * len(w)):
            say("sides", f"{t.name} isn't the same shape on the other side", t, at=lost)


def run(things, only=None):
    """Everything that's wrong: each (what sort, what's said of it, the things to blame), and where each is."""
    import time
    bad, marks = [], {}
    want = set(only or ORDER)
    t0 = [time.time()]

    def lap(what):
        print(f"assembly: {what} in {time.time() - t0[0]:.0f} s", flush=True)
        t0[0] = time.time()

    def say(sort, text, *who, at=()):
        if sort in want:
            bad.append((sort, text, who))
            marks.setdefault(sort, []).extend(at)

    for t in things:
        loose, many, twisted, n = t.edges()
        if loose:
            say("open", f"{t.name} isn't a solid: {loose} of its {n} edges have nothing on the other side", t)
        elif many:
            say("open", f"{t.name}: {many} of its edges join more than two faces", t)
        elif twisted:
            say("open", f"{t.name}: some of its faces are inside out", t)
        elif t.volume() <= 0:
            say("open", f"{t.name} is inside out", t)
    lap("solids")
    if want & {"clips", "same"}:
        _clipping(things, say)
        lap("clips")
    for t in things:
        if "itself" in want and t.kind != "frame":
            _itself(t, say)
        if "jagged" in want and t.kind != "frame":
            _jagged(t, say)
        _aimed(t, say)
    lap("itself, jagged, aim")
    if want & {"floats", "ends"}:
        nodes = _nodes(things)
        _floating(things, nodes, say)
        _ends(things, nodes, say)
        lap("floats, ends")
    if "sides" in want:
        _sides(things, say)
        lap("sides")
    for t in things:
        if t.copy is not None:
            bpy.data.objects.remove(t.copy, do_unlink=True)
            t.copy = None
    return bad, marks


def balls(places, r=0.012, name="marks"):
    """A red ball at each place, to be seen in a grey render."""
    from mathutils import Matrix
    if not len(places):
        return None
    m = bpy.data.materials.new("assembly marks")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.8, 0.01, 0.01, 1)
    bsdf.inputs["Emission Color"].default_value = (0.8, 0.01, 0.01, 1)
    bsdf.inputs["Emission Strength"].default_value = 1.0
    bm = bmesh.new()
    for q in {tuple(np.round(np.asarray(p) / (r * 2)).astype(int)): p for p in places}.values():
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(tuple(float(c) for c in q)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o
