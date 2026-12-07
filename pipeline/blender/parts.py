"""Fittings a class places one by one (model/types.ts Part): steps, sole
bars, handrails, equipment cases, lamps on brackets; and the valance under a
cab's face."""

import functools
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from body import WHOLE, box, car_of, cylinder, link, mesh_from, rows_of
from gear import rounded as corners
from common import FEATURES, H, SCENE, nose_x_clamped, report
from materials import emissive


def material(p, colour):
    named = {"under": p.under, "black": p.black, "rubber": p.rubber, "metal": p.metal, "bright": p.steel_bright, "glass": p.glass, "body": p.body, "steel": p.steel, "clear": p.cover}
    if colour == "lit":
        return lit()
    if colour in named:
        return named[colour]
    return p.named(colour if colour.startswith("matte:") else f"paint:{colour}")


@functools.cache
def lit():
    """A strip of white light, switched on."""
    return emissive("lit strip", (0.93, 0.96, 1.0, 1), 1.1)


def rod(name, points, radius, mat):
    """A pipe along points, its bends rounded."""
    out = []
    pts = [Vector(q) for q in points]
    for i, c in enumerate(pts):
        if i in (0, len(pts) - 1):
            out.append(c)
            continue
        a, b = pts[i - 1] - c, pts[i + 1] - c
        d = min(radius * 2.5, a.length / 2.2, b.length / 2.2)
        s, e = c + a.normalized() * d, c + b.normalized() * d
        for k in range(7):
            t = k / 6
            out.append(s * (1 - t) ** 2 + c * 2 * t * (1 - t) + e * t * t)
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(out) - 1)
    for sp, v in zip(spline.points, out):
        sp.co = (v.x, v.y, v.z, 1)
    curve.materials.append(mat)
    return link(bpy.data.objects.new(name, curve))


def solid(name, pts, axis, a, b, mat, radius=0.0, bevel=0.0):
    """An outline carried along one axis (model/types.ts Part, `prism`), its axes the class data's own: x, y up, z across."""
    line = [(q.x, q.y) for q in corners(pts, radius)] if radius else [tuple(q) for q in pts]
    at = {"x": lambda q, t: Vector((t, q[0], q[1])), "y": lambda q, t: Vector((q[0], q[1], t)), "z": lambda q, t: Vector((q[0], t, q[1]))}[axis]
    n = len(line)
    verts = [at(q, t) for t in (a, b) for q in line]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    obj = link(mesh_from(name, verts, faces, [mat]))
    obj.data.set_sharp_from_angle(angle=math.radians(35))
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method, mod.angle_limit, mod.harden_normals = bevel, 2, "ANGLE", math.radians(35), True
    return obj


def stretched(name, pts, mat, bevel=0.0):
    """The solid stretched round some points (model/types.ts Part, `hull`)."""
    bm = bmesh.new()
    for q in pts:
        bm.verts.new(q)
    got = bmesh.ops.convex_hull(bm, input=bm.verts)
    inside = {v for v in got["geom_interior"] if isinstance(v, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(inside), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obj = link(bpy.data.objects.new(name, me))
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method, mod.angle_limit, mod.harden_normals = bevel, 2, "ANGLE", math.radians(20), True
    return obj


@functools.cache
def skin(car):
    """A car's shell, for laying things on."""
    me = WHOLE[SCENE["cars"][car]["mesh"]]
    return BVHTree.FromPolygons([v.co[:] for v in me.vertices], [f.vertices[:] for f in me.polygons])


def sheet(name, pts, side, out, mat, radius=0.0, columns=14, deep=0.02):
    """A panel lying on the car's skin (model/types.ts Part, `sheet`), in rows up it, each from edge to edge."""
    line = [(q.x, q.y) for q in corners(pts, radius)] if radius else [tuple(q) for q in pts]
    rows = rows_of(line)
    tree = skin(car_of(sum(x for x, _ in line) / len(line)))

    def lay(x, y, t):
        hit, normal, _, _ = tree.ray_cast(Vector((x, side * 3, y)), Vector((0, -side, 0)))
        if hit is None:
            raise ValueError(f"{name}: there's no skin to lie on at {x:.3f} m back, {y:.3f} m up")
        return hit + normal * t

    verts = [lay(a + (b - a) * k / columns, y, out) for a, b, y in rows for k in range(columns + 1)]
    w = columns + 1
    faces = [(i * w + k, i * w + k + 1, (i + 1) * w + k + 1, (i + 1) * w + k) for i in range(len(rows) - 1) for k in range(columns)]
    ring = list(range(w)) + [i * w + columns for i in range(1, len(rows))] + [(len(rows) - 1) * w + k for k in reversed(range(columns))] + [i * w for i in reversed(range(1, len(rows) - 1))]
    foot = len(verts)
    verts += [verts[i] - Vector((0, side * deep, 0)) for i in ring]
    n = len(ring)
    faces += [(ring[j], ring[(j + 1) % n], foot + (j + 1) % n, foot + j) for j in range(n)]
    obj = link(mesh_from(name, verts, faces, [mat]))
    obj.data.set_sharp_from_angle(angle=math.radians(35))
    return obj


def fittings(p):
    for k, part in enumerate(SCENE.get("parts") or []):
        mat = material(p, part["color"])
        want = part.get("sides", "both")
        # The near side, the one the hero view sees, is negative across.
        signs = {"both": (-1, 1), "near": (-1,), "far": (1,), "across": (0,)}[want]
        for s in signs:
            if "box" in part:
                x0, x1, y0, y1, z0, z1 = part["box"]
                lo, hi = (-z1, z1) if s == 0 else sorted((s * z0, s * z1))
                box(f"part{k}", x0, x1, lo, hi, y0, y1, mat, bevel=part.get("bevel", 0.012))
            elif "hull" in part:
                stretched(f"part{k}", [(x, (s or 1) * z, y) for x, y, z in part["hull"]], mat, part.get("bevel", 0.0))
            elif "prism" in part:
                # Mirrored across where it's on the far side: in its outline, or in its ends when it runs across.
                g = s or 1
                axis, lo, hi = part["axis"], part["from"], part["to"]
                flat = {"x": lambda q: (g * q[0], q[1]), "y": lambda q: (q[0], g * q[1]), "z": lambda q: (q[0], q[1])}[axis]
                ends = (lo, hi) if axis != "z" else sorted((g * lo, g * hi))
                solid(f"part{k}", [flat(q) for q in part["prism"]], axis, *ends, mat, part.get("radius", 0.0), part.get("bevel", 0.008))
            elif "sheet" in part:
                sheet(f"part{k}", part["sheet"], s, part["out"], mat, part.get("radius", 0.0))
            elif "rod" in part:
                rod(f"part{k}", [(x, (s or 1) * z, y) for x, y, z in part["rod"]], part["r"], mat)
            else:
                x, y, z = part["disc"]
                z = (s or 1) * z
                a = Vector((x, z, y))
                out = Vector((-part["depth"], 0, 0)) if part["faces"] == "front" else Vector((0, math.copysign(part["depth"], z), 0))
                cylinder(f"part{k}", a, a + out, part["r"], mat, vertices=40)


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


def rounded(points, steps=10):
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
    each side of the coupler, its top sloping in to the face above it."""
    v = FEATURES["face"].get("valance")
    if not v:
        return
    mat = material(p, v["color"])
    n = 60
    plan = even(rounded(v["plan"]), n)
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
        obj = mesh_from("valance", verts, faces, [mat])
        obj.data.set_sharp_from_angle(angle=math.radians(38))
        link(obj)
        if v.get("outline"):
            front = min(x for x, _ in plan)
            keep = solid("valance outline", [(s * z, y) for z, y in v["outline"]], "x", front - 0.4, back + 0.4, mat, v.get("radius", 0.0))
            keep.hide_render = True
            keep.display_type = "WIRE"
            cut = obj.modifiers.new("outline", "BOOLEAN")
            cut.operation, cut.object, cut.solver = "INTERSECT", keep, "EXACT"
        rb = v.get("ribs")
        if rb:
            front = min(x for x, z in plan if rb["inner"] <= z <= rb["outer"])
            z0, z1 = sorted((s * rb["inner"], s * rb["outer"]))
            box("anticlimber", front - rb["depth"], front + 0.12, z0, z1, rb["lo"], rb["hi"], mat, bevel=0.008)
            pitch = (rb["hi"] - rb["lo"]) / rb["count"]
            for i in range(rb["count"]):
                y = rb["lo"] + pitch * (i + 0.5)
                box("anticlimber rib", front - rb["depth"] - 0.024, front, z0 + 0.004, z1 - 0.004, y - pitch * 0.24, y + pitch * 0.24, mat, bevel=0.007)
    report("valance", "under the cab", True, f"{lo:.2f}-{hi:.2f} m up, its front at {plan[0][0]:.3f} m and its side back to {back:.2f} m")


def _at(y):
    """How far out the nose reaches at a height, on the grid it's given on."""
    nose = FEATURES["nose"]
    j = int((y - nose["y0"]) / nose["step"])
    row = nose["x"][j * nose["nz"]:(j + 1) * nose["nz"]]
    return [nose["z0"] + i * nose["step"] for i, x in enumerate(row) if x is not None]


def build(p):
    """Builds the fittings. Returns those that hang below the floor, for the lights (studio.lights)."""
    before = set(bpy.data.objects)
    fittings(p)
    valance(p)
    bpy.context.view_layer.update()
    made = [o for o in bpy.data.objects if o not in before]
    return [o for o in made if max((o.matrix_world @ Vector(c)).z for c in o.bound_box) < H["bottom"] + 0.12]
