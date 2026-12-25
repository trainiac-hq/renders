"""Whether the checker (validate/assembly.py) is right. It makes a little car that's right in
every way, and the checker must have nothing to say of it. Then it breaks it one way at a
time, and the checker must see each.

    Blender -b --factory-startup --python validate/assembly_test.py            all of them
    TEST_ONLY=pipe Blender -b --factory-startup --python validate/assembly_test.py   those with "pipe" in their names

The car is a box (car0) 4 m long from x = 0, its sides at y = +-1.2, from 0.3 to 2.7 m up. On
each side: a panel let on with a lamp in a hole (a rim, a glass and a dish), screws round it,
a pipe between two brackets under the floor, a handrail on two feet, and a box on the roof.
Every part stops 0.4 mm short of what it's on, as the pipeline's do.

When somebody sees something wrong in a train that the checker didn't say, add it here first."""

import math
import os
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import assembly  # noqa: E402

GAP = 0.0004
HALF = 1.2
LAMP = (0.62, 1.05, 0.12)  # on each side: x along, z up, and its radius


def add(name, bm, kind, **more):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o["kind"] = kind
    for k, v in more.items():
        o[k.replace("_", " ")] = v
    return o


def box(x0, x1, y0, y1, z0, z1, bm=None):
    bm = bm or bmesh.new()
    m = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1))
    bmesh.ops.create_cube(bm, size=1, matrix=m)
    return bm


def tube(a, b, r, n=32, bm=None):
    """A closed cylinder from a to b."""
    bm = bm or bmesh.new()
    a, b = Vector(a), Vector(b)
    d = b - a
    rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=d.length, matrix=Matrix.Translation((a + b) / 2) @ rot)
    return bm


def bent(points, r, n=24, bm=None):
    """A pipe along points, one solid: a ring of corners at each point, square to the way it goes there, and the ends closed."""
    bm = bm or bmesh.new()
    P = [Vector(p) for p in points]
    # It lies in one plane: each ring is square to that plane's normal and stretched across the bend in the plane.
    normal = next(((P[k + 1] - P[k]).cross(P[k + 2] - P[k + 1]) for k in range(len(P) - 2) if (P[k + 1] - P[k]).cross(P[k + 2] - P[k + 1]).length > 1e-9), (P[1] - P[0]).orthogonal()).normalized()
    rows = []
    for k, p in enumerate(P):
        a = (P[k] - P[k - 1]).normalized() if k else None
        b = (P[k + 1] - P[k]).normalized() if k + 1 < len(P) else None
        way = (a + b).normalized() if a and b else a or b
        # A mitre: the ring is stretched where it turns, so that the pipe's as thick all along.
        stretch = 1 / max(0.2, a.dot(way)) if a and b else 1.0
        side = way.cross(normal).normalized()
        rows.append([bm.verts.new(p + side * (r * stretch * math.cos(t)) + normal * (r * math.sin(t))) for t in (math.tau * i / n for i in range(n))])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    return bm


def ring(y, x, z, r_out, r_in, depth, n=64, bm=None):
    """A ring standing out of a side at y (towards the outside), around (x, z)."""
    bm = bm or bmesh.new()
    s = 1 if y > 0 else -1
    rows = []
    for r, d in ((r_out, 0), (r_out, depth), (r_in, depth), (r_in, 0)):
        rows.append([bm.verts.new((x + r * math.cos(t), y + s * d, z + r * math.sin(t))) for t in (math.tau * i / n for i in range(n))])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    return bm


def disc(y0, y1, x, z, r, n=64, bm=None):
    bm = bm or bmesh.new()
    a = [bm.verts.new((x + r * math.cos(t), y0, z + r * math.sin(t))) for t in (math.tau * i / n for i in range(n))]
    b = [bm.verts.new((q.co.x, y1, q.co.z)) for q in a]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    return bm


def plate(y0, y1, outer, hole=None):
    """A flat plate on a side, its outline (x, z), with a hole in it, as one solid."""
    from mathutils.geometry import delaunay_2d_cdt
    pts = [Vector(p) for p in outer] + [Vector(p) for p in hole or []]
    n = len(outer)
    edges = [(i, (i + 1) % n) for i in range(n)] + [(n + i, n + (i + 1) % len(hole)) for i in range(len(hole or []))]
    v, _, f, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-6)
    bm = bmesh.new()

    def inside(poly, p):
        c, j = False, len(poly) - 1
        for i in range(len(poly)):
            (xi, yi), (xj, yj) = poly[i], poly[j]
            if (yi > p[1]) != (yj > p[1]) and p[0] < (xj - xi) * (p[1] - yi) / (yj - yi) + xi:
                c = not c
            j = i
        return c

    keep = [q for q in f if inside(outer, np.mean([v[i][:] for i in q], 0)) and not (hole and inside(hole, np.mean([v[i][:] for i in q], 0)))]
    a = [bm.verts.new((p[0], y0, p[1])) for p in v]
    b = [bm.verts.new((p[0], y1, p[1])) for p in v]
    count = {}
    for q in keep:
        bm.faces.new([a[i] for i in q])
        bm.faces.new([b[i] for i in reversed(q)])
        for i, j in zip(q, q[1:] + q[:1]):
            count[(i, j)] = 1
    for i, j in list(count):
        if (j, i) not in count:
            bm.faces.new((a[j], a[i], b[i], b[j]))
    # Corners that nothing uses.
    bmesh.ops.delete(bm, geom=[q for q in bm.verts if not q.link_faces], context="VERTS")
    return bm


def lamp_hole(r=LAMP[2], n=64):
    return [(LAMP[0] + r * math.cos(math.tau * i / n), LAMP[1] + r * math.sin(math.tau * i / n)) for i in range(n)]


def panel_outline(x0=0.2, x1=1.4, z0=0.6, z1=1.6):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def both(fn):
    for s, end in ((1, ""), (-1, ".far")):
        fn(s, end)


def side_y(s, out):
    """From HALF + GAP outwards by `out`, on side s: (y0, y1) in order."""
    a, b = s * (HALF + GAP), s * (HALF + GAP + out)
    return (a, b) if a < b else (b, a)


def make():
    """A car with nothing wrong with it."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    add("car0", box(0.0, 4.0, -HALF, HALF, 0.3, 2.7), "frame")

    def one(s, e):
        add("panel" + e, plate(*side_y(s, 0.02), panel_outline(), lamp_hole()), "panel")
        y0 = s * (HALF + GAP)
        add("lamp rim" + e, ring(y0, LAMP[0], LAMP[1], LAMP[2] - 0.002, LAMP[2] - 0.03, 0.03), "seal")
        add("lamp glass" + e, disc(*sorted((s * (HALF + 0.004), s * (HALF + 0.008))), LAMP[0], LAMP[1], LAMP[2] - 0.031), "glass")
        bm = bmesh.new()
        for a in range(8):
            disc(*sorted((s * (HALF - 0.002), s * (HALF + 0.03))), LAMP[0] + (LAMP[2] + 0.05) * math.cos(a * math.tau / 8), LAMP[1] + (LAMP[2] + 0.05) * math.sin(a * math.tau / 8), 0.006, n=20, bm=bm)
        add("screws" + e, bm, "screw")
        # Under the floor: two brackets, and a pipe between them.
        for k, x in enumerate((1.0, 3.0)):
            add(f"pipe bracket {k}" + e, box(x - 0.03, x + 0.03, *sorted((s * 0.9, s * 1.0)), 0.18, 0.3 - GAP), "under")
        add("pipe" + e, tube((1.03 + GAP, s * 0.95, 0.22), (2.97 - GAP, s * 0.95, 0.22), 0.02), "rod")
        # A handrail on two feet.
        for k, x in enumerate((2.2, 2.8)):
            add(f"handrail foot {k}" + e, box(x - 0.015, x + 0.015, *side_y(s, 0.06), 1.48, 1.52), "trim")
        add("handrail" + e, tube((2.2, s * (HALF + GAP + 0.06 + GAP + 0.015), 1.5), (2.8, s * (HALF + GAP + 0.06 + GAP + 0.015), 1.5), 0.015), "rod")
        # A grab rail bent from one piece, its legs into the side.
        y_in, y_out = s * (HALF + GAP), s * (HALF + 0.05)
        add("grab rail" + e, bent([(3.2, y_in, 2.0), (3.2, y_out, 2.0), (3.6, y_out, 2.0), (3.6, y_in, 2.0)], 0.012), "rod")
        # A box on the roof.
        add("roof box" + e, box(1.0, 2.0, *sorted((s * 0.2, s * 0.8)), 2.7 + GAP, 2.9), "roof")

    both(one)


def look(only=None):
    bpy.context.view_layer.update()
    return assembly.run(assembly.gather(list(bpy.data.objects)), only)[0]


def ob(name):
    return bpy.data.objects[name]


def edit(name, how):
    bm = bmesh.new()
    bm.from_mesh(ob(name).data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    how(bm)
    bm.to_mesh(ob(name).data)
    bm.free()
    ob(name).data.update()


def replace(name, bm, **more):
    kind = ob(name)["kind"]
    bpy.data.objects.remove(ob(name), do_unlink=True)
    return add(name, bm, kind, **more)


def strip(x0, x1, y, z0, z1):
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1))])
    return bm


BREAK = []


def broken(want, name):
    def keep(fn):
        BREAK.append((name, want, fn))
        return fn
    return keep


# What Ali saw in our renders, 7 December 2026.
broken("clips", "a black line goes over the lights (Ali: this black horizontal line goes OVER the lights)")(lambda: both(lambda s, e: add("black line" + e, box(0.3, 1.3, *side_y(s, 0.04), LAMP[1] - 0.01, LAMP[1] + 0.01), "trim")))
broken("open", "the same line, drawn as a sheet with no thickness")(lambda: both(lambda s, e: add("black line" + e, strip(0.3, 1.3, s * (HALF + 0.05), LAMP[1] - 0.01, LAMP[1] + 0.01), "trim")))
broken("clips", "an old body under the new one goes through the lamp (Ali: the headlights are clipping)")(lambda: add("car0.001", box(0.4, 0.9, -HALF - 0.015, HALF + 0.015, 0.9, 1.2), "frame"))
broken("clips", "a lamp's glass is wider than its rim (impossible shapes)")(lambda: both(lambda s, e: replace("lamp glass" + e, disc(*sorted((s * (HALF + 0.004), s * (HALF + 0.008))), LAMP[0], LAMP[1], LAMP[2] + 0.01))))
# Going through each other.
broken("clips", "a lamp is 5 mm too far along")(lambda: setattr(ob("lamp rim").location, "x", 0.005))
broken("clips", "a panel is let 1 cm into the body")(lambda: setattr(ob("panel").location, "y", -0.01))
broken("same", "a part is there twice")(lambda: bpy.context.scene.collection.objects.link(ob("roof box").copy()))
broken("clips", "a part is wholly inside another")(lambda: both(lambda s, e: add("lost nut" + e, box(1.4, 1.5, *sorted((s * 0.4, s * 0.5)), 2.75, 2.8), "trim")))
broken("clips", "a sheet goes through a solid")(lambda: both(lambda s, e: add("fin" + e, strip(1.2, 1.8, s * 0.5, 2.6, 3.0), "roof")))
broken("clips", "a pipe runs through its bracket")(lambda: both(lambda s, e: replace("pipe" + e, tube((0.9, s * 0.95, 0.22), (3.1, s * 0.95, 0.22), 0.02))))
broken("clips", "a roof box sinks 2 cm into the roof")(lambda: [setattr(ob("roof box" + e).location, "z", -0.02) for e in ("", ".far")])
broken("itself", "a part's pieces go through each other")(lambda: both(lambda s, e: edit("screws" + e, lambda bm: disc(*sorted((s * (HALF - 0.002), s * (HALF + 0.03))), LAMP[0] + LAMP[2] + 0.05 + 0.004, LAMP[1], 0.006, n=20, bm=bm) and None)))
broken("same", "a plate is sunk into a panel, its face in the panel's face")(lambda: both(lambda s, e: add("badge" + e, box(1.0, 1.2, *sorted((s * (HALF + GAP + 0.016), s * (HALF + GAP + 0.02))), 1.3, 1.4), "trim")))
broken("same", "a sheet lies exactly on a panel")(lambda: both(lambda s, e: add("transfer" + e, strip(1.0, 1.2, s * (HALF + GAP + 0.02), 1.3, 1.4), "decal")))
# Not being solid.
broken("open", "a panel has a face missing")(lambda: edit("panel", lambda bm: bmesh.ops.delete(bm, geom=[next(q for q in bm.faces if q.normal.y > 0.9)], context="FACES")))
broken("open", "a panel is inside out")(lambda: edit("panel", lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces)))
broken("open", "one face of a part is inside out")(lambda: edit("roof box", lambda bm: bmesh.ops.reverse_faces(bm, faces=[bm.faces[0]])))
# Holding on.
broken("floats", "a bolt's in the air")(lambda: both(lambda s, e: add("bolt" + e, disc(*sorted((s * 1.3, s * 1.32)), 2.0, 2.0, 0.01), "screw")))
broken("floats", "a roof box stands 2 cm off the roof")(lambda: [setattr(ob("roof box" + e).location, "z", 0.02) for e in ("", ".far")])
broken("floats", "a pipe's brackets have gone")(lambda: [bpy.data.objects.remove(ob(f"pipe bracket {k}" + e), do_unlink=True) for k in (0, 1) for e in ("", ".far")])
broken("floats", "two parts hold each other, and nothing holds them")(lambda: both(lambda s, e: (add("rail" + e, box(3.2, 3.6, *sorted((s * 1.30, s * 1.32)), 2.0, 2.02), "trim"), add("rail end" + e, box(3.2, 3.22, *sorted((s * 1.3204, s * 1.34)), 2.0, 2.02), "trim"))))
broken("floats", "one of a part's pieces has come away")(lambda: both(lambda s, e: edit("roof box" + e, lambda bm: box(3.0, 3.1, *sorted((s * 0.2, s * 0.3)), 3.0, 3.1, bm=bm) and None)))
# Lines that end nowhere.
broken("ends", "a pipe stops short of its bracket")(lambda: both(lambda s, e: replace("pipe" + e, tube((1.03 + GAP, s * 0.95, 0.22), (2.5, s * 0.95, 0.22), 0.02))))
broken("ends", "a grab rail's legs stop short of the side")(lambda: both(lambda s, e: replace("grab rail" + e, bent([(3.2, s * (HALF + 0.02), 2.0), (3.2, s * (HALF + 0.05), 2.0), (3.6, s * (HALF + 0.05), 2.0), (3.6, s * (HALF + 0.02), 2.0)], 0.012))))
broken("ends", "a handrail runs on past its foot")(lambda: both(lambda s, e: replace("handrail" + e, tube((2.2, s * (HALF + GAP + 0.06 + GAP + 0.015), 1.5), (3.2, s * (HALF + GAP + 0.06 + GAP + 0.015), 1.5), 0.015))))
broken("ends", "a cable hangs from the roof box and goes nowhere")(lambda: both(lambda s, e: add("cable" + e, tube((2.0 + GAP, s * 0.5, 2.8), (2.6, s * 0.5, 2.8), 0.008), "rod")))
# How it looks.
broken("jagged", "the edge of a panel is like a saw")(lambda: both(lambda s, e: replace("panel" + e, plate(*side_y(s, 0.02), [(0.2, 0.6), (1.4, 0.6), (1.4, 1.6)] + [q for i in range(30) for q in ((1.4 - 0.04 * (i + 0.5), 1.588), (1.4 - 0.04 * (i + 1), 1.6))], lamp_hole()))))
broken("jagged", "a round lamp has only ten sides")(lambda: both(lambda s, e: (replace("panel" + e, plate(*side_y(s, 0.02), panel_outline(), lamp_hole(n=10))), replace("lamp rim" + e, ring(s * (HALF + GAP), LAMP[0], LAMP[1], LAMP[2] - 0.002, LAMP[2] - 0.03, 0.03, n=10)), replace("lamp glass" + e, disc(*sorted((s * (HALF + 0.004), s * (HALF + 0.008))), LAMP[0], LAMP[1], LAMP[2] - 0.031, n=10)))))
broken("sides", "a roof box is on one side only")(lambda: bpy.data.objects.remove(ob("roof box.far"), do_unlink=True))
broken("sides", "one side's pipe is 5 cm lower")(lambda: replace("pipe.far", tube((1.03 + GAP, -0.95, 0.19), (2.97 - GAP, -0.95, 0.19), 0.02)) and replace("pipe bracket 0.far", box(0.97, 1.03, -1.0, -0.9, 0.13, 0.3 - GAP)) and replace("pipe bracket 1.far", box(2.97, 3.03, -1.0, -0.9, 0.13, 0.3 - GAP)))

# What isn't wrong, so that nothing must be said of it.
FINE = [
    ("as it is", lambda: None),
    ("two parts that touch, face to face", lambda: both(lambda s, e: add("pad" + e, box(1.6, 1.8, *side_y(s, 0.004), 2.2, 2.3), "trim"))),
    ("something hidden goes through everything", lambda: setattr(add("ghost", box(-0.5, 1.0, -1, 1, 1, 2), "trim"), "hide_render", True)),
    ("screws go into a panel", lambda: both(lambda s, e: add("more screws" + e, disc(*sorted((s * (HALF - 0.002), s * (HALF + 0.03))), 1.3, 1.5, 0.006, n=20), "screw"))),
    ("a pipe bends down to its bracket", lambda: both(lambda s, e: (replace("pipe bracket 1" + e, box(2.97, 3.03, *sorted((s * 0.9, s * 1.0)), 0.06, 0.3 - GAP)), replace("pipe" + e, bent([(1.03 + GAP, s * 0.95, 0.22), (2.0, s * 0.95, 0.22), (2.2, s * 0.95, 0.10), (2.97 - GAP, s * 0.95, 0.10)], 0.02))))),
    ("an aerial's top meets nothing, and says so", lambda: both(lambda s, e: add("aerial" + e, tube((1.5, s * 0.5, 2.9 + GAP), (1.5, s * 0.5, 3.3), 0.006), "rod", free_end=True))),
    ("a hexagonal nut has six corners", lambda: both(lambda s, e: add("hex nut" + e, disc(*side_y(s, 0.01), 3.5, 2.0, 0.01, n=6), "trim"))),
]


def main():
    only = os.environ.get("TEST_ONLY", "")
    good = wrong = 0
    for name, fn in FINE:
        if only and only not in name:
            continue
        make()
        try:
            fn()
            bad = look()
        except Exception:
            traceback.print_exc()
            bad = [("crash", "it crashed", ())]
        ok = not bad
        good, wrong = good + ok, wrong + (not ok)
        print(f"{'ok   ' if ok else 'WRONG'} fine: {name}" + ("" if ok else ": it said " + "; ".join(f"{b[0]} ({b[1]})" for b in bad[:4])))
    for name, want, fn in BREAK:
        if only and only not in name:
            continue
        make()
        try:
            fn()
            bad = look()
        except Exception:
            traceback.print_exc()
            bad = [("crash", "it crashed", ())]
        ok = any(b[0] == want for b in bad)
        good, wrong = good + ok, wrong + (not ok)
        also = sorted({b[0] for b in bad} - {want})
        print(f"{'ok   ' if ok else 'WRONG'} {want}: {name}" + (f" (and {', '.join(also)})" if ok and also else "") + ("" if ok else ": it said " + ("; ".join(f"{b[0]} ({b[1]})" for b in bad[:4]) or "nothing")))
    print(f"CHECKER {good} right, {wrong} wrong")
    if wrong:
        sys.exit(1)


main()
