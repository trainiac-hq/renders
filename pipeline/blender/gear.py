"""Running gear and equipment: bogies with turned wheels, coil springs and
axleboxes; the cases, tanks, engines and pipes under the floor; what stands
on the roof. A bogie is built once and repeated under every bogie centre."""

import math

import bmesh
import bpy
from mathutils import Vector

import bogies
from bogies import toned
from body import box, cylinder, link, sphere
from common import H, HALF, SCENE, half_width

GAUGE = 0.7175
# What the bogies stand under: the sides may come down past it (model/types.ts ClassArt.floor).
FLOOR = SCENE.get("floor", H["bottom"])


def rounded(pts, radius, steps=5):
    """A closed polygon with each corner cut back to an arc of `radius`, less where its edges are short."""
    out = []
    n = len(pts)
    for i in range(n):
        p, c, q = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        a, b = p - c, q - c
        d = min(radius, a.length / 2.2, b.length / 2.2)
        s, e = c + a.normalized() * d, c + b.normalized() * d
        for k in range(steps + 1):
            t = k / steps
            out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * c + t * t * e)
    return out


# --- Under the floor ---------------------------------------------------------------------------


def case(p, x, w, depth, inset, lids=True, fins=False, material=None):
    """An equipment case hung under the floor: lids on its face, or a cooling grille."""
    under, lid = material or p.under, material or p.lid
    top = H["bottom"] - 0.03
    y0, y1 = -HALF + inset, HALF - inset
    z0 = max(0.3, top - depth)
    box("case", x, x + w, y0, y1, z0, top, under, bevel=0.03)
    for side in (-1, 1):
        face = side * (HALF - inset)
        if fins:
            for c in range(int((w - 0.16) / 0.07)):
                cx = x + 0.1 + c * 0.07
                box("fin", cx, cx + 0.022, face - side * 0.002, face + side * 0.03, z0 + 0.06, top - 0.07, p.frame, bevel=0)
        elif lids:
            n = max(1, round(w / 0.85))
            lw = (w - 0.1) / n
            for c in range(n):
                cx = x + 0.05 + c * lw
                box("lid", cx + 0.012, cx + lw - 0.012, face - side * 0.01, face + side * 0.014, z0 + 0.035, top - 0.045, lid, bevel=0.008)
                for lx in (cx + lw * 0.22, cx + lw * 0.78):
                    box("latch", lx - 0.03, lx + 0.03, face + side * 0.01, face + side * 0.026, z0 + 0.07, z0 + 0.1, p.metal, bevel=0.004)


def tank(p, x, w, radius=0.28, y=-0.5):
    top = H["bottom"] - 0.05
    for side in (-1, 1):
        cylinder("tank", (x + 0.05, side * abs(y), top - radius), (x + w - 0.1, side * abs(y), top - radius), radius, p.under)
        for f in (0.2, 0.75):
            cx = x + w * f
            cylinder("tank strap", (cx - 0.025, side * abs(y), top - radius), (cx + 0.025, side * abs(y), top - radius), radius + 0.008, p.metal)


def engine(p, x, w, foot=None, head=None, deep=0.3, block=None):
    """A diesel engine on its raft: the raft's rails, the block, the radiator's grille, the silencer along the side. Where one is measured (`hung`), only the block and its raft, `deep` in from the side."""
    top = min(head or 9, H["bottom"] - 0.03)
    z0 = foot or max(0.28, top - 0.62)
    if foot:
        y = HALF - deep
        box("engine", x, x + w, -y + 0.06, y - 0.06, z0 + 0.06, top - 0.04, block or p.frame, bevel=0.06)
        box("sump", x + 0.15 * w, x + 0.75 * w, -y + 0.2, y - 0.2, z0, z0 + 0.14, p.under, bevel=0.06)
        for side in (-1, 1):
            box("raft rail", x - 0.1, x + w + 0.1, *sorted((side * (y + 0.04), side * (y - 0.06))), top - 0.1, top, p.frame, bevel=0.015)
            for k in range(6):
                cx = x + w * (0.1 + 0.14 * k)
                box("engine rib", cx, cx + 0.06, *sorted((side * (y - 0.08), side * y)), z0 + 0.14, top - 0.14, block or p.under, bevel=0.02)
        return
    for side in (-1, 1):
        box("raft rail", x, x + w, side * (HALF - 0.42), side * (HALF - 0.32), top - 0.1, top, p.frame, bevel=0.015)
        for f in (0.06, 0.5, 0.92):
            box("raft hanger", x + w * f, x + w * f + 0.07, side * (HALF - 0.4), side * (HALF - 0.34), z0, top, p.frame, bevel=0.01)
    box("engine", x + 0.5, x + w * 0.56, -HALF + 0.5, HALF - 0.5, z0 + 0.04, top - 0.1, p.frame, bevel=0.06)
    box("sump", x + 0.6, x + w * 0.5, -HALF + 0.62, HALF - 0.62, z0 - 0.04, z0 + 0.1, p.under, bevel=0.06)
    for k in range(6):
        cx = x + 0.65 + k * (w * 0.5 - 0.5) / 6
        for side in (-1, 1):
            box("engine rib", cx, cx + 0.06, side * (HALF - 0.52), side * (HALF - 0.44), z0 + 0.12, top - 0.18, p.under, bevel=0.02)
    for side in (-1, 1):
        cylinder("silencer", (x + w * 0.58, side * (HALF - 0.52), z0 + 0.22), (x + w * 0.78, side * (HALF - 0.52), z0 + 0.22), 0.17, p.dust)
        cylinder("exhaust", (x + w * 0.5, side * (HALF - 0.5), z0 + 0.3), (x + w * 0.6, side * (HALF - 0.52), z0 + 0.24), 0.05, p.dust, vertices=16)
    x0, x1 = x + w * 0.8, x + w
    box("radiator", x0, x1, -HALF + 0.3, HALF - 0.3, z0, top, p.under, bevel=0.03)
    for side in (-1, 1):
        face = side * (HALF - 0.3)
        box("radiator grille", x0 + 0.07, x1 - 0.07, face - side * 0.004, face + side * 0.01, z0 + 0.08, top - 0.08, p.grille, bevel=0.006)


# What hangs under each kind of train (model/gear.ts `under`), repeated along each run of equipment.
UNDER = {
    "electric": [("case", 2.1, 0.56), ("fins", 1.5, 0.5), ("tank", 1.2, 0.22), ("case", 1.3, 0.42), ("case", 2.7, 0.6), ("fins", 1.1, 0.46), ("case", 1.6, 0.36)],
    "diesel": [("case", 1.5, 0.5), ("engine", 4.6, 0), ("tank", 1.5, 0.27), ("case", 1.2, 0.44), ("case", 2.0, 0.54), ("tank", 1.1, 0.2), ("case", 1.4, 0.4)],
}


def tub(name, x0, x1, half, z0, z1, chamfer, lean, material, bevel=0.02):
    """A box under the floor, its sides leaning in by `lean` to its foot and its lower edges cut back by `chamfer`, where they are."""
    at = lambda z: half - lean * (z1 - z) / (z1 - z0)
    foot = [(at(z0 + chamfer), z0 + chamfer), (at(z0) - chamfer, z0)] if chamfer else [(at(z0), z0)]
    line = [(half, z1), *foot, *[(-y, z) for y, z in foot[::-1]], (-half, z1)]
    bm = bmesh.new()
    ends = [[bm.verts.new((x, y, z)) for y, z in line] for x in (x0, x1)]
    bm.faces.new(ends[0])
    bm.faces.new(ends[1][::-1])
    for i in range(len(line)):
        j = (i + 1) % len(line)
        bm.faces.new((ends[0][j], ends[0][i], ends[1][i], ends[1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    obj = link(bpy.data.objects.new(name, me))
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments, mod.limit_method, mod.harden_normals = bevel, 2, "ANGLE", True
    return obj


def slab(name, x0, x1, z0, z1, at, out0, out1, side, material, bevel=0.0, rows=1):
    """A thin plate on a case's face, which is `at(z)` from the centre line at each height: from `out0` to `out1` proud of it; in `rows` up it, where the face is curved."""
    bm = bmesh.new()
    heights = [z0 + (z1 - z0) * k / rows for k in range(rows + 1)]
    grid = {out: [[bm.verts.new((x, side * (at(z) + out), z)) for x in (x0, x1)] for z in heights] for out in (out0, out1)}
    for lo, hi in zip(grid[out1], grid[out1][1:]):
        bm.faces.new((lo[0], lo[1], hi[1], hi[0]))
    for k in range(rows):
        for c in (0, 1):
            bm.faces.new((grid[out0][k][c], grid[out0][k + 1][c], grid[out1][k + 1][c], grid[out1][k][c]))
    for k in (0, rows):
        bm.faces.new((grid[out0][k][0], grid[out0][k][1], grid[out1][k][1], grid[out1][k][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    obj = link(bpy.data.objects.new(name, me))
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method, mod.harden_normals = bevel, 2, "ANGLE", True
    return obj


def leaning(p, item):
    """A skirt as measured: panels along both sides from joint to joint, leaning or curving in to their foot."""
    x0, x1, z0, z1 = item["x"], item["x"] + item["w"], item["foot"], item["top"]
    half, lean, curved = HALF - item.get("in", 0.04), item.get("lean", 0.0), item.get("curved", False)
    paint = p.cased(item["color"]) if item["color"] else p.lid

    def at(z):
        t = min(1.0, max(0.0, (z1 - z) / (z1 - z0)))
        return half - lean * (t ** 2.2 if curved else t)

    edges = [x0, *[x for x in item.get("joints") or [] if x0 + 0.1 < x < x1 - 0.1], x1]
    rows = [z0 + (z1 - z0) * k / 8 for k in range(9)]
    for side in (-1, 1):
        for a, b in zip(edges, edges[1:]):
            bm = bmesh.new()
            grid = [[bm.verts.new((x, side * at(z), z)) for x in (a + 0.007, b - 0.007)] for z in rows]
            for lo, hi in zip(grid, grid[1:]):
                bm.faces.new((lo[0], lo[1], hi[1], hi[0]))
            # Its foot turns in.
            back = [bm.verts.new((x, side * (at(z0) - 0.05), z0 + 0.01)) for x in (a + 0.007, b - 0.007)]
            bm.faces.new((back[0], back[1], grid[0][1], grid[0][0]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new("skirt")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(paint)
            me.shade_smooth()
            link(bpy.data.objects.new("skirt", me))
        for a, b, lo, hi in item.get("vents") or []:
            slats = max(1, round((hi - lo) / 0.045))
            for k in range(slats):
                z = lo + k * (hi - lo) / slats
                slab("skirt vent", a, b, z, z + 0.022, at, -0.004, 0.003, side, p.seam)
        for a, b, lo, hi in item.get("mesh") or []:
            # In the skirt's own dust, darker.
            slab("skirt mesh", a, b, lo, hi, at, -0.006, 0.004, side, p.geared(toned(item["color"], 0.65), 0.1) if item.get("color") else p.roof_grille, rows=8)
        n = item.get("notches")
        for x in n["at"] if n else []:
            if x0 + n["w"] < x < x1 - n["w"]:
                slab("skirt notch", x - n["w"] / 2, x + n["w"] / 2, z0 + 0.004, z0 + n["h"], at, -0.004, 0.004, side, p.frame)
                slab("skirt catch", x - n["w"] * 0.3, x + n["w"] * 0.3, z0 + 0.012, z0 + 0.012 + n["h"] * 0.5, at, 0.0, 0.012, side, p.named(f"paint:{n['color']}"))
    box("skirt floor", x0, x1, -at(z0) + 0.06, at(z0) - 0.06, z0 + 0.02, z0 + 0.07, p.frame, bevel=0.01)


def hung(p, item):
    """One thing hung under the floor, as measured (model/types.ts Hung)."""
    kind, x0, x1 = item["kind"], item["x"], item["x"] + item["w"]
    z0, z1, half = item["foot"], item["top"], HALF - item.get("in", 0.15)
    own = item["color"] and p.cased(item["color"])
    main, lid = own or p.under, own or p.lid
    if kind == "skirt":
        return leaning(p, item)
    if kind == "engine":
        return engine(p, x0, item["w"], z0, z1, item.get("in", 0.4), own)
    if kind == "rail" and z1 - z0 > 0.3 and x1 - x0 < 0.7:
        # Steps: two uprights and the treads between them.
        for side in (-1, 1):
            for x in (x0, x1 - 0.035):
                box("step side", x, x + 0.035, *sorted((side * half, side * (half - 0.16))), z0, z1, p.frame, bevel=0.006)
            for z in (z0, z0 + 0.62 * (z1 - z0)):
                box("step", x0, x1, *sorted((side * (half + 0.01), side * (half - 0.17))), z, z + 0.035, main, bevel=0.008)
        return None
    if kind in ("rail", "panel"):
        thick = 0.07 if kind == "rail" else 0.04
        for side in (-1, 1):
            box(f"hung {kind}", x0, x1, *sorted((side * half, side * (half - thick))), z0, z1, main if kind == "rail" else lid, bevel=0.01)
        return None
    if kind in ("tank", "silencer"):
        r, shell = (z1 - z0) / 2, own or (p.dust if kind == "silencer" else p.under)
        end = min(0.35 * r, 0.1)
        for side in (-1, 1):
            y, z = side * (half - r), z0 + r
            cylinder("tank", (x0 + end, y, z), (x1 - end, y, z), r, shell)
            for x in (x0 + end, x1 - end):
                sphere("tank end", (x, y, z), 1, shell, scale=(end, r, r))
            for f in (0.2, 0.78) if kind == "tank" else ():
                cx = x0 + (x1 - x0) * f
                cylinder("tank strap", (cx - 0.02, y, z), (cx + 0.02, y, z), r + 0.008, p.metal)
        return None
    if kind == "drum":
        r, x, z = (x1 - x0) / 2, (x0 + x1) / 2, (z0 + z1) / 2
        for side in (-1, 1):
            cylinder("drum", (x, side * (half - 0.7), z), (x, side * half, z), r, main)
            sphere("drum end", (x, side * half, z), 1, main, scale=(r * 0.96, 0.04, r * 0.96))
        return None
    lean, chamfer = item.get("lean", 0.0), item.get("chamfer", 0.0)
    tub("case", x0, x1, half, z0, z1, chamfer, lean, main)
    at = lambda z: half - lean * (z1 - z) / (z1 - z0)
    lo, hi = z0 + max(0.035, chamfer), min(z1, H["bottom"]) - 0.045
    w = x1 - x0
    if hi - lo < 0.08 or w < 0.2:
        return None
    for side in (-1, 1):
        if kind == "fins":
            n = max(1, int((w - 0.16) / 0.07))
            for c in range(n):
                cx = x0 + 0.1 + c * (w - 0.2) / n
                slab("fin", cx, cx + 0.022, lo, hi, at, -0.002, 0.03, side, p.frame)
        elif kind == "louvres":
            n = max(2, round((hi - lo) / 0.055))
            for c in range(n):
                z = lo + c * (hi - lo) / n
                slab("louvre gap", x0 + 0.06, x1 - 0.06, z, z + 0.026, at, -0.002, 0.004, side, p.seam)
                slab("louvre", x0 + 0.06, x1 - 0.06, z + 0.026, z + (hi - lo) / n, at, -0.002, 0.02, side, lid)
        elif kind == "mesh":
            slab("mesh", x0 + 0.06, x1 - 0.06, lo, hi, at, -0.004, 0.006, side, p.roof_grille)
            n = max(2, round(w / 0.5))
            for k in range(1, n):
                x = x0 + k * w / n
                slab("mesh bar", x - 0.02, x + 0.02, lo, hi, at, -0.002, 0.016, side, lid)
        else:
            n = item["doors"] if item.get("doors") is not None else max(1, round(w / 0.85))
            lw = (w - 0.1) / max(n, 1)
            for c in range(n):
                cx = x0 + 0.05 + c * lw
                slab("lid", cx + 0.012, cx + lw - 0.012, lo, hi, at, -0.01, 0.014, side, lid, bevel=0.006)
                for lx in (cx + lw * 0.22, cx + lw * 0.78):
                    slab("latch", lx - 0.03, lx + 0.03, lo + 0.035, lo + 0.065, at, 0.01, 0.026, side, p.metal)
    return None


def skirts(p, a, b):
    """Panels carried down the sides between the bogies, in sections, some with a vent: a high-speed train's."""
    measured = next((s for s in SCENE.get("skirts", []) if s["x0"] - 0.1 < (a + b) / 2 < s["x1"] + 0.1), None)
    top, foot = H["bottom"] + 0.03, 0.27
    if measured:
        foot = measured["foot"] or foot
        edges = [a, *[x for x in measured["joints"] if a + 0.1 < x < b - 0.1], b]
        vents = measured["vents"]
    else:
        n = max(1, round((b - a) / 1.75))
        edges = [a + i * (b - a) / n for i in range(n + 1)]
        vents = [(edges[i] + 0.3, edges[i + 1] - 0.3, foot + 0.2, foot + 0.49) for i in range(1, n, 3)]
    for side in (-1, 1):
        y = side * (HALF - 0.04)
        for x0, x1 in zip(edges, edges[1:]):
            box("skirt", x0 + 0.008, x1 - 0.008, y - 0.03, y + 0.03, foot, top, p.lid, bevel=0.012)
        for x0, x1, lo, hi in vents:
            rows = max(1, round((hi - lo) / 0.045))
            for k in range(rows):
                z = lo + k * (hi - lo) / rows
                box("skirt vent", x0, x1, y - side * 0.002, y + side * 0.036, z, z + 0.02, p.frame, bevel=0)
        notches = measured and measured["notches"]
        for x in notches["at"] if notches else []:
            if a + notches["w"] < x < b - notches["w"]:
                w, h = notches["w"] / 2, notches["h"]
                box("skirt notch", x - w, x + w, y - side * 0.002, y + side * 0.034, foot + 0.004, foot + h, p.frame, bevel=0.004)
                box("skirt catch", x - w * 0.6, x + w * 0.6, y, y + side * 0.044, foot + 0.012, foot + 0.012 + h * 0.5, p.named(f"paint:{notches['color']}"), bevel=0.004)
    box("skirt floor", a, b, -HALF + 0.1, HALF - 0.1, foot + 0.03, foot + 0.08, p.frame, bevel=0.01)


def gear_kind():
    return SCENE["gear"].get("under", "electric")


def underframe(p):
    """Under the floor: the underframe itself, dark and set in from the
    sides so the body overhangs it, a bolster over each bogie, and between
    the bogies the equipment for the kind of train it is."""
    kinds = UNDER[gear_kind()]
    top = H["bottom"]
    for car in SCENE["cars"]:
        if car.get("bare"):
            continue
        # A long nose's floor starts just ahead of its first wheels.
        wheels = SCENE["bogies"][0] - SCENE["wheelbase"] / 2 - SCENE["wheel"] / 2 - 0.15
        front = car["x0"] + (max(0.4, min(SCENE["noseLength"] - 0.6, wheels)) if car["nose"] else 0.35)
        # A low floor's clears the rails all the same.
        box("underframe", front, max(front + 0.1, car["x0"] + car["length"] - 0.35), -HALF + 0.16, HALF - 0.16, max(top - 0.13, 0.12), top + 0.04, p.under, bevel=0.02)
    for cx in SCENE["bogies"]:
        box("bolster", cx - 0.34, cx + 0.34, -HALF + 0.22, HALF - 0.22, max(FLOOR - 0.24, 0.12), FLOOR, p.under, bevel=0.04)
    for sill in SCENE["features"]["sills"]:
        for side in (-1, 1):
            y = side * (half_width(top) - 0.02)
            box("sill", sill["x0"], sill["x1"], y - 0.02, y + 0.02, sill["foot"], top + 0.03, p.named(sill["color"]), bevel=0.015)
        box("sill floor", sill["x0"] + 0.02, sill["x1"] - 0.02, -HALF + 0.05, HALF - 0.05, sill["foot"] + 0.01, sill["foot"] + 0.05, p.under, bevel=0.01)
    for c in SCENE.get("cases", []):
        case(p, c["x"], c["w"], c["h"], 0.16, material=p.cased(c["color"]))
    things = SCENE.get("hung", [])
    for item in things:
        hung(p, item)
    if things:
        # What lies behind it along the middle of the leading car, pipes, beams and the other side's cases, all in its shadow.
        (a, b), reach = SCENE["bogies"][:2], SCENE["wheelbase"] / 2 + SCENE["wheel"] / 2 + 0.2
        deep = (0.3, 0.2, 0.38, 0.24, 0.34) if gear_kind() == "electric" else (0.46, 0.34, 0.52, 0.4, 0.3)
        n = 0 if SCENE["features"]["sills"] or SCENE["cars"][0].get("bare") or SCENE["cars"][0].get("open") else max(1, round((b - a - 2 * reach) / 1.3))
        for k in range(n):
            x0, x1 = (a + reach + (b - a - 2 * reach) * (k + t) / n for t in (0, 1))
            box("core", x0, x1, -0.62, 0.62, top - deep[k % len(deep)], top, p.frame, bevel=0.02)
        for z, rr in ((0.2, 0.026), (0.11, 0.02)) if n else ():
            for side in (-1, 1):
                cylinder("pipe", (a + reach, side * (HALF - 0.4), top - z), (b - reach, side * (HALF - 0.4), top - z), rr, p.metal, vertices=12)
    for j, (a, b) in enumerate(SCENE["under"]):
        if SCENE["gear"].get("skirts"):
            skirts(p, a, b)
            continue
        x, k = a, 0
        while x < b - 0.5:
            kind, w, depth = kinds[(j * 3 + k) % len(kinds)]
            w = min(w, b - x)
            if kind == "engine" and w > 3.2:
                engine(p, x, w - 0.15)
            elif kind == "tank" and w > 0.8:
                tank(p, x, w, depth if depth else 0.25)
            else:
                case(p, x, max(0.45, w - 0.14), depth or 0.45, 0.2 + 0.07 * (k % 3), lids=w > 0.8, fins=kind == "fins")
            x += w
            k += 1
        for z, rr in ((0.2, 0.026), (0.11, 0.02)):
            for side in (-1, 1):
                cylinder("pipe", (a, side * (HALF - 0.24), top - z), (b, side * (HALF - 0.24), top - z), rr, p.metal, vertices=12)


# --- On the roof -------------------------------------------------------------------------------


def frustum(name, x0, x1, y0, y1, z0, z1, inset, material, bevel=0.03, sides=None, ends=None):
    """A box whose top is `inset` smaller all round than its foot (`sides` at its sides, `ends` at its two ends, where those differ), its edges eased: a roof unit's casing."""
    bm = bmesh.new()
    across = inset if sides is None else sides
    front, rear = ends or (inset, inset)
    foot = [bm.verts.new(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))]
    head = [bm.verts.new(v) for v in ((x0 + front, y0 + across, z1), (x1 - rear, y0 + across, z1), (x1 - rear, y1 - across, z1), (x0 + front, y1 - across, z1))]
    bm.faces.new(foot[::-1])
    bm.faces.new(head)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((foot[i], foot[j], head[j], head[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.shade_smooth()
    obj = link(bpy.data.objects.new(name, me))
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 3
    mod.limit_method = "ANGLE"
    mod.harden_normals = True
    return obj


def roof_height(z, top):
    """How high the roof is at z from the centre line, its crown at `top` (pressed down or drawn out to it as shell.ts `remapTop` does)."""
    lo, hi = H["cantrail"], H["roof"]
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if half_width(mid) > abs(z) else (lo, mid)
    brow = H["cantrail"] - 0.15
    return brow + (lo - brow) * (top - brow) / (H["roof"] - brow)


def on_roof(name, x0, x1, z0, z1, top, over, material, steps=14):
    """A slab that follows the roof's curve across it from z0 to z1, its top `over` the roof."""
    zs = [z0 + (z1 - z0) * i / steps for i in range(steps + 1)]
    bm = bmesh.new()
    rings = [[bm.verts.new((x, z, roof_height(z, top) + h)) for z in zs] for x, h in ((x0, -0.03), (x0, over), (x1, over), (x1, -0.03))]
    for a, b in zip(rings, rings[1:]):
        for i in range(steps):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    for i in (0, steps):
        bm.faces.new([r[i] for r in (rings if i else rings[::-1])])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    link(bpy.data.objects.new(name, me))


def roof_unit(p, x0, x1, top, height=0.17, wide=0.92):
    """An air-conditioning unit: a low casing following the roof's width, chamfered, louvred along both sides and grilled on top."""
    if height < 0.08:
        # Let into the roof: hatches that follow it, with slots along each shoulder.
        n = max(1, round((x1 - x0) / 1.1))
        w = (x1 - x0) / n
        for i in range(n):
            a, b = x0 + i * w + 0.02, x0 + (i + 1) * w - 0.02
            on_roof("flush unit", a, b, -0.68, 0.68, top, height, p.kit)
            for side in (-1, 1):
                for z in (0.3, 0.41, 0.52):
                    on_roof("flush slot", a + 0.08, b - 0.08, side * z, side * (z + 0.06), top, height + 0.004, p.roof_grille, steps=2)
        return
    foot = top - 0.16
    frustum("pod", x0, x1, -wide, wide, foot, top + height, 0.17, p.kit)
    n = max(1, round((x1 - x0 - 0.4) / 0.8))
    w = (x1 - x0 - 0.4) / n
    for i in range(n):
        a = x0 + 0.2 + i * w
        # Fan and condenser grilles on top.
        box("pod grille", a + 0.08, a + w - 0.08, -0.5, 0.5, top + height - 0.004, top + height + 0.012, p.roof_grille, bevel=0.005)
        for side in (-1, 1):
            # Louvres lie on the casing's sloping side.
            y0, z0 = side * (wide - 0.05), foot + 0.1
            for k in range(3):
                z = z0 + 0.04 + k * 0.05
                y = side * (wide - 0.17 * (z - foot) / (height + 0.16) - 0.004)
                box("pod louvre", a + 0.1, a + w - 0.1, y - 0.008, y + 0.008, z - 0.008, z + 0.012, p.roof_grille, bevel=0)


def roof_cover(p, x0, x1, top, height, slots, grilles, sag=0.1):
    """A casing along the middle of the roof, out to where the roof has fallen `sag` below its crown."""
    wide = next(z / 100 for z in range(1, 140) if roof_height(z / 100, top) < top - sag)
    frustum("cover", x0, x1, -wide - 0.05, wide + 0.05, top - sag - 0.04, top + height, 0.05, p.kit, bevel=0.02)
    for a, b in grilles:
        box("cover grille", a, b, -wide * 0.75, wide * 0.75, top + height - 0.004, top + height + 0.005, p.roof_grille, bevel=0.002)
    for a, b in slots:
        n = max(1, round((b - a) / 0.36))
        w = (b - a) / n
        for i in range(n):
            for side in (-1, 1):
                y = side * (wide + 0.03)
                box("cover slot", a + i * w + 0.04, a + (i + 1) * w - 0.04, y - 0.02, y + 0.02, top - sag + 0.01, top - sag + 0.075, p.roof_grille, bevel=0.004)


def roof_lump(p, item, top):
    """A plate, box or drum on the roof, as measured (model/types.ts RoofItem)."""
    x0, x1 = item["x"], item["x"] + item["w"]
    paint = p.lump(item["color"]) if item.get("color") else p.body
    if item["kind"] == "drum":
        x, y, foot = (x0 + x1) / 2, -item["z"], roof_height(item["z"], top)
        if item.get("ribbed"):
            n = max(3, round(item["h"] / 0.03))
            for d in range(n):
                a, b = foot + d * item["h"] / n, foot + (d + 1) * item["h"] / n
                cylinder("insulator", (x, y, a - 0.005), (x, y, b), item["w"] / 2 * (0.6 if d % 2 else 1.0), paint, vertices=24)
            return
        cylinder("roof drum", (x, y, foot - 0.04), (x, y, foot + item["h"]), item["w"] / 2, paint, vertices=32)
        return
    if item.get("y"):
        # Where the roof falls to each height.
        at = lambda y: next((z / 200 for z in range(200, 290) if roof_height(min(z / 200, HALF - 0.002), top) <= y), HALF - 0.01) if roof_height(1.0, top) > y else next((z / 200 for z in range(0, 201) if roof_height(z / 200, top) <= y), 1.0)
        a, b = at(item["y"][1]), at(item["y"][0])
    else:
        a, b = item["z"]
    for side in (-1,) if item.get("near") else (-1, 1):
        if item["kind"] == "plate":
            on_roof("roof plate", x0, x1, *sorted((side * a, side * b)), top, item["h"], paint)
            if not a:
                break
        else:
            lo, hi = sorted((side * a, side * b))
            foot = min(roof_height(a, top), roof_height(b, top)) - 0.04
            frustum("roof block", x0, x1, lo, hi, foot, top + item["h"], item.get("lean", 0.03), paint, bevel=0.015, sides=min(0.06, item.get("lean", 0.03)), ends=item.get("ends"))
            if not a:
                break


def roof(p):
    for k, item in enumerate(SCENE["roof"]):
        top = item.get("top", H["roof"])
        if item["kind"] == "cover":
            roof_cover(p, item["x"], item["x"] + item["w"], top, item["h"], item.get("slots", []), item.get("grilles", []))
        elif item["kind"] in ("plate", "block", "drum"):
            roof_lump(p, item, top)
        elif item["kind"] == "wire":
            cylinder("roof wire", (item["x"], -item["z"], top + item["h"]), (item["x"] + item["w"], -item["z"], top + item["h"]), 0.02, p.black, vertices=12)
        elif item["kind"] == "pantograph":
            pantograph(k, item["x"], top, p)
        elif item["kind"] == "dome":
            sphere(f"dome{k}", (item["x"] + item["w"] / 2, 0, top - 0.05), 1, p.kit, scale=(item["w"] / 2, 0.6, 0.2))
            for side in (-1, 1):
                box("grille", item["x"] + item["w"] * 0.2, item["x"] + item["w"] * 0.8, side * 0.55, side * 0.57, top - 0.02, top + 0.08,
                    p.black, bevel=0.005)
        elif item["kind"] == "exhaust":
            box(f"pod{k}", item["x"], item["x"] + item["w"], -0.35, 0.35, top - 0.12, top + 0.22, p.kit, bevel=0.06)
        else:
            roof_unit(p, item["x"], item["x"] + item["w"], top, item.get("h", 0.17))


def pantograph(k, x, top, p):
    """A single-arm pantograph, lowered."""
    box(f"pan base{k}", x - 0.95, x + 0.95, -0.42, 0.42, top + 0.12, top + 0.18, p.metal, bevel=0.02)
    for sx in (-0.75, 0.75):
        for sy in (-0.36, 0.36):
            for d in range(4):
                cylinder("insulator", (x + sx, sy, top - 0.02 + d * 0.035), (x + sx, sy, top + 0.01 + d * 0.035), 0.055 - 0.01 * (d % 2),
                         p.insulator, vertices=16)
    for sy in (-0.3, 0.3):
        cylinder(f"pan lower{k}", (x - 0.6, sy, top + 0.2), (x + 0.3, sy * 0.4, top + 0.48), 0.028, p.metal, vertices=12)
    cylinder(f"pan upper{k}", (x + 0.3, 0, top + 0.48), (x - 0.3, 0, top + 0.68), 0.02, p.metal, vertices=12)
    for dx in (-0.36, -0.26):
        box(f"pan head{k}", x + dx - 0.025, x + dx + 0.025, -0.85, 0.85, top + 0.67, top + 0.71, p.black, bevel=0.01)
    cylinder("pan horn", (x - 0.31, -0.85, top + 0.69), (x - 0.31, -0.98, top + 0.62), 0.012, p.metal, vertices=8)
    cylinder("pan horn", (x - 0.31, 0.85, top + 0.69), (x - 0.31, 0.98, top + 0.62), 0.012, p.metal, vertices=8)


def build(p):
    """Builds the running gear and everything on it. Returns the objects it made, for the lights (studio.lights)."""
    before = set(bpy.data.objects)
    bogies.build(p)
    underframe(p)
    made = [o for o in bpy.data.objects if o not in before]
    roof(p)
    return made
