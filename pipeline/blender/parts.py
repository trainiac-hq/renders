"""Fittings a class places one by one (model/types.ts Part): steps, sole
bars, handrails, equipment cases, lamps on brackets; and the valance under a
cab's face."""

import functools
import math

import bpy
from mathutils import Vector

import fitted
from body import WHOLE, cut_out, link, mesh_from, on_skin, rows_of
from common import FEATURES, H, SCENE, nose_x_clamped, report
from materials import emissive
from shapes import CLEAR, bar, bent, block, carried, lofted, plate, ring, rounded as rounded_line, rounded_bar, stretched
from solid import weld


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


def prism(name, pts, axis, a, b, mat, radius=0.0, ease=0.0):
    """An outline carried along one axis (model/types.ts Part, `prism`), its axes the class data's own: x, y up, z across."""
    line = rounded_line(pts, radius) if radius else [tuple(q) for q in pts]
    at = {"x": lambda q, t: (t, q[0], q[1]), "y": lambda q, t: (q[0], q[1], t), "z": lambda q, t: (q[0], t, q[1])}[axis]
    return carried(name, [[at(q, t) for q in line] for t in (a, b)], mat, ease)


def sheet(name, pts, side, out, mat, radius=0.0, columns=14):
    """A panel lying on the car's skin (model/types.ts Part, `sheet`), in rows up it, each from edge to edge."""
    line = rounded_line(pts, radius) if radius else [tuple(q) for q in pts]
    rows = [[(a + (b - a) * k / columns, y) for k in range(columns + 1)] for a, b, y in rows_of(line, 0.04)]
    return plate(name, lambda _: rows, on_skin(side), -out, -CLEAR, mat)


def looped(name, path, radius, mat, sides=16):
    """A rod that comes round to where it started, as a gasket round a window does."""
    pts = [Vector(q) for q in path[:-1]]
    faces = sum((a.cross(b) for a, b in zip(pts, pts[1:] + pts[:1])), Vector()).normalized()
    loops = []
    for before, at, after in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        along = (after - before).normalized()
        out = (faces - along * faces.dot(along)).normalized()
        up = along.cross(out)
        loops.append([at + (out * math.cos(t) + up * math.sin(t)) * radius for t in (math.tau * k / sides for k in range(sides))])
    return ring(name, loops, mat)


def smoothed(line, corners, n):
    """A closed outline through the places of another, with as many between each two, curved but for its corners."""
    out = []
    for k, (a, b) in enumerate(zip(line, line[1:] + line[:1])):
        before = a if k in corners else line[k - 1]
        after = b if (k + 1) % len(line) in corners else line[(k + 2) % len(line)]
        p0, p1, p2, p3 = (Vector(q) for q in (before, a, b, after))
        out += [0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3) for t in (j / n for j in range(n))]
    return out


def stepped(name, run, g, mat):
    """Thin prisms one beside the next, each a little narrower than the last, as the rounded edge that they're drawn as steps of."""
    run = run if run[0]["from"] < run[1]["from"] else run[::-1]
    outlines = [[(g * a, b) for a, b in q["prism"]] for q in run]
    xs = [run[0]["from"], *((q["from"] + q["to"]) / 2 for q in run), run[-1]["to"]]
    corners = set()
    for line in outlines:
        for k in range(len(line)):
            a, c, b = Vector(line[k - 1]), Vector(line[k]), Vector(line[(k + 1) % len(line)])
            if (c - a).length > 1e-6 and (b - c).length > 1e-6 and (c - a).angle(b - c) > math.radians(30):
                corners.add(k)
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


def fittings(p):
    """The fittings of a class's own. Gives them back."""
    made, parts, done = [], SCENE.get("parts") or [], 0
    for k, part in enumerate(parts):
        if k < done:
            continue
        mat, name = material(p, part["color"]), f"part{k}"
        want = part.get("sides", "both")
        n = stairs(parts, k)
        if n > 1:
            # Steps of something round: drawn as that.
            for s in {"both": (-1, 1), "near": (-1,), "far": (1,), "across": (0,)}[want]:
                obj = stepped(name, parts[k : k + n], s or 1, mat)
                obj["one side"] = want in ("near", "far")
                made.append(obj)
            done = k + n
            continue
        # The near side, the one the hero view sees, is negative across.
        for s in {"both": (-1, 1), "near": (-1,), "far": (1,), "across": (0,)}[want]:
            g = s or 1
            if "box" in part:
                x0, x1, y0, y1, z0, z1 = part["box"]
                obj = block(name, x0, x1, *((-z1, z1) if s == 0 else (s * z0, s * z1)), y0, y1, mat, part.get("bevel", 0.012))
            elif "hull" in part:
                obj = stretched(name, [(x, g * z, y) for x, y, z in part["hull"]], mat, part.get("bevel", 0.0))
            elif "prism" in part:
                # Mirrored across where it's on the far side: in its outline, or in its ends when it runs across.
                axis, lo, hi = part["axis"], part["from"], part["to"]
                flat = {"x": lambda q: (g * q[0], q[1]), "y": lambda q: (q[0], g * q[1]), "z": lambda q: (q[0], q[1])}[axis]
                ends = (lo, hi) if axis != "z" else (g * lo, g * hi)
                obj = prism(name, [flat(q) for q in part["prism"]], axis, *ends, mat, part.get("radius", 0.0), part.get("bevel", 0.008))
            elif "sheet" in part:
                obj = sheet(name, part["sheet"], s, part["out"], mat, part.get("radius", 0.0))
            elif "rod" in part:
                r, path = part["r"], [(x, g * z, y) for x, y, z in part["rod"]]
                obj = looped(name, path, r, mat) if len(path) > 3 and math.dist(path[0], path[-1]) < 1e-3 else bar(name, bent(path, 2.5 * r), r, mat, sides=20)
            else:
                x, y, z = part["disc"]
                at, deep, r = Vector((x, g * z, y)), part["depth"], part["r"]
                to = at + (Vector((-deep, 0, 0)) if part["faces"] == "front" else Vector((0, math.copysign(deep, g * z), 0)))
                obj = rounded_bar(name, at, to, r, mat, min(0.25 * r, 0.012, 0.3 * abs(deep)))
            if want in ("near", "far"):
                obj["one side"] = True
            made.append(obj)
    return made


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


def build(p):
    """Builds the fittings, each fitted to the rest of the train. Returns those that hang below the floor, for the lights (studio.lights)."""
    shells = [bpy.data.objects[car["mesh"]] for car in SCENE["cars"]]
    there = [o for o in bpy.data.objects if o not in shells]
    made, bodies = valance(p) + fittings(p), fitted.solids(shells)
    fitted.nudged(made, bodies)
    made = fitted.fit(made, there)
    # The body makes room for what's let into it, cut again from when it was whole: once cut, it isn't always closed, and a second cut can then leave hardly anything of it.
    for k, (shell, body) in enumerate(zip(shells, bodies)):
        let_in = [s.swollen(f"let in {s.obj.name}", material=p.rubber) for s in fitted.solids(made) if s.closed and s.meets(body)]
        if let_in:
            cuts = bpy.data.collections[f"cuts{k}"]
            for obj in let_in:
                cuts.objects.link(obj)
            shell.data = WHOLE[shell.name]
            cut_out(shell, cuts, p.body)
    bpy.context.view_layer.update()
    return [o for o in made if max((o.matrix_world @ Vector(c)).z for c in o.bound_box) < H["bottom"] + 0.12]
