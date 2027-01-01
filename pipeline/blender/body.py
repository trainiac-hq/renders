"""The bodyshells and what is modelled into them: glazing set into the body
(recessed in rubber gaskets, or near flush with a black border), door and
gangway edges as grooves, lamp housings with reflectors and lenses, wipers,
the coupler and the bellows between cars.

Openings are cut with exact booleans by cutters that follow the body's own
surface, so their floors sit at a constant depth below it whatever its
curve. The cutters carry the materials the cut faces take: glass for a
window's floor, rubber for its sides. The cut shell then shades as it did
whole, so the booleans leave no marks on the paint.
"""

import collections
import functools
import itertools
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree

import cladding
import fitted
import materials
from common import FEATURES, H, HALF, NOSE_AT, SCENE, SRC, half_width, leaf_width, leant, nose_x, nose_x_clamped, per_view, report, side_z, srgb
from shapes import CLEAR, CORNER, bar, bent, block, carried, caster, first_x, lofted as loft, loosened, made, moved, oblong, plate, ring, rounded, shrunk, spaced, tightest, width_at, within
from solid import cross, evened, fit, free_mesh, same_places, weld

GASKET = FEATURES["glazing"] == "gasket"
# How far the glass sits below the body's surface.
PANE_DEPTH = 0.045 if GASKET else 0.012


# --- Small builders ---------------------------------------------------------------------


def link(obj, collection=None):
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def mesh_from(name, verts, faces, materials, face_materials=None, smooth=True, normals=None):
    """A mesh object. Given `normals` (one per vertex), they become its
    shading normals as they are, and the mesh is taken as given: tidying it
    would renumber the vertices they belong to."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    if normals is not None:
        for m in materials:
            me.materials.append(m)
        if face_materials is not None:
            me.polygons.foreach_set("material_index", face_materials)
        # Wind every face to agree with the normals, so nothing is seen from behind.
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            want = sum((Vector(normals[v.index]) for v in f.verts), Vector())
            if f.normal.dot(want) < 0:
                f.normal_flip()
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
        return bpy.data.objects.new(name, me)
    me.validate()
    for m in materials:
        me.materials.append(m)
    if face_materials is not None:
        me.polygons.foreach_set("material_index", face_materials)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    return bpy.data.objects.new(name, me)


MAX_TURN = 20


def check_outline(name, pts, place=None):
    """Fails the build on any corner sharper than MAX_TURN degrees: every
    outline should arrive filleted (scripts/trains/outline.ts)."""
    # On the face, outlines are given as seen head-on, which foreshortens
    # them where the nose turns away; scene.ts checked them in true metres
    # over the surface. Here only flat (bodyside) outlines are checked.
    if place in (on_front_normal, on_face) or getattr(place, "front", False):
        return pts
    n = len(pts)
    for i in range(n):
        p, c, q = pts[i - 1], pts[i], pts[(i + 1) % n]
        a, b = (c[0] - p[0], c[1] - p[1]), (q[0] - c[0], q[1] - c[1])
        la, lb = math.hypot(*a), math.hypot(*b)
        if la == 0 or lb == 0:
            continue
        cos = max(-1.0, min(1.0, (a[0] * b[0] + a[1] * b[1]) / (la * lb)))
        turn = math.degrees(math.acos(cos))
        if turn > MAX_TURN:
            report("corners", name, False, f"a {turn:.0f} degree corner at {c}")
            raise ValueError(f"{name}: a {turn:.0f} degree corner at {c} - outlines must be filleted")
    return pts


def signed_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


def resample_even(pts, spacing):
    """A closed polyline resampled to points `spacing` apart along it."""
    closed = list(pts) + [pts[0]]
    lengths = [0.0]
    for a, b in zip(closed, closed[1:]):
        lengths.append(lengths[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = lengths[-1]
    n = max(8, int(total / spacing))
    out, j = [], 0
    for k in range(n):
        dist = total * k / n
        while j < len(closed) - 2 and lengths[j + 1] < dist:
            j += 1
        span = lengths[j + 1] - lengths[j] or 1
        t = (dist - lengths[j]) / span
        a, b = closed[j], closed[j + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def offset(pts, d):
    """A closed polyline moved outwards by d (inwards when negative)."""
    # Uneven spacing (a run of near-coincident points) makes an offset's
    # corners fold back on themselves: resample evenly first.
    pts = resample_even(pts, 0.004)
    sign = 1 if signed_area(pts) > 0 else -1
    out = []
    n = len(pts)
    for i in range(n):
        p, c, q = pts[i - 1], pts[i], pts[(i + 1) % n]
        normals = []
        for a, b in ((p, c), (c, q)):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy) or 1
            normals.append((dy / length * sign, -dx / length * sign))
        nx, ny = normals[0][0] + normals[1][0], normals[0][1] + normals[1][1]
        length = math.hypot(nx, ny) or 1
        # Keep the offset even at corners.
        cos = max(0.5, (normals[0][0] * nx + normals[0][1] * ny) / length)
        out.append((c[0] + nx / length * d / cos, c[1] + ny / length * d / cos))
    return out


def on_side(side, inset=0.0):
    """Places [x, y] on a bodyside, `t` metres in from the surface, or from a surface `inset` behind it."""
    return lambda p, t: Vector((p[0], side * (half_width(p[1]) - inset - t), p[1]))


def on_leaf(side):
    """Places [x, y] on a hung door's outer face, where the doors have a section of their own."""
    return lambda p, t: Vector((p[0], side * (leaf_width(p[1]) - t), p[1]))


def square_to_leaf(side):
    """The same, `t` metres in square to it."""

    def place(p, t):
        lean = (leaf_width(p[1] + 0.02) - leaf_width(p[1] - 0.02)) / 0.04
        t /= math.hypot(1, lean)
        return Vector((p[0], side * (leaf_width(p[1]) - t), p[1] + t * lean))

    return place


def cutter(name, pts, place, depth, floor, walls, collection):
    """A solid that cuts an opening to `depth` below the surface, its floor
    following the surface. The cut takes `floor` and `walls` materials."""
    check_outline(name, pts, place)
    outer = [place(p, -0.3) for p in pts]
    inner = [place(p, depth) for p in pts]
    n = len(pts)
    verts = outer + inner
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    obj = mesh_from(name, verts, faces, [floor, walls], [0, 0] + [1] * n, smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(obj.data)
    bm.free()
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


def rows_of(pts, pitch=0.008, place=None):
    """A closed outline that every level crosses twice, as rows [left, right, y] up it: closer together where what it's placed on curves."""
    ys = sorted({q[1] for q in pts})
    levels = [ys[0]]
    for a, b in zip(ys, ys[1:]):
        n = max(1, math.ceil((b - a) / pitch))
        levels += [a + (b - a) * i / n for i in range(1, n + 1)]
    if place:
        levels = closer(levels, lambda y: place((pts[0][0], y), 0.0))
    out = []
    n = len(pts)
    for y in levels:
        at = min(max(y, ys[0] + 1e-5), ys[-1] - 1e-5)
        xs = []
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            if (a[1] <= at) != (b[1] <= at):
                xs.append(a[0] + (b[0] - a[0]) * (at - a[1]) / (b[1] - a[1]))
        out.append((min(xs), max(xs), y))
    return out


def closer(levels, at, off=0.0004, least=0.006):
    """Heights, and more between two where a line up something is further than `off` from straight."""
    out = [levels[0]]
    for b in levels[1:]:
        todo = [(out[-1], b)]
        while todo:
            lo, hi = todo.pop()
            mid = (lo + hi) / 2
            if hi - lo > least and (at(mid) - (at(lo) + at(hi)) / 2).length > off:
                todo += [(mid, hi), (lo, mid)]
            else:
                out.append(hi)
    return out


def cutter_rows(name, pts, place, depth, floor, walls, collection, pitch=0.008):
    """As `cutter`, its floor built in rows up it, so it keeps to a surface
    that curves over (a Tube car's shoulder) rather than cutting across."""
    check_outline(name, pts, place)
    rows = rows_of(pts, pitch, place)
    n = len(rows)
    verts, faces, mats = [], [], []
    for t in (-0.3, depth):
        verts += [place((xl, y), t) for xl, _, y in rows] + [place((xr, y), t) for _, xr, y in rows]
    for base in (0, 2 * n):
        faces += [(base + i, base + n + i, base + n + i + 1, base + i + 1) for i in range(n - 1)]
        mats += [0] * (n - 1)
    ring = list(range(n)) + [n + i for i in reversed(range(n))]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        faces.append((a, b, 2 * n + b, 2 * n + a))
        mats.append(1)
    obj = mesh_from(name, verts, faces, [floor, walls], mats, smooth=False)
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


def small_pieces(line, pitch=0.03):
    """The inside of a closed line as small triangles: their corners, which start with the line's own, and the three that each has."""
    x0, x1, y0, y1 = bounds(line)
    grid = np.stack(np.meshgrid(np.arange(x0, x1, pitch), np.arange(y0, y1, pitch)), axis=2).reshape(-1, 2)
    got, _, three, *_ = delaunay_2d_cdt([Vector(q) for q in (*line, *grid[within(grid, moved(line, -pitch / 2))])], [], [list(range(len(line)))], 0, 1e-6, False)
    at = np.array([(*q, 0.0) for q in got])[np.array(three)]
    # Outside a straight edge there's nothing but triangles with no height.
    return got, np.array(three)[within(at.mean(1)[:, :2], line) & (heights(at) > 1e-5)].tolist()


def cutter_grid(name, pts, place, depth, floor, walls, collection, pitch=0.03):
    """As `cutter`, its floor in small pieces, so it keeps to a front that's bowed."""
    check_outline(name, pts, place)
    got, three = small_pieces(spaced(pts, pitch), pitch)
    edges = collections.Counter(tuple(sorted(e)) for f in three for e in zip(f, f[1:] + f[:1]))
    n, rim = len(got), [(p, q) for f in three for p, q in zip(f, f[1:] + f[:1]) if edges[tuple(sorted((p, q)))] == 1]
    faces = [tuple(f[::-1]) for f in three] + [tuple(n + v for v in f) for f in three] + [(p, q, n + q, n + p) for p, q in rim]
    obj = mesh_from(name, [place(tuple(q), t) for t in (-0.04, depth) for q in got], faces, [floor, walls], [0] * (2 * len(three)) + [1] * len(rim), smooth=False)
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


def bowed(pts, place):
    """Whether an outline goes so far round the front's curve that a flat pane wouldn't fit it."""
    at = np.array([place(q, 0.0) for q in pts[:: max(1, len(pts) // 100)]])
    off = at - at.mean(0)
    return np.abs(off @ np.linalg.svd(off)[2][2]).max() > 0.015


def cutaway(k, spec, p, collection):
    """A piece cut out of a car, right across it or only `within` so far of its middle; or one out of each side of it, `along` so much of it (model/types.ts Car.cutaways)."""
    pts, r = [Vector(q) for q in spec["outline"]], spec["radius"]
    line = []
    for i, c in enumerate(pts):
        a, b = pts[i - 1] - c, pts[(i + 1) % len(pts)] - c
        d = min(r, a.length / 2.1, b.length / 2.1)
        s, e = c + a.normalized() * d, c + b.normalized() * d
        line += [s * (1 - t) ** 2 + c * 2 * t * (1 - t) + e * t * t for t in (j / 8 for j in range(9))]
    n, half, along = len(line), spec["within"] or 2.0, spec.get("along")
    ends = [[[(x, s * q.x, q.y) for q in line] for x in along] for s in (-1, 1)] if along else [[[(q.x, z, q.y) for q in line] for z in (-half, half)]]
    for a, b in ends:
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        obj = mesh_from(f"cutaway{k}", [Vector(q) for q in a + b], faces, [p.body if spec["color"] == "body" else p.named(spec["color"])], smooth=False)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method="EAR_CLIP")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(obj.data)
        bm.free()
        obj.hide_render = True
        obj.display_type = "WIRE"
        link(obj, collection)


def hollow_cutter(spec, p, collection):
    """The front's middle cut back between its sides (Form.hollow): the cut's
    floor is the front as painted, its walls the face's own colour."""
    rows = spec["rows"]
    # On down past the nose's foot, so the cut runs out below.
    rows = [{**rows[0], "y": rows[0]["y"] - 0.3}, *rows]
    columns = 28
    lowest = min(v for v in (r["y"] for r in rows[1:])) + 0.01
    verts = []
    for r in rows:
        inner = max(0.02, r["half"] - spec["ease"] - 0.01)
        for c in range(columns + 1):
            z = -r["half"] + 2 * r["half"] * c / columns
            x = nose_x_clamped(max(r["y"], lowest), max(-inner, min(inner, z)))
            verts.append((x, z, r["y"]))
    n = len(verts)
    verts += [(-0.9, z, y) for _, z, y in verts]
    at = lambda k, c, front=0: front * n + k * (columns + 1) + c
    last = len(rows) - 1
    floor = [(at(k, c), at(k, c + 1), at(k + 1, c + 1), at(k + 1, c)) for k in range(last) for c in range(columns)]
    faces = list(floor) + [(at(k, c, 1), at(k + 1, c, 1), at(k + 1, c + 1, 1), at(k, c + 1, 1)) for k in range(last) for c in range(columns)]
    for c in (0, columns):
        faces += [(at(k, c), at(k + 1, c), at(k + 1, c, 1), at(k, c, 1)) for k in range(last)]
    for k in (0, last):
        faces += [(at(k, c), at(k, c + 1), at(k, c + 1, 1), at(k, c, 1)) for c in range(columns)]
    walls = p.named(f"paint:{SCENE['colours']['face']}")
    obj = mesh_from("hollow", verts, faces, [p.front, walls], [0] * len(floor) + [1] * (len(faces) - len(floor)), smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


def followed(line, place, off=0.0002, least=0.008):
    """A closed line with points put in where what it's placed on curves between two of it."""
    def between(a, b, to, end):
        middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        at = place(middle, 0.0)
        if math.dist(a, b) < least or (at - (to + end) / 2).length < off:
            return []
        return [*between(a, middle, to, at), middle, *between(middle, b, at, end)]

    there = [place(q, 0.0) for q in line]
    return [q for k, a in enumerate(line) for q in (a, *between(a, line[(k + 1) % len(line)], there[k], there[(k + 1) % len(line)]))]


def groove(name, pts, place, width, depth, material, collection):
    """A narrow groove along a closed outline: a door's edge, a gangway door's."""
    check_outline(name, pts, place)
    line = followed(spaced(loosened(pts, 0.75 * width)), place)
    obj = ring_solid(name, moved(line, width / 2), moved(line, -width / 2), place, -0.3, depth, material, collection)
    obj.hide_render = True
    obj.display_type = "WIRE"
    return obj


def front_groove(name, pts, width, depth, material, collection):
    """A groove along a closed outline on the front, square to the skin as it's built: evenly, however unevenly that's faceted."""
    line = spaced(loosened(pts, 0.75 * width), 0.02)
    tree, ahead = skin(NOSE_AT[1]), Vector((1, 0, 0))
    ways = np.array([tree.ray_cast(Vector((NOSE_AT[0] - 3, *q)), ahead)[1] or -ahead for q in line])
    ways = sum(np.roll(ways, k, axis=0) for k in range(-4, 5))
    sides = [moved(line, side * width / 2) for side in (1, -1)]
    way = {q: Vector(w).normalized() for side in sides for q, w in zip(side, ways)}
    obj = ring_solid(name, *sides, lambda q, t: on_face(q, 0.0) - way[q] * t, -0.02, depth, material, collection)
    obj.hide_render, obj.display_type = True, "WIRE"
    return obj


def ring_solid(name, outer, inner, place, t0, t1, material, collection=None):
    """A solid ring between two outlines of the same count, from t0 to t1
    below the surface (negative stands proud of it)."""
    n = len(outer)
    loops = [[place(p, t0) for p in outer], [place(p, t1) for p in outer], [place(p, t0) for p in inner], [place(p, t1) for p in inner]]
    verts = [v for loop in loops for v in loop]
    o = [k * n for k in range(4)]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((o[0] + i, o[0] + j, o[2] + j, o[2] + i))
        faces.append((o[1] + i, o[3] + i, o[3] + j, o[1] + j))
        faces.append((o[0] + i, o[1] + i, o[1] + j, o[0] + j))
        faces.append((o[2] + i, o[2] + j, o[3] + j, o[3] + i))
    obj = mesh_from(name, verts, faces, [material], smooth=False)
    return link(obj, collection)


# How far down inside the opening a gasket's lip goes.
LIP = 0.004


def gasket(name, pts, place, material, radius=0.011, out=None):
    """A seal round an opening: a bead along its edge, half on the skin and
    half over the opening, with a lip down inside. `out` is how far it stands
    off the skin: as far as it's wide, unless it's said."""
    check_outline(name, pts)
    line, inner = followed(spaced(pts), place), min(radius, 0.7 * tightest(pts))
    bead = [((radius if k < 6 else inner) * math.cos(a), -CLEAR - (out or radius) * math.sin(a)) for k, a in ((k, math.radians(15 * k)) for k in range(13))]
    return ring(name, [[place(q, t) for q in moved(line, d)] for d, t in (*bead, (-inner, LIP), (-CLEAR, LIP), (-CLEAR, -CLEAR))], material)


# An edge that's rounded off is in five flats, and these are how far round it their corners are, in degrees. Each turns too
# little from the next to be an edge itself, and the first and the last least of all.
ROUND = (0, 12, 39, 51, 78, 90)


def rims(tall, by):
    """The heights that something `tall` goes up through when its two rims are rounded off by `by`, and how far in it is at each."""
    foot = [(by * (1 - math.sin(t)), by * (1 - math.cos(t))) for t in (math.radians(t) for t in reversed(ROUND))]
    return foot + [(tall - up, inset) for up, inset in reversed(foot)]


def lofted(name, loops, materials):
    """A solid through loops of places, one after another, all with as many: closed across the first and the last."""
    bm = bmesh.new()
    rings = [[bm.verts.new(q) for q in loop] for loop in loops]
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    # Where a corner's drawn in to a point, its places are one.
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    return evened(link(bpy.data.objects.new(name, me)))


def cylinder(name, start, end, radius, material, vertices=32):
    """A rod from start to end, its rims eased. Built from data, as `box` is:
    an operator call updates the whole scene."""
    a, b = Vector(start), Vector(end)
    d = b - a
    tall, by = d.length, min(radius * 0.25, 0.012, d.length / 3)
    # As many sides as it takes to look round.
    sides = max(24, vertices, math.ceil(math.sqrt(2100 * radius)))
    ring = [(math.cos(t), math.sin(t)) for t in (k / sides * math.tau for k in range(sides))]
    obj = lofted(name, [[(x * (radius - inset), y * (radius - inset), z - tall / 2) for x, y in ring] for z, inset in rims(tall, by)], [material])
    obj.location = (a + b) / 2
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return obj


def sphere(name, centre, radius, material, scale=(1, 1, 1)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=radius)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.shade_smooth()
    obj = link(bpy.data.objects.new(name, me))
    obj.location = centre
    obj.scale = scale
    return obj


def closed(obj):
    """Whether a mesh is watertight: every edge between exactly two faces."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ok = all(e.is_manifold for e in bm.edges)
    bm.free()
    return ok


def box(name, x0, x1, y0, y1, z0, z1, material, bevel=0.03):
    """An axis-aligned box in Blender coordinates, its edges rounded."""
    # Built from data, not operators: each operator call updates the whole scene (0.6 s a box).
    x, y, z = (abs(b - a) / 2 for a, b in ((x0, x1), (y0, y1), (z0, z1)))
    by = min(bevel, x / 1.05, y / 1.05, z / 1.05)
    if by:
        corners = [(sx, sy, [(math.cos(t), math.sin(t)) for t in (math.radians(t) + turn for t in ROUND)]) for sx, sy, turn in ((1, 1, 0.0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, math.pi * 1.5))]
        loops = [[(sx * (x - by) + c * (by - inset), sy * (y - by) + s * (by - inset), up - z) for sx, sy, arc in corners for c, s in arc] for up, inset in rims(2 * z, by)]
    else:
        loops = [[(sx * x, sy * y, up) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for up in (-z, z)]
    obj = lofted(name, loops, [material])
    obj.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return obj


# --- The shells --------------------------------------------------------------------------

# Each shell with cuts, as it was before them.
UNCUT = {}


def load_shell(car, material):
    base = os.path.join(SRC, car["mesh"])
    v = np.fromfile(base + ".v.bin", dtype=np.float32).reshape(-1, 3)
    q = np.fromfile(base + ".q.bin", dtype=np.uint32).reshape(-1, 4)
    t = np.fromfile(base + ".t.bin", dtype=np.uint32).reshape(-1, 3)
    verts = np.stack([v[:, 0], v[:, 2], v[:, 1]], axis=1)
    obj = mesh_from(car["mesh"], verts, [*map(tuple, halved(verts, q).tolist()), *map(tuple, t.tolist())], [material])
    # A faceted front's creases are a few narrow faces: left soft, their shading runs out in teeth over the flat faces beside them.
    folds = car.get("folds", {})
    if not folds.get("only"):
        obj.data.set_sharp_from_angle(angle=math.radians(14 if car.get("crisp") else 50))
    if folds:
        sharpen(obj.data, folds, car["mesh"])
    if car.get("creases"):
        crease(obj.data, car["x0"], car["creases"])
    for c in car.get("corners", []):
        corner(obj.data, car["x0"] if car["nose"] else car["x0"] + car["length"], 1 if car["nose"] else -1, c)
    if car.get("cuts"):
        UNCUT[car["mesh"]] = obj.data.copy()
        slice_off(obj.data, car["cuts"], car["x0"], car["mesh"])
    return link(obj)


def finer(me, near, length=0.012):
    """Cuts the shell's edges short enough to turn a tight curve, where `near` says."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for _ in range(4):
        long = [e for e in bm.edges if e.calc_length() > length and near((e.verts[0].co + e.verts[1].co) / 2)]
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()


def corner(me, x0, way, c):
    """Turns a soft convex edge along a line on both sides of the nose (Car.corners)."""
    reach, soft = c["reach"], c["soft"]

    def along(points, t):
        while len(points) > 1:
            points = [[a + (b - a) * t for a, b in zip(p, q)] for p, q in zip(points, points[1:])]
        return points[0]

    line = [along(curve, i / 100) for curve in (c["line"], *c.get("then", [])) for i in range(101)]
    if "sunk" in c:
        sunk_panel(me, x0, way, line, c)
        return
    xs, zs = [x0 + way * q[0] for q in line], [q[1] for q in line]
    near = lambda v: min(xs) - reach - 0.05 < v.x < max(xs) + reach + 0.05 and min(zs) - reach < v.z < max(zs) + reach and abs(v.y) > 0.6
    finer(me, near)
    bm = bmesh.new()
    bm.from_mesh(me)
    shell = BVHTree.FromBMesh(bm)
    bm.free()
    moves = []
    for side in (-1.0, 1.0):
        on = []
        for x, z, rise in line:
            hit, normal, *_ = shell.ray_cast(Vector((x0 + way * x, 3.0 * side, z)), Vector((0.0, -side, 0.0)))
            if hit:
                on.append((hit, normal, rise))
        # One direction eased along the line, not each vertex's own, which jitters with the facets and dents the skin.
        eased = [sum((n for _, n, _ in on[max(0, i - 8) : i + 9]), Vector()).normalized() for i in range(len(on))]
        points = []
        for ((a, _, ra), (b, _, rb)), na, nb in zip(zip(on, on[1:]), eased, eased[1:]):
            n = max(1, math.ceil((b - a).length / 0.002))
            points += [(a.lerp(b, i / n), na.lerp(nb, i / n).normalized(), ra + (rb - ra) * i / n) for i in range(n)]
        tree = KDTree(len(points))
        for i, (q, *_) in enumerate(points):
            tree.insert(q, i)
        tree.balance()
        for vertex in me.vertices:
            v = vertex.co
            if v.y * side <= 0.0 or not near(v):
                continue
            _, i, away = tree.find(v)
            q = math.sqrt(away * away + soft * soft) - soft
            if q >= reach:
                continue
            _, out, rise = points[i]
            # Only the outer skin: nothing set inside the shell moves with it.
            hit = shell.ray_cast(v + out * 0.3, -out)[3]
            if hit is None or abs(hit - 0.3) > 0.008:
                continue
            moves.append((vertex, out * (rise * (1 - q / reach) ** 2)))
    for vertex, shift in moves:
        vertex.co += shift
    me.update()


def sunk_panel(me, x0, way, line, c):
    """Leans in the skin under a line (Car.corners, `sunk`), on both sides: a panel with that line for its edge."""
    sunk, reach, soft = c["sunk"], c["reach"], c["soft"]
    back, top = max(q[0] for q in line), max(q[1] for q in line)
    foot = top - reach
    edge = [(q[0], q[1]) for q in line]
    loop = edge + [(edge[-1][0], foot - 0.1), (back, foot - 0.1)]
    (ax, ad), (bx, bd) = sunk["depth"]
    xs = [x0 + way * q[0] for q in edge]
    near = lambda v: min(xs) - 0.05 < v.x < max(xs) + 0.05 and foot - 0.12 < v.z < top + 0.04 and abs(v.y) > 0.6

    # Even rows along the level edge and small faces round its bends, or a reflection across it comes out ragged.
    bm = bmesh.new()
    bm.from_mesh(me)
    for row in (-3, -2, -1, 0, 1):
        faces = [f for f in bm.faces if near(f.calc_center_median())]
        geom = list({*faces, *(e for f in faces for e in f.edges), *(v for f in faces for v in f.verts)})
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, top + row * soft), plane_no=(0, 0, 1), dist=1e-5)
    bm.to_mesh(me)
    bm.free()
    finer(me, near)
    bend = [x0 + way * q[0] for q in edge if q[1] < top - 0.002]
    finer(me, lambda v: near(v) and min(bend) - 0.05 < v.x < max(bend) + 0.1, 0.006)

    tree = KDTree(400 * (len(edge) - 1))
    for i, ((px, py), (qx, qy)) in enumerate(zip(edge, edge[1:])):
        for k in range(400):
            tree.insert((px + (qx - px) * k / 400, py + (qy - py) * k / 400, 0), 400 * i + k)
    tree.balance()

    def inside(x, h):
        hits = False
        for (px, py), (qx, qy) in zip(loop, loop[1:] + loop[:1]):
            if (py > h) != (qy > h) and x < px + (qx - px) * (h - py) / (qy - py):
                hits = not hits
        return hits

    bm = bmesh.new()
    bm.from_mesh(me)
    shell = BVHTree.FromBMesh(bm)
    bm.free()
    moves = []
    for vertex in me.vertices:
        v = vertex.co
        if not near(v):
            continue
        x, h = (v.x - x0) * way, v.z
        if not inside(x, h):
            continue
        s = math.sqrt(tree.find((x, h, 0))[2] ** 2 + soft * soft) - soft
        d = (ad + (bd - ad) * min(1.0, max(0.0, (x - ax) / (bx - ax)))) * min(1.0, s / reach)
        # At the back it comes out again on a slant: from the line's end to `back` further forward at its foot.
        from_end = sunk["back"] * min(1.0, max(0.0, (top - h) / reach))
        if x > back - from_end:
            d *= max(0.0, back - x) / max(from_end, 1e-6)
        if h < foot:
            d *= max(0.0, (h - foot + 0.1) / 0.1)
        out = Vector((0.0, 1.0 if v.y > 0 else -1.0, 0.0))
        # Only the outer skin: nothing set inside the shell moves with it.
        hit = shell.ray_cast(v + out * 0.3, -out)[3]
        if d > 0 and hit is not None and abs(hit - 0.3) <= 0.008:
            moves.append((vertex, -out * d))
    for vertex, shift in moves:
        vertex.co += shift
    me.update()


# The furthest a cut may stand inside the skin it takes off (metres): more, and a number in it is wrong.
DEEPEST_CUT = 0.2


def slice_off(me, cuts, x0, name):
    """Takes off a shell what stands beyond each of a car's cuts (Car.cuts),
    and closes it with a flat face, hard round its edge."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for i, cut in enumerate(cuts):
        for side in (1, -1) if cut.get("both") else (1,):
            a, b, c = (Vector((x0 + x, side * z, y)) for x, y, z in cut["through"])
            normal = (b - a).cross(c - a)
            what = f"{name}: cut {i}{' (its mirror image)' if side < 0 else ''}"
            if normal.length < 1e-6:
                raise ValueError(f"{what}: its three points are in a line")
            normal.normalize()
            # What goes is whatever's on the far side from the middle of the car.
            lo, hi = (Vector([f(v.co[k] for v in bm.verts) for k in range(3)]) for f in (min, max))
            if normal.dot((lo + hi) / 2 - a) > 0:
                normal.negate()
            deepest = max(normal.dot(v.co - a) for v in bm.verts)
            if deepest < 1e-4:
                raise ValueError(f"{what}: it misses the body")
            if deepest > DEEPEST_CUT:
                raise ValueError(f"{what}: it would take {deepest:.2f} m off the body, and a cut takes no more than {DEEPEST_CUT}")
            open_before = sum(e.is_boundary for e in bm.edges)
            result = bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=a, plane_no=normal, clear_outer=True, dist=1e-5)
            rim = [e for e in result["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid and e.is_boundary]
            made = bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"]
            if sum(e.is_boundary for e in bm.edges) > open_before:
                raise ValueError(f"{what}: what it leaves open can't be closed")
            for f in bmesh.ops.triangulate(bm, faces=made)["faces"]:
                f.smooth = False
            for e in rim:
                e.smooth = False
    bm.to_mesh(me)
    bm.free()


def sharpen(me, folds, name):
    """Leaves the edges running along a car's named folds sharp (Car.folds)."""
    co = [v.co for v in me.vertices]
    ends = [(co[a], co[b]) for a, b in (e.vertices for e in me.edges)]
    runs = [(f"height {h}", lambda p, h=h: abs(p.z - h) < 1e-3) for h in folds.get("y", ())]
    if "centre" in folds:
        runs.append(("the centre line", lambda p: abs(p.y) < 1e-4 and p.z < folds["centre"]))
    if not runs:
        raise ValueError(f"{name}: `folds` names no heights and no centre line")
    for what, on in runs:
        found = [i for i, (a, b) in enumerate(ends) if on(a) and on(b)]
        if not found:
            raise ValueError(f"{name}: no edges to fold along {what}")
        for i in found:
            me.edges[i].use_edge_sharp = True


def crease(me, x0, lines):
    """Leaves the edges along lines seen from ahead sharp, on the nose (shell.ts `creasesOf`)."""
    co = column(me.vertices, "co", np.float32, 3)
    ends = column(me.edges, "vertices", np.int32, 2)
    at = np.stack([np.abs(co[:, 1]), co[:, 2]], axis=1)
    near = co[:, 0] < x0 + 1.5
    mid = np.zeros(len(ends), bool)
    between = (at[ends[:, 0]] + at[ends[:, 1]]) / 2
    for line in lines:
        a = np.array(line)
        ab = np.roll(a, -1, axis=0) - a

        def far(p):
            t = np.clip(((p[:, None] - a) * ab).sum(2) / np.maximum((ab**2).sum(1), 1e-12), 0, 1)
            return np.linalg.norm(p[:, None] - a - t[..., None] * ab, axis=2).min(1)

        here = np.zeros(len(co), bool)
        here[near] = far(at[near]) < 3e-4
        both = np.nonzero(here[ends].all(1))[0]
        mid[both[far(between[both]) < 0.002]] = True
    sharp = column(me.edges, "use_edge_sharp", bool) | mid
    me.edges.foreach_set("use_edge_sharp", sharp)


def halved(verts, quads):
    """Each of some four-cornered faces as two triangles, the way that bends it less: left to themselves, some of what reads the mesh would cut it one way and some the other."""
    ways = np.array([[[0, 1, 2], [0, 2, 3]], [[0, 1, 3], [1, 2, 3]]])
    three = verts[quads[:, ways]].astype(float)
    normal = np.cross(three[..., 1, :] - three[..., 0, :], three[..., 2, :] - three[..., 0, :])
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-12)
    second = (normal[:, 1, 0] * normal[:, 1, 1]).sum(1) > (normal[:, 0, 0] * normal[:, 0, 1]).sum(1) + 1e-7
    return quads[np.arange(len(quads))[:, None, None], ways[second.astype(int)]].reshape(-1, 3)


def antenna(a, p):
    """A small aerial dome on the nose's top, `at` back from the tip and `r` across; with `lamp`, a marker lamp's grey lens in a black rim."""
    x, r = a["at"], a["r"]
    top = caster(lambda o: first_x(o) < x)
    place = lambda q, t: top(Vector((*q, H["roof"] + 1)), Vector((0, 0, -1)))[0] - Vector((0, 0, t))
    # Its middle, out to 0.72 of its width, is the lens where it's a lamp.
    dome("antenna", (x, 0.0), (r, r), place, 0.025 * r / 0.09, 0.01 * r / 0.09, p.black, lens=(0.72, p.named("paint:#4B4F57")) if a["lamp"] else None)


def dome(name, c, half, place, out, sunk, material, around=48, rings=12, lens=None):
    """The top of an egg that's sunk in a surface so far: `half` as wide each way, and `out` from the surface at its middle.
    `lens`: (how much of its width, material) its middle is made of instead."""
    rim = math.acos(sunk / (out + sunk))
    ring_at = lambda a, t: [place((c[0] + half[0] * math.sin(a) * math.cos(b), c[1] + half[1] * math.sin(a) * math.sin(b)), -t) for b in (math.tau * i / around for i in range(around))]
    turns = [rim * k / rings for k in range(1, rings + 1)]
    loops = [ring_at(a, max(CLEAR, (out + sunk) * math.cos(a) - sunk)) for a in turns] + [ring_at(a, CLEAR) for a in turns[-2::-1]]
    verts = [place(c, -out), *(v for loop in loops for v in loop), place(c, -CLEAR)]
    last = len(verts) - 1
    faces = [(0, 1 + i, 1 + (i + 1) % around) for i in range(around)] + [(last, last - around + (i + 1) % around, last - around + i) for i in range(around)]
    faces += [(k + i, k + (i + 1) % around, k + around + (i + 1) % around, k + around + i) for k in range(1, last - around, around) for i in range(around)]
    if not lens:
        return made(name, verts, faces, [material])
    # The top fan and the rings over it that lie within the lens's width: the outer loops (turns) go out as sin(a) does.
    inner = sum(1 for a in turns if math.sin(a) <= lens[0] + 1e-9)
    which = [1] * around + [1 if (j // around) < inner - 1 else 0 for j in range(len(faces) - 2 * around)] + [0] * around
    # faces are: the top fan, the bottom fan, then the rings in order; put the bottom fan's indices last to match.
    order = faces[:around] + faces[2 * around :] + faces[around : 2 * around]
    return made(name, verts, order, [material, lens[1]], which)


def grab_rails(k, door, p):
    """Grab rails up both sides of a cab door."""
    for dx in (-door["w"] / 2 - 0.07, door["w"] / 2 + 0.07):
        rails(f"grab rail{k}", door["x"] + dx, door["lo"] + 0.336, door["hi"] - 0.236, 0.014, 0.059, 0.0, p.steel_bright)


def handrail(k, rail, p):
    """An upright rail up both sides, on its own or let into a slot."""
    rails(f"handrail{k}", rail["x"], *rail["span"], rail["w"] / 2, rail["out"], RAIL_SLOT if rail.get("slot") else 0.0, p.named(rail["color"]))


# How deep the slots are that rails are let into, and how far behind them a hand goes.
RAIL_SLOT = 0.05
BEHIND_RAIL = 0.006


def rails(name, x, lo, hi, half, out, deep, material):
    """A rail up each side from lo to hi, following it, `out` from it at the furthest, and fixed to it, or to what's `deep` behind it."""
    thick = min(half, (out + deep - BEHIND_RAIL) / 2)
    stand = out - thick
    # It may go on below the side, but it's fixed above where that turns under.
    low = H["bottom"] + 0.12
    ends = max(lo, low), hi
    for side in (-1, 1):
        at = lambda y, t: Vector((x, side * (out_at(x, max(y, low), side) + t), y))
        foot = lambda v: Vector((v.x, side * (out_at(v.x, v.z, side) - deep + CLEAR), v.z))
        up = lambda a, b: [at(a + (b - a) * i / 8, stand) for i in range(9)]
        if stand + deep > 2.2 * thick:
            # There's room for it to bend in at each end.
            a, b = ends[0] + thick, ends[1] - thick
            line = bent([at(a, -deep), *up(a, b), at(b, -deep)], min(2.5 * thick, stand + deep))
            bar(name, line, (half, thick), material, start=foot, end=foot, across=(1, 0, 0))
        else:
            # It's on a post at each end, as in photos: posts further in left its ends in the air.
            posts = [bar("post", [at(y, -deep), at(y, stand)], 0.6 * thick, material, start=foot) for y in (ends[0] + thick, ends[1] - thick)]
            weld(name, [bar("rail", up(lo, hi), (half, thick), material, across=(1, 0, 0), domed=True), *posts])


def out_at(x, y, side, cut=False):
    """How far out from the centre line the skin of the car at x is, on one side: before anything was cut out of it, or after."""
    hit = skin(car_of(x), cut).ray_cast(Vector((x, side * 4, y)), Vector((0, -side, 0)))[0]
    return side_z(x, y) if hit is None else abs(hit.y)


def on_skin(side, cut=False):
    """Places [x, y] on a side as it's built, `t` metres in from it."""
    return lambda p, t: Vector((p[0], side * (out_at(p[0], p[1], side, cut) - t), p[1]))


def side_plated(name, xs, ys, side, out, material, inset=0.0, on=0.0, ease=0.0, cut=False):
    """A plate on the train's side, following it up and, on a nose's flank, along: `out` thick, with its back on the side or `on` so far from it, on another. Says how far from the side it reaches. Gives it, and that."""
    place = on_side(side, inset) if inset else on_skin(side, cut)
    # It stops where the side turns under.
    x, (lo, hi) = sum(xs) / 2, ys
    while lo < hi - 0.02 and abs(place((x, lo + 0.004), 0).y) - abs(place((x, lo), 0).y) > 0.004:
        lo += 0.004
    grid = oblong(*xs, lo, hi, across=max(2, round((xs[1] - xs[0]) / 0.12)))
    # It's clear of the ridges where the skin turns between its points.
    rows = [[(q, abs(place(q, 0).y)) for q in row] for row in grid(0.0)]
    ends = [pair for row in rows for pair in zip(row, row[1:])] + [pair for a, b in zip(rows, rows[1:]) for pair in (*zip(a, b), *zip(a, b[1:]))]
    on += max(0.0, *(abs(place(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), 0).y) - (a + b) / 2 for (p, a), (q, b) in ends))
    return plate(name, grid, place, -on - out, -on - CLEAR, material, ease), on + out


def side_plate(*args, **more):
    """The same, saying only how far from the side it reaches."""
    return side_plated(*args, **more)[1]


def sink_roof(p, shells):
    """Lowers the roof between the rails (Form.roofWell) to the profile of their inner sides."""
    spec = SCENE.get("roofWell")
    if not spec:
        return
    profile = spec["profile"]
    inner, floor = profile[0]
    outer = profile[-1][0]

    def ceiling(across):
        for (a, low), (b, high) in zip(profile, profile[1:]):
            if across <= b:
                return low + (high - low) * max(0.0, across - a) / (b - a)
        return math.inf

    grey = p.named(f"paint:{spec['floor']}")
    for shell in shells:
        shell.data.materials.append(grey)
        bm = bmesh.new()
        bm.from_mesh(shell.data)
        cuts = [((0, z * side, 0), (0, 1, 0)) for z, _ in profile for side in (-1, 1)] + [((0, 0, floor), (0, 0, 1))]
        for co, no in cuts:
            faces = [f for f in bm.faces if f.calc_center_median().z > floor - 0.15 and abs(f.calc_center_median().y) < outer + 0.15]
            geom = list({*faces, *(e for f in faces for e in f.edges), *(v for f in faces for v in f.verts)})
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, dist=1e-5)
        flat = [f for f in bm.faces if min(v.co.z for v in f.verts) > floor - 1e-4 and abs(f.calc_center_median().y) < inner]
        for v in bm.verts:
            if v.co.z > floor:
                v.co.z = min(v.co.z, ceiling(abs(v.co.y)))
        for f in flat:
            f.material_index = len(shell.data.materials) - 1
        # An end's faces above the floor are flattened to nothing, and would shade whatever's beside them.
        bmesh.ops.dissolve_degenerate(bm, dist=2e-4, edges=[e for e in bm.edges if min(v.co.z for v in e.verts) > floor - 1e-3])
        for f in bm.faces:
            if min(v.co.z for v in f.verts) > floor - 1e-3 and max(v.co.z for v in f.verts) < floor + 1e-3:
                f.smooth = False
        bm.to_mesh(shell.data)
        bm.free()


def cut_joints(shells):
    """Cuts each joint (Form.joints) flat through the skin, as a painted slot."""
    spec = SCENE.get("joints")
    if not spec:
        return
    black = materials.unlit("body joint", srgb(spec["color"]))
    half = spec["width"] / 2
    for shell, car in zip(shells, SCENE["cars"]):
        ends = ([(car["x0"], 1)] if car["nose"] else []) + ([(car["x0"] + car["length"], -1)] if car["tail"] else [])
        if not ends:
            continue
        shell.data.materials.append(black)
        bm = bmesh.new()
        bm.from_mesh(shell.data)
        for tip, way in ends:
            for line in spec["lines"]:
                for i, ((ax, ay), (bx, by)) in enumerate(zip(line["at"], line["at"][1:])):
                    long = math.hypot(bx - ax, by - ay)
                    along, over = ((bx - ax) / long, (by - ay) / long), ((ay - by) / long, (bx - ax) / long)

                    # Past a bend as well, or the two strips leave a notch on its outer side.
                    lead, tail = (half if i else 0), (half if i < len(line["at"]) - 2 else 0)

                    def on(face, reach, lead=0.0, tail=0.0):
                        c = face.calc_center_median()
                        x, h = (c.x - tip) * way - ax, c.z - ay
                        return abs(c.y) >= line["across"] and -reach - lead <= x * along[0] + h * along[1] <= long + reach + tail and abs(x * over[0] + h * over[1]) <= max(reach, half - 1e-4)

                    for side in (-half, half):
                        faces = [f for f in bm.faces if on(f, 0.15)]
                        geom = list({*faces, *(e for f in faces for e in f.edges), *(v for f in faces for v in f.verts)})
                        at = (tip + way * (ax + over[0] * side), 0, ay + over[1] * side)
                        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=at, plane_no=(way * over[0], 0, over[1]), dist=1e-5)
                    for face in bm.faces:
                        if on(face, 0.0, lead, tail):
                            face.material_index = len(shell.data.materials) - 1
        bm.to_mesh(shell.data)
        bm.free()


def car_of(x):
    """Which car is at x."""
    cars = SCENE["cars"]
    return next((i for i, car in enumerate(cars[:-1]) if x < car["x0"] + car["length"] + 0.3), len(cars) - 1)


def build(p):
    """Builds the shells with everything set into them. `p` is the palette."""
    shells = [load_shell(car, p.body) for car in SCENE["cars"]]
    WHOLE.update((shell.name, shell.data) for shell in shells)
    cuts = [bpy.data.collections.new(f"cuts{i}") for i in range(len(shells))]
    for c in cuts:
        bpy.context.scene.collection.children.link(c)
    sink_roof(p, shells)
    cut_joints(shells)
    glazing(p, cuts)
    doors(p, cuts)
    for i, (car, shell) in enumerate(zip(SCENE["cars"], shells)):
        if car.get("crownJoint"):
            crown_joint(car, shell, p, cuts[i])
    if FEATURES.get("clearSaloon"):
        saloon_inside()
    for k, rail in enumerate(FEATURES.get("handrails", [])):
        if rail.get("slot"):
            w, (lo, hi) = rail["slot"] / 2, rail["span"]
            for side in (-1, 1):
                cutter_rows(f"rail slot{k}", rounded_rect(rail["x"] - w, lo - 0.02, rail["x"] + w, hi + 0.02, w * 0.6), on_side(side), RAIL_SLOT, p.black, p.black, cuts[car_of(rail["x"])], PITCH)
        handrail(k, rail, p)

    for k, b in enumerate(FEATURES["blisters"]):
        for side in (-1, 1):
            dome(f"blister{k}", (b["x"], b["y"]), (b["w"] / 2, b["h"] / 2), on_skin(side), b["out"], 0.02, p.named(b["color"]))

    if SCENE["decals"]:
        cladding.build(SCENE["decals"], p, shells[0].data, skin(0), cuts[0])

    if SCENE["antenna"] is not None:
        antenna(SCENE["antenna"], p)

    if (FEATURES["face"] or {}).get("recess"):
        import recess

        face = FEATURES["face"]
        cuts_into = bpy.data.collections.new("front glass")
        bpy.context.scene.collection.children.link(cuts_into)
        recess.cut(face["recess"], p, shells[0], 0, cuts_into, screen_glass(face, p), screen_glass(face, p, backed=True), face.get("swell"))
        WHOLE[shells[0].name] = shells[0].data
        # Anything asked for before now stood on the front without it.
        skin.cache_clear()

    face = FEATURES["face"]
    if face:
        face = {**face, **{what: alike(face[what]) for what in ("screens", "screenPanes", "lamps", "grilles") if face.get(what)}}
    if face and face.get("hollow"):
        hollow_cutter(face["hollow"], p, cuts[0])
    # The same front again, on a tram coupled behind the first: its lamps off, and no number.
    fronts = [(0, 0.0, face), *((cab["car"], cab["x"], {**face, "number": None}) for cab in SCENE.get("cabs", []))] if face else []
    for car, x, view in fronts:
        NOSE_AT[:] = x, car
        front_details(view, p, cuts[car])
        if materials.GLASS == "clear":
            cab_hollow(view, p, cuts[car])

    for k, c in enumerate(FEATURES.get("cutaways", [])):
        cutaway(k, c, p, cuts[c["car"]])

    for i, car in enumerate(SCENE["cars"]):
        for k, q in enumerate(car.get("pockets", [])):
            pocket(f"pocket{i}.{k}", car["x0"], q, p.named(f"paint:{q['color']}") if q.get("color") else p.black, cuts[i])

    for shell, collection in zip(shells, cuts):
        if collection.objects:
            cut_out(shell, collection, p.body)

    # What's fixed to the cars, now that they're the shape they'll be.
    side_fittings(p)
    for car, x, view in fronts:
        NOSE_AT[:] = x, car
        front_fittings(view, p)
        if materials.GLASS == "clear":
            cab_inside(view)
            cab_seen(view, shells[car])
        panes_bare(view, shells[car])
    NOSE_AT[:] = 0.0, 0
    return shells


def pocket(name, x0, q, material, collection):
    """An opening sunk into a side (Car.pockets)."""
    outline = rounded([(x0 + x, y) for x, y in q["outline"]], 0.004)
    ys = [y for _, y in outline]
    lo, hi, (foot, top) = min(ys), max(ys), q["depth"]
    if hi - lo <= 0:
        raise ValueError(f"{name}: a pocket's outline has no height")
    if min(foot, top) <= 0:
        raise ValueError(f"{name}: a pocket's depth at its foot and at its top must both be more than 0, not {foot} and {top}")
    for side in {"both": (-1, 1), "near": (-1,), "far": (1,)}[q.get("sides", "both")]:
        place = on_skin(side)
        sloped = lambda at, t: place(at, t * (foot + (top - foot) * (at[1] - lo) / (hi - lo)) / top if t > 0 else t)
        cutter_rows(name, outline, sloped, top, material, material, collection, PITCH)


def alike(outlines):
    """Outlines on the front, each on its far side the very same as its like on the near side."""
    middle = lambda line: [sum(q[i] for q in line) / len(line) for i in (0, 1)]
    out = []
    for line in outlines:
        z, y = middle(line)
        like = min(outlines, key=lambda other: math.dist(middle(other), (-z, y)))
        out.append([(-a, b) for a, b in reversed(like)] if like is not line and z > 0 and math.dist(middle(like), (-z, y)) < 0.02 else line)
    return out


GRILLE_PROUD, GRILLE_PITCH, GRILLE_HOLE, GRILLE_DEEP, GRILLE_FRAME = 0.018, 0.032, 0.0105, 0.01, 0.032  # A grille of round holes: 345041 close up.


def grille(k, outline, boss, material):
    """A perforated grille: a panel standing a little proud of the face, rows of round holes let into it, offset
    row to row, none within `boss` of its middle, where a badge goes."""
    panel = cover(f"face grille{k}", spaced(outline, 0.03), on_face, -GRILLE_PROUD, -CLEAR, material)
    z0, z1, y0, y1 = bounds(outline)
    mid = ((z0 + z1) / 2, (y0 + y1) / 2)
    # A plain frame round the holes.
    edge = GRILLE_HOLE + GRILLE_FRAME
    holes = []
    rows = int((y1 - y0 - 2 * edge) / (GRILLE_PITCH * 0.87)) + 1
    for i in range(rows):
        y = y0 + edge + i * GRILLE_PITCH * 0.87
        z = z0 + edge + (GRILLE_PITCH / 2 if i % 2 else 0.0)
        while z <= z1 - edge:
            if math.dist((z, y), mid) > boss + GRILLE_HOLE + 0.006 and holds(outline, [(z, y)]) and all(holds(outline, [q]) for q in circle((z, y), edge, 8)):
                holes.append(bar("hole", [on_face((z, y), -GRILLE_PROUD - 0.01), on_face((z, y), -GRILLE_PROUD + GRILLE_DEEP)], GRILLE_HOLE, material, sides=16))
            z += GRILLE_PITCH
    if not holes:
        return panel
    from forms import joined  # forms is built on this module

    cutter = joined("holes", holes)
    out = fit(panel, cutter)
    bpy.data.objects.remove(cutter, do_unlink=True)
    out.name = f"face grille{k}"
    return out


def raised(k, r, face, p):
    """A panel standing proud of the face and following its curve, with a hole a little larger than each pocket,
    grille, screw head and lamp housing inside it, so they're set in it as on the real thing. One with a colour of its
    own is that paint, its edges rounded."""
    line, inside = r["outline"], lambda o: holds(r["outline"], o)
    paint = p.named(f"paint:{r['color']}") if r.get("color") else p.black
    lift = r.get("lift", 0.0)
    panel = cover(f"raised panel{k}", spaced(line, 0.03), on_face, -r["depth"], -max(lift, CLEAR), paint)
    holes = [moved(o["outline"], 0.004) for o in face.get("pockets") or [] if inside(o["outline"])]
    holes += [moved(o, 0.004) for o in face.get("grilles") or [] if inside(o)]
    holes += [circle(tuple(s["at"]), s["r"] + 0.003, 16) for s in face.get("screws") or [] if inside([tuple(s["at"])])]
    # Only a panel with its own paint or lift: another class's black one laps its lamps' housings as it was built.
    if r.get("color") or lift:
        holes += [moved(lamp_housing(face, i), 0.002) for i, o in enumerate(face["lamps"]) if inside(o)]
    if holes:
        from forms import joined  # forms is built on this module

        cutter = joined("holes", [cover("hole", spaced(o, 0.02), on_face, -r["depth"] - 0.02, 0.02, paint) for o in holes])
        panel = fit(panel, cutter)
        bpy.data.objects.remove(cutter, do_unlink=True)
        panel.name = f"raised panel{k}"
    if lift:
        spacer = cover(f"raised spacer{k}", spaced(offset(line if signed_area(line) > 0 else line[::-1], -lift), 0.03), on_face, -lift - CLEAR, -CLEAR, paint)
        if holes:
            cutter = joined("holes", [cover("hole", spaced(o, 0.02), on_face, -r["depth"] - 0.02, 0.02, paint) for o in holes])
            spacer = fit(spacer, cutter)
            bpy.data.objects.remove(cutter, do_unlink=True)
            spacer.name = f"raised spacer{k}"
    if r.get("color"):
        ease = panel.modifiers.new("ease", "BEVEL")
        ease.width, ease.segments, ease.limit_method, ease.angle_limit = 0.008, 4, "ANGLE", math.radians(40)
    return panel


def lone(obj, line, outlines):
    """Says so if a part of the front that's on one side has none like it on the other; `line` is its outline, of these."""
    z0, z1, *ys = bounds(line)
    if not any(math.dist(bounds(other), (-z1, -z0, *ys)) < 0.005 for other in outlines):
        obj["one side"] = True


def recoloured(part, otherwise, material):
    """`otherwise`, unless the class gives this part of what's drawn black a colour of its own (model/types.ts blackParts)."""
    colour = ((FEATURES.get("face") or {}).get("blackParts") or {}).get(part)
    return material(colour) if colour else otherwise


def painted(p, part, otherwise):
    return recoloured(part, otherwise, lambda c: p.named(f"paint:{c}"))


def sealed(p, otherwise=None):
    return recoloured("seal", otherwise or p.rubber, p.rubbery)


def saloon_inside():
    """What clear saloon glass shows, placed by the class's own doors and saloon windows: a floor, a seat under each
    bay of a window (none where they stand along the sides) and poles and rails by the doors. The cab has its own."""
    floor = materials.inside_paint("inside floor", "#2E3136", 0.2)
    seat = materials.inside_paint("inside seat", "#2B3A66", 2.5)
    rest = materials.inside_paint("inside headrest", "#CFC4AA", 1.0)
    pole = materials.inside_paint("inside pole", "#F2B705", 2.4)
    faint = materials.inside_paint("inside far pole", "#8A7020", 0.9)
    doors = [d for d in FEATURES["doors"] if not d.get("cab")]
    panes = [bounds(q) for q, saloon in zip(FEATURES["panes"], FEATURES["framed"]) if saloon]
    if not panes:
        return
    deck = min((d["lo"] for d in doors), default=H["window"][0] - 1.1) + 0.1
    # How far out the seats reach, clear of the sides.
    out = HALF - 0.2
    spans = {}
    for k, (x0, x1, sill, _) in enumerate(panes):
        a, b = spans.get(car_of((x0 + x1) / 2), (x0, x1))
        spans[car_of((x0 + x1) / 2)] = (min(a, x0), max(b, x1))
        if SCENE["along"]:
            continue
        # An upper deck's seats stand on its own floor.
        foot = max(deck, sill - 1.0)
        bays = max(1, round((x1 - x0) / 0.85))
        for j in range(bays):
            x = x0 + (x1 - x0) * (j + 0.5) / bays
            for s in (-1, 1):
                box(f"inside seat{k}.{j}.{s}", x - 0.07, x + 0.07, s * 0.45, s * out, foot, sill + 0.12, seat, 0.05)
                for i, (u, v) in enumerate(((0.52, 0.74), (0.82, 1.04))):
                    box(f"inside headrest{k}.{j}.{s}.{i}", x - 0.08, x + 0.08, s * u * out / 1.12, s * v * out / 1.12, sill + 0.05, sill + 0.24, rest, 0.04)
    for c, (a, b) in spans.items():
        box(f"inside floor{c}", a, b, -out, out, deck - 0.05, deck, floor, 0)
    # The partition behind each cab, or its clear windows would show the seats.
    for c, car in enumerate(SCENE["cars"]):
        for x, there in ((car["x0"] + 1.9, car["nose"]), (car["x0"] + car["length"] - 1.9, car["tail"])):
            if there:
                box(f"inside partition{c}.{x:.0f}", x - 0.02, x + 0.02, -HALF + 0.1, HALF - 0.1, deck, max(q[3] for q in panes), floor, 0)
    top, hand = max(q[3] for q in panes) - 0.05, min(q[2] for q in panes) + 0.4
    for k, door in enumerate(doors):
        # The one seen through the doorway's glass.
        for s in (-1, 1):
            x = door["x"] + door["w"] / 4
            cylinder(f"inside doorway pole{k}.{s}", (x, s * out / 2, deck), (x, s * out / 2, top), 0.017, faint, 12)
        for way in (-1, 1):
            x = door["x"] + way * (door["w"] / 2 + 0.12)
            for s in (-1, 1):
                cylinder(f"inside pole{k}.{way}.{s}", (x, s * out / 2, deck), (x, s * out / 2, top), 0.024, pole, 12)
                cylinder(f"inside rail{k}.{way}.{s}", (x, s * out, hand), (x + way * 0.6, s * out, hand), 0.022, pole, 10)


# What's dimly behind the clear part of a pane bonded onto the side, and its mirror's share of a windscreen's: a side
# is upright to the sky, and at a windscreen's strength its black reads grey.
BONDED_BEHIND, BONDED_MIRROR = "#2B2C2E", 0.45


def bonded_pane(name, pane, border, p, place, cut, cuts, sunk=0.0):
    """A pane in a side that's one sheet level with it, black behind it `border` wide from the opening's edge: the clear
    part is cut a hair deeper than the black, so that the two are one surface to look at."""
    rough, mirror = FEATURES["face"]["screenRoughness"], FEATURES["face"].get("screenMirror", 1) * BONDED_MIRROR
    clear = materials.glass("glass.side.clear", rough, mirror, behind=srgb(BONDED_BEHIND))
    black = materials.glass("glass.side.band", rough, mirror, through=0.0)
    cut(name, pane, place, PANE_LEVEL + sunk, black, sealed(p, p.black), cuts)
    cut(f"{name} clear", moved(pane, -border), place, PANE_LEVEL + sunk + 0.0003, clear, black, cuts)


def glazing(p, cuts):
    """The windows in the sides. A hung door's panes are set in its leaves instead."""
    frame = p.named(f"paint:{FEATURES['frame']['color']}") if FEATURES["frame"] else sealed(p)
    hung = [d for d in FEATURES["doors"] if d.get("hung")]
    let_in = [d for d in FEATURES["doors"] if d.get("set")]
    edges = []
    for k, pane in enumerate(FEATURES["panes"]):
        edges.append(0.0)
        centre, y = sum(q[0] for q in pane) / len(pane), sum(q[1] for q in pane) / len(pane)
        if any(abs(centre - d["x"]) < d["w"] / 2 for d in hung):
            continue
        car = car_of(centre)
        depth = FEATURES.get("paneDepth", PANE_DEPTH) + next((d["set"] for d in let_in if abs(centre - d["x"]) < d["w"] / 2), 0.0)
        # A window in a door that stands in from the side stands in with it.
        inset = max((d["recess"] for d in FEATURES["doors"] if abs(centre - d["x"]) < d["w"] / 2 and d["lo"] < y < d["hi"]), default=0.0)
        framed = FEATURES["frame"] and FEATURES["framed"][k]
        border = FEATURES["paneBorders"][k] if "paneBorders" in FEATURES else 0.0
        # A cab's side window in front of its door is as clear as its windscreen, so its light gets into the cab.
        material = p.glass if materials.GLASS == "clear" and car == 0 and max(q[0] for q in pane) < cab_door_front() and pane_sides(k) == "both" else p.pane
        sides = pane_sides(k)
        for side in {"both": (-1, 1), "near": (-1,), "far": (1,)}[sides]:
            place = on_side(side, inset)
            cut = cutter_rows if FEATURES["drawn"] else cutter
            # One on a nose's flank is let into that.
            if not inset and max(abs(on_skin(side)(q, 0.0).y - place(q, 0.0).y) for q in pane[:: max(1, len(pane) // 40)]) > 0.01:
                place, cut = on_skin(side), cutter_grid
            if border:
                bonded_pane(f"pane{k}", pane, border, p, place, cut, cuts[car])
                continue
            cut(f"pane{k}", pane, place, depth, material, sealed(p, p.rubber if GASKET else p.black), cuts[car])
            lies = place if inset else on_skin(side)
            if framed:
                edges[k] = FEATURES["frame"]["width"] / 2
                gasket(f"frame{k}", pane, lies, frame, edges[k], min(edges[k], FRAME_OUT))
            elif GASKET:
                edges[k] = 0.011
                gasket(f"gasket{k}", pane, lies, sealed(p), edges[k])
    window_bars(edges, frame)


def pane_sides(k):
    return FEATURES["paneSides"][k] if "paneSides" in FEATURES else "both"


def cab_door_front():
    """Where the front cab's door begins, or the cab's usual length where it has none."""
    return min([d["x"] - d["w"] / 2 for d in FEATURES["doors"] if d.get("cab") and d["x"] < SCENE["extent"][0] + 6], default=SCENE["extent"][0] + 1.9)


# How far a window's metal frame stands off the side, and the bars across it: how thick they are, and how far off it they stand at the most.
FRAME_OUT = 0.008
BAR_DEPTH, BAR_OUT = 0.024, 0.004


def window_bars(edges, material):
    """The bars across windows that open, from one side of the opening to the other; `edges` is how far into each pane's opening what's round it reaches."""
    deep = FEATURES.get("paneDepth", PANE_DEPTH)
    over = max(-BAR_OUT, deep - BAR_DEPTH)
    there = []
    for k, (x0, x1, y0, y1) in enumerate(FEATURES["bars"]):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        boxes = [(*bounds(pane), edge) for pane, edge in zip(FEATURES["panes"], edges)]
        a, b, c, d, edge = next((q for q in boxes if q[0] < x < q[1] and q[2] < y < q[3]), (x0, x1, y0, y1, 0.0))
        # A bar deep in the opening passes under what's round it.
        short = CLEAR if over > LIP else edge + CLEAR
        x0, x1, y0, y1 = max(x0, a + short), min(x1, b - short), max(y0, c + short), min(y1, d - short)
        # One that meets another stops at it.
        y0 = max([y0, *(t + CLEAR for l, r, f, t in there if l < x < r and f <= y0 < t)])
        there.append((x0, x1, y0, y1))
        for side in (-1, 1):
            plate(f"window bar{k}", oblong(x0, x1, y0, y1), on_side(side), over, deep - CLEAR, material, ease=0.004)


def crown_joint(car, shell, p, collection):
    """The groove across the roof (Car.crownJoint): a slab laid along the roof as it's built, cut into it."""
    j = car["crownJoint"]
    x = car["x0"] + j["x"] if car["nose"] else car["x0"] + car["length"] - j["x"]
    tree = BVHTree.FromObject(shell, bpy.context.evaluated_depsgraph_get())
    ys = [j["half"] * (k / 100 - 1) for k in range(201)]
    tops = [tree.ray_cast(Vector((x, y, 9.0)), Vector((0.0, 0.0, -1.0)))[0] for y in ys]
    loops = [[Vector((x + dx, y, hit.z + up)) for y, hit in zip(ys, tops)] for dx, up in ((-j["width"] / 2, -j["depth"]), (j["width"] / 2, -j["depth"]), (j["width"] / 2, 0.05), (-j["width"] / 2, 0.05))]
    n = len(ys)
    faces = [(k * n + i, k * n + i + 1, (k + 1) % 4 * n + i + 1, (k + 1) % 4 * n + i) for k in range(4) for i in range(n - 1)]
    faces += [tuple(k * n for k in range(4)), tuple(k * n + n - 1 for k in (3, 2, 1, 0))]
    obj = mesh_from("crown joint", [v for loop in loops for v in loop], faces, [p.body], smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.hide_render, obj.display_type = True, "WIRE"
    link(obj, collection)


# How far apart the rows are of a floor that follows the side.
PITCH = 0.05


def doors(p, cuts):
    """The doors' edges, and the joint between a pair of leaves."""
    for k, door in enumerate(FEATURES["doors"]):
        car = car_of(door["x"])
        half = door["w"] / 2
        if door["rails"] == "proud":
            grab_rails(k, door, p)
        elif door["rails"] == "recessed":
            # Upright slots let into the body either side of the door.
            for dx in (-door["w"] / 2 - 0.1, door["w"] / 2 + 0.1):
                slot = rounded_rect(door["x"] + dx - 0.035, door["lo"] + 0.25, door["x"] + dx + 0.035, door["hi"] - 0.45, 0.034)
                for side in (-1, 1):
                    cutter_rows(f"rail slot{k}", slot, on_side(side), RAIL_SLOT, p.black, p.black, cuts[car], PITCH)
        if door.get("hung"):
            hung_door(k, door, p, cuts[car])
            continue
        if door.get("set"):
            set_door(k, door, p, cuts[car])
            continue
        # One that comes down to where the side turns under goes on under it.
        foot = H["bottom"] - 0.1 if not door["recess"] and door["lo"] < H["bottom"] + 0.06 else door["lo"]
        outline = rounded_rect(door["x"] - half, foot, door["x"] + half, door["hi"], 0.05)
        for side in (-1, 1):
            place = on_side(side)
            if door["recess"]:
                # A doorway in the skin, the leaves in their own paint at its foot.
                cutter_rows(f"doorway{k}", outline, place, door["recess"], p.body, p.body, cuts[car], PITCH)
            else:
                groove(f"door{k}", outline, place, 0.012, 0.014, sealed(p), cuts[car])
            if door["leaves"] == 2:
                split = rounded_rect(door["x"] - 0.005, door["lo"] + 0.01, door["x"] + 0.005, door["hi"] - 0.01, 0.005)
                cutter_rows(f"split{k}", split, on_side(side, door["recess"]), 0.014, sealed(p), sealed(p), cuts[car], PITCH)
    for k, s in enumerate(FEATURES.get("slots", [])):
        outline = rounded_rect(s["x"] - 0.006, s["y0"], s["x"] + 0.006, s["y1"], 0.005)
        for side in (-1, 1):
            cutter_rows(f"panel slot{k}", outline, on_side(side), 0.012, p.body, p.body, cuts[s["car"]], PITCH)


# How far from a car's end its side is flat.
END_CORNER = 0.09
# How thick a label on the side is, and a button; and a lamp's surround, how far that shows round its lens, and the lens.
THICK = {"label": 0.0015, "button": 0.009}
LAMP_SURROUND, LAMP_EDGE, LAMP_LENS = 0.006, 0.012, 0.005


def side_fittings(p):
    """The small things on the sides: lamps, labels and buttons. One that's over another lies on it, and one that's in a window on its glass."""
    lying = []
    for k, f in enumerate(FEATURES.get("fittings", [])):
        # Clear of the car's corners, which are round.
        car = SCENE["cars"][car_of(f["x"])]
        x = max(car["x0"] + END_CORNER + f["w"] / 2, min(car["x0"] + car["length"] - END_CORNER - f["w"] / 2, f["x"]))
        xs, ys = (x - f["w"] / 2, x + f["w"] / 2), (f["y"] - f["h"] / 2, f["y"] + f["h"] / 2)
        on = max((top for a, b, top in lying if xs[0] < a[1] and xs[1] > a[0] and ys[0] < b[1] and ys[1] > b[0]), default=0.0)
        pane = next((bounds(q) for q in FEATURES["panes"] if holds(q, [(f["x"], f["y"])])), None)
        if pane:
            xs, ys = (max(xs[0], pane[0] + 0.001), min(xs[1], pane[1] - 0.001)), (max(ys[0], pane[2] + 0.001), min(ys[1], pane[3] - 0.001))
        else:
            xs, ys = clear_of_windows(xs, ys)
        lies = dict(cut=True) if pane else dict(inset=f["inset"])
        if f["kind"] == "lamp":
            # As much of its surround shows as there's room for before the next one's.
            gaps = [max(abs(f["x"] - g["x"]) - (f["w"] + g["w"]) / 2, abs(f["y"] - g["y"]) - (f["h"] + g["h"]) / 2) for g in FEATURES["fittings"] if g is not f and g["kind"] == "lamp"]
            edge = min([LAMP_EDGE, *(gap / 2 - CLEAR for gap in gaps)])
            wide = [(a - edge, b + edge) for a, b in (xs, ys)]
            top = max(side_plate(f"side lamp{k}", *wide, side, LAMP_SURROUND, p.black, on=on, **lies) for side in (-1, 1))
            top = max(side_plate(f"side lamp lens{k}", xs, ys, side, LAMP_LENS, p.lamp_of(f["color"]), on=top, ease=0.003, **lies) for side in (-1, 1))
            lying.append((*wide, top))
            continue
        if f.get("round"):
            # A round button: a ring in its colour, and a dark face on that.
            r = min(f["w"], f["h"]) / 2
            for side in (-1, 1):
                place = on_side(side, f["inset"]) if f["inset"] else on_skin(side)
                at = (x, f["y"])
                # Its back clear of the side all round, which leans and bows away from where its middle is.
                rim = [(x + r * math.cos(a), f["y"] + r * math.sin(a)) for a in (math.tau * i / 24 for i in range(24))]
                lift = on + CLEAR + max(0.0, *(abs(place(q, 0.0).y) - abs(place(at, 0.0).y) for q in rim))
                bar(f"button ring{k}", [place(at, -lift), place(at, -lift - THICK["button"] * 0.6)], r, p.named(f"paint:{f['color']}"), sides=40)
                bar(f"button face{k}", [place(at, -lift - THICK["button"] * 0.6 - CLEAR), place(at, -lift - THICK["button"])], r * 0.7, p.black, sides=32)
            lying.append((xs, ys, on + THICK["button"]))
            continue
        lying.append((xs, ys, max(side_plate(f"{f['kind']}{k}", xs, ys, side, THICK[f["kind"]], p.named(f"paint:{f['color']}"), on=on, **lies) for side in (-1, 1))))


def clear_of_windows(xs, ys):
    """Where a thing on the side is, less what of it would be under a window's frame or its rubber."""
    for k, pane in enumerate(FEATURES["panes"]):
        edge = CLEAR + (FEATURES["frame"]["width"] / 2 if FEATURES["frame"] and FEATURES["framed"][k] else 0.011 if GASKET else 0.0)
        x0, x1, y0, y1 = bounds(pane)
        x0, x1, y0, y1 = x0 - edge, x1 + edge, y0 - edge, y1 + edge
        if xs[0] < x1 and xs[1] > x0 and ys[0] < y1 and ys[1] > y0:
            # The way that it loses least, if that leaves any of it.
            ways = [(a, b) for a, b in (((xs[0], x0), ys), ((x1, xs[1]), ys), (xs, (ys[0], y0)), (xs, (y1, ys[1]))) if min(a[1] - a[0], b[1] - b[0]) > 0.005]
            xs, ys = max(ways, key=lambda q: (q[0][1] - q[0][0]) * (q[1][1] - q[1][0]), default=(xs, ys))
    return xs, ys


# Each car's shell as it was before anything was cut out of it, for laying things on.
WHOLE = {}


@functools.cache
def skin(car, cut=False, uncut=False):
    """A car's skin, for finding where it is: as it was before anything was cut out of it, or after; `uncut`, before its `cuts` too."""
    name = SCENE["cars"][car]["mesh"]
    me = bpy.data.objects[name].data if cut else UNCUT.get(name, WHOLE[name]) if uncut else WHOLE[name]
    return BVHTree.FromPolygons([v.co[:] for v in me.vertices], [f.vertices[:] for f in me.polygons])


def cut_out(shell, cutters, paint, operation="DIFFERENCE"):
    """Cuts the openings out of a shell, what's left of it shaded as it was whole."""
    whole = Faces(shell.data)
    cut = shell.modifiers.new("cut", "BOOLEAN")
    cut.operation = operation
    cut.operand_type = "COLLECTION"
    cut.collection = cutters
    # Manifold is ~150x faster (0.4 s vs 65 s a train) but needs closed meshes; exact otherwise.
    cut.solver = "MANIFOLD" if all(closed(o) for o in (shell, *cutters.objects)) else "EXACT"
    cut.material_mode = "TRANSFER"
    depsgraph = bpy.context.evaluated_depsgraph_get()
    me = mended(bpy.data.meshes.new_from_object(shell.evaluated_get(depsgraph), depsgraph=depsgraph))
    shell.modifiers.clear()
    shell.data = me
    skin = BVHTree.FromPolygons(whole.points.tolist(), [whole.corner[a : a + n].tolist() for a, n in zip(whole.start, whole.count)])
    UNSHADED[shell.name] = shell, whole, skin, paint


# The shells that have been cut and not yet shaded: one may be cut again, and only what it ends up as is shaded.
UNSHADED = {}


def shade_cuts():
    for name, (shell, whole, skin, paint) in UNSHADED.items():
        me = shell.data
        me.normals_split_custom_set([tuple(n) for n in shading_from(whole, Faces(me), skin)])
        check_shading(name, me, skin, paint)
    UNSHADED.clear()


def mended(me, near=0.0):
    """A cut mesh as triangles, without what a cut can leave: corners nearer each other than rounding can tell apart, or than `near`, pairs of faces back to back, and faces with no height."""
    me.calc_loop_triangles()
    points, three, of = column(me.vertices, "co", np.float32, 3), column(me.loop_triangles, "vertices", width=3), column(me.loop_triangles, "polygon_index")
    if near:
        tree = KDTree(len(points))
        for i, q in enumerate(points.tolist()):
            tree.insert(q, i)
        tree.balance()
        number = np.full(len(points), -1)
        for i, q in enumerate(points.tolist()):
            if number[i] < 0:
                close = [j for _, j, _ in tree.find_range(q, near) if number[j] < 0]
                number[close] = i
        first = np.arange(len(points))
    else:
        first, number = same_places(np.round(points.astype(float), 5))
    three = number.ravel()[three]
    good = (three[:, 0] != three[:, 1]) & (three[:, 1] != three[:, 2]) & (three[:, 2] != three[:, 0])
    three, of, kind = three[good], of[good], column(me.polygons, "material_index")
    if len(points) ** 3 >= 2**63:
        raise ValueError(f"{me.name}: {len(points)} corners are too many to number three of them in 64 bits")
    for turn in (False, True):
        if turn:
            three, of = without_specks(points[first].astype(float), three, of, kind[of])
            without_slivers(points[first].astype(float), three, of)
        a, b, c = np.sort(three, axis=1).T
        # One number for each three corners: np.unique of rows takes many times as long.
        _, same, many = np.unique((a * len(points) + b) * len(points) + c, return_inverse=True, return_counts=True)
        alone = many[same] != 2
        three, of = three[alone], of[alone]
    used, three = np.unique(three, return_inverse=True)
    out = bpy.data.meshes.new(me.name)
    # Not flat first only to be made smooth below.
    out.from_pydata(points[first[used]].tolist(), [], three.reshape(-1, 3).tolist(), shade_flat=False)
    for m in me.materials:
        out.materials.append(m)
    out.polygons.foreach_set("material_index", kind[of])
    out.shade_smooth()
    free_mesh(me)
    return out


def lengths(v):
    """np.linalg.norm along the last axis of 3-vectors, to the bit, in a fraction of the time."""
    x, y, z = v[..., 0], v[..., 1], v[..., 2]
    return np.sqrt(x * x + y * y + z * z)


def sides(three):
    """How long each side of each of some triangles is, and how high each is, stood on its longest."""
    a, b, c = three[:, 0], three[:, 1], three[:, 2]
    ab, bc, ca = lengths(b - a), lengths(c - b), lengths(a - c)
    return (ab, bc, ca), lengths(cross(b - a, c - a)) / np.maximum(np.maximum(np.maximum(ab, bc), ca), 1e-12)


def heights(three):
    """How high each of some triangles is, stood on its longest side."""
    return sides(three)[1]


def without_specks(points, three, of, kind):
    """Makes one corner of two that all but touch, unless that'd fold a face over or put three along an edge."""
    corner = points[three]
    facing = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    facing /= np.maximum(np.linalg.norm(facing, axis=1, keepdims=True), 1e-15)
    sure = heights(corner) > SLIVER
    way = np.zeros_like(points)
    np.add.at(way, three[sure], facing[sure][:, None])
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-15)
    # Which are on no edge.
    plain = np.ones(len(points), bool)
    plain[three[sure][(way[three[sure]] * facing[sure][:, None]).sum(2) < math.cos(math.radians(10))]] = False
    least, most = np.full(len(points), kind.max(initial=0)), np.zeros(len(points), kind.dtype)
    np.minimum.at(least, three, kind[:, None])
    np.maximum.at(most, three, kind[:, None])
    plain &= least == most
    ends = np.sort(np.concatenate([three[:, [0, 1]], three[:, [1, 2]], three[:, [2, 0]]]), axis=1)
    apart = np.linalg.norm(points[ends[:, 0]] - points[ends[:, 1]], axis=1)
    order = np.argsort(three, axis=None)
    flat, at, gone, now = three.ravel()[order], {}, set(), {}

    def around(v):
        """Which faces have a corner."""
        if v not in at:
            at[v] = set((order[np.searchsorted(flat, v) : np.searchsorted(flat, v, "right")] // 3).tolist()) - gone
        return at[v]

    for a, b in np.unique(ends[apart < SPECK * np.where(plain[ends].any(1), 4, 1)], axis=0).tolist():
        while a in now:
            a = now[a]
        while b in now:
            b = now[b]
        if plain[a] and not plain[b]:
            a, b = b, a
        both = around(a) & around(b)
        if a == b or len(both) != 2 or np.linalg.norm(points[a] - points[b]) > SPECK * (4 if plain[b] else 1):
            continue
        near = [set(three[list(around(v))].ravel().tolist()) - {a, b} for v in (a, b)]
        rest = list(around(b) - both)
        new = np.where(three[rest] == b, a, three[rest])
        was, will = (cross(points[q[:, 1]] - points[q[:, 0]], points[q[:, 2]] - points[q[:, 0]]) for q in (three[rest], new))
        if len(near[0] & near[1]) != 2 or ((was * will).sum(1) <= 0)[heights(points[three[rest]]) > SPECK].any():
            continue
        three[rest] = new
        gone |= both
        for v in near[0] & near[1]:
            at[v] = around(v) - both
        at[a] = (around(a) | around(b)) - both
        now[b] = a
    kept = np.setdiff1d(np.arange(len(three)), list(gone))
    return three[kept], of[kept]


def without_slivers(points, three, of):
    """Divides each face that has no height, and the one along its longest side, the other way: there's no telling which way such a face is turned, and what it's next to is shaded as if it were turned that way too."""
    faces, base = len(three), len(points)
    if base * base * faces >= 2**63:
        raise ValueError(f"{faces} faces on {base} corners are too many to number their edges in 64 bits")

    def side(p, q):
        """One number for an edge."""
        return np.minimum(p, q).astype(np.int64) * base + np.maximum(p, q)

    def measures(which):
        """Each of some faces' sides, height, the way it faces and how large that is, and its edges, each with whose it is in the same number."""
        three_ = three[which]
        corner = points[three_]
        long, height = sides(corner)
        facing = cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
        return np.stack(long, 1), height, facing, lengths(facing), (side(three_, np.roll(three_, -1, 1)) * faces + which[:, None]).ravel()

    long, height, facing, size, edges = measures(np.arange(faces))
    edges.sort()
    done = set()
    for _ in range(10):
        # A pass turns a few faces in hundreds of thousands, so only those are measured again.
        if done:
            changed = np.array(sorted(done))
            long[changed], height[changed], facing[changed], size[changed], theirs = measures(changed)
            was = np.zeros(faces, bool)
            was[changed] = True
            edges = edges[~was[edges % faces]]
            theirs.sort()
            edges = np.insert(edges, np.searchsorted(edges, theirs), theirs)
        thin = np.nonzero(height < SLIVER)[0]
        key, owner = np.divmod(edges, faces)
        three_then = three.copy()
        done, joined = set(), set()

        def among(p, q):
            """Where in `owner` the faces with an edge from one corner to another are."""
            return np.searchsorted(key, side(p, q)), np.searchsorted(key, side(p, q), "right")

        def runs(f, p, q):
            """Whether a face goes round from one corner to another."""
            return any((three[f, i], three[f, (i + 1) % 3]) == (p, q) for i in range(3))

        # All but whether a face has been turned already is the same for one as for all at once.
        a, b, c = three[thin[:, None], (long[thin].argmax(1)[:, None] + np.arange(3)) % 3].T
        lo, hi = among(a, b)
        total = np.concatenate([[0], np.cumsum(owner)])
        itself = (side(three[thin], np.roll(three[thin], -1, 1)) == side(a, b)[:, None]).sum(1)
        there = np.where(hi - lo - itself == 1, total[hi] - total[lo] - itself * thin, 0)
        those = three[there]
        d = those[np.arange(len(thin)), ((those != a[:, None]) & (those != b[:, None])).argmax(1)]
        lo_cd, hi_cd = among(c, d)
        lowest = heights(points[np.stack([b, c, d, c, a, d], 1).reshape(-1, 3)]).reshape(-1, 2).min(1)
        may = (hi - lo - itself == 1) & (height[there] >= SLIVER) & (lo_cd == hi_cd) & ~(lowest < 1.01 * height[thin])
        may &= ((those == b[:, None]) & (np.roll(those, -1, 1) == a[:, None])).any(1)

        for t, f, a, b, c, d in np.stack([thin, there, a, b, c, d], 1)[may].tolist():
            if {t, f} & done or frozenset((c, d)) in joined:
                continue
            three[t], three[f], of[t] = (b, c, d), (c, a, d), of[f]
            done |= {t, f}
            joined.add(frozenset((c, d)))
        # And the same of one that's folded back over the next.
        def folded():
            two = np.nonzero(key[1:] == key[:-1])[0]
            f, g = owner[two], owner[two + 1]
            a, b = facing[f], facing[g]
            return two, two[a[:, 0] * b[:, 0] + a[:, 1] * b[:, 1] + a[:, 2] * b[:, 2] < -0.9 * size[f] * size[g]]

        def turns():
            """The pairs of them to divide the other way, as `three` and `done` are when each is come to."""
            for f, g in zip(owner[back].tolist(), owner[back + 1].tolist()):
                big, small = (f, g) if size[f] > size[g] else (g, f)
                if {f, g} & done or set(three[f].tolist()) == set(three[g].tolist()):
                    continue
                d = next(v for v in three[small].tolist() if v not in three[big])
                k = next(i for i in range(3) if three[big, i] not in three[small])
                c, a, b = (int(three[big, (k + i) % 3]) for i in range(3))
                if not runs(small, b, a):
                    continue
                new = np.array([(d, b, c), (a, d, c)])
                way = cross(points[new[:, 1]] - points[new[:, 0]], points[new[:, 2]] - points[new[:, 0]]) @ facing[big]
                off = abs((points[d] - points[a]) @ facing[big]) / size[big]
                if np.less(*among(c, d)) or frozenset((c, d)) in joined or way.min() <= 0 or off > SLIVER:
                    continue
                yield f, g, big, small, new, c, d

        two, back = folded()
        # Which of an edge's two faces comes first matters to what's done with them: it's as argsort had it, which is only asked where that shows.
        if (np.diff(two) == 1).any() or (size[owner[back]] == size[owner[back + 1]]).any() or next(turns(), None):
            owner = np.tile(np.arange(faces), 3)[np.argsort(side(three_then, np.roll(three_then, -1, 1)).T.ravel())]
            two, back = folded()
        for f, g, big, small, new, c, d in turns():
            three[[f, g]], of[small] = new, of[big]
            done |= {f, g}
            joined.add(frozenset((c, d)))
        if not done:
            return


def column(items, name, kind=np.int32, width=1):
    """One property of each of a mesh's items, as an array."""
    out = np.empty(len(items) * width, kind)
    items.foreach_get(name, out)
    return out.reshape(-1, width) if width > 1 else out


class Faces:
    """A mesh's faces as arrays: where each one's corners start and how many
    it has; each corner's point and normal; and its first four corners, a
    triangle's last one twice."""

    def __init__(self, me):
        self.points = column(me.vertices, "co", np.float32, 3)
        self.start, self.count = column(me.polygons, "loop_start"), column(me.polygons, "loop_total")
        self.corner = column(me.loops, "vertex_index")
        self.normals = column(me.corner_normals, "vector", np.float32, 3)
        self.four = self.start[:, None] + np.minimum(np.arange(4), self.count[:, None] - 1)


def shading_from(whole, cut, skin):
    """A normal for each corner of a cut shell's faces, from the whole one.
    A face that was left alone has its own. One that was cut, or that a cut
    made, has the normal of the skin there, on its own side of a sharp edge."""
    # Points in one place have one number, and so do faces with the same corners.
    _, number = same_places(np.concatenate([whole.points, cut.points]))
    before, after = number[whole.corner[whole.four]], number[len(whole.points) :][cut.corner[cut.four]]
    _, face = same_places(np.sort(np.concatenate([before, after]), axis=1))
    was = np.full(face.max() + 1, -1)
    was[face[: len(before)]] = np.arange(len(before))
    was = np.where(cut.count <= 4, was[face[len(before) :]], -1)
    out = np.zeros((len(cut.corner), 3))
    kept = np.nonzero(was >= 0)[0]
    same = (after[kept][:, :, None] == before[was[kept]][:, None, :]).argmax(axis=2)
    out[cut.four[kept]] = whole.normals[np.take_along_axis(whole.four[was[kept]], same, axis=1)]
    # So does one that's only been divided another way: a corner of it has the normal that it had, if it had only one.
    total = np.zeros((number.max() + 1, 3))
    np.add.at(total, number[whole.corner], whole.normals)
    total /= np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-9)
    one = np.zeros(len(total), bool)
    one[number[whole.corner]] = True
    one[number[whole.corner][(total[number[whole.corner]] * whole.normals).sum(1) < 0.9999]] = False
    of = np.repeat(np.arange(len(was)), cut.count)
    mine = number[len(whole.points) :][cut.corner]
    known = (was[of] < 0) & one[mine]
    out[known] = total[mine[known]]
    deep = {}
    for f in np.unique(of[(was[of] < 0) & ~known]):
        corners = range(cut.start[f], cut.start[f] + cut.count[f])
        points = [Vector(cut.points[cut.corner[c]]) for c in corners]
        middle = sum(points, Vector()) / len(points)
        facing = (points[1] - points[0]).cross(points[2] - points[0])
        _, normal, *_ = skin.find_nearest(middle)
        # By its furthest corner, so that all of a wall's the same.
        if facing.dot(normal) < 0.5 * facing.length and max(skin.find_nearest(q)[3] for q in points) > 0.0475:
            deep[f] = corners, np.array(facing)
            continue
        for c, point in zip(corners, points):
            if known[c]:
                continue
            at, normal, under, _ = skin.find_nearest(point.lerp(middle, 0.05))
            ring = range(whole.start[under], whole.start[under] + whole.count[under])
            weights = poly_3d_calc([Vector(whole.points[whole.corner[k]]) for k in ring], point - normal * (point - at).dot(normal))
            out[c] = np.dot(weights, whole.normals[ring.start : ring.stop])
    # What's well inside it and faces another way is shaded by itself.
    around = {}
    for corners, facing in deep.values():
        for c in corners:
            around.setdefault(mine[c], []).append(facing)
    for corners, facing in deep.values():
        for c in corners:
            near = np.array(around[mine[c]])
            out[c] = near[near @ facing > math.cos(CORNER) * np.linalg.norm(near, axis=1) * np.linalg.norm(facing)].sum(0)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


# The furthest a smooth surface's shading turns from its own faces, in degrees: the shells' edges are left sharp from here up (load_shell).
SHADING_TURN = 50
# How high a face is that's no height at all, and how long an edge is that's no length.
SLIVER, SPECK = 0.0001, 0.00005
# How many of a shell's faces may be shaded worse than that.
FOLDED = 10


def check_shading(name, me, skin, paint):
    """The paint is shaded the way it faces: where it isn't, the lacquer shows
    a blotch. Looked at from ahead and the near side, as the pictures are, and
    only where it's the car's own skin: what a cut made is shaded as the skin
    it was made in."""
    face = np.repeat(np.arange(len(me.polygons)), column(me.polygons, "loop_total"))
    normals = column(me.polygons, "normal", np.float32, 3)
    facing = (column(me.corner_normals, "vector", np.float32, 3) * normals[face]).sum(axis=1)
    painted = column(me.polygons, "material_index") == me.materials.find(paint.name)
    seen = painted & (normals @ (-0.6, -0.8, 0.0) > 0) & (column(me.polygons, "area", np.float32) > 1e-4)
    turned = np.unique(face[seen[face] & (facing < math.cos(math.radians(SHADING_TURN)))])
    bad = [c for c in (me.polygons[f].center for f in turned) if skin.find_nearest(c)[3] < 0.0003]
    where = " between " + ", ".join(f"{a}={min(c[k] for c in bad):.2f}..{max(c[k] for c in bad):.2f}" for k, a in enumerate("xyz")) if bad else ""
    report("shading", f"{name} is shaded the way it faces", len(bad) <= FOLDED, f"{len(bad)} faces of its paint are shaded more than {SHADING_TURN} degrees off (at most {FOLDED}){where}")


# --- Doors hung outside the body ------------------------------------------------------------

# The chamfer round a hung leaf's outer face, and how far its back sits in the body.
LEAF_CHAMFER = 0.006
LEAF_BACK = 0.004
# The gap between a pair of leaves, filled with the rubber of their meeting edges.
LEAF_GAP = 0.008
# How far one turns at an edge of it.
LEAF_EDGE = math.radians(25)


def slab(name, x0, x1, lo, hi, r, proud, place, material, back=LEAF_BACK, chamfer=LEAF_CHAMFER):
    """A leaf standing `proud` of the surface it's placed on, following its
    curve up the side and reaching `back` behind it: a closed solid, its
    corners rounded, its outer edge chamfered."""
    r, chamfer = max(0.002, min(r, (x1 - x0) / 2.01, (hi - lo) / 2.01)), min(chamfer, (x1 - x0) / 4)

    # How much higher a millimetre up it is, at its foot and at its top.
    foot, top = (0.01 / (place((x0, y), 0.0) - place((x0, y - 0.01), 0.0)).length for y in (lo + 0.01, hi))

    def rows(inset):
        # Up the leaf: round its bottom corners, up its sides, round its top ones.
        a, b, c, d = x0 + inset, x1 - inset, lo + inset * foot, hi - inset * top
        q = min(max(0.0015, r - inset), (b - a) / 2.1)
        arc = [(q - q * math.cos(t), q - q * math.sin(t)) for t in (math.radians(90 * i / 24) for i in range(25))]
        n = max(2, int((hi - lo) / (0.0065 if FEATURES["leaf"] else 0.03)))
        out = [(a + dx, b - dx, c + dy * foot) for dy, dx in arc]
        out += [(a, b, c + q * foot + (d - q * top - c - q * foot) * i / n) for i in range(1, n)]
        return out + [(a + dx, b - dx, d - dy * top) for dy, dx in reversed(arc)]

    layers = [(rows(0.0), back), (rows(0.0), -(proud - chamfer)), *([(rows(chamfer), -proud)] if chamfer else [])]
    verts, loops, caps = [], [], []
    for layer, t in layers:
        base, n = len(verts), len(layer)
        verts += [place((xl, y), t) for xl, _, y in layer] + [place((xr, y), t) for _, xr, y in layer]
        # Round the outline: up the right-hand column, down the left.
        loops.append([base + n + i for i in range(n)] + [base + n - 1 - i for i in range(n)])
        caps.append([(base + i, base + n + i, base + n + i + 1, base + i + 1) for i in range(n - 1)])
    faces = caps[0] + caps[-1]
    for a, b in zip(loops, loops[1:]):
        m = len(a)
        faces += [(a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]) for i in range(m)]
    obj = mesh_from(name, verts, faces, [material])
    obj.data.set_sharp_from_angle(angle=LEAF_EDGE)
    return link(obj)


def let_in(obj, cutters):
    """Has the body cut to fit a part that's let into it."""
    cutters.objects.link(fitted.Solid(obj, obj.data).swollen(f"let in {obj.name}", material=bpy.data.materials["rubber"]))
    return obj


def ends_in(obj, material):
    """The faces round a slab's edge, its two ends and its top, in a material of their own."""
    obj.data.materials.append(material)
    for face in obj.data.polygons:
        if abs(face.normal.x) > 0.7 or face.normal.z > 0.93:
            face.material_index = len(obj.data.materials) - 1


def hung_door(k, door, p, cutters):
    """A door whose leaves hang on the outside of the body and slide along
    it: each leaf a slab of its own with its window cut in, black rubber down
    its trailing edge and where a pair meets, and its push button."""
    half, proud, r = door["w"] / 2, door["hung"], door.get("leafRadius", 0.03)
    # On the doors' own section, where they have one, the leaf reaches back into the body behind it.
    own = FEATURES["leaf"] is not None
    stand, back = (0.0, door.get("back", 2 * proud + 0.06)) if own else (proud, LEAF_BACK)
    surface = on_leaf if own else on_side
    cut_pane = cutter_rows if FEATURES["drawn"] else cutter
    rubber = door.get("rubber") or {}
    trail, meet = rubber.get("trailing", 0.0), rubber.get("meeting", 0.0)
    flush = bool(rubber.get("flush"))
    pair = door["leaves"] == 2
    # Cut this much wider than the livery paints the leaves, so no paint of theirs is left on the body's edge.
    margin = door.get("margin", 0.0)
    # As round as the rubber at its edges.
    edges = [(w - CLEAR) / 2 if w else r for w in (trail if pair else rubber.get("leading", trail), trail)]
    # Rubber as dark as the windows', where the livery's own seal is paler.
    dark = p.rubbery(rubber["color"]) if rubber.get("color") else sealed(p)
    spans = [(door["x"] - half, door["x"] - LEAF_GAP / 2, -1), (door["x"] + LEAF_GAP / 2, door["x"] + half, 1)] if pair else [(door["x"] - half, door["x"] + half, 0)]
    glazed = []
    for side in (-1, 1):
        place = surface(side)
        square = square_to_leaf(side) if own else place
        # The body's cut once, for all of it, and for what's over its edges.
        room = let_in(slab("room", door["x"] - half - margin, door["x"] + half + margin, door["lo"], door["hi"], min(r, *edges), stand + 0.03, square, dark if flush else sealed(p), back, 0.0), cutters)
        bpy.data.objects.remove(room, do_unlink=True)
        for i, (x0, x1, dirn) in enumerate(spans):
            # Which of the leaf's edges trail (slide away from the opening) and which meet its pair.
            left, right = (trail, meet) if dirn < 0 else (meet, trail) if dirn > 0 else (rubber.get("leading", trail), trail)
            leaf = slab(f"leaf{k}{i}", x0 + left, x1 - right, door["lo"], door["hi"], r, stand, square, p.body, back)
            # A flush rubber covers the leaf's ends too, or their paint shows as a bright line round it.
            if flush:
                ends_in(leaf, dark)
            for a, b in ((x0 - (margin if dirn <= 0 else 0), x0 + left - CLEAR), (x1 - right + CLEAR, x1 + (margin if dirn >= 0 else 0))):
                if b > a:
                    slab(f"leaf rubber{k}{i}", a, b, door["lo"], door["hi"], min(r, (b - a) / 2), stand if flush else stand - 0.003, square, dark, back)
            cuts = bpy.data.collections.new(f"leaf cuts{k}{i}")
            bpy.context.scene.collection.children.link(cuts)
            for j, pane in enumerate(FEATURES["panes"]):
                c = sum(q[0] for q in pane) / len(pane)
                if x0 < c < x1 and "paneBorders" in FEATURES and FEATURES["paneBorders"][j]:
                    bonded_pane(f"leaf pane{k}{i}{j}", pane, FEATURES["paneBorders"][j], p, place, cut_pane, cuts, -stand)
                elif x0 < c < x1:
                    cut_pane(f"leaf pane{k}{i}{j}", pane, place, PANE_DEPTH - stand, p.pane, sealed(p, p.black), cuts)
            if cuts.objects:
                cut = leaf.modifiers.new("cut", "BOOLEAN")
                cut.operation, cut.operand_type, cut.collection = "DIFFERENCE", "COLLECTION", cuts
                cut.solver = "MANIFOLD" if all(closed(o) for o in (leaf, *cuts.objects)) else "EXACT"
                cut.material_mode = "TRANSFER"
                glazed.append(leaf)
            b = door.get("button")
            if b:
                # A bright ring, and its face on that.
                at = (door["x"] + (dirn or 1) * b["from"], b["y"])
                on_leaf_face = lambda v: place((v.x, v.z), -stand - CLEAR)
                bar(f"door button{k}{i}", [place(at, -stand), place(at, -stand - 0.008)], b["r"], p.steel_bright, sides=40, start=on_leaf_face)
                bar(f"door button face{k}{i}", [place(at, -stand - 0.008 - CLEAR), place(at, -stand - 0.011)], b["r"] * 0.62, p.black, sides=32)
        if pair:
            # The rubber the pair closes on, just inside their faces.
            slab(f"leaf seal{k}", door["x"] - LEAF_GAP / 2 + CLEAR, door["x"] + LEAF_GAP / 2 - CLEAR, door["lo"] + 0.004, door["hi"] - 0.004, 0.002, stand - 0.012, square, dark, back)
    fitted.baked(glazed)
    for leaf in glazed:
        fitted.evened(leaf, LEAF_EDGE)


def set_door(k, door, p, cuts):
    """A door whose leaves slide into pockets in the side: an opening in the
    body with the leaves' faces at its back, and the rubber they meet on."""
    half, deep, r = door["w"] / 2, door["set"], door.get("leafRadius", 0.03)
    cut = cutter_rows if FEATURES["drawn"] else cutter
    meet = (door.get("rubber") or {}).get("meeting", 0.02)
    for side in (-1, 1):
        place = on_side(side)
        cut(f"door{k}", rounded_rect(door["x"] - half, door["lo"], door["x"] + half, door["hi"], r), place, deep, p.body, sealed(p), cuts)
        if door["leaves"] == 2:
            cut(f"split{k}", rounded_rect(door["x"] - meet / 2, door["lo"] + 0.003, door["x"] + meet / 2, door["hi"] - 0.003, 0.004), place, deep + 0.008, sealed(p), sealed(p), cuts)


def rounded_rect(x0, y0, x1, y1, r, per=14):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    out = []
    for cx, cy, start in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(per + 1):
            a = math.radians(start + 90 * i / per)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


# --- The face of a flat front ------------------------------------------------------------


def bounds(pts):
    zs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return min(zs), max(zs), min(ys), max(ys)


def on_pillar(front):
    """Places [z, y] on the pillar's front, `t` metres in from it."""
    ys, xs = [q[0] for q in front], [q[1] for q in front]
    return lambda p, t: Vector((float(np.interp(p[1], ys, xs)) + t, p[0], p[1]))


def holds(outline, pts):
    """Whether an outline's middle lies inside another outline."""
    x, y = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
    hit = False
    for i in range(len(outline)):
        (xi, yi), (xj, yj) = outline[i], outline[i - 1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
    return hit


# The chamfer round the pillar's front.
PILLAR_CHAMFER = 0.012


def pillar(spec, p, ahead=0.0):
    """A part of the face standing ahead of it (model/types.ts Face.pillar):
    its front at its own depth by height, its sides back into the face.
    `ahead` is for what cuts room for it: so much further forward."""
    line, place = spaced(spec["outline"], 0.02, 0.00005, 0.001), on_pillar(spec["front"])
    (front, three), (back, behind) = small_pieces(shrunk(line, PILLAR_CHAMFER)), small_pieces(line)
    # Its back's flat, and behind all of the face that's round it.
    ys, xs = np.array([(y, max(nose_x_clamped(y, z), place((z, y), 0).x) + 0.03) for z, y in line]).T
    lean = (xs[ys.argmax()] - xs[ys.argmin()]) / (ys.max() - ys.min())
    start = (xs - lean * ys).max()
    verts = [place(q, -ahead) for q in front] + [place(q, PILLAR_CHAMFER - ahead) for q in line] + [Vector((start + lean * y, z, y)) for z, y in back]
    n, a, b = len(line), len(front), len(front) + len(line)
    faces = three + [[b + v for v in f] for f in behind]
    for i in range(n):
        k = (i + 1) % n
        faces += [(i, k, a + k, a + i), (a + i, a + k, b + k, b + i)]
    obj = mesh_from("pillar", verts, faces, [p.body])
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return link(obj)


def screen_glass(face, p, backed=False):
    """A windscreen's pane, or where it's `backed` with black on its inside."""
    rough = face["screenRoughness"]
    mirror = face.get("screenMirror", 1)
    # Still "glass" by name where only its mirror is weaker: the sky bank is aimed at it and the cab is looked for through it.
    if backed:
        return materials.glass("glass.screen.band", rough, mirror, through=0.0)
    return materials.glass("glass.screen", rough, mirror) if mirror != 1 else materials.glass("windscreen", rough) if rough else p.glass


# How far under the skin an exposed pane's face is: level to the eye, and clear of where the cut and the skin differ.
PANE_LEVEL = 0.004
# A groove's 12 mm would break through the skin over the cab's room at the outer edges.
PANE_GAP_DEPTH = 0.01
# The corners of what's clear through a pane printed round its edge.
CLEAR_CORNER = 0.02


def screen_pane(name, edge, screen, width, black, glass, backed, collection):
    """Cuts an exposed pane into the front: its face level with the skin out to `edge`, black on its inside round what's
    clear (`screen`), and a square-edged gap `width` wide to the body round it."""
    depth = PANE_GAP_DEPTH
    edge = spaced(edge, 0.03, pitch=0.004)
    outer, clear = moved(edge, width), spaced(loosened(screen, CLEAR_CORNER), 0.03, pitch=0.004)
    verts, faces, mats, index = [], [], [], {}

    def at(q, t):
        key = (round(q[0], 5), round(q[1], 5), t)
        if key not in index:
            index[key] = len(verts)
            verts.append(on_face((q[0], q[1]), t))
        return index[key]

    def sheet(lines, t, material):
        points = [q for line in lines for q in line]
        starts = itertools.accumulate((len(line) for line in lines), initial=0)
        ends = [(s + i, s + (i + 1) % len(line)) for s, line in zip(starts, lines) for i in range(len(line))]
        x0, x1, y0, y1 = bounds(lines[0])
        grid = np.stack(np.meshgrid(np.arange(x0, x1, 0.03), np.arange(y0, y1, 0.03)), axis=2).reshape(-1, 2)
        grid = grid[within(grid, moved(lines[0], -0.012))]
        for line in lines[1:]:
            grid = grid[~(within(grid, moved(line, 0.012)) & ~within(grid, moved(line, -0.012)))]
        got, _, three, *_ = delaunay_2d_cdt([Vector(q) for q in (*points, *grid)], ends, [], 0, 1e-6, False)
        middles = np.array([sum((got[v] for v in f), Vector((0, 0))) / 3 for f in three])
        seen = within(middles, clear)
        for f, inside, through in zip(three, within(middles, lines[0]), seen):
            # A triangle of three points on one straight edge has no area, and leaves the cutter open.
            u, v = got[f[1]] - got[f[0]], got[f[2]] - got[f[0]]
            if inside and abs(u.x * v.y - u.y * v.x) > 1e-7:
                faces.append([at(got[v], t) for v in f])
                mats.append(material(through))

    def wall(line, t0, t1):
        for a, b in zip(line, line[1:] + line[:1]):
            faces.append([at(a, t0), at(b, t0), at(b, t1), at(a, t1)])
            mats.append(0)

    sheet([outer], -0.04, lambda through: 0)
    wall(outer, -0.04, depth)
    for i in range(len(edge)):
        j = (i + 1) % len(edge)
        faces.append([at(outer[i], depth), at(outer[j], depth), at(edge[j], depth), at(edge[i], depth)])
        mats.append(0)
    wall(edge, depth, PANE_LEVEL)
    sheet([edge, clear], PANE_LEVEL, lambda through: 1 if through else 2)
    obj = mesh_from(name, verts, faces, [black, glass, backed], mats, smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.hide_render = True
    obj.display_type = "WIRE"
    # An open cutter moves every cut of the car to the exact solver, which spoils windows far from this one.
    report("body", f"{name}'s cutter is closed", closed(obj), "it has open edges")
    return link(obj, collection)


def panes_bare(face, shell):
    """Checks that each exposed pane is all there is of the front inside its edge."""
    if not face.get("screenPanes"):
        return
    tree = skin(NOSE_AT[1], cut=True)
    names = [m.name if m else "" for m in shell.data.materials]
    looked, over = 0, []
    for edge in face["screenPanes"]:
        x0, x1, y0, y1 = bounds(edge)
        places = np.stack(np.meshgrid(np.linspace(x0, x1, 30), np.linspace(y0, y1, 50)), axis=2).reshape(-1, 2)
        for q in places[within(places, moved(edge, -0.004))].tolist():
            hit = tree.ray_cast(Vector((NOSE_AT[0] - 3, *q)), Vector((1.0, 0.0, 0.0)))[2]
            looked += 1
            if hit is None or not names[shell.data.polygons[hit].material_index].startswith("glass"):
                over.append(tuple(round(c, 2) for c in q))
    report("body", "nothing of the front is left over an exposed pane", not over, f"{len(over)} of {looked} places show something else, at {over[:3]}")
    looked, holes = 0, []
    widths = face.get("paneGaps") or [face.get("grooveSize", (0.012, 0.012))[0]] * len(face["screenPanes"])
    for edge, width in zip(face["screenPanes"], widths):
        for q in spaced(moved(edge, width / 2), 0.01, pitch=0.004):
            hit = tree.ray_cast(Vector((NOSE_AT[0] - 3, *q)), Vector((1.0, 0.0, 0.0)))[2]
            looked += 1
            if hit is None or names[shell.data.polygons[hit].material_index].startswith(("glass back", "cab")):
                holes.append(tuple(round(c, 3) for c in q))
    report("body", "the gap round an exposed pane has no hole into the cab", not holes, f"{len(holes)} of {looked} places go through, at {holes[:3]}")


def front_details(face, p, collection):
    own = face.get("pillar")
    set_in = None
    if own:
        set_in = bpy.data.collections.new("pillar cuts")
        bpy.context.scene.collection.children.link(set_in)

    def target(pts):
        """Where an outline is cut: the pillar, where it stands over it, else the face."""
        return (on_pillar(own["front"]), set_in) if own and holds(own["outline"], pts) else (on_face, collection)

    # Windscreens and the gangway door's window, set in gaskets, with wipers.
    round_it = face.get("bowed") or face.get("recess") or any(bowed(q, on_face) for q in face["screens"])
    # A gap's walls face every way, and lit they'd show as a pale edging beside it.
    gap = materials.unlit("panel gap", srgb(face["gapColor"])) if face.get("gapColor") else p.rubber
    pane = screen_glass(face, p)
    paned = face.get("screenPanes") or []
    if paned:
        backed = screen_glass(face, p, backed=True)
    for k, edge in enumerate(paned):
        clear = next(screen for screen in face["screens"] if holds(edge, screen))
        width = face["paneGaps"][k] if face.get("paneGaps") else face.get("grooveSize", (0.012, 0.012))[0]
        screen_pane(f"screen pane{k}", edge, clear, width, gap, pane, backed, collection)
    for k, screen in enumerate(face["screens"]):
        if any(holds(edge, screen) for edge in paned):
            continue
        place, cuts = target(screen)
        cut = cutter_grid if round_it and place is on_face else cutter
        cut(f"screen{k}", screen, place, face.get("screenDepth", PANE_DEPTH), pane, sealed(p, p.rubber if GASKET else p.black), cuts)
        if GASKET:
            lone(gasket(f"screen gasket{k}", screen, place, sealed(p), radius=0.013), screen, face["screens"])
    for k, g in enumerate(face.get("grooves") or []):
        place, cuts = target(g)
        width, depth = face.get("grooveSize", (0.012, 0.012))
        inside = gap
        # The front view's paint alone: a gap's walls face sideways, and would take the side's where the front is painted differently.
        if face.get("panelGaps"):
            depth, inside = 0.03, p.front
        if face.get("grooveWidths"):
            width = face["grooveWidths"][k]
        groove(f"face groove{k}", g, place, width, depth, inside, cuts)
    for k, g in enumerate(face.get("hairlines") or []):
        place, cuts = target(g)
        groove(f"face hairline{k}", g, place, 0.003, 0.003, p.front, cuts)
    if own:
        room = let_in(pillar(own, p, 0.3), collection)
        bpy.data.objects.remove(room, do_unlink=True)
        obj = pillar(own, p)
        if set_in.objects:
            cut = obj.modifiers.new("cut", "BOOLEAN")
            cut.operation, cut.operand_type, cut.collection = "DIFFERENCE", "COLLECTION", set_in
            cut.solver = "MANIFOLD" if all(closed(o) for o in (obj, *set_in.objects)) else "EXACT"
            cut.material_mode = "TRANSFER"
        fitted.baked([obj])
        fitted.evened(obj, LEAF_EDGE)
    # Grilles on a flat face: a perforated panel just proud of the paint.
    for k, gr in enumerate(face.get("grilles") or []):
        bars = p.face_grille_at(sum(q[0] for q in gr) / len(gr), sum(q[1] for q in gr) / len(gr))
        lone(grille(k, gr, face.get("grilleBoss") or 0.0, bars), gr, face["grilles"])
    for k, r in enumerate(face.get("raised") or []):
        raised(k, r, face, p)
    for k, t in enumerate(face.get("trims") or []):
        # A strip of bright metal laid on the skin, following it.
        # Let in, so it stands its own height proud wherever the skin there isn't quite the face's surface.
        let_in(cover(f"trim{k}", spaced(t["outline"], 0.03), on_face, -t["proud"], 0.006, p.steel_bright), collection)
    for k, l in enumerate(face.get("lenses") or []):
        lens_lamp(f"lens{k}", l, p, collection)
    for k, b in enumerate(face.get("bands") or []):
        band(f"band{k}", b, p.bright_strip)
    # Recesses cut back into the face (the coupler's, between the skirts).
    for k, r in enumerate(face.get("recesses") or []):
        # A plain dark grey inside, untinted, as the castings and the recess's own primer are, not the paint's black.
        cutter(f"recess{k}", r["outline"], on_face, r["depth"], p.cave, p.cave, collection)
        if r["depth"] > 0.25:
            # A recess deep enough to stand in has a rounded lip round its mouth.
            rim(f"recess lip{k}", r["outline"], 0.016, 0.006, painted(p, "block", p.black))
    for k, lip in enumerate(face.get("lips") or []):
        rim(f"plate edge{k}", lip["outline"], lip["width"], lip["rise"], p.named(f"paint:{lip['color']}"))
    # Lamp clusters: a housing cut straight back into the body, for what `lamp` puts in it.
    for k in range(len(face["lamps"])):
        lamp_cut(face, k, p, collection)
        if face.get("lampBand"):
            lamp_band(f"lamp band{k}", face["lamps"][k], face["lampBand"], p.satin)

    # Pockets cut back into the face: a coupler's opening between bumper blocks.
    for k, pocket in enumerate(face.get("pockets") or []):
        colour = pocket.get("color")
        inside = p.steel if colour == "steel" else p.named(f"paint:{colour}") if colour else p.recess
        cut = cutter_grid if bowed(pocket["outline"], on_face) else cutter
        cut(f"pocket{k}", pocket["outline"], on_face, pocket["depth"], inside, inside, collection)

    # Blocks standing out ahead of the face, ribbed across: anticlimbers.
    for k, b in enumerate(face.get("blocks") or []):
        line, n = spaced(b["outline"], 0.02), b.get("ribs") or 0
        front, (z0, z1, y0, y1) = min(face_x(*q) for q in line), bounds(line)
        # `follow`: every point of the outline stands the same depth off the face behind it, so the block wraps round the corner.
        foot = (lambda q: face_x(*q)) if b.get("follow") else (lambda q: front)
        paint = p.named(f"matte:{b['color']}") if b.get("color") else painted(p, "block", p.black)

        def slab(name, outline, ahead, behind, bevel):
            return carried(name, [[(foot(q) + d, *q) for q in outline] for d in (ahead, behind)], paint, bevel)

        pieces = [slab("block", line, -b["depth"], 0.15, 0.012)]
        for i in range(n):
            # Each rib a bar across the block's front, a little proud of it.
            y, high = y0 + (y1 - y0) * (i + 0.5) / n, (y1 - y0) / n * 0.28
            rib = spaced([(z0 + 0.012, y - high), (z1 - 0.012, y - high), (z1 - 0.012, y + high), (z0 + 0.012, y + high)], 0.02)
            pieces.append(slab("rib", rib, -b["depth"] - 0.018, -b["depth"] + 0.02, 0.006))
        obj = weld(f"block{k}", pieces)
        fitted.divided(obj.data, 0.0).set_sharp_from_angle(angle=CORNER)
        let_in(obj, collection)

    # The unit number, white on the black panel under a windscreen, or as the class says.
    if face["number"]:
        spec = face["number"]
        number(spec, p)
        if spec.get("both"):
            number({**spec, "at": (-spec["at"][0], spec["at"][1])}, p)

    if face["gangway"] and face["gangwayFrame"]:
        gangway_box(face["gangway"], face["gangwayFrame"], p)
    elif face["gangway"]:
        gangway_door(face["gangway"], face.get("gangwayMount", "surround") == "surround", p, collection)


def cab_plan(face):
    """Where a cab behind a clear windscreen is: how high its desk's top is, where the desk begins under the glass and
    where it ends, how high the floor is and where the back wall is."""
    pts = [on_face(q, PANE_DEPTH) for line in face["screens"] for q in line]
    # A desk's top is well under the glass, as a driver's is, so what's outside it doesn't throw sharp shadows on it.
    top = min(v.z for v in pts) - 0.25
    # Cuts trim the body's corners, which mustn't move the room and leave what stands in it inside the wall.
    front = max(face_x(y, z, uncut=True) for y in np.linspace(-(HALF - 0.2), HALF - 0.2, 13) for z in (top - 0.35, top)) + 0.06
    back = max(max(v.x for v in pts) + 1.2, front + 2.0)
    return top, front, front + 0.8, max(H["bottom"] + 0.12, top - 1.05), back


# How thick the cab's walls and glass are, along a line out from its middle.
CAB_WALL = 0.07


def inside_outline(q, line):
    """Whether a point is within a closed outline."""
    a, b = np.array(line, float).T
    c, d = np.roll(a, 1), np.roll(b, 1)
    crosses = (b > q[1]) != (d > q[1])
    return bool(np.count_nonzero(crosses & (q[0] < (c - a) * (q[1] - b) / np.where(d == b, 1e-9, d - b) + a)) % 2)


def near_outline(points, line, by):
    """Whether any of some points is within a closed outline or within `by` of it."""
    # All at once: a point at a time, the cab's room spent far longer making arrays than working on them.
    q = np.array(points, float)[:, None]
    a = np.array(line, float)
    b = np.roll(a, 1, axis=0)
    (x, y), (u, v) = a.T, b.T
    crosses = (y > q[..., 1]) != (v > q[..., 1])
    if (np.count_nonzero(crosses & (q[..., 0] < (u - x) * (q[..., 1] - y) / np.where(v == y, 1e-9, v - y) + x), axis=1) % 2).any():
        return True
    ab, aq = b - a, q - a
    t = np.clip((aq * ab).sum(2) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    return bool((np.hypot(*np.moveaxis(aq - ab * t[..., None], 2, 0)) < by).any())


def spread_over(f, n=6):
    """Places all over a triangle of a bmesh: its corners and a grid between them."""
    a, b, c = (v.co for v in f.verts[:3])
    return [a + (b - a) * (i / n) + (c - a) * (j / n) for i in range(n + 1) for j in range(n + 1 - i)]


def cab_hollow(face, p, collection):
    """The cab is a room in the car, cut out of it: the car's own section all the way back from the glass to the back
    wall, CAB_WALL in from its skin, over the desk's top under the glass and over the floor behind the desk. What's cut
    takes the cab's colours, and behind glass it's the glass's back."""
    if not face.get("screens"):
        return
    top, front, desk_end, floor, back = cab_plan(face)
    car = NOSE_AT[1]
    shell = skin(car)

    def highest(x):
        hit = shell.ray_cast(Vector((x, 0.0, H["roof"] + 1.0)), Vector((0.0, 0.0, -1.0)))[0]
        return hit.z if hit is not None else 0.0

    def wall(x, z):
        out = []
        for side in (1, -1):
            hit = shell.ray_cast(Vector((x, 0.0, z)), Vector((0.0, side, 0.0)))[0]
            out.append(abs(hit.y) if hit is not None else HALF)
        return min(out)

    x = front - 0.3
    while highest(x) - top < 0.12 + CAB_WALL:
        x += 0.01
    stations = [(x, top)]
    while x < desk_end - 0.02:
        x = min(x + 0.02, desk_end)
        stations.append((x, top))
    stations += [(desk_end + 0.002, floor)]
    x = desk_end + 0.002
    while x < back - 0.05:
        x = min(x + 0.1, back)
        stations.append((x, floor))
    angles = np.radians(np.arange(0, 360, 5))
    rings = []
    for x, low in stations:
        mid = (low + highest(x)) / 2
        # A ring whose very middle is too near can't be shrunk to fit: its cap comes through the door's window.
        if face.get("recess") and not rings and face_x(0.0, mid) + CAB_WALL > x:
            continue
        ring = []
        for a in angles:
            d = Vector((0.0, math.cos(a), math.sin(a)))
            hit = shell.ray_cast(Vector((x, 0.0, mid)), d)[0]
            r = max(0.01, (hit - Vector((x, 0.0, mid))).length - CAB_WALL) if hit is not None else 0.5

            def at(r):
                y, z = r * math.cos(a), mid + r * math.sin(a)
                if z < low:
                    y, z = math.copysign(min(abs(y), wall(x, low) - CAB_WALL), y), low
                return y, z

            # The front is CAB_WALL ahead of the room too, however upright it is: in until it is.
            if face_x(*at(r)) + CAB_WALL > x:
                inner, outer = 0.0, r
                for _ in range(10):
                    r = (inner + outer) / 2
                    inner, outer = (r, outer) if face_x(*at(r)) + CAB_WALL <= x else (inner, r)
                r = max(0.005, inner)
            ring.append(Vector((x, *at(r))))
        # Not yet: so near the front there's hardly room for anything.
        if not rings and max(v.z for v in ring) - min(v.z for v in ring) < 0.3:
            continue
        rings.append(ring)
    n = len(angles)
    verts = [v for ring in rings for v in ring]
    faces = [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    faces += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
    lining_colour = os.environ.get("TRAIN_CAB_LINING") or face["cabLining"]
    lining = materials.cab_material(f"cab lining {lining_colour}", lining_colour, 0.7)
    # The desk and the back wall are pale, as in photos: through the glass they're what shows the cab is there.
    kinds = [materials.cab_material("cab desk", "#6A6F72", 0.6), materials.cab_material("cab floor", "#3A3C3E", 0.8), lining, materials.glass_back(),
             materials.cab_material("cab back wall", "#8E908C", 0.8)]
    # A window on one side only is dark: clear, it'd show daylight through the windscreen, with nothing opposite it.
    clear_panes = [pane for k, pane in enumerate(FEATURES["panes"]) if max(q[0] for q in pane) < cab_door_front() and pane_sides(k) == "both"]
    obj = mesh_from("cab hollow", verts, faces, kinds, [2] * len(faces), smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for f in bm.faces:
        c, zs = f.calc_center_median(), [v.co.z for v in f.verts]
        if max(abs(z - top) for z in zs) < 0.002 and c.x < desk_end + 0.001:
            f.material_index = 0
        elif max(abs(z - floor) for z in zs) < 0.002:
            f.material_index = 1
        # What's seen through the glass is the glass's back: all of the room's front that's near the skin and anywhere
        # near the windscreen or a clear side window, so no edge of it shows.
        elif c.x < face_x(c.y, c.z) + 2.5 * CAB_WALL and any(near_outline([(c.y, c.z)], line, 0.15) for line in face["screens"]):
            f.material_index = 3
        elif f.normal.x < -0.5 and any(near_outline([(q.y, q.z) for q in spread_over(f)], line, 0.15) for line in face["screens"]):
            # The room's front, however far back it is: where it faces the glass, the glass is all that's there. A flat
            # front's is one wide cap, whose middle can be far from its corners, so it's looked at all over.
            f.material_index = 3
        elif any(near_outline([(c.x, c.z)], pane, 0.15) for pane in clear_panes) and (abs(f.normal.y) > 0.5 or "paneDepth" in FEATURES):
            # Where the glass is set forward, the room's front beside a side window shows through it too.
            f.material_index = 3
        elif c.x > desk_end + 0.5 and abs(f.normal.x) > 0.7:
            f.material_index = 4
    bm.to_mesh(obj.data)
    bm.free()
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


def cab_seen(face, shell):
    """Checks that the cab is what's seen through every part of each windscreen. Looking straight in, the first of the
    car behind the glass must be the glass's back, and past that the cab's room: anything else is the skin left uncut
    behind the glass, or the room's wall up against it, which show as ragged patches where the cab is missing."""
    if not face.get("screens"):
        return
    ev = shell.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    tree = BVHTree.FromPolygons([ev.matrix_world @ v.co for v in me.vertices], [f.vertices[:] for f in me.polygons])
    names = [m.name if m else "" for m in me.materials]
    kind = [names[f.material_index] if f.material_index < len(names) else "" for f in me.polygons]
    ev.to_mesh_clear()
    looked, wrong, first = 0, collections.Counter(), {}
    for line in face["screens"]:
        inner = moved(line, -0.04)
        zs, ys = [q[0] for q in inner], [q[1] for q in inner]
        for i in range(24):
            for j in range(24):
                q = (min(zs) + (max(zs) - min(zs)) * (i + 0.5) / 24, min(ys) + (max(ys) - min(ys)) * (j + 0.5) / 24)
                if not inside_outline(q, inner):
                    continue
                looked += 1
                skin_x = face_x(*q)
                at, seen, depth = Vector((skin_x - 0.2, *q)), [], 0.0
                for _ in range(6):
                    hit, _n, k, _d = tree.ray_cast(at, Vector((1, 0, 0)), 4.0)
                    if hit is None:
                        break
                    seen.append(kind[k])
                    depth = hit.x - skin_x
                    if not kind[k].startswith("glass"):
                        break
                    at = hit + Vector((1e-4, 0, 0))
                last, why = (seen[-1] if seen else "nothing"), None
                if not any(k.startswith("glass back") for k in seen):
                    # Well back from the glass, the room's own wall or ceiling is simply what's seen of the cab.
                    why = ("the room's wall up against the glass" if depth < 2.5 * CAB_WALL else None) if last.startswith("cab") else last
                elif not last.startswith("cab"):
                    why = last
                why = "the skin left behind it" if why and why.startswith("glass") else why
                if why:
                    wrong[why] += 1
                    first.setdefault(why, tuple(round(c, 2) for c in q))
    detail = ", ".join(f"{n} at {first[w]} (across, up) shows through {w}" for w, n in wrong.most_common()) or f"the cab, at all {looked} places looked at"
    report("cab", "the cab is what's seen through the windscreen", not wrong, detail)


def dot_board(name, board, material):
    x, half = board["x"], board["size"] / 2
    verts, faces = [], []
    for col, row in board["cells"]:
        y, z = board["z0"] - col * board["pitch"], board["h0"] - row * board["pitch"]
        n = len(verts)
        verts += [(x, y - half, z - half), (x, y - half, z + half), (x, y + half, z + half), (x, y + half, z - half)]
        faces.append((n, n + 1, n + 2, n + 3))
    return link(mesh_from(name, verts, faces, [material], smooth=False))


def cabin(face):
    """A class's own things in the cab (Face.cabin). A fitting can't stand here: it would be cut away as inside the body."""
    for k, thing in enumerate(face.get("cabin") or []):
        kind, colour, *strength = ["", thing["color"]] if thing["color"].startswith("#") else thing["color"].split(":")
        if kind == "flat":
            shade = materials.unlit(f"cab flat{k}", srgb(colour))
        else:
            shade = materials.emissive(f"cab glow{k}", srgb(colour), float(strength[0])) if kind == "glow" else materials.cab_material(f"cab thing{k}", colour, 0.8)
        if "dots" in thing:
            obj = dot_board(f"cab thing{k}", thing["dots"], shade)
        else:
            x0, x1, z0, z1, y0, y1 = thing["box"]
            obj = box(f"cab thing{k}", x0, x1, y0, y1, z0, z1, shade, bevel=thing.get("bevel", 0.0))
        per_view(obj, thing)


def cab_inside(face):
    """What's in the cab that cab_hollow cut, as the train cards' 345 had it: a hood over the desk's screens and papers
    on it, and the driver's seat on the left. Each stands on the desk or the floor. Only light that comes in by the
    glass lights them."""
    if not face.get("screens"):
        return
    top, front, _, floor, _ = cab_plan(face)
    shell = skin(NOSE_AT[1], cut=True)

    def wall(x, z):
        """How far out the cab's side is, at x along and z up: the nearer side of the two."""
        out = []
        for side in (1, -1):
            hit = shell.ray_cast(Vector((x, 0.0, z)), Vector((0.0, side, 0.0)))[0]
            out.append(abs(hit.y) if hit is not None else HALF)
        return min(out)

    gap = 0.0005
    box("cab hood", front + 0.4, front + 0.62, -0.42, 0.42, top + gap, top + 0.13, materials.cab_material("cab dark", "#08090A", 0.6), bevel=0.02)
    paper = materials.cab_material("cab paper", "#B9B7B0", 0.9)
    for k, (dx, dy, w, d) in enumerate(((0.10, 0.62, 0.21, 0.15), (0.18, -0.62, 0.25, 0.18))):
        box(f"cab paper{k}", front + dx, front + dx + d, dy - w / 2, dy + w / 2, top + gap, top + 0.003, paper, bevel=0.0)["one side"] = True
    cloth = materials.cab_material("cab seat", "#171B24", 0.95)
    cabin(face)
    x = front + 1.15
    # As far to the side as the room is wide there, all the way up the seat.
    half = min(wall(x_, z) for x_ in np.linspace(x - 0.25, x + 0.37, 4) for z in np.linspace(top - 0.45, top + 0.52, 5))
    y = -min(half * 0.45, half - 0.3)
    # It stands on what's under it, which is the floor if the room is as built.
    under = [shell.ray_cast(Vector((x + dx, y + dy, top - 0.46)), Vector((0.0, 0.0, -1.0)))[0] for dx in (-0.08, 0.08) for dy in (-0.08, 0.08)]
    if y > -0.2 or any(hit is None for hit in under) or top - 0.45 - max(hit.z for hit in under) < 0.1:
        return
    floor = max(hit.z for hit in under)
    # The driver sits on one side, so the seat is only there.
    seat = [
        box("cab seat post", x - 0.08, x + 0.08, y - 0.08, y + 0.08, floor + gap, top - 0.45, materials.cab_material("cab seat frame", "#0C0D0E", 0.5), bevel=0.01),
        box("cab seat", x - 0.25, x + 0.25, y - 0.25, y + 0.25, top - 0.45 + gap, top - 0.32, cloth, bevel=0.04),
        box("cab seat back", x + 0.25 + gap, x + 0.37, y - 0.24, y + 0.24, top - 0.45 + gap, top + 0.30, cloth, bevel=0.04),
        box("cab seat head", x + 0.27, x + 0.36, y - 0.14, y + 0.14, top + 0.30 + gap, top + 0.52, cloth, bevel=0.03),
    ]
    for part in seat:
        part["one side"] = True


def front_fittings(face, p):
    """What's fixed to the front once its openings are cut: the lamps, their glass and the wipers."""
    for k, line in enumerate(face["lamps"]):
        there = set(bpy.data.objects)
        lamp(face, k, p)
        # One that's on one side only.
        z, y = (sum(q[i] for q in line) / len(line) for i in (0, 1))
        if not any(math.dist((-z, y), [sum(q[i] for q in other) / len(other) for i in (0, 1)]) < 0.02 for other in face["lamps"]):
            for obj in set(bpy.data.objects) - there:
                obj["one side"] = True
    if face["wipers"]:
        met = caster(lambda o: abs(first_x(o) - NOSE_AT[0]) < 3)
        for k, w in enumerate(face["wipers"]):
            parts = wiper(k, w["pivot"], w["tip"], w.get("blade"), face["screens"], met, p, elbow=w.get("elbow"), pantograph=w.get("pantograph", False), heavy=w.get("heavy", 1.0), washer=w.get("washer"), hose=w.get("hose"), linkage=w.get("linkage"))
            mirrored = lambda v: all(abs(a[0] + b[0]) < 0.003 and abs(a[1] - b[1]) < 0.003 for a, b in ((v["pivot"], w["pivot"]), (v["tip"], w["tip"])))
            if not any(mirrored(v) for v in face["wipers"]):
                for obj in parts:
                    obj["one side"] = True
    for k, h in enumerate(face.get("handles") or []):
        face_handle(k, h, p)
    for k, l in enumerate(face.get("roofLamps") or []):
        roof_lamp(k, l, p)
    for k, s in enumerate(face.get("screws") or []):
        at = tuple(s["at"])
        metal = p.named(f"paint:{s['color']}") if s.get("color") else p.steel
        if s.get("flat"):
            screw_head(f"screw{k}", at, s["r"], metal, p.black if s.get("socket") else None)
            continue
        x = face_x(*at)
        # A flat round head on the face: standing_on puts its back on the skin, however it curves there.
        # Its front stands clear of the skin all round even where that slopes, and its back reaches the skin.
        rise = max(abs(face_x(at[0], at[1] + d) - x) for d in (-s["r"], s["r"]))
        bar(f"screw{k}", [Vector((x + 0.004 + 2 * rise, *at)), Vector((x - 0.004 - rise, *at))], s["r"], metal, sides=16, start=standing_on())


def standing_on():
    """What moves a point back along the train onto the front's skin, or on a long nose the skin laid over it (cladding.py), so that what's fixed there stands on it."""
    laid = bpy.data.objects.get("nose skin")
    laid = laid and BVHTree.FromObject(laid, bpy.context.evaluated_depsgraph_get())

    def foot(v):
        hit = laid and laid.ray_cast(Vector((NOSE_AT[0] - 3, v.y, v.z)), Vector((1, 0, 0)))[0]
        x = face_x(v.y, v.z) if not hit else min(hit.x, face_x(v.y, v.z))
        return Vector((x - CLEAR, v.y, v.z))

    return foot


def screw_head(name, at, r, metal, recess=None):
    """A head lying flat on the skin whichever way that faces, not one pointing ahead along the train."""
    foot = standing_on()
    here, across, up = (foot(Vector((0, at[0] + dy, at[1] + dz))) for dy, dz in ((0, 0), (0.004, 0), (0, 0.004)))
    normal = (across - here).cross(up - here).normalized()
    if normal.x > 0:
        normal.negate()
    if not recess:
        bar(name, [here + normal * 0.0012, here - normal * 0.004], r, metal, sides=16)
        return
    # Its face with a chamfer down into a hex socket: (radius as a share of r, metres out from the skin, hex).
    profile = [(1.0, -0.004, False), (1.0, 0.0009, False), (0.88, 0.0013, False), (0.54, 0.0013, True), (0.45, 0.0006, True), (0.42, 0.0002, True)]
    side = normal.orthogonal().normalized()
    other, n = normal.cross(side), 12
    hexed = lambda a: math.cos(math.pi / 6) / math.cos(a % (math.pi / 3) - math.pi / 6)
    verts = [here + (side * math.cos(a) + other * math.sin(a)) * (r * s * (hexed(a) if flat else 1.0)) + normal * out
             for s, out, flat in profile for a in (math.tau * i / n for i in range(n))]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(profile) - 1) for i in range(n)]
    mats = [0 if j < 3 else 1 for j in range(len(profile) - 1) for _ in range(n)]
    faces.append(tuple(range((len(profile) - 1) * n, len(profile) * n)))
    faces.append(tuple(reversed(range(n))))
    made(name, verts, faces, [metal, recess], [*mats, 1, 0])


def roof_lamp(k, l, p):
    """A marker lamp standing proud of the skin: a short round housing square to it, its front edge eased, and the lens set in it."""
    at, r, rim, out = tuple(l["at"]), l["r"], l["rim"], l["out"]
    lens_w, lens_h = l.get("lens") or (2 * r, 2 * r)
    w, h = l.get("housing") or (lens_w + 2 * rim, lens_h + 2 * rim)
    shell = p.named(l["color"]) if l.get("color") else p.black
    # It points ahead, along the train, whatever the skin's slope: its sides go straight back to it, so none of them goes into it.
    ring = [(at[0] + w / 2 * math.cos(a), at[1] + h / 2 * math.sin(a)) for a in (math.tau * i / 16 for i in range(16))]
    nose = min(face_x(*q) for q in [at, *ring]) - out
    centre = lambda x: Vector((x, at[0], at[1]))
    from forms import bar as flat_bar  # forms is built on this module

    if l.get("square"):
        # A housing with square sides and well-rounded corners (700121's): its back goes in as far as the skin is
        # anywhere behind it, so that none of it stands off a dome that slopes away above.
        back = max(face_x(*q) for q in [at, *ring]) + 0.01
        body = flat_bar(f"roof lamp{k}", centre(back), centre(nose), h, w, shell, bevel=min(w, h) * 0.3)
    else:
        body = bar(f"roof lamp{k}", [centre(face_x(*at) + 0.01), centre(nose)], (w / 2, h / 2), shell, sides=40, start=standing_on(), across=(0, 1, 0))
    if l.get("lens"):

        # An oblong lens, upright, its face a little proud of the housing's.
        lens = flat_bar(f"roof lamp lens{k}", centre(nose + 0.006), centre(nose - 0.003), lens_h, lens_w, p.led, bevel=0.004)
    else:
        lens = bar(f"roof lamp lens{k}", [centre(nose + 0.006), centre(nose - 0.004)], r, p.led, sides=40, domed=True)
    obj = weld(f"roof lamp{k}", [body, lens])
    if abs(at[0]) > 0.003:
        obj["one side"] = True
    return obj


def face_handle(k, h, p):
    """A grab handle across the face: one round bar bent from the face out and along and back, its feet on the face."""
    a, b, out, r = tuple(h["from"]), tuple(h["to"]), h["out"], 0.013
    foot = standing_on()

    line = bent([square_to_face(a, 0.0), square_to_face(a, -out), square_to_face(b, -out), square_to_face(b, 0.0)], min(2.5 * r, out * 0.8))
    obj = bar(f"face handle{k}", line, r, p.steel_bright, start=foot, end=foot)
    mirrored = any(abs(o["from"][0] + h["from"][0]) < 0.003 and abs(o["from"][1] - h["from"][1]) < 0.003 for o in FEATURES["face"].get("handles") or [])
    if not mirrored:
        obj["one side"] = True
    return obj


# --- Lamps ------------------------------------------------------------------------------------

# Every head lamp as built, for the glow round it (studio.glows): its centre, where its light comes out of the glass over it and which way that faces, and its radius.
HEADS = []
# How deep each sort of lamp's housing is, at the least.
LAMP_DEPTH = {"recessed": 0.07, "flush": 0.014, "glazed": 0.06}
# How far behind the glass each sort is.
LAMP_BACK = {"recessed": 0.02, "flush": 0.003, "glazed": 0.018}
# The glass over a housing: how far in from the skin it is, how thick, and how far in from the housing's edge it stops.
GLASS_IN, GLASS_THICK, GLASS_EDGE = 0.002, 0.003, 0.001
# A lamp's bowl: how deep, how thick, and how wide what's lit in it is, of its radius. A real one's light is small, at
# the bowl's middle, and the chrome round it is bright because it mirrors that light (TRAIN_BEAM=0.66 for the old disc).
# Whether the leading cab's head lamps are lit (TRAIN_HEADLAMPS=on). Off, as most photos of a train standing have them.
HEADLAMPS_ON = os.environ.get("TRAIN_HEADLAMPS", "off") == "on"
# Whether the leading cab's tail lamps are lit red (TRAIN_TAILLAMPS=on), as at the back of a train in a photo of it standing.
TAILLAMPS_ON = os.environ.get("TRAIN_TAILLAMPS", "off") == "on"
# How far a domed lens bulges, of its radius.
DOME = 0.3
DISH_DEPTH, DISH_THICK, BEAM = 0.22, 0.003, float(os.environ.get("TRAIN_BEAM", "0.3"))
# How thick a tail lamp's lens is.
LENS = 0.006
# The lip round a glazed lamp: how wide it is, and how far it stands out.
LIP_WIDTH = 0.014
LIP_RISE = 0.003
# The black left between a lamp cluster's rim and the reflector box in its end.
DISH_BORDER = 0.016
# An LED cluster's emitters: a honeycomb, this far apart for a cluster of
# radius 1, each this big; the outer ring this far in from the edge.
LED_PITCH = 0.26
LED_SIZE = 0.075
LED_EDGE = 0.86


def circle(c, r, n=48):
    return [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in (math.tau * i / n for i in range(n))]


def lamp_housing(face, k):
    """A lamp cluster's housing, as the front view has it, and the same the other way round on the other side: a little bigger than it's drawn, if there's room before the next."""
    outline, others = face["lamps"][k], [q for j, other in enumerate(face["lamps"]) if j != k for q in other[::2]]
    bigger = min(face.get("lampMargin", 0.012), (min((math.dist(p, q) for p in outline[::2] for q in others), default=1.0) - 0.005) / 2)
    side = math.copysign(1, sum(z for z, _ in outline))
    line = [(side * z, y) for z, y in outline]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(line, line[1:] + line[:1])) < 0:
        line.reverse()
    first = max(range(len(line)), key=lambda i: line[i])
    line = spaced(offset(loosened(line[first:] + line[:first], 0.014), bigger), 0.03, 0.0001)
    return [(side * z, y) for z, y in line]


def lamp_band(name, outline, spec, material):
    """A flat band laid on the face, `proud` of it (Face.lampBand): a stadium filling a lamp cluster's drawn outline, and inside it the same `width` in."""
    zs, ys = zip(*outline)
    y, r = (min(ys) + max(ys)) / 2, (max(ys) - min(ys)) / 2
    ends = (max(zs) - r, 1.0), (min(zs) + r, -1.0)

    def loop(r):
        return [(z + way * r * math.sin(math.pi * i / 48), y - way * r * math.cos(math.pi * i / 48)) for z, way in ends for i in range(49)]

    # The straights cut too, so they follow the face.
    def cut(line):
        return [(a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n) for k, (a, c) in enumerate(zip(line, line[1:] + line[:1])) for n in [12 if k % 49 == 48 else 1] for i in range(n)]

    outer, inner = cut(loop(r)), cut(loop(r - spec["width"]))
    across, n = 4, len(outer)
    verts = [on_face((a[0] + (c[0] - a[0]) * k / across, a[1] + (c[1] - a[1]) * k / across), -spec["proud"]) for a, c in zip(outer, inner) for k in range(across + 1)]
    row = across + 1
    faces = [(i * row + k, i * row + k + 1, (i + 1) % n * row + k + 1, (i + 1) % n * row + k) for i in range(n) for k in range(across)]
    obj = mesh_from(name, verts, faces, [material])
    if obj.data.polygons[0].normal.x > 0:
        obj.data.flip_normals()
    return link(obj)


def rim(name, outline, width, rise, material):
    """A rounded lip standing `rise` proud of the face round an opening's mouth, `width` wide, from its edge out."""
    turns = [math.radians(15 * a) for a in range(7)]
    profile = [(CLEAR, -CLEAR), *((CLEAR + rise * (1 - math.cos(a)), -rise * math.sin(a)) for a in turns[1:]),
               *((width - rise * (1 - math.cos(a)), -rise * math.sin(a)) for a in turns[:0:-1]), (width, -CLEAR)]
    line = followed(outline, on_face)
    return ring(name, [[square_to_face(q, t) for q in spread(line, d)] for d, t in profile], material)


def spread(line, d):
    """A closed line on the front moved out by `d`, as far as it is over the skin and not as it's seen from ahead."""
    out = []
    for q, to in zip(line, moved(line, 0.004)):
        far = (on_face(to, 0.0) - on_face(q, 0.0)).length / math.dist(q, to)
        out.append((q[0] + (to[0] - q[0]) / 0.004 * d / far, q[1] + (to[1] - q[1]) / 0.004 * d / far))
    return out


def into_lamp(face, k):
    """Places [z, y] of a lamp cluster `t` metres in from the skin: half way between straight back, which is how its lamps look out, and square to the skin, which is how it's seen from beside."""
    zs, ys = zip(*face["lamps"][k])
    dz, dy = surface_slope(sum(ys) / len(ys), sum(zs) / len(zs))
    way = (Vector((1.0, -dz, -dy)).normalized() + Vector((1.0, 0.0, 0.0))).normalized()
    # A lamp in a box of its own is seen through its pane from dead ahead, wherever the roof slopes.
    if any(u.get("box") for u in face["lampUnits"][k]):
        way = Vector((1.0, 0.0, 0.0))
    # Straight back right beside where a front's middle is cut back, or it'd come out through the wall of that.
    rows = (face.get("hollow") or {}).get("rows")
    if rows and min(abs(z) - np.interp(y, [r["y"] for r in rows], [r["half"] for r in rows], -1, -1) for z, y in face["lamps"][k]) < 0.06:
        way = Vector((1.0, 0.0, 0.0))
    place = lambda q, t: on_face(q, 0.0) + way * t
    place.front, place.way = True, way
    # How many times further it is to the housing's floor straight back.
    place.back = way.dot(Vector((1.0, -dz, -dy)))
    return place


def lamp_tilt(face, c, r):
    """How the front falls back across and up over a lamp that lies along it (Face.lampRake)."""
    if not face.get("lampRake"):
        return 0.0, 0.0
    h = 0.7 * r
    return tuple((face_x(c[0] + h * u, c[1] + h * v) - face_x(c[0] - h * u, c[1] - h * v)) / (2 * h) for u, v in ((1, 0), (0, 1)))


def lie_along(face, k, i, at, r, objs):
    """Leans what's made of a lamp, square to the train about `at`, to lie as the front does there."""
    if not face.get("lampRake"):
        return
    u = face["lampUnits"][k][i]
    a, b = lamp_tilt(face, (u["x"], u["y"]), r)
    lean = Matrix(((1, a, b, -a * at[0] - b * at[1]), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    bpy.context.view_layer.update()
    for obj in objs:
        obj.data.transform(obj.matrix_world.inverted() @ lean @ obj.matrix_world)


def lamp_plan(face, k):
    """How a lamp cluster's made: how deep its housing is, and each lamp's kind, the middle of its rim, its radius and how far back its body goes. Lamps look straight ahead, so the more the front leans the deeper they stand. Each is no bigger than the housing holds, and clear of the next."""
    style, edge, place = face.get("lampStyle") or "recessed", lamp_housing(face, k), into_lamp(face, k)

    def to_skin(v):
        """How far on the skin is from a place, the way the housing goes in."""
        hit = skin(NOSE_AT[1]).ray_cast(v - place.way, place.way)[0]
        return 0.0 if hit is None else (hit - v).dot(place.way)

    def ring_of(c, r):
        return [to_skin(v) for v in (on_face(c, 0.0) + Vector((0.0, r * math.cos(a), r * math.sin(a))) for a in (math.tau * i / 24 for i in range(24)))]

    def behind(c, r):
        """The ring's places past the lamp's own face, which leans with the front where it lies along it."""
        a, b = lamp_tilt(face, c, r)
        lean = place.way.x - a * place.way.y - b * place.way.z
        return [o - r * (a * math.cos(t) + b * math.sin(t)) / lean for o, t in zip(ring_of(c, r), (math.tau * i / 24 for i in range(24)))]

    def holds_lamp(c, r):
        over = [(v + place.way * t).yz for v, t in zip((on_face(c, 0.0) + Vector((0.0, *q)) for q in circle((0.0, 0.0), r, 24)), ring_of(c, r))]
        return all(holds(edge, [q]) and min(_to_segment(q, edge[i - 1], edge[i]) for i in range(len(edge))) > 0.003 for q in over)

    units = []
    for u in face["lampUnits"][k]:
        c = (u["x"], u["y"])
        r = next((u["r"] * f for f in np.linspace(1, 0.4, 25) if holds_lamp(c, u["r"] * f)), u["r"] * 0.4)
        units.append((u["kind"], c, float(r)))
    units = [(kind, c, min([r, *(r * (math.dist(c, at) - 0.002) / (r + other) for _, at, other in units if at != c)])) for kind, c, r in units]
    off = [behind(c, r) for _, c, r in units]
    # One lying along the front is just under its glass.
    ins = [max(0.0, *o) + GLASS_IN + GLASS_THICK + (0.006 if face.get("lampRake") else LAMP_BACK[style]) for o in off]
    # A lamp in a reflector box stands where its class measured it, which can be nearer the glass than the usual seat.
    ins = [u["deep"] if u.get("dish") and u.get("deep") else max(t, u.get("deep", 0)) for t, u in zip(ins, face["lampUnits"][k])]
    depth = max([LAMP_DEPTH[style], *(t - min(o) + max(r * DISH_DEPTH + DISH_THICK, r * LED_SIZE + LENS) + 0.01 for t, o, (_, _, r) in zip(ins, off, units))])
    out = []
    for (kind, c, r), o, t in zip(units, off, ins):
        rim = place(c, t)
        out.append((kind, rim, r, rim.x + (depth - t + max(o)) * place.back + 0.01))
    return depth, out


def _to_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def lamp_materials(face, p):
    """What a lamp cluster's housing is made of: its floor, with its lamps' bodies, and its walls."""
    style = face.get("lampStyle") or "recessed"
    own = painted(p, "lampHousing", None)
    if own:
        return own, own
    if style == "glazed":
        back = p.black if face.get("lampBack") == "black" else p.named(f"paint:{face['lampBack']}") if face.get("lampBack") else p.recess
        return back, back
    if style == "flush":
        return p.black, p.black
    walls = p.black if face.get("lampRim") == "black" else p.named(f"paint:{face['lampBack']}") if face.get("headLens") == "domed" and face.get("lampBack") else p.chrome
    return p.named(f"paint:{face['lampBack']}") if face.get("lampBack") else p.metal, walls


def lamp_cut(face, k, p, collection):
    """A lamp cluster's housing cut into the front, and in its floor a seat for each lamp."""
    housing, (floor, walls) = lamp_housing(face, k), lamp_materials(face, p)
    depth, units = lamp_plan(face, k)
    cutter(f"lamp{k}", housing, into_lamp(face, k), depth, floor, walls, collection)
    for i, (_, rim, r, back) in enumerate(units):
        seat = disc(f"lamp seat{k}{i}", rim.yz, r + CLEAR, rim.x, back, floor)
        seat.modifiers.clear()
        seat.hide_render, seat.display_type = True, "WIRE"
        collection.objects.link(seat)
        lie_along(face, k, i, rim.yz, r, [seat])
    if face.get("lampStyle") == "glazed" and face.get("lampLip", True):
        # The joint round the lip, where the lamp's moulding meets the body.
        front_groove(f"lamp joint{k}", spread(housing, LIP_WIDTH + 0.004), 0.004, 0.006, painted(p, "lampJoint", p.seam), collection)


# How wide a frosted lamp lens is, of the bowl it's in.
LENS_OF_BOWL = 0.84


def lamp(face, k, p):
    """What's in a lamp cluster's housing, every lamp of it looking straight ahead, and the glass over it, which follows the front."""
    style, housing = face.get("lampStyle") or "recessed", lamp_housing(face, k)
    for i, (kind, rim, r, back) in enumerate(lamp_plan(face, k)[1]):
        n, c, x = f"{k}{i}", rim.yz, rim.x
        stood = set(bpy.data.objects)
        if style == "glazed" and face.get("glazedLens") == "frosted":
            # Behind a frosted lens of its own, each alike when they're off: nothing inside shows through (345042).
            # The lens is a little smaller than its bowl, so the bowl's black shows round it as a dark ring.
            # A head lamp lit (TRAIN_HEADLAMPS=on, the leading cab's only) shines through its frosted lens, as 345010's do.
            on = kind == "head" and HEADLAMPS_ON and not NOSE_AT[0]
            dim = SCENE["features"]["face"]["lampDim"]
            lens = (p.lit_low if dim else p.lit_in(SCENE["features"]["face"].get("lampColour"))) if on else p.lens_off
            disc(f"lamp lens{n}", c, r * LENS_OF_BOWL, x, x + LENS, lens)
            if on and not dim:
                glass, inside = on_front_normal(c, 0.0), on_front_normal(c, 0.05)
                HEADS.append((Vector((x, *c)), glass, (glass - inside).normalized(), r * LENS_OF_BOWL * SCENE["features"]["face"]["lampGlow"]))
            body, material, x = "lamp body", painted(p, "lampHousing", p.black), x + LENS
        elif face["lampUnits"][k][i].get("square"):
            square_lamp(n, c, r, x, face["lampUnits"][k][i].get("color"), p)
            body, material, x = "lamp body", p.black, x + LENS
        elif face["lampUnits"][k][i].get("dish"):
            reflector_box(n, face, k, c, r, x, face["lampUnits"][k][i]["dish"], p)
            body, material, x = "lamp body", p.black, x + LENS
        elif kind == "head":
            head_lamp(n, c, r * 0.86 if style == "glazed" else r, x, p, lens=face.get("headLens"), lit=face["lampUnits"][k][i].get("lit"))
            body, material, x = "lamp body", painted(p, "lampHousing", p.black) if style == "glazed" else lamp_materials(face, p)[0], x + r * DISH_DEPTH * (2 if face.get("headLens") == "bowl" else 1) + DISH_THICK
        elif style == "glazed":
            # A round board of LEDs in a bright ring, behind a red lens of its own where it has one.
            red, board = face.get("glazedTail") == "red", x + r * LED_SIZE + 0.004
            # Lit at the rear when the scene says so; a tail lamp of red LEDs ('led') shows them red through a clear
            # cover, and `tailLit` has them lit at the front too, as BART's are.
            lit = TAILLAMPS_ON and not NOSE_AT[0] and kind == "tail"
            front_lit = kind == "tail" and face.get("tailLit")
            # `ledPattern` rings: two rings of LEDs round a dark middle on a dark board, no chrome, the board not lit.
            rings = kind == "tail" and face.get("ledPattern") == "rings"
            fine = face.get("ledPattern") == "fine" and not face["lampUnits"][k][i].get("box")
            (led_rings if rings else functools.partial(leds, pitch=0.19, size=0.058, edge=0.97) if fine else leds)(f"leds{n}", c, r, board - CLEAR, p.tail_lit if lit else p.lit_red if front_lit else p.tail if red else p.led_red if kind == "tail" and face.get("tailLens") == "led" else p.led_dot)
            disc(f"led board{n}", c, r * 0.93, board, board + 0.004, p.tail_glow if lit and not rings else p.led_board)
            if red:
                disc(f"tail lens{n}", c, r, x, x + 0.003, p.red_lens, p.unseen)
            # A cluster stood well back has a long body, which is seen from beside and is dark on the real ones.
            body, material, x = "led ring", p.led_board if rings or face["lampUnits"][k][i].get("deep") else p.chrome, board + 0.004
        else:
            # A round LED cluster or a small white marker, unlit, or a tail lamp's lens.
            front = p.led_red if kind == "tail" and face.get("tailLens") == "led" else p.led if style == "flush" or kind == "marker" else p.diffuser if face.get("tailLens") == "clear" else p.tail
            if kind == "tail" and TAILLAMPS_ON and not NOSE_AT[0]:
                front = p.tail_lit
            disc(f"{'led cluster' if front is p.led else 'tail lamp'}{n}", c, r, x, x + LENS, front)
            if front is p.diffuser and face.get("headLens") == "barred":
                leds(f"leds{n}", c, r, x - CLEAR, p.led_dot)
            body, material, x = "lamp body", lamp_materials(face, p)[0], x + LENS
        disc(f"{body}{n}", c, r, x + CLEAR, back - CLEAR, material)
        lie_along(face, k, i, c, r, set(bpy.data.objects) - stood)
    # One glossy clear cover over the whole unit, where its head lamp is a bare polished bowl behind it.
    glass = p.bowl_cover if face.get("headLens") == "bowl" else p.lamp_glass if style == "glazed" else p.cover
    if face.get("headLens") != "domed":
        cover(f"lamp cover{k}", moved(housing, -GLASS_EDGE), into_lamp(face, k), GLASS_IN, GLASS_IN + GLASS_THICK, glass, p.unseen)
    lip = face.get("lampLip", style == "glazed")
    if lip:
        # A thin raised lip round it, in its own colour if given, else the body's, or black where its rim is (it's in a black mask).
        wide = face.get("lampLipWidth") or LIP_WIDTH
        turns, rise = [math.radians(15 * a) for a in range(7)], LIP_RISE * (2 if isinstance(lip, str) and lip != "body" else 1)
        profile = [(CLEAR, -CLEAR), *((CLEAR + rise * (1 - math.cos(a)), -rise * math.sin(a)) for a in turns[1:]),
                   *((wide - rise * (1 - math.cos(a)), -rise * math.sin(a)) for a in turns[:0:-1]), (wide, -CLEAR)]
        line = followed(housing, on_face)
        ring(f"lamp surround{k}", [[square_to_face(q, t) for q in spread(line, d)] for d, t in profile], p.body if lip == "body" else p.named(f"paint:{lip}") if isinstance(lip, str) else p.black if face.get("lampRim") == "black" else p.body)


def reflector_box(n, face, k, c, r, rim, edge, p):
    """A small lamp's reflector box: the end of its housing beyond a straight upright edge `edge` metres from
    the lamp towards the cluster's middle, a panel behind a domed lens in a bright ring."""
    housing, place = lamp_housing(face, k), into_lamp(face, k)
    side = math.copysign(1, c[0] - sum(z for z, _ in housing) / len(housing))
    line = offset(housing, -DISH_BORDER) if len(housing) > 2 else housing
    cut = c[0] - side * edge
    shape = []
    for a, b in zip(line, line[1:] + line[:1]):
        da, db = side * (a[0] - cut), side * (b[0] - cut)
        if da >= 0:
            shape.append(tuple(a))
        if da * db < 0:
            t = da / (da - db)
            shape.append((cut, a[1] + (b[1] - a[1]) * t))

    # A flat dark panel just behind the lamp, with its straight edge towards the others.
    deep = rim - place(c, 0.0).x + LENS + 0.001
    made(f"lamp dish{n}", [place(q, deep) for q in shape], [tuple(range(len(shape)))], [p.lamp_dish])
    sheet(f"lamp dish wall{n}", [[place(q, t) for q in shape] for t in (deep, deep + 0.012)], p.black)
    # One full round lens: a fine bright rim, and a silver dome filling it with a ring moulded round its middle.
    lathe(f"small ring{n}", c, [(r * 0.9, rim - 0.003), (r, rim - 0.001), (r, rim + LENS), (r * 0.9, rim + LENS), (r * 0.9, rim - 0.003)], [p.chrome])
    def dome(t):
        return (r * 0.9 * t, rim - 0.003 - DOME * r * (1 - t * t))
    lathe(f"small lens{n}", c, [*(dome(j / 10) for j in range(11)), (r * 0.9, rim + LENS), (0.0, rim + LENS)], [p.small_lens])
    lathe(f"small lens ring{n}", c, [(q, x - 0.0004) for q, x in (dome(t) for t in (0.46, 0.5, 0.54))], [p.lamp_silver])


def square_lamp(n, c, r, rim, colour, p):
    """A square lamp `2r` a side, unlit: a clear moulded lens with sloped sides, over a soft-coloured back ribbed upright."""
    def square(half, x):
        k = half * 0.1
        corners = ((-half + k, -half), (half - k, -half), (half, -half + k), (half, half - k), (half - k, half), (-half + k, half), (-half, half - k), (-half, -half + k))
        return [Vector((x, c[0] + z, c[1] + y)) for z, y in corners]
    back, front = rim + LENS - 0.001, rim - 0.012
    inside = p.named(f"backlit:{colour}")
    lit = [made(f"square lamp back{n}", square(r, back), [tuple(range(8))], [inside])]
    for i in range(15):
        z = c[0] + r * 0.9 * (i / 7 - 1)
        lit.append(bar(f"square lamp rib{n}.{i}", [Vector((back - 0.001, z, c[1] - r * 0.9)), Vector((back - 0.001, z, c[1] + r * 0.9))], 0.0016, p.named("backlit:#FF8C5E"), sides=8))
    # Its glow is for the eye: mirrored, it showed as a sliver of orange in the small lamp's ring.
    for obj in lit:
        obj.visible_glossy = obj.visible_diffuse = False
    loops = [square(r, back), square(r, rim - 0.004), square(r * 0.74, front)]
    sheet(f"square lamp side{n}", loops[:2], p.square_lens)
    # Each slope its own shade, as the moulding's catch the light on the real one.
    for k, material in enumerate((p.square_slope, p.square_lens, p.square_slope, p.square_lens)):
        a, b = loops[1][2 * k], loops[1][2 * k + 1]
        c_, d = loops[2][2 * k + 1], loops[2][2 * k]
        made(f"square lamp slope{n}.{k}", [a, b, c_, d], [(0, 1, 2, 3)], [material])
        e, f = loops[1][(2 * k + 2) % 8], loops[2][(2 * k + 2) % 8]
        made(f"square lamp corner{n}.{k}", [b, e, f, c_], [(0, 1, 2, 3)], [p.square_lens])
    made(f"square lamp face{n}", [*loops[-1], *square(r * 0.5, front - 0.002)], [*[(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)], tuple(range(8, 16))], [p.square_lens])


def sheet(name, loops, material):
    """Closed lines of as many points each, joined one to the next and left open at both ends."""
    n = len(loops[0])
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(loops) - 1) for i in range(n)]
    return made(name, [v for loop in loops for v in loop], faces, [material])


def head_lamp(n, c, r, rim, p, lens=None, lit=False):
    """A head lamp: a shallow chrome bowl with the bulb at its middle, lit if HEADLAMPS_ON or `lit`, and then only the leading cab's.
    `lens` "frosted": behind a lens of its own across its rim that reads pale and even when off, as the 345's frosted
    lenses do; "clear": behind clear glass, its bowl faceted so it catches the light from all round (materials.faceted);
    "dark": the same with a dark bowl and no bulb to be seen when off;
    "barred": see barred_lamp, but a small lamp is a little lens in a clear one."""
    if lens == "barred":
        if r >= BARRED_FROM:
            barred_lamp(n, c, r, rim, p, lit)
            return
        lens = "clear"
        # The small lens seen in the middle of it.
        disc(f"head eye{n}", c, r * 0.6, rim, rim + 0.004, p.lamp_bar)
    deep = r * (DISH_DEPTH * 2 if lens == "bowl" else DISH_DEPTH)
    if lens == "ringed":
        # A ribbed ring round a dark middle, and the small faceted lens at its centre.
        inner = r * 0.76
        lathe(f"ring{n}", c, [(inner, rim + 0.002), (r, rim + 0.002), (r, rim + 0.008), (inner, rim + 0.008), (inner, rim + 0.002)], [p.ribbed])
        disc(f"reflector{n}", c, r, rim + deep, rim + deep + DISH_THICK, p.black)
        lathe(f"head lens{n}", c, [(r * 0.45 * t, rim + 0.004 + deep * 0.7 * t * t) for t in (j / 6 for j in range(7))] + [(0.0, rim + deep)], [p.reflector_grey])
    bowl = [(r * t, rim + deep * (1 - t * t)) for t in (j / 8 for j in range(9))]
    if lens == "bowl":
        # The fine upright lines of its glass.
        for i in range(1, 16):
            z = r * (i / 8 - 1)
            half = math.sqrt(r * r - z * z) * 0.95
            bar(f"head line{n}.{i}", [Vector((rim - 0.001, c[0] + z, c[1] - half)), Vector((rim - 0.001, c[0] + z, c[1] + half))], 0.0003, p.named("satin:#D9DEE4"), sides=6)
    if lens != "ringed":
        lathe(f"reflector{n}", c, [*bowl, (r, rim + deep + DISH_THICK), (0.0, rim + deep + DISH_THICK)], [p.faceted if lens == "clear" else p.lens if lens == "silver" else p.lamp_bowl if lens == "bowl" else p.faceted_dark if lens == "dark" else p.chrome])
    if lens == "silver":
        # A polished bowl in a bright ring.
        lathe(f"head bezel{n}", c, [(r * 0.8, rim - 0.006), (r, rim - 0.006), (r, rim - CLEAR), (r * 0.8, rim - CLEAR), (r * 0.8, rim - 0.006)], [p.chrome])
    if lens == "domed":
        # A lens bulging ahead of the bowl, in a thin rubber seal.
        cap = [(r * t, rim - CLEAR - DOME * r * (1 - t * t)) for t in (j / 8 for j in range(9))]
        lathe(f"head lens{n}", c, [*cap, *((q, x + 0.0015) for q, x in reversed(cap))], [p.lamp_glass])
        lathe(f"head seal{n}", c, [(r, rim - 0.006), (r + 0.0035, rim - 0.005), (r + 0.0035, rim), (r, rim), (r, rim - 0.006)], [p.black])
    if lens == "bowl":
        # A polished bowl in a fine bright ring, clear under the unit's cover, with the small blue cap over its bulb.
        lathe(f"head rim{n}", c, [(r * 0.94, rim - 0.004), (r, rim - 0.004), (r + 0.003, rim), (r + 0.003, rim + 0.004), (r * 0.94, rim + 0.004), (r * 0.94, rim - 0.004)], [p.chrome])
        half = r * 0.085
        block(f"bulb cap{n}", rim + deep * 0.45, rim + deep * 0.45 + 0.002, c[0] - half, c[0] + half, c[1] - half, c[1] + half, p.named("satin:#27345C"), ease=0.0004)
        lathe(f"bulb stem{n}", c, [(0.0, rim + deep * 0.45 + 0.002), (half * 0.8, rim + deep * 0.45 + 0.002), (half * 0.8, rim + deep)], [p.chrome])
        if NOSE_AT[0] or not (HEADLAMPS_ON or lit):
            return
    if lens in ("clear", "dark"):
        # The glass sits just ahead of the bowl's rim.
        disc(f"head lens{n}", c, r, rim - LENS - CLEAR, rim - CLEAR, p.lamp_glass)
    if lens == "frosted" and (NOSE_AT[0] or not (HEADLAMPS_ON or lit)):
        # Off, nothing inside shows through it: the lens sits just ahead of the bowl's rim.
        disc(f"head lens{n}", c, r * LENS_OF_BOWL, rim - LENS - CLEAR, rim - CLEAR, p.lens_off)
        return
    seat = rim + deep * (1 - BEAM * BEAM) - CLEAR
    if lens == "ringed" and (NOSE_AT[0] or not (HEADLAMPS_ON or lit)):
        return
    if NOSE_AT[0] or not (HEADLAMPS_ON or lit):
        # Off, as most photos have them: the bulb is only a pale thing at the middle of the chrome.
        if lens != "dark":
            disc(f"bulb{n}", c, r * BEAM, max(rim, seat - 0.003), seat, p.lens if lens == "silver" else p.led)
        return
    dim = SCENE["features"]["face"]["lampDim"] and not lit
    # One seen lit by day is white right out to the rim, not a point in a bowl.
    wide = 0.85 if lit else BEAM
    seat = rim + deep * (1 - wide * wide) - CLEAR
    disc(f"beam{n}", c, r * wide, max(rim, seat - 0.003), seat, p.lit_low if dim else p.lit_in(SCENE["features"]["face"].get("lampColour")))
    if dim:
        return
    glass, inside = on_front_normal(c, 0.0), on_front_normal(c, 0.05)
    # The glow is drawn in lamp radii (studio.glows), so a dimmer lamp is given a smaller one.
    HEADS.append((Vector((rim, *c)), glass, (glass - inside).normalized(), r * SCENE["features"]["face"]["lampGlow"]))


# The bars of a barred head lamp and the plate over them, from and to (of its radius above its middle), and the rows of holes in the plate.
BARS = ((-0.82, -0.57), (-0.53, -0.25), (-0.21, 0.08), (0.12, 0.40))
EMITTER_ROWS = (0.53, 0.68)
EMITTER_PLATE = (0.44, 0.84)
BARRED_FROM = 0.06


def barred_lamp(n, c, r, rim, p, lit=False):
    """A head lamp that's a round module behind clear glass: a dark polished reflector, clear prismatic bars across
    it and over them a pale plate with rows of small dark holes. Lit as head_lamp's are, by its bars."""
    on = (HEADLAMPS_ON or lit) and not NOSE_AT[0]
    dim = SCENE["features"]["face"]["lampDim"] and not lit
    disc(f"reflector{n}", c, r * 0.95, rim + 0.004, rim + 0.012, p.lamp_dish_clear)
    lathe(f"head ring{n}", c, [(r * 0.93, rim - 0.004), (r, rim - 0.004), (r, rim + 0.004), (r * 0.93, rim + 0.004), (r * 0.93, rim - 0.004)], [p.chrome])

    def band(name, lo, hi, x0, x1, material):
        ends = lambda h: math.sqrt((0.9 * r) ** 2 - (h * r) ** 2)
        up = [lo + (hi - lo) * i / 6 for i in range(7)]
        outline = [(c[0] + ends(h), c[1] + h * r) for h in up] + [(c[0] - ends(h), c[1] + h * r) for h in reversed(up)]
        prism(name, outline, x0, x1, material, 0.002)

    for k, (lo, hi) in enumerate(BARS):
        bar_of = (p.lit_low if dim else p.lit_in(SCENE["features"]["face"].get("lampColour"))) if on else p.lamp_prism
        band(f"lamp bar{n}{k}", lo, hi, rim - 0.003, rim + 0.005, bar_of)
    cap = [(r * 0.93 * t, rim - 0.005 - DOME * r * (1 - t * t)) for t in (j / 8 for j in range(9))]
    lathe(f"head lens{n}", c, [*cap, *((q, x + 0.0015) for q, x in reversed(cap))], [p.lamp_glass])
    band(f"lamp plate{n}", *EMITTER_PLATE, rim - 0.001, rim + 0.005, p.lamp_silver)
    for j, h in enumerate(EMITTER_ROWS):
        pitch = 0.19 * r
        count = int((math.sqrt(0.82 - h * h) * r) // pitch)
        for i in range(-count, count + 1):
            a = (i + 0.5 * (j % 2)) * pitch
            if math.hypot(a, h * r) < 0.84 * r:
                disc(f"lamp chip{n}{j}{i}", (c[0] + a, c[1] + h * r), 0.065 * r, rim - 0.002, rim + 0.001, p.lamp_dot)
    if on and not dim:
        glass, inside = on_front_normal(c, 0.0), on_front_normal(c, 0.05)
        HEADS.append((Vector((rim, *c)), glass, (glass - inside).normalized(), r * SCENE["features"]["face"]["lampGlow"]))


def lathe(name, c, profile, materials, which=None, segments=48):
    """A solid turned about a line along the train, [z, y] on the front: its profile is each point's radius and how far back it is, from its face's middle round to its back's."""
    verts, rows = [], []
    for r, x in profile:
        rows.append(range(len(verts), len(verts) + (segments if r > 1e-6 else 1)))
        verts += [Vector((x, *q)) for q in (circle(c, r, segments) if r > 1e-6 else [c])]
    faces, mats = [], []
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(segments):
            k = (i + 1) % segments
            faces.append((a[0], b[k], b[i]) if len(a) == 1 else (a[i], a[k], b[0]) if len(b) == 1 else (a[i], a[k], b[k], b[i]))
            mats.append(which[j] if which else 0)
    return made(name, verts, faces, materials, mats)


def disc(name, c, r, x0, x1, material, back=None):
    """A round plate square to the train, from x0 to x1; its face of one material, and the rest of another where that's given."""
    return lathe(name, c, [(0.0, x0), (r, x0), (r, x1), (0.0, x1)], [material, back or material], [0, 1, 1])


def leds(name, centre, r, x0, material, pitch=LED_PITCH, size=LED_SIZE, edge=LED_EDGE):
    """The emitters of a round LED cluster, a honeycomb of small domes on its board, as one mesh."""
    spacing, size, n = pitch * r, size * r, 10
    verts, faces = [], []
    rows = int(edge / pitch / 0.866) + 1
    for j in range(-rows, rows + 1):
        b = j * spacing * 0.866
        for i in range(-rows - 1, rows + 2):
            a = i * spacing + (spacing / 2 if j % 2 else 0.0)
            if math.hypot(a, b) > edge * r - size:
                continue
            k, mid = len(verts), (centre[0] + a, centre[1] + b)
            verts += [Vector((x0, *q)) for q in circle(mid, size, n)] + [Vector((x0 - size * 0.6, *mid))]
            faces += [(k + q, k + (q + 1) % n, k + n) for q in range(n)] + [tuple(range(k, k + n))]
    return made(name, verts, faces, [material])


def led_rings(name, centre, r, x0, material):
    """The emitters of an LED tail lamp set in two rings round a dark middle (717023's), small domes, as one mesh."""
    size, n = LED_SIZE * r * 0.85, 10
    verts, faces = [], []
    for ring_r, count, turn in ((0.8, 26, 0.0), (0.56, 18, 0.5)):
        for i in range(count):
            a = math.tau * (i + turn) / count
            k, mid = len(verts), (centre[0] + ring_r * r * math.cos(a), centre[1] + ring_r * r * math.sin(a))
            verts += [Vector((x0, *q)) for q in circle(mid, size, n)] + [Vector((x0 - size * 0.6, *mid))]
            faces += [(k + q, k + (q + 1) % n, k + n) for q in range(n)] + [tuple(range(k, k + n))]
    return made(name, verts, faces, [material])


def prism(name, outline, x0, x1, material, bevel=0.0):
    """An outline on the front ([z, y]) carried straight along the train from x0 to x1, capped."""
    n = len(outline)
    verts = [Vector((x, z, y)) for x in (x0, x1) for z, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    obj = link(mesh_from(name, verts, faces, [material], smooth=False))
    if bevel:
        b = obj.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.limit_method = "ANGLE"
    return obj


def clip_below(outline, top):
    """The part of a closed outline ([z, y]) below the height `top`."""
    out = []
    n = len(outline)
    for i in range(n):
        a, b = outline[i], outline[(i + 1) % n]
        if a[1] <= top:
            out.append(a)
        if (a[1] <= top) != (b[1] <= top):
            t = (top - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * t, top))
    return out


# A gangway that stands out: how thick its frame is and how round its edge, the gap round its door, how thick the door is and how far in it is unless the class says, how deep its panels' joints are, and how deep the bellows' folds.
FRAME_THICK, FRAME_EDGE, DOOR_GAP, DOOR_THICK, DOOR_IN, DOOR_JOINT, FOLD = 0.12, 0.02, 0.008, 0.04, 0.015, 0.008, 0.03
# How far apart ribs round a gangway are, and how thick.
RIB_PITCH, RIB_THICK = 0.045, 0.027


def gangway_box(door, frame, p):
    """A gangway standing out ahead of the face: bellows from the face forward to a dark frame, and the door set in that."""
    # Their points are near enough that each side's answer to the other's.
    outline, door = spaced(frame["outline"], 0.02), spaced(door, 0.02)
    z0, z1, y0, y1 = bounds(door)
    rake, foot = frame.get("rake") or 0.0, min(y for _, y in outline)
    # Upright, or leaning back with a raked face.
    flat = lambda line, x: [Vector((x + rake * (y - foot), z, y)) for z, y in line]
    front = min(face_x(*q) for q in outline if not rake or q[1] < foot + 0.05) - frame["depth"]
    room = min(face_x(z, y) - rake * (y - foot) for z in (z0, 0.0, z1) for y in np.linspace(y0, y1, 9)) - front
    inset = min(frame.get("door") or DOOR_IN, room - DOOR_THICK - 0.04)
    leaf, floor = front + inset, front + inset + DOOR_THICK
    thick = min(FRAME_THICK, frame["depth"] - 0.03)

    # The frame, its front edge rounded, and behind it what the door shuts against.
    eased = min(FRAME_EDGE, 0.7 * tightest(outline))
    edge = [(eased * (1 - math.cos(a)), eased * (1 - math.sin(a))) for a in (math.radians(15 * k) for k in range(7))]
    material = p.rubbery(frame["color"]) if frame.get("color") else p.studded
    block = loft("frame", [flat(outline, front + thick), *(flat(moved(outline, -d), front + x) for d, x in edge)], material)
    if floor + 0.02 > front + thick:
        block = weld("frame", [block, loft("tunnel", [flat(moved(door, 0.02), x) for x in (front + thick - 0.01, floor + 0.02)], material)])
    doorway = loft("doorway", [flat(moved(door, DOOR_GAP), x) for x in (front - 0.05, floor)], p.rubber)
    block = fit(block, doorway)
    block.name = "gangway frame"
    fitted.divided(in_lengths(block.data), 0.0).set_sharp_from_angle(angle=CORNER)

    # The door, with the joints between its panels cut in it.
    joints = [z0 + (z1 - z0) * f for f in frame["seams"]]
    joints = [loft("joint", [flat([(z - 0.004, y0 + 0.04), (z + 0.004, y0 + 0.04), (z + 0.004, y1 - 0.04), (z - 0.004, y1 - 0.04)], x) for x in (leaf - 0.02, leaf + DOOR_JOINT)], p.seam) for z in joints]
    panel = fit(loft("gangway door", [flat(door, leaf), flat(door, floor - CLEAR)], p.gangway_door), *joints)
    fitted.divided(in_lengths(panel.data), 0.0).set_sharp_from_angle(angle=CORNER)
    if frame.get("lower"):
        painted_below(panel.data, frame["lower"]["to"], p.gangway_door, p.named(f"paint:{frame['lower']['color']}"))
    for obj in (doorway, *joints):
        bpy.data.objects.remove(obj, do_unlink=True)
    for y in (y0 + 0.35, y1 - 0.35):
        z = max(width_at(door, y + dy)[0] for dy in (-0.06, 0.06)) + 0.005
        hinge = loft("hinge", [flat([(z, y - 0.06), (z + 0.055, y - 0.06), (z + 0.055, y + 0.06), (z, y + 0.06)], x) for x in (leaf - 0.03, leaf - CLEAR)], p.metal)
        hinge["one side"] = True
    # Two latches halfway up, each side of the middle, a lever hanging from each (385018, 450082).
    mid, half = (y0 + y1) / 2, (z0 + z1) / 2
    for zc in (half - 0.17 * (z1 - z0), half + 0.17 * (z1 - z0)):
        square = lambda a, b, c, d: [(a, c), (b, c), (b, d), (a, d)]
        block = loft("latch", [flat(square(zc - 0.03, zc + 0.03, mid - 0.04, mid + 0.04), x) for x in (leaf - 0.02, leaf - CLEAR)], p.black)
        lever = loft("latch", [flat(square(zc - 0.011, zc + 0.011, mid - 0.1, mid + 0.01), x) for x in (leaf - 0.031, leaf - 0.0185)], p.metal)
        latch = weld("gangway latch", [block, lever])
        latch["one side"] = True

    # Rubber from the frame back to the face, where that is all the way round: it's in folds, or where an upright one's before a raked face it's a tube with ribs round it, as far down as the face lets them come.
    back = max(face_x(*q) for q in outline if q[1] < H["roof"] - 0.3)
    start, material = front + thick + CLEAR, p.rubbery(frame["bellows"]) if frame.get("bellows") else p.bellows
    ribbed = back - rake * (H["roof"] - 0.3 - foot) - front - frame["depth"] > 0.1
    soft = spaced(loosened(frame["outline"], 0.03), 0.02, 0.00005) if ribbed else outline
    folds = 10 if ribbed else 2 * max(3, round((back - start) / 0.07))

    # Each place round it ends square, or where the face leans no more there'd be a saw's edge across it.
    ends = [min(a.x, b.x) for a, b in zip(*(_on_the_face(shrunk(soft, d + FOLD), back, rake, foot) for d in (0.015, 0.027)))]

    def between(line, k):
        return [a.lerp(Vector((x, *q)), k / folds) for a, x, q in zip(flat(line, start), ends, line)]

    loops = [between(shrunk(soft, 0.015 if k % 2 and not ribbed else 0.015 + FOLD), k) for k in range(folds + 1)]
    loops += [between(shrunk(soft, 0.027 + FOLD), k) for k in (range(folds, -1, -1) if ribbed else (folds, 0))]
    ring("gangway bellows", loops, material)
    if ribbed:
        lines = [shrunk(soft, d) for d in (0.015 + FOLD - CLEAR, 0.02, 0.015)]
        room = [min(face_x(s * z, y) - rake * (y - foot) for z, y in round_it for s in (-1, 1)) - CLEAR for round_it in zip(*lines)]
        for k in range(int((back - start) / RIB_PITCH)):
            gangway_rib(f"gangway rib{k}", lines, flat, start + RIB_PITCH * (k + 1) - RIB_THICK, room, material)


def in_lengths(me, most=0.04):
    """A mesh with corners along its long edges, no further apart than that: a straight side isn't a piece of the curve that it runs into."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for edge in [e for e in bm.edges if e.calc_length() > most and e.calc_face_angle(0.0) > CORNER]:
        bmesh.ops.subdivide_edges(bm, edges=[edge], cuts=int(edge.calc_length() / most))
    bm.to_mesh(me)
    bm.free()
    return me


def gangway_rib(name, lines, flat, x, room, material):
    """A rib round a gangway, between its inner line and its outer one, `x` along the train. It's as thick as there's room for before the face, and stops where there's none."""
    thick, least = [min(RIB_THICK, far - x) for far in room], 0.006
    places = list(zip(*([flat([q], x)[0] for q in line] for line in lines)))

    def across(place, t):
        (a, b, c), e = place, min(0.005, t / 3)
        return [v + Vector((d, 0, 0)) for v, d in ((a, 0), (b, 0), (c, e), (c, t - e), (b, t), (a, t))]

    def end(i, j):
        """Where between two places it's as thin as it gets."""
        f = (thick[i] - least) / (thick[i] - thick[j])
        return across([p.lerp(q, f) for p, q in zip(places[i], places[j])], least)

    n, fits = len(thick), [t > least for t in thick]
    if all(fits):
        ring(name, [list(line) for line in zip(*(across(*q) for q in zip(places, thick)))], material)
    for first in (i for i in range(n) if fits[i] and not fits[i - 1]):
        run = list(itertools.takewhile(lambda i: fits[i], (k % n for k in range(first, first + n))))
        # A scrap of one's left out.
        if (places[run[0]][2] - places[run[-1]][2]).length > 0.1:
            loft(name, [end(first, first - 1), *(across(places[i], thick[i]) for i in run), end(run[-1], (run[-1] + 1) % n)], material)


def _on_the_face(line, back, rake, foot):
    """Where a line of [z, y] meets the face, no further back than `back`, or than that leant back."""
    return [Vector((min(face_x(z, y), back + rake * (y - foot)) - CLEAR, z, y)) for z, y in line]


def painted_below(me, height, over, under):
    """Paints what of a mesh is below a height in another material, with a clean edge between the two."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, height), plane_no=(0, 0, 1))
    me.materials.append(under)
    own = me.materials.find(over.name)
    for face in bm.faces:
        if face.material_index == own and face.calc_center_median().z < height:
            face.material_index = len(me.materials) - 1
    bm.to_mesh(me)
    bm.free()


def gangway_door(door, surround, p, collection):
    """A gangway door in the face: its edge a gap, the rubber that stands out round it, hinges down one side and a handle."""
    groove("gangway door", door, on_face, 0.012, 0.02, p.rubber, collection)
    if surround:
        turns = [math.radians(15 * k) for k in range(7)]
        profile = [(0.2, -CLEAR), *((0.2 - 0.02 * (1 - math.cos(a)), -0.05 - 0.02 * math.sin(a)) for a in turns), *((0.012 + 0.02 * (1 - math.cos(a)), -0.05 - 0.02 * math.sin(a)) for a in reversed(turns)), (0.012, -CLEAR)]
        line = spaced(door, 0.02)
        ring("gangway surround", [[on_face(q, t) for q in moved(line, d)] for d, t in profile], p.studded)
    z0, z1, y0, y1 = bounds(door)
    parts = [plate("hinge", oblong(z0 + 0.005, z0 + 0.06, y - 0.06, y + 0.06), on_face, -0.02, -CLEAR, p.metal, ease=0.004) for y in (y0 + 0.35, y1 - 0.35)]
    z, y = z1 - 0.07, (y0 + y1) / 2 - 0.15
    foot = lambda v: on_face((v.y, v.z), -CLEAR)
    parts.append(bar("handle", bent([on_face((z, y + dy), t) for dy, t in ((-0.09, 0), (-0.09, -0.035), (0.09, -0.035), (0.09, 0))], 0.025), 0.01, p.metal, sides=20, start=foot, end=foot))
    for obj in parts:
        obj["one side"] = True


def surface_slope(y, z, e=0.01):
    """How the face's surface (x back from the tip) changes across and up, at (y, z)."""

    def diff(f0, f1, step):
        if f0 is not None and f1 is not None:
            return (f1 - f0) / step
        return None

    here = nose_x(y, z)
    dz = diff(nose_x(y, z - e), nose_x(y, z + e), 2 * e)
    if dz is None:
        dz = diff(nose_x(y, z - e), here, e) if z > 0 else diff(here, nose_x(y, z + e), e)
    dy = diff(nose_x(y - e, z), nose_x(y + e, z), 2 * e)
    if dy is None:
        dy = diff(nose_x(y - e, z), here, e) or diff(here, nose_x(y + e, z), e) or 0.0
    return dz or 0.0, dy


def on_front_normal(q, t):
    """A point [z, y] of the face `t` metres in from the surface along its normal."""
    z, y = q
    x = nose_x_clamped(y, z)
    dz, dy = surface_slope(y, z)
    inward = Vector((1.0, -dz, -dy)).normalized()
    return Vector((x, z, y)) + inward * t


def face_x(z, y, uncut=False):
    """How far back the skin of the front that's being built is."""
    hit = skin(NOSE_AT[1], uncut=uncut).ray_cast(Vector((NOSE_AT[0] - 3, z, y)), Vector((1, 0, 0)))[0]
    return nose_x_clamped(y, z) if hit is None else hit.x


def on_face(q, t):
    """Places [z, y] on the front as it's built, `t` metres back from it along the train."""
    return Vector((face_x(*q) + t, *q))


def square_to_face(q, t):
    """Places [z, y] on the front as it's built, `t` metres in from it and square to it."""
    dz, dy = surface_slope(q[1], q[0])
    return on_face(q, 0.0) + Vector((1.0, -dz, -dy)).normalized() * t


def lens_lamp(name, l, p, collection):
    """A small unlit lamp behind a round window in the front's glass (Face.lenses): the face unbroken over it, and its emitters set `deep` behind, square to the face."""
    (z, y), r, deep = l["at"], l["r"], l["deep"]
    cutter(name, circle((z, y), r), on_face, deep + 0.01, p.black, p.black, collection)
    cover(f"{name} window", circle((z, y), r - GLASS_EDGE), on_face, GLASS_IN, GLASS_IN + GLASS_THICK, p.cover, p.unseen, rings=4)
    x = face_x(z, y) + deep
    objs = []
    if l.get("plate"):
        # A shallow silver bowl behind the emitters.
        dish = l["plate"]
        bowl = [(dish * k / 8, x + 0.018 * (1 - (k / 8) ** 2)) for k in range(9)]
        objs.append(lathe(f"{name} plate", (z, y), [*bowl, (dish, x + 0.022), (0.0, x + 0.022)], [p.reflector_grey if l.get("dim") else p.satin]))
    for i, (dz, dy, q) in enumerate(l["leds"]):
        # Each a small clear lens, domed.
        dome = [(q * k / 4, x - 0.002 - 0.6 * q * (1 - (k / 4) ** 2)) for k in range(5)]
        objs.append(lathe(f"{name} led{i}", (z + dz, y + dy), [*dome, (q, x), (0.0, x)], [p.chrome]))
    at = on_face((z, y), deep)
    turn = Vector((1.0, 0.0, 0.0)).rotation_difference(square_to_face((z, y), deep + 1.0) - at).to_matrix()
    for obj in objs:
        for v in obj.data.vertices:
            v.co = at + turn @ (v.co - at)


def band(name, b, material):
    """A polished strip inlaid along a line on the front (Face.bands)."""
    line = [np.array(q) for q in spaced_open(b["line"], 0.015)]
    across = 6
    verts = []
    for i, q in enumerate(line):
        d = line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]
        side = np.array((-d[1], d[0])) / max(np.linalg.norm(d), 1e-9)
        for k in range(across + 1):
            s = 2 * k / across - 1
            verts.append(on_face(tuple(q + side * b["width"] * s / 2), -b["proud"]))
    row = across + 1
    faces = [(i * row + k, i * row + k + 1, (i + 1) * row + k + 1, (i + 1) * row + k) for i in range(len(line) - 1) for k in range(across)]
    obj = mesh_from(name, verts, faces, [material])
    # Out of the face, whichever way the line ran.
    if obj.data.polygons[len(faces) // 2].normal.x > 0:
        obj.data.flip_normals()
    return link(obj)


def spaced_open(line, pitch):
    """An open line's points, no further apart than `pitch`."""
    out = [tuple(line[0])]
    for a, b in zip(line, line[1:]):
        n = max(1, math.ceil(math.dist(a, b) / pitch))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


def cover(name, outline, place, over, under, material, back=None, rings=10):
    """A sheet over an outline on the front: rings of it shrinking to its middle,
    so that it follows the front's curve. Its face is `over` metres in, and its
    back, of another material where that's given, `under`."""
    cz = sum(q[0] for q in outline) / len(outline)
    cy = sum(q[1] for q in outline) / len(outline)
    n = len(outline)
    layer = [(cz + (q[0] - cz) * (1 - k / rings), cy + (q[1] - cy) * (1 - k / rings)) for k in range(rings) for q in outline] + [(cz, cy)]
    m, last = len(layer), (rings - 1) * n
    sheet = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(rings - 1) for i in range(n)]
    sheet += [(last + i, last + (i + 1) % n, m - 1) for i in range(n)]
    faces = sheet + [tuple(m + v for v in f) for f in sheet] + [(i, (i + 1) % n, m + (i + 1) % n, m + i) for i in range(n)]
    return made(name, [place(q, t) for t in (over, under) for q in layer], faces, [material, back or material], [0] * len(sheet) + [1] * (len(sheet) + n))


def number(spec, p):
    """White numerals on the face, standing just proud of it."""
    curve = bpy.data.curves.new("number", "FONT")
    curve.body = spec["text"]
    curve.size = spec["height"] * 1.35
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.extrude = 0.0008
    curve.space_character = spec.get("spacing", 1.0)
    if spec.get("weight") == "bold":
        # The heavy plain sans most British fronts carry (700142, 333008, 222006): Arial Bold where the system has it.
        path = next((f for f in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf") if os.path.exists(f)), None)
        if path:
            curve.font = bpy.data.fonts.load(path, check_existing=True)
    elif spec.get("weight") == "light":
        # A plain sans lighter than the default face: Arial where the system has it, as drawn.
        # Thinned as well it came out a hairline, where 450082's figures have strokes an eighth of their height.
        path = next((f for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf") if os.path.exists(f)), None)
        if path:
            curve.font = bpy.data.fonts.load(path, check_existing=True)
    # A colour after `matte:` is a vinyl that doesn't shine, so it stays dark under a bright lamp.
    colour = spec.get("color")
    curve.materials.append((p.named(colour) if colour.startswith("matte:") else p.named(f"paint:{colour}")) if colour else p.white)
    obj = bpy.data.objects.new("number", curve)
    # Stuck on as a film, it casts no shadow: standing clear of the skin as it does, a low sun would throw one.
    obj.visible_shadow = False
    z, y = spec["at"]
    own = FEATURES["face"].get("pillar")
    if own and holds(own["outline"], [(z, y)]):
        # On the pillar that stands ahead of the face.
        place = on_pillar(own["front"])
        obj.location = place((z, y), -0.002)
        dz, dy = 0.0, (place((z, y + 0.01), 0).x - place((z, y - 0.01), 0).x) / 0.02
    else:
        # On the skin as it's built, which stands ahead of the drawn nose where a bumper does (the 333's),
        # turned as the drawn nose is: slopes taken off the built skin's facets are rough.
        dz, dy = surface_slope(y, z)
        obj.location = Vector((face_x(z, y), z, y)) - Vector((1.0, -dz, -dy)).normalized() * 0.004
    # Text lies in its local XY plane facing +Z: turn it to face forward
    # (-X), reading across the train from the viewer's left. Its figures stand
    # up the face as the surface goes, with nothing across in them, as they're
    # stuck on: square to the surface they'd lean wherever the face turns aside.
    outward = -Vector((1.0, -dz, -dy)).normalized()
    up = Vector((dy, 0.0, 1.0)).normalized()
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Matrix((up.cross(outward), up, outward)).transposed().to_quaternion()
    return link(obj)


# A wiper: how thick its arm is, how wide and high the boss that it turns on, and its blade from across it (how far to each side, and how high over the glass).
ARM, BOSS, BOSS_HIGH = 0.008, 0.02, 0.018
BLADE = ((-0.001, 0.0), (0.001, 0.0), (0.0015, 0.005), (0.005, 0.007), (0.005, 0.012), (-0.005, 0.012), (-0.005, 0.007), (-0.0015, 0.005))


# A washer box on a blade: how long, wide and high (m): 390141 close up.
WASHER = (0.17, 0.03, 0.022)
# How thick a wiper's washer hose is (radius, m), and how much it rounds its bends.
HOSE, HOSE_BEND = 0.0045, 0.05
PANTOGRAPH = 0.035  # How far apart a pantograph wiper's two rods are (m): 345042 close up.


def wiper(k, pivot, tip, blade, screens, met, p, steps=24, elbow=None, pantograph=False, heavy=1.0, washer=None, hose=None, linkage=None):
    """A parked wiper: the boss that it turns on, an arm from that over whatever's
    in the way, bent at its `elbow` where it has one, and a blade on the glass,
    along the arm unless it's given. `met` says what's first met on the way to the front. With `linkage`, see
    linkage_arm in place of the arm and boss."""
    arm_r, boss_r, boss_high = ARM * heavy, BOSS * heavy, BOSS_HIGH * heavy
    section = [(a * heavy, b * heavy) for a, b in BLADE]
    pivot, tip = Vector(pivot), Vector(tip)
    lo, hi = (Vector(q) for q in blade) if blade else (pivot.lerp(tip, 0.12 / (tip - pivot).length), tip)

    def over(q, r):
        """How far out from the front the highest thing is within r of a place on it."""
        def out(a):
            top = on_front_normal(a, -0.3)
            hit = met(top, on_front_normal(a, 0.0) - top)
            return 0.3 - (hit[0] - top).length if hit else 0.0
        return max(out(a) for a in (q, *circle(q, r, 8)))

    # The blade keeps to the glass: it stops where that does.
    line = [lo.lerp(hi, i / steps) for i in range(steps + 1)]
    glass = [over(q, 0.006) for q in line]
    runs = [[i for i, _ in run] for there, run in itertools.groupby(enumerate(line), lambda q: any(holds(screen, [q[1]]) for screen in screens)) if there]
    a = b = max(([run[len(run) // 2] for run in runs]), key=lambda i: max(len(run) for run in runs if i in run), default=steps // 2)
    while a > 0 and abs(glass[a - 1] - glass[a]) < 0.008:
        a -= 1
    while b < steps and abs(glass[b + 1] - glass[b]) < 0.008:
        b += 1
    if b - a < steps // 4 and runs:
        # The glass's offsets jump at every step (a screen's edge it lies across): it lies along all the glass it's over.
        run = max(runs, key=len)
        a, b = run[0], run[-1]
    if blade:
        # A measured blade is as long as it was measured, over the glass all the way: straight from the top of
        # one thing it passes to the next, as it's stiff, not down into every dip in the glass's edge.
        a, b = 0, steps
        taut = [0]
        while taut[-1] < steps:
            i = taut[-1]
            taut.append(max(range(i + 1, steps + 1), key=lambda j: ((glass[j] - glass[i]) / (j - i), j)))
        glass = [float(g) for g in np.interp(range(steps + 1), taut, [glass[i] for i in taut])]
    line, glass = line[a : b + 1], [g + CLEAR for g in glass[a : b + 1]]
    rubber = swept(f"wiper blade{k}", [on_front_normal(q, -g) for q, g in zip(line, glass)], [on_front_normal(q, -1) - on_front_normal(q, 0) for q in line], section, p.wiper if linkage else p.rubber)
    if linkage:
        parts = linkage_arm(pivot, tip, linkage, line, glass, section[4][1], over, p)

    if not linkage:
        # The arm, to the blade's middle, or where it's given.
        end = min(range(len(line)), key=lambda i: (line[i] - (tip if blade else line[len(line) // 2])).length)
        if elbow:
            # As many points on each of its two lengths as they are long, the elbow one of them.
            bend = Vector(elbow)
            first = round(steps * (bend - pivot).length / ((bend - pivot).length + (line[end] - bend).length))
            first = min(max(first, 2), steps - 2)
            way = [pivot.lerp(bend, i / first) for i in range(first)] + [bend.lerp(line[end], i / (steps - first)) for i in range(steps - first + 1)]
        else:
            way = [pivot.lerp(line[end], i / steps) for i in range(steps + 1)]
        highest = []
        for q in way:
            near = min(range(len(line)), key=lambda i: (line[i] - q).length)
            on = glass[near] + section[4][1] if (line[near] - q).length < 0.02 else -1.0
            highest.append(max(over(q, arm_r + 0.002), on) + arm_r + 0.001)
        foot = over(pivot, boss_r) + CLEAR
        highest[0] = max(highest[0], foot + boss_high)
        # Straight from the top of one thing to the top of the next.
        taut = [0]
        while taut[-1] < steps:
            i = taut[-1]
            taut.append(max(range(i + 1, steps + 1), key=lambda j: ((highest[j] - highest[i]) / (j - i), j)))
        out = np.interp(range(steps + 1), taut, [highest[i] for i in taut])
        arm = bar("arm", [on_front_normal(q, -float(t)) for q, t in zip(way, out)], arm_r, p.metal, sides=20)
        boss = bar("boss", [on_front_normal(pivot, -foot), on_front_normal(pivot, -(float(out[0]) + arm_r + 0.003))], boss_r, p.metal, sides=32)
        parts = [arm, boss]
        if pantograph:
            # A second rod beside the first, on its own pivot, that meets it at the blade's carrier.
            bent_at = first if elbow else 0
            along = ((Vector(elbow) if elbow else line[end]) - pivot).normalized()
            aside = Vector((-along.y, along.x)) * PANTOGRAPH
            aside = aside if (pivot + aside - line[end]).length > (pivot - aside - line[end]).length else -aside
            twin = [q + aside * (1 - max(0.0, i - bent_at) / (steps - bent_at)) for i, q in enumerate(way)]
            parts.append(bar("arm", [on_front_normal(q, -float(t)) for q, t in zip(twin, out)], arm_r, p.metal, sides=20))
            parts.append(bar("boss", [on_front_normal(twin[0], -foot), on_front_normal(twin[0], -(float(out[0]) + arm_r + 0.003))], boss_r * 0.8, p.metal, sides=32))
    if washer is not None:
        # The washer's box on the blade's carrier, `washer` of the way along it: WASHER long, standing on the blade.
        i = round(washer * (len(line) - 1))
        reach = max(1, round(WASHER[0] / 2 / ((line[-1] - line[0]).length / max(1, len(line) - 1))))
        span = range(max(0, i - reach), min(len(line), i + reach + 1))
        top = max(glass[j] for j in span) + section[4][1]
        box = ((-WASHER[1] / 2, 0.0), (WASHER[1] / 2, 0.0), (WASHER[1] / 2, WASHER[2]), (-WASHER[1] / 2, WASHER[2]))
        parts.append(swept("washer", [on_front_normal(line[j], -top) for j in span], [on_front_normal(line[j], -1) - on_front_normal(line[j], 0) for j in span], box, p.black))
    if hose:
        # The washer's hose: out of the boss's top, then lying loose over the face through the places given, to where it goes in.
        way = [pivot, *(Vector(q) for q in hose)]
        dense = [a.lerp(b, i / max(1, round((b - a).length / 0.01))) for a, b in zip(way, way[1:]) for i in range(max(1, round((b - a).length / 0.01)))] + [way[-1]]
        lift = [over(q, HOSE) + HOSE + CLEAR for q in dense]
        lift[0] = float(out[0]) + arm_r
        # It sags from the boss to the face over its first few centimetres, not straight down.
        for i in range(1, min(6, len(lift))):
            lift[i] = max(lift[i], lift[0] + (lift[min(6, len(lift) - 1)] - lift[0]) * i / 6)
        parts.append(bar("hose", bent([on_front_normal(q, -h) for q, h in zip(dense, lift)], HOSE_BEND), HOSE, p.rubber, sides=12))
    return [fitted.tidied(rubber), fitted.tidied(weld(f"wiper arm{k}", parts))]


def linkage_arm(pivot, tip, linkage, blade, glass, blade_high, over, p):
    """A wiper's two rods of bent tube, `spacing` apart, from their pivots just clear of what's under them, by the
    `bends`, to a six-sided head at `tip` that takes both; a fatter sleeve at the foot of each, a cap on each pivot
    and a washer's hose in one arc. Returns the parts."""
    r, (sleeve_r, sleeve_long) = linkage["r"], linkage["sleeve"]
    corners = [pivot, *(Vector(q) for q in linkage["bends"]), tip]
    ways = [(b - a).normalized() for a, b in zip(corners, corners[1:])]
    aside = [Vector((-w.y, w.x)) for w in ways]
    # Across each corner along its mitre, so the two rods stay parallel.
    mitres = [aside[0], *((a + b) / (1 + a.dot(b)) for a, b in zip(aside, aside[1:])), aside[-1]]

    def need(q):
        near = min(range(len(blade)), key=lambda i: (blade[i] - q).length)
        on = glass[near] + blade_high if (blade[near] - q).length < 0.02 else -1.0
        return max(over(q, r + 0.002), on) + r + 0.003

    parts, top_most = [], []
    for side in (1, -1):
        way = [c + m * side * linkage["spacing"] / 2 for c, m in zip(corners, mitres)]
        foot = over(way[0], BOSS) + CLEAR
        stand = [on_front_normal(q, -need(q)) for q in way]
        stand[0] = on_front_normal(way[0], -max(need(way[0]), foot + BOSS_HIGH))
        # A tube is straight from bend to bend, so where the glass stands out under a leg its ends come out with it.
        for i, (a, b) in enumerate(zip(way, way[1:])):
            short = max(stand[i].lerp(stand[i + 1], t).x - on_front_normal(a.lerp(b, t), -need(a.lerp(b, t))).x for t in (k / 24 for k in range(1, 24)))
            if short > 0:
                for j in (i, i + 1):
                    stand[j] = stand[j] - Vector((short, 0, 0))
        path = bent(stand, linkage["radius"], step=3.0)
        parts.append(bar("arm", path, r, p.wiper, sides=16))
        along = (path[1] - path[0]).normalized()
        parts.append(bar("sleeve", [path[0], path[0] + along * sleeve_long], sleeve_r, p.wiper, sides=20))
        up = on_front_normal(way[0], -1) - on_front_normal(way[0], 0)
        parts.append(bar("boss", [on_front_normal(way[0], -foot), stand[0] + up * sleeve_r], BOSS * 0.9, p.wiper, sides=24))
        parts.append(bar("cap", [stand[0] + up * (sleeve_r - 0.002), stand[0] + up * (sleeve_r + 0.01)], 0.012, p.wiper_metal, sides=24, domed=True))
        top_most.append(-stand[-1].x + on_front_normal(tip, 0).x)
    w, h = linkage["head"]
    block_at = [tip + Vector(q) for q in ((-w / 2, 0.0), (-w / 4, -h / 2), (w / 4, -h / 2), (w / 2, 0.0), (w / 4, h / 2), (-w / 4, h / 2))]
    under, top = max(over(q, 0.004) for q in block_at) + CLEAR, max(top_most) + r + 0.004
    verts = [on_front_normal(q, -t) for t in (under, top) for q in block_at]
    faces = [tuple(range(6))[::-1], tuple(range(6, 12))] + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)]
    head = made("head", verts, faces, [p.wiper])
    # Turned outwards whichever way the face runs.
    bm = bmesh.new()
    bm.from_mesh(head.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(head.data)
    bm.free()
    for q in (block_at[1], block_at[2], block_at[4], block_at[5]):
        near = tip.lerp(q, 0.7)
        parts.append(bar("bolt", [on_front_normal(near, -top), on_front_normal(near, -(top + 0.003))], 0.004, p.wiper_metal, sides=10))
    if linkage.get("hose"):
        a, b, c = (Vector(q) for q in linkage["hose"])
        # The one circle through the three places.
        d = 2 * ((b - a).x * (c - a).y - (b - a).y * (c - a).x)
        u, v = (b - a).length_squared, (c - a).length_squared
        centre = a + Vector(((c - a).y * u - (b - a).y * v, (b - a).x * v - (c - a).x * u)) / d
        turn = lambda q: math.atan2(q.y - centre.y, q.x - centre.x)
        sweep = (turn(c) - turn(a)) % math.tau
        if (turn(b) - turn(a)) % math.tau > sweep:
            sweep -= math.tau
        arc = [centre + Vector((math.cos(turn(a) + sweep * k / 16), math.sin(turn(a) + sweep * k / 16))) * (a - centre).length for k in range(17)]
        parts.append(bar("hose", [on_front_normal(q, -need(q)) for q in arc], HOSE, p.wiper, sides=12))
    return parts + [head]


def swept(name, path, ups, section, material):
    """A section carried along a line of points: each of its points is how far to the side of the line it is, and how far up (`ups`, the way up at each)."""
    n, m = len(section), len(path)
    verts = []
    for i, (at, up) in enumerate(zip(path, ups)):
        along = (path[min(i + 1, m - 1)] - path[max(i - 1, 0)]).normalized()
        up = (up - along * up.dot(along)).normalized()
        side = along.cross(up)
        verts += [at + side * a + up * b for a, b in section]
    faces = [(r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i) for r in range(m - 1) for i in range(n)]
    faces += [tuple(range(n))[::-1], tuple(range((m - 1) * n, m * n))]
    return made(name, verts, faces, [material])


# --- Between and under the cars ---------------------------------------------------------------


# Couplers by type (model/gear.ts COUPLERS): the head's face size and
# whether an electrical head rides below it.
COUPLER_TYPES = {
    "dellner": (0.3, True),
    "scharfenberg": (0.34, True),
    "light-rail": (0.33, True),
    "gf": (0.34, False),
    "bsi": (0.32, True),
    "tightlock": (0.28, False),
    "wedgelock": (0.56, False),
    "tomlinson": (0.29, True),
}


# What joins the cars and what's under the nose is in ends.py, which is built of the shapes above.


def bellows(p):
    import ends

    ends.bellows(p)


def coupler(p):
    import ends

    ends.coupler(p)


def buffers(p):
    import ends

    ends.buffers(p)


def plough(p):
    import ends

    ends.plough(p)
