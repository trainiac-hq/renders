"""Fittings a class places one by one (model/types.ts Part): steps, sole
bars, handrails, equipment cases, lamps on brackets; and the valance under a
cab's face."""

import functools
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import convex_hull_2d
from mathutils.kdtree import KDTree

import fitted
import forms
from forms import mirrored
from body import NOSE_AT, WHOLE, box, cut_out, face_x, link, mesh_from, on_skin, rows_of, skin
from built import flush, ragged, squared, train
from common import FEATURES, H, SCENE, nose_x_clamped, per_view, report
from materials import emissive, srgb
from shapes import CLEAR, CORNER, bar, bent, block, carried, framed, lofted, plate, ring, rounded as rounded_line, rounded_bar, stretched
from solid import Shape, evened, faults, fit, shared, volume, weld
from under import wells


def material(p, colour):
    named = {"under": p.under, "black": p.black, "rubber": p.rubber, "metal": p.metal, "bright": p.steel_bright, "glass": p.glass, "pane": p.pane, "body": p.body, "steel": p.steel, "clear": p.cover}
    if colour == "lit":
        return lit()
    if colour in named:
        return named[colour]
    if colour.startswith("glow:"):
        return glow(*colour.split(":")[1:])
    return p.named(colour if colour.startswith(("matte:", "cab:", "satin:")) else f"paint:{colour}")


@functools.cache
def glow(colour, strength):
    return emissive(f"glow {colour} {strength}", srgb(colour), float(strength))


@functools.cache
def lit():
    """A strip of white light, switched on."""
    return emissive("lit strip", (0.93, 0.96, 1.0, 1), 1.1)


def arcs(line, deep=0.0):
    """A closed outline whose curves are drawn in too few steps, with more of them, where they'd look like corners or (on something `deep`) like flats: three or more sides in a row that are about as long as each other and turn about as much are taken for an arc, or two that round off a corner."""
    P = np.array([q[:2] for q in line], float)
    n, plain = len(P), [tuple(q) for q in line]
    way = np.roll(P, -1, 0) - P
    long = np.hypot(*way.T)
    if n < 5 or long.min() < 1e-7:
        return plain
    a, b = np.roll(way, 1, 0), way
    # How much it turns at each place, from the side before it to the side after.
    turn = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))
    alike = lambda p, q: max(p, q) < 1.35 * min(p, q)
    # A side that would look like a corner (kit/check.py `_jagged`).
    ends = [(abs(turn[k]), abs(turn[(k + 1) % n])) for k in range(n)]
    corner = [turn[k] * turn[(k + 1) % n] > 0 and 0.11 < min(q) and max(q) < 0.87 and max(q) < 2.1 * min(q) and long[k] * sum(q) / 16 > 0.0023 for k, q in enumerate(ends)]
    joins = [0.045 < abs(turn[k]) < 0.9 and alike(long[k - 1], long[k]) for k in range(n)]
    start = next((k for k in range(n) if not joins[k]), 0)
    out, at, k = [], start, start
    while k < start + n:
        m = k
        while m < k + n - 1 and joins[(m + 1) % n] and (m == k or np.sign(turn[(m + 1) % n]) == np.sign(turn[(k + 1) % n]) and alike(abs(turn[(m + 1) % n]), abs(turn[(k + 1) % n]))):
            m += 1
        pts = P[[j % n for j in range(k, m + 2)]]
        sharp = any(corner[j % n] for j in range(k - 1, m + 2))
        flat = deep * max(long[j % n] for j in range(k, m + 1)) > 0.001
        # Two sides are an arc if they turn half as much from what's before them, and to what's after, as from one to the other.
        bend = m == k + 1 and all(0.35 < turn[j % n] / turn[(k + 1) % n] < 0.65 for j in (k, k + 2))
        centre, r, off = circle(pts) if (m - k >= 2 or bend) and (sharp or flat) else (None, 0, 1)
        if off < 0.02 * r + 0.0003 and r < 12:
            out += [tuple(P[j % n]) for j in range(at, k)] + [tuple(pts[0])]
            first, last = (math.atan2(*(q - centre)[::-1]) for q in (pts[0], pts[-1]))
            # Round the way that it turns, and all the way round if that's all there is of it.
            ahead = turn[[(j + 1) % n for j in range(k, m)]].sum() > 0
            sweep = math.tau * (1 if ahead else -1) if m - k == n - 1 else (last - first) % math.tau if ahead else -((first - last) % math.tau)
            steps = max(len(pts) - 1, math.ceil(abs(sweep) / math.radians(2.4 if flat else 5)))
            out += [tuple(centre + r * np.array([math.cos(q), math.sin(q)])) for q in (first + sweep * i / steps for i in range(1, steps))]
            at = m + 1
        k = m + 1
    out = alike_sides(plain, bowed(out + [tuple(P[j % n]) for j in range(at, start + n)] if out else plain))
    eased = blunted(out, deep)
    return eased if simple(eased) else out if simple(out) else plain


def bowed(line):
    """A closed outline with a curve in place of sides that would look like a round thing's corners: through where they meet, and on from what's straight."""
    P = np.array(line, float)
    n, way = len(P), np.roll(P, -1, 0) - P
    long, angle = np.hypot(*way.T), np.arctan2(way[:, 1], way[:, 0])
    if n < 5 or long.min() < 1e-7:
        return line
    # How much it turns at each place, from the side before it to the side after.
    turn = (angle - np.roll(angle, 1) + math.pi) % math.tau - math.pi
    ends = [(turn[k], turn[(k + 1) % n]) for k in range(n)]
    corner = [a * b > 0 and 0.11 < min(abs(a), abs(b)) and max(abs(a), abs(b)) < min(0.6, 2.1 * min(abs(a), abs(b))) and q * abs(a + b) / 16 > 0.0023 for (a, b), q in zip(ends, long)]
    straight = [q > 2.5 * max(long[k - 1], long[(k + 1) % n]) for k, q in enumerate(long)]
    bend = [abs(turn[k]) < 0.6 and (corner[k - 1] or corner[k]) for k in range(n)]
    out = []
    for k in range(n):
        out.append(tuple(P[k]))
        j = (k + 1) % n
        if straight[k] or not (bend[k] or bend[j]) or not (corner[k] or corner[k - 1] or corner[j]):
            continue
        # Which way it goes where it starts and where it stops: at each, between the two sides that meet there.
        there = []
        for at, a, b in ((k, (k - 1) % n, k), (j, k, j)):
            share = 1.0 if straight[b] else 0.0 if straight[a] else long[a] / (long[a] + long[b])
            there.append(angle[k] if not bend[at] else angle[a] + turn[at] * share)
        u, v = (long[k] * np.array([math.cos(q), math.sin(q)]) for q in there)
        fine = [(2 * t**3 - 3 * t**2 + 1) * P[k] + (t**3 - 2 * t**2 + t) * u + (3 * t**2 - 2 * t**3) * P[j] + (t**3 - t**2) * v for t in np.linspace(0, 1, 81)]
        # A place on it each time that it's turned by two degrees.
        ways = [math.atan2(*(b - a)[::-1]) for a, b in zip(fine, fine[1:])]
        last = ways[0]
        for at, way in zip(fine[1:-1], ways[1:]):
            if abs((way - last + math.pi) % math.tau - math.pi) > math.radians(2):
                out.append(tuple(at))
                last = way
    return out


def alike_sides(line, drawn):
    """A closed outline as it's `drawn`, the same on both sides of the middle if its own line is."""
    for k, flip in ((0, lambda q: (-q[0], q[1])), (1, lambda q: (q[0], -q[1]))):
        n, over = len(drawn), [q[k] > -1e-9 for q in drawn]
        starts = [i for i in range(n) if over[i] and not over[i - 1]]
        if len(starts) == 1 and all(min(math.dist(flip(p), q[:2]) for q in line) < 1e-4 for p in line):
            half = [drawn[i % n] for i in range(starts[0], starts[0] + sum(over))]
            return half + [flip(q) for q in reversed(half) if q[k] > 1e-9]
    return drawn


def blunted(line, deep):
    """A closed outline carried `deep`, with the corner taken off wherever two of its sides turn just enough to have an edge between them and too little to look like one: each would look flat, and the two like a curve that isn't round."""
    P, n, out = np.array(line, float), len(line), []
    for k in range(n):
        a, c, b = P[k - 1], P[k], P[(k + 1) % n]
        into, on = c - a, b - c
        li, lo = np.hypot(*into), np.hypot(*on)
        turn = abs(math.degrees(math.atan2(into[0] * on[1] - into[1] * on[0], into @ on))) if min(li, lo) > 1e-9 else 0.0
        if 20 < turn < 32 and min(li, lo) * deep > 0.0008:
            by = min(0.004, 0.4 * li), min(0.004, 0.4 * lo)
            out += [tuple(c - into / li * by[0]), tuple(c + on / lo * by[1])]
        else:
            out.append(tuple(c))
    return out


def simple(line):
    """Whether a closed outline doesn't cross itself."""
    P = np.array(line)
    n = len(P)
    a, d = P, np.roll(P, -1, 0) - P
    i, j = np.triu_indices(n, 2)
    keep = (i > 0) | (j < n - 1)
    i, j = i[keep], j[keep]
    cross = lambda p, q: p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]
    denom = cross(d[i], d[j])
    with np.errstate(divide="ignore", invalid="ignore"):
        t, u = cross(a[j] - a[i], d[j]) / denom, cross(a[j] - a[i], d[i]) / denom
    return not ((np.abs(denom) > 1e-14) & (t > 1e-6) & (t < 1 - 1e-6) & (u > 1e-6) & (u < 1 - 1e-6)).any()


def circle(pts):
    """The circle nearest to some places, its middle and how big it is, and how far from it the furthest of them is."""
    sol, *_ = np.linalg.lstsq(np.column_stack([pts, np.ones(len(pts))]), -(pts**2).sum(1), rcond=None)
    centre = -sol[:2] / 2
    r = math.sqrt(max(1e-12, centre @ centre - sol[2]))
    return centre, r, np.abs(np.hypot(*(pts - centre).T) - r).max()


def holed(line):
    """The outline and the hole of something that's drawn as one line, which goes in along a slit, round the hole and out again; or nothing."""
    n, same = len(line), lambda i, j: math.dist(line[i % n], line[j % n]) < 1e-6
    for i in range(n):
        for j in range(i + 3, n - 3):
            if same(i, j) and same(j + 1, i - 1):
                return [[tuple(line[k % n]) for k in some] for some in (range(i, j), range(j + 1, i + n - 1))]


def prism(name, pts, axis, a, b, mat, radius=0.0, ease=0.0):
    """An outline carried along one axis (model/types.ts Part, `prism`), its axes the class data's own: x, y up, z across."""
    at = {"x": lambda q, t: (t, q[0], q[1]), "y": lambda q, t: (q[0], q[1], t), "z": lambda q, t: (q[0], t, q[1])}[axis]
    if rims := holed(pts):
        loops = [arcs(rim, abs(b - a)) for rim in rims]
        return framed(name, *([[[at(q, t) for q in rim] for rim in loops] for t in (a, b)]), mat, ease)
    line = rounded_line(pts, radius) if radius else arcs(pts, abs(b - a))
    make = lambda by: carried(name, [[at(q, t) for q in line] for t in (a, b)], mat, by)
    return tidy(ease, lambda: make(ease), lambda: forms.plate(name, line, a, b, mat, radius=ease, bevel=ease, axis={"x": "x", "y": "z", "z": "y"}[axis]), lambda: make(0.0))


# Other ways of making a part, for when it comes out wrong where it's cut to the rest of the train.
AGAIN = {}


def tidy(ease, *ways):
    """The first of some ways of making a part that doesn't come out ragged where its edges are eased, or the first of them if they all do."""
    made, rest = ways[0](), ways[1:]
    if ease >= 0.004 and ragged(Shape(made)):
        for k, way in enumerate(rest):
            other = way()
            if not ragged(Shape(other)):
                bpy.data.objects.remove(made, do_unlink=True)
                made, rest = other, rest[k + 1 :]
                break
            bpy.data.objects.remove(other, do_unlink=True)
    AGAIN[made] = rest
    return made


class Others:
    """The rest of a train, to find what's in a part's way."""

    def __init__(self, objects):
        self.shapes = [Shape(o) for o in objects if o.type == "MESH" and not o.hide_render]
        self.lo, self.hi = (np.array([getattr(s, k) for s in self.shapes]) for k in ("lo", "hi"))

    def near(self, shape, leave):
        """What a part goes into, or is inside."""
        among = np.nonzero(((shape.lo <= self.hi) & (self.lo <= shape.hi)).all(1))[0]
        return [s for s in (self.shapes[k] for k in among.tolist()) if s.obj not in leave and (shape.tree.overlap(s.tree) or s.holds(shape.v[0]) or shape.holds(s.v[0]))]

    def swap(self, old, new):
        """Puts a part where another was."""
        k, s = next(k for k, s in enumerate(self.shapes) if s.obj is old), Shape(new)
        self.shapes[k], self.lo[k], self.hi[k] = s, s.lo, s.hi


def wrong(objects, others, instead=()):
    """What's wrong with some parts: how many of their edges are torn, how many of their faces go through each other, how many other things they go into but those that they're `instead` of, and whether any's ragged."""
    torn = through = into = 0
    rough = False
    for obj in objects:
        edges, faces = faults(obj.data)
        shape = Shape(obj)
        torn, through, rough = torn + edges, through + faces, rough or ragged(shape)
        into += sum(shared(obj, s.obj) > 0.25 for s in others.near(shape, {*objects, *instead}))
        # One that's made again mustn't have a face where another has.
        rough = rough or bool(instead) and flush(shape, [s for s in others.shapes if s.obj not in instead])
    return torn, through, into, rough


def size(objects):
    """How big some parts are together."""
    return sum(abs(volume(s.v, s.f)) for s in map(Shape, objects))


RIGHT = (0, 0, 0, False)


def repaired(made, there, before):
    """Parts, with those that came out wrong fitted again to the rest another way, if that's better: as they were made (`before`), or as they could have been. One on each side is made the same way as the other."""
    lots, out = {}, []
    for obj in made:
        lots.setdefault(obj.name.split(".")[0], []).append(obj)
    others = Others([*there, *made])
    for name, lot in lots.items():
        least = wrong(lot, others) if name.startswith("part") else RIGHT
        best = lot
        ways = list(zip(*([_as_was(o, before[o]), *AGAIN.get(o, ())] for o in lot))) if least != RIGHT else []
        # In the end with square room made for the rest, if most of it's left.
        for square, way in [(k, way) for k in (False, True) for way in ways]:
            some = []
            for obj, make in zip(lot, way):
                other = make()
                other.location += obj.location
                # Where it stands is in its mesh from here on, and what it was before its edges were rounded is there too.
                other.data.transform(other.matrix_basis)
                if "plain" in other:
                    other["plain"] = other["plain"].copy()
                    other["plain"].transform(other.matrix_basis)
                other.matrix_basis = Matrix()
                near = [q.obj for q in others.near(Shape(other), set(lot))]
                some.append((squared(other, near) if square else fit(other, *near)) if near else other)
            now = wrong(some, others, lot) if all(some) and (not square or size(some) > 0.6 * size(lot)) else None
            if os.environ.get("TRAIN_SOLIDS"):
                print("REPAIR", name, "was", least, "square" if square else "way", ways.index(way), "now", now, [round(size([o]) / size([q]), 3) if o else None for o, q in zip(some, lot)])
            if now and now < least:
                for o in best if best is not lot else ():
                    bpy.data.objects.remove(o, do_unlink=True)
                best, least = some, now
            else:
                for o in some:
                    if o:
                        bpy.data.objects.remove(o, do_unlink=True)
            if least == RIGHT:
                break
        if best is not lot:
            for old, new in zip(lot, best):
                for key in old.keys():
                    if key not in new:
                        new[key] = old[key]
                name = old.name
                others.swap(old, new)
                bpy.data.objects.remove(old, do_unlink=True)
                new.name = name
        out += best
    return out


def alike(made):
    """Parts, where one on each side came out differently made the same: as the near one is, the side that's seen, unless only the other one's right."""
    lots, out = {}, []
    for obj in made:
        lots.setdefault(obj.name.split(".")[0], []).append(obj)
    for lot in lots.values():
        if len(lot) != 2 or any(o.get("one side") for o in lot):
            out += lot
            continue
        near, far = sorted(lot, key=lambda o: Shape(o).v[:, 1].mean())
        a, b = Shape(near), Shape(far)
        if a.v[:, 1].mean() * b.v[:, 1].mean() >= 0 or faults(near.data) == faults(far.data) and _mirrors(a.v, b.v) and _mirrors(b.v, a.v):
            out += lot
            continue
        keep, gone = (near, far) if faults(near.data) <= faults(far.data) else (far, near)
        name = gone.name
        # In the same triangles, or the other way round they might go through each other.
        bm = bmesh.new()
        bm.from_mesh(keep.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(keep.data)
        bm.free()
        other = mirrored(keep)
        bpy.data.objects.remove(gone, do_unlink=True)
        other.name = name
        out += [keep, other]
    return out


def _mirrors(some, others):
    """Whether nearly all of a part's corners have one of another's where they'd be on the other side."""
    tree = KDTree(len(others))
    for k, q in enumerate(others):
        tree.insert(q, k)
    tree.balance()
    far = sum(tree.find((q[0], -q[1], q[2]))[2] > 0.01 for q in some)
    return far < 0.1 * len(some)


def _as_was(obj, me):
    """What makes a part again as it was before it was fitted to the rest."""
    def way():
        other = link(bpy.data.objects.new(obj.name, me.copy()))
        for key in obj.keys():
            other[key] = obj[key]
        return evened(other, CORNER)
    return way


def sheet(name, pts, side, out, mat, radius=0.0, columns=14):
    """A panel lying on the car's skin (model/types.ts Part, `sheet`), in rows up it, each from edge to edge."""
    line = rounded_line(pts, radius) if radius else arcs(pts)
    rows = [[(a + (b - a) * k / columns, y) for k in range(columns + 1)] for a, b, y in rows_of(line, 0.04)]
    return plate(name, lambda _: rows, on_skin(side), -out, -CLEAR, mat)


def looped(name, path, radius, mat, sides=20, lip=None, band=None):
    """A rod that comes round to where it started, as a gasket round a window does, or a frame."""
    pts = [Vector(q) for q in path[:-1]]
    turns = [(c - a).angle(b - c, 0.0) for a, c, b in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1])]
    # A frame's corners are bent round, as a bar's are, and a gasket's curve has twice as many places as it's given by, or its corners show.
    pts = round_corners(pts, (1.0 if band else 2.5) * radius) if max(turns) > 0.6 else smoothed([tuple(q) for q in path[:-1]], set(), 2)
    faces = sum((a.cross(b) for a, b in zip(pts, pts[1:] + pts[:1])), Vector()).normalized()
    loops = []
    if lip:
        centre = sum(pts, Vector()) / len(pts)
        faces *= math.copysign(1, faces.y * centre.y)
        section = lipped(radius, *lip)
    if band:
        # It stands out of whichever it's on, the front or a side.
        centre = sum(pts, Vector()) / len(pts)
        faces *= math.copysign(1, -faces.x if abs(faces.x) > abs(faces.y) else faces.y * centre.y)
        section = flat_band(radius, band)
    for before, at, after in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        along = (after - before).normalized()
        out = (faces - along * faces.dot(along)).normalized()
        up = along.cross(out)
        if lip or band:
            up *= math.copysign(1, up.dot(at - centre))
            loops.append([at + up * u + out * z for u, z in section])
            continue
        loops.append([at + (out * math.cos(t) + up * math.sin(t)) * radius for t in (math.tau * k / sides for k in range(sides))])
    return ring(name, loops, mat)


def lipped(radius, reach, rise):
    """A window seal's section as [outward, proud] pairs: round outside, and inside a lip that comes down to the glass at `reach` in, `rise` above the line, with no groove where they meet."""
    outer = [(radius * math.cos(t), radius * math.sin(t)) for t in (math.pi / 2 - math.pi * k / 16 for k in range(17))]
    inner = [(-reach * k / 12, radius - (radius - rise) * (k / 12) ** 2) for k in range(12, 0, -1)]
    return outer + [(-reach, -radius)] + inner


def flat_band(half, rise):
    """A screwed-on plate's section as [outward, proud] pairs: `half` to each side of its line, flat, `rise` proud, its edges eased."""
    ease = 0.6 * rise
    return [(half, -rise), (half, rise - ease), (half - ease, rise), (ease - half, rise), (-half, rise - ease), (-half, -rise)]


def round_corners(pts, radius, step=15.0):
    """A closed line of places in space with each of its corners bent round."""
    out = []
    for a, c, b in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        back, on = a - c, b - c
        turn = math.pi - back.angle(on)
        if math.degrees(turn) < 3:
            out.append(c)
            continue
        d = min(radius * math.tan(turn / 2), back.length * 0.45, on.length * 0.45)
        back, on = back.normalized(), on.normalized()
        middle = c + (back + on).normalized() * math.hypot(d, d / math.tan(turn / 2))
        s, e = c + back * d - middle, c + on * d - middle
        n = max(2, math.ceil(math.degrees(turn) / step))
        out += [middle + s.slerp(e, k / n).normalized() * s.length for k in range(n + 1)]
    return out


def smoothed(line, corners, n):
    """A closed outline through the places of another, with as many between each two, curved but for its corners."""
    out = []
    for k, (a, b) in enumerate(zip(line, line[1:] + line[:1])):
        p1, p2 = Vector(a), Vector(b)
        # Straight on from a corner.
        p0 = 2 * p1 - p2 if k in corners else Vector(line[k - 1])
        p3 = 2 * p2 - p1 if (k + 1) % len(line) in corners else Vector(line[(k + 2) % len(line)])
        out += _between(p0, p1, p2, p3, n)
    return out


def _between(p0, p1, p2, p3, n):
    """Places between two of a smooth line's (a centripetal Catmull-Rom spline, which doesn't loop where they're unevenly apart), from the first."""
    t0, t1 = 0.0, max(1e-6, (p1 - p0).length ** 0.5)
    t2 = t1 + max(1e-6, (p2 - p1).length ** 0.5)
    t3 = t2 + max(1e-6, (p3 - p2).length ** 0.5)
    out = []
    for j in range(n):
        t = t1 + (t2 - t1) * j / n
        a1 = p0 * (t1 - t) / (t1 - t0) + p1 * (t - t0) / (t1 - t0)
        a2 = p1 * (t2 - t) / (t2 - t1) + p2 * (t - t1) / (t2 - t1)
        a3 = p2 * (t3 - t) / (t3 - t2) + p3 * (t - t2) / (t3 - t2)
        b1 = a1 * (t2 - t) / (t2 - t0) + a2 * (t - t0) / (t2 - t0)
        b2 = a2 * (t3 - t) / (t3 - t1) + a3 * (t - t1) / (t3 - t1)
        out.append(b1 * (t2 - t) / (t2 - t1) + b2 * (t - t1) / (t2 - t1))
    return out


def stepped(name, run, g, mat):
    """Thin prisms one beside the next, each a little narrower than the last, as the rounded edge that they're drawn as steps of."""
    run = run if run[0]["from"] < run[1]["from"] else run[::-1]
    outlines = []
    for q in run:
        # Out along it and back inside, whichever way round it was drawn.
        n, line = len(q["prism"]) // 2, [(g * a, b) for a, b in q["prism"]]
        out, inner = line[:n], line[:-n - 1:-1]
        size = lambda some: sum(math.hypot(y, z - H["bottom"]) for y, z in some)
        outlines.append(out + inner[::-1] if size(out) > size(inner) else inner + out[::-1])
    xs = [run[0]["from"], *((q["from"] + q["to"]) / 2 for q in run), run[-1]["to"]]
    corners = {0, n - 1, n, 2 * n - 1}
    lines = [smoothed(q, corners, 4) for q in [outlines[0], *outlines, outlines[-1]]]
    return lofted(name, [[(x, y, z) for y, z in line] for x, line in zip(xs, lines)], mat)


def stairs(parts, k):
    """How many of a class's fittings from this one on are steps of one thing."""
    first, n = parts[k], 1
    if "prism" not in first or first["axis"] != "x" or first.get("bevel") or first.get("radius"):
        return 1
    same = lambda q: "prism" in q and q["axis"] == "x" and not q.get("bevel") and not q.get("radius") and q["color"] == first["color"] and len(q["prism"]) == len(first["prism"]) and q.get("sides") == first.get("sides")
    while k + n < len(parts) and same(parts[k + n]):
        a, b = parts[k + n - 1], parts[k + n]
        if abs(b["from"] - a["to"]) > 1e-3 and abs(b["to"] - a["from"]) > 1e-3 or abs(b["to"] - b["from"]) > 0.03:
            break
        n += 1
    return n if n > 2 and abs(first["to"] - first["from"]) < 0.03 else 1


def layers(parts, k):
    """How many of a class's fittings from this one on are layers of one thing: strips of an outline along it, each starting and stopping a little further along than the last or less far."""
    first = parts[k]
    half = len(first.get("prism", ())) // 2
    plain = lambda q: "prism" in q and q["axis"] == "x" and len(q["prism"]) == 2 * half and not q.get("bevel") and not q.get("radius") and q["color"] == first["color"] and q.get("sides") == first.get("sides")
    if half < 2 or not plain(first):
        return 1
    n = 1
    while k + n < len(parts) and plain(parts[k + n]):
        a, b = parts[k + n - 1], parts[k + n]
        # Each starts where the last one's outline stops.
        if math.dist(a["prism"][half - 1], b["prism"][0]) > 1e-3 or math.dist(a["prism"][half], b["prism"][-1]) > 1e-3 or max(abs(a["from"] - b["from"]), abs(a["to"] - b["to"])) > 0.03:
            break
        n += 1
    uneven = any(abs(q["from"] - first["from"]) > 5e-4 or abs(q["to"] - first["to"]) > 5e-4 for q in parts[k : k + n])
    return n if n > 2 and uneven else 1


def layered(name, run, g, mat):
    """Strips of an outline along something, with the rounded ends that they're drawn as steps of: each end is the two quarters of an ellipse, from where the first strip stops out to the one that goes furthest and back to where the last does."""
    half = len(run[0]["prism"]) // 2
    places, far, middles = [], 0.0, []
    for q in run:
        # Out along it, and the place inside it that's across from each.
        outer, inner = q["prism"][:half], q["prism"][: half - 1 : -1]
        for j in range(half):
            if j or not places:
                far += math.dist(outer[j], places[-1][1]) if places else 0.0
                places.append((far, outer[j], inner[j]))
        middles.append(places[half // 2 - half][0])
    ends = []
    for key, sign in (("from", -1), ("to", 1)):
        most = max(range(len(run)), key=lambda k: sign * run[k][key])
        ends.append((run[0][key], run[most][key], run[-1][key], middles[most]))
    # Where it's furthest, and finely either side of that: closely where its ends turn most.
    peak = min(max((ends[0][3] + ends[1][3]) / 2, 1e-4), far - 1e-4)
    turns = [math.pi / 2 * k / 14 for k in range(15)]
    spots = [peak * (1 - math.cos(t)) for t in turns] + [peak + (far - peak) * math.sin(t) for t in turns[1:]]
    along = [s for s, *_ in places]
    across = lambda k, i: np.interp(spots, along, [q[k][i] for q in places])
    oy, oz, iy, iz = (across(k, i) for k in (1, 2) for i in (0, 1))
    reach = lambda first, most, last, _: [first + (most - first) * math.sqrt(max(0.0, 1 - (1 - min(1.0, s / peak)) ** 2)) if s <= peak else last + (most - last) * math.sqrt(max(0.0, 1 - ((s - peak) / (far - peak)) ** 2)) for s in spots]
    x0, x1 = (reach(*e) for e in ends)
    return lofted(name, [[(a, g * u, v), (b, g * u, v), (b, g * w, z), (a, g * w, z)] for a, b, u, v, w, z in zip(x0, x1, oy, oz, iy, iz)], mat)


def piled(parts, k):
    """How many of a class's fittings from this one on are slices of one thing, each laid on the last."""
    first, n = parts[k], 1
    flat = lambda q: "prism" in q and q["axis"] == "y" and not q.get("bevel") and not q.get("radius") and q["to"] - q["from"] < 0.1 and q["color"] == first["color"] and q.get("sides") == first.get("sides") and len(q["prism"]) == len(first["prism"])
    if not flat(first):
        return 1
    while k + n < len(parts) and flat(parts[k + n]):
        a, b = parts[k + n - 1], parts[k + n]
        if not a["from"] < b["from"] <= a["to"] + 0.0005 or max(max(abs(p[0] - q[0]), abs(p[1] - q[1])) for p, q in zip(a["prism"], b["prism"])) > 0.05:
            break
        n += 1
    return n if n > 3 else 1


def stacked(name, run, g, mat):
    """Thin slices of something, one on another, as the rounded thing that they're slices of."""
    heights = [run[0]["from"], *((q["from"] + q["to"]) / 2 for q in run), run[-1]["to"]]
    outlines = [run[0]["prism"], *(q["prism"] for q in run), run[-1]["prism"]]
    return lofted(name, [[(x, g * across, h) for x, across in line] for h, line in zip(heights, outlines)], mat)


def fittings(p):
    """The fittings of a class's own. Gives them back."""
    made, parts, done = [], SCENE.get("parts") or [], 0
    for k, part in enumerate(parts):
        if k < done:
            continue
        n = stairs(parts, k)
        # A window's trim drawn as strips along it, or something round as slices on each other.
        strips = layers(parts, k) if n < 2 else 1
        slices = piled(parts, k) if max(n, strips) < 2 else 1
        if max(n, strips, slices) > 1:
            done = k + max(n, strips, slices)
        want = part.get("sides", "both")
        if "text" in part:
            # Flat, so it isn't given back with the rest: nothing's cut to it, it isn't cut to anything, and it has no bracket or light.
            for s in {"both": (-1, 1), "near": (-1,), "far": (1,)}[want]:
                words(f"part{k}", part, s, material(p, part["color"]))
            continue
        # The near side, the one the hero view sees, is negative across.
        for s in {"both": (-1, 1), "near": (-1,), "far": (1,), "across": (0,)}[want]:
            # Steps of something round are drawn as that.
            if max(n, strips, slices) > 1:
                draw = stepped if n > 1 else layered if strips > 1 else stacked
                obj = draw(f"part{k}", parts[k:done], s or 1, material(p, part["color"]))
            else:
                obj = fitting(p, f"part{k}", part, s)
            if part.get("onFace") and "rod" not in part:
                on_front(obj)
            if want in ("near", "far"):
                obj["one side"] = True
            per_view(obj, part)
            made.append(obj)
    return made


def on_front(obj):
    """Sets a part, its x written from the front's skin, on the front, and any other way there is of making it."""
    for mesh in (obj.data, obj.get("plain")):
        if mesh:
            for v in mesh.vertices:
                v.co.x += face_x(v.co.y, v.co.z)
            mesh.update()
    AGAIN[obj] = [lambda make=make: on_front(make()) for make in AGAIN.get(obj, ())]
    return obj


def words(name, part, side, mat):
    """Lettering standing upright on one side, reading left to right to whoever looks at that side."""
    curve = bpy.data.curves.new(name, "FONT")
    # A font's size is its line's, about this much more than its capitals are high.
    curve.body, curve.size = part["text"], part["height"] * 1.35
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    flat = bpy.data.objects.new(name, curve)
    mesh = bpy.data.meshes.new_from_object(flat)
    bpy.data.objects.remove(flat, do_unlink=True)
    mesh.transform(Matrix.Scale(part.get("width", 1.0), 4, (1, 0, 0)))
    # Text lies flat facing up: stood on its edge it faces the near side, and turned about, the far one.
    mesh.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    if side > 0:
        mesh.transform(Matrix.Rotation(math.pi, 4, "Z"))
    x, y, z = part["at"]
    mesh.transform(Matrix.Translation((x, side * z, y)))
    mesh.materials.clear()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    link(obj)


def hung(part, s):
    """A part drawn from the body's surface (Part.on) put where that is."""
    g = s or 1
    if part["on"] == "side":
        x, y, out = part["disc"]
        hit = skin(NOSE_AT[1]).ray_cast(Vector((x, g * 3, y)), Vector((0, -g, 0)))[0]
        return {**part, "disc": [x, y, abs(hit.y) + out]}
    if "rod" in part:
        return {**part, "rod": [[x + face_x(g * z, y), y, z] for x, y, z in part["rod"]]}
    if "box" in part:
        x0, x1, y0, y1, z0, z1 = part["box"]
        by = face_x(s * (z0 + z1) / 2, (y0 + y1) / 2)
        return {**part, "box": [x0 + by, x1 + by, y0, y1, z0, z1]}
    if "loft" in part:
        return {**part, "loft": [[[x + face_x(g * z, y), y, z] for x, y, z in ring] for ring in part["loft"]]}
    if "hull" in part:
        return {**part, "hull": [[x + face_x(g * z, y), y, z] for x, y, z in part["hull"]]}
    if "disc" in part:
        x, y, z = part["disc"]
        return {**part, "disc": [x + face_x(g * z, y), y, z]}
    # An outline in side view, extruded across.
    by = face_x(g * (part["from"] + part["to"]) / 2, sum(y for _, y in part["prism"]) / len(part["prism"]))
    return {**part, "prism": [[x + by, y] for x, y in part["prism"]]}


def fitting(p, name, part, s):
    """One of a class's own fittings, on a side or (s of 0) across."""
    part = hung(part, s) if part.get("on") else part
    mat, g = material(p, part["color"]), s or 1
    if "box" in part:
        x0, x1, y0, y1, z0, z1 = part["box"]
        across, by = (-z1, z1) if s == 0 else (s * z0, s * z1), part.get("bevel", 0.012)
        over = [(a, b) for a, b, _ in wells() if a < x1 and b > x0] if s == 0 and y0 < max(H["bottom"], 1.0) else []
        hood = [lambda: hooded(name, (x0, x1, y0, y1, z1), over, mat, by)] if over else []
        return tidy(by, lambda: block(name, x0, x1, *across, y0, y1, mat, by), lambda: box(name, x0, x1, *sorted(across), y0, y1, mat, bevel=by if by >= 0.004 else 0), lambda: block(name, x0, x1, *across, y0, y1, mat, 0.0), *hood)
    if "loft" in part:
        return lofted(name, [[(x, g * z, y) for x, y, z in ring] for ring in part["loft"]], mat)
    if "hull" in part:
        return stretched(name, [(x, g * z, y) for x, y, z in rounder(part["hull"])], mat, part.get("bevel", 0.0))
    if "prism" in part:
        # Mirrored across where it's on the far side: in its outline, or in its ends when it runs across.
        axis, lo, hi = part["axis"], part["from"], part["to"]
        flat = {"x": lambda q: (g * q[0], q[1]), "y": lambda q: (q[0], g * q[1]), "z": lambda q: (q[0], q[1])}[axis]
        ends = (lo, hi) if axis != "z" else (g * lo, g * hi)
        return prism(name, [flat(q) for q in part["prism"]], axis, *ends, mat, part.get("radius", 0.0), part.get("bevel", 0.008))
    if "sheet" in part:
        return sheet(name, part["sheet"], s, part["out"], mat, part.get("radius", 0.0))
    if "rod" in part:
        r, path = part["r"], [(x, g * z, y) for x, y, z in part["rod"]]
        def laid(line):
            if not part.get("onFace"):
                return line
            # Places along its straights too, so they follow the face's rake.
            line = [Vector(q) for q in line]
            line = [a.lerp(b, i / 8) for a, b in zip(line, line[1:]) for i in range(8)] + [line[-1]]
            return [Vector((q.x + face_x(q.y, q.z), q.y, q.z)) for q in line]

        # One that comes back to where it started, or goes on past it, is a ring.
        round_ = next((m for m in range(1, 4) if len(path) > m + 3 and all(math.dist(path[i], path[i - m]) < 1e-3 for i in range(m))), 0)
        loop = path[: len(path) - round_ + 1] if round_ else None
        rod = (lambda q: looped(name, loop, q, mat, lip=part.get("lip"), band=part.get("band"))) if loop else (lambda q: bar(name, laid(bent(path, 2.5 * q) if roomy(path, q) else curved_by(path)), q, mat, sides=20))
        obj = rod(r)
        AGAIN[obj] = [lambda: rod(r * 1.02), lambda: rod(r * 0.97)]
        return obj
    x, y, z = part["disc"]
    at, deep, r = Vector((x, g * z, y)), part["depth"], part["r"]
    to = at + (Vector((-deep, 0, 0)) if part["faces"] == "front" else Vector((0, math.copysign(deep, g * z), 0)))
    return rounded_bar(name, at, to, r, mat, min(0.25 * r, 0.012, 0.3 * abs(deep)))


def hooded(name, size, over, mat, ease):
    """A box right across under the floor as a hood over each of the bogies that it's `over`, which have room in it."""
    x0, x1, y0, y1, half = size
    wall, lid = 0.025, min(0.03, (y1 - y0) / 3)
    rooms = [box("room", a if a > x0 + wall else x0 - 0.05, b if b < x1 - wall else x1 + 0.05, wall - half, half - wall, y0 - 0.05, y1 - lid, mat, bevel=0) for a, b in over]
    bpy.context.view_layer.update()
    made = fit(block(name, x0, x1, -half, half, y0, y1, mat, ease), *rooms)
    for q in rooms:
        bpy.data.objects.remove(q, do_unlink=True)
    return made


def rounder(places):
    """What a solid's stretched round, with more places along the curves of its ends where they're drawn in too few steps."""
    P = np.array(places, float)
    out = [tuple(q) for q in P]
    # Across the way that it's drawn in the fewest slices.
    slices = [np.unique(np.round(P[:, axis], 5)) for axis in range(3)]
    axis = int(np.argmin([len(q) for q in slices]))
    for at in slices[axis]:
        flat = np.delete(P[np.abs(P[:, axis] - at) < 1e-5], axis, 1)
        if len(flat) > 4:
            line = [tuple(flat[i]) for i in convex_hull_2d([tuple(q) for q in flat])]
            out += [tuple(np.insert(q, axis, at)) for q in arcs(line, 1.0)]
    return out


def roomy(path, r):
    """Whether a rod so thick can be bent round each of a line's corners without going through itself."""
    pts = [Vector(q) for q in path]
    for a, c, b in zip(pts, pts[1:], pts[2:]):
        turn = (c - a).angle(b - c, 0.0)
        if turn > 0.05 and 0.49 * min((c - a).length, (b - c).length) / math.tan(turn / 2) < 1.15 * r:
            return False
    return True


def curved_by(path, n=24):
    """A smooth line from the start of some places to their end, drawn towards those between (a Bezier curve)."""
    pts, d = [Vector(q) for q in path], len(path) - 1
    return [sum((math.comb(d, k) * (1 - t) ** (d - k) * t**k * p for k, p in enumerate(pts)), Vector((0, 0, 0))) for t in (i / n for i in range(n + 1))]


def even(points, n):
    """A line of [x, z] cut into n points evenly along it."""
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    out, j = [], 0
    for k in range(n):
        d = lengths[-1] * k / (n - 1)
        while j < len(points) - 2 and lengths[j + 1] < d:
            j += 1
        t = (d - lengths[j]) / ((lengths[j + 1] - lengths[j]) or 1)
        out.append((points[j][0] + (points[j + 1][0] - points[j][0]) * t, points[j][1] + (points[j + 1][1] - points[j][1]) * t))
    return out


def curved(points, steps=10):
    """A line of [x, z] as a smooth curve through its points (Catmull-Rom)."""
    out = [tuple(points[0])]
    n = len(points)
    for i in range(n - 1):
        p0, p1, p2, p3 = points[max(0, i - 1)], points[i], points[i + 1], points[min(n - 1, i + 2)]
        for k in range(1, steps + 1):
            t = k / steps
            out.append(tuple(0.5 * (2 * p1[c] + (p2[c] - p0[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * t ** 3)
                             for c in (0, 1)))
    return out


def valance(p):
    """The moulding under a cab's face (model/types.ts Face.valance): a solid
    each side of the coupler, its top sloping in to the face above it, with
    the bars across its front. Gives them back."""
    v, made = FEATURES["face"].get("valance"), []
    if not v:
        return made
    mat = material(p, v["color"])
    n = 60
    plan = even(curved(v["plan"]), n)
    back = plan[-1][0]
    inner = plan[0][1]
    # Where the face is at the valance's top, from the same inner edge round to the same back.
    half = max(z for z in (_at(v["hi"])))
    over = []
    for i in range(81):
        z = inner + (half - inner) * (1 - (1 - i / 80) ** 2)
        over.append((nose_x_clamped(v["hi"], z), z))
    if over[-1][0] < back:
        over.append((back, over[-1][1]))
    over = even([q for q in over if q[0] <= back], n)
    tuck, lo, lip, hi = v.get("tuck", 0.0), v["lo"], v["lip"], v["hi"]

    def pulled(t):
        """The plan with its side in by `t`, its front left where it is."""
        return [(x, z - t * min(1.0, max(0.0, (z - 0.75 * plan[-1][1]) / (0.25 * plan[-1][1])))) for x, z in plan]

    rows = [(pulled(tuck + 0.02), lo), (pulled(tuck), lo + 0.03), (pulled(tuck * 0.45), lo + (lip - lo) * 0.45), (pulled(0.0), lip - 0.015), (pulled(0.012), lip), (over, hi)]
    for s in (-1, 1):
        verts, faces, loops = [], [], []
        for line, y in rows:
            base = len(verts)
            verts += [Vector((x, s * z, y)) for x, z in line]
            verts.append(Vector((back, s * inner, y)))
            loops.append([base + i for i in range(n + 1)])
        for a, b in zip(loops, loops[1:]):
            for i in range(n + 1):
                j = (i + 1) % (n + 1)
                faces.append((a[i], a[j], b[j], b[i]))
        for loop in (loops[0], loops[-1]):
            # Filled as a fan from the corner inside.
            faces += [(loop[n], loop[i], loop[i + 1]) for i in range(n - 1)]
        obj = link(mesh_from("valance", verts, faces, [mat]))
        pieces = [obj]
        if v.get("outline"):
            front = min(x for x, _ in plan)
            keep = prism("valance outline", [(s * z, y) for z, y in v["outline"]], "x", front - 0.4, back + 0.4, mat, v.get("radius", 0.0))
            cut = obj.modifiers.new("outline", "BOOLEAN")
            cut.operation, cut.object, cut.solver = "INTERSECT", keep, "MANIFOLD"
            fitted.baked([obj])
            bpy.data.objects.remove(keep, do_unlink=True)
        rb = v.get("ribs")
        if rb:
            front = min(x for x, z in plan if rb["inner"] <= z <= rb["outer"])
            pieces.append(block("anticlimber", front - rb["depth"], front + 0.12, s * rb["inner"], s * rb["outer"], rb["lo"], rb["hi"], mat, 0.008))
            pitch = (rb["hi"] - rb["lo"]) / rb["count"]
            for i in range(rb["count"]):
                y = rb["lo"] + pitch * (i + 0.5)
                pieces.append(block("rib", front - rb["depth"] - 0.024, front, s * (rb["inner"] + 0.004), s * (rb["outer"] - 0.004), y - pitch * 0.24, y + pitch * 0.24, mat, 0.007))
        made.append(weld("valance", pieces))
        fitted.baked(made[-1:])
    report("valance", "under the cab", True, f"{lo:.2f}-{hi:.2f} m up, its front at {plan[0][0]:.3f} m and its side back to {back:.2f} m")
    return made


def _at(y):
    """How far out the nose reaches at a height, on the grid it's given on."""
    nose = FEATURES["nose"]
    j = int((y - nose["y0"]) / nose["step"])
    row = nose["x"][j * nose["nz"]:(j + 1) * nose["nz"]]
    return [nose["z0"] + i * nose["step"] for i, x in enumerate(row) if x is not None]


def cutter(s, was, material, square=False):
    """What the body makes room for a part with: the part a little swollen, or, where that goes through itself or it's to be `square`, as it was before its edges were rounded or before it was cut to the rest."""
    obj = s.swollen(f"let in {s.obj.name}", material=material)
    if fitted.sound(obj.data) and not (square and s.plain is not s):
        return obj
    for other in ([s.plain] if s.plain is not s else []) + ([fitted.Solid(s.obj, was)] if was else []):
        new = other.swollen(obj.name, material=material)
        if fitted.sound(new.data):
            bpy.data.objects.remove(obj, do_unlink=True)
            return new
        bpy.data.objects.remove(new, do_unlink=True)
    return obj


def _plain(obj):
    """An object of a part as it was before its edges were rounded, or nothing if that's not what's left of it."""
    if "plain" not in obj:
        return None
    other = bpy.data.objects.new("plain", obj["plain"])
    other.matrix_world = obj.matrix_world
    if size([obj]) > 0.97 * size([other]):
        return other
    bpy.data.objects.remove(other, do_unlink=True)


def build(p):
    """Builds the fittings, each fitted to the rest of the train. Returns those that hang below the floor, for the lights (studio.lights)."""
    shells = [bpy.data.objects[car["mesh"]] for car in SCENE["cars"]]
    there = [o for o in bpy.data.objects if o not in shells and o.name in bpy.context.scene.objects]
    made, bodies = valance(p) + fittings(p), fitted.solids(shells)
    fitted.nudged(made, bodies)
    # What keeps daylight out from under the train gives way to a part that's where it is, as that is in the end, and so does the underframe: they're behind everything, and what a class has drawn of its own is what's seen.
    beams = [o for o in there if o.name.startswith(("cross member", "underframe", "core")) and o in train()]
    there = [o for o in there if o not in beams]
    fitted.drawn_in(made, there)
    before = {obj: obj.data.copy() for obj in made}
    made = alike(repaired(fitted.fit(made, there), there, before))
    mine = [Shape(o) for o in made]
    for beam in beams:
        b = Shape(beam)
        hit = [s.obj for s in mine if b.near(s) and (b.tree.overlap(s.tree) or s.holds(b.v[0]))]
        if hit:
            # By what each was before its edges were rounded, if it's all there still, or where they're round would come out ragged.
            plain = [_plain(o) or o for o in hit]
            # On both sides of it alike.
            plain += [mirrored(q) for o, q in zip(hit, plain) if o.get("one side")]
            # And a little clear of them, or it'd come out ragged where one ends just short of the next.
            beam = train().recut(beam, *plain, clear=0.003)
            for q in plain:
                if q not in hit:
                    bpy.data.objects.remove(q, do_unlink=True)
        there += [beam] if beam else []
    # The body makes room for what's let into it, cut again from when it was whole: once cut, it isn't always closed, and a second cut can then leave hardly anything of it.
    built, again = train(), set()
    for k, (shell, body) in enumerate(zip(shells, bodies)):
        into = [s for s in fitted.solids(made) if s.closed and s.meets(body)]
        if not into:
            continue
        again.add(shell)
        cuts, own, best, least = bpy.data.collections[f"cuts{k}"], [Shape(s.obj) for s in into], None, None
        # Or else by what they were before their edges were rounded: between two that are side by side, there can be a sliver of it left.
        for square in (False, True):
            let_in = [cutter(s, before.get(s.obj), p.rubber, square) for s in into]
            for obj in let_in:
                cuts.objects.link(obj)
            shell.data = WHOLE[shell.name]
            cut_out(shell, cuts, p.body)
            bpy.context.view_layer.update()
            now = Shape(shell)
            bad = sum(bool(s.tree.overlap(now.tree)) or flush(s, [now]) for s in own) + ragged(now, False)
            if least is None or bad < least:
                best, least = shell.data, bad
            for obj in let_in:
                bpy.data.objects.remove(obj, do_unlink=True)
            if not least:
                break
        shell.data = best
    bpy.context.view_layer.update()
    # What's let into it is held by it as it is now, not as it was: otherwise what's in it is given a bracket, which sticks out of its side.
    for i, (own, fat) in enumerate(built.bodies):
        if own.obj in again:
            own = Shape(own.obj)
            own._piece = np.zeros(len(own.v), np.int64)
            built.bodies[i] = (own, fat)
    # And what nothing holds is given a bracket, to what else there is.
    seen = {s.obj for s in built.shapes}
    for obj in [o for o in there if o.name in bpy.context.scene.objects and o.type == "MESH" and not o.hide_render and o not in seen] + made:
        built.add(obj)
    drawbar = [s.obj for s in built.shapes if SCENE["gear"].get("drawbar") and s.obj.name.startswith("coupler")]
    stays = built.hold(drawbar, p.under, name="part bracket", only=set(made))
    # One that only one side needs is on one side.
    boxes = [(Shape(o).lo, Shape(o).hi) for o in stays]
    for obj, (lo, hi) in zip(stays, boxes):
        obj["one side"] = not any(abs(lo[0] - a[0]) + abs(lo[1] + b[1]) + abs(hi[1] + a[1]) + abs(lo[2] - a[2]) < 0.012 for a, b in boxes)
    made += stays
    return [o for o in made if max((o.matrix_world @ Vector(c)).z for c in o.bound_box) < H["bottom"] + 0.12]
