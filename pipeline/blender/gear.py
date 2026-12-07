"""Running gear and equipment: bogies with turned wheels, coil springs and
axleboxes; the cases, tanks, engines and pipes under the floor; what stands
on the roof. A bogie is built once and repeated under every bogie centre."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from body import box, cylinder, link, sphere
from common import H, HALF, SCENE, half_width

GAUGE = 0.7175
# What the bogies stand under: the sides may come down past it (model/types.ts ClassArt.floor).
FLOOR = SCENE.get("floor", H["bottom"])


def lathe(name, profile, materials, pick, segments=48):
    """A solid of revolution about the Y axis from (radius, y) points, a
    face's material chosen by pick(radius, y) of its centre."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, a, 0)) for r, a in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 1, 0), angle=math.tau, steps=segments, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    for poly in me.polygons:
        c = poly.center
        poly.material_index = pick(math.hypot(c.x, c.z), c.y)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    return me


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


def plate(name, pts, y0, y1, material, radius=0.06, bevel=0.012):
    """A polygon [x, z] with rounded corners, carried across the train from y0 to y1, its edges eased."""
    outline = rounded(pts, radius)
    n = len(outline)
    bm = bmesh.new()
    near = [bm.verts.new((p.x, y0, p.y)) for p in outline]
    far = [bm.verts.new((p.x, y1, p.y)) for p in outline]
    bm.faces.new(near)
    bm.faces.new(far[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((near[j], near[i], far[i], far[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.shade_smooth()
    obj = link(bpy.data.objects.new(name, me))
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 2
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(40)
    mod.harden_normals = True
    return obj


def wheel_mesh(p):
    """A monobloc wheel: hub, dished web, rim with its tread and flange.
    y runs outwards from the flange side."""
    R = SCENE["wheel"] / 2
    profile = [
        (0.0, 0.11), (0.09, 0.11), (0.115, 0.085), (0.14, 0.06), (R - 0.09, 0.045), (R - 0.07, 0.07), (R - 0.055, 0.13),
        (R, 0.13), (R, 0.02), (R + 0.006, 0.006), (R + 0.028, -0.004), (R + 0.03, -0.018), (R + 0.02, -0.026),
        (R - 0.05, -0.026), (R - 0.075, 0.0), (R - 0.09, 0.02), (0.14, 0.03), (0.1, -0.01), (0.07, -0.03), (0.0, -0.03),
    ]
    return lathe("wheel", profile, [p.wheel, p.tread], lambda r, y: 1 if r > R - 0.003 else 0)


def spring_mesh(radius, height, coils, wire, material):
    curve = bpy.data.curves.new("spring", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = wire
    curve.bevel_resolution = 2
    spline = curve.splines.new("POLY")
    steps = int(coils * 20)
    spline.points.add(steps)
    for i in range(steps + 1):
        t = i / steps
        a = t * coils * math.tau
        spline.points[i].co = (radius * math.cos(a), radius * math.sin(a), height * t, 1)
    curve.materials.append(material)
    return curve


def place(name, data, x, y, z, scale=(1, 1, 1)):
    obj = bpy.data.objects.new(name, data)
    obj.location = (x, y, z)
    obj.scale = scale
    return link(obj)


def wheelsets(p, wheel, axle_to, axles=None, gauge=GAUGE):
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    for x in axles or (-wb, wb):
        cylinder("axle", (x, -axle_to, r), (x, axle_to, r), 0.075, p.frame, vertices=24)
        for side in (-1, 1):
            place("wheel", wheel, x, side * (gauge - 0.005), r, (1, side, 1))


def outside_frame(p, wheel):
    """The bogie most multiple units and coaches run on: side frames outside
    the wheels, arching up over the axleboxes and dropping between them, a
    pair of coil springs at each axlebox, an air spring in the middle and a
    yaw damper back to the body."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    # The frame fits under the floor, however low that is.
    k = min(1.0, (H["bottom"] - 0.07 - r) / 0.47)
    up = lambda z: r + z * k
    wheelsets(p, wheel, 0.95)
    spring = spring_mesh(0.085, up(0.25) - (r - 0.05), 4.5, 0.02, p.spring)
    reach = wb + 0.46
    half = [(reach, up(0.19)), (reach, up(0.38)), (wb + 0.3, up(0.47)), (wb - 0.28, up(0.47)), (wb - 0.62, up(0.29))]
    under = [(wb - 0.58, r - 0.04), (wb - 0.3, up(0.2)), (wb + 0.14, up(0.25))]
    frame = [(-x, z) for x, z in half] + half[::-1] + under[::-1] + [(-x, z) for x, z in under]
    for side in (-1, 1):
        plate("frame", frame, side * 0.93, side * 1.06, p.frame, radius=0.09)
        for sx in (-1, 1):
            x = sx * wb
            # Axlebox: a housing with wings the springs stand on, its round cover outermost.
            plate("axlebox", [(x - 0.36, r - 0.13), (x - 0.36, r - 0.04), (x - 0.15, r + 0.15), (x + 0.15, r + 0.15), (x + 0.36, r - 0.04), (x + 0.36, r - 0.13)],
                  side * 0.93, side * 1.07, p.axlebox, radius=0.05)
            cylinder("axlebox cover", (x, side * 1.06, r), (x, side * 1.12, r), 0.105, p.axlebox)
            cylinder("axlebox cap", (x, side * 1.12, r), (x, side * 1.13, r), 0.06, p.metal, vertices=20)
            for dx in (-0.25, 0.25):
                place("spring", spring, x + dx, side * 1.0, r - 0.05)
            # The primary damper outside the spring nearer the bogie's end.
            cylinder("primary damper", (x + sx * 0.37, side * 1.12, r - 0.06), (x + sx * 0.37, side * 1.12, up(0.3)), 0.032, p.metal, vertices=16)
        # Air spring between the frame and the body, on a seat, under the body's bolster.
        cylinder("airspring", (0, side * 0.98, up(0.29)), (0, side * 0.98, H["bottom"] - 0.03), 0.27, p.rubber)
        cylinder("airspring seat", (0, side * 0.98, up(0.27)), (0, side * 0.98, up(0.31)), 0.3, p.frame)
        # Yaw damper, from a bracket on the body to the frame: a slim rod in a thicker sleeve.
        y, z = side * 1.14, up(0.36)
        cylinder("yaw damper rod", (0.25, y, z), (0.86, y, z + 0.03), 0.024, p.metal, vertices=16)
        cylinder("yaw damper", (-0.42, y, z - 0.03), (0.3, y, z), 0.045, p.damper, vertices=20)
        plate("yaw bracket", [(0.76, z - 0.06), (0.96, z - 0.06), (1.06, H["bottom"]), (0.7, H["bottom"])], side * 1.07, side * 1.12, p.under, radius=0.03)
        # Brake caliper peeping out inboard of each wheel.
        for sx in (-1, 1):
            box("caliper", sx * (wb - 0.62), sx * (wb - 0.48), side * 0.62, side * 0.9, r - 0.12, r + 0.1, p.frame, bevel=0.03)
    box("transom", -0.3, 0.3, -0.92, 0.92, r - 0.05, up(0.27), p.frame, bevel=0.04)
    for y in (-0.45, 0.45):
        for x in (-wb, wb):
            cylinder("disc", (x, y - 0.03, r), (x, y + 0.03, r), r * 0.72, p.frame)


def inside_frame(p, wheel):
    """Inside-frame bogie (model/gear.ts): the side frames and axleboxes run
    between the wheels, so the side shows the wheels' outer faces with
    their wheel-mounted brake discs and axle-end covers, and behind them
    the frame, its rubber primary springs and the air springs."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    out = SCENE["gear"]["axlebox"]
    k = min(1.0, (H["bottom"] - 0.07 - r) / 0.42)
    up = lambda z: r + z * k
    if wb < 0.05:
        # A four-wheeler's axle: nothing of a bogie shows under its skirts but the wheels' feet.
        wheelsets(p, wheel, 0.95, [0])
        return
    wheelsets(p, wheel, out - 0.02)
    for x in (-wb, wb):
        for side in (-1, 1):
            # Brake disc bolted to the wheel's outer web, its ring of bolts, and the axle-end cover on the hub.
            cylinder("wheel disc", (x, side * (GAUGE + 0.06), r), (x, side * (GAUGE + 0.1), r), r * 0.74, p.disc)
            cylinder("wheel hub", (x, side * (GAUGE + 0.06), r), (x, side * (GAUGE + 0.115), r), r * 0.4, p.wheel)
            for b in range(8):
                a = b / 8 * math.tau
                bx, bz = x + math.cos(a) * r * 0.56, r + math.sin(a) * r * 0.56
                cylinder("disc bolt", (bx, side * (GAUGE + 0.1), bz), (bx, side * (GAUGE + 0.112), bz), 0.018, p.wheel, vertices=8)
            cylinder("axle end", (x, side * (GAUGE + 0.09), r), (x, side * out, r), 0.085, p.axlebox)
            # Axlebox inside the wheel, a rubber chevron spring above it.
            box("axlebox", x - 0.15, x + 0.15, side * 0.44, side * 0.6, r - 0.12, r + 0.12, p.frame, bevel=0.03)
            box("primary", x - 0.12, x + 0.12, side * 0.45, side * 0.59, r + 0.12, r + 0.22, p.rubber, bevel=0.02)
    for side in (-1, 1):
        # The side frame between the wheels: deep at the middle, over the axleboxes at the ends.
        half = [(wb + 0.26, up(0.2)), (wb + 0.26, up(0.34)), (wb - 0.3, up(0.38)), (0.35, up(0.3))]
        under = [(0.4, r - 0.1), (wb - 0.42, r - 0.04), (wb - 0.2, up(0.18))]
        plate("frame", [(-x, z) for x, z in half] + half[::-1] + under[::-1] + [(-x, z) for x, z in under], side * 0.42, side * 0.58, p.frame)
        # Air spring on the frame, and a yaw damper outside the wheels to the body.
        cylinder("airspring", (0, side * 0.66, up(0.28)), (0, side * 0.66, H["bottom"] - 0.02), 0.27, p.rubber)
        y, z = side * 0.99, up(0.36)
        cylinder("yaw damper rod", (0.2, y, z), (0.8, y, z + 0.03), 0.024, p.metal, vertices=16)
        cylinder("yaw damper", (-0.5, y, z - 0.03), (0.26, y, z), 0.045, p.damper, vertices=20)
        plate("yaw bracket", [(0.7, z - 0.06), (0.88, z - 0.06), (0.98, H["bottom"]), (0.64, H["bottom"])], side * 0.93, side * 0.98, p.under, radius=0.03)
        box("frame link", -0.12, 0.12, side * 0.58, side * 0.95, r + 0.02, r + 0.16, p.frame, bevel=0.03)
    box("transom", -0.25, 0.25, -0.58, 0.58, r - 0.02, up(0.26), p.frame, bevel=0.04)


def chevron(x, z0, z1, y, length, thick, lean, material):
    """A layer of a rubber spring: a slab standing on edge, leaning `lean` radians along the train."""
    across = abs(z1 - z0) / 2
    # Made about its own middle, which is what it leans about.
    obj = box("chevron", -thick / 2, thick / 2, -across, across, -length / 2, length / 2, material, bevel=0.008)
    obj.location = (x, (z0 + z1) / 2, y)
    obj.rotation_euler = (0, lean, 0)


def underground(p, wheel):
    """A London Underground bogie (model/gear.ts): outside frames of steel
    plate over the wheels, an opening at each axlebox with rubber springs
    leaning in to it."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    # The frame's foot and top follow the wheel, the top no higher than the floor; its ends run half a metre past the axles.
    lo, top, end = r - 0.11, min(r + 0.27, H["bottom"] - 0.03 if H["bottom"] > r + 0.3 else r + 0.27), wb + 0.49
    wheelsets(p, wheel, 0.95)
    for side in (-1, 1):
        for x in (-wb, wb):
            box("axlebox", x - 0.13, x + 0.13, side * 0.9, side * 1.06, r - 0.11, r + 0.13, p.axlebox, bevel=0.03)
            cylinder("axlebox cover", (x, side * 1.06, r), (x, side * 1.1, r), 0.1, p.axlebox)
            cylinder("axlebox cap", (x, side * 1.1, r), (x, side * 1.12, r), 0.06, p.metal)
            for dx in (-1, 1):
                for m in range(3):
                    # Layers of rubber and plate, each leaning out at its foot.
                    chevron(x + dx * (0.165 + 0.032 * m), side * 0.92, side * 1.05, r + 0.03, 0.26, 0.02, dx * -0.32, p.rubber if m % 2 else p.metal)
        z0, z1 = side * 0.93, side * 1.07
        box("frame top", -end, end, z0, z1, r + 0.13, top, p.frame, bevel=0.035)
        box("frame middle", -wb + 0.33, wb - 0.33, z0, z1, lo, top - 0.02, p.frame, bevel=0.04)
        for sx in (-1, 1):
            box("frame end", *sorted((sx * (wb + 0.33), sx * end)), z0, z1, lo + 0.02, top - 0.02, p.frame, bevel=0.04)
        cylinder("airspring", (0, side * 0.95, top - 0.02), (0, side * 0.95, max(top + 0.02, H["bottom"] - 0.02)), 0.25, p.rubber)
        cylinder("damper", (0.34, side * 1.1, r + 0.02), (0.34, side * 1.1, top + 0.06), 0.035, p.spring, vertices=16)
    box("transom", -0.28, 0.28, -0.93, 0.93, r - 0.04, r + 0.22, p.frame, bevel=0.04)
    for y in (-0.45, 0.45):
        for x in (-wb, wb):
            cylinder("disc", (x, y - 0.03, r), (x, y + 0.03, r), r * 0.72, p.frame)


def collector_beam(p):
    """What an Underground car picks up current with: a beam along the bogie
    between its axleboxes, and the shoe on its arm over the outside rail."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    for side in (-1, 1):
        box("shoe beam", -wb - 0.32, wb + 0.32, *sorted((side * 1.12, side * 1.2)), r - 0.18, r - 0.09, p.beam, bevel=0.012)
        for x in (-wb, wb):
            box("shoe bracket", x - 0.07, x + 0.07, *sorted((side * 1.04, side * 1.18)), r - 0.18, r + 0.02, p.frame, bevel=0.012)
        box("shoe arm", -0.06, 0.06, *sorted((side * 1.1, side * 1.24)), r - 0.26, r - 0.14, p.frame, bevel=0.012)
        box("shoe", -0.24, 0.24, *sorted((side * 1.15, side * 1.27)), r - 0.28, r - 0.24, p.metal, bevel=0.012)


def three_axle(p, wheel):
    """A locomotive's bogie with three axles: a long straight outside frame
    dipping to each axlebox, a pair of coil springs at every one, rubber
    stacks to the body between them, and the brake rigging hung below."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    k = min(1.0, (H["bottom"] - 0.05 - r) / 0.5)
    up = lambda z: r + z * k
    for x in (-wb, 0, wb):
        cylinder("axle", (x, -0.95, r), (x, 0.95, r), 0.085, p.frame, vertices=24)
        for side in (-1, 1):
            place("wheel", wheel, x, side * (GAUGE - 0.005), r, (1, side, 1))
    spring = spring_mesh(0.095, up(0.27) - (r - 0.05), 4.5, 0.024, p.spring)
    reach = wb + 0.75
    top = [(-reach, up(0.2)), (-reach + 0.1, up(0.4)), (reach - 0.1, up(0.4)), (reach, up(0.2))]
    foot = [(wb + 0.42, up(0.14)), (wb - 0.42, up(0.14)), (wb - 0.62, up(-0.05)), (0.62, up(-0.05)), (0.42, up(0.14))]
    under = foot + [(-x, z) for x, z in foot[::-1]]
    for side in (-1, 1):
        plate("frame", top + under, side * 0.93, side * 1.07, p.frame, radius=0.07)
        for x in (-wb, 0, wb):
            plate("axlebox", [(x - 0.36, r - 0.14), (x - 0.36, r - 0.04), (x - 0.16, r + 0.16), (x + 0.16, r + 0.16), (x + 0.36, r - 0.04), (x + 0.36, r - 0.14)],
                  side * 0.93, side * 1.08, p.axlebox, radius=0.05)
            cylinder("axlebox cover", (x, side * 1.07, r), (x, side * 1.13, r), 0.125, p.axlebox)
            cylinder("axlebox cap", (x, side * 1.13, r), (x, side * 1.14, r), 0.075, p.metal, vertices=20)
            for dx in (-0.25, 0.25):
                place("spring", spring, x + dx, side * 1.0, r - 0.05)
        for x in (-wb / 2, wb / 2):
            for dx in (-0.28, 0, 0.28):
                cylinder("stack", (x + dx, side * 0.98, up(0.38)), (x + dx, side * 0.98, H["bottom"] - 0.02), 0.1, p.rubber)
            cylinder("brake cylinder", (x - 0.2, side * 1.09, up(0.16)), (x + 0.2, side * 1.09, up(0.16)), 0.09, p.frame, vertices=20)
            box("sand box", x + 0.32, x + 0.6, side * 0.95, side * 1.12, up(-0.28), up(0.06), p.frame, bevel=0.03)
    box("transom", -wb, wb, -0.9, 0.9, r + 0.02, up(0.24), p.frame, bevel=0.04)


def toned(colour, by):
    """A hex colour made lighter or darker."""
    return "#" + "".join(f"{max(0, min(255, round(int(colour[i : i + 2], 16) * by))):02X}" for i in (1, 3, 5))


def measured(p, wheel, shape):
    """A bogie with outside frames as it was measured (model/bogies.ts),
    drawn out to this class's wheelbase and wheels and kept under its floor."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    r0, kx = shape["wheel"] / 2, wb / (shape["wheelbase"] / 2)
    k = min(1.0, (FLOOR - 0.03 - r) / (max(y for _, y in shape["frame"]) - r0))
    up = lambda y: r + (y - r0) * (k if y > r0 else 1.0)
    # A measured colour has its dust in it already.
    dirt = shape.get("dirt", 0.3 if shape.get("color") else 0.75)
    paint = p.geared(shape.get("color") or "#33322F", dirt)
    own = lambda colour, usual: p.geared(colour, dirt) if colour else usual
    # What isn't said is in the frame's dust: a damper a little lighter, its rod and the air springs darker.
    dusty = lambda by, usual: p.geared(toned(shape["color"], by), dirt) if shape.get("color") else usual
    axles = [x * kx for x in shape["axles"]] if shape.get("axles") else [-wb, wb]
    gauge = shape["gauge"] / 2 if shape.get("gauge") else GAUGE
    wheelsets(p, wheel, gauge + 0.2325, axles, gauge)
    half = [(x * kx, up(y)) for x, y in shape["frame"]]
    # Its other half mirrored, without the points on the middle twice.
    frame = half if shape.get("whole") else half + [(-x, z) for x, z in half[::-1] if x > 0.005]
    z0, z1 = shape.get("frameZ") or (0.93, 1.06)
    for side in (-1, 1):
        plate("frame", frame, side * z0, side * z1, paint, radius=0.05)
        box_ = shape.get("axlebox")
        for x in axles:
            sx = -1 if x < 0 else 1
            d = shape.get("disc")
            if d:
                cylinder("wheel disc", (x, side * (GAUGE + 0.06), r), (x, side * (GAUGE + 0.1), r), d["outer"], p.geared(d["color"], 0.35))
                cylinder("wheel hub", (x, side * (GAUGE + 0.06), r), (x, side * (GAUGE + 0.108), r), d["inner"], own(d.get("hub"), p.wheel))
                for b in range(8):
                    a = b / 8 * math.tau
                    q = (d["inner"] + d["outer"]) / 2
                    cylinder("disc bolt", (x + math.cos(a) * q, side * (GAUGE + 0.1), r + math.sin(a) * q), (x + math.cos(a) * q, side * (GAUGE + 0.108), r + math.sin(a) * q), 0.016, p.frame, vertices=8)
            if box_:
                a0, a1 = box_.get("z") or (0.93, 1.07)
                metal = own(box_.get("color"), paint if shape.get("color") else p.axlebox)
                if box_.get("outline"):
                    plate("axlebox", [(x + sx * dx, up(y)) for dx, y in box_["outline"]], side * a0, side * a1, metal, radius=0.04)
                if box_.get("cover"):
                    # On the axlebox, or on the axle's end where the frames are inside the wheels.
                    foot, out = a1 if box_.get("outline") else GAUGE + 0.09, box_.get("coverZ") or a1 + 0.05
                    cylinder("axlebox cover", (x, side * foot, r), (x, side * out, r), box_["cover"], metal)
                    cylinder("axlebox cap", (x, side * out, r), (x, side * (out + 0.01), r), box_["cover"] * 0.55, p.metal, vertices=20)
        for s in shape.get("springs") or []:
            lo, z = up(s["lo"]), s.get("z") or 1.0
            hi = min(FLOOR - 0.02, up(s["hi"]) + 0.12) if s["kind"] == "air" else up(s["hi"])
            if hi - lo < 0.03:
                continue
            for x in {s["x"] * kx, -s["x"] * kx}:
                if s["kind"] == "coil":
                    wire = min(0.024, s["r"] * 0.24)
                    place("spring", spring_mesh(s["r"] - wire, hi - lo, max(2.5, (hi - lo) / (wire * 2.6)), wire, own(s.get("color"), p.spring)), x, side * z, lo)
                elif s["kind"] == "chevron":
                    # Leaning in to its axle at the foot.
                    axle = min(axles, key=lambda a: abs(a - x))
                    for m in range(3):
                        chevron(x + (m - 1) * 0.034, side * (z - 0.06), side * (z + 0.06), (lo + hi) / 2, hi - lo, 0.024, math.copysign(0.3, x - axle), p.rubber if m % 2 else p.metal)
                elif s["kind"] == "rubber":
                    cylinder("rubber spring", (x, side * z, lo), (x, side * z, hi), s["r"], p.rubber, vertices=40)
                else:
                    # A cushion that bulges in the middle.
                    bag = own(s.get("color"), dusty(0.8, p.rubber))
                    cylinder("airspring", (x, side * z, lo), (x, side * z, hi), s["r"] * 0.84, bag)
                    sphere("airspring bag", (x, side * z, (lo + hi) / 2), 1, bag, scale=(s["r"], s["r"], (hi - lo) * 0.52))
                    cylinder("airspring seat", (x, side * z, lo - 0.02), (x, side * z, lo + 0.02), s["r"] + 0.03, paint)
        for d in shape.get("dampers") or []:
            for m in ((1, -1) if d.get("both") else (1,)):
                (x0, y0), (x1, y1) = d["from"], d["to"]
                a, b = Vector((m * x0 * kx, side * d["z"], up(y0))), Vector((m * x1 * kx, side * d["z"], up(y1)))
                cylinder("damper", a, a + (b - a) * 0.62, d["r"], own(d.get("color"), dusty(1.18, p.damper)), vertices=20)
                cylinder("damper rod", a + (b - a) * 0.6, b, d["r"] * 0.55, dusty(0.75, p.metal), vertices=16)
        for d in shape.get("spots") or []:
            for m in (1, -1):
                cylinder("spot", (m * d["x"] * kx, side * (d["z"] - 0.02), up(d["y"])), (m * d["x"] * kx, side * d["z"], up(d["y"])), d["r"], p.geared(d["color"], 0.1), vertices=20)
        for b in shape.get("boxes") or []:
            for m in ((1, -1) if b.get("both") else (1,)):
                box("bogie box", *sorted((m * b["x0"] * kx, m * b["x1"] * kx)), *sorted((side * b["z0"], side * b["z1"])), up(b["y0"]), up(b["y1"]), own(b.get("color"), paint), bevel=0.02)
    box("transom", -0.3, 0.3, -0.92, 0.92, r - 0.05, r + 0.14, paint, bevel=0.04)
    # Motors, brakes and the body's bolster fill what the frames leave open.
    box("core", -wb + 0.42, wb - 0.42, -0.62, 0.62, r - 0.12, FLOOR - 0.02, p.frame, bevel=0.03)
    for y in (-0.45, 0.45):
        for x in (-wb, wb):
            cylinder("disc", (x, y - 0.03, r), (x, y + 0.03, r), r * 0.72, p.frame)


# Bogie builders by type (model/gear.ts BOGIES).
BOGIES = {"generic": outside_frame, "inside-frame": inside_frame, "underground": underground, "three-axle": three_axle}


def shoe_beam(p, beam=None):
    """A third-rail collector: an insulating beam slung between the axleboxes
    outside the wheels, its shoe in the middle out over the conductor rail;
    or, where it's measured (model/bogies.ts), between brackets on the frame."""
    r, wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
    if beam:
        bar = p.geared(beam["color"], 0.2) if beam.get("color") else p.beam
        for side in (-1, 1):
            y, at = side * beam["z"], beam["shoe"]
            box("shoe beam", -beam["to"], beam["to"], y - 0.03, y + 0.03, beam["lo"], beam["hi"], bar, bevel=0.012)
            for x in (-beam["to"], beam["to"]):
                box("shoe bracket", x - 0.12, x + 0.12, *sorted((side * 1.07, side * (beam["z"] - 0.01))), beam["lo"], beam["hi"] + 0.11, p.frame, bevel=0.012)
            box("shoe gear", at - 0.14, at + 0.14, *sorted((side * (beam["z"] - 0.02), side * (beam["z"] + 0.1))), beam["lo"] - 0.12, beam["lo"] + 0.02, p.damper, bevel=0.02)
            box("shoe", at - 0.13, at + 0.13, *sorted((side * (beam["z"] + 0.04), side * (beam["z"] + 0.2))), beam["lo"] - 0.17, beam["lo"] - 0.12, p.metal, bevel=0.012)
        return
    for side in (-1, 1):
        y = side * 1.22
        box("shoe beam", -wb - 0.06, wb + 0.06, y - 0.03, y + 0.03, r - 0.16, r - 0.07, p.beam, bevel=0.012)
        for x in (-wb, wb):
            box("shoe hanger", x - 0.06, x + 0.06, side * 1.06, side * 1.2, r - 0.12, r - 0.02, p.frame, bevel=0.01)
        box("shoe gear", -0.16, 0.16, side * 1.2, side * 1.32, r - 0.2, r - 0.04, p.frame, bevel=0.02)
        box("shoe", -0.13, 0.13, side * 1.26, side * 1.42, r - 0.27, r - 0.22, p.metal, bevel=0.012)


def lifeguards(p, x):
    """The bars hung ahead of the leading wheels to push things off the rail."""
    r = SCENE["wheel"] / 2
    for side in (-1, 1):
        plate("lifeguard", [(x - 0.05, 0.1), (x + 0.03, 0.1), (x + 0.2, r + 0.22), (x + 0.08, r + 0.24)], side * 0.7, side * 0.79, p.frame, radius=0.02)


def repeat(builder, centres, turned=()):
    """Runs `builder` once at the origin, then gives every centre its own copy of what it made, the `turned` ones the other way round along the train."""
    before = set(bpy.data.objects)
    builder()
    made = [o for o in bpy.data.objects if o not in before]
    for i, cx in enumerate(centres):
        for obj in made:
            if i == 0:
                continue
            copy = obj.copy()
            if any(abs(cx - t) < 0.01 for t in turned):
                copy.matrix_world = Matrix.Translation((cx, 0, 0)) @ Matrix.Scale(-1, 4, (1, 0, 0)) @ obj.matrix_basis
            else:
                copy.location.x += cx
            link(copy)
    if centres:
        for obj in made:
            obj.location.x += centres[0]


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
            box(f"pod{k}", item["x"], item["x"] + item["w"], -0.35, 0.35, top - 0.12, top + 0.22, p.kit, bevel=0.06, segments=4)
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
    gear = SCENE["gear"]
    shoes = bool(gear.get("shoes"))
    own = SCENE["wheel"], SCENE["wheelbase"]
    for kind in SCENE["bogieSets"]:
        # The builders read the wheels they're for from the scene.
        SCENE["wheel"], SCENE["wheelbase"] = kind["wheel"], kind["wheelbase"]
        wheel = wheel_mesh(p)

        def bogie():
            if kind.get("shape"):
                measured(p, wheel, kind["shape"])
            else:
                BOGIES[kind["bogie"]](p, wheel)
            if shoes and not (kind.get("shape") or {}).get("ownShoes"):
                shoe_beam(p, (kind.get("shape") or {}).get("beam"))

        repeat(bogie, kind["centres"], SCENE.get("turned") or ())
    SCENE["wheel"], SCENE["wheelbase"] = own
    collecting = [x for x, on in zip(SCENE["bogies"], SCENE.get("shoegear") or []) if on]
    if collecting:
        repeat(lambda: collector_beam(p), collecting)
    if not gear.get("unguarded"):
        lifeguards(p, SCENE["bogies"][0] - SCENE["wheelbase"] / 2 - SCENE["wheel"] / 2 - 0.32)
    underframe(p)
    made = [o for o in bpy.data.objects if o not in before]
    roof(p)
    return made
