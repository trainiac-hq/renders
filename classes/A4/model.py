"""LNER A4 4464 Bittern as it ran in spring 2012: garter blue, no side valances, double chimney,
corridor tender. Metres: X back from the front buffer faces, y across (the left side, which the
studio looks at, is negative), z up from the rail head. Sizes are read off solved photos
(SOURCES.md) and published wheel sizes and wheelbase."""

import math
import os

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

FRONT, CAB_BACK = 0.47, 13.45
TOP = curve([(0.47, 1.22), (0.475, 1.50), (0.52, 1.76), (0.73, 2.20), (1.17, 2.77), (1.56, 3.13), (1.94, 3.36), (2.17, 3.49), (2.7, 3.70), (3.4, 3.88),
             (4.8, 3.93), (7.4, 4.03), (10.4, 3.98), (11.2, 3.95), (11.9, 3.94), (13.45, 3.82)])
WIDE = curve([(0.47, 0.60), (0.7, 0.70), (1.0, 0.82), (1.5, 0.97), (2.0, 1.08), (3.0, 1.23), (4.5, 1.31), (10.0, 1.31), (13.45, 1.34)])
# The casing's foot, which is the top of the skirt: the crease that sweeps back along the side.
FOOT = curve([(0.47, 1.22), (0.68, 1.55), (1.31, 1.74), (2.03, 1.86), (3.0, 1.96), (4.0, 1.98), (7.0, 1.96), (8.57, 1.91), (10.4, 1.72), (11.64, 1.54), (13.45, 1.45)])
# The wedge's front sheet is nearly flat across, curved only along the engine, and turns into each side
# over a tight radius that opens out beside the chimney into the boiler casing's rounded top.
FLAT = curve([(0.47, 0.50), (1.2, 0.58), (2.2, 0.70), (3.0, 0.52), (3.8, 0.22), (4.6, 0.0), (11.0, 0.0), (11.9, 0.55), (13.45, 0.55)])
DROP = curve([(0.47, 0.18), (1.2, 0.26), (2.2, 0.29), (3.0, 0.52), (4.6, 0.82), (10.5, 0.80), (11.8, 0.45), (13.45, 0.40)])
# How square the turn is: 2 is round.
TURN = 2.5


def section(X):
    """(foot, where the turn starts, top at the middle, half width, flat half width, crown)."""
    zl, zt, w = FOOT(X) - 0.06, TOP(X), WIDE(X)
    yf = min(FLAT(X), w - 0.05)
    crown = 0.025 * min(1.0, yf / 0.4)
    zs = min(max(zt - crown - DROP(X), zl + 0.05), zt - crown - 0.05)
    return zl, zs, zt, w, yf, crown


def flare(X, z):
    """The casing's side turns out a little into the ledge over the skirt."""
    return 0.045 * max(0.0, 1 - (z - FOOT(X)) / 0.22) ** 2 if X > 2 else 0.0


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
# How far the boiler casing is drawn in by the time it meets that plate, at each height.
DRAWN = curve([(1.7, 0.0), (2.2, 0.03), (2.5, 0.09), (2.96, 0.30), (3.5, 0.53)])


def cab_shape(X, y, z):
    """A casing half width y, drawn in for the cab front."""
    if not 7.0 < X < CAB_CORNER:
        return y
    # Squared, so the side stays convex all the way to the plate and can't dish.
    drawn = y * (1 - DRAWN(z) / CAB_HALF * ((X - 7.0) / (CAB_CORNER - 7.0)) ** 2)
    plate = min(y, CAB_HALF + (X - CAB_CORNER) * CAB_FACE[1] / CAB_FACE[0])
    # Rounded a little where they meet so the mesh shows no saw edge.
    k = 0.045
    h = max(k - abs(drawn - plate), 0.0) / k
    return max(drawn, plate) + h * h * k / 4


def casing_y(X, z):
    return cab_shape(X, round_y(X, z), z)


def round_y(X, z):
    zl, zs, zt, w, yf, crown = section(X)
    if z <= zs:
        return w + flare(X, z)
    if z <= zt - crown:
        k = min(1.0, (z - zs) / (zt - crown - zs))
        return yf + (w - yf) * (1 - k**TURN) ** (1 / TURN)
    return yf * math.sqrt(max(0.0, (zt - z) / crown)) if crown else 0.0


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


# The blue panel's edge, along which the lining runs: ahead of it and under it is black.
EDGE = [(4.2, 1.86), (3.6, 1.95), (3.0, 1.96), (2.45, 1.96), (1.98, 1.97), (1.70, 2.02), (1.54, 2.13), (1.475, 2.30), (1.50, 2.46),
        (1.62, 2.69), (1.80, 2.93), (2.0, 3.17), (2.28, 3.41), (3.04, 3.78), (3.3, 3.96), (3.5, 4.6)]
EDGE = [(v.x, v.y) for v in smooth([Vector((x, z, 0)) for x, z in EDGE], 6)]


def girth(X, z):
    """z, but measured along the casing where it turns over, so the lining keeps its width there."""
    if z <= 3.0:
        return z
    X = min(max(X, FRONT), CAB_BACK)
    top = min(z, TOP(X) - 0.005)
    over = max(0.0, z - top)
    at = [3.0 + (top - 3.0) * i / 12 for i in range(13)]
    return 3.0 + sum(math.hypot(b - a, casing_y(X, b) - casing_y(X, a)) for a, b in zip(at, at[1:])) + over if top > 3.0 else z


EDGE_ON = [(x, girth(x, z)) for x, z in EDGE]


def edge_distance(X, z):
    """How far inside the blue panel (X, z) is, on the side; negative outside it."""
    best = 1e9
    v = girth(X, z)
    for (x0, z0), (x1, z1) in zip(EDGE_ON, EDGE_ON[1:]):
        dx, dz = x1 - x0, z1 - z0
        t = min(1.0, max(0.0, ((X - x0) * dx + (v - z0) * dz) / (dx * dx + dz * dz)))
        best = min(best, math.hypot(X - x0 - t * dx, v - z0 - t * dz))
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
    colour = g.mix(colour, srgb(BLUE), above(0.022))
    colour = g.mix(colour, srgb(WHITE), g.math("MULTIPLY", above(0.04), g.math("SUBTRACT", 1.0, above(0.052))))
    # The cab's roof is weathered matt sheet, and a lacquered one glints along the cab front's edge.
    matt = g.math("GREATER_THAN", attr("roof"), 0.0)
    colour = g.mix(colour, srgb("#292B2D"), matt)
    albedo_of(g, colour)
    base, dirt = weathered(g, colour, g.position()["Z"], amount=0.5)
    coat = lacquer(g, dirt)
    coat["Coat Weight"] = g.math("MULTIPLY", coat["Coat Weight"], g.math("SUBTRACT", 1.0, matt))
    output(g, principled(g, **{"Base Color": as_paint(g, base), "Roughness": g.math("ADD", 0.5, g.math("MULTIPLY", matt, 0.35)),
                               "Specular IOR Level": 0.2, **coat}).outputs[0])
    return m


def steps(a, b, by):
    n = max(1, round((b - a) / by))
    return [a + (b - a) * i / n for i in range(n)]


def casing(material):
    xs = [FRONT + 0.4 * (i / 40) ** 2 for i in range(40)] + steps(FRONT + 0.4, 4.6, 0.02) + steps(4.6, 8.6, 0.12) + steps(8.6, 10.8, 0.035) + steps(10.8, 11.95, 0.006) + steps(11.95, CAB_BACK, 0.05) + [CAB_BACK]
    loops = []
    for X in xs:
        zl, zs, zt, w, yf, crown = section(X)
        side = [zl + (zs - zl) * i / 40 for i in range(40)]
        left = [(-(w + flare(X, z)), z) for z in side]
        arc = [math.radians(90 * i / 30) for i in range(31)]
        turn_ = [(-(yf + (w - yf) * math.cos(t) ** (2 / TURN)), zs + (zt - crown - zs) * math.sin(t) ** (2 / TURN)) for t in arc]
        flat = [(-yf * (1 - i / 10), zt - crown * (1 - i / 10) ** 2) for i in range(1, 11)]
        half = left + turn_ + flat
        half = [(-cab_shape(X, -y, z), z) for y, z in half]
        loop = half + [(-y, z) for y, z in half[-2::-1]]
        loops.append([(X, y, z) for y, z in loop])
    obj = lofted("body", loops, material)
    me = obj.data
    edge = me.attributes.new("edge", "FLOAT", "POINT")
    roof = me.attributes.new("roof", "FLOAT", "POINT")
    for v in me.vertices:
        X, y, z = v.co
        edge.data[v.index].value = max(-0.2, min(0.2, edge_distance(X, z)))
        roof.data[v.index].value = max(-0.2, min(0.2, X - 10.6, z - between(X, [(10.2, 3.9), (11.06, 3.8), (11.5, 3.62), (CAB_CORNER, 3.28)])))
    return obj


# --- Skirts: the plates from the front cheeks back to the cab -----------------------------------

SKIRT_WIDE = curve([(0.42, 1.24), (1.2, 1.30), (2.0, 1.355), (3.0, 1.37), (13.45, 1.37)])
SKIRT_TOP = curve([(0.42, 1.72), (0.68, 1.78), (1.31, 1.92), (2.03, 2.00), (3.0, 2.01), (7.0, 1.97), (8.57, 1.93), (10.4, 1.74), (11.64, 1.56), (13.45, 1.46)])
SKIRT_FOOT = curve([(0.42, 0.92), (1.98, 0.89), (2.83, 0.87), (3.14, 0.99), (3.56, 1.28), (13.45, 1.28)])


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
    k = max(0.0, 1 - (X - 0.42) / over)
    return math.sqrt(max(0.0, 1 - k * k))


def skirt(material):
    """The front cheeks are pressed round: in plan, over the top and under."""
    xs = [0.42 + 0.45 * (i / 30) ** 2 for i in range(30)] + steps(0.87, 4.0, 0.035) + steps(4.0, 13.45, 0.15) + [13.45]
    for side in (-1, 1):
        loops = []
        for X in xs:
            ws, zt, zb = SKIRT_WIDE(X), SKIRT_TOP(X), SKIRT_FOOT(X)
            ws = 0.74 + (ws - 0.74) * nose(X, 0.55)
            zt -= 0.16 * (1 - nose(X, 0.45))
            zb += 0.34 * (1 - nose(X, 0.85))
            inner = 0.60 if X < 3.4 else 1.22
            tall = zt - zb
            rt = min(curve([(0.4, 0.16), (1.4, 0.10), (2.4, 0.06), (13.45, 0.06)])(X), ws - inner - 0.02, tall / 3)
            rb = min(curve([(0.4, 0.36), (2.6, 0.30), (3.6, 0.05), (13.45, 0.05)])(X), ws - inner - 0.02, tall / 2)
            loop = [(inner, zt), *turn(ws - rt, zt - rt, rt, 90, 0), *turn(ws - rb, zb + rb, rb, 0, -90), (inner, zb)]
            loops.append([(X, side * y, z) for y, z in loop])
        lofted("skirt", loops, material)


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
        bar("lamp iron", [(0.55, s * 0.78, 1.55), (0.5, s * 0.8, 1.8)], (0.03, 0.01), blue, sides=8, across=(0, 1, 0))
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
        lo, hi = (mid, hi) if TOP(mid) < z else (lo, mid)
    return (lo - proud, y, z)


def door(mats):
    """The front sheet's door and the plate under it: flush joints, hinges, rivets and lamp irons."""
    black, iron = mats["black"], mats["frame"]
    half = lambda z: section(on_front(z, 0)[0])[4]

    def stud(z, y):
        at = on_front(z, y)
        rivet((at[0] - 0.001, at[1], at[2]), (-1, 0, 0), black, 0.011)

    for z in (1.77, 2.2, 3.25):
        w = half(z) - 0.045
        bar("seam", [on_front(z, -w + 2 * w * i / 12, -0.0022) for i in range(13)], 0.0028, iron, sides=6)
    for side in (-1, 1):
        bar("seam", [on_front(z, side * (half(z) - 0.045), -0.0022) for z in (1.77 + 1.48 * i / 40 for i in range(41))], 0.0028, iron, sides=6)
    for y in (-0.34, 0.0, 0.34):
        bar("hinge", [on_front(1.77, y - 0.07, 0.012), on_front(1.77, y + 0.07, 0.012)], 0.018, iron, sides=10)
    for y in (-1, 1):
        for z, dy in ((3.19, 0.12), (3.19, 0.18), (3.13, 0.12), (3.13, 0.18), (3.02, 0.08), (2.9, 0.08)):
            stud(z, y * (half(z) - dy))
        for z in (1.31 + 0.072 * i for i in range(6)):
            for dy in (0.04, 0.1):
                stud(z, y * (half(z) - dy))
    for z in (1.71, 3.33):
        for i in range(9):
            stud(z, (half(z) - 0.1) * (i / 4 - 1))
    for z in (1.62, 2.95):
        at = Vector(on_front(z, 0, 0.04))
        bar("lamp iron", [at + Vector((0, 0, -0.11)), at + Vector((0, 0, 0.11))], (0.028, 0.012), iron, sides=8, across=(0, 1, 0))


def casing_top(X, y):
    """The casing's height at y out from the centre line."""
    lo, hi = section(X)[1], TOP(X)
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if casing_y(X, mid) > abs(y) else (lo, mid)
    return lo


def chimney(mats):
    """The double chimney's casing: rounded ahead, broader behind, its foot swept out into the casing."""
    black = mats["black"]
    front_r, back_r, x0, x1, fillet = 0.22, 0.29, 2.05, 3.56, 0.14
    top = lambda x: 4.04 - 0.17 * max(0.0, x - 2.55)

    def outline(grow):
        a, b = x0 + front_r, x1 - back_r
        pts = [(a + (front_r + grow) * math.cos(math.radians(v)), (front_r + grow) * math.sin(math.radians(v))) for v in range(270, 89, -10)]
        pts += [(a + (b - a) * i / 10, front_r + grow + (back_r - front_r) * i / 10) for i in range(1, 10)]
        pts += [(b + (back_r + grow) * math.sin(math.radians(v)), (back_r + grow) * math.cos(math.radians(v))) for v in range(0, 181, 10)]
        pts += [(b - (b - a) * i / 10, -(back_r + (front_r - back_r) * i / 10 + grow)) for i in range(1, 10)]
        return pts

    loops = [[(x, y, casing_top(x, y) - 0.05) for x, y in outline(fillet + 0.01)]]
    for i in range(7):
        t = math.radians(15 * i)
        loops.append([(x, y, min(casing_top(x, y) - 0.012 + fillet * (1 - math.cos(t)), top(x) - 0.05 + 0.004 * i)) for x, y in outline(fillet * (1 - math.sin(t)))])
    for grow, dz in ((0.0, -0.035), (0.014, -0.02), (0.014, -0.008), (0.0, 0.0), (-0.035, 0.002)):
        loops.append([(x, y, top(x) + dz) for x, y in outline(grow)])
    lofted("chimney", loops, black)
    for x in (2.45, 3.12):
        bar("chimney bore", [(x, 0, top(x) - 0.01), (x, 0, top(x) + 0.004)], 0.17, mats["hole"], sides=32)
    # Louvres in the sides of the tail.
    for s in (-1, 1):
        for drop in (0.045, 0.08, 0.115):
            run = [(x, s * (front_r + (back_r - front_r) * (x - x0 - front_r) / (x1 - back_r - x0 - front_r) + 0.008), top(x) - drop) for x in (2.72, 2.9, 3.08)]
            bar("chimney louvre", run, 0.009, mats["dark steel"], sides=8)
    brass = mats["brass"]
    bar("whistle stem", [(1.83, 0, 3.22), (1.83, 0, 3.48)], 0.024, mats["dark steel"], sides=12)
    bar("whistle valve", [(1.83, 0, 3.33), (1.83, 0, 3.41)], 0.045, mats["dark steel"], sides=12)
    bar("whistle bell", [(1.83, 0, 3.46), (1.83, 0, 3.66)], 0.062, brass, sides=20, domed=True)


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


def words(text, x0, x1, z0, z1, surface, side, material, proud=0.004, shade=None):
    """Capitals filling the box [x0, x1] x [z0, z1] on a side, laid on `surface(x, z)`; reads rightly from that side."""
    if shade:
        words(text, x0 - side * 0.025, x1 - side * 0.025, z0 - 0.025, z1 - 0.025, surface, side, shade, proud - 0.0015)
    font = bpy.data.curves.new("words", "FONT")
    font.body, font.offset = text, 0.012
    obj = bpy.data.objects.new("words", font)
    bpy.context.scene.collection.objects.link(obj)
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj)
    xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    for v in me.vertices:
        u = (v.co.x - min(xs)) / (max(xs) - min(xs))
        z = z0 + (z1 - z0) * (v.co.y - min(ys)) / (max(ys) - min(ys))
        x = x0 + (x1 - x0) * u if side < 0 else x1 - (x1 - x0) * u
        v.co = (x, side * (surface(x, z) + proud), z)
    me.materials.append(material)
    out = bpy.data.objects.new("words " + text, me)
    bpy.context.scene.collection.objects.link(out)


def letters(mats):
    cream, shade, black = mats["cream"], mats["red"], mats["black"]
    tender_side = lambda x, z: 1.34
    for s in (-1, 1):
        for i, c in enumerate("LNER"):
            x = 14.7 + (i if s < 0 else 3 - i) * 1.18
            words(c, x - s * 0.05, x + 0.36 - s * 0.05, 1.87, 2.22, tender_side, s, black, proud=0.002)
            words(c, x, x + 0.36, 1.92, 2.27, tender_side, s, cream, shade=shade)
        words("4464", 12.025, 13.275, 1.945, 2.275, casing_y, s, black, proud=0.002)
        words("4464", 12.05, 13.30, 1.97, 2.30, casing_y, s, cream, shade=shade)
        # The nameplate: a red plate in a cream rim, its letters on it.
        for x0, x1, z0, z1, proud, m in ((2.14, 3.14, 2.61, 2.83, 0.012, cream), (2.16, 3.12, 2.63, 2.81, 0.018, shade)):
            xs = [x0 + (x1 - x0) * i / 12 for i in range(13)]
            lofted("nameplate", [[(x, s * (casing_y(x, z) + off), z) for z, off in ((z0, -0.01), (z0, proud), (z1, proud), (z1, -0.01))] for x in xs], m)
        words("BITTERN", 2.23, 3.05, 2.655, 2.785, casing_y, s, cream, proud=0.022)
        # The works plate under the number.
        y = casing_y(12.7, 1.72)
        oval = [(12.7 + 0.13 * math.cos(a), 1.72 + 0.085 * math.sin(a)) for a in (math.tau * k / 24 for k in range(24))]
        lofted("works plate", [[(x, s * (y + d), z) for x, z in oval] for d in (-0.005, 0.012)], mats["brass"])
        # The long handrail, from under the front window down the nose onto the black, with a knob at each end.
        path = [(11.05, 3.06), (9.0, 3.22), (6.2, 3.27), (4.3, 3.31), (2.75, 3.33), (2.12, 3.26), (1.88, 3.09), (1.66, 2.87), (1.38, 2.64), (1.22, 2.45)]
        way = [(v.x, v.y) for v in smooth([Vector((x, z, 0)) for x, z in path], 10)]
        rail = lambda X, z: (X, s * (casing_y(X, z) + 0.075), z)
        first = next(i for i, (x, z) in enumerate(way) if edge_distance(x, z) < 0.03)
        for part, m in ((way[:first + 1], mats["skirt"]), (way[first:], mats["dark steel"])):
            bar("handrail", [rail(x, z) for x, z in part], 0.021, m, sides=10)
        for (X, z), m in ((way[0], mats["skirt"]), (way[-1], mats["dark steel"])):
            bar("handrail knob", [(X, s * (casing_y(X, z) - 0.005), z), rail(X, z)], 0.02, m, sides=10)
            bar("handrail knob", [rail(X, z), (X, s * (casing_y(X, z) + 0.12), z)], 0.04, m, sides=14, domed=True)
        for X in (1.7, 2.7, 4.1, 5.5, 6.9, 8.3, 9.7):
            z = min(way, key=lambda p: abs(p[0] - X))[1]
            m = mats["skirt"] if edge_distance(X, z) >= 0.03 else mats["dark steel"]
            bar("handrail post", [(X, s * (casing_y(X, z) - 0.005), z), rail(X, z)], 0.015, m, sides=8)
    # On the smokebox door.
    face = lambda y, z: on_front(z, y, 0.006)[0]
    for text, y0, y1, z0, z1, mat, sh in (("Nº4464", -0.45, 0.45, 1.28, 1.44, cream, shade), ("CLASS", 0.2, 0.44, 1.15, 1.21, mats["white"], None), ("A4", -0.42, -0.3, 1.15, 1.21, mats["white"], None)):
        for dy, dz, m, off in (((0.012, -0.012, sh, 0.0),) if sh else ()) + ((0.0, 0.0, mat, 0.003),):
            font = bpy.data.curves.new("words", "FONT")
            font.body, font.offset = text, 0.012
            obj = bpy.data.objects.new("words", font)
            bpy.context.scene.collection.objects.link(obj)
            me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(obj)
            xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
            for v in me.vertices:
                # Read from ahead, so it runs from the engine's right to its left: +y to -y.
                y = y1 - (y1 - y0) * (v.co.x - min(xs)) / (max(xs) - min(xs)) + dy
                z = z0 + (z1 - z0) * (v.co.y - min(ys)) / (max(ys) - min(ys)) + dz
                v.co = (face(y, z) - off, y, z)
            me.materials.append(m)
            bpy.context.scene.collection.objects.link(bpy.data.objects.new("words " + text, me))


# --- What breaks up the plates -----------------------------------------------------------------

CASING_JOINTS = (3.68, 5.04, 6.38, 7.65, 8.95, 10.25)
SKIRT_JOINTS = (0.91, 2.09, 2.86, 3.93, 6.23, 7.65, 9.0, 10.3, 11.6)


def rivet(at, way, material, radius=0.011):
    at, way = Vector(at), Vector(way)
    bar("rivet", [at - way * 0.01, at + way * 0.008], radius, material, sides=8, domed=False)


def hatch(x0, x1, z0, z1, surface, s, material):
    """A small door's gap, flush with the plate it's in."""
    r = 0.06
    pts = []
    for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a + d)), cz + r * math.sin(math.radians(a + d))) for d in (0, 30, 60, 90)]
    fine = []
    for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
        fine += [(xa + (xb - xa) * i / 4, za + (zb - za) * i / 4) for i in range(4)]
    bar("hatch", [(x, s * (surface(x, z) - 0.0008), z) for x, z in fine + fine[:2]], 0.0022, material, sides=6)


def plates(mats):
    blue, seam, iron = mats["skirt"], mats["seam"], mats["frame"]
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
        for x0, x1, z0, z1 in ((1.97, 2.72, 2.34, 2.54), (5.76, 6.34, 2.35, 2.64), (7.71, 8.39, 2.24, 2.53)):
            hatch(x0, x1, z0, z1, casing_y, s, seam)
        for x0, x1, z0, z1 in ((3.14, 3.61, 1.67, 2.0), (3.6, 4.08, 1.43, 1.56), (5.14, 5.61, 1.49, 1.88)):
            hatch(x0, x1, z0, z1, skirt_y, s, seam)
        for X, z in ((2.32, 2.41), (4.02, 2.51), (6.03, 2.42), (8.02, 2.32)):
            y = casing_y(X, z)
            bar("handle", [(X, s * y, z + 0.05), (X, s * (y + 0.018), z + 0.04), (X, s * (y + 0.018), z - 0.03), (X - 0.03, s * (y + 0.008), z - 0.05)], 0.006, blue, sides=8)
        pipe = [2.5 + 0.4 * i for i in range(20)]
        across = lambda x: s * (casing_y(x, 2.98) + 0.07)
        bar("casing pipe", [(x, across(x), 2.98) for x in pipe], 0.042, blue, sides=12)
        for x in pipe[1::3]:
            bar("pipe clip", [(x - 0.03, across(x), 2.98), (x + 0.03, across(x), 2.98)], 0.052, blue, sides=12)
        elbow = casing_y(2.5, 2.98)
        bar("pipe elbow", [(2.52, s * (elbow + 0.07), 2.98), (2.4, s * (elbow + 0.06), 2.98), (2.38, s * (elbow - 0.02), 2.98)], 0.05, iron, sides=12)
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
        "coal": plain("coal", srgb("#0B0B0C"), roughness=0.25, specular=0.6),
        "rust": plain("rusty steel", srgb("#3A2A20"), roughness=0.6, metallic=0.4),
    }


def build():
    mats = materials()
    casing(casing_paint())
    skirt(mats["skirt"])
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
