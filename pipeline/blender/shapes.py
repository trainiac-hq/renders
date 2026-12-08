"""Solids for what's fixed to a train's outside: bars, plates that lie on it, and
rubber round its openings. Each is closed, and stops just short of what it's on."""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

from solid import evened

# How far off what it's fixed to a part stops: too little to see, and more than rounding moves it.
CLEAR = 0.0005
# What's round here turns 15 degrees at a time, and what turns more than this has a corner.
CORNER = math.radians(21)


def made(name, verts, faces, materials, which=None):
    """An object of a closed mesh; `which` says which of the materials each face is of."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for m in materials:
        me.materials.append(m)
    if which is not None:
        me.polygons.foreach_set("material_index", which)
    bm = bmesh.new()
    bm.from_mesh(me)
    return _of(name, bm, me)


def _of(name, bm, me):
    """An object of a closed mesh that's still being worked on."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return evened(obj, CORNER)


def caster(near, past=0.0):
    """A function that says what's first met from a place, going one way: where, and how that faces. It looks in search trees
    built once, of the meshes that are `near`: scene.ray_cast builds its own on every call, which took half an hour for
    a front logo of a thousand points. It goes past what's narrower than `past` and stands clear of what's behind it, as a wiper does."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    trees = []
    for o in bpy.context.scene.objects:
        # Not the solids that cut the openings: they reach ahead of the face.
        if o.type == "MESH" and not o.hide_render and near(o):
            inverse = o.matrix_world.inverted()
            trees.append((BVHTree.FromObject(o, depsgraph), o.matrix_world, inverse, inverse.to_3x3(), inverse.transposed().to_3x3()))

    def met(start, way, among):
        best = None
        for of in among:
            tree, matrix, inverse, turned, normals = of
            at, normal, _, _ = tree.ray_cast(inverse @ start, turned @ way, 10.0)
            if at is not None:
                at = matrix @ at
                if best is None or (at - start).length < (best[0] - start).length:
                    best = at, (normals @ normal).normalized(), of
        return best

    def narrow(middle, way, of):
        a = way.orthogonal().normalized()
        b = way.cross(a)
        for t in (math.pi * k / 6 for k in range(6)):
            q = a * math.cos(t) + b * math.sin(t)
            ends = [met(middle, to, [of]) for to in (q, -q)]
            if all(ends) and sum((e[0] - middle).length for e in ends) < past:
                return True
        return False

    def cast(start, way):
        got = met(start, way, trees)
        while past and got:
            back = met(got[0] + way * 1e-4, way, [got[2]])
            behind = back and met(back[0] + way * 1e-4, way, trees)
            if not behind or (behind[0] - back[0]).length < 0.003 or not narrow((got[0] + back[0]) / 2, way, got[2]):
                break
            got = behind
        return got and got[:2]

    return cast


def first_x(obj):
    """How far back along the train an object starts."""
    return min((obj.matrix_world @ Vector(c)).x for c in obj.bound_box)


def apart(points, faces, by):
    """The faces of a flat mesh, with a corner of its own for each where two of them only touch at one: `points` gains those, `by` from where they were. And what each that it gained was."""
    at = {}
    for k, f in enumerate(faces):
        for v in f:
            at.setdefault(v, []).append(k)
    out, was = [list(f) for f in faces], []
    for v, mine in at.items():
        groups = []
        for k in mine:
            ends = {w for w in faces[k] if w != v}
            joined = [g for g in groups if g[0] & ends]
            groups = [g for g in groups if g not in joined] + [(ends.union(*(g[0] for g in joined)), [k, *(n for g in joined for n in g[1])])]
        for ends, ks in groups[1:]:
            way = sum((Vector(points[w]) for w in ends), Vector((0, 0))) / len(ends) - Vector(points[v])
            was.append(v)
            for k in ks:
                out[k][out[k].index(v)] = len(points)
            points.append(tuple(Vector(points[v]) + way.normalized() * by))
    return [tuple(f) for f in out], was


# --- Lines -----------------------------------------------------------------------------------


def bent(points, radius, step=15.0):
    """A line of points with each of its corners bent round."""
    pts = [Vector(q) for q in points]
    out, last = [pts[0]], len(pts) - 2
    for i, (a, c, b) in enumerate(zip(pts, pts[1:], pts[2:]), 1):
        back, on = a - c, b - c
        turn = math.pi - back.angle(on)
        if math.degrees(turn) < 3:
            out.append(c)
            continue
        # A bend takes half of the straight before it and after it, or most of the line's end.
        d = min(radius * math.tan(turn / 2), back.length * (0.75 if i == 1 else 0.49), on.length * (0.75 if i == last else 0.49))
        back, on = back.normalized(), on.normalized()
        middle = c + (back + on).normalized() * math.hypot(d, d / math.tan(turn / 2))
        s, e = c + back * d - middle, c + on * d - middle
        n = max(2, math.ceil(math.degrees(turn) / step))
        out += [middle + s.slerp(e, k / n).normalized() * s.length for k in range(n + 1)]
    return out + [pts[-1]]


def rounded(pts, radius, step=12.0):
    """A closed line with each of its corners cut back to an arc, less of one where its sides are short."""
    pts, out = [Vector(q[:2]) for q in pts], []
    for a, c, b in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        back, on = a - c, b - c
        turn = math.pi - back.angle(on, math.pi)
        d = min(radius * math.tan(turn / 2), back.length * 0.45, on.length * 0.45)
        if math.degrees(turn) < 3 or d < 1e-5:
            out.append(tuple(c))
            continue
        s, e = c + back.normalized() * d, c + on.normalized() * d
        middle = c + (back.normalized() + on.normalized()).normalized() * math.hypot(d, d / math.tan(turn / 2))
        n, first = max(1, math.ceil(math.degrees(turn) / step)), math.atan2(*(s - middle).yx)
        sweep = (math.atan2(*(e - middle).yx) - first + math.pi) % math.tau - math.pi
        out += [tuple(middle + Vector((math.cos(a), math.sin(a))) * (s - middle).length) for a in (first + sweep * k / n for k in range(n + 1))]
    return out


def spaced(pts, reach=0.1, off=0.00015, pitch=0.005):
    """A closed line with as few points as keep it within `off` of where it was, none further than `reach` from the next or nearer than `pitch`."""
    pts = [Vector(q[:2]) for q in pts]
    ends = list(zip(pts, pts[1:] + pts[:1]))
    total = sum((b - a).length for a, b in ends)
    n = max(8, int(total / pitch))
    even, past = [], 0.0
    for a, b in ends:
        long = (b - a).length
        while len(even) < n and total * len(even) / n < past + long:
            even.append(a.lerp(b, (total * len(even) / n - past) / long))
        past += long
    even.append(even[0])
    kept, at, most = [], 0, max(1, int(reach / (total / n)))
    while at < len(even) - 1:
        kept.append(tuple(even[at]))
        to = at + 1
        while to < min(len(even) - 1, at + most) and all(_from_line(even[k], even[at], even[to + 1]) < off for k in range(at + 1, to + 1)):
            to += 1
        at = to
    return kept


def _from_line(p, a, b):
    d = b - a
    t = max(0.0, min(1.0, (p - a).dot(d) / (d.length_squared or 1)))
    return (p - a - d * t).length


def within(points, line):
    """Which of some places are inside a closed line."""
    out, a = np.zeros(len(points), bool), np.array([q[:2] for q in line], float)
    b = np.roll(a, -1, 0)
    rise = np.where(b[:, 1] == a[:, 1], 1.0, b[:, 1] - a[:, 1])
    near = np.nonzero(((points >= a.min(0)) & (points <= a.max(0))).all(1))[0]
    for some in np.array_split(near, max(1, math.ceil(len(near) / 500))):
        x, y = points[some].T[..., None]
        out[some] = (((a[:, 1] > y) != (b[:, 1] > y)) & (x < a[:, 0] + (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / rise)).sum(1) % 2 == 1
    return out


def loosened(pts, radius):
    """A closed line whose corners are no tighter than a radius, for a groove to be cut along it. A sharp one's blunted."""
    n = max(12, int(sum(math.dist(pts[i - 1], q) for i, q in enumerate(pts)) / (radius / 6)))
    even = np.array(_even(pts, n))
    for _ in range(1000):
        before, after = np.roll(even, 1, 0), np.roll(even, -1, 0)
        a, b = even - before, after - even
        turn = np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)))
        tight = (np.linalg.norm(a, axis=1) + np.linalg.norm(b, axis=1)) / 2 < radius * turn
        if not tight.any():
            break
        tight |= np.roll(tight, 1) | np.roll(tight, -1)
        even[tight] = (even[tight] + (before[tight] + after[tight]) / 2) / 2
    return [tuple(q) for q in even.tolist()]


def _even(pts, n):
    """So many points evenly along a closed line."""
    ends = np.array([q[:2] for q in pts] + [pts[0][:2]], float)
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ends, axis=0), axis=1))])
    at = along[-1] * np.arange(n) / n
    return np.stack([np.interp(at, along, ends[:, k]) for k in (0, 1)], axis=1).tolist()


def tightest(pts):
    """The radius of the tightest corner that a closed line has."""
    even = [Vector(q) for q in spaced(pts, 0.005)]
    n = len(even)
    turns = [(even[i] - even[i - 2]).angle(even[(i + 2) % n] - even[i], 0.0) for i in range(n)]
    return min((even[i] - even[i - 2]).length / max(turn, 1e-6) for i, turn in enumerate(turns))


def moved(pts, d):
    """A closed line moved out by `d`, or in by less than nothing: point by point, so that two of them can be joined."""
    n = len(pts)
    sign = 1 if sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(n)) > 0 else -1
    out = []
    for i in range(n):
        p, c, q = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        a, b = (c - p).normalized(), (q - c).normalized()
        a, b = Vector((a.y, -a.x)) * sign, Vector((b.y, -b.x)) * sign
        way = (a + b).normalized()
        out.append(tuple(c + way * (d / max(0.5, a.dot(way)))))
    return out


def shrunk(pts, d):
    """A closed line drawn in towards its middle by `d` at its sides, top and foot: further than `moved` can where its corners are tight."""
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    cx, cy, w, h = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2
    return [(cx + (x - cx) * (1 - d / w), cy + (y - cy) * (1 - d / h)) for x, y in pts]


def width_at(pts, y):
    """Where a closed line is at a height: its furthest to each side."""
    ends = [(a, b) for a, b in zip(pts, pts[1:] + pts[:1]) if (a[1] <= y) != (b[1] <= y)]
    xs = [a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in ends]
    return min(xs), max(xs)


# --- Solids ------------------------------------------------------------------------------------


def bar(name, path, radius, material, sides=24, start=None, end=None, across=None, domed=False):
    """A bar along a line of points: round, or `radius` is how wide it is (the way `across` points) and how deep. `start` and `end` move the points round its ends, to lie on what it's fixed to; `domed` rounds them."""
    path = [Vector(q) for q in path]
    wide, deep = radius if isinstance(radius, tuple) else (radius, radius)
    ways = [(b - a).normalized() for a, b in zip(path, path[1:])]
    ways = [ways[0], *((a + b).normalized() for a, b in zip(ways, ways[1:])), ways[-1]]
    stops = [(at, way, 1.0) for at, way in zip(path, ways)]
    if domed:
        # Each end is a quarter turn drawn in, and no longer than the bar was.
        turns = [math.radians(15 * k) for k in range(1, 6)]
        dome = lambda at, way: [(at + way * deep * 0.5 * (math.sin(a) - 1), way, math.cos(a)) for a in turns]
        stops[0], stops[-1] = (path[0] + ways[0] * deep * 0.5, ways[0], 1.0), (path[-1] - ways[-1] * deep * 0.5, ways[-1], 1.0)
        stops = [(at, -way, k) for at, way, k in reversed(dome(path[0], -ways[0]))] + stops + dome(path[-1], ways[-1])
    across = Vector(across) if across else ways[0].orthogonal()
    verts = []
    for at, way, k in stops:
        across = (across - way * across.dot(way)).normalized()
        up = way.cross(across)
        verts += [at + (across * wide * math.cos(a) + up * deep * math.sin(a)) * k for a in (math.tau * i / sides for i in range(sides))]
    last = len(verts) - sides
    for i in range(sides):
        verts[i] = start(verts[i]) if start else verts[i]
        verts[last + i] = end(verts[last + i]) if end else verts[last + i]
    faces = [(r + i, r + (i + 1) % sides, r + sides + (i + 1) % sides, r + sides + i) for r in range(0, last, sides) for i in range(sides)]
    faces += [tuple(range(sides))[::-1], tuple(range(last, last + sides))]
    return made(name, verts, faces, [material])


def plate(name, grid, place, over, under, material, ease=0.0):
    """A plate on a surface. `grid` gives rows of points over it, drawn in from its edge by so much; its face is `over` metres in from the surface (out of it, where that's less than nothing) and its back `under`. `ease` rounds the edge of its face."""
    turns = [math.radians(15 * k) for k in range(7)] if ease else [math.pi / 2]
    levels = [(0.0, under)] + [(ease * (1 - math.cos(a)), over + ease * (1 - math.sin(a))) for a in turns]
    rows = grid(0.0)
    h, w = len(rows), len(rows[0])
    edge = [k for k in range(w)] + [i * w + w - 1 for i in range(1, h - 1)] + [(h - 1) * w + k for k in reversed(range(w))] + [i * w for i in range(h - 2, 0, -1)]
    layers = [[place(q, t) for row in grid(d) for q in row] for d, t in levels]
    verts = layers[0] + [layer[i] for layer in layers[1:-1] for i in edge] + layers[-1]
    top = len(verts) - h * w
    cap = [(i * w + k, i * w + k + 1, (i + 1) * w + k + 1, (i + 1) * w + k) for i in range(h - 1) for k in range(w - 1)]
    faces = cap + [tuple(top + v for v in f) for f in cap]
    m = len(edge)
    loops = [edge] + [[h * w + j * m + i for i in range(m)] for j in range(len(layers) - 2)] + [[top + i for i in edge]]
    faces += [(a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]) for a, b in zip(loops, loops[1:]) for i in range(m)]
    return made(name, verts, faces, [material])


def oblong(x0, x1, y0, y1, across=2, up=None):
    """The grid of an upright oblong, for `plate`."""
    up = up or max(2, round((y1 - y0) / 0.012))
    return lambda d: [[(x0 + d + (x1 - x0 - 2 * d) * i / across, y0 + d + (y1 - y0 - 2 * d) * j / up) for i in range(across + 1)] for j in range(up + 1)]


def ring(name, loops, material):
    """What goes all the way round something: closed lines of as many points each, joined one to the next and the last to the first."""
    n, m = len(loops[0]), len(loops)
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) % m * n + (i + 1) % n, (k + 1) % m * n + i) for k in range(m) for i in range(n)]
    return made(name, [v for loop in loops for v in loop], faces, [material])


def lofted(name, loops, material):
    """A solid through closed lines of as many points each, one after the other, its two ends filled in."""
    n, m = len(loops[0]), len(loops)
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(m - 1) for i in range(n)]
    faces += [tuple(range(n))[::-1], tuple(range((m - 1) * n, m * n))]
    return made(name, [v for loop in loops for v in loop], faces, [material])


def block(name, x0, x1, y0, y1, z0, z1, material, ease=0.012):
    """A box with rounded edges."""
    (x0, x1), (y0, y1), (z0, z1) = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = (x0 + (v.co.x + 0.5) * (x1 - x0), y0 + (v.co.y + 0.5) * (y1 - y0), z0 + (v.co.z + 0.5) * (z1 - z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _eased(name, bm, min(ease, (x1 - x0) / 2.1, (y1 - y0) / 2.1, (z1 - z0) / 2.1), material)


def _eased(name, bm, by, material, over=35):
    """An object of a closed mesh with its edges rounded that turn by `over` so many degrees, if it's by enough to see: in steps small enough to be round. It keeps what it was before that, for cutting others with (fitted.py)."""
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > math.radians(over)]
    plain = bpy.data.meshes.new(f"{name} plain")
    bm.to_mesh(plain)
    if by >= 0.004 and edges:
        turns = [(math.degrees(e.calc_face_angle()), e.calc_length()) for e in edges]
        # Steps of about three degrees would be taken for flats (kit/check.py).
        least = max(7, math.ceil(max(turns)[0] / 16))
        steps = min(range(least, least + 12), key=lambda n: sum(q for t, q in turns if 2.9 < t / n < 3.7))
        bmesh.ops.bevel(bm, geom=edges, offset=by, offset_type="OFFSET", segments=steps, profile=0.5, affect="EDGES", clamp_overlap=True)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    me = bpy.data.meshes.new(name)
    me.materials.append(material)
    obj = _of(name, bm, me)
    obj["plain"] = plain
    return obj


def carried(name, loops, material, ease=0.0):
    """A solid between two closed lines of as many points each, its edges rounded."""
    n, bm = len(loops[0]), bmesh.new()
    near, far = ([bm.verts.new(v) for v in loop] for loop in loops)
    for f in (near[::-1], far, *((near[i], near[(i + 1) % n], far[(i + 1) % n], far[i]) for i in range(n))):
        bm.faces.new(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _eased(name, bm, ease, material)


def framed(name, near, far, material, ease=0.0):
    """As `carried` makes, with a hole through it: each end is its outline and the hole's."""
    bm = bmesh.new()
    ends = [[[bm.verts.new(v) for v in loop] for loop in end] for end in (near, far)]
    for a, b in zip(*ends):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    # In triangles that are between the two.
    places = np.array([v for loop in near for v in loop], float)
    places = np.delete(places, np.ptp(places, axis=0).argmin(), axis=1)
    rims = np.split(places, [len(near[0])])
    sides = [(k + i, k + (i + 1) % len(rim)) for k, rim in zip((0, len(rims[0])), rims) for i in range(len(rim))]
    _, _, three, was, *_ = delaunay_2d_cdt([Vector(q) for q in places], sides, [], 0, 1e-9)
    three = np.array([[was[i][0] for i in t] for t in three])
    middles = places[three].mean(1)
    three = three[within(middles, rims[0]) & ~within(middles, rims[1])].tolist()
    for end in ends:
        flat = [v for loop in end for v in loop]
        for t in three:
            bm.faces.new([flat[i] for i in t])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _eased(name, bm, ease, material)


def stretched(name, points, material, ease=0.0):
    """The solid stretched round some points, its edges rounded."""
    bm = bmesh.new()
    for q in points:
        bm.verts.new(q)
    got = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in got["geom_interior"] if isinstance(v, bmesh.types.BMVert)], context="VERTS")
    if ease:
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # All the edges of something with few of them: it's made of flats, and isn't something round.
    return _eased(name, bm, ease, material, 2.5 if len(points) <= 24 else 35)


def rounded_bar(name, start, end, radius, material, ease=0.0, sides=48):
    """A round bar between two places, the edges of its ends rounded."""
    start, end = Vector(start), Vector(end)
    way = (end - start).normalized()
    across = way.orthogonal().normalized()
    up, turns = way.cross(across), [math.radians(15 * k) for k in range(7)] if ease else [0.0]
    stops = [(start + way * ease * (1 - math.sin(a)), radius - ease * (1 - math.cos(a))) for a in reversed(turns)] + [(end - way * ease * (1 - math.sin(a)), radius - ease * (1 - math.cos(a))) for a in turns]
    loops = [[at + (across * math.cos(a) + up * math.sin(a)) * r for a in (math.tau * i / sides for i in range(sides))] for at, r in stops]
    return lofted(name, loops, material)
