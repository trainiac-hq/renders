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
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree

import cladding
import fitted
from common import FEATURES, H, NOSE_AT, SCENE, SRC, half_width, leaf_width, leant, nose_x, nose_x_clamped, report, side_z
from shapes import CLEAR, CORNER, bar, bent, block, carried, caster, first_x, lofted, loosened, made, moved, oblong, plate, ring, shrunk, spaced, tightest, width_at, within
from solid import fit, weld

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


def cutter_grid(name, pts, place, depth, floor, walls, collection, pitch=0.03):
    """As `cutter`, its floor in small pieces, so it keeps to a front that's bowed."""
    check_outline(name, pts, place)
    line = spaced(pts, pitch)
    x0, x1, y0, y1 = bounds(line)
    grid = np.stack(np.meshgrid(np.arange(x0, x1, pitch), np.arange(y0, y1, pitch)), axis=2).reshape(-1, 2)
    got, _, three, *_ = delaunay_2d_cdt([Vector(q) for q in (*line, *grid[within(grid, moved(line, -pitch / 2))])], [], [list(range(len(line)))], 0, 1e-6, False)
    at = np.array([(*q, 0.0) for q in got])[np.array(three)]
    # Outside a straight edge there's nothing but triangles with no height.
    three = np.array(three)[within(at.mean(1)[:, :2], line) & (heights(at) > 1e-5)].tolist()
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


def cylinder(name, start, end, radius, material, vertices=32):
    """A rod from start to end, its rims eased. Built from data, as `box` is:
    an operator call updates the whole scene."""
    a, b = Vector(start), Vector(end)
    d = b - a
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=vertices, radius1=radius, radius2=radius, depth=d.length)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    obj = link(bpy.data.objects.new(name, me))
    obj.location = (a + b) / 2
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bevel = obj.modifiers.new("bevel", "BEVEL")
    bevel.width = min(radius * 0.25, 0.012, d.length / 3)
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    return obj


def sphere(name, centre, radius, material, scale=(1, 1, 1)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=radius)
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


def box(name, x0, x1, y0, y1, z0, z1, material, bevel=0.03, segments=3):
    """An axis-aligned box in Blender coordinates, its edges rounded."""
    # Built from data, not operators: each operator call updates the whole scene (0.6 s a box).
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    obj = link(bpy.data.objects.new(name, me))
    obj.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = min(bevel, (x1 - x0) / 2.1, (y1 - y0) / 2.1, (z1 - z0) / 2.1)
        mod.segments = segments
        mod.limit_method = "NONE"
        mod.harden_normals = True
    obj.data.materials.append(material)
    me.shade_smooth()
    return obj


# --- The shells --------------------------------------------------------------------------


def load_shell(car, material):
    base = os.path.join(SRC, car["mesh"])
    v = np.fromfile(base + ".v.bin", dtype=np.float32).reshape(-1, 3)
    q = np.fromfile(base + ".q.bin", dtype=np.uint32).reshape(-1, 4)
    t = np.fromfile(base + ".t.bin", dtype=np.uint32).reshape(-1, 3)
    verts = np.stack([v[:, 0], v[:, 2], v[:, 1]], axis=1)
    obj = mesh_from(car["mesh"], verts, [*map(tuple, halved(verts, q).tolist()), *map(tuple, t.tolist())], [material])
    obj.data.set_sharp_from_angle(angle=math.radians(50))
    return link(obj)


def halved(verts, quads):
    """Each of some four-cornered faces as two triangles, the way that bends it less: left to themselves, some of what reads the mesh would cut it one way and some the other."""
    ways = np.array([[[0, 1, 2], [0, 2, 3]], [[0, 1, 3], [1, 2, 3]]])
    three = verts[quads[:, ways]].astype(float)
    normal = np.cross(three[..., 1, :] - three[..., 0, :], three[..., 2, :] - three[..., 0, :])
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-12)
    second = (normal[:, 1, 0] * normal[:, 1, 1]).sum(1) > (normal[:, 0, 0] * normal[:, 0, 1]).sum(1) + 1e-7
    return quads[np.arange(len(quads))[:, None, None], ways[second.astype(int)]].reshape(-1, 3)


def antenna(x, p):
    """A small aerial dome on the nose's top, x back from the tip."""
    top = caster(lambda o: first_x(o) < x)
    dome("antenna", (x, 0.0), (0.09, 0.09), lambda q, t: top(Vector((*q, H["roof"] + 1)), Vector((0, 0, -1)))[0] - Vector((0, 0, t)), 0.025, 0.01, p.black)


def dome(name, c, half, place, out, sunk, material, around=48, rings=12):
    """The top of an egg that's sunk in a surface so far: `half` as wide each way, and `out` from the surface at its middle."""
    rim = math.acos(sunk / (out + sunk))
    ring_at = lambda a, t: [place((c[0] + half[0] * math.sin(a) * math.cos(b), c[1] + half[1] * math.sin(a) * math.sin(b)), -t) for b in (math.tau * i / around for i in range(around))]
    turns = [rim * k / rings for k in range(1, rings + 1)]
    loops = [ring_at(a, max(CLEAR, (out + sunk) * math.cos(a) - sunk)) for a in turns] + [ring_at(a, CLEAR) for a in turns[-2::-1]]
    verts = [place(c, -out), *(v for loop in loops for v in loop), place(c, -CLEAR)]
    last = len(verts) - 1
    faces = [(0, 1 + i, 1 + (i + 1) % around) for i in range(around)] + [(last, last - around + (i + 1) % around, last - around + i) for i in range(around)]
    faces += [(k + i, k + (i + 1) % around, k + around + (i + 1) % around, k + around + i) for k in range(1, last - around, around) for i in range(around)]
    return made(name, verts, faces, [material])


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
            # It's on a post near each end.
            posts = [bar("post", [at(y, -deep), at(y, stand)], 0.6 * thick, material, start=foot) for y in (ends[0] + 0.05, ends[1] - 0.05)]
            weld(name, [bar("rail", up(lo, hi), (half, thick), material, across=(1, 0, 0), domed=True), *posts])


def out_at(x, y, side, cut=False):
    """How far out from the centre line the skin of the car at x is, on one side: before anything was cut out of it, or after."""
    hit = skin(car_of(x), cut).ray_cast(Vector((x, side * 4, y)), Vector((0, -side, 0)))[0]
    return side_z(x, y) if hit is None else abs(hit.y)


def on_skin(side, cut=False):
    """Places [x, y] on a side as it's built, `t` metres in from it."""
    return lambda p, t: Vector((p[0], side * (out_at(p[0], p[1], side, cut) - t), p[1]))


def side_plate(name, xs, ys, side, out, material, inset=0.0, on=0.0, ease=0.0, cut=False):
    """A plate on the train's side, following it up and, on a nose's flank, along: `out` thick, with its back on the side or `on` so far from it, on another. Says how far from the side it reaches."""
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
    plate(name, grid, place, -on - out, -on - CLEAR, material, ease)
    return on + out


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
    glazing(p, cuts)
    doors(p, cuts)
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

    face = FEATURES["face"]
    if face:
        face = {**face, **{what: alike(face[what]) for what in ("screens", "lamps", "grilles") if face.get(what)}}
    if face and face.get("hollow"):
        hollow_cutter(face["hollow"], p, cuts[0])
    # The same front again, on a tram coupled behind the first: its lamps off, and no number.
    fronts = [(0, 0.0, face), *((cab["car"], cab["x"], {**face, "number": None}) for cab in SCENE.get("cabs", []))] if face else []
    for car, x, view in fronts:
        NOSE_AT[:] = x, car
        front_details(view, p, cuts[car])

    for k, c in enumerate(FEATURES.get("cutaways", [])):
        cutaway(k, c, p, cuts[c["car"]])

    for shell, collection in zip(shells, cuts):
        if collection.objects:
            cut_out(shell, collection, p.body)

    # What's fixed to the cars, now that they're the shape they'll be.
    side_fittings(p)
    for car, x, view in fronts:
        NOSE_AT[:] = x, car
        front_fittings(view, p)
    NOSE_AT[:] = 0.0, 0
    return shells


def alike(outlines):
    """Outlines on the front, each on its far side the very same as its like on the near side."""
    middle = lambda line: [sum(q[i] for q in line) / len(line) for i in (0, 1)]
    out = []
    for line in outlines:
        z, y = middle(line)
        like = min(outlines, key=lambda other: math.dist(middle(other), (-z, y)))
        out.append([(-a, b) for a, b in reversed(like)] if like is not line and z > 0 and math.dist(middle(like), (-z, y)) < 0.02 else line)
    return out


def lone(obj, line, outlines):
    """Says so if a part of the front that's on one side has none like it on the other; `line` is its outline, of these."""
    z0, z1, *ys = bounds(line)
    if not any(math.dist(bounds(other), (-z1, -z0, *ys)) < 0.005 for other in outlines):
        obj["one side"] = True


def glazing(p, cuts):
    """The windows in the sides. A hung door's panes are set in its leaves instead."""
    frame = p.named(f"paint:{FEATURES['frame']['color']}") if FEATURES["frame"] else p.rubber
    hung = [d for d in FEATURES["doors"] if d.get("hung")]
    let_in = [d for d in FEATURES["doors"] if d.get("set")]
    edges = []
    for k, pane in enumerate(FEATURES["panes"]):
        edges.append(0.0)
        centre, y = sum(q[0] for q in pane) / len(pane), sum(q[1] for q in pane) / len(pane)
        if any(abs(centre - d["x"]) < d["w"] / 2 for d in hung):
            continue
        car = car_of(centre)
        depth = PANE_DEPTH + next((d["set"] for d in let_in if abs(centre - d["x"]) < d["w"] / 2), 0.0)
        # A window in a door that stands in from the side stands in with it.
        inset = max((d["recess"] for d in FEATURES["doors"] if abs(centre - d["x"]) < d["w"] / 2 and d["lo"] < y < d["hi"]), default=0.0)
        framed = FEATURES["frame"] and FEATURES["framed"][k]
        for side in (-1, 1):
            place = on_side(side, inset)
            cut = cutter_rows if FEATURES["drawn"] else cutter
            # One on a nose's flank is let into that.
            if not inset and max(abs(on_skin(side)(q, 0.0).y - place(q, 0.0).y) for q in pane[:: max(1, len(pane) // 40)]) > 0.01:
                place, cut = on_skin(side), cutter_grid
            cut(f"pane{k}", pane, place, depth, p.pane, p.rubber if GASKET else p.black, cuts[car])
            lies = place if inset else on_skin(side)
            if framed:
                edges[k] = FEATURES["frame"]["width"] / 2
                gasket(f"frame{k}", pane, lies, frame, edges[k], min(edges[k], FRAME_OUT))
            elif GASKET:
                edges[k] = 0.011
                gasket(f"gasket{k}", pane, lies, p.rubber, edges[k])
    window_bars(edges, frame)


# How far a window's metal frame stands off the side, and the bars across it: how thick they are, and how far off it they stand at the most.
FRAME_OUT = 0.008
BAR_DEPTH, BAR_OUT = 0.024, 0.004


def window_bars(edges, material):
    """The bars across windows that open, from one side of the opening to the other; `edges` is how far into each pane's opening what's round it reaches."""
    over = max(-BAR_OUT, PANE_DEPTH - BAR_DEPTH)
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
            plate(f"window bar{k}", oblong(x0, x1, y0, y1), on_side(side), over, PANE_DEPTH - CLEAR, material, ease=0.004)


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
                groove(f"door{k}", outline, place, 0.012, 0.014, p.rubber, cuts[car])
            if door["leaves"] == 2:
                split = rounded_rect(door["x"] - 0.005, door["lo"] + 0.01, door["x"] + 0.005, door["hi"] - 0.01, 0.005)
                cutter_rows(f"split{k}", split, on_side(side, door["recess"]), 0.014, p.rubber, p.rubber, cuts[car], PITCH)


# How far from a car's end its side is flat.
END_CORNER = 0.065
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
        lying.append((xs, ys, max(side_plate(f"{f['kind']}{k}", xs, ys, side, THICK[f["kind"]], p.named(f"paint:{f['color']}"), on=on, **lies) for side in (-1, 1))))


# Each car's shell as it was before anything was cut out of it, for laying things on.
WHOLE = {}


@functools.cache
def skin(car, cut=False):
    """A car's skin, for finding where it is: as it was before anything was cut out of it, or after."""
    name = SCENE["cars"][car]["mesh"]
    me = bpy.data.objects[name].data if cut else WHOLE[name]
    return BVHTree.FromPolygons([v.co[:] for v in me.vertices], [f.vertices[:] for f in me.polygons])


def cut_out(shell, cutters, paint):
    """Cuts the openings out of a shell, what's left of it shaded as it was whole."""
    whole = Faces(shell.data)
    cut = shell.modifiers.new("cut", "BOOLEAN")
    cut.operation = "DIFFERENCE"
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
    me.normals_split_custom_set([tuple(n) for n in shading_from(whole, Faces(me), skin)])
    check_shading(shell.name, me, skin, paint)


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
        _, first, number = np.unique(np.round(points.astype(float), 5), axis=0, return_index=True, return_inverse=True)
    three = number.ravel()[three]
    good = (three[:, 0] != three[:, 1]) & (three[:, 1] != three[:, 2]) & (three[:, 2] != three[:, 0])
    three, of, kind = three[good], of[good], column(me.polygons, "material_index")
    for turn in (False, True):
        if turn:
            three, of = without_specks(points[first].astype(float), three, of, kind[of])
            without_slivers(points[first].astype(float), three, of)
        _, same, many = np.unique(np.sort(three, axis=1), axis=0, return_inverse=True, return_counts=True)
        alone = many[same.ravel()] != 2
        three, of = three[alone], of[alone]
    used, three = np.unique(three, return_inverse=True)
    out = bpy.data.meshes.new(me.name)
    out.from_pydata(points[first[used]].tolist(), [], three.reshape(-1, 3).tolist())
    for m in me.materials:
        out.materials.append(m)
    out.polygons.foreach_set("material_index", kind[of])
    out.shade_smooth()
    bpy.data.meshes.remove(me)
    return out


def heights(three):
    """How high each of some triangles is, stood on its longest side."""
    return np.linalg.norm(np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0]), axis=1) / np.maximum(np.linalg.norm(np.roll(three, -1, 1) - three, axis=2).max(1), 1e-12)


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
    least, most = np.full(len(points), kind.max()), np.zeros(len(points), kind.dtype)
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
        was, will = (np.cross(points[q[:, 1]] - points[q[:, 0]], points[q[:, 2]] - points[q[:, 0]]) for q in (three[rest], new))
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
    for _ in range(10):
        corner = points[three]
        long, height = np.linalg.norm(np.roll(corner, -1, 1) - corner, axis=2), heights(corner)
        thin = np.nonzero(height < SLIVER)[0]
        ends = np.sort(np.concatenate([three[:, [0, 1]], three[:, [1, 2]], three[:, [2, 0]]]).astype(np.int64), axis=1)
        key = ends[:, 0] * len(points) + ends[:, 1]
        order = np.argsort(key)
        key, owner = key[order], np.tile(np.arange(len(three)), 3)[order]
        done, joined = set(), set()

        def along(p, q):
            """Which faces have an edge from one corner to another."""
            side = min(p, q) * len(points) + max(p, q)
            return owner[np.searchsorted(key, side) : np.searchsorted(key, side, "right")].tolist()

        def runs(f, p, q):
            """Whether a face goes round from one corner to another."""
            return any((three[f, i], three[f, (i + 1) % 3]) == (p, q) for i in range(3))

        for t in thin.tolist():
            k = int(long[t].argmax())
            a, b, c = (int(three[t, (k + i) % 3]) for i in range(3))
            there = [f for f in along(a, b) if f != t]
            if len(there) != 1 or {t, there[0]} & done or height[there[0]] < SLIVER or not runs(there[0], b, a):
                continue
            d = next(v for v in three[there[0]].tolist() if v not in (a, b))
            # Unless that'd be no better.
            if along(c, d) or frozenset((c, d)) in joined or min(heights(points[[(b, c, d), (c, a, d)]])) < 1.01 * height[t]:
                continue
            three[t], three[there[0]], of[t] = (b, c, d), (c, a, d), of[there[0]]
            done |= {t, there[0]}
            joined.add(frozenset((c, d)))
        # And the same of one that's folded back over the next.
        facing = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
        size = np.linalg.norm(facing, axis=1)
        two = np.nonzero(key[1:] == key[:-1])[0]
        back = two[(facing[owner[two]] * facing[owner[two + 1]]).sum(1) < -0.9 * size[owner[two]] * size[owner[two + 1]]]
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
            way = np.cross(points[new[:, 1]] - points[new[:, 0]], points[new[:, 2]] - points[new[:, 0]]) @ facing[big]
            off = abs((points[d] - points[a]) @ facing[big]) / size[big]
            if along(c, d) or frozenset((c, d)) in joined or way.min() <= 0 or off > SLIVER:
                continue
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
    _, number = np.unique(np.concatenate([whole.points, cut.points]) + 0.0, axis=0, return_inverse=True)
    number = number.ravel()
    before, after = number[whole.corner[whole.four]], number[len(whole.points) :][cut.corner[cut.four]]
    _, face = np.unique(np.sort(np.concatenate([before, after]), axis=1), axis=0, return_inverse=True)
    face = face.ravel()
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


def slab(name, x0, x1, lo, hi, r, proud, place, material, back=LEAF_BACK):
    """A leaf standing `proud` of the surface it's placed on, following its
    curve up the side and reaching `back` behind it: a closed solid, its
    corners rounded, its outer edge chamfered."""
    r, chamfer = max(0.002, min(r, (x1 - x0) / 2.01, (hi - lo) / 2.01)), min(LEAF_CHAMFER, (x1 - x0) / 4)

    def rows(inset):
        # Up the leaf: round its bottom corners, up its sides, round its top ones.
        a, b, c, d = x0 + inset, x1 - inset, lo + inset, hi - inset
        q = min(max(0.0015, r - inset), (b - a) / 2.1)
        arc = [(q - q * math.cos(t), q - q * math.sin(t)) for t in (math.radians(90 * i / 24) for i in range(25))]
        out = [(a + dx, b - dx, c + dy) for dy, dx in arc]
        n = max(2, int((hi - lo) / (0.0065 if FEATURES["leaf"] else 0.03)))
        out += [(a, b, c + q + (d - c - 2 * q) * i / n) for i in range(1, n)]
        out += [(a + dx, b - dx, d - dy) for dy, dx in reversed(arc)]
        return out

    layers = [(rows(0.0), back), (rows(0.0), -(proud - chamfer)), (rows(chamfer), -proud)]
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


def hung_door(k, door, p, cutters):
    """A door whose leaves hang on the outside of the body and slide along
    it: each leaf a slab of its own with its window cut in, black rubber down
    its trailing edge and where a pair meets, and its push button."""
    half, proud, r = door["w"] / 2, door["hung"], door.get("leafRadius", 0.03)
    # On the doors' own section, where they have one, the leaf reaches back into the body behind it.
    own = FEATURES["leaf"] is not None
    stand, back = (0.0, 2 * proud + 0.06) if own else (proud, LEAF_BACK)
    surface = on_leaf if own else on_side
    cut_pane = cutter_rows if FEATURES["drawn"] else cutter
    rubber = door.get("rubber") or {}
    trail, meet = rubber.get("trailing", 0.0), rubber.get("meeting", 0.0)
    pair = door["leaves"] == 2
    # As round as the rubber at its edges.
    edges = [(w - CLEAR) / 2 if w else r for w in (trail if pair else rubber.get("leading", trail), trail)]
    spans = [(door["x"] - half, door["x"] - LEAF_GAP / 2, -1), (door["x"] + LEAF_GAP / 2, door["x"] + half, 1)] if pair else [(door["x"] - half, door["x"] + half, 0)]
    glazed = []
    for side in (-1, 1):
        place = surface(side)
        square = square_to_leaf(side) if own else place
        # The body's cut once, for all of it, as far out as its face.
        room = let_in(slab("room", door["x"] - half, door["x"] + half, door["lo"], door["hi"], min(r, *edges), stand + LEAF_CHAMFER, square, p.rubber, back), cutters)
        bpy.data.objects.remove(room, do_unlink=True)
        for i, (x0, x1, dirn) in enumerate(spans):
            # Which of the leaf's edges trail (slide away from the opening) and which meet its pair.
            left, right = (trail, meet) if dirn < 0 else (meet, trail) if dirn > 0 else (rubber.get("leading", trail), trail)
            leaf = slab(f"leaf{k}{i}", x0 + left, x1 - right, door["lo"], door["hi"], r, stand, square, p.body, back)
            for a, b in ((x0, x0 + left - CLEAR), (x1 - right + CLEAR, x1)):
                if b > a:
                    slab(f"leaf rubber{k}{i}", a, b, door["lo"], door["hi"], min(r, (b - a) / 2), stand - 0.003, square, p.rubber, back)
            cuts = bpy.data.collections.new(f"leaf cuts{k}{i}")
            bpy.context.scene.collection.children.link(cuts)
            for j, pane in enumerate(FEATURES["panes"]):
                c = sum(q[0] for q in pane) / len(pane)
                if x0 < c < x1:
                    cut_pane(f"leaf pane{k}{i}{j}", pane, place, PANE_DEPTH - stand, p.pane, p.black, cuts)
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
            slab(f"leaf seal{k}", door["x"] - LEAF_GAP / 2 + CLEAR, door["x"] + LEAF_GAP / 2 - CLEAR, door["lo"] + 0.004, door["hi"] - 0.004, 0.002, stand - 0.012, square, p.rubber, back)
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
        cut(f"door{k}", rounded_rect(door["x"] - half, door["lo"], door["x"] + half, door["hi"], r), place, deep, p.body, p.rubber, cuts)
        if door["leaves"] == 2:
            cut(f"split{k}", rounded_rect(door["x"] - meet / 2, door["lo"] + 0.003, door["x"] + meet / 2, door["hi"] - 0.003, 0.004), place, deep + 0.008, p.rubber, p.rubber, cuts)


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
    Built in rows up it, so the front follows its own lean. `ahead` is for
    what cuts room for it: so much further forward."""
    outline = resample_even(spec["outline"], 0.005)
    place = on_pillar(spec["front"])
    zmin, zmax, ymin, ymax = bounds(outline)

    def rows(inset):
        line = offset(outline, -inset) if inset else outline
        _, _, lo, hi = bounds(line)
        n = max(8, int((hi - lo) / 0.02))
        out = []
        for i in range(n + 1):
            # Closer together at the ends, where its corners turn.
            t = i / n
            t = t + math.sin(2 * math.pi * t) / (2 * math.pi) * -0.6
            y = min(max(lo + (hi - lo) * t, lo + 2e-4), hi - 2e-4)
            zs = []
            for k in range(len(line)):
                (za, ya), (zb, yb) = line[k - 1], line[k]
                if (ya <= y) != (yb <= y):
                    zs.append(za + (zb - za) * (y - ya) / (yb - ya))
            out.append((min(zs), max(zs), y))
        return out

    plain, inner = rows(0.0), rows(PILLAR_CHAMFER)
    layers = [(plain, lambda q: Vector((max(nose_x_clamped(q[1], q[0]), place(q, 0).x) + 0.03, q[0], q[1]))),
              (plain, lambda q: place(q, PILLAR_CHAMFER - ahead)), (inner, lambda q: place(q, -ahead))]
    verts, loops, caps = [], [], []
    count = min(len(plain), len(inner))
    for layer, at in layers:
        # Every layer has as many rows, so they join one to one.
        step = [layer[round(i * (len(layer) - 1) / (count - 1))] for i in range(count)]
        base, n = len(verts), count
        verts += [at((a, y)) for a, _, y in step] + [at((b, y)) for _, b, y in step]
        loops.append([base + n + i for i in range(n)] + [base + n - 1 - i for i in range(n)])
        caps.append([(base + i, base + n + i, base + n + i + 1, base + i + 1) for i in range(n - 1)])
    faces = caps[0] + caps[-1]
    for a, b in zip(loops, loops[1:]):
        m = len(a)
        faces += [(a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]) for i in range(m)]
    obj = mesh_from("pillar", verts, faces, [p.body])
    obj.data.set_sharp_from_angle(angle=math.radians(25))
    return link(obj)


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
    round_it = face.get("bowed") or any(bowed(q, on_face) for q in face["screens"])
    for k, screen in enumerate(face["screens"]):
        place, cuts = target(screen)
        cut = cutter_grid if round_it and place is on_face else cutter
        cut(f"screen{k}", screen, place, PANE_DEPTH, p.glass, p.rubber if GASKET else p.black, cuts)
        if GASKET:
            lone(gasket(f"screen gasket{k}", screen, place, p.rubber, radius=0.013), screen, face["screens"])
    for k, g in enumerate(face.get("grooves") or []):
        place, cuts = target(g)
        groove(f"face groove{k}", g, place, 0.012, 0.012, p.rubber, cuts)
    if own:
        room = let_in(pillar(own, p, 0.3), collection)
        bpy.data.objects.remove(room, do_unlink=True)
        obj = pillar(own, p)
        if set_in.objects:
            cut = obj.modifiers.new("cut", "BOOLEAN")
            cut.operation, cut.operand_type, cut.collection = "DIFFERENCE", "COLLECTION", set_in
            cut.solver = "MANIFOLD" if all(closed(o) for o in (obj, *set_in.objects)) else "EXACT"
            cut.material_mode = "TRANSFER"
    # Grilles on a flat face: a perforated panel just proud of the paint.
    for k, gr in enumerate(face.get("grilles") or []):
        lone(cover(f"face grille{k}", spaced(gr, 0.03), on_face, -0.002, -CLEAR, p.face_grille), gr, face["grilles"])
    # Recesses cut back into the face (the coupler's, between the skirts).
    for k, r in enumerate(face.get("recesses") or []):
        cutter(f"recess{k}", r["outline"], on_face, r["depth"], p.black, p.black, collection)
    # Lamp clusters: a housing cut straight back into the body, for what `lamp` puts in it.
    for k in range(len(face["lamps"])):
        lamp_cut(face, k, p, collection)

    # Pockets cut back into the face: a coupler's opening between bumper blocks.
    for k, pocket in enumerate(face.get("pockets") or []):
        colour = pocket.get("color")
        inside = p.steel if colour == "steel" else p.named(f"paint:{colour}") if colour else p.recess
        cutter(f"pocket{k}", pocket["outline"], on_face, pocket["depth"], inside, inside, collection)

    # Blocks standing out ahead of the face, ribbed across: anticlimbers.
    for k, b in enumerate(face.get("blocks") or []):
        line, n = spaced(b["outline"], 0.02), b.get("ribs") or 0
        front, (z0, z1, y0, y1) = min(face_x(*q) for q in line), bounds(line)
        pieces = [carried("block", [[(x, *q) for q in line] for x in (front - b["depth"], front + 0.15)], p.black, 0.012)]
        for i in range(n):
            # Each rib a bar across the block's front, a little proud of it.
            y, high = y0 + (y1 - y0) * (i + 0.5) / n, (y1 - y0) / n * 0.28
            pieces.append(block("rib", front - b["depth"] - 0.018, front - b["depth"] + 0.02, z0 + 0.012, z1 - 0.012, y - high, y + high, p.black, 0.006))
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
            parts = wiper(k, w["pivot"], w["tip"], w.get("blade"), face["screens"], met, p)
            mirrored = lambda v: all(abs(a[0] + b[0]) < 0.003 and abs(a[1] - b[1]) < 0.003 for a, b in ((v["pivot"], w["pivot"]), (v["tip"], w["tip"])))
            if not any(mirrored(v) for v in face["wipers"]):
                for obj in parts:
                    obj["one side"] = True


# --- Lamps ------------------------------------------------------------------------------------

# Every head lamp as built, for the glow round it (studio.glows): its centre, where its light comes out of the glass over it and which way that faces, and its radius.
HEADS = []
# How deep each sort of lamp's housing is, at the least.
LAMP_DEPTH = {"recessed": 0.07, "flush": 0.014, "glazed": 0.06}
# How far behind the glass each sort is.
LAMP_BACK = {"recessed": 0.02, "flush": 0.003, "glazed": 0.018}
# The glass over a housing: how far in from the skin it is, how thick, and how far in from the housing's edge it stops.
GLASS_IN, GLASS_THICK, GLASS_EDGE = 0.002, 0.003, 0.001
# How deep a head lamp's reflector is, for its radius, and how thick; and how wide its light is.
DISH_DEPTH, DISH_THICK, BEAM = 0.22, 0.003, 0.66
# How thick a tail lamp's lens is.
LENS = 0.006
# The lip round a glazed lamp: how wide it is, and how far it stands out.
LIP_WIDTH = 0.014
LIP_RISE = 0.003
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
    bigger = min(0.012, (min((math.dist(p, q) for p in outline[::2] for q in others), default=1.0) - 0.005) / 2)
    side = math.copysign(1, sum(z for z, _ in outline))
    line = [(side * z, y) for z, y in outline]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(line, line[1:] + line[:1])) < 0:
        line.reverse()
    first = max(range(len(line)), key=lambda i: line[i])
    line = spaced(offset(loosened(line[first:] + line[:first], 0.014), bigger), 0.03, 0.0001)
    return [(side * z, y) for z, y in line]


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
    # Straight back right beside where a front's middle is cut back, or it'd come out through the wall of that.
    rows = (face.get("hollow") or {}).get("rows")
    if rows and min(abs(z) - np.interp(y, [r["y"] for r in rows], [r["half"] for r in rows], -1, -1) for z, y in face["lamps"][k]) < 0.06:
        way = Vector((1.0, 0.0, 0.0))
    place = lambda q, t: on_face(q, 0.0) + way * t
    place.front, place.way = True, way
    # How many times further it is to the housing's floor straight back.
    place.back = way.dot(Vector((1.0, -dz, -dy)))
    return place


def lamp_plan(face, k):
    """How a lamp cluster's made: how deep its housing is, and each lamp's kind, the middle of its rim, its radius and how far back its body goes. Lamps look straight ahead, so the more the front leans the deeper they stand. Each is no bigger than the housing holds, and clear of the next."""
    style, edge, place = face.get("lampStyle") or "recessed", lamp_housing(face, k), into_lamp(face, k)

    def to_skin(v):
        """How far on the skin is from a place, the way the housing goes in."""
        hit = skin(NOSE_AT[1]).ray_cast(v - place.way, place.way)[0]
        return 0.0 if hit is None else (hit - v).dot(place.way)

    def ring_of(c, r):
        return [to_skin(v) for v in (on_face(c, 0.0) + Vector((0.0, r * math.cos(a), r * math.sin(a))) for a in (math.tau * i / 24 for i in range(24)))]

    def holds_lamp(c, r):
        over = [(v + place.way * t).yz for v, t in zip((on_face(c, 0.0) + Vector((0.0, *q)) for q in circle((0.0, 0.0), r, 24)), ring_of(c, r))]
        return all(holds(edge, [q]) and min(_to_segment(q, edge[i - 1], edge[i]) for i in range(len(edge))) > 0.003 for q in over)

    units = []
    for u in face["lampUnits"][k]:
        c = (u["x"], u["y"])
        r = next((u["r"] * f for f in np.linspace(1, 0.4, 25) if holds_lamp(c, u["r"] * f)), u["r"] * 0.4)
        units.append((u["kind"], c, float(r)))
    units = [(kind, c, min([r, *(r * (math.dist(c, at) - 0.002) / (r + other) for _, at, other in units if at != c)])) for kind, c, r in units]
    off = [ring_of(c, r) for _, c, r in units]
    ins = [max(0.0, *o) + GLASS_IN + GLASS_THICK + LAMP_BACK[style] for o in off]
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
    if style == "glazed":
        return p.recess, p.recess
    if style == "flush":
        return p.black, p.black
    return p.named(f"paint:{face['lampBack']}") if face.get("lampBack") else p.metal, p.black if face.get("lampRim") == "black" else p.chrome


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
    if face.get("lampStyle") == "glazed":
        # The joint round the lip, where the lamp's moulding meets the body.
        front_groove(f"lamp joint{k}", spread(housing, LIP_WIDTH + 0.004), 0.004, 0.006, p.seam, collection)


def lamp(face, k, p):
    """What's in a lamp cluster's housing, every lamp of it looking straight ahead, and the glass over it, which follows the front."""
    style, housing = face.get("lampStyle") or "recessed", lamp_housing(face, k)
    for i, (kind, rim, r, back) in enumerate(lamp_plan(face, k)[1]):
        n, c, x = f"{k}{i}", rim.yz, rim.x
        if kind == "head":
            head_lamp(n, c, r * 0.86 if style == "glazed" else r, x, p)
            body, material, x = "lamp body", p.black if style == "glazed" else lamp_materials(face, p)[0], x + r * DISH_DEPTH + DISH_THICK
        elif style == "glazed":
            # A round board of LEDs in a bright ring, behind a red lens of its own where it has one.
            red, board = face.get("glazedTail") == "red", x + r * LED_SIZE + 0.004
            leds(f"leds{n}", c, r, board - CLEAR, p.tail if red else p.led_dot)
            disc(f"led board{n}", c, r * 0.93, board, board + 0.004, p.led_board)
            if red:
                disc(f"tail lens{n}", c, r, x, x + 0.003, p.red_lens, p.unseen)
            body, material, x = "led ring", p.chrome, board + 0.004
        else:
            # A round LED cluster or a small white marker, unlit, or a tail lamp's lens.
            front = p.led if style == "flush" or kind == "marker" else p.diffuser if face.get("tailLens") == "clear" else p.tail
            disc(f"{'led cluster' if front is p.led else 'tail lamp'}{n}", c, r, x, x + LENS, front)
            body, material, x = "lamp body", lamp_materials(face, p)[0], x + LENS
        disc(f"{body}{n}", c, r, x + CLEAR, back - CLEAR, material)
    glass = p.lamp_glass if style == "glazed" else p.cover
    cover(f"lamp cover{k}", moved(housing, -GLASS_EDGE), into_lamp(face, k), GLASS_IN, GLASS_IN + GLASS_THICK, glass, p.unseen)
    if style == "glazed":
        # A thin raised lip of the body's colour round it.
        turns = [math.radians(15 * a) for a in range(7)]
        profile = [(CLEAR, -CLEAR), *((CLEAR + LIP_RISE * (1 - math.cos(a)), -LIP_RISE * math.sin(a)) for a in turns[1:]),
                   *((LIP_WIDTH - LIP_RISE * (1 - math.cos(a)), -LIP_RISE * math.sin(a)) for a in turns[:0:-1]), (LIP_WIDTH, -CLEAR)]
        line = followed(housing, on_face)
        ring(f"lamp surround{k}", [[square_to_face(q, t) for q in spread(line, d)] for d, t in profile], p.body)


def head_lamp(n, c, r, rim, p):
    """A head lamp: a shallow bowl, and lit, as a train in service carries it, a disc of light in it. Only its leading cab's are."""
    deep = r * DISH_DEPTH
    bowl = [(r * t, rim + deep * (1 - t * t)) for t in (j / 8 for j in range(9))]
    lathe(f"reflector{n}", c, [*bowl, (r, rim + deep + DISH_THICK), (0.0, rim + deep + DISH_THICK)], [p.chrome])
    if NOSE_AT[0]:
        return
    seat = rim + deep * (1 - BEAM * BEAM) - CLEAR
    disc(f"beam{n}", c, r * BEAM, max(rim, seat - 0.003), seat, p.lit)
    glass, inside = on_front_normal(c, 0.0), on_front_normal(c, 0.05)
    HEADS.append((Vector((rim, *c)), glass, (glass - inside).normalized(), r))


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


def leds(name, centre, r, x0, material):
    """The emitters of a round LED cluster, a honeycomb of small domes on its board, as one mesh."""
    pitch, size, n = LED_PITCH * r, LED_SIZE * r, 10
    verts, faces = [], []
    rows = int(LED_EDGE / LED_PITCH / 0.866) + 1
    for j in range(-rows, rows + 1):
        b = j * pitch * 0.866
        for i in range(-rows - 1, rows + 2):
            a = i * pitch + (pitch / 2 if j % 2 else 0.0)
            if math.hypot(a, b) > LED_EDGE * r - size:
                continue
            k, mid = len(verts), (centre[0] + a, centre[1] + b)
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
    block = lofted("frame", [flat(outline, front + thick), *(flat(moved(outline, -d), front + x) for d, x in edge)], material)
    if floor + 0.02 > front + thick:
        block = weld("frame", [block, lofted("tunnel", [flat(moved(door, 0.02), x) for x in (front + thick - 0.01, floor + 0.02)], material)])
    doorway = lofted("doorway", [flat(moved(door, DOOR_GAP), x) for x in (front - 0.05, floor)], p.rubber)
    block = fit(block, doorway)
    block.name = "gangway frame"
    fitted.divided(block.data, 0.0).set_sharp_from_angle(angle=CORNER)

    # The door, with the joints between its panels cut in it.
    joints = [z0 + (z1 - z0) * f for f in frame["seams"]]
    joints = [lofted("joint", [flat([(z - 0.004, y0 + 0.04), (z + 0.004, y0 + 0.04), (z + 0.004, y1 - 0.04), (z - 0.004, y1 - 0.04)], x) for x in (leaf - 0.02, leaf + DOOR_JOINT)], p.seam) for z in joints]
    panel = fit(lofted("gangway door", [flat(door, leaf), flat(door, floor - CLEAR)], p.gangway_door), *joints)
    if frame.get("lower"):
        painted_below(panel.data, frame["lower"]["to"], p.gangway_door, p.named(f"paint:{frame['lower']['color']}"))
    for obj in (doorway, *joints):
        bpy.data.objects.remove(obj, do_unlink=True)
    for y in (y0 + 0.35, y1 - 0.35):
        z = max(width_at(door, y + dy)[0] for dy in (-0.06, 0.06)) + 0.005
        hinge = lofted("hinge", [flat([(z, y - 0.06), (z + 0.055, y - 0.06), (z + 0.055, y + 0.06), (z, y + 0.06)], x) for x in (leaf - 0.03, leaf - CLEAR)], p.metal)
        hinge["one side"] = True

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
            lofted(name, [end(first, first - 1), *(across(places[i], thick[i]) for i in run), end(run[-1], (run[-1] + 1) % n)], material)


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


def face_x(z, y):
    """How far back the skin of the front that's being built is."""
    hit = skin(NOSE_AT[1]).ray_cast(Vector((NOSE_AT[0] - 3, z, y)), Vector((1, 0, 0)))[0]
    return nose_x_clamped(y, z) if hit is None else hit.x


def on_face(q, t):
    """Places [z, y] on the front as it's built, `t` metres back from it along the train."""
    return Vector((face_x(*q) + t, *q))


def square_to_face(q, t):
    """Places [z, y] on the front as it's built, `t` metres in from it and square to it."""
    dz, dy = surface_slope(q[1], q[0])
    return on_face(q, 0.0) + Vector((1.0, -dz, -dy)).normalized() * t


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
    if spec.get("weight") == "light":
        # A light sans: Arial where the system has it, its strokes thinned.
        path = "/System/Library/Fonts/Supplemental/Arial.ttf"
        if os.path.exists(path):
            curve.font = bpy.data.fonts.load(path, check_existing=True)
        curve.offset = -0.045 * spec["height"]
    curve.materials.append(p.named(f"paint:{spec['color']}") if spec.get("color") else p.white)
    obj = bpy.data.objects.new("number", curve)
    z, y = spec["at"]
    own = FEATURES["face"].get("pillar")
    if own and holds(own["outline"], [(z, y)]):
        # On the pillar that stands ahead of the face.
        place = on_pillar(own["front"])
        obj.location = place((z, y), -0.002)
        dz, dy = 0.0, (place((z, y + 0.01), 0).x - place((z, y - 0.01), 0).x) / 0.02
    else:
        obj.location = on_front_normal((z, y), -0.004)
        dz, dy = surface_slope(y, z)
    # Text lies in its local XY plane facing +Z: turn it to face forward
    # (-X), reading across the train from the viewer's left.
    outward = -Vector((1.0, -dz, -dy)).normalized()
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = outward.to_track_quat("Z", "Y")
    return link(obj)


# A wiper: how thick its arm is, how wide and high the boss that it turns on, and its blade from across it (how far to each side, and how high over the glass).
ARM, BOSS, BOSS_HIGH = 0.008, 0.02, 0.018
BLADE = ((-0.001, 0.0), (0.001, 0.0), (0.0015, 0.005), (0.005, 0.007), (0.005, 0.012), (-0.005, 0.012), (-0.005, 0.007), (-0.0015, 0.005))


def wiper(k, pivot, tip, blade, screens, met, p, steps=24):
    """A parked wiper: the boss that it turns on, an arm from that over whatever's
    in the way, and a blade on the glass, along the arm unless it's given. `met`
    says what's first met on the way to the front."""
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
    line, glass = line[a : b + 1], [g + CLEAR for g in glass[a : b + 1]]
    rubber = swept(f"wiper blade{k}", [on_front_normal(q, -g) for q, g in zip(line, glass)], [on_front_normal(q, -1) - on_front_normal(q, 0) for q in line], BLADE, p.rubber)

    # The arm, to the blade's middle, or where it's given.
    end = min(range(len(line)), key=lambda i: (line[i] - (tip if blade else line[len(line) // 2])).length)
    way = [pivot.lerp(line[end], i / steps) for i in range(steps + 1)]
    highest = []
    for q in way:
        near = min(range(len(line)), key=lambda i: (line[i] - q).length)
        on = glass[near] + BLADE[4][1] if (line[near] - q).length < 0.02 else -1.0
        highest.append(max(over(q, ARM + 0.002), on) + ARM + 0.001)
    foot = over(pivot, BOSS) + CLEAR
    highest[0] = max(highest[0], foot + BOSS_HIGH)
    # Straight from the top of one thing to the top of the next.
    taut = [0]
    while taut[-1] < steps:
        i = taut[-1]
        taut.append(max(range(i + 1, steps + 1), key=lambda j: ((highest[j] - highest[i]) / (j - i), j)))
    out = np.interp(range(steps + 1), taut, [highest[i] for i in taut])
    arm = bar("arm", [on_front_normal(q, -float(t)) for q, t in zip(way, out)], ARM, p.metal, sides=20)
    boss = bar("boss", [on_front_normal(pivot, -foot), on_front_normal(pivot, -(float(out[0]) + ARM + 0.003))], BOSS, p.metal, sides=32)
    return [fitted.tidied(rubber), fitted.tidied(weld(f"wiper arm{k}", [arm, boss]))]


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


def section_prism(name, x0, x1, y0, y1, inset, material, top=None):
    """The body's own section at the car ends between two heights, `inset` inside it, from x0 to x1; the roof at `top`."""
    ys = [y0 + (y1 - y0) * i / 48 for i in range(49)]
    # Where the roof has dropped into a well the section is pressed down to it (shell.ts `remapTop`).
    brow = H["cantrail"] - 0.15
    pressed = lambda y: y if top is None or y <= brow else brow + (y - brow) * (top - brow) / (H["roof"] - brow)
    ring = [(pressed(y), max(0.02, leant((x0 + x1) / 2, y, half_width(y)) - inset)) for y in ys]
    ring = ring + [(y, -z) for y, z in ring[::-1]]
    n = len(ring)
    verts = [(x, z, y) for x in (x0, x1) for y, z in ring]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [list(range(n))[::-1], list(range(n, 2 * n))]
    obj = mesh_from(name, verts, faces, [material])
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.set_sharp_from_angle(angle=math.radians(40))
    return link(obj)


def closing(p, spec, a, b):
    """What closes the gap between two cars instead of bellows: a smooth panel
    a little inside the sides, or the car behind's own moulding."""
    foot, eaves, crown, top = H["bottom"] + 0.03, H["cantrail"], H["roof"] - 0.01, spec["top"]
    section_prism("closing dark", a - 0.08, b + 0.08, foot + 0.1, crown - 0.12, 0.2, p.rubber, top)
    if spec["kind"] == "moulding":
        section_prism("moulding", a + spec["gap"], b + 0.02, foot, crown, 0.012, p.named(f"paint:{spec['color']}") if spec["color"] else p.body, top)
        return
    section_prism("closing panel", a - 0.015, b + 0.015, foot, eaves, 0.075, p.named(f"paint:{spec['color']}"), top)
    section_prism("closing roof", a - 0.015, b + 0.015, eaves - 0.01, crown, 0.08, p.rubber, top)
    section_prism("closing edge", b - 0.06, b + 0.01, foot, eaves, 0.066, p.rubber, top)
    if spec["notice"]:
        mid = (a + b) / 2
        for side in (-1, 1):
            side_plate("closing notice", (mid - 0.19, mid + 0.13), (2.6, 3.1), side, 0.004, p.black, 0.075)


def bellows(p):
    """What joins the cars: concertina bellows (or what closes the gap
    instead) and the cables slung beside them, or where a class has no
    gangway, the bar the cars are coupled by and the hoses beside it."""
    own = SCENE.get("between")
    for a, b in SCENE["gangways"]:
        if own == "none":
            y = SCENE["wheel"] / 2 + 0.12
            cylinder("bar coupler", (a - 0.4, 0, y), (b + 0.4, 0, y), 0.06, p.under)
            for z in (-0.32, -0.2, 0.2, 0.32):
                conduit("inter-car hose", (a - 0.05, z, y + 0.12), (b + 0.05, z, y + 0.12), 0.22, 0.022, p.rubber)
            continue
        if own:
            section_bellows(a, b, own, p)
            continue
        closure = SCENE.get("closure")
        if closure and closure["kind"] != "bellows":
            closing(p, closure, a, b)
            continue
        folds = p.rubbery(closure["color"]) if closure else p.corridor
        half = SCENE["width"] / 2 * (closure["half"] if closure else 0.72)
        lo, hi = closure["span"] if closure and closure["span"] else (H["bottom"] + 0.3, H["cantrail"] - 0.02)
        # Behind a locomotive they are the coach's own, and stop short of it.
        a0 = a + closure["clear"] if closure and closure["clear"] else a - 0.1
        box("bellows", a0 - (0.0 if a0 > a else 0.1), b + 0.2, -half + 0.05, half - 0.05, lo + 0.05, hi - 0.05, p.rubber, bevel=0.1)
        n = max(3, int((b + 0.1 - a0) / 0.085))
        for i in range(n):
            x = a0 + (b + 0.1 - a0) * (i + 0.5) / n
            box("fold", x - 0.026, x + 0.026, -half - 0.03, half + 0.03, lo - 0.03, hi + 0.03, folds, bevel=0.024)
        for side in (-1, 1):
            for k, drop in enumerate((0.16, 0.1)):
                y = side * (half - 0.1 - 0.12 * k)
                curve = bpy.data.curves.new("jumper", "CURVE")
                curve.dimensions = "3D"
                curve.bevel_depth = 0.022
                spline = curve.splines.new("POLY")
                spline.points.add(16)
                for i in range(17):
                    t = i / 16
                    spline.points[i].co = (a - 0.12 + (b - a + 0.24) * t, y, H["bottom"] + 0.2 - drop * 4 * t * (1 - t) * 1.6, 1)
                curve.materials.append(p.rubber)
                link(bpy.data.objects.new("jumper", curve))


def section_bellows(a, b, own, p):
    """Bellows as wide as the cars, their folds the body's own section set in."""
    mat = p.rubbery(own["color"]) if own.get("color") else p.rubber
    lo, hi, shoulder = own["lo"], own["hi"], own["shoulder"]

    def outline(inset):
        side = []
        n = 48
        for i in range(n + 1):
            y = lo + (hi - inset - lo) * i / n
            z = half_width(y) - own["inset"] - inset
            if y > shoulder:
                z = min(z, half_width(shoulder) - own["inset"] - inset) * max(0.0, 1 - ((y - shoulder) / (hi - inset - shoulder)) ** 3) ** (1 / 3)
            side.append((z, y))
        return [(-z, y) for z, y in side] + [(z, y) for z, y in reversed(side) if z > 1e-4]

    prism("bellows", outline(0.045), a - 0.1, b + 0.1, mat)
    n = max(3, round((b - a) / 0.075))
    for i in range(n):
        x = a + (b - a) * (i + 0.5) / n
        prism("fold", outline(0.0), x - 0.024, x + 0.024, mat, bevel=0.014)


def conduit(name, a, b, sag, radius, material, steps=16):
    """A hose or cable hanging between two points, `sag` metres below them in its middle."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    spline = curve.splines.new("POLY")
    spline.points.add(steps)
    for i in range(steps + 1):
        t = i / steps
        v = Vector(a).lerp(Vector(b), t)
        spline.points[i].co = (v.x, v.y, v.z - sag * 4 * t * (1 - t), 1)
    curve.materials.append(material)
    return link(bpy.data.objects.new(name, curve))


# Couplers by type (model/gear.ts COUPLERS): the head's face size and
# whether an electrical head rides below it.
COUPLER_TYPES = {
    "dellner": (0.3, True),
    "scharfenberg": (0.34, True),
    "bsi": (0.32, False),
    "tightlock": (0.28, False),
    "wedgelock": (0.56, False),
}


def coupler(p):
    cp = SCENE["coupler"]
    if cp is None:
        return
    x, y = cp["x"], cp["y"]
    kind = SCENE["gear"]["coupler"]
    if kind == "none":
        return
    if kind != "generic":
        typed_coupler(p, kind, x, y)
        return
    cylinder("coupler shank", (x + cp["back"], 0, y), (x - 0.15, 0, y), 0.075, p.under)
    box("coupler head", x - 0.36, x - 0.12, -0.19, 0.19, y - 0.17, y + 0.17, p.under, bevel=0.035)
    box("coupler face", x - 0.38, x - 0.34, -0.15, 0.15, y - 0.13, y + 0.13, p.metal, bevel=0.01)
    for z in (-0.13, 0.13):
        cylinder("air pipe", (x + 0.1, z, y - 0.05), (x - 0.25, z, y - 0.22), 0.022, p.rubber, vertices=12)


def typed_coupler(p, kind, x, y):
    """A coupler of a known type, its head forward of the nose face at x
    (negative is forward), centred y up."""
    face, electrical = COUPLER_TYPES[kind]
    h = face / 2
    if kind == "wedgelock":
        wedgelock(p, x, y)
        return
    cylinder("coupler shank", (x + SCENE["coupler"]["back"], 0, y), (x - 0.14, 0, y), 0.075, p.under)
    if kind in ("dellner", "scharfenberg"):
        # Square head, its face bare metal: a cone beside a funnel on it, the air ports between.
        box("coupler head", x - 0.35, x - 0.12, -h + 0.02, h - 0.02, y - h + 0.03, y + h - 0.03, p.under, bevel=0.03)
        box("coupler face", x - 0.385, x - 0.345, -h, h, y - h, y + h, p.coupler, bevel=0.012)
        cylinder("coupler cone", (x - 0.385, h * 0.48, y + h * 0.1), (x - 0.43, h * 0.48, y + h * 0.1), 0.075, p.coupler, vertices=32)
        cylinder("coupler cone tip", (x - 0.43, h * 0.48, y + h * 0.1), (x - 0.485, h * 0.48, y + h * 0.1), 0.05, p.coupler, vertices=32)
        cylinder("coupler funnel", (x - 0.39, -h * 0.48, y + h * 0.1), (x - 0.38, -h * 0.48, y + h * 0.1), 0.078, p.rubber, vertices=32)
        for z in (-0.05, 0.05):
            cylinder("coupler port", (x - 0.391, z, y - h * 0.62), (x - 0.381, z, y - h * 0.62), 0.018, p.rubber, vertices=16)
    elif kind == "bsi":
        # Round head, flat face with the hook and buffer ring proud of it.
        cylinder("coupler head", (x - 0.12, 0, y), (x - 0.36, 0, y), h, p.under, vertices=40)
        cylinder("coupler face", (x - 0.36, 0, y), (x - 0.38, 0, y), h - 0.03, p.metal, vertices=40)
        cylinder("coupler ring", (x - 0.38, 0, y), (x - 0.395, 0, y), h * 0.45, p.under, vertices=32)
        box("coupler hook", x - 0.43, x - 0.37, h * 0.3, h * 0.55, y - 0.05, y + 0.05, p.metal, bevel=0.01)
    else:
        # Tightlock: a knuckle upright on one side of the head, a guard arm on the other.
        box("coupler head", x - 0.34, x - 0.12, -h, h, y - h * 0.85, y + h * 0.85, p.under, bevel=0.03)
        cylinder("coupler knuckle", (x - 0.39, h * 0.55, y - h), (x - 0.39, h * 0.55, y + h), 0.055, p.under, vertices=24)
        box("coupler guard arm", x - 0.42, x - 0.32, -h, -h * 0.4, y - h * 0.6, y + h * 0.6, p.under, bevel=0.02)
    if kind == "tightlock":
        # The electrical head, a grey box with a rounded front, hung below.
        box("electrical head", x - 0.3, x - 0.06, -0.17, 0.17, y - h - 0.17, y - h + 0.01, p.coupler, bevel=0.05, segments=4)
    if electrical:
        # The electrical head on its slide below.
        box("electrical head", x - 0.36, x - 0.1, -h * 0.9, h * 0.9, y - h - 0.17, y - h - 0.03, p.black, bevel=0.02)
        box("electrical face", x - 0.372, x - 0.355, -h * 0.84, h * 0.84, y - h - 0.16, y - h - 0.04, p.metal, bevel=0.01)
    for z in (-h + 0.02, h - 0.02):
        cylinder("air pipe", (x + 0.1, z, y - 0.05), (x - 0.25, z, y - 0.22), 0.022, p.rubber, vertices=12)


def wedgelock(p, x, y):
    """London Underground's automatic coupler, its face 0.3 m ahead of the
    body: a wide head with rounded ends, on the near half the pocket, on the
    far half the wedge that goes into another's, and the lug under it."""
    front = x - 0.3
    cylinder("coupler shank", (x + 0.7, 0, y), (front + 0.1, 0, y), 0.09, p.under)
    head = p.named("paint:#4F4A45")
    outline = rounded_rect(-0.28, y - 0.115, 0.28, y + 0.115, 0.075)
    prism("coupler head", outline, front, front + 0.16, head, bevel=0.016)
    prism("coupler pocket", rounded_rect(-0.205, y - 0.052, -0.045, y + 0.052, 0.012), front - 0.002, front + 0.01, p.black)
    prism("coupler pocket rim", rounded_rect(-0.215, y - 0.062, -0.035, y + 0.062, 0.016), front - 0.001, front + 0.004, p.metal)
    box("coupler wedge", front - 0.1, front + 0.02, 0.04, 0.16, y - 0.035, y + 0.035, head, bevel=0.012)
    box("coupler wedge tip", front - 0.16, front - 0.06, 0.06, 0.13, y - 0.022, y + 0.022, p.metal, bevel=0.012)
    for z, dy in ((0.21, 0.04), (0.21, -0.05), (-0.12, -0.085), (0.1, -0.085)):
        cylinder("coupler port", (front + 0.01, z, y + dy), (front - 0.008, z, y + dy), 0.02, p.rubber, vertices=20)
    box("coupler lug", front + 0.02, front + 0.08, -0.095, -0.015, y - 0.17, y - 0.1, head, bevel=0.02)


def buffers(p):
    """A locomotive's buffers, their heads at x 0 (model/types.ts Nose.buffers): an oval head, its ram and housing,
    the beam they stand on, the drawhook between them and a pair of hoses."""
    y = SCENE["buffers"]
    if y is None:
        return
    pl = SCENE.get("plough")
    # The beam's face is 0.62 m behind the heads, or under the nose's foot where that's nearer.
    beam = min(0.62, pl["x"]) if pl else 0.62
    back = max(beam + 0.34, pl["x"] + 0.06) if pl else beam + 0.34
    box("buffer beam", beam, back, -1.16, 1.16, y - 0.23, y + 0.2, p.black, bevel=0.02)
    for side in (-1, 1):
        z = side * 0.865
        head = cylinder("buffer head", (0.035, z, y), (0.0, z, y), 0.18, p.black, vertices=48)
        # Wider than it is tall: the cylinder's own Y lies across the train.
        head.scale = (1, 1.4, 1)
        cylinder("buffer ram", (beam - 0.1, z, y), (0.03, z, y), 0.075, p.metal)
        cylinder("buffer housing", (beam + 0.02, z, y), (0.26, z, y), 0.125, p.black)
        cylinder("hose", (beam, side * 0.42, y - 0.08), (beam - 0.14, side * 0.42, y - 0.42), 0.024, p.rubber, vertices=12)
    box("drawhook", beam - 0.22, beam, -0.035, 0.035, y - 0.06, y + 0.06, p.metal, bevel=0.012)


def plough(p):
    """A snowplough under the leading end (model/types.ts Plough): a bent
    steel plate, its point on the centre line leading its outer ends, the
    foot raked forward of the top, given thickness so it reads from the side."""
    pl = SCENE.get("plough")
    if not pl:
        return
    from materials import paint
    from common import srgb
    mat = paint("plough", srgb(pl["color"]))
    x0, hw, rake = pl["x"], pl["halfWidth"], pl.get("rake", 0.08)
    verts, faces = [], []
    for z in (-hw, 0.0, hw):
        lead = pl["ahead"] if z == 0.0 else pl["sides"]
        verts.append((x0 - lead, z, pl["top"]))
        verts.append((x0 - lead - rake, z, pl["bottom"]))
    faces = [(0, 1, 3, 2), (2, 3, 5, 4)]
    obj = mesh_from("plough", verts, faces, [mat], smooth=False)
    solid = obj.modifiers.new("thickness", "SOLIDIFY")
    solid.thickness = 0.025
    link(obj)
    report("plough", "snowplough", True, f"{2 * hw:.2f} m wide, {pl['bottom']:.2f}-{pl['top']:.2f} m up, point {pl['ahead']:.2f} m ahead of the face")
