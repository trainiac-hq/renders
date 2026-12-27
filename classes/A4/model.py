"""LNER A4 4464 Bittern as it ran in spring 2012: garter blue, no side valances, double chimney,
corridor tender. Metres: X back from the front buffer faces, y across (the left side, which the
studio looks at, is negative), z up from the rail head. Sizes are read off solved photos
(SOURCES.md) and published wheel sizes and wheelbase."""

import math
import os

import bmesh
import bpy
from mathutils import Vector

from common import SCENE, Graph, new_material, output, principled, srgb
from materials import albedo_of, as_paint, lacquer, paint, plain, weathered
from shapes import bar, block, lofted, made

BLUE, BLACK, RED, WHITE = "#09639C", "#121416", "#8E1B22", "#E8E6DC"
WHEEL_RED, CREAM = "#8A181C", "#E0AE45"


def curve(table):
    """A smooth, never overshooting curve through (x, v) points."""
    xs, vs = [p[0] for p in table], [p[1] for p in table]
    d = [(vs[i + 1] - vs[i]) / (xs[i + 1] - xs[i]) for i in range(len(xs) - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 / (1 / d[i - 1] + 1 / d[i]) for i in range(1, len(d))] + [d[-1]]

    def at(x):
        x = min(max(x, xs[0]), xs[-1])
        i = next(i for i in range(len(xs) - 1) if x <= xs[i + 1])
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        return ((2 * t**3 - 3 * t**2 + 1) * vs[i] + (t**3 - 2 * t**2 + t) * h * m[i]
                + (-2 * t**3 + 3 * t**2) * vs[i + 1] + (t**3 - t**2) * h * m[i + 1])

    return at


# --- The casing: boiler, wedge front and cab in one sweep -------------------------------------

FRONT, CAB_BACK = 0.42, 13.45


def swept(z0, slopes, x1):
    """A curve given by its slope, which only ever falls, so the curve bends one way all along."""
    slope, x0 = curve(slopes), slopes[0][0]
    xs = [x0 + (x1 - x0) * (i / 1500) ** 2 for i in range(1501)]
    vs = [z0]
    for a, b in zip(xs, xs[1:]):
        vs.append(vs[-1] + (slope(a) + slope(b)) / 2 * (b - a))

    def at(x):
        x = min(max(x, x0), x1)
        i = min(int(1500 * math.sqrt((x - x0) / (x1 - x0))), 1499)
        return vs[i] + (vs[i + 1] - vs[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])

    return at


# The roofline and the half width in plan, traced from the side and front photos.
TOP = swept(1.8, [(0.42, 1.444), (0.55, 1.444), (0.75, 1.325), (1.17, 1.088), (1.56, 0.732), (2.0, 0.53), (2.7, 0.31),
                  (3.6, 0.09), (4.8, 0.051), (7.4, 0.008), (10.4, -0.032), (11.9, -0.042), (13.45, -0.082)], CAB_BACK)
WIDE = swept(0.712, [(0.42, 0.191), (0.90, 0.191), (1.41, 0.156), (2.26, 0.113), (3.11, 0.084), (4.81, 0.049), (7.36, 0.002), (13.45, 0.0)], CAB_BACK)
# The casing's foot, which is the top of the skirt: the crease that sweeps back along the side.
FOOT = curve([(0.47, 1.22), (0.68, 1.55), (1.31, 1.74), (2.03, 1.86), (3.0, 1.96), (4.0, 1.98), (7.0, 1.96), (8.57, 1.91), (10.4, 1.72), (11.64, 1.54), (13.45, 1.45)])


def easing(x0, x1, v0, v1):
    """A change from v0 to v1 with no kink in the reflections at either end."""
    def at(x):
        t = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
        return v0 + (v1 - v0) * t**3 * (10 - 15 * t + 6 * t * t)

    return at


# Where the side starts turning over, its own curve so the reflections along it run one way, and how square the turn
# is (2 is an ellipse): the front sheet is squarer than the boiler casing.
SHOULDER_RUN = swept(1.76, [(0.47, 1.3), (1.1, 0.65), (2.0, 0.17), (3.0, 0.06), (4.6, 0.03), (8.0, 0.01), (13.45, 0.0)], CAB_BACK)
TAIL_RISE = easing(8.6, 13.2, 0.0, 0.42)
SHOULDER = lambda X: SHOULDER_RUN(X) + TAIL_RISE(X)
NOSE_TURN, TAIL_TURN = easing(0.9, 4.8, 1 / 5.5, 0.5), easing(9.4, 13.0, 0.0, 1.4)
TURN = lambda X: 1 / NOSE_TURN(X) + TAIL_TURN(X)
# The half width of the front sheet's door at each height.
DOOR = curve([(1.76, 0.575), (2.19, 0.64), (2.65, 0.705), (3.24, 0.81)])


def section(X):
    """(foot, where the turn starts, top at the middle, half width, squareness of the turn)."""
    zl, zt, w = FOOT(X) - 0.06, TOP(X), WIDE(X)
    zs = min(max(SHOULDER(X), zl + 0.05), zt - 0.05)
    return zl, zs, zt, w, TURN(X)


def flare(X, z):
    """The casing's side turns out a little into the ledge over the skirt."""
    return 0.045 * max(0.0, 1 - (z - FOOT(X)) / 0.22) ** 2 * ease(X - 2.0)


# The cab front is angled in plan: above the window sill the casing draws in ahead of the cab and runs out
# to full width again along the window.
def between(x, points):
    for (x0, v0), (x1, v1) in zip(points, points[1:]):
        if x < x1:
            return v0 + (v1 - v0) * max(0.0, x - x0) / (x1 - x0)
    return points[-1][1]


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# The cab front is a flat, upright plate either side, turned well towards the front: in plan it runs from the
# cab side at CAB_CORNER inwards and forwards along CAB_FACE, and the boiler casing narrows to meet it.
CAB_CORNER, CAB_HALF, CAB_FACE = 11.86, 1.31, (-0.616, -0.788)


def drawn_in(z):
    """How far the boiler casing is drawn in by the time it meets that plate, at each height."""
    return 0.53 * (min(max(z - 1.7, 0.0), 1.8) / 1.8) ** 2.2


def cab_shape(X, y, z):
    """A casing half width y, drawn in for the cab front."""
    if not 7.0 < X < CAB_CORNER:
        return y
    # Squared, so the side stays convex all the way to the plate and can't dish.
    drawn = y * (1 - drawn_in(z) / CAB_HALF * ((X - 7.0) / (CAB_CORNER - 7.0)) ** 2)
    plate = min(y, CAB_HALF + (X - CAB_CORNER) * CAB_FACE[1] / CAB_FACE[0])
    # Rounded a little where they meet so the mesh shows no saw edge.
    k = 0.045
    h = max(k - abs(drawn - plate), 0.0) / k
    return max(drawn, plate) + h * h * k / 4


def casing_y(X, z):
    return cab_shape(X, round_y(X, z), z)


def round_y(X, z):
    zl, zs, zt, w, n = section(X)
    if z <= zs:
        return w + flare(X, z)
    k = min(1.0, (z - zs) / (zt - zs))
    return w * (1 - k**n) ** (1 / n)


def smooth(points, n=8):
    """A curve through the points, as a hose or a chain hangs."""
    p = [Vector(q) for q in points]
    p = [p[0], *p, p[-1]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(n):
            t = i / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    return out + [p[-1]]


def casing_top(X, y):
    """The casing's height at y out from the centre line."""
    lo, hi = section(X)[1], TOP(X)
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if casing_y(X, mid) > abs(y) else (lo, mid)
    return lo


# The blue panel's edge, along which the lining runs: ahead of it and under it is black.
def panel_edge():
    """The white runs flat along the foot and turns up round three arcs, fitted to both side photos; the black starts
    .038 outside it, on the same centres."""
    x, z, heading, out = 2.0, 2.095, math.radians(179.0), 0.038
    run = [(x, z - out)]
    for radius, turn in ((1.544, 16.6), (0.24, 102.1), (1.721, 20.3)):
        cx, cz = x + radius * math.sin(heading), z - radius * math.cos(heading)
        for i in range(1, 17):
            a = heading - math.radians(turn) * i / 16
            run.append((cx - (radius + out) * math.sin(a), cz + (radius + out) * math.cos(a)))
        heading -= math.radians(turn)
        x, z = cx - radius * math.sin(heading), cz + radius * math.cos(heading)
    # Behind, the skirt's top rises to meet it, and it only dips at the panel joint.
    return [(4.2, 1.86), (3.74, 1.93), (3.67, 2.025), (3.56, 2.057), (3.0, 2.057), (2.45, 2.057)] + run


EDGE = panel_edge()


def lining_y(x):
    """Over the top the edge is drawn in plan: the casing is so flat there that a curve drawn from the side comes out wavy from above."""
    u = x - 1.8
    return 0.95 + 0.134 * u - 0.59 * u**2 + 0.2445 * u**3 - 0.0345 * u**5


def lining_over(x1=2.7):
    """The edge from the top of the side curve to where the plan takes over, as one curve from the side: up there the casing
    is still so near upright that a hair's error in plan is a step in height."""
    (xa, za), (x0, z0) = EDGE[-2:]
    top = lambda x: casing_top(x, lining_y(x))
    h, z1 = x1 - x0, top(x1)
    s0, s1 = (z0 - za) / (x0 - xa), (top(x1 + 0.02) - top(x1 - 0.02)) / 0.04
    over = []
    for i in range(1, 16):
        t = i / 15
        over.append((x0 + h * t, (2 * t**3 - 3 * t**2 + 1) * z0 + (t**3 - 2 * t**2 + t) * h * s0 + (-2 * t**3 + 3 * t**2) * z1 + (t**3 - t**2) * h * s1))
    return over


EDGE += lining_over()
EDGE += [(x, casing_top(x, max(lining_y(x), 0.0))) for x in (2.7 + 0.04 * i for i in range(1, 22))]
# Distances are taken on the casing itself, so the lining keeps its width where the surface turns over; the last point is past
# the middle, so the two sides' lines cross under the chimney's tail instead of rounding off behind it.
EDGE_ON = [Vector((x, casing_y(x, min(z, TOP(x))), min(z, TOP(x)))) for x, z in EDGE] + [Vector((3.68, -0.14, TOP(3.68)))]
EDGE += [(3.62, 4.6)]


def edge_distance(X, z):
    """How far inside the blue panel (X, z) is, on the side; negative outside it."""
    p = Vector((X, casing_y(X, min(z, TOP(X))), z))
    best = 1e9
    for a, b in zip(EDGE_ON, EDGE_ON[1:]):
        d = b - a
        t = min(1.0, max(0.0, (p - a).dot(d) / max(d.dot(d), 1e-12)))
        best = min(best, (p - a - d * t).length)
    poly = EDGE + [(40, 4.6), (40, 0), (4.2, 0)]
    inside = False
    for (x0, z0), (x1, z1) in zip(poly, poly[1:] + poly[:1]):
        if (z0 > z) != (z1 > z) and X < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
            inside = not inside
    return best if inside else -best


def casing_paint():
    m, g = new_material("casing")
    attr = lambda name: g.node("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]
    d = attr("edge")
    above = lambda v: g.math("GREATER_THAN", d, v)
    colour = g.mix(srgb(BLACK), srgb(RED), above(0.0))
    colour = g.mix(colour, srgb(BLUE), above(0.012))
    colour = g.mix(colour, srgb(WHITE), g.math("MULTIPLY", above(0.032), g.math("SUBTRACT", 1.0, above(0.044))))
    # The cab's roof is weathered matt sheet, and a lacquered one glints along the cab front's edge.
    matt = g.math("GREATER_THAN", attr("roof"), 0.0)
    colour = g.mix(colour, srgb("#292B2D"), matt)
    # So, fading out, is the sooty top round the chimney and whistle.
    matt = g.math("MAXIMUM", matt, attr("soot"))
    albedo_of(g, colour)
    base, dirt = weathered(g, colour, g.position()["Z"], amount=0.5)
    coat = lacquer(g, dirt)
    coat["Coat Weight"] = g.math("MULTIPLY", coat["Coat Weight"], g.math("SUBTRACT", 1.0, matt))
    output(g, principled(g, **{"Base Color": as_paint(g, base), "Roughness": g.math("ADD", 0.5, g.math("MULTIPLY", matt, 0.35)),
                               "Specular IOR Level": 0.2, **coat}).outputs[0])
    return m


def cheek_paint():
    m, g = new_material("front cheeks")
    colour = g.mix(srgb(BLACK), srgb(BLUE), g.math("GREATER_THAN", g.node("ShaderNodeAttribute", attribute_name="clear").outputs["Fac"], 0.0))
    albedo_of(g, colour)
    base, dirt = weathered(g, colour, g.position()["Z"], amount=0.5)
    output(g, principled(g, **{"Base Color": as_paint(g, base), "Roughness": 0.5, "Specular IOR Level": 0.2, **lacquer(g, dirt)}).outputs[0])
    return m


def steps(a, b, by):
    n = max(1, round((b - a) / by))
    return [a + (b - a) * i / n for i in range(n)]


def quarter(n, wide, high, count):
    """A quarter of the section's turn as `count` steps of one length: by angle they bunch and gape where it's square,
    and the reflections kink."""
    fine = [(max(0.0, math.cos(t)) ** (2 / n), math.sin(t) ** (2 / n)) for t in (math.pi / 2 * (i / 700) for i in range(701))]
    run = [0.0]
    for (ya, za), (yb, zb) in zip(fine, fine[1:]):
        run.append(run[-1] + math.hypot((yb - ya) * wide, (zb - za) * high))
    points, i = [], 0
    for k in range(count + 1):
        at = run[-1] * k / count
        while i < 699 and run[i + 1] < at:
            i += 1
        f = (at - run[i]) / max(run[i + 1] - run[i], 1e-12)
        points.append(tuple(a + (b - a) * min(1.0, f) for a, b in zip(fine[i], fine[i + 1])))
    return points


def casing(material):
    xs = [FRONT + 0.4 * (i / 40) ** 2 for i in range(40)] + steps(FRONT + 0.4, 4.6, 0.02) + steps(4.6, 8.6, 0.12) + steps(8.6, 10.8, 0.035) + steps(10.8, 11.95, 0.006) + steps(11.95, CAB_BACK, 0.05) + [CAB_BACK]
    loops = []
    for X in xs:
        zl, zs, zt, w, n = section(X)
        # At the front the casing runs on down between the cheeks, drawing in with the black's edge.
        zb = 0.83 + (zl - 0.83) * ease((X - 0.7) / 0.7)
        side = [zb + (zs - zb) * i / 40 for i in range(40)]
        # Its edge round the front is eased, above the cheeks: down beside them a rounded one glints.
        eased = 0.07 * (1 - math.sqrt(max(0.0, 1 - max(0.0, 1 - (X - FRONT) / 0.07) ** 2)))
        over = lambda z: eased * ease((z - 1.5) / 0.3)
        left = [(-(w + flare(X, z) - 0.27 * max(0.0, zl - z) - over(z)), z) for z in side]
        half = left + [(-(w - over(zs)) * y, zs + (zt - zs) * z) for y, z in quarter(n, w, zt - zs, 140)]
        half = [(-cab_shape(X, -y, z), z) for y, z in half]
        loop = half + [(-y, z) for y, z in half[-2::-1]]
        loops.append([(X, y, z) for y, z in loop])
    obj = lofted("body", loops, material)
    me = obj.data
    edge = me.attributes.new("edge", "FLOAT", "POINT")
    roof = me.attributes.new("roof", "FLOAT", "POINT")
    soot = me.attributes.new("soot", "FLOAT", "POINT")
    for v in me.vertices:
        X, y, z = v.co
        edge.data[v.index].value = max(-0.2, min(0.2, edge_distance(X, z)))
        soot.data[v.index].value = max(0.0, min(1.0, 2.5 * (1 - math.hypot((X - 1.85) / 0.75, y / 0.6)))) if edge_distance(X, z) < 0 else 0.0
        roof.data[v.index].value = max(-0.2, min(0.2, X - 10.6, z - between(X, [(10.2, 3.9), (11.06, 3.8), (11.5, 3.62), (CAB_CORNER, 3.28)])))
    return obj


# --- Skirts: the plates from the front cheeks back to the cab -----------------------------------

SKIRT_WIDE = curve([(0.42, 1.24), (1.2, 1.30), (2.0, 1.355), (3.0, 1.37), (13.45, 1.37)])
SKIRT_TOP = curve([(0.42, 1.72), (0.68, 1.78), (1.31, 1.92), (2.03, 2.00), (3.0, 2.062), (4.3, 2.09), (6.0, 2.05), (7.0, 2.01), (8.57, 1.93), (10.4, 1.74), (11.64, 1.56), (13.45, 1.46)])
SKIRT_FOOT = curve([(0.41, 0.85), (1.0, 0.80), (1.7, 0.805), (2.3, 0.735), (2.65, 0.72), (2.92, 0.905), (3.11, 1.07),
                    (3.31, 1.205), (3.56, 1.285), (13.45, 1.285)])
# How far the skirt's front leans back at each height: upright behind the casing's face as far up as the black goes, so
# it takes no light the casing doesn't.
SKIRT_NOSE = curve([(0.85, 0.012), (1.35, 0.012), (1.55, 0.18), (1.75, 0.47)])


def turn(cy, cz, r, a0, a1, n=8):
    return [(cy + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def treads(mats):
    """The slats across the ledge the casing leaves on top of each front cheek."""
    for i in range(20):
        X = 0.95 + 0.085 * i
        z, inner, outer = SKIRT_TOP(X) - 0.002, WIDE(X) + 0.03, SKIRT_WIDE(X) - 0.09
        if outer - inner > 0.08:
            for s in (-1, 1):
                bar("tread", [(X, s * inner, z), (X, s * outer, z)], 0.006, mats["frame"], sides=6)


def nose(X, over):
    """1 aft of `over` past the front, falling to 0 at the very front as a quarter circle does."""
    k = max(0.0, 1 - (X - 0.41) / over)
    return math.sqrt(max(0.0, 1 - k * k))


def skirt(material):
    """The front cheeks are pressed round: in plan, over the top and under."""
    xs = [0.41 + 0.45 * (i / 30) ** 2 for i in range(30)] + steps(0.86, 4.0, 0.035) + steps(4.0, 13.45, 0.15) + [13.45]
    for side in (-1, 1):
        loops = []
        for X in xs:
            ws, zt, zb = SKIRT_WIDE(X), SKIRT_TOP(X), SKIRT_FOOT(X)
            ws = 0.74 + (ws - 0.74) * nose(X, 0.41)
            zt -= 0.16 * (1 - nose(X, 0.45))
            zb += 0.05 * (1 - nose(X, 0.21))
            inner = 0.60 if X < 3.4 else 1.22
            tall = zt - zb
            rt = min(curve([(0.4, 0.16), (1.4, 0.10), (2.4, 0.06), (13.45, 0.06)])(X), ws - inner - 0.02, tall / 3)
            rb = min(curve([(0.4, 0.02), (0.9, 0.17), (2.6, 0.30), (3.6, 0.05), (13.45, 0.05)])(X), ws - inner - 0.02, tall / 2)
            loop = [(inner, zt), *turn(ws - rt, zt - rt, rt, 90, 0), *turn(ws - rb, zb + rb, rb, 0, -90), (inner, zb)]
            lean = max(0.0, 1 - (X - 0.41) / 0.9) ** 2
            loops.append([(X + SKIRT_NOSE(z) * lean, side * y, z) for y, z in loop])
        # The casing draws in above its foot, which would leave a slot down past the ledge.
        lip = [[(X, side * y, SKIRT_TOP(X) - d) for y, d in ((1.05, 0.02), (1.25, 0.02), (1.25, 0.001), (1.05, 0.001))] for X in xs if 3.38 <= X <= 11.6]
        # The black carries on out from the front to a straight, sloping edge on each cheek.
        for obj in (lofted("skirt", loops, material), lofted("skirt", lip, material)):
            clear = obj.data.attributes.new("clear", "FLOAT", "POINT")
            for v in obj.data.vertices:
                clear.data[v.index].value = min(0.2, abs(v.co.y) - 0.62 - 0.27 * (v.co.z - 0.83) + max(0.0, v.co.x - 1.4))


# --- Parts --------------------------------------------------------------------------------------


def disc(name, at, radius, y0, y1, material, sides=32):
    """A cylinder across the engine: a wheel's hub, a pin, a buffer's head."""
    return bar(name, [(at[0], y0, at[1]), (at[0], y1, at[1])], radius, material, sides=sides)


def hoop(name, at, profile, material, sides=64):
    """A ring in the X-z plane: `profile` is the (radius, y) points round its section."""
    loops = [[(at[0] + r * math.cos(a), y, at[1] + r * math.sin(a)) for r, y in profile] for a in (math.tau * i / sides for i in range(sides))]
    n, m = len(profile), sides
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) % m * n + (i + 1) % n, (k + 1) % m * n + i) for k in range(m) for i in range(n)]
    return made(name, [v for loop in loops for v in loop], faces, [material])


def link(name, a, b, y, deep, material, thick=0.035, eyes=(0.0, 0.0)):
    """A flat rod from a to b in the X-z plane, `deep` tall, with round eyes at its ends."""
    a, b = Vector((a[0], y, a[1])), Vector((b[0], y, b[1]))
    way = (b - a).normalized()
    up = Vector((-way.z, 0, way.x))
    loops = [[at + up * s * deep / 2 + Vector((0, t * thick / 2, 0)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for at in (a, b)]
    lofted(name, loops, material)
    out = -1 if y < 0 else 1
    for at, r in zip((a, b), eyes):
        if r:
            disc(name + " eye", (at.x, at.z), r, y - out * thick, y + out * thick * 0.8, material, 24)
            disc(name + " pin", (at.x, at.z), r * 0.42, y, y + out * thick * 1.5, material, 12)


def rod(name, a, b, y, deep, mats, thick=0.035, ends=(0.11, 0.11)):
    """A fluted rod: a dull web between two polished flanges, swelling into the boss at each end."""
    a, b = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
    way = (b - a).normalized()
    up = Vector((-way.z, 0, way.x))
    out = math.copysign(1, y)
    flat = lambda v: (v.x, v.z)
    link(name + " web", flat(a), flat(b), y, deep - 0.03, mats["flute"], thick=thick * 0.6)
    for side in (-1, 1):
        edge = up * side * (deep / 2 - 0.014)
        bar(name + " flange", [a + edge + Vector((0, y + out * thick * 0.3, 0)), b + edge + Vector((0, y + out * thick * 0.3, 0))], (0.017, 0.015), mats["rod"], sides=12, across=(0, 1, 0))
    for at, r, along in ((a, ends[0], way), (b, ends[1], -way)):
        if not r:
            continue
        # The neck: the rod widens into its boss.
        neck = [[at + along * d + up * h * k + Vector((0, y + t * thick / 2, 0)) for k, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                for d, h in ((r * 2.1, deep / 2), (r * 1.3, deep / 2 + 0.008), (r * 0.6, r * 0.92))]
        lofted(name + " neck", neck, mats["rod"])
        boss((at.x, at.z), r, y, thick, mats)


def boss(at, r, y, thick, mats):
    """A rod's end: its eye, a ringed pin with its nut, and the oil cup on top."""
    out = math.copysign(1, y)
    face = y + out * thick / 2
    disc("boss", at, r, y - out * thick / 2, face + out * 0.012, mats["rod"], 32)
    hoop("boss ring", at, [(r * 0.66, face + out * 0.012), (r * 0.66, face + out * 0.028), (r * 0.5, face + out * 0.028), (r * 0.5, face + out * 0.012)], mats["rod"], sides=32)
    disc("pin nut", at, r * 0.32, face, face + out * 0.05, mats["tyre"], 8)
    block("oil cup", at[0] - 0.03, at[0] + 0.03, *sorted((y - 0.02, face)), at[1] + r - 0.01, at[1] + r + 0.05, mats["rod"], ease=0.008)


def flute(name, a, b, y, deep, material, thick=0.035):
    """The groove milled along a rod's face."""
    way = (Vector(b) - Vector(a)).normalized() * 0.19
    face = y + math.copysign(thick / 2, y)
    link(name, tuple(Vector(a) + way), tuple(Vector(b) - way), face, deep, material, thick=0.006)


def wheel(x, radius, spokes, mats, weight=None, pin=None, y=0.76):
    at = (x, radius)
    for s in (-1, 1):
        f = lambda v: s * v
        hoop("tyre", at, [(radius + 0.028, f(y - 0.072)), (radius + 0.028, f(y - 0.045)), (radius, f(y - 0.038)), (radius - 0.006, f(y + 0.065)),
                          (radius - 0.065, f(y + 0.065)), (radius - 0.065, f(y - 0.072))], mats["tyre"])
        hoop("rim", at, [(radius - 0.063, f(y - 0.05)), (radius - 0.063, f(y + 0.05)), (radius - 0.14, f(y + 0.038)), (radius - 0.14, f(y - 0.05))], mats["wheel"])
        hub = radius * (0.2 if radius > 0.8 else 0.34)
        disc("hub", at, hub, s * (y - 0.07), s * (y + 0.07), mats["wheel"])
        disc("axle cap", at, hub * 0.45, s * (y + 0.06), s * (y + 0.09), mats["wheel"])
        hoop("boss rim", at, [(hub, f(y + 0.055)), (hub, f(y + 0.085)), (hub * 0.82, f(y + 0.085)), (hub * 0.82, f(y + 0.055))], mats["wheel"], sides=32)
        for i in range(spokes):
            a = math.tau * (i + 0.5) / spokes
            end = lambda r: (x + r * math.cos(a), s * (y - 0.005), radius + r * math.sin(a))
            bar("spoke", [end(hub * 0.8), end(radius - 0.12)], (radius * 0.036 + 0.004, 0.028), mats["wheel"], sides=12, across=(-math.sin(a), 0, math.cos(a)))
        if weight:
            # A crescent in the rim, opposite that side's crank.
            back = weight[0 if s < 0 else 1]
            loops = []
            for i in range(17):
                a = back - 0.75 + 1.5 * i / 16
                inner = radius - 0.14 - 0.2 * math.sin(math.pi * i / 16) - 0.005
                loops.append([(x + r * math.cos(a), s * v, radius + r * math.sin(a)) for r, v in
                              ((radius - 0.12, y - 0.03), (radius - 0.12, y + 0.045), (inner, y + 0.045), (inner, y - 0.03))])
            lofted("balance weight", loops, mats["wheel"])
    if pin:
        for s, (px, pz) in zip((-1, 1), pin):
            link("crank web", at, (px, pz), s * (y + 0.06), 0.17, mats["wheel"], thick=0.05, eyes=(0.14, 0.13))


AXLES = {"bogie": (1.37, 3.27), "drive": (4.95, 7.16, 9.37), "trail": 12.27, "tender": (15.06, 16.69, 18.31, 19.94)}
CRANK, THROW = 0.33, 0.17
# Where each side's pin stands: the left one low, as photographed; the right a third of a turn on.
PHASE = (math.radians(-65), math.radians(175))
CONNECTING = 3.29


def pins(x):
    return [(x + CRANK * math.cos(a), 1.016 + CRANK * math.sin(a)) for a in PHASE]


def eccentric_pin(i):
    """The return crank's pin: a quarter turn behind the main crank, for the inside-admission valves."""
    a = PHASE[i] - math.pi / 2
    return (AXLES["drive"][1] + THROW * math.cos(a), 1.016 + THROW * math.sin(a))


# Walschaerts gear: the expansion link's foot at mid swing and its head, about the trunnion between them;
# the die below the trunnion (forward gear, direct for inside admission); and up the combination lever from
# the union link to the valve spindle's pin and on to the radius rod's.
LINK_FOOT, LINK_HEAD, TRUNNION_Z = Vector((5.30, 1.07)), Vector((5.20, 1.68)), 1.42
TRUNNION = LINK_FOOT.lerp(LINK_HEAD, (TRUNNION_Z - LINK_FOOT.y) / (LINK_HEAD.y - LINK_FOOT.y))
FOOT_ARM, DIE_ARM = (LINK_FOOT - TRUNNION).length, 0.11
TO_SPINDLE, TO_RADIUS, SPINDLE_Z, UNION = 0.62, 0.69, 1.38, 0.42
ECCENTRIC_ROD = Vector((AXLES["drive"][1], 1.016)).__sub__(TRUNNION - Vector((0, FOOT_ARM))).length
RADIUS_ROD = (Vector((AXLES["drive"][1] - CONNECTING - UNION, SPINDLE_Z - TO_SPINDLE + TO_RADIUS))
              - (TRUNNION - Vector((0, DIE_ARM)))).length


def crosshead(i):
    """The crosshead's X: the piston works level at z 1.0, the connecting rod's length from the crank pin."""
    d2 = pins(AXLES["drive"][1])[i]
    return d2[0] - math.sqrt(CONNECTING**2 - (1.0 - d2[1]) ** 2)


def valve_gear(i):
    """(the link's foot, the die, the lever's foot, its radius rod pin) as one side's gear stands."""
    way = Vector(eccentric_pin(i)) - TRUNNION
    d = way.length
    along = (FOOT_ARM**2 - ECCENTRIC_ROD**2 + d * d) / (2 * d)
    across = math.sqrt(FOOT_ARM**2 - along**2)
    u = way / d
    tail = min((TRUNNION + u * along + Vector((-u.y, u.x)) * k * across for k in (-1, 1)), key=lambda p: p.y)
    die = TRUNNION + (tail - TRUNNION).normalized() * DIE_ARM
    drop = Vector((crosshead(i), 0.8))

    def lever(x, lean):
        up = Vector((math.sin(lean), math.cos(lean)))
        foot = Vector((x, SPINDLE_Z - TO_SPINDLE * up.y))
        return foot, foot + up * TO_RADIUS

    def error(x, lean):
        foot, pin = lever(x, lean)
        return (foot - drop).length - UNION, (pin - die).length - RADIUS_ROD

    x, lean, h = drop.x - UNION, 0.0, 1e-4
    for _ in range(12):
        a, b = error(x, lean)
        ax, bx = ((v - w) / h for v, w in zip(error(x + h, lean), (a, b)))
        al, bl = ((v - w) / h for v, w in zip(error(x, lean + h), (a, b)))
        det = ax * bl - al * bx
        x, lean = x - (a * bl - al * b) / det, lean - (ax * b - a * bx) / det
    assert max(map(abs, error(x, lean))) < 1e-4, "valve gear does not close"
    return (tail, die, *lever(x, lean))


def running_gear(mats):
    steel, dark, red = mats["rod"], mats["frame"], mats["wheel"]
    for x in AXLES["bogie"]:
        wheel(x, 0.483, 10, mats)
    for x in AXLES["drive"]:
        wheel(x, 1.016, 20, mats, weight=[p + math.pi for p in PHASE], pin=pins(x))
    wheel(AXLES["trail"], 0.559, 12, mats)
    for x in AXLES["tender"]:
        wheel(x, 0.635, 12, {**mats, "tyre": mats["frame"], "wheel": mats["dull wheel"]})
    for x in (*AXLES["bogie"], *AXLES["drive"], AXLES["trail"], *AXLES["tender"]):
        disc("axle", (x, 0.483 if x < 4 else 1.016 if x < 10 else 0.6), 0.09, -0.72, 0.72, dark, 16)
    # Frames between the wheels, the ashpan and what's under the cab.
    block("frames", 0.55, 13.2, -0.56, 0.56, 0.72, 1.35, dark)
    block("deep frames", 3.9, 10.3, -0.5, 0.5, 0.5, 0.72, dark)
    block("inside motion", 3.6, 6.6, -0.4, 0.4, 0.36, 0.5, dark, ease=0.04)
    block("bogie frame", 0.75, 3.9, -0.66, 0.66, 0.36, 0.62, dark)
    block("ashpan", 10.3, 11.6, -0.62, 0.62, 0.32, 0.9, dark, ease=0.06)
    for s in (-1, 1):
        # One side's motion.
        i = 0 if s < 0 else 1
        y = lambda v: s * v
        d1, d2, d3 = (pins(x)[i] for x in AXLES["drive"])
        rod("coupling rod", d1, d2, y(0.93), 0.12, mats, ends=(0.11, 0.12))
        rod("coupling rod", d2, d3, y(0.93), 0.12, mats, ends=(0.0, 0.11))
        cross = (crosshead(i), 1.0)
        rod("connecting rod", cross, d2, y(1.02), 0.15, mats, thick=0.045, ends=(0.075, 0.145))
        # The crosshead hangs from three slide bars, all above the piston rod: a small steel block with
        # a bronze drop arm under it.
        block("crosshead", cross[0] - 0.11, cross[0] + 0.11, *sorted((y(0.95), y(1.05))), 0.93, 1.15, mats["rod"], ease=0.03)
        block("crosshead slipper", cross[0] - 0.17, cross[0] + 0.17, *sorted((y(0.93), y(1.07))), 1.15, 1.24, mats["brass"], ease=0.015)
        for z, v in ((1.26, 1.02), (1.19, 0.93), (1.19, 1.09)):
            link("slide bar", (3.3, z), (4.6, z), y(v), 0.035, steel, thick=0.05)
        bar("piston rod", [(3.1, y(1.02), 1.0), (cross[0], y(1.02), 1.0)], 0.04, steel)
        bar("cylinder", [(2.35, y(0.98), 1.12), (3.25, y(0.98), 1.12)], 0.22, dark, sides=40)
        bar("cylinder cover", [(3.25, y(0.98), 1.04), (3.32, y(0.98), 1.04)], 0.14, dark, sides=32)
        bar("valve chest", [(2.4, y(0.93), 1.45), (3.3, y(0.93), 1.45)], 0.17, dark)
        # Walschaerts: the return crank off the middle pin, its eccentric rod forward to the foot of the
        # expansion link, the radius rod on to the combination lever, and the union link to the crosshead.
        ecc = eccentric_pin(i)
        foot, die, lever_foot, lever_pin = valve_gear(i)
        # The return crank: a tapered arm, a square-headed bolt on the pin, and the eccentric rod's bronze bearing.
        arm = Vector((ecc[0] - d2[0], 0, ecc[1] - d2[1])).normalized()
        across = Vector((-arm.z, 0, arm.x))
        lofted("return crank", [[Vector((end[0], y(v), end[1])) + across * k * half for k, v in ((-1, 1.085), (1, 1.085), (1, 1.135), (-1, 1.135))]
                                for end, half in ((d2, 0.095), (ecc, 0.055))], mats["rod"])
        disc("crank boss", d2, 0.1, y(1.08), y(1.14), steel, 32)
        block("crank bolt", d2[0] - 0.045, d2[0] + 0.045, *sorted((y(1.13), y(1.17))), d2[1] - 0.045, d2[1] + 0.045, steel, ease=0.006)
        block("crank oil cup", d2[0] - 0.06, d2[0] + 0.06, *sorted((y(1.08), y(1.13))), d2[1] + 0.09, d2[1] + 0.17, steel, ease=0.015)
        rod("eccentric rod", ecc, foot, y(1.16), 0.085, mats, thick=0.03, ends=(0.0, 0.055))
        disc("bearing", ecc, 0.105, y(1.13), y(1.19), mats["brass"], 40)
        hoop("bearing rim", ecc, [(0.107, y(1.175)), (0.107, y(1.2)), (0.088, y(1.2)), (0.088, y(1.175))], mats["brass"], sides=40)
        bar("bearing cap", [(ecc[0], y(1.19), ecc[1]), (ecc[0], y(1.235), ecc[1])], 0.068, mats["brass"], sides=32, domed=True)
        disc("bearing nut", ecc, 0.024, y(1.22), y(1.255), mats["tyre"], 8)
        disc("oiler", (ecc[0], ecc[1] + 0.062), 0.016, y(1.19), y(1.235), mats["brass"], 12)
        link("expansion link", foot, tuple(TRUNNION + (TRUNNION - foot) * ((LINK_HEAD - TRUNNION).length / FOOT_ARM)), y(1.07), 0.12, steel, thick=0.06, eyes=(0.0, 0.05))
        link("radius rod", tuple(lever_pin), tuple(die), y(1.12), 0.07, steel, eyes=(0.05, 0.055))
        link("combination lever", tuple(lever_pin + (lever_pin - lever_foot).normalized() * 0.05), tuple(lever_foot), y(1.15), 0.07, steel, eyes=(0.05, 0.045))
        link("union link", tuple(lever_foot), (cross[0], 0.8), y(1.11), 0.06, steel, eyes=(0.045, 0.045))
        link("drop arm", (cross[0], 1.0), (cross[0], 0.8), y(1.07), 0.085, mats["brass"], eyes=(0.0, 0.045))
        block("motion bracket", 5.75, 6.05, *sorted((y(0.62), y(1.0))), 1.25, 1.55, dark)
        # Brake blocks ahead of each driver, with their hangers, and the sand pipes.
        for x in AXLES["drive"]:
            shoe = [(x - 1.07 * math.cos(t), y(0.76), 1.016 + 1.07 * math.sin(t)) for t in (math.radians(v) for v in range(-32, 13, 11))]
            bar("brake block", shoe, (0.04, 0.065), dark, sides=8, across=(0, 1, 0))
            link("brake hanger", (x - 1.04, 0.3), (x - 1.12, 1.25), y(0.87), 0.075, mats["tyre"], eyes=(0.07, 0.05))
            bar("sand pipe", smooth([(x - 1.26, y(0.9), 1.2), (x - 1.2, y(0.9), 0.55), (x - 1.05, y(0.86), 0.28), (x - 0.82, y(0.78), 0.1)]), 0.028, mats["tyre"], sides=10)
        for dz in (0.24,):
            bar("brake rod", [(3.85, y(0.62), dz), (8.4, y(0.62), dz)], 0.022, mats["tyre"], sides=10)
        for x in AXLES["drive"]:
            for k in range(6):
                block("driving spring", x - 0.5 + 0.045 * (5 - k), x + 0.5 - 0.045 * (5 - k), *sorted((y(0.58), y(0.68))), 0.42 + 0.033 * k, 0.446 + 0.033 * k, mats["tyre"], ease=0.003)
        drain_pipes(s, mats)
        # The trailing truck's outside frame, its spring, and the injector pipes under the cab.
        block("trailing frame", 11.45, 13.45, *sorted((y(0.93), y(1.02))), 0.68, 1.22, dark)
        block("trailing axlebox", 12.05, 12.49, *sorted((y(0.98), y(1.1))), 0.38, 0.78, dark, ease=0.05)
        for k in range(5):
            block("trailing spring", 11.75 + 0.06 * k, 12.79 - 0.06 * k, *sorted((y(1.02), y(1.09))), 0.82 + 0.035 * k, 0.85 + 0.035 * k, dark, ease=0.003)
        # The injector's overflow, out of the trailing frame to an open end under the cab step.
        bar("overflow", smooth([(12.7, y(0.98), 0.80), (12.9, y(1.10), 0.66), (13.08, y(1.14), 0.52), (13.45, y(1.14), 0.47)], 8), 0.028, mats["copper"], sides=10)
        bar("overflow strap", [(13.2, y(1.04), 0.55), (13.2, y(1.14), 0.50)], (0.03, 0.012), mats["frame"], sides=8, across=(1, 0, 0))


def drain_pipes(s, mats):
    """The cylinder drain cocks' pipes, led forward from two unions under the casing to open ends on the guard iron."""
    copper, brass, dark = mats["copper"], mats["brass"], mats["frame"]
    y = lambda v: s * v

    def run(points, out=0.95):
        # In to the guard iron over the last of the run, inside the flange's reach no sooner.
        way = smooth([(X, y(out), z) for X, z in points], 8)
        bar("drain pipe", [Vector((p.x, y(out - 0.15 * ease((1.0 - p.x) / 0.35)), p.z)) for p in way], 0.019, copper, sides=10)

    low = [(1.7, 0.42), (1.2, 0.42), (1.0, 0.425), (0.85, 0.45), (0.7, 0.455), (0.47, 0.455)]
    # From the rear union: one back round a loop and forward low, one down and forward over it.
    run([(2.91, 0.68), (3.04, 0.68), (3.13, 0.64), (3.15, 0.55), (3.10, 0.45), (2.95, 0.42), (2.5, 0.42), *low])
    run([(2.73, 0.68), (2.65, 0.67), (2.55, 0.60), (2.45, 0.50), (2.32, 0.46), (1.9, 0.458), *[(X, z + 0.038) for X, z in low]])
    # The front union's pipe joins the upper one.
    run([(2.22, 0.69), (2.13, 0.68), (2.05, 0.60), (1.97, 0.50), (1.86, 0.458), (1.7, 0.458)])
    for x in (2.82, 2.31):
        bar("drain union", [(x - 0.09, y(0.95), 0.685), (x + 0.09, y(0.95), 0.685)], 0.042, brass, sides=14)
        for dx in (-0.075, 0.075):
            bar("union nut", [(x + dx - 0.022, y(0.95), 0.685), (x + dx + 0.022, y(0.95), 0.685)], 0.054, brass, sides=6)
        # Hung by a strap from the casing's foot, and fed from inside it by the cock on the cylinder.
        block("union strap", x - 0.03, x + 0.03, *sorted((y(0.9), y(1.0))), 0.71, SKIRT_FOOT(x) + 0.03, dark, ease=0.006)
        bar("drain cock", [(x, y(0.95), 0.71), (x, y(0.9), 0.80), (x, y(0.78), 0.90)], 0.03, dark, sides=8)
    for x in (1.52, 1.31):
        block("pipe clip", x - 0.018, x + 0.018, *sorted((y(0.925), y(0.975))), 0.39, 0.49, brass, ease=0.004)
    # A stay from the bogie frame between its wheels.
    block("pipe stay", 2.06, 2.11, *sorted((y(0.62), y(0.975))), 0.40, 0.44, dark, ease=0.006)
    block("pipe clip", 2.055, 2.115, *sorted((y(0.925), y(0.975))), 0.39, 0.49, dark, ease=0.004)
    # The guard iron, a stepped plate off the frame ahead of the wheel, with the pipes' ends clamped to it.
    profile = ((0.66, 0.80), (0.76, 0.80), (0.76, 0.64), (0.70, 0.54), (0.68, 0.30), (0.63, 0.09), (0.58, 0.09), (0.57, 0.30), (0.56, 0.56), (0.66, 0.66))
    lofted("guard iron", [[(x, y(v), z) for x, z in profile] for v in (0.745, 0.775)], mats["guard"])
    block("guard arm", 0.68, 0.76, *sorted((y(0.5), y(0.75))), 0.72, 0.80, dark, ease=0.006)
    block("pipe clamp", 0.60, 0.65, *sorted((y(0.77), y(0.822))), 0.425, 0.52, mats["guard"], ease=0.004)


def buffer_head(at, radius, material):
    """A head domed toward -X, with a turned rim."""
    x, y, z = at
    loops = [[(x + d, y + radius * k * math.cos(a), z + radius * k * math.sin(a)) for a in (math.tau * i / 40 for i in range(40))]
             for d, k in ((0.065, 0.92), (0.06, 1.0), (0.032, 1.0), (0.022, 0.93), (0.026, 0.86), (0.012, 0.62), (0.003, 0.3), (0.0, 0.0))]
    lofted("buffer head", loops, material)


def hose(points, mats):
    way = smooth(points, 10)
    bar("hose", way, 0.028, mats["frame"], sides=12)
    for p in way[3:-3:2]:
        bar("hose rib", [p - Vector((0, 0, 0.007)), p + Vector((0, 0, 0.007))], 0.037, mats["frame"], sides=12)


def cock(name, x, y, z, material):
    bar(name, [(x, y - 0.05, z), (x, y + 0.05, z)], 0.032, material, sides=10)
    bar(name + " handle", [(x - 0.02, y, z), (x - 0.05, y + 0.02, z + 0.11)], 0.012, material, sides=8)


def front(mats):
    black, blue, steel = mats["black"], mats["skirt"], mats["buffer"]
    block("buffer beam", 0.56, 0.7, -0.68, 0.68, 0.9, 1.22, black)
    for s in (-1, 1):
        at = lambda x: (x, s * 0.875, 1.09)
        bar("buffer shank", [at(0.6), at(0.2)], 0.115, blue)
        bar("buffer spindle", [at(0.22), at(0.06)], 0.085, steel)
        buffer_head((0.0, s * 0.875, 1.09), 0.183, steel)
        bar("lamp iron", [(0.55, s * 0.78, 1.55), (0.5, s * 0.8, 1.8)], (0.03, 0.01), black, sides=8, across=(0, 1, 0))
    # The hoses and cocks hang on the engine's right of the coupling.
    hose([(0.52, 0.5, 1.06), (0.3, 0.5, 1.1), (0.24, 0.52, 0.85), (0.27, 0.48, 0.55), (0.42, 0.36, 0.5)], mats)
    hose([(0.52, 0.3, 0.92), (0.34, 0.31, 0.86), (0.25, 0.34, 0.62), (0.34, 0.26, 0.46), (0.5, 0.18, 0.56)], mats)
    cock("red cock", 0.34, 0.5, 0.95, mats["cock red"])
    cock("yellow cock", 0.3, 0.3, 0.9, mats["cock yellow"])
    bar("brake pipe", smooth([(0.55, 0.62, 0.92), (0.4, 0.45, 0.82), (0.42, 0.15, 0.8), (0.56, 0.05, 0.86)]), 0.022, mats["cock red"], sides=10)
    # The screw coupling, hung back up on the draw hook, all of it below the lettering on the door.
    bar("draw hook", smooth([(0.56, 0, 1.0), (0.42, 0, 0.97), (0.33, 0, 1.0), (0.33, 0, 1.07), (0.39, 0, 1.09)]), (0.042, 0.03), steel, sides=12, across=(0, 1, 0))
    for y, low, x in ((-0.055, 0.74, 0.21), (0.055, 0.74, 0.21), (-0.035, 0.6, 0.24), (0.035, 0.6, 0.24)):
        bar("coupling link", smooth([(0.34, y * 0.4, 1.05), (x + 0.09, y, 0.93), (x + 0.09, y, low), (x + 0.11, 0, low - 0.06)]), 0.02, steel, sides=10)
    bar("coupling screw", [(0.3, -0.09, 0.74), (0.3, 0.09, 0.74)], 0.03, steel, sides=10)
    bar("coupling tommy bar", [(0.28, 0, 0.74), (0.27, 0.02, 0.52)], 0.014, steel, sides=8)


def on_front(z, y, proud=0.0):
    """The point of the front sheet at height z, `proud` ahead of it."""
    lo, hi = FRONT, 3.4
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if casing_top(mid, y) < z else (lo, mid)
    return (lo - proud, y, z)


def door(mats):
    """The front sheet's door and the plate under it: flush joints, hinges, rivets and lamp irons."""
    black, iron = mats["black"], mats["frame"]

    def stud(z, y):
        at = on_front(z, y)
        rivet((at[0] - 0.001, at[1], at[2]), (-1, 0, 0), black, 0.011)

    for z in (1.76, 2.19, 3.24):
        bar("seam", [on_front(z, DOOR(z) * (i / 12 - 1), -0.0022) for i in range(25)], 0.0028, iron, sides=6)
    for side in (-1, 1):
        bar("seam", [on_front(z, side * DOOR(z), -0.0022) for z in (1.76 + 1.48 * i / 40 for i in range(41))], 0.0028, iron, sides=6)
        for y in (0.448, 0.0):
            bar("hinge", [on_front(1.763, side * y - 0.055, 0.012), on_front(1.763, side * y + 0.055, 0.012)], 0.018, iron, sides=10)
        for y in (0.58, 0.0):
            bar("hinge", [on_front(3.24, side * y - 0.04, 0.008), on_front(3.24, side * y + 0.04, 0.008)], 0.01, iron, sides=8)
        for z in (0.96 + 0.074 * i for i in range(11)):
            for y in (0.52, 0.575):
                stud(z, side * y)
        for i in range(5):
            stud(1.718, side * 0.125 * i)
            stud(3.31, side * 0.19 * i)
        for z in (3.16, 3.04, 2.92):
            stud(z, side * (DOOR(z) - 0.04))
    for z in (1.62, 2.95):
        at = Vector(on_front(z, 0, 0.04))
        bar("lamp iron", [at + Vector((0, 0, -0.11)), at + Vector((0, 0, 0.11))], (0.028, 0.012), black, sides=8, across=(0, 1, 0))


def chimney(mats):
    """The double chimney's casing: level on top, rounded ahead, its foot swept out into the casing and its tail dropping into it."""
    # Satin, as the soot leaves it: gloss would mirror the brass whistle like loose parts at its foot.
    black = mats["soot"]
    front_r, back_r, x0, x1, flare_out, flare_up = 0.255, 0.18, 1.99, 3.63, 0.105, 0.16
    top = curve([(1.99, 4.012), (2.1, 4.026), (2.6, 4.032), (3.0, 4.035), (3.2, 4.008), (3.36, 3.996), (3.47, 3.992), (3.495, 3.982), (3.507, 3.958), (3.525, 3.932), (3.555, 3.905), (3.59, 3.889), (3.63, 3.882)])

    def outline(grow):
        # The sweep belongs to the front: the tail's sides are nearly flat, or their slats would be buried in it.
        at = lambda x: grow * (1 - 0.85 * ease((x - 2.4) / 0.5))
        a, b = x0 + front_r, x1 - back_r
        pts = [(a + (front_r + grow) * math.cos(math.radians(v)), (front_r + grow) * math.sin(math.radians(v))) for v in range(270, 89, -10)]
        pts += [(a + (b - a) * i / 14, front_r + grow + (back_r - front_r) * i / 14) for i in range(1, 14)]
        pts += [(b + (back_r + grow) * math.sin(math.radians(v)), (back_r + grow) * math.cos(math.radians(v))) for v in range(0, 181, 10)]
        pts += [(b - (b - a) * i / 14, -(back_r + (front_r - back_r) * i / 14 + grow)) for i in range(1, 14)]
        return [(x, y - math.copysign(grow - at(x), y) if abs(y) > 1e-6 else y) for x, y in pts]

    # The foot is one hollow curve that leaves the casing tangentially.
    loops = []
    for i in range(19):
        t = math.radians(5 * i)
        loops.append([(x, y, min(casing_top(x, y) - 0.004 + flare_up * (1 - math.cos(t)), top(x) - 0.04 + 0.001 * i)) for x, y in outline(flare_out * (1 - math.sin(t)))])
    for grow, dz in ((0.0, -0.016), (0.008, -0.01), (0.008, -0.003), (0.0, 0.0), (-0.025, 0.001)):
        loops.append([(x, y, top(x) + dz) for x, y in outline(grow)])
    lofted("chimney", loops, black)
    # The edge of the plate its foot is riveted down by.
    for x in (2.36, 2.94):
        # Laid on the sloping top, or a level lid would stand proud of it and show from below.
        ring = [(x + 0.17 * math.cos(t), 0.17 * math.sin(t)) for t in (math.tau * i / 32 for i in range(32))]
        made("chimney bore", [(u, v, top(u) + 0.006) for u, v in ring], [tuple(range(32))], [mats["hole"]])
    # Seven upright slots high in each side of the tail, their heads leaning a little forward, each with a lip that catches
    # the light.
    for s in (-1, 1):
        for x in (2.945 + 0.045 * i for i in range(7)):
            y = s * (front_r + (back_r - front_r) * (x - x0 - front_r) / (x1 - back_r - x0 - front_r) - 0.0082)
            for dx, r, m in ((0.0, 0.009, mats["hole"]), (0.016, 0.0035, mats["slot lip"])):
                bar("chimney slot", [(x + dx - 0.008, y, top(x) - 0.045), (x + dx, y, top(x) - 0.15)], r, m, sides=8)
    brass = mats["brass"]
    bar("whistle stem", [(1.83, 0, 3.22), (1.83, 0, 3.49)], 0.022, mats["dark steel"], sides=12)
    bar("whistle valve", [(1.83, 0, 3.34), (1.83, 0, 3.42)], 0.04, mats["dark steel"], sides=12)
    bar("whistle cup", [(1.83, 0, 3.465), (1.83, 0, 3.505)], 0.058, brass, sides=20)
    bar("whistle neck", [(1.83, 0, 3.50), (1.83, 0, 3.53)], 0.022, mats["hole"], sides=12)
    bar("whistle bell", [(1.83, 0, 3.525), (1.83, 0, 3.70)], 0.053, brass, sides=20)
    bar("whistle cap", [(1.83, 0, 3.70), (1.83, 0, 3.715)], 0.06, brass, sides=20)
    bar("whistle finial", [(1.83, 0, 3.715), (1.83, 0, 3.75)], 0.012, mats["dark steel"], sides=8)


# The front window, on the cab front: (distance in from the corner along the plate, z), traced from two photos.
FRONT_WINDOW = [(0.03, 2.94), (0.03, 3.20), (0.05, 3.25), (0.12, 3.31), (0.30, 3.42), (0.50, 3.52), (0.56, 3.535), (0.59, 3.50),
                (0.56, 3.40), (0.48, 3.20), (0.40, 3.04), (0.34, 2.96), (0.29, 2.94)]
# The two side windows, (x0, x1); both z 2.56 to 3.16.
SIDE_WINDOWS = [(12.02, 12.50), (12.67, 13.16)]


def rounded(x0, x1, z0, z1, r):
    return [(cx + r * math.cos(math.radians(a + d)), cz + r * math.sin(math.radians(a + d)))
            for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)) for d in (0, 22, 45, 68, 90)]


def plate(name, points, material):
    """A flat polygon, seen from either side."""
    made(name, points, [tuple(range(len(points)))], [material])


def outline(name, points, radius, material):
    bar(name, [*points, points[0], points[1]], radius, material, sides=8)


def cab(mats):
    blue, silver = mats["skirt"], mats["buffer"]
    for s in (-1, 1):
        out = Vector((CAB_FACE[1], -s * CAB_FACE[0], 0))
        on_face = lambda d, z, proud: Vector((CAB_CORNER + CAB_FACE[0] * d, s * (CAB_HALF + CAB_FACE[1] * d), z)) + out * proud
        plate("front window", [on_face(d, z, 0.008) for d, z in FRONT_WINDOW], mats["front glass"])
        outline("front window frame", [on_face(d, z, 0.012) for d, z in FRONT_WINDOW], 0.018, silver)

        at = lambda X, z, proud: Vector((X, s * (casing_y(X, z) + proud), z))
        front, rear = SIDE_WINDOWS
        for x0, x1 in SIDE_WINDOWS:
            outline("window beading", [at(X, z, 0.006) for X, z in rounded(x0, x1, 2.56, 3.16, 0.08)], 0.015, blue)
        # The front one is glazed in a wooden sash; the rear one's pane is slid open on to the dark cab.
        plate("side window", [at(X, z, 0.004) for X, z in rounded(*front, 2.56, 3.16, 0.08)], mats["glass"])
        outline("window sash", [at(X, z, 0.008) for X, z in rounded(front[0] + 0.035, front[1] - 0.035, 2.595, 3.125, 0.055)], 0.011, mats["wood"])
        plate("window opening", [at(X, z, 0.004) for X, z in rounded(*rear, 2.56, 3.16, 0.08)], mats["cab inside"])
        # The draught screen on the post between them, standing out at an angle.
        screen = [at(12.585 + dx, z, off) for dx, z, off in ((0.0, 2.66, 0.02), (0.0, 3.06, 0.02), (0.11, 3.06, 0.13), (0.11, 2.66, 0.13))]
        plate("draught screen", screen, mats["front glass"])
        outline("draught screen frame", screen, 0.01, silver)
        bar("cab gutter", [at(X, 3.275, 0.008) for X in (CAB_CORNER, 12.5, 13.0, CAB_BACK)], 0.018, mats["roof"], sides=8)
        # The side is cut back behind the windows, open to the tender.
        way = [at(X, z, 0.008) for X, z in ((CAB_BACK, 2.45), (13.34, 2.58), (13.31, 3.05), (13.26, 3.18), (CAB_BACK, 3.24))]
        lofted("cab doorway", [way, [p - Vector((0, s * 0.03, 0)) for p in way]], mats["hole"])
        bar("cab rail", [at(11.95, 2.47, 0.03), at(13.22, 2.47, 0.03)], 0.018, silver, sides=10)
        for X in (13.40, 13.66):
            bar("cab handrail", [(X, s * 1.33, 1.45), (X, s * 1.33, 2.75)], 0.022, mats["rod"], sides=10)
        for z in (0.45, 0.85):
            block("cab step", 13.18, 13.62, *sorted((s * 1.05, s * 1.36)), z, z + 0.04, mats["frame"], ease=0.008)
        link("step plate", (13.2, 0.42), (13.2, 1.35), s * 1.04, 0.05, mats["frame"])
        link("step plate", (13.6, 0.42), (13.6, 1.35), s * 1.04, 0.05, mats["frame"])
    block("cab floor", 11.6, 13.6, -1.2, 1.2, 1.24, 1.32, mats["frame"])


def tender(mats):
    blue, black, dark = mats["skirt"], mats["black"], mats["frame"]
    def body_loop(X, w, top, r=0.22):
        return [(X, -w, 1.36), *[(X, -(w - r) - r * math.cos(t), top - r + r * math.sin(t)) for t in (math.radians(v) for v in range(0, 91, 10))],
                *[(X, (w - r) + r * math.cos(t), top - r + r * math.sin(t)) for t in (math.radians(v) for v in range(90, -1, -10))], (X, w, 1.36)]
    lofted("tender", [body_loop(13.75, 1.32, 3.20), body_loop(13.99, 1.34, 3.33), body_loop(20.2, 1.34, 3.31), body_loop(20.5, 1.31, 3.28)], blue)
    # The coping that turns in over the sides, the coal between, and the filler's hump behind it.
    grey = mats["roof"]
    for s in (-1, 1):
        lofted("tender coping", [[(X, s * y, 3.26 + (z - 3.26) * h) for y, z in ((1.337, 3.26), (1.332, 3.35), (1.30, 3.43), (1.23, 3.50), (1.12, 3.535), (0.98, 3.54), (0.96, 3.26))]
                                 for X, h in ((14.0, 0.25), (14.25, 0.6), (14.8, 1.0), (19.9, 1.0), (20.3, 0.8), (20.45, 0.35))], grey)
        bar("tender beading", [(14.0, s * 1.345, 3.19), (20.45, s * 1.345, 3.19)], 0.018, blue, sides=8)
    block("tender deck", 14.0, 20.45, -1.0, 1.0, 3.22, 3.3, dark)
    # The hood at the back: a low hump swept up out of the top sheet, with an arched mouth in each flank.
    rise = curve([(18.35, 0.0), (18.7, 0.12), (19.05, 0.30), (19.55, 0.38), (20.05, 0.30), (20.4, 0.04)])
    flank = lambda h, z: 1.04 - 0.14 * (z - 3.48) / max(h, 0.01)
    hood = []
    for X in (18.35 + 2.05 * i / 40 for i in range(41)):
        h = rise(X) + 0.01
        half = [(-1.04, 3.48), (-0.97, 3.48 + 0.55 * h), (-0.89, 3.48 + 0.84 * h), (-0.76, 3.48 + 0.97 * h), (-0.5, 3.48 + 1.04 * h), (-0.25, 3.48 + 1.06 * h)]
        hood.append([(X, y, z) for y, z in half + [(-y, z) for y, z in half[::-1]]])
    lofted("tender hood", hood, grey)
    for side in (-1, 1):
        arch = [(19.55 - 0.56 * math.cos(math.radians(v)), 3.54 + 0.22 * math.sin(math.radians(v))) for v in range(0, 181, 6)]
        at = lambda X, z, off: (X, side * (flank(rise(X) + 0.01, z) + off), z)
        rows = [[at(X, 3.54 + (z - 3.54) * k / 6, 0.012) for k in range(7)] for X, z in arch]
        made("hood mouth", [v for r in rows for v in r], [(i * 7 + k, (i + 1) * 7 + k, (i + 1) * 7 + k + 1, i * 7 + k + 1) for i in range(len(arch) - 1) for k in range(6)], [mats["hole"]])
        bar("hood lip", [at(X, z, 0.014) for X, z in arch], 0.022, grey, sides=8)
    # A low heap of coal ahead of it.
    jit = lambda i, k: (i * k) % 1
    for i in range(520):
        u, v = jit(i, 0.7549), jit(i, 0.5698)
        x, y = 15.6 + 3.2 * u, -0.9 + 1.8 * v
        z = 3.3 + 0.46 * math.sin(math.pi * min(1.0, u * 0.95)) ** 0.7 * (1 - (y / 1.0) ** 2) + 0.035 * jit(i, 0.3247)
        r = 0.035 + 0.045 * jit(i, 0.618) ** 2
        corners = [(x + dx * r * (0.5 + jit(i + 7 * n, 0.4142)), y + dy * r * (0.5 + jit(i + 11 * n, 0.7320)), z + dz * r * (0.4 + jit(i + 13 * n, 0.2361)))
                   for n, (dz, dx, dy) in enumerate((a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1))]
        made("coal", corners, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], [mats["coal"]])
    block("tender footplate", 13.7, 20.66, -1.3, 1.3, 1.22, 1.37, black)
    for s in (-1, 1):
        y = lambda a, b: sorted((s * a, s * b))
        block("tender frame", 13.8, 20.64, *y(0.92, 0.98), 0.66, 1.24, dark, ease=0.02)
        # The outside frame, hanging between the wheels.
        for x in (14.3, 15.875, 17.5, 19.125, 20.45):
            lofted("frame web", [[(x + k * half, s * v, z) for k, v in ((-1, 0.92), (1, 0.92), (1, 0.99), (-1, 0.99))] for half, z in ((0.13, 0.42), (0.22, 0.56), (0.42, 0.72))], dark)
        for x in AXLES["tender"]:
            block("horn guide", x - 0.27, x + 0.27, *y(0.93, 1.02), 0.36, 0.9, dark, ease=0.04)
            block("axlebox", x - 0.17, x + 0.17, *y(1.0, 1.15), 0.46, 0.82, dark, ease=0.05)
            disc("axlebox cover", (x, 0.635), 0.1, s * 1.12, s * 1.19, dark, 8)
            # A leaf spring, its longest leaf uppermost, on a hanger at each end.
            for k in range(7):
                half = 0.62 - 0.062 * k
                block("tender spring", x - half, x + half, *y(1.02, 1.13), 1.13 - 0.038 * k, 1.163 - 0.038 * k, dark, ease=0.003)
            for dx in (-0.6, 0.6):
                block("spring hanger", x + dx - 0.04, x + dx + 0.04, *y(1.0, 1.12), 0.86, 1.2, dark, ease=0.015)
                disc("hanger foot", (x + dx, 0.82), 0.065, s * 1.0, s * 1.14, dark, 12)
        bar("tender tie rod", [(14.3, s * 1.06, 0.42), (20.1, s * 1.06, 0.42)], (0.012, 0.045), dark, sides=8, across=(0, 1, 0))
        for x in (13.85, 20.22):
            bar("tender handrail", [(x, s * 1.39, 1.5), (x, s * 1.39, 2.9)], 0.022, mats["rod"], sides=10)
            for z in (1.5, 2.9):
                bar("handrail knob", [(x, s * 1.32, z), (x, s * 1.4, z)], 0.035, blue, sides=10)
        for z in (0.5, 0.85):
            block("tender step", 13.75, 14.15, *y(1.08, 1.36), z, z + 0.035, dark, ease=0.008)
        at = lambda x: (x, s * 0.875, 1.09)
        bar("tender buffer shank", [at(20.65), at(20.95)], 0.12, mats["red"])
        bar("tender buffer", [at(20.95), at(21.06)], 0.08, mats["buffer"])
        bar("tender buffer head", [at(21.06), at(21.12)], 0.183, dark, sides=40)
    block("tender beam", 20.52, 20.74, -1.3, 1.3, 0.92, 1.36, mats["red"])
    # The corridor's end: folded black bellows and the deep rusty frame that meets the coach.
    for x, w in ((20.48, 0.66), (20.6, 0.6), (20.72, 0.66), (20.84, 0.6)):
        for y0, y1, z0, z1 in ((-w, -w + 0.16, 1.36, 3.42), (w - 0.16, w, 1.36, 3.42), (-w, w, 3.26, 3.42)):
            block("bellows", x, x + 0.14, y0, y1, z0, z1, black, ease=0.03)
    for y0, y1, z0, z1 in ((-0.76, -0.58, 1.3, 3.5), (0.58, 0.76, 1.3, 3.5), (-0.76, 0.76, 3.3, 3.5), (-0.76, 0.76, 1.3, 1.48)):
        block("corridor frame", 20.95, 21.14, y0, y1, z0, z1, mats["rust"], ease=0.05)


# --- Lettering, plates and rails on the casing --------------------------------------------------


def ring(cx, cy, rx, ry, a0=0, a1=360, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + (abs(a1 - a0) < 360))]


# The engine's own figures, which no font here has: (width, outlines), in units of the figures' height.
FIGURES = {
    "№": (1.8, [[(0, 0), (0.26, 0), (0.26, 0.66), (0.82, 0), (1.08, 0), (1.08, 1), (0.84, 1), (0.84, 0.36), (0.28, 1), (0, 1)],
                ring(1.545, 0.69, 0.255, 0.31), ring(1.545, 0.69, 0.11, 0.14), [(1.47, 0), (1.76, 0), (1.76, 0.24), (1.47, 0.24)]]),
    "4": (0.95, [[(0.48, 0), (0.79, 0), (0.79, 0.25), (0.95, 0.25), (0.95, 0.48), (0.79, 0.48), (0.79, 1), (0.47, 1), (0, 0.48), (0, 0.25), (0.48, 0.25)],
                  [(0.24, 0.48), (0.48, 0.75), (0.48, 0.48)]]),
    "6": (0.9, [[*ring(0.45, 0.59, 0.45, 0.41, 35, 180), *ring(0.45, 0.33, 0.45, 0.33, 180, 450), (0.27, 0.6), *ring(0.46, 0.58, 0.22, 0.24, 170, 40)],
                 ring(0.46, 0.32, 0.21, 0.15)]),
    "A": (1.05, [[(0, 0), (0.27, 0), (0.34, 0.22), (0.71, 0.22), (0.78, 0), (1.05, 0), (0.67, 1), (0.38, 1)], [(0.41, 0.41), (0.525, 0.75), (0.64, 0.41)]]),
    "L": (0.86, [[(0, 0), (0.86, 0), (0.86, 0.18), (0.22, 0.18), (0.22, 1), (0, 1)]]),
    "N": (0.85, [[(0, 0), (0.21, 0), (0.21, 0.66), (0.64, 0), (0.85, 0), (0.85, 1), (0.64, 1), (0.64, 0.34), (0.22, 1), (0, 1)]]),
    "E": (0.86, [[(0, 0), (0.86, 0), (0.86, 0.18), (0.22, 0.18), (0.22, 0.41), (0.6, 0.41), (0.6, 0.6), (0.22, 0.6), (0.22, 0.81), (0.86, 0.81), (0.86, 1), (0, 1)]]),
    "R": (0.92, [[(0, 0), (0.22, 0), (0.22, 0.43), (0.42, 0.43), (0.66, 0), (0.92, 0), (0.66, 0.45), *ring(0.55, 0.715, 0.3, 0.285, -70, 90), (0, 1)],
                  [(0.22, 0.6), *ring(0.53, 0.715, 0.09, 0.11, -90, 90), (0.22, 0.825)]]),
}


def mesh_of(curve_data):
    obj = bpy.data.objects.new("words", curve_data)
    bpy.context.scene.collection.objects.link(obj)
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj)
    return me


def figures(text, height, width):
    """The engine's own lettering `height` high from (0, 0): its outlines, and its width, the gaps giving way to make
    it `width` wide."""
    own = sum(FIGURES[c][0] for c in text) * height
    gap = (width - own) / (len(text) - 1) if len(text) > 1 else 0.0
    outlines, at = [], 0.0
    for c in text:
        outlines += [[(at + u * height, v * height) for u, v in outline] for outline in FIGURES[c][1]]
        at += FIGURES[c][0] * height + gap
    return outlines, width if len(text) > 1 else own


def filled(outlines):
    data = bpy.data.curves.new("words", "CURVE")
    data.dimensions, data.fill_mode = "2D", "BOTH"
    for outline in outlines:
        spline = data.splines.new("POLY")
        spline.points.add(len(outline) - 1)
        for point, (u, v) in zip(spline.points, outline):
            point.co = (u, v, 0, 1)
        spline.use_cyclic_u = True
    return mesh_of(data)


def inside(p, outline):
    crossings = 0
    for (xa, ya), (xb, yb) in zip(outline, outline[1:] + outline[:1]):
        if (ya > p[1]) != (yb > p[1]) and p[0] < xa + (xb - xa) * (p[1] - ya) / (yb - ya):
            crossings += 1
    return crossings % 2 == 1


def lettering(name, text, height, width, at, face, side_shade, under_shade, deep):
    """Signwriter's block lettering: a face with a pale line round it, and the sides of a solid block running down to the
    right of it, `deep` each way. `at(u, v, proud)` places a point of the flat lettering."""
    outlines, wide = figures(text, height, width)

    def piece(points, proud, material):
        made(name, [at(u, v, proud, wide) for u, v in points], [tuple(range(len(points)))], [material])

    lay = 0
    for k, outline in enumerate(outlines):
        hole = sum(inside(outline[0], other) for m, other in enumerate(outlines) if m != k) % 2
        turn = sum(xa * yb - xb * ya for (xa, ya), (xb, yb) in zip(outline, outline[1:] + outline[:1]))
        way = -1 if (turn > 0) == bool(hole) else 1
        for (xa, ya), (xb, yb) in zip(outline, outline[1:] + outline[:1]):
            # The outward normal, and whether the block's side shows along this edge.
            nx, ny = way * (yb - ya), -way * (xb - xa)
            long = math.hypot(nx, ny)
            if long < 1e-9:
                continue
            nx, ny, lay = nx / long, ny / long, lay + 1
            if nx - ny > 1e-6:
                piece([(xa, ya), (xb, yb), (xb + deep, yb - deep), (xa + deep, ya - deep)], lay * 1e-5, side_shade if nx > -ny else under_shade)
            line = 0.018 * height
            piece([(xa + nx * line, ya + ny * line), (xb + nx * line, yb + ny * line), (xb, yb), (xa, ya)], 0.0025 + lay * 1e-6, face[1])
    me = filled(outlines)
    for v in me.vertices:
        v.co = at(v.co.x, v.co.y, 0.0035, wide)
    me.materials.append(face[0])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))


def drawn(text, height, width):
    """Flat lettering `height` high from (0, 0), and its width: scaled the same both ways, only its spacing giving
    way to make it `width` wide."""
    if all(c in FIGURES for c in text):
        outlines, wide = figures(text, height, width)
        return filled(outlines), wide

    def set_at(spacing):
        font = bpy.data.curves.new("words", "FONT")
        font.body, font.offset, font.space_character = text, 0.012, spacing
        me = mesh_of(font)
        xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
        k = height / (max(ys) - min(ys))
        for v in me.vertices:
            v.co.x, v.co.y = (v.co.x - min(xs)) * k, (v.co.y - min(ys)) * k
        return me, (max(xs) - min(xs)) * k

    spacing = 1.0
    if len(text) > 1:
        narrow, wide = set_at(1.0)[1], set_at(1.5)[1]
        spacing = max(0.85, 1.0 + 0.5 * (width - narrow) / (wide - narrow))
    return set_at(spacing)


def words(text, x0, x1, z0, z1, surface, side, material, proud=0.004, deep=0.0, edge=None):
    """Capitals or figures as high as [z0, z1] and centred on [x0, x1] on a side, laid on `surface(x, z)`; reads rightly
    from that side."""
    me, wide = drawn(text, z1 - z0, x1 - x0)
    if deep:
        bm = bmesh.new()
        bm.from_mesh(me)
        raised = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))["geom"]
        bmesh.ops.translate(bm, verts=[v for v in raised if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, 1))
        bm.to_mesh(me)
        bm.free()
        me.shade_flat()
        if edge:
            me.materials.append(material)
            me.materials.append(edge)
            me.update()
            for face in me.polygons:
                face.material_index = int(abs(face.normal.z) < 0.5)
    for v in me.vertices:
        u = v.co.x - wide / 2
        x, z = (x0 + x1) / 2 - side * u, z0 + v.co.y
        v.co = (x, side * (surface(x, z) + proud - (1 - v.co.z) * deep), z)
    if not me.materials:
        me.materials.append(material)
    out = bpy.data.objects.new("words " + text, me)
    bpy.context.scene.collection.objects.link(out)


def shaded(text, x0, x1, z0, z1, surface, side, mats):
    """A side's block lettering, placed as `words` places it."""

    def at(u, v, proud, wide):
        x, z = (x0 + x1) / 2 - side * (u - wide / 2), z0 + v
        return (x, side * (surface(x, z) + 0.002 + proud), z)

    lettering("words " + text, text, z1 - z0, x1 - x0, at, (mats["cream"], mats["white"]), mats["red"], mats["black"], 0.17 * (z1 - z0))


def nameplate(surface, side, edge, ground, rim):
    """A raised rim round a recessed ground, black down its outside."""
    me = bpy.data.meshes.new("nameplate")
    verts = [(x, side * (surface(x, z) + off), z)
             for inset, off in ((0.0, -0.03), (0.0, 0.011), (0.016, 0.011), (0.016, 0.005))
             for x, z in ((2.19 + inset, 2.69 + inset), (3.23 - inset, 2.69 + inset), (3.23 - inset, 2.89 - inset), (2.19 + inset, 2.89 - inset))]
    faces = [(3, 2, 1, 0), (12, 13, 14, 15)]
    for ring in (0, 4, 8):
        faces += [(ring + i, ring + (i + 1) % 4, ring + 4 + (i + 1) % 4, ring + 4 + i) for i in range(4)]
    me.from_pydata(verts, [], faces if side < 0 else [f[::-1] for f in faces])
    for m in (edge, ground, rim):
        me.materials.append(m)
    for face, m in zip(me.polygons, (0, 1, *[0] * 4, *[2] * 4, *[1] * 4)):
        face.material_index = m
    out = bpy.data.objects.new("nameplate", me)
    bpy.context.scene.collection.objects.link(out)


def letters(mats):
    cream, shade, black = mats["cream"], mats["red"], mats["black"]
    # Unrippled, so the plate's flat faces shade evenly.
    plate_red, brass_paint = plain("plate red", srgb(RED), roughness=0.55, specular=0.2), plain("plate brass", srgb("#C6AE7A"), roughness=0.45, specular=0.3)
    tender_side = lambda x, z: 1.34
    for s in (-1, 1):
        for c, x in zip("LNER"[::-s], (15.27, 16.56, 17.70, 18.85)):
            half = 0.135 if c == "R" else 0.125
            shaded(c, x - half, x + half, 2.10, 2.39, tender_side, s, mats)
        shaded("4464", 12.015, 13.335, 2.025, 2.325, casing_y, s, mats)
        # One flat casting: the colours are paint, so no face of one lies over another.
        lean, rake = (casing_y(3.23, 2.79) - casing_y(2.19, 2.79)) / 1.04, (casing_y(2.71, 2.89) - casing_y(2.71, 2.69)) / 0.2
        base = max(casing_y(x, z) - lean * x - rake * z for x in (2.19 + 0.104 * i for i in range(11)) for z in (2.69, 2.79, 2.89))
        flat = lambda x, z: base + lean * x + rake * z
        nameplate(flat, s, mats["black"], plate_red, brass_paint)
        words("BITTERN", 2.27, 3.15, 2.73, 2.85, flat, s, brass_paint, proud=0.011, deep=0.006, edge=plate_red)
        # The works plate under the number.
        y = casing_y(12.7, 1.72)
        oval = [(12.7 + 0.13 * math.cos(a), 1.72 + 0.085 * math.sin(a)) for a in (math.tau * k / 24 for k in range(24))]
        lofted("works plate", [[(x, s * (y + d), z) for x, z in oval] for d in (-0.005, 0.012)], mats["brass"])
        # The long handrail: level along the boiler, one bend at the front and a straight run down onto the black.
        bend = [(2.47 + 1.21 * math.cos(math.radians(a)), 2.12 + 1.21 * math.sin(math.radians(a))) for a in (130.7 - 40.7 * i / 8 for i in range(9))]
        legs = [(1.24, 2.66), *bend, (8.4, 3.33), (8.7, 3.322), (11.0, 3.2)]
        way = [legs[0]]
        for (xa, za), (xb, zb) in zip(legs, legs[1:]):
            n = max(1, round(math.hypot(xb - xa, zb - za) / 0.08))
            way += [(xa + (xb - xa) * i / n, za + (zb - za) * i / n) for i in range(1, n + 1)]
        way.reverse()
        rail = lambda X, z: (X, s * (casing_y(X, z) + 0.075), z)
        first = next(i for i, (x, z) in enumerate(way) if edge_distance(x, z) < 0.03)
        for part, m in ((way[:first + 1], mats["skirt"]), (way[first:], mats["dark steel"])):
            bar("handrail", [rail(x, z) for x, z in part], 0.021, m, sides=20)
        for (X, z), m in ((way[0], mats["skirt"]), (way[-1], mats["dark steel"])):
            bar("handrail knob", [(X, s * (casing_y(X, z) - 0.005), z), rail(X, z)], 0.02, m, sides=10)
            bar("handrail knob", [rail(X, z), (X, s * (casing_y(X, z) + 0.12), z)], 0.04, m, sides=14, domed=True)
        for X in (1.7, 2.9, 4.4, 5.7, 7.05, 8.4, 9.75):
            z = min(way, key=lambda p: abs(p[0] - X))[1]
            m = mats["skirt"] if edge_distance(X, z) >= 0.03 else mats["dark steel"]
            bar("handrail post", [(X, s * (casing_y(X, z) - 0.005), z), rail(X, z)], 0.015, m, sides=12)
            bar("handrail collar", [rail(X - 0.022, z), rail(X + 0.022, z)], 0.029, m, sides=20)
    # On the smokebox door.
    face = lambda y, z: on_front(z, y, 0.006)[0]
    # Heights and places from a front photo of this engine; the figures keep their own proportions.
    number = (("№", 0.439), ("4", 0.166), ("4", 0.007), ("6", -0.159), ("4", -0.311))
    for c, left in number:

        def at(u, v, proud, wide, left=left):
            # Read from ahead, so it runs from the engine's right to its left: +y to -y.
            y, z = left - u, 1.24 + v
            return (face(y, z) - 0.001 - proud, y, z)

        lettering("number", c, 0.122, 0.0, at, (cream, mats["white"]), shade, shade, 0.0125)
    for text, left, width in (("CLASS", 0.384, 0.17), ("A4", -0.336, 0.082)):
        me, _ = drawn(text, 0.039, width)
        for v in me.vertices:
            y, z = left - v.co.x, 1.143 + v.co.y
            v.co = (face(y, z) - 0.003, y, z)
        me.materials.append(mats["white"])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("words " + text, me))


# --- What breaks up the plates -----------------------------------------------------------------

CASING_JOINTS = (3.68, 5.04, 6.38, 7.65, 8.95, 10.25)
SKIRT_JOINTS = (0.91, 2.09, 2.86, 3.93, 6.23, 7.65, 9.0, 10.3, 11.6)


def rivet(at, way, material, radius=0.011):
    at, way = Vector(at), Vector(way)
    bar("rivet", [at - way * 0.01, at + way * 0.008], radius, material, sides=8, domed=False)


def hatch(x0, x1, z0, z1, surface, s, material, r=0.06):
    """A small door's gap, flush with the plate it's in."""
    pts = []
    for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a + d)), cz + r * math.sin(math.radians(a + d))) for d in (0, 30, 60, 90)]
    fine = []
    for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
        n = max(1, round(math.hypot(xb - xa, zb - za) / 0.03))
        fine += [(xa + (xb - xa) * i / n, za + (zb - za) * i / n) for i in range(n)]
    bar("hatch", [(x, s * (surface(x, z) - 0.0003), z) for x, z in fine + fine[:2]], 0.0024, material, sides=8)


def bent(points, radius):
    """A pipe's run: straight between `points`, with a bend of about `radius` at each."""
    p = [Vector(q) for q in points]
    way = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        in_, out = b + (a - b).normalized() * min(radius, (a - b).length / 2), b + (c - b).normalized() * min(radius, (c - b).length / 2)
        way += [in_.lerp(b, i / 8).lerp(b.lerp(out, i / 8), i / 8) for i in range(9)]
    way.append(p[-1])
    # Points that fall together would leave the pipe no way to run.
    return [q for i, q in enumerate(way) if not i or (q - way[i - 1]).length > 1e-4]


def plates(mats):
    blue, seam = mats["skirt"], mats["seam"]
    skirt_y = lambda x, z: SKIRT_WIDE(x)
    for s in (-1, 1):
        for X in CASING_JOINTS:
            zl, zs, zt = section(X)[:3]
            run = [zl + 0.06 + (zt - 0.05 - zl - 0.06) * i / 30 for i in range(31)]
            bar("casing joint", [(X, s * (casing_y(X, z) - 0.0008), z) for z in run], 0.0022, seam, sides=6)
            for i in range(11):
                z = zl + 0.1 + 0.14 * i
                if z < zt - 0.25:
                    rivet((X + 0.05, s * casing_y(X + 0.05, z), z), (0, s, 0), blue)
        for X in SKIRT_JOINTS:
            zb, zt = SKIRT_FOOT(X) + 0.1, SKIRT_TOP(X) - 0.1
            for dx in (-0.035, 0.035):
                for i in range(int((zt - zb) / 0.1) + 1):
                    rivet((X + dx, s * SKIRT_WIDE(X + dx), zb + 0.1 * i), (0, s, 0), blue)
            bar("skirt joint", [(X, s * (SKIRT_WIDE(X) - 0.0008), zb - 0.06), (X, s * (SKIRT_WIDE(X) - 0.0008), zt + 0.02)], 0.0018, seam, sides=6)
        for i in range(84):
            X = 0.95 + 0.145 * i
            rivet((X, s * SKIRT_WIDE(X), SKIRT_TOP(X) - 0.1), (0, s, 0), blue)
            if X > 3.7:
                rivet((X, s * SKIRT_WIDE(X), SKIRT_FOOT(X) + 0.07), (0, s, 0), blue)
        # The casing's hinged doors, each with where its hinges run.
        doors = (
            ((1.94, 2.71, 2.27, 2.47), ((1.95, 2.12), (2.25, 2.42), (2.55, 2.71)), 2.32),
            ((3.77, 4.36, 2.37, 2.65), ((3.77, 3.95), (4.18, 4.36)), 4.06),
            ((5.75, 6.36, 2.32, 2.61), ((5.75, 5.94), (6.17, 6.36)), 6.06),
            ((7.72, 8.41, 2.2, 2.49), ((7.72, 7.9), (8.23, 8.41)), 8.06),
        )
        on = lambda x, z, out: (x, s * (casing_y(x, z) + out), z)
        for (x0, x1, z0, z1), hinges, X in doors:
            hatch(x0, x1, z0, z1, casing_y, s, seam, r=0.02)
            for a, b in hinges:
                bar("hinge", [on(a, z1, 0.004), on((a + b) / 2, z1, 0.004), on(b, z1, 0.004)], 0.008, blue, sides=10)
                for x in (a + 0.025, (a + b) / 2, b - 0.025):
                    rivet(on(x, z1 - 0.032, 0), (0, s, 0), blue, 0.009)
                for x in (a + 0.035, b - 0.035):
                    rivet(on(x, z1 + 0.03, 0), (0, s, 0), blue, 0.009)
            top = z0 + 0.09
            bar("handle", [on(X, top, 0), on(X, top + 0.008, 0.028), on(X - 0.006, top - 0.02, 0.036), on(X - 0.03, z0 - 0.01, 0.028), on(X - 0.045, z0 - 0.06, 0.016)], 0.009, blue, sides=10)
        hatch(3.36, 3.56, 2.35, 2.49, casing_y, s, seam, r=0.015)
        for z in (2.375, 2.465):
            rivet(on(3.46, z, 0), (0, s, 0), blue, 0.009)
        for x0, x1, z0, z1 in ((3.14, 3.61, 1.67, 2.0), (3.6, 4.08, 1.43, 1.56), (5.14, 5.61, 1.49, 1.88)):
            hatch(x0, x1, z0, z1, skirt_y, s, seam)
        # Only the left side carries this pipe.
        if s < 0:
            z = 3.11
            out = lambda x, off: (x, s * (casing_y(x, z) + off), z)
            run = [2.74 + (11.0 - 2.74) * i / 100 for i in range(101)]
            bar("casing pipe", [out(x, 0.1) for x in run], 0.042, blue, sides=32)
            for x in (4.4, 5.7, 7.05, 8.4, 9.7):
                bar("pipe clip", [out(x - 0.02, 0.1), out(x + 0.02, 0.1)], 0.052, blue, sides=20)
                bar("pipe stay", [out(x, -0.005), out(x, 0.1)], 0.018, blue, sides=12)
            # A cast elbow from a round flange bolted to the casing.
            cast = plain("cast grey", srgb("#4B4A49"), roughness=0.75, specular=0.25)
            start, bend = 2.6, 0.075
            wall = casing_y(start, z)
            reach = casing_y(2.74, z) + 0.1 - wall
            turn = [(start + bend * (1 - math.cos(a)), s * (wall + reach - bend + bend * math.sin(a)), z) for a in (math.pi / 2 * i / 8 for i in range(9))]
            bar("pipe elbow", [(start, s * (wall - 0.005), z), *turn, (2.74, s * (wall + reach), z)], 0.047, cast, sides=40)
            bar("pipe union", [out(2.715, 0.1), out(2.765, 0.1)], 0.06, cast, sides=40)
            bar("pipe flange", [(start, s * (wall - 0.02), z), (start, s * (wall + 0.024), z)], 0.082, cast, sides=40)
            for i in range(6):
                a = math.tau * (i + 0.25) / 6
                x, h = start + 0.062 * math.cos(a), z + 0.062 * math.sin(a)
                bar("flange bolt", [(x, s * (wall + 0.02), h), (x, s * (wall + 0.034), h)], 0.012, cast, sides=6)
            # The thin pipe over the nameplate: out from its union in a curl standing off the side, and a U up into the valve.
            arc = lambda cx, cz, a, b: [(cx + 0.045 * math.cos(math.radians(a + (b - a) * i / 16)), cz + 0.045 * math.sin(math.radians(a + (b - a) * i / 16)), 0.045) for i in range(17)]
            curl = [(1.868, 2.93, 0.0), (1.872, 2.915, 0.112), (1.945, 2.895, 0.112), (1.965, 2.89, 0.045)]
            thin = [*curl, (2.05, 2.895, 0.045), *arc(3.62, 2.94, -90, 90), (3.49, 2.985, 0.045)]
            bar("thin pipe", bent([on(x, h, off) for x, h, off in thin], 0.045), 0.009, cast, sides=24)
            lofted("thin pipe plate", [[on(x, h, off) for x, h in rounded(1.846, 1.89, 2.898, 2.962, 0.008)] for off in (-0.005, 0.009)], cast)
            for h in (2.908, 2.952):
                rivet(on(1.868, h, 0.009), (0, s, 0), cast, 0.008)
            lofted("valve plate", [[on(x, h, off) for x, h in rounded(3.38, 3.48, 2.915, 3.05, 0.03)] for off in (-0.005, 0.014)], cast)
            brass = mats["brass"]
            bar("valve body", [on(3.385, 2.975, 0.045), on(3.5, 2.975, 0.045)], 0.022, brass, sides=32)
            bar("valve collar", [on(3.43, 2.975, 0.045), on(3.455, 2.975, 0.045)], 0.03, brass, sides=32)
            # The end of it: a stepped round cap ringed with small lobes, and its hub.
            bar("valve cap", [on(3.362, 2.975, 0.045), on(3.388, 2.975, 0.045)], 0.027, brass, sides=32)
            bar("valve hub", [on(3.35, 2.975, 0.045), on(3.364, 2.975, 0.045)], 0.012, brass, sides=32, domed=True)
            for i in range(6):
                a = math.tau * i / 6
                lobe = lambda x: on(x, 2.975 + 0.027 * math.sin(a), 0.045 + 0.027 * math.cos(a))
                bar("valve lobe", [lobe(3.362), lobe(3.376)], 0.007, brass, sides=20)
            bar("valve neck", [on(3.415, 2.975, 0.042), on(3.415, 3.028, 0.042)], 0.012, cast, sides=24)
            bar("valve head", [on(3.385, 3.028, 0.04), on(3.46, 3.028, 0.04)], 0.018, cast, sides=32)
            for x in (3.4, 3.46):
                rivet(on(x, 2.935, 0.014), (0, s, 0), cast, 0.008)
        for i in range(7):
            X = 5.52 + 0.066 * i
            bar("vent", [(X, s * (SKIRT_WIDE(X) - 0.006), 1.85), (X, s * (SKIRT_WIDE(X) - 0.001), 1.91)], 0.01, mats["hole"], sides=8)
        y = SKIRT_WIDE(1.7)
        bar("oil filler", [(1.7, s * (y - 0.01), 1.39), (1.7, s * (y + 0.012), 1.39)], 0.05, mats["brass"], sides=20)
        bar("oil filler hole", [(1.7, s * y, 1.39), (1.7, s * (y + 0.014), 1.39)], 0.022, mats["hole"], sides=12)


def materials():
    return {
        "skirt": paint("garter blue", srgb(BLUE)),
        "seam": paint("joint", srgb("#07507E")),
        "black": paint("gloss black", srgb(BLACK)),
        "red": paint("lining red", srgb(RED)),
        "cream": paint("cream", srgb(CREAM)),
        "white": paint("white", srgb(WHITE)),
        "wheel": plain("wheel red", srgb(WHEEL_RED), roughness=0.3, coat=0.8),
        "dull wheel": plain("dull wheel red", srgb("#3A1210"), roughness=0.6),
        "tyre": plain("tyre", srgb("#3A3836"), roughness=0.5, metallic=0.6),
        "frame": plain("frame black", srgb("#141312"), roughness=0.55),
        "hole": plain("soot", srgb("#050505"), roughness=0.95, specular=0.1),
        "rod": plain("polished steel", srgb("#E2DFD8"), roughness=0.17, metallic=1.0),
        "flute": plain("rod web", srgb("#A29E96"), roughness=0.34, metallic=0.8),
        "buffer": plain("buffer steel", srgb("#D8D4CA"), roughness=0.3, metallic=0.9),
        "copper": plain("copper", srgb("#B8734A"), roughness=0.35, metallic=1.0),
        "brass": plain("brass", srgb("#B8975A"), roughness=0.35, metallic=1.0),
        "glass": plain("cab glass", srgb("#1A2123"), roughness=0.1, specular=0.6),
        "front glass": plain("front glass", srgb("#262C2F"), roughness=0.12, specular=0.6),
        "cab inside": plain("cab inside", srgb("#120C0A"), roughness=0.9, specular=0.1),
        "dark steel": plain("dark steel", srgb("#22211F"), roughness=0.3, metallic=0.7),
        "guard": plain("dull steel", srgb("#5C5952"), roughness=0.55, metallic=0.7),
        "cock red": paint("cock red", srgb("#B01C16")),
        "cock yellow": paint("cock yellow", srgb("#D8A516")),
        "wood": plain("varnished wood", srgb("#6A2A18"), roughness=0.3),
        "roof": plain("roof grey", srgb("#1E2022"), roughness=0.45),
        "soot": plain("sooty black", srgb("#161718"), roughness=0.55),
        "slot lip": plain("slot lip", srgb("#55585B"), roughness=0.4),
        "coal": plain("coal", srgb("#0B0B0C"), roughness=0.25, specular=0.6),
        "rust": plain("rusty steel", srgb("#3A2A20"), roughness=0.6, metallic=0.4),
    }


def build():
    mats = materials()
    casing(casing_paint())
    skirt(cheek_paint())
    door(mats)
    treads(mats)
    chimney(mats)
    cab(mats)
    front(mats)
    tender(mats)
    letters(mats)
    plates(mats)
    before = set(bpy.data.objects)
    running_gear(mats)
    if os.environ.get("A4_CLAY"):
        clay = plain("clay", srgb("#9A9A9A"), roughness=0.5, coat=1.0)
        for o in bpy.context.scene.objects:
            if o.type == "MESH":
                o.data.materials.clear()
                o.data.materials.append(clay)
    return [o for o in bpy.data.objects if o not in before]
