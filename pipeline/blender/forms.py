"""The forms that parts are made of, each a closed solid: an outline cut from plate,
what's turned on a lathe, a pipe or a spring bent to a line, a bar between two places."""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from body import box, link, lofted, rims
from solid import baked, evened, weighted

# How far a curve turns at each of its corners (degrees), so as to look like one.
TURN = 11.0


def made(name, bm, materials):
    """An object of what's been built."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    return link(bpy.data.objects.new(name, me))


def arcs(pts, radius, loop=True):
    """A line with each of its corners rounded to `radius`, less where its edges are short. Gives back the line, and the smallest radius that it has."""
    out, least, n = [], radius, len(pts)
    for i in range(n):
        c = Vector(pts[i])
        if not loop and i in (0, n - 1):
            out.append(c)
            continue
        a, b = Vector(pts[i - 1]) - c, Vector(pts[(i + 1) % n]) - c
        if min(a.length, b.length) < 1e-6:
            continue
        turn = math.pi - a.angle(b)
        if turn < math.radians(4) or not radius:
            out.append(c)
            continue
        back = min(radius * math.tan(turn / 2), a.length / 2.05, b.length / 2.05)
        r = back / math.tan(turn / 2)
        least = min(least, r)
        middle = c + (a.normalized() + b.normalized()).normalized() * (r / math.cos(turn / 2))
        u = (c + a.normalized() * back - middle) / r
        # The way it turns: from where it leaves one edge towards where it meets the other.
        w = (c + b.normalized() * back - middle) / r
        w = (w - u * u.dot(w)).normalized()
        steps = max(1, math.ceil(math.degrees(turn) / TURN))
        out += [middle + (u * math.cos(t) + w * math.sin(t)) * r for t in (turn * k / steps for k in range(steps + 1))]
    return out, least


def drawn_in(line, by):
    """A closed line with every place on it moved in by so much."""
    n = len(line)
    area = sum(line[i].x * line[(i + 1) % n].y - line[(i + 1) % n].x * line[i].y for i in range(n))
    out = []
    for i in range(n):
        a, b = (line[i] - line[i - 1]).normalized(), (line[(i + 1) % n] - line[i]).normalized()
        left = Vector((-a.y - b.y, a.x + b.x)).normalized()
        far = by / max(0.35, left.dot(Vector((-a.y, a.x))))
        out.append(line[i] + left * (far if area > 0 else -far))
    return out


def plate(name, pts, y0, y1, material, radius=0.06, bevel=0.012, axis="y"):
    """A polygon with rounded corners carried along one axis, its edges eased: across the train ([x, z] from y0 to y1), or along it ([y, z] from x0 to x1), or up ([x, y] from z0 to z1)."""
    # A corner that isn't rounded at all would be a crooked one where the rims are.
    radius = max(radius, bevel * 1.3)
    line, least = arcs(pts, radius)
    line = [q for i, q in enumerate(line) if (q - line[i - 1]).length > 1e-5]
    lo, hi = sorted((y0, y1))
    by = max(0.0, min(bevel, (hi - lo) / 2.2, least * 0.8 if radius else bevel))
    at = {"x": lambda q, d: (d, q.x, q.y), "y": lambda q, d: (q.x, d, q.y), "z": lambda q, d: (q.x, q.y, d)}[axis]
    levels = rims(hi - lo, by) if by > 5e-4 else [(0, 0), (hi - lo, 0)]
    return lofted(name, [[at(q, lo + up) for q in (drawn_in(line, inset) if inset else line)] for up, inset in levels], [material])


def turned(name, start, end, line, materials, pick=None, sides=0):
    """What a lathe makes: a line of (how far along from start, how far out) spun round the way to `end`, closed at both ends. A face's material is `pick` of where its middle is."""
    a, way = Vector(start), (Vector(end) - Vector(start)).normalized()
    stand = Matrix.Translation(a) @ Vector((0, 0, 1)).rotation_difference(way).to_matrix().to_4x4()
    line = [(d, max(0.0, r)) for d, r in line]
    if line[0][1] > 1e-6:
        line.insert(0, (line[0][0], 0.0))
    if line[-1][1] > 1e-6:
        line.append((line[-1][0], 0.0))
    sides = max(sides, 24, math.ceil(math.sqrt(2100 * max(r for _, r in line))))
    bm = bmesh.new()
    rings = []
    for d, r in line:
        rings.append([bm.verts.new((0, 0, d))] if r < 1e-6 else [bm.verts.new((r * math.cos(t), r * math.sin(t), d)) for t in (k / sides * math.tau for k in range(sides))])
    for p, q in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            corners = [p[k % len(p)], p[j % len(p)], q[j % len(q)], q[k % len(q)]]
            corners = [c for i, c in enumerate(corners) if c not in corners[:i]]
            if len(corners) > 2:
                f = bm.faces.new(corners)
                if pick:
                    m = f.calc_center_median()
                    f.material_index = pick(m.z, math.hypot(m.x, m.y))
    bmesh.ops.transform(bm, matrix=stand, verts=bm.verts)
    return evened(made(name, bm, materials if isinstance(materials, (list, tuple)) else [materials]))


def softened(line, by=0.005):
    """A lathe's line with the points taken off its corners."""
    out = [tuple(line[0])]
    for a, c, b in zip(line, line[1:], line[2:]):
        a, c, b = Vector(a), Vector(c), Vector(b)
        if min((a - c).length, (b - c).length) < 1e-6:
            continue
        if math.pi - (a - c).angle(b - c) < math.radians(25):
            out.append(tuple(c))
            continue
        for q in (a, b):
            out.append(tuple(c + (q - c).normalized() * min(by, (q - c).length / 2.5)))
    return out + [tuple(line[-1])]


def tube(name, points, radius, material, sides=20):
    """A pipe, a hose or a spring: a round rod along points, closed at both ends."""
    pts = np.array([tuple(q) for q in points], float)
    ways = np.gradient(pts, axis=0)
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    up = np.cross(ways[0], (0, 0, 1.0) if abs(ways[0][2]) < 0.9 else (1.0, 0, 0))
    bm = bmesh.new()
    rings = []
    for q, way in zip(pts, ways):
        # Carried along without twisting.
        up = up - way * (up @ way)
        up /= np.linalg.norm(up)
        over = np.cross(way, up)
        rings.append([bm.verts.new(q + radius * (up * math.cos(t) + over * math.sin(t))) for t in (k / sides * math.tau for k in range(sides))])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return evened(made(name, bm, [material]))


def coil(name, x, y, z0, z1, radius, wire, material):
    """A coil spring standing between two faces, its last turn at each end brought down flat on them: `radius` is to its outside."""
    tall, out = z1 - z0 - 2 * wire, radius - wire
    # Wound so that one turn clears the next, at the ends too.
    turns = max(1.0, tall / (3.3 * wire))
    flat, ease = 0.38, 0.09
    soft = lambda u: ease * math.log1p(math.exp(u / ease))
    rise = lambda t: soft(t - flat) - soft(t - turns - flat)
    total = turns + 2 * flat
    n = math.ceil(total * 30)
    low, high = rise(0), rise(total)
    pts = [(x + out * math.cos(t * math.tau), y + out * math.sin(t * math.tau), z0 + wire + tall * (rise(t) - low) / (high - low)) for t in (total * k / n for k in range(n + 1))]
    return tube(name, pts, wire, material, sides=20)


def bar(name, a, b, wide, deep, material, bevel=0.004, up=(0, 0, 1)):
    """A flat bar from one place to another: `wide` the way that's nearest `up`, `deep` the other."""
    a, b = Vector(a), Vector(b)
    way = (b - a).normalized()
    up = Vector(up) if abs(way.dot(Vector(up))) < 0.95 else Vector((1, 0, 0))
    side = up.cross(way).normalized()
    tall = way.cross(side)
    far = (b - a).length
    obj = box(name, 0, far, -deep / 2, deep / 2, -wide / 2, wide / 2, material, bevel=bevel)
    obj.data.transform(Matrix.Translation((a + b) / 2) @ Matrix((way, side, tall)).transposed().to_4x4())
    obj.location = (0, 0, 0)
    return obj


def pin(name, a, b, radius, material):
    """A round bar from one place to another, its ends square."""
    far = (Vector(b) - Vector(a)).length
    return turned(name, a, b, [(0, radius), (far, radius)], material)


def joined(name, objects):
    """One part of several that don't touch, all made of the same: a row of fins."""
    bm = bmesh.new()
    for obj in objects:
        me = baked(obj)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    materials = list(objects[0].data.materials)
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    return evened(made(name, bm, materials))


def mirrored(obj):
    """The same part on the train's other side."""
    me = obj.data.copy()
    me.transform(Matrix.Scale(-1, 4, (0, 1, 0)) @ obj.matrix_basis)
    me.flip_normals()
    copy = link(bpy.data.objects.new(obj.name.split(".")[0], me))
    for key in obj.keys():
        copy[key] = obj[key]
    return weighted(copy)
