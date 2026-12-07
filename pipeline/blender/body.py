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

import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

from common import FEATURES, H, NOSE_AT, SCENE, SRC, half_width, leaf_width, leant, nose_x, nose_x_clamped, report, side_z
from solid import evened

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
    if place in (on_front, on_front_normal):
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


def on_front(p, t):
    """Places [z, y] on the leading car's face, `t` metres in from the surface."""
    return Vector((nose_x_clamped(p[1], p[0]) + t, p[0], p[1]))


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


def rows_of(pts, pitch=0.008):
    """A closed outline that every level crosses twice, as rows [left, right, y] up it."""
    ys = sorted({q[1] for q in pts})
    levels = [ys[0]]
    for a, b in zip(ys, ys[1:]):
        n = max(1, math.ceil((b - a) / pitch))
        levels += [a + (b - a) * i / n for i in range(1, n + 1)]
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


def cutter_rows(name, pts, place, depth, floor, walls, collection):
    """As `cutter`, its floor built in rows up it, so it keeps to a surface
    that curves over (a Tube car's shoulder) rather than cutting across."""
    check_outline(name, pts, place)
    rows = rows_of(pts)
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


def cutter_grid(name, pts, place, depth, floor, walls, collection, columns=14):
    """As `cutter_rows`, its floor in columns across it too, so it keeps to a
    front that's bowed and not the same way at every height."""
    check_outline(name, pts, place)
    rows = rows_of(pts, 0.02)
    n, w = len(rows), columns + 1
    verts = [place((a + (b - a) * c / columns, y), t) for t in (-0.3, depth) for a, b, y in rows for c in range(w)]
    at = lambda layer, i, c: layer * n * w + i * w + c
    faces = [(at(l, i, c), at(l, i, c + 1), at(l, i + 1, c + 1), at(l, i + 1, c)) for l in (0, 1) for i in range(n - 1) for c in range(columns)]
    mats = [0] * len(faces)
    ring = [(0, c) for c in range(columns)] + [(i, columns) for i in range(n - 1)] + [(n - 1, c) for c in range(columns, 0, -1)] + [(i, 0) for i in range(n - 1, 0, -1)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        faces.append((at(0, *a), at(0, *b), at(1, *b), at(1, *a)))
        mats.append(1)
    obj = mesh_from(name, verts, faces, [floor, walls], mats, smooth=False)
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


def cutaway(k, spec, p, collection):
    """A piece cut out of a car, right across it or only `within` so far of its middle (model/types.ts Car.cutaways)."""
    pts, r = [Vector(q) for q in spec["outline"]], spec["radius"]
    line = []
    for i, c in enumerate(pts):
        a, b = pts[i - 1] - c, pts[(i + 1) % len(pts)] - c
        d = min(r, a.length / 2.1, b.length / 2.1)
        s, e = c + a.normalized() * d, c + b.normalized() * d
        line += [s * (1 - t) ** 2 + c * 2 * t * (1 - t) + e * t * t for t in (j / 8 for j in range(9))]
    n, half = len(line), spec["within"] or 2.0
    verts = [Vector((q.x, z, q.y)) for z in (-half, half) for q in line]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    obj = mesh_from(f"cutaway{k}", verts, faces, [p.named(spec["color"])], smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.hide_render = True
    obj.display_type = "WIRE"
    return link(obj, collection)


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


def groove(name, pts, place, width, depth, material, collection):
    """A narrow groove along a closed outline: a door's edge, a gangway door's."""
    check_outline(name, pts, place)
    obj = ring_solid(name, offset(pts, width / 2), offset(pts, -width / 2), place, -0.3, depth, material, collection)
    obj.hide_render = True
    obj.display_type = "WIRE"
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


def gasket(name, pts, place, material, radius=0.011):
    """A rubber seal round an opening, standing just proud of the surface."""
    check_outline(name, pts)
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    spline.points.add(len(pts) - 1)
    for sp, p in zip(spline.points, pts):
        v = place(p, -0.002)
        sp.co = (v.x, v.y, v.z, 1)
    spline.use_cyclic_u = True
    obj = bpy.data.objects.new(name, curve)
    obj.data.materials.append(material)
    return link(obj)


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


def load_shell(car, material):
    base = os.path.join(SRC, car["mesh"])
    v = np.fromfile(base + ".v.bin", dtype=np.float32).reshape(-1, 3)
    q = np.fromfile(base + ".q.bin", dtype=np.uint32).reshape(-1, 4)
    t = np.fromfile(base + ".t.bin", dtype=np.uint32).reshape(-1, 3)
    verts = np.stack([v[:, 0], v[:, 2], v[:, 1]], axis=1)
    faces = [tuple(f) for f in q.tolist()] + [tuple(f) for f in t.tolist()]
    obj = mesh_from(car["mesh"], verts, faces, [material])
    obj.data.set_sharp_from_angle(angle=math.radians(50))
    return link(obj)


def decals(spec, p):
    """A long nose's glazing, surrounds and panel, laid on its surface."""
    base = os.path.join(SRC, spec["mesh"])
    v = np.fromfile(base + ".v.bin", dtype=np.float32).reshape(-1, 3)
    q = np.fromfile(base + ".q.bin", dtype=np.uint32).reshape(-1, 4)
    t = np.fromfile(base + ".t.bin", dtype=np.uint32).reshape(-1, 3)
    m = np.fromfile(base + ".m.bin", dtype=np.uint8)
    n = np.fromfile(base + ".n.bin", dtype=np.float32).reshape(-1, 3)
    lift = np.fromfile(base + ".l.bin", dtype=np.float32)
    raised = np.fromfile(base + ".r.bin", dtype=np.float32)
    verts = np.stack([v[:, 0], v[:, 2], v[:, 1]], axis=1)
    normals = np.stack([n[:, 0], n[:, 2], n[:, 1]], axis=1)

    # Each vertex laid onto the shell as built, along the surface's normal,
    # at its layer's lift: so nothing sinks into the body's facets or
    # floats off it.
    shell = bpy.data.objects[SCENE["cars"][0]["mesh"]].data
    tree = BVHTree.FromPolygons([vv.co[:] for vv in shell.vertices], [pp.vertices[:] for pp in shell.polygons])
    missed = []
    for i in range(len(verts)):
        origin = Vector(verts[i]) + Vector(normals[i]) * 0.05
        hit, _, _, _ = tree.ray_cast(origin, -Vector(normals[i]), 0.1)
        if hit is None:
            missed.append(i)
            hit = tree.find_nearest(Vector(verts[i]))[0]
        verts[i] = hit + Vector(normals[i]) * float(lift[i])
        # A raised point lifted a long way where the shell folds (a nose's
        # centre line) comes nearer the facets either side than its lift:
        # carried on until it stands that far from all of them.
        if raised[i] > 0:
            for _ in range(4):
                gap = (Vector(verts[i]) - tree.find_nearest(Vector(verts[i]))[0]).length
                if gap >= lift[i] - 1e-6:
                    break
                verts[i] = Vector(verts[i]) + Vector(normals[i]) * (float(lift[i]) - gap) * 1.2
    where = ""
    if missed:
        pts = verts[missed]
        where = " between " + ", ".join(f"{a}={pts[:, k].min():.2f}..{pts[:, k].max():.2f}" for k, a in enumerate("xyz"))
    report("surface", "decal vertices laid on the shell", not missed, f"{len(missed)} of {len(verts)} found no shell under them{where}")

    # How far every vertex sits from the shell, the nearest way.
    # Measured from the body, less what a raised panel adds by design.
    gaps = np.array([(Vector(verts[i]) - tree.find_nearest(Vector(verts[i]))[0]).length for i in range(len(verts))]) - raised
    worst = int(gaps.argmax())
    nearest = int(gaps.argmin())
    low, high = float(gaps.min()), float(gaps.max())
    report("surface", "decal clearance", 0.0003 <= low and high <= 0.0031,
           f"{low * 1000:.2f} to {high * 1000:.2f} mm off the body (allowed 0.3 to 3.1); furthest at {tuple(round(float(c), 3) for c in verts[worst])}"
           f", closest at {tuple(round(float(c), 3) for c in verts[nearest])}")
    layers = sorted(set(round(float(x), 6) for x in lift - raised))
    report("z-fighting", "decal layers", all(b - a >= 0.00025 for a, b in zip(layers, layers[1:])),
           "layers at " + ", ".join(f"{x * 1000:.2f}" for x in layers) + " mm")

    faces = [tuple(f) for f in q.tolist()] + [tuple(f) for f in t.tolist()]
    obj = mesh_from("nose decals", verts, faces, [p.named(name) for name in spec["materials"]], m.tolist(), normals=normals)
    if raised.max() > 0:
        # A raised panel shades by its own shape, its step included; the
        # rest keeps the body's smooth normals. It's laid in small pieces
        # that share no corners: corners in one place shade as one, or each
        # piece would glint on its own.
        me = obj.data
        own = np.zeros((len(verts), 3))
        for poly in me.polygons:
            own[list(poly.vertices)] += np.array(poly.normal) * poly.area
        _, place = np.unique(np.round(verts / 1e-5), axis=0, return_inverse=True)
        shared = np.zeros((place.max() + 1, 3))
        np.add.at(shared, place.ravel(), own)
        own = shared[place.ravel()]
        me.normals_split_custom_set_from_vertices(
            [tuple(own[i] / (np.linalg.norm(own[i]) or 1)) if raised[i] > 1e-5 else tuple(normals[i]) for i in range(len(verts))])
    return link(obj)


def antenna(x, p):
    """A small aerial dome on the nose's top, x back from the tip."""
    lo, hi = H["bottom"], H["roof"]
    for _ in range(40):
        mid = (lo + hi) / 2
        if (nose_x(mid, 0.0) or 0.0) < x:
            lo = mid
        else:
            hi = mid
    sphere("antenna", (x, 0, lo - 0.01), 1, p.black, scale=(0.09, 0.09, 0.035))


def grab_rails(k, door, p):
    """Grab rails up both sides of a cab door, on standoffs off the body."""
    y0, y1 = door["lo"] + 0.35, door["hi"] - 0.25
    for side in (-1, 1):
        for dx in (-door["w"] / 2 - 0.07, door["w"] / 2 + 0.07):
            x = door["x"] + dx
            out = lambda y, t: Vector((x, side * (half_width(y) + t), y))
            cylinder(f"grab rail{k}", out(y0, 0.045), out(y1, 0.045), 0.014, p.steel_bright, vertices=16)
            for y in (y0, y1):
                cylinder(f"grab stand{k}", out(y, -0.01), out(y, 0.05), 0.011, p.steel_bright, vertices=12)


def side_plate(name, xs, ys, side, out, material, inset=0.0):
    """A thin plate on the train's side, following it up and, on a nose's flank, along."""
    across, up = 2, max(4, round((ys[1] - ys[0]) / 0.03))
    grid = [(xs[0] + (xs[1] - xs[0]) * i / across, ys[0] + (ys[1] - ys[0]) * j / up) for j in range(up + 1) for i in range(across + 1)]
    n = len(grid)
    verts = [Vector((x, side * (side_z(x, y) - inset + t), y)) for t in (out, -0.02) for x, y in grid]
    at = lambda i, j, layer=0: layer * n + j * (across + 1) + i
    faces = [(at(i, j, l), at(i + 1, j, l), at(i + 1, j + 1, l), at(i, j + 1, l)) for l in (0, 1) for j in range(up) for i in range(across)]
    edge = [(i, 0) for i in range(across)] + [(across, j) for j in range(up)] + [(i, up) for i in range(across, 0, -1)] + [(0, j) for j in range(up, 0, -1)]
    faces += [(at(*a), at(*b), at(*b, 1), at(*a, 1)) for a, b in zip(edge, edge[1:] + edge[:1])]
    obj = mesh_from(name, verts, faces, [material], smooth=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return link(obj)


def handrail(k, rail, p):
    """An upright rail up both sides, following them, on a foot at each end."""
    material = p.named(rail["color"])
    lo, hi = rail["span"]
    r = rail["w"] / 2
    steps = 6
    for side in (-1, 1):
        out = lambda y, t: Vector((rail["x"], side * (side_z(rail["x"], y) + t), y))
        at = [out(lo + (hi - lo) * i / steps, rail["out"] - r) for i in range(steps + 1)]
        for a, b in zip(at, at[1:]):
            cylinder(f"handrail{k}", a, b, r, material, vertices=16)
        for q in at[1:-1]:
            sphere(f"handrail joint{k}", q, r, material)
        for y in (lo + r, hi - r):
            cylinder(f"handrail foot{k}", out(y, -0.01), out(y, rail["out"] - r), r * 0.9, material, vertices=12)


def car_of(x):
    """Which car is at x."""
    cars = SCENE["cars"]
    return next((i for i, car in enumerate(cars[:-1]) if x < car["x0"] + car["length"] + 0.3), len(cars) - 1)


def build(p):
    """Builds the shells with everything set into them. `p` is the palette."""
    shells = [load_shell(car, p.body) for car in SCENE["cars"]]
    cuts = [bpy.data.collections.new(f"cuts{i}") for i in range(len(shells))]
    for c in cuts:
        bpy.context.scene.collection.children.link(c)

    # Bodyside glazing, both sides. A hung door's panes are set in its leaves instead.
    frame = p.named(f"paint:{FEATURES['frame']['color']}") if FEATURES["frame"] else p.rubber
    for k, (x0, x1, y0, y1) in enumerate(FEATURES["bars"]):
        for side in (-1, 1):
            at = side * (half_width((y0 + y1) / 2) - PANE_DEPTH + 0.012)
            box(f"window bar{k}", x0, x1, at - 0.012, at + 0.012, y0, y1, frame, bevel=0.006)
    hung = [d for d in FEATURES["doors"] if d.get("hung")]
    let_in = [d for d in FEATURES["doors"] if d.get("set")]
    for k, pane in enumerate(FEATURES["panes"]):
        centre, y = sum(q[0] for q in pane) / len(pane), sum(q[1] for q in pane) / len(pane)
        if any(abs(centre - d["x"]) < d["w"] / 2 for d in hung):
            continue
        car = car_of(centre)
        depth = PANE_DEPTH + next((d["set"] for d in let_in if abs(centre - d["x"]) < d["w"] / 2), 0.0)
        # A window in a door that stands in from the side stands in with it.
        inset = max((d["recess"] for d in FEATURES["doors"] if abs(centre - d["x"]) < d["w"] / 2 and d["lo"] < y < d["hi"]), default=0.0)
        for side in (-1, 1):
            place = on_side(side, inset)
            cut = cutter_rows if FEATURES["drawn"] else cutter
            cut(f"pane{k}", pane, place, depth, p.pane, p.rubber if GASKET else p.black, cuts[car])
            if FEATURES["frame"] and FEATURES["framed"][k]:
                gasket(f"frame{k}", pane, place, frame, radius=FEATURES["frame"]["width"] / 2)
            elif GASKET:
                gasket(f"gasket{k}", pane, place, p.rubber)

    # Door edges and the joint between a pair of leaves.
    for k, door in enumerate(FEATURES["doors"]):
        car = car_of(door["x"])
        half = door["w"] / 2
        if door.get("hung"):
            hung_door(k, door, p)
            continue
        if door.get("set"):
            set_door(k, door, p, cuts[car])
            continue
        outline = rounded_rect(door["x"] - half, door["lo"], door["x"] + half, door["hi"], 0.05)
        for side in (-1, 1):
            place = on_side(side)
            if door["recess"]:
                # A doorway in the skin, the leaves in their own paint at its foot.
                cutter(f"doorway{k}", outline, place, door["recess"], p.body, p.body, cuts[car])
            else:
                groove(f"door{k}", outline, place, 0.012, 0.014, p.rubber, cuts[car])
            if door["leaves"] == 2:
                split = rounded_rect(door["x"] - 0.005, door["lo"] + 0.01, door["x"] + 0.005, door["hi"] - 0.01, 0.005)
                cutter(f"split{k}", split, on_side(side, door["recess"]), 0.014, p.rubber, p.rubber, cuts[car])

    for k, f in enumerate(FEATURES.get("fittings", [])):
        x0, x1 = f["x"] - f["w"] / 2, f["x"] + f["w"] / 2
        z0, z1 = f["y"] - f["h"] / 2, f["y"] + f["h"] / 2
        for side in (-1, 1):
            at = side * (side_z(f["x"], f["y"]) - f["inset"])
            if f["kind"] == "lamp":
                # A lens in a dark surround.
                box(f"side lamp{k}", x0 - 0.012, x1 + 0.012, at - 0.006, at + 0.006, z0 - 0.012, z1 + 0.012, p.black, bevel=0.003)
                box(f"side lamp lens{k}", x0, x1, at - 0.011, at + 0.011, z0, z1, p.lamp_of(f["color"]), bevel=0.005)
            else:
                side_plate(f"{f['kind']}{k}", (x0, x1), (z0, z1), side, 0.009 if f["kind"] == "button" else 0.006, p.named(f"paint:{f['color']}"), f["inset"])

    for k, rail in enumerate(FEATURES.get("handrails", [])):
        if rail.get("slot"):
            w, (lo, hi) = rail["slot"] / 2, rail["span"]
            for side in (-1, 1):
                cutter(f"rail slot{k}", rounded_rect(rail["x"] - w, lo - 0.02, rail["x"] + w, hi + 0.02, w * 0.6), on_side(side), 0.05, p.black, p.black, cuts[car_of(rail["x"])])
        handrail(k, rail, p)

    for k, b in enumerate(FEATURES["blisters"]):
        for side in (-1, 1):
            sphere(f"blister{k}", (b["x"], side * (half_width(b["y"]) - 0.02), b["y"]), 1, p.named(b["color"]),
                   scale=(b["w"] / 2, b["out"] + 0.02, b["h"] / 2))

    if SCENE["decals"]:
        decals(SCENE["decals"], p)

    if SCENE["antenna"] is not None:
        antenna(SCENE["antenna"], p)
    for k, door in enumerate(FEATURES["doors"]):
        if door["rails"] == "proud":
            grab_rails(k, door, p)
        elif door["rails"] == "recessed":
            # Upright slots let into the body either side of the door.
            for dx in (-door["w"] / 2 - 0.1, door["w"] / 2 + 0.1):
                slot = rounded_rect(door["x"] + dx - 0.035, door["lo"] + 0.25, door["x"] + dx + 0.035, door["hi"] - 0.45, 0.034)
                for side in (-1, 1):
                    cutter(f"rail slot{k}", slot, on_side(side), 0.05, p.black, p.black, cuts[car_of(door["x"])])

    face = FEATURES["face"]
    if face and face.get("hollow"):
        hollow_cutter(face["hollow"], p, cuts[0])
    if face:
        front_details(face, p, cuts[0])
        for cab in SCENE.get("cabs", []):
            # The same front again, on a tram coupled behind the first: its lamps off, and no number.
            NOSE_AT[0] = cab["x"]
            front_details({**face, "number": None}, p, cuts[cab["car"]])
            NOSE_AT[0] = 0.0

    for k, c in enumerate(FEATURES.get("cutaways", [])):
        cutaway(k, c, p, cuts[c["car"]])

    for shell, collection in zip(shells, cuts):
        WHOLE[shell.name] = shell.data
        if collection.objects:
            cut_out(shell, collection, p.body)
    return shells


# Each car's shell as it was before anything was cut out of it, for laying things on.
WHOLE = {}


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
    me = bpy.data.meshes.new_from_object(shell.evaluated_get(depsgraph), depsgraph=depsgraph)
    shell.modifiers.clear()
    shell.data = me
    skin = BVHTree.FromPolygons(whole.points.tolist(), [whole.corner[a : a + n].tolist() for a, n in zip(whole.start, whole.count)])
    me.normals_split_custom_set([tuple(n) for n in shading_from(whole, Faces(me), skin)])
    check_shading(shell.name, me, skin, paint)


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
    for f in np.nonzero(was < 0)[0]:
        corners = range(cut.start[f], cut.start[f] + cut.count[f])
        points = [Vector(cut.points[cut.corner[c]]) for c in corners]
        middle = sum(points, Vector()) / len(points)
        for c, point in zip(corners, points):
            at, normal, under, _ = skin.find_nearest(point.lerp(middle, 0.05))
            ring = range(whole.start[under], whole.start[under] + whole.count[under])
            weights = poly_3d_calc([Vector(whole.points[whole.corner[k]]) for k in ring], point - normal * (point - at).dot(normal))
            out[c] = np.dot(weights, whole.normals[ring.start : ring.stop])
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


# The furthest a smooth surface's shading turns from its own faces, in degrees: the shells' edges are left sharp from here up (load_shell).
SHADING_TURN = 50
# How many of a shell's faces may be shaded worse than that: where a ledge dies out in the side (the 185's), the skin folds a little.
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


def slab(name, x0, x1, lo, hi, r, proud, place, material, back=LEAF_BACK):
    """A leaf standing `proud` of the surface it's placed on, following its
    curve up the side and reaching `back` behind it: a closed solid, its
    corners rounded, its outer edge chamfered."""
    r = max(0.002, min(r, (x1 - x0) / 2.01, (hi - lo) / 2.01))

    def rows(inset):
        # Up the leaf: round its bottom corners, up its sides, round its top ones.
        a, b, c, d, q = x0 + inset, x1 - inset, lo + inset, hi - inset, max(0.0015, r - inset)
        arc = [(q - q * math.cos(t), q - q * math.sin(t)) for t in (math.radians(90 * i / 8) for i in range(9))]
        out = [(a + dx, b - dx, c + dy) for dy, dx in arc]
        n = max(2, int((hi - lo) / (0.01 if FEATURES["leaf"] else 0.03)))
        out += [(a, b, c + q + (d - c - 2 * q) * i / n) for i in range(1, n)]
        out += [(a + dx, b - dx, d - dy) for dy, dx in reversed(arc)]
        return out

    layers = [(rows(0.0), back), (rows(0.0), -(proud - LEAF_CHAMFER)), (rows(LEAF_CHAMFER), -proud)]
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
    obj.data.set_sharp_from_angle(angle=math.radians(35))
    return link(obj)


def hung_door(k, door, p):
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
    spans = [(door["x"] - half, door["x"] - LEAF_GAP / 2, -1), (door["x"] + LEAF_GAP / 2, door["x"] + half, 1)] if pair else [(door["x"] - half, door["x"] + half, 0)]
    for side in (-1, 1):
        for i, (x0, x1, dirn) in enumerate(spans):
            # Which of the leaf's edges trail (slide away from the opening) and which meet its pair.
            left, right = (trail, meet) if dirn < 0 else (meet, trail) if dirn > 0 else (rubber.get("leading", trail), trail)
            leaf = slab(f"leaf{k}{i}", x0 + left, x1 - right, door["lo"], door["hi"], r, stand, surface(side), p.body, back)
            for x, w in ((x0, left), (x1 - right, right)):
                if w:
                    slab(f"leaf rubber{k}{i}", x, x + w, door["lo"], door["hi"], min(r, w / 2), stand - 0.003, surface(side), p.rubber, back)
            cuts = bpy.data.collections.new(f"leaf cuts{k}{i}")
            bpy.context.scene.collection.children.link(cuts)
            for j, pane in enumerate(FEATURES["panes"]):
                c = sum(q[0] for q in pane) / len(pane)
                if x0 < c < x1:
                    cut_pane(f"leaf pane{k}{i}{j}", pane, surface(side), PANE_DEPTH - stand, p.pane, p.black, cuts)
            if cuts.objects:
                cut = leaf.modifiers.new("cut", "BOOLEAN")
                cut.operation, cut.operand_type, cut.collection = "DIFFERENCE", "COLLECTION", cuts
                cut.solver = "MANIFOLD" if all(closed(o) for o in (leaf, *cuts.objects)) else "EXACT"
                cut.material_mode = "TRANSFER"
            b = door.get("button")
            if b:
                x = door["x"] + (dirn or 1) * b["from"]
                out = surface(side)
                cylinder(f"door button{k}{i}", out((x, b["y"]), -stand), out((x, b["y"]), -stand - 0.008), b["r"], p.steel_bright, vertices=40)
                cylinder(f"door button face{k}{i}", out((x, b["y"]), -stand), out((x, b["y"]), -stand - 0.011), b["r"] * 0.62, p.black, vertices=32)
        if pair:
            # The rubber the pair closes on, just inside their faces.
            slab(f"leaf joint{k}", door["x"] - LEAF_GAP, door["x"] + LEAF_GAP, door["lo"] + 0.004, door["hi"] - 0.004, 0.002, stand - 0.012, surface(side), p.rubber, back)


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


def rounded_rect(x0, y0, x1, y1, r, per=8):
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


def pillar(spec, p):
    """A part of the face standing ahead of it (model/types.ts Face.pillar):
    its front at its own depth by height, its sides back into the face.
    Built in rows up it, so the front follows its own lean."""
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
              (plain, lambda q: place(q, PILLAR_CHAMFER)), (inner, lambda q: place(q, 0.0))]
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
        return (on_pillar(own["front"]), set_in) if own and holds(own["outline"], pts) else (on_front, collection)

    # Windscreens and the gangway door's window, set in gaskets, with wipers.
    for k, screen in enumerate(face["screens"]):
        place, cuts = target(screen)
        cut = cutter_grid if face.get("bowed") else cutter
        cut(f"screen{k}", screen, place, PANE_DEPTH, p.glass, p.rubber if GASKET else p.black, cuts)
        if GASKET:
            gasket(f"screen gasket{k}", screen, place, p.rubber, radius=0.013)
    for k, g in enumerate(face.get("grooves") or []):
        place, cuts = target(g)
        groove(f"face groove{k}", g, place, 0.012, 0.012, p.rubber, cuts)
    if own:
        obj = pillar(own, p)
        if set_in.objects:
            cut = obj.modifiers.new("cut", "BOOLEAN")
            cut.operation, cut.operand_type, cut.collection = "DIFFERENCE", "COLLECTION", set_in
            cut.solver = "MANIFOLD" if all(closed(o) for o in (obj, *set_in.objects)) else "EXACT"
            cut.material_mode = "TRANSFER"
    # Grilles on a flat face: a perforated panel just proud of the paint.
    for k, gr in enumerate(face.get("grilles") or []):
        cover(f"face grille{k}", gr, -0.002, p.face_grille)
    # Recesses cut back into the face (the coupler's, between the skirts).
    for k, r in enumerate(face.get("recesses") or []):
        cutter(f"recess{k}", r["outline"], on_front, r["depth"], p.black, p.black, collection)
    # Wipers on every screen wide enough for one, cut in or laid on.
    for k, w in enumerate(face["wipers"]):
        wiper(k, w["pivot"], w["tip"], -0.006 if face["laidOn"] else PANE_DEPTH, p, w.get("blade"))

    # Lamp clusters: a black recess cut into the body along its normal,
    # holding a chrome reflector with its bulb and a red tail lamp (fitted
    # inside the housing by scene.ts), under a clear cover flush with the
    # surface.
    for k, lamp in enumerate(face["lamps"]):
        housing = offset(lamp, 0.012)
        rim = p.black if face.get("lampRim") == "black" else p.chrome
        tail = p.diffuser if face.get("tailLens") == "clear" else p.tail
        if face.get("lampStyle") == "glazed":
            glazed_lamp(k, lamp, face["lampUnits"][k], p, collection, face.get("glazedTail"))
            continue
        if face.get("lampStyle") == "flush":
            # Flush: a shallow black pocket under one clear cover that
            # follows the surface; behind it a shallow reflector and a
            # round LED cluster, nothing standing proud.
            cutter(f"lamp{k}", housing, on_front_normal, 0.014, p.black, p.black, collection)
            for i, unit in enumerate(face["lampUnits"][k]):
                c, r = (unit["x"], unit["y"]), unit["r"]
                if unit["kind"] == "head":
                    cylinder(f"reflector{k}{i}", on_front_normal(c, 0.0135), on_front_normal(c, 0.009), r, p.chrome)
                    beam(f"beam{k}{i}", c, r, 0.0085, p)
                else:
                    cylinder(f"led cluster{k}{i}", on_front_normal(c, 0.0135), on_front_normal(c, 0.009), r, p.led)
            cover(f"lamp cover{k}", housing, 0.002, p.cover)
            continue
        back = p.named(f"paint:{face['lampBack']}") if face.get("lampBack") else p.metal
        cutter(f"lamp{k}", housing, on_front_normal, 0.07, back, rim, collection)
        for i, unit in enumerate(face["lampUnits"][k]):
            c, r = (unit["x"], unit["y"]), unit["r"]
            head = unit["kind"] == "head"
            if unit["kind"] == "marker":
                # A small white marker: an LED cluster, unlit, behind the cover.
                cylinder(f"marker{k}{i}", on_front_normal(c, 0.068), on_front_normal(c, 0.052), r, p.led)
                continue
            cylinder(f"reflector{k}{i}", on_front_normal(c, 0.068), on_front_normal(c, 0.052), r, p.chrome if head else tail)
            if head:
                beam(f"beam{k}{i}", c, r, 0.051, p)
        cover(f"lamp cover{k}", housing, 0.003, p.cover)

    # Pockets cut back into the face: a coupler's opening between bumper blocks.
    for k, pocket in enumerate(face.get("pockets") or []):
        colour = pocket.get("color")
        inside = p.steel if colour == "steel" else p.named(f"paint:{colour}") if colour else p.recess
        cutter(f"pocket{k}", pocket["outline"], on_front, pocket["depth"], inside, inside, collection)

    # Blocks standing out ahead of the face, ribbed across: anticlimbers.
    for k, block in enumerate(face.get("blocks") or []):
        out = block["outline"]
        front = min(nose_x_clamped(y, z) for z, y in out)
        prism(f"block{k}", out, front - block["depth"], front + 0.15, p.black, bevel=0.012)
        z0, z1, y0, y1 = bounds(out)
        n = block.get("ribs") or 0
        for i in range(n):
            # Each rib a bar across the block's front, a little proud of it.
            yc = y0 + (y1 - y0) * (i + 0.5) / n
            hb = (y1 - y0) / n * 0.28
            box(f"block{k} rib{i}", front - block["depth"] - 0.018, front - block["depth"] + 0.02, z0 + 0.012, z1 - 0.012, yc - hb, yc + hb, p.black, bevel=0.006)

    # The unit number, white on the black panel under a windscreen, or as the class says.
    if face["number"]:
        spec = face["number"]
        number(spec, p)
        if spec.get("both"):
            number({**spec, "at": (-spec["at"][0], spec["at"][1])}, p)

    if face["gangway"] and face["gangwayFrame"]:
        gangway_box(face["gangway"], face["gangwayFrame"], p)
    # The gangway door: its edge as a gap, the rubber surround standing
    # proud round it, hinges down one side, a handle.
    elif face["gangway"]:
        door = face["gangway"]
        groove("gangway door", door, on_front, 0.012, 0.02, p.rubber, collection)
        if face.get("gangwayMount", "surround") == "surround":
            surround = ring_solid("gangway surround", offset(door, 0.2), offset(door, 0.012), on_front, -0.07, 0.02, p.studded)
            bevel = surround.modifiers.new("bevel", "BEVEL")
            bevel.width = 0.02
            bevel.segments = 3
            bevel.limit_method = "ANGLE"
        z0, z1, y0, y1 = bounds(door)
        for y in (y0 + 0.35, y1 - 0.35):
            s = nose_x_clamped(y, z0 + 0.03)
            box("hinge", s - 0.02, s + 0.01, z0 + 0.005, z0 + 0.06, y - 0.06, y + 0.06, p.metal, bevel=0.008)
        hy = (y0 + y1) / 2 - 0.15
        s = nose_x_clamped(hy, z1 - 0.07)
        cylinder("handle", (s - 0.035, z1 - 0.07, hy - 0.09), (s - 0.035, z1 - 0.07, hy + 0.09), 0.012, p.metal)
        cylinder("handle stem", (s - 0.035, z1 - 0.07, hy), (s + 0.005, z1 - 0.07, hy), 0.008, p.metal)


# Every head lamp as built, for the glow round it (studio.glows): its centre, which way it faces, its radius.
HEADS = []


def beam(name, c, r, depth, p):
    """A head lamp lit, as a train in service carries it: a disc of light over the reflector's middle. Only its leading cab's are."""
    if NOSE_AT[0]:
        return
    cylinder(name, on_front_normal(c, depth), on_front_normal(c, depth - 0.003), r * 0.66, p.lit)
    face, inside = on_front_normal(c, 0.0), on_front_normal(c, 0.05)
    HEADS.append((face, (face - inside).normalized(), r))


def glazed_lamp(k, lamp, units, p, collection, tail_lens=None):
    """A lamp under clear glass, as on a Hitachi's nose: a deep dark recess
    cut along the surface's normal, a thin raised lip of body colour round
    its outline, the glass flush with the surface, and behind it a
    honeycomb LED cluster (its emitters each modelled) and a chrome
    headlamp reflector with its lamp."""
    housing = offset(lamp, 0.012)
    cutter(f"lamp{k}", housing, on_front_normal, LAMP_DEPTH, p.recess, p.recess, collection)
    lip = ring_solid(f"lamp lip{k}", offset(housing, LIP_WIDTH), offset(housing, -0.002), on_front_normal, -LIP_RISE, 0.008, p.body)
    bevel = lip.modifiers.new("bevel", "BEVEL")
    bevel.width = 0.003
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    # The joint round the lip, where the lamp's moulding meets the body.
    groove(f"lamp joint{k}", offset(housing, LIP_WIDTH + 0.004), on_front_normal, 0.004, 0.006, p.seam, collection)
    for i, unit in enumerate(units):
        c, r = (unit["x"], unit["y"]), unit["r"]
        if unit["kind"] == "head":
            # The reflector bowl, the lamp in its middle, a dark bezel round it.
            cylinder(f"headlamp bezel{k}{i}", on_front_normal(c, LAMP_DEPTH - 0.002), on_front_normal(c, 0.026), r, p.black)
            cylinder(f"reflector{k}{i}", on_front_normal(c, 0.027), on_front_normal(c, 0.024), r * 0.86, p.chrome)
            beam(f"beam{k}{i}", c, r, 0.0235, p)
        else:
            cylinder(f"led ring{k}{i}", on_front_normal(c, LAMP_DEPTH - 0.002), on_front_normal(c, 0.027), r, p.chrome)
            cylinder(f"led board{k}{i}", on_front_normal(c, 0.03), on_front_normal(c, 0.026), r * 0.93, p.led_board)
            led_dots(f"leds{k}{i}", c, r, 0.026, p.tail if tail_lens == "red" else p.led_dot)
            if tail_lens == "red":
                # The tail's own red lens over its LEDs, just behind the cover.
                cylinder(f"tail lens{k}{i}", on_front_normal(c, 0.016), on_front_normal(c, 0.013), r, p.red_lens)
    cover(f"lamp cover{k}", offset(housing, -0.001), 0.003, p.lamp_glass)


# Glazed lamps: how deep the recess behind the glass is, and the lip round it.
LAMP_DEPTH = 0.06
LIP_WIDTH = 0.014
LIP_RISE = 0.003
# An LED cluster's emitters: a honeycomb, this far apart for a cluster of
# radius 1, each this big; the outer ring this far in from the edge.
LED_PITCH = 0.26
LED_SIZE = 0.075
LED_EDGE = 0.86


def led_dots(name, centre, r, depth, material):
    """The emitters of a round LED cluster, a honeycomb of small domes on
    its board, as one mesh."""
    o = on_front_normal(centre, depth)
    n = (on_front_normal(centre, depth - 0.01) - o).normalized()
    u = n.cross(Vector((0.0, 0.0, 1.0))).normalized()
    v = u.cross(n).normalized()
    pitch, size = LED_PITCH * r, LED_SIZE * r
    verts, faces = [], []
    rows = int(LED_EDGE / LED_PITCH / 0.866) + 1
    for j in range(-rows, rows + 1):
        b = j * pitch * 0.866
        shift = pitch / 2 if j % 2 else 0.0
        for i in range(-rows - 1, rows + 2):
            a = i * pitch + shift
            if math.hypot(a, b) > LED_EDGE * r - size:
                continue
            base = len(verts)
            mid = o + u * a + v * b
            ring = 10
            for q in range(ring):
                t = q / ring * math.tau
                verts.append(mid + (u * math.cos(t) + v * math.sin(t)) * size)
            verts.append(mid + n * size * 0.6)
            for q in range(ring):
                faces.append((base + q, base + (q + 1) % ring, base + ring))
    return link(mesh_from(name, verts, faces, [material]))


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


def gangway_box(door, frame, p):
    """A gangway standing out ahead of the face: the dark frame round the
    door at the front, grey bellows behind it back to the face, the door
    flush in the frame with its seams, hinges and handle."""
    outline = resample_even(frame["outline"], 0.01)
    rake = frame.get("rake") or 0.0
    before = set(bpy.data.objects)
    if rake:
        # Leaning back with a raked face: built upright from its foot, then sheared.
        foot = min(y for _, y in outline)
        face_x = min(nose_x_clamped(y, z) for z, y in outline if y < foot + 0.05)
    else:
        face_x = min(nose_x_clamped(y, z) for z, y in outline)
    front = face_x - frame["depth"]
    # Bellows: folds of rubber from the face forward to the frame; an upright
    # one before a raked face carries on back to where the face meets its top.
    back = face_x if rake else max(nose_x_clamped(y, z) for z, y in outline if y < H["roof"] - 0.3)
    inner = offset(outline, -0.035)
    bellows = p.rubbery(frame["bellows"]) if frame.get("bellows") else p.bellows
    prism("gangway bellows", inner, front + 0.1, back + 0.08, bellows)
    folds = max(3, int((back - front - 0.1) / 0.06))
    for i in range(folds):
        x = front + 0.1 + (back - front - 0.1) * (i + 0.5) / folds
        prism("gangway fold", offset(outline, -0.015), x - 0.012, x + 0.012, bellows, bevel=0.006)
    frame_material = p.rubbery(frame["color"]) if frame.get("color") else p.studded
    prism("gangway frame", outline, front, front + 0.12, frame_material, bevel=0.02)
    # The door, a few millimetres proud of the frame, its edge a dark gap.
    prism("gangway door gap", offset(door, 0.012), front - 0.002, front + 0.05, p.rubber)
    prism("gangway door", door, front - 0.008, front + 0.05, p.gangway_door)
    if frame.get("lower"):
        # Its lower part in another colour, a skin of paint over the door.
        below = clip_below(door, frame["lower"]["to"])
        if len(below) >= 3:
            prism("gangway door lower", below, front - 0.0088, front - 0.0078, p.named(f"paint:{frame['lower']['color']}"))
    z0, z1, y0, y1 = bounds(door)
    for f in frame["seams"]:
        z = z0 + (z1 - z0) * f
        box("gangway seam", front - 0.0095, front - 0.007, z - 0.004, z + 0.004, y0 + 0.04, y1 - 0.04, p.seam, bevel=0.001)
    for y in (y0 + 0.35, y1 - 0.35):
        box("hinge", front - 0.03, front, z0 + 0.005, z0 + 0.06, y - 0.06, y + 0.06, p.metal, bevel=0.008)
    if rake:
        for obj in set(bpy.data.objects) - before:
            for v in obj.data.vertices:
                v.co.x += rake * (v.co.z + obj.location.z - foot)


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


def cover(name, outline, t, material, rings=10):
    """A thin sheet filling an outline on the face, `t` metres in from the
    surface: rings of the outline shrinking to its middle, so it follows
    the surface's curve."""
    cz = sum(q[0] for q in outline) / len(outline)
    cy = sum(q[1] for q in outline) / len(outline)
    n = len(outline)
    verts, faces = [], []
    for k in range(rings):
        f = 1 - k / rings
        verts.extend(on_front_normal((cz + (q[0] - cz) * f, cy + (q[1] - cy) * f), t) for q in outline)
    verts.append(on_front_normal((cz, cy), t))
    for k in range(rings - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    centre = len(verts) - 1
    last = (rings - 1) * n
    for i in range(n):
        faces.append((last + i, last + (i + 1) % n, centre))
    return link(mesh_from(name, verts, faces, [material]))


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


def wiper(k, pivot, tip, glass, p, blade=None):
    """A parked wiper from pivot to tip on the glass, which lies `glass`
    metres in from the surface: arm, blade and the pivot's boss. The blade
    lies along the arm unless it's given."""
    length = math.hypot(tip[0] - pivot[0], tip[1] - pivot[1])
    lo = (pivot[0] + (tip[0] - pivot[0]) * 0.12 / length, pivot[1] + (tip[1] - pivot[1]) * 0.12 / length)
    if blade:
        lo, tip_of_blade = blade
    else:
        tip_of_blade = tip
    # Arm and blade follow the glass's curve: each built through points
    # set off the surface along its normal, so they never cut into it.
    conforming(f"wiper arm{k}", pivot, tip, glass - 0.022, glass - 0.016, 0.008, p.metal)
    conforming(f"wiper blade{k}", lo, tip_of_blade, glass - 0.009, glass - 0.009, 0.006, p.rubber)
    cylinder(f"wiper pivot{k}", on_front_normal(pivot, glass - 0.03), on_front_normal(pivot, glass - 0.002), 0.02, p.metal,
             vertices=16)


def conforming(name, a, b, ta, tb, radius, material, steps=24):
    """A rod from face point a to b, held off the surface by ta..tb (negative is outward)."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(steps)
    for i in range(steps + 1):
        t = i / steps
        q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        v = on_front_normal(q, ta + (tb - ta) * t)
        spline.points[i].co = (v.x, v.y, v.z, 1)
    curve.materials.append(material)
    return link(bpy.data.objects.new(name, curve))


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
        box("electrical head", x - 0.3, x - 0.06, -0.17, 0.17, y - h - 0.17, y - h + 0.01, p.coupler, bevel=0.05)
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
