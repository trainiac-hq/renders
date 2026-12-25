"""The ends of the cars: what joins one to the next, and what's under the nose of the
first: its coupler, a locomotive's buffers, a snowplough."""

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

from body import COUPLER_TYPES, box, lofted, rounded_rect, side_plated
from built import train
from common import H, SCENE, half_width, leant, nose_x_clamped, report, srgb
from forms import pin, plate, softened, tube, turned
from materials import paint
from solid import fit, weld


# --- Between two cars ---------------------------------------------------------------------------


def concertina(outline, x0, x1, a, b, n, deep, material):
    """Bellows from x0 to x1, with n folds between a and b: `outline` gives their section drawn in by so much, and they're `deep`. Either end may be at a place of its own for each point of it."""
    pitch = (b - a) / n
    thick = min(0.026, pitch * 0.36)
    loops = [(x0, deep)]
    for i in range(n):
        x = a + pitch * (i + 0.5)
        # Round over its edge, and all but straight down either side of it: not quite, or where it's flat underneath its sides would be one line.
        over = [(thick * math.sin(t), thick * (1 - math.cos(t))) for t in (math.radians(18 * k) for k in range(-5, 6))]
        loops += [(x - thick - 0.0015, deep), *((x + dx, inset) for dx, inset in over), (x + thick + 0.0015, deep)]
    loops.append((x1, deep))
    at = lambda x, k: x[k] if isinstance(x, list) else x
    return lofted("bellows", [[(at(x, k), y, z) for k, (y, z) in enumerate(outline(inset))] for x, inset in loops], [material])


def hose(name, ends, sag, radius, material):
    """A hose or cable that hangs between two places, `sag` below them in its middle."""
    a, b = (Vector(q) for q in ends)
    pts = [a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t))) for t in (k / 24 for k in range(25))]
    return tube(name, pts, radius, material)


def section(x, top):
    """The body's own section at x, its roof's crown at `top`: what gives its outline so far inside it, from so high up, always with as many places."""
    brow = H["cantrail"] - 0.15
    # Where the roof has dropped into a well the section is pressed down to it (shell.ts `remapTop`).
    pressed = lambda z: z if top is None or z <= brow else brow + (z - brow) * (top - brow) / (H["roof"] - brow)
    heights = [H["bottom"] + (H["roof"] - H["bottom"]) * (1 - (1 - k / 600) ** 2) for k in range(601)]
    fine = [Vector((leant(x, z, half_width(z)), pressed(z))) for z in heights]
    fine[-1].x = 0.0
    # Evenly along it, and smoothed, as its heights are from a table.
    far = np.concatenate([[0], np.cumsum([(b - a).length for a, b in zip(fine, fine[1:])])])
    along = np.linspace(0, far[-1], 2400)
    xs, zs = (np.interp(along, far, [q[k] for q in fine]) for k in (0, 1))
    for _ in range(300):
        xs[1:-1] = (xs[:-2] + 2 * xs[1:-1] + xs[2:]) / 4
        zs[1:-1] = (zs[:-2] + 2 * zs[1:-1] + zs[2:]) / 4
    dx, dz = np.gradient(xs), np.gradient(zs)
    dx[-1], dz[-1] = -1.0, 0.0
    # As many as it takes for none to turn enough from the next to look like a flat.
    keep, way = [0], math.atan2(dz[0], dx[0])
    for k in range(1, 2399):
        now = math.atan2(dz[k], dx[k])
        if abs(now - way) > math.radians(1.7) or along[k] - along[keep[-1]] > 0.12:
            keep.append(k)
            way = now
    keep.append(2399)
    xs, zs = xs[keep], zs[keep]
    # Inside it is towards its middle.
    dx, dz = -xs, H["bottom"] + 0.6 * (H["roof"] - H["bottom"]) - zs
    size = np.hypot(dx, dz)

    # From a little way up, where its sides are straight.
    start = int(np.argmax(zs > H["bottom"] + 0.2))

    def outline(inset, lo):
        y, z = xs + dx / size * inset, zs + dz / size * inset
        y[-1] = 0.0
        half = [(y[start], lo), *zip(y[start:].tolist(), z[start:].tolist())]
        return half + [(-q, r) for q, r in reversed(half)]

    return outline


def closing(p, spec, a, b):
    """What closes the gap between two cars instead of bellows: a smooth panel
    a little inside the sides, or the car behind's own moulding."""
    foot, eaves = H["bottom"] + 0.03, H["cantrail"]
    outline = section((a + b) / 2, spec["top"])
    own = p.named(f"paint:{spec['color']}") if spec["color"] else p.body
    if spec["kind"] == "moulding":
        # Dark behind its edge.
        edge = a + spec["gap"]
        loops = [(a - 0.08, 0.2, 0.1), (edge, 0.2, 0.1), (edge, 0.012, 0.0), (b + 0.02, 0.012, 0.0)]
        dark = lambda q: q.x < edge - 0.001 or q.x < edge + 0.001
    else:
        # Rubber over the roof, and in a strip along its edge.
        edge = b - 0.06
        loops = [(a - 0.016, 0.075, 0.0), (edge, 0.075, 0.0), (edge, 0.066, 0.0), (b + 0.017, 0.066, 0.0)]
        dark = lambda q: q.z > eaves or q.x > edge - 0.001
    obj = lofted("closing", [[(x, y, z) for y, z in outline(inset, foot + up)] for x, inset, up in loops], [own, p.rubber])
    for f in obj.data.polygons:
        f.material_index = 1 if dark(f.center) else 0
    train().put(obj)
    if spec["kind"] != "moulding" and spec["notice"]:
        mid = (a + b) / 2
        for side in (-1, 1):
            train().put(side_plated("closing notice", (mid - 0.19, mid + 0.13), (2.6, 3.1), side, 0.004, p.black, 0.075)[0])


def bellows(p):
    """What joins the cars: concertina bellows (or what closes the gap
    instead) and the cables slung beside them, or where a class has no
    gangway, the bar the cars are coupled by and the hoses beside it."""
    b_, own, closure = train(), SCENE.get("between"), SCENE.get("closure")
    for a, b in SCENE["gangways"]:
        if own == "none":
            z, deck = SCENE["wheel"] / 2 + 0.12, H["bottom"] - 0.003
            parts = [pin("bar coupler", (a - 0.4, 0, z), (b + 0.4, 0, z), 0.06, p.under)]
            # It's pinned to each car's underframe.
            if deck > z + 0.05:
                parts += [box("bar coupler", x - 0.1, x + 0.1, -0.11, 0.11, z - 0.085, deck, p.under, bevel=0) for x in (a - 0.34, b + 0.34)]
            b_.put(weld("bar coupler", parts))
            for y in (-0.32, -0.2, 0.2, 0.32):
                # From each car's own floor, which isn't always as high as its sides go down to.
                ends = [(x, y, (b_.floor(x, y) or H["bottom"]) - 0.003) for x in (a - 0.12, b + 0.12)]
                b_.put(hose("inter-car hose", ends, max(0.2, min(0.4, deck - z)), 0.022, p.rubber))
        elif own:
            section_bellows(a, b, own, p)
        elif closure and closure["kind"] != "bellows":
            closing(p, closure, a, b)
        else:
            folds = p.rubbery(closure["color"]) if closure else p.corridor
            half = SCENE["width"] / 2 * (closure["half"] if closure else 0.72)
            lo, hi = closure["span"] if closure and closure["span"] else (H["bottom"] + 0.3, H["cantrail"] - 0.02)
            outline = lambda inset: rounded_rect(-half - 0.03 + inset, lo - 0.03 + inset, half + 0.03 - inset, hi + 0.03 - inset, 0.1 - inset * 0.5)
            # Behind a locomotive they are the coach's own, and stop short of it. Else they're from one car's end to the other's, each point of them as far as that's there.
            clear = closure["clear"] if closure else 0
            x0 = a + clear if clear else _up_to(a, b, outline(0.08))
            x3 = _up_to(b, a, outline(0.08))
            x1, x2 = max(a + clear, a + 0.0006), b - 0.0006
            b_.put(concertina(outline, x0, x3, x1, x2, max(3, int((x2 - x1) / 0.085)), 0.08, folds))
            # Under them, or beside them where they're as low as the floor.
            z = min(H["bottom"] + 0.2, lo - 0.09)
            beside = z < H["bottom"] + 0.05
            cables = not closure or closure["cables"]
            for side in (-1, 1) if cables else ():
                for k, drop in enumerate((0.16, 0.1)):
                    y = half + 0.09 + 0.07 * k if beside else half - 0.1 - 0.12 * k
                    b_.put(hose("jumper", ((a - 0.12, side * y, H["bottom"] + 0.2 if beside else z), (b + 0.12, side * y, H["bottom"] + 0.2 if beside else z)), drop * 1.6, 0.022, p.rubber))


def _up_to(end, other, outline):
    """How far each point of a line reaches to a car's end from the one next to it, just off it: it may be let into it, as far as a hand's breadth."""
    way = Vector((1.0 if end > other else -1.0, 0.0, 0.0))
    out = []
    for y, z in outline:
        start = Vector(((end + other) / 2, y, z))
        hits = [h[0].x for h in (own.tree.ray_cast(start, way, abs(end - other) / 2 + 0.25) for own, _ in train().bodies) if h[0] is not None]
        x = (min(hits) if way.x > 0 else max(hits)) if hits else end
        # Between two places the end may bulge a little.
        out.append(x - way.x * 0.003 if abs(x - end) < 0.25 else end - way.x * 0.003)
    return out


def section_bellows(a, b, own, p):
    """Bellows as wide as the cars, their folds the body's own section set in."""
    mat = p.rubbery(own["color"]) if own.get("color") else p.rubber
    lo, hi, shoulder = own["lo"], own["hi"], own["shoulder"]
    # Over a bogie that's under them they're an arch, or no lower than the top of it.
    under = SCENE["wheel"] / 2 + 0.5 if any(a - 1.3 < x < b + 1.3 for x in SCENE["bogies"]) else None
    if under and lo > under - 0.25:
        lo, under = max(lo, under), None
    inside = lambda y: max(0.3, half_width(y) - own["inset"] - 0.18)
    arch = [(-inside(y), y) for y in (lo + (under - lo) * k / 8 for k in range(9))] + [(inside(y), y) for y in (under - (under - lo) * k / 8 for k in range(9))] if under else []

    def outline(inset):
        # Up its side, and round its shoulder, closer together where that turns.
        up = [lo + (shoulder - lo) * i / 30 for i in range(31)]
        side = [(half_width(y) - own["inset"] - inset, y) for y in up]
        wide, tall = side[-1][0], hi - inset - shoulder
        for t in (math.pi / 2 * k / 60 for k in range(1, 61)):
            y = shoulder + tall * math.sin(t) ** (2 / 3)
            side.append((min(half_width(y) - own["inset"] - inset, wide) * max(0.0, math.cos(t)) ** (2 / 3), y))
        return side + [(-z, y) for z, y in reversed(side)] + arch

    # From one car's end to the other's, just off each.
    a, b = a + 0.0006, b - 0.0006
    train().put(concertina(outline, a, b, a, b, max(3, round((b - a) / 0.075)), 0.045, mat))


# --- Under the nose ------------------------------------------------------------------------------


def hung_from(x, z, y=0.0):
    """How high the body is over a place under it, or None inside it or clear of it."""
    at = Vector((x, y, z))
    for own, _ in train().bodies:
        if own.holds(at):
            return None
    hits = [h[0].z for h in (own.tree.ray_cast(at, Vector((0, 0, 1)), 1.2) for own, _ in train().bodies) if h[0] is not None]
    return min(hits) if hits else None


def opening(y):
    """The pocket or recess in the face at a height on the middle of it, if there's one there."""
    face = SCENE["features"].get("face") or {}
    for hole in (*(face.get("pockets") or []), *(face.get("recesses") or [])):
        line, inside = hole["outline"], False
        for (za, ya), (zb, yb) in zip(line, line[1:] + line[:1]):
            if (ya > y) != (yb > y) and za + (y - ya) / (yb - ya) * (zb - za) > 0:
                inside = not inside
        if inside:
            return hole
    return None


def standing(y):
    """Where the back of an opening in the face is, at a height on the middle of it, if there's one there."""
    hole = opening(y)
    return nose_x_clamped(y, 0.0) + hole["depth"] if hole else None


def shank(p, x, back, front, z, r):
    """The bar behind a coupler's head: to the back of the opening that it stands in, or to where its end isn't inside the body, the pocket that hangs it from there."""
    if standing(z) is not None:
        # To the back of the opening as it's been cut, and just short of it.
        # As near as it comes to any of the bar's end.
        spots = [(0.0, z), *((r * math.cos(t), z + r * math.sin(t)) for t in (math.tau * k / 8 for k in range(8)))]
        hits = [h[0].x for y, v in spots for h in (own.tree.ray_cast(Vector((front, y, v)), Vector((1, 0, 0)), 2.0) for own, _ in train().bodies) if h[0] is not None]
        if hits and min(hits) > front + 0.03:
            return [pin("coupler", (min(hits) - 0.001, 0, z), (front, 0, z), r, p.under)]
    parts = [pin("coupler", (x + back, 0, z), (front, 0, z), r, p.under)]
    over = hung_from(x + back - 0.06, z)
    if over is not None:
        # Up into the body where that's level over it, and otherwise only up to the lowest of it: cut to a step in it, its top would come out ragged. Where the body comes down to the bar, that's held by it.
        around = [over, *(t for t in (hung_from(x + back - 0.158 + 0.176 * k / 10, z, 0.119 * (j - 4) / 4) for k in range(11) for j in range(9)) if t is not None)]
        top = over + 0.02 if max(around) - min(around) < 0.002 else min(around) - 0.0006
        if top > z + r + 0.015:
            parts.append(box("coupler", x + back - 0.16, x + back + 0.02, -0.12, 0.12, z - r - 0.03, top, p.under, bevel=0))
    return parts


def hoses(p, x, y, z):
    """The air hoses, each in a loop from the head to the bar behind it."""
    out = []
    if standing(z) is not None:
        # In an opening they'd be in the dark, against its sides.
        return out
    for side in (-1, 1):
        pts = [Vector((x - 0.17, side * y, z - 0.06)), Vector((x - 0.15, side * (y + 0.05), z - 0.2)), Vector((x - 0.06, side * (y + 0.05), z - 0.27)), Vector((x + 0.06, side * y, z - 0.2)), Vector((x + 0.08, 0.0, z - 0.02))]
        line = []
        for k in range(len(pts) - 1):
            p0, p1, p2, p3 = pts[max(0, k - 1)], pts[k], pts[k + 1], pts[min(len(pts) - 1, k + 2)]
            line += [0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3) for t in (j / 8 for j in range(8))]
        out.append(tube("coupler", [*line, pts[-1]], 0.02, p.rubber))
    return out


def clad():
    """Keeps what's put under the nose clear of what's laid over it (cladding.py)."""
    skin = bpy.data.objects.get("nose skin")
    if skin and skin not in train():
        train().add(skin)


def shut_in(x, y):
    """Whether a coupler's face would be inside the body, where there's no opening for it: what's drawn of it couldn't be seen, and would only go through the body."""
    spots = [Vector((x - 0.36, 0.14 * j, y + 0.06 * k)) for j in (-1, 0, 1) for k in (0, 1)]
    # Most of it, as there may be a small hole in the body there for something else.
    return standing(y) is None and sum(any(own.holds(q) for own, _ in train().bodies) for q in spots) > 3


def coupler(p):
    clad()
    cp = SCENE["coupler"]
    kind = SCENE["gear"]["coupler"]
    if cp is None or kind == "none":
        return
    x, y = cp["x"], cp["y"]
    if shut_in(x, y):
        return
    if kind == "wedgelock":
        parts = wedgelock(p, x, y)
    elif kind == "generic":
        parts = shank(p, x, cp["back"], x - 0.15, y, 0.075)
        parts.append(box("coupler", x - 0.36, x - 0.12, -0.19, 0.19, y - 0.17, y + 0.17, p.under, bevel=0.03))
        parts.append(box("coupler", x - 0.38, x - 0.34, -0.15, 0.15, y - 0.13, y + 0.13, p.metal, bevel=0.008))
        parts += hoses(p, x, 0.12, y)
    else:
        face, _ = COUPLER_TYPES[kind]
        electrical = SCENE["gear"].get("electrical", COUPLER_TYPES[kind][1])
        # What's under it is clear of the rails.
        below = electrical and not SCENE["gear"].get("electricalAbove")
        parts = typed(p, kind, x, max(y, 0.35 + face / 2 + 0.17) if below else y, cp["back"])
    # Each has its hook on one side, or its pocket, and another's goes on it.
    made = weld("coupler", parts)
    made["one side"] = kind != "generic"
    train().put(made)
    if kind == "dellner" and standing(y) is not None:
        pocket_gear(p, x, y)


def pocket_gear(p, x, y):
    """What's in an open pocket or recess round an automatic coupler, as 345042 shows it close up: the draw gear at the
    back that the bar goes into, the arm under the bar that keeps it in the middle, an air pipe and its cock
    along one side, a cable in a loop from the roof of the recess round to the head on the other, and the
    brackets the pipes are held by."""
    wall = standing(y)
    hole = opening(y)["outline"]
    lo, hi = min(q[1] for q in hole), max(q[1] for q in hole)
    half = max(abs(q[0]) for q in hole)
    front = x - 0.385
    into = wall + 0.04
    def put(obj, **k):
        # Pipes and cables go along one side; none of it has a twin.
        obj["one side"] = True
        train().put(obj, **k)

    # The draw gear: a cast block on the back wall, the bar going into it.
    put(box("draw gear", wall - 0.13, into, -0.17, 0.17, y - 0.13, y + 0.11, p.under, bevel=0.02))
    # The arm under the bar, from the floor of the recess up to it.
    put(box("centring arm", front + 0.16, front + 0.22, -0.05, 0.05, lo - 0.03, y - 0.06, p.under, bevel=0.008))
    # An air pipe along the viewer's left, its cock at the front with a handle.
    side, tall = half - 0.16, y + 0.17
    put(pin("air pipe", (into, side, tall), (front + 0.1, side, tall), 0.022, p.metal))
    cock = [box("air cock", front + 0.04, front + 0.12, side - 0.035, side + 0.035, tall - 0.035, tall + 0.035, p.metal, bevel=0.008),
            pin("air cock", (front + 0.085, side, tall + 0.03), (front + 0.085, side - 0.1, tall + 0.09), 0.009, p.under),
            pin("air cock", (front + 0.06, side, tall), (front + 0.11, side, tall), 0.026, p.under)]
    put(weld("air cock", cock))
    # The brackets hung from the recess's roof that the pipes are held by. They only meet the roof: going up into it,
    # they'd come out through a face that leans back over the recess, as the 700's yellow does.
    # Over a coupler whose electrical head rides on top, there's no room for what would hang over the middle.
    above = SCENE["gear"].get("electricalAbove")
    for k, z in enumerate((side - 0.12, 0.06, -0.3)):
        if above and abs(z) < 0.26:
            continue
        put(box(f"pipe bracket{k}", wall - 0.25 + 0.08 * k, wall - 0.21 + 0.08 * k, z - 0.04, z + 0.04, hi - 0.16, hi + 0.002, p.metal, bevel=0.004), small=True)
    # A cable in a loop on the viewer's right, near the front where it shows: down from the roof, round the
    # recess's corner and along its floor to the head's side.
    far = -(half - 0.12)
    mid = (hi + lo) / 2
    pts = [Vector((front + 0.24, far + 0.2, hi - 0.01)), Vector((front + 0.2, far + 0.05, hi - 0.1)), Vector((front + 0.17, far, mid)),
           Vector((front + 0.17, far + 0.06, lo + 0.1)), Vector((front + 0.17, far + 0.22, lo + 0.07)), Vector((front + 0.15, -0.3, y - 0.1)), Vector((front + 0.12, -0.19, y - 0.06))]
    line = []
    for k in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(0, k - 1)], pts[k], pts[k + 1], pts[min(len(pts) - 1, k + 2)]
        line += [0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3) for t in (j / 10 for j in range(10))]
    put(tube("cable", [*line, pts[-1]], 0.018, p.rubber))
    if SCENE["gear"].get("coil"):
        # A coiled spring across one side, from the recess's wall to the head's side, at the head's height: what holds
        # the head straight when it's not coupled (on the left on 700121 and 700142, the right on 717023).
        sign = 1 if SCENE["gear"]["coil"] == "left" else -1
        r, turns = 0.042, 9
        if SCENE["gear"].get("coilUpright"):
            # From high on the recess's side wall down and in to the head's side (717023).
            a, b = Vector((front + 0.2, sign * (half - 0.07), hi - 0.06)), Vector((front + 0.2, sign * 0.26, y - 0.05))
        else:
            a, b = Vector((front + 0.2, sign * (half - 0.02), y)), Vector((front + 0.2, sign * 0.24, y))
        along = (b - a).normalized()
        u = Vector((1, 0, 0))
        v = along.cross(u).normalized()
        steps = turns * 16
        helix = [a + (b - a) * (t / steps) + u * (r * math.cos(t * math.tau / 16)) + v * (r * math.sin(t * math.tau / 16)) for t in range(steps + 1)]
        put(tube("coil", helix, 0.007, p.metal))
    # A rod from the bar behind the head back across to the recess's far wall.
    put(pin("support rod", (x - 0.06, -0.03, y - 0.02), (wall + 0.03, far + 0.05, y - 0.06), 0.018, p.under))
    # Brackets on the floor, where the pipes come up out of it.
    for k, z in enumerate((0.0, far + 0.22)):
        put(box(f"floor bracket{k}", front + 0.12, front + 0.2, z - 0.04, z + 0.04, lo - 0.03, lo + 0.07, p.metal, bevel=0.006), small=True)
    # Plates hung from the roof near the front, with the pipes' clips on them.
    for k, z in enumerate((0.22, -0.05)):
        if above:
            continue
        put(box(f"roof plate{k}", front + 0.1, front + 0.14, z - 0.05, z + 0.05, hi - 0.17, hi + 0.002, p.metal, bevel=0.004), small=True)


def typed(p, kind, x, y, back):
    """A coupler of a known type, its head forward of the nose face at x
    (negative is forward), centred y up."""
    face, _ = COUPLER_TYPES[kind]
    electrical = SCENE["gear"].get("electrical", COUPLER_TYPES[kind][1])
    h = face / 2
    colour = SCENE["gear"]["couplerColour"]
    # The coupler's bare metal, or its own colour where it has one.
    metal = p.named(f"matte:{colour}") if colour else p.coupler
    parts = shank(p, x, back, x - 0.14, y, 0.075)
    if kind in ("dellner", "scharfenberg"):
        # A dark cast head behind a bare metal face that's wider than it's tall, its corners well rounded, with
        # two round openings side by side: in one a cone stands, the other's the funnel that another's cone goes
        # into, and an air port under them (345049 and 345042 close up).
        front, wide, high, hole = x - 0.385, 0.205, 0.155, 0.082
        holes = [(0.098, y + 0.01), (-0.098, y + 0.01)]
        head = box("coupler", x - 0.345, x - 0.12, -wide + 0.03, wide - 0.03, y - high + 0.025, y + high - 0.025, p.under, bevel=0)
        # Only its face is bare metal, a thin plate; behind that the head's a dark casting of the same shape.
        plate_ = plate("coupler", [(-wide, y - high), (wide, y - high), (wide, y + high), (-wide, y + high)], front, front + 0.016, metal, radius=0.085, bevel=0.005, axis="x")
        cast = plate("coupler", [(-wide + 0.006, y - high + 0.006), (wide - 0.006, y - high + 0.006), (wide - 0.006, y + high - 0.006), (-wide + 0.006, y + high - 0.006)], front + 0.012, x - 0.3, p.under, radius=0.08, bevel=0.01, axis="x")
        cutters = [pin("hole", (front - 0.01, z, c), (front + (0.12 if z < 0 else 0.03), z, c), hole, metal) for z, c in holes]
        parts.append(fit(weld("coupler", [head, cast, plate_]), *cutters))
        for obj in cutters:
            bpy.data.objects.remove(obj, do_unlink=True)
        # The cone stands out of the shallow opening; the funnel's is deep, into the head behind.
        z, c = holes[0]
        # A big round-nosed cone, nearly as wide as its opening (345042).
        line = softened([(0, hole - 0.006), (0.04, hole - 0.006), (0.09, 0.06), (0.12, 0.035), (0.135, 0.0)], 0.012)
        parts.append(turned("coupler", (front + 0.02, z, c), (front - 0.11, z, c), line, p.under))
        parts.append(pin("coupler", (front - 0.004, 0.0, y - high + 0.035), (front + 0.003, 0.0, y - high + 0.035), 0.016, p.rubber))
        # The hook's bar across each opening, a little in from the face, and its lever out at the side.
        for z, c in holes:
            parts.append(box("coupler", front + 0.03, front + 0.06, z - hole - 0.004, z + hole + 0.004, c - 0.016, c + 0.016, p.under, bevel=0.004))
        # The hook's pivot, an upright pin on the head's side, and its arm reaching forward past the plate.
        parts.append(pin("coupler", (front + 0.08, -wide - 0.035, y - 0.075), (front + 0.08, -wide - 0.035, y + 0.075), 0.032, p.under))
        parts.append(box("coupler", front + 0.045, x - 0.16, -wide - 0.05, -wide + 0.03, y - 0.03, y + 0.04, p.under, bevel=0.01))
        parts.append(box("coupler", front - 0.02, front + 0.06, -wide - 0.075, -wide - 0.035, y - 0.022, y + 0.022, p.under, bevel=0.008))
    elif kind == "tomlinson":
        # A pale head, its face square with rounded corners: on one side a round disc with a notch across it, on the
        # other a deep opening, nearly square, that another's disc goes into, an air port between them low down, and
        # a ribbed plate along its top (FOTF, classes/FOTF/refs, South Hayward 2024).
        front, wide, high = x - 0.385, 0.19, 0.145
        square = lambda z0, y0, z1, y1: [(z0, y0), (z1, y0), (z1, y1), (z0, y1)]
        head = plate("coupler", square(-wide, y - high, wide, y + high), front, x - 0.14, metal, radius=0.075, bevel=0.02, axis="x")
        funnel = plate("hole", square(-0.17, y - 0.09, -0.01, y + 0.1), front - 0.01, front + 0.12, metal, radius=0.04, bevel=0, axis="x")
        parts.append(fit(head, funnel))
        bpy.data.objects.remove(funnel, do_unlink=True)
        # Deep in the opening, dark.
        parts.append(plate("coupler", square(-0.165, y - 0.085, -0.015, y + 0.095), front + 0.1, front + 0.125, p.black, radius=0.035, bevel=0, axis="x"))
        parts.append(pin("coupler", (front + 0.01, 0.1, y + 0.005), (front - 0.004, 0.09, y + 0.005), 0.084, p.under))
        parts.append(pin("coupler", (front + 0.01, 0.09, y + 0.005), (front - 0.012, 0.09, y + 0.005), 0.076, metal))
        parts.append(box("coupler", front - 0.016, front - 0.008, 0.09, 0.165, y - 0.012, y + 0.012, p.under, bevel=0.003))
        parts.append(pin("coupler", (front + 0.004, 0.0, y - high + 0.04), (front - 0.006, 0.0, y - high + 0.04), 0.022, p.black))
        for k in range(6):
            z = -wide + 0.03 + k * (2 * wide - 0.06) / 5
            parts.append(box("coupler", front + 0.01, x - 0.2, z - 0.025, z + 0.025, y + high, y + high + 0.018, metal, bevel=0.004))
        for side in (-1, 1):
            parts.append(box("coupler", front + 0.02, front + 0.1, side * wide - 0.012, side * wide + 0.012, y - 0.08, y + 0.08, metal, bevel=0.004))
    elif kind == "gf":
        # A wide carrier, a box with a yellow label at each end of it, and between them the head: a cone beside the hole that another's goes into.
        parts.append(box("coupler", x - 0.35, x - 0.12, -0.42, 0.42, y - 0.12, y + 0.12, p.under, bevel=0.02))
        for side in (-1, 1):
            z0, z1 = sorted((side * 0.28, side * 0.45))
            parts.append(box("coupler", x - 0.4, x - 0.3, z0, z1, y - h, y + h, metal, bevel=0.02))
            parts.append(box("coupler", x - 0.403, x - 0.398, side * 0.365 - 0.025, side * 0.365 + 0.025, y - 0.08, y + 0.02, p.named("paint:#E3B52C"), bevel=0))
        parts.append(box("coupler", x - 0.41, x - 0.32, -0.23, 0.23, y - h + 0.02, y + h - 0.02, metal, bevel=0.035))
        line = softened([(0, 0.08), (0.04, 0.08), (0.05, 0.045), (0.1, 0.035)], 0.008)
        parts.append(turned("coupler", (x - 0.4, 0.1, y), (x - 0.5, 0.1, y), line, metal))
        parts.append(pin("coupler", (x - 0.418, -0.1, y), (x - 0.4, -0.1, y), 0.085, p.black))
    elif kind == "bsi":
        # A block of dull metal under a plate, on its face a hook and, beside it, the hole that another's goes into.
        dull = p.named("matte:#5E5F5C")
        parts.append(box("coupler", x - 0.345, x - 0.12, -h * 0.9, h * 0.9, y - h * 0.8, y + h * 0.72, dull, bevel=0.018))
        # It's under the rounding of the block's top.
        parts.append(box("coupler", x - 0.365, x - 0.18, -h * 1.08, h * 1.08, y + h * 0.72 - 0.02, y + h * 0.95, metal, bevel=0.01))
        parts.append(box("coupler", x - 0.445, x - 0.34, h * 0.28, h * 0.68, y - 0.055, y + 0.055, metal, bevel=0.016))
        parts.append(pin("coupler", (x - 0.347, -h * 0.42, y - 0.005), (x - 0.33, -h * 0.42, y - 0.005), 0.065, p.black))
        parts.append(pin("coupler", (x - 0.35, -h * 0.42, y - 0.005), (x - 0.34, -h * 0.42, y - 0.005), 0.028, dull))
    else:
        # Tightlock: a knuckle upright on one side of the head, a guard arm on the other, and the electrical head, a grey box with a rounded front, hung below.
        parts.append(box("coupler", x - 0.34, x - 0.12, -h, h, y - h * 0.85, y + h * 0.85, p.under, bevel=0.03))
        parts.append(pin("coupler", (x - 0.375, h * 0.55, y - h), (x - 0.375, h * 0.55, y + h), 0.055, p.under))
        parts.append(box("coupler", x - 0.42, x - 0.32, -h, -h * 0.4, y - h * 0.6, y + h * 0.6, p.under, bevel=0.02))
        parts.append(box("coupler", x - 0.3, x - 0.06, -0.17, 0.17, y - h - 0.17, y - h * 0.8, metal, bevel=0.04))
    if electrical and kind == "tomlinson":
        # The electrical head below, an orange box with a danger sign each side of its face.
        parts.append(box("coupler", x - 0.37, x - 0.12, -0.17, 0.17, y - h - 0.17, y - h - 0.01, p.named("paint:#D9702A"), bevel=0.015))
        for side in (-1, 1):
            parts.append(box("coupler", x - 0.373, x - 0.369, side * 0.1 - 0.035, side * 0.1 + 0.035, y - h - 0.13, y - h - 0.05, p.named("paint:#E8C62E"), bevel=0))
            parts.append(box("coupler", x - 0.375, x - 0.371, side * 0.1 - 0.01, side * 0.1 + 0.01, y - h - 0.115, y - h - 0.065, p.black, bevel=0))
    elif electrical and SCENE["gear"].get("electricalAbove") and kind in ("dellner", "scharfenberg"):
        # The electrical head rides over the mechanical one on a bracket, as a Desiro City's does (700121, 700142):
        # a dull grey box as wide as the face plate, a cover over its front with two warning signs and a label.
        lo = y + 0.155 + 0.02
        hi = lo + 0.13
        case = p.named(f"matte:{SCENE['gear'].get('caseColour') or '#505254'}")
        parts.append(box("coupler", x - 0.3, x - 0.16, -0.06, 0.06, y + 0.1, lo + 0.01, p.under, bevel=0.006))
        parts.append(box("coupler", x - 0.355, x - 0.1, -0.21, 0.21, lo, hi, case, bevel=0.012))
        parts.append(box("coupler", x - 0.37, x - 0.35, -0.195, 0.195, lo + 0.012, hi - 0.012, case, bevel=0.005))
        for z in (-0.12, 0.12):
            parts.append(box("coupler", x - 0.3715, x - 0.368, z - 0.03, z + 0.03, (lo + hi) / 2 - 0.028, (lo + hi) / 2 + 0.028, p.named("paint:#E3B52C"), bevel=0))
        parts.append(box("coupler", x - 0.3715, x - 0.368, -0.035, 0.035, (lo + hi) / 2 - 0.015, (lo + hi) / 2 + 0.015, p.named("paint:#E6E6E2"), bevel=0))
    elif electrical:
        # The electrical head on its slide below.
        parts.append(box("coupler", x - 0.36, x - 0.1, -h * 0.9, h * 0.9, y - h - 0.17, y - h - 0.03, p.black, bevel=0.02))
        parts.append(box("coupler", x - 0.372, x - 0.35, -h * 0.84, h * 0.84, y - h - 0.16, y - h - 0.04, p.metal, bevel=0.008))
        # Its danger sign.
        parts.append(box("coupler", x - 0.3735, x - 0.37, -0.035, 0.035, y - h - 0.135, y - h - 0.065, p.named("paint:#E3B52C"), bevel=0))
        parts.append(box("coupler", x - 0.28, x - 0.16, -0.06, 0.06, y - h - 0.06, y - h + 0.06, p.under, bevel=0))
    return parts + hoses(p, x, h - 0.03, y)


def wedgelock(p, x, y):
    """London Underground's automatic coupler, its face 0.3 m ahead of the
    body: a wide head with rounded ends, on the near half the pocket, on the
    far half the wedge that goes into another's, and the lug under it."""
    front = x - 0.3
    head = p.named("paint:#4F4A45")
    parts = shank(p, x, 0.7, front + 0.1, y, 0.09)
    parts.append(plate("coupler", [(-0.28, y - 0.115), (0.28, y - 0.115), (0.28, y + 0.115), (-0.28, y + 0.115)], front, front + 0.16, head, radius=0.075, bevel=0.014, axis="x"))
    square = lambda z0, y0, z1, y1: [(z0, y0), (z1, y0), (z1, y1), (z0, y1)]
    parts.append(plate("coupler", square(-0.215, y - 0.062, -0.035, y + 0.062), front - 0.002, front + 0.01, p.metal, radius=0.016, bevel=0, axis="x"))
    parts.append(plate("coupler", square(-0.205, y - 0.052, -0.045, y + 0.052), front - 0.004, front + 0.012, p.black, radius=0.012, bevel=0, axis="x"))
    parts.append(box("coupler", front - 0.1, front + 0.02, 0.04, 0.16, y - 0.035, y + 0.035, head, bevel=0.01))
    parts.append(box("coupler", front - 0.16, front - 0.06, 0.06, 0.13, y - 0.022, y + 0.022, p.metal, bevel=0.01))
    for z, dy in ((0.21, 0.04), (0.21, -0.05), (-0.12, -0.085), (0.1, -0.085)):
        parts.append(pin("coupler", (front + 0.01, z, y + dy), (front - 0.008, z, y + dy), 0.02, p.rubber))
    parts.append(box("coupler", front + 0.02, front + 0.08, -0.095, -0.015, y - 0.17, y - 0.1, head, bevel=0.015))
    return parts


def buffers(p):
    """A locomotive's buffers, their heads at x 0 (model/types.ts Nose.buffers): an oval or rectangular head, its ram and housing,
    the beam they stand on, the drawhook between them and a pair of hoses."""
    clad()
    z = SCENE["buffers"]
    if z is None:
        return
    pl = SCENE.get("plough")
    # The beam's face is 0.62 m behind the heads, or under the nose's foot where that's nearer.
    beam = min(0.62, pl["x"]) if pl else 0.62
    back = max(beam + 0.34, pl["x"] + 0.06) if pl else beam + 0.34
    # Up to the floor behind it.
    floor = train().floor(beam + 0.12, 0.0) - 0.003
    top = min(z + 0.2, floor) if floor > z + 0.02 else z + 0.2
    parts = [box("buffer beam", beam, back, -1.16, 1.16, z - 0.23, top, p.black, bevel=0), box("buffer beam", beam - 0.22, beam + 0.02, -0.035, 0.035, z - 0.06, z + 0.06, p.metal, bevel=0.01)]
    train().put(weld("buffer beam", parts))
    for side in (-1, 1):
        pts = [Vector((beam + 0.02, side * 0.42, z - 0.08)), Vector((beam - 0.04, side * 0.42, z - 0.1)), Vector((beam - 0.1, side * 0.42, z - 0.2)), Vector((beam - 0.14, side * 0.42, z - 0.42))]
        hose = train().put(tube("buffer hose", [(1 - t) ** 3 * pts[0] + 3 * t * (1 - t) ** 2 * pts[1] + 3 * t * t * (1 - t) * pts[2] + t**3 * pts[3] for t in (k / 16 for k in range(17))], 0.024, p.rubber))
        if hose:
            # It hangs from the beam, its lower end free, as a brake hose does.
            hose["free end"] = True
    for side in (-1, 1):
        y = side * 0.865
        line = softened([(0.02, 0.075), (0.26, 0.075), (0.26, 0.125), (beam, 0.125)], 0.006)
        ram = turned("buffer", (0, y, z), (beam, y, z), line, [p.black, p.metal], lambda d, r: 1 if d < 0.259 else 0, sides=32)
        flat = SCENE["bufferHeads"]
        if flat:
            head = box("buffer", 0.0, 0.05, y - flat["width"] / 2, y + flat["width"] / 2, z - flat["height"] / 2, z + flat["height"] / 2, p.black, bevel=0.02)
        else:
            # Its head's a little domed, and wider than it's tall.
            head = turned("buffer", (0, 0, 0), (0.04, 0, 0), [(0.0, 0.0), (0.001, 0.06), (0.004, 0.12), (0.01, 0.17), (0.016, 0.178), (0.035, 0.18)], p.black, sides=48)
            head.data.transform(Matrix.Translation((0, y, z)) @ Matrix.Scale(1.4, 4, (0, 1, 0)))
        train().put(weld("buffer", [head, ram]))


def plough(p):
    """A snowplough under the leading end (model/types.ts Plough): a bent
    steel plate, its point on the centre line leading its outer ends, the
    foot raked forward of the top."""
    pl = SCENE.get("plough")
    if not pl:
        return
    x0, hw, rake, thick = pl["x"], pl["halfWidth"], pl.get("rake", 0.08), 0.025
    # Bent round in its middle, not folded.
    slope = (pl["ahead"] - pl["sides"]) / hw
    bend, turn = min(0.2, hw / 3), math.atan(slope)
    r = bend / math.tan(turn / 2) if abs(turn) > 0.02 else 0
    n = max(2, math.ceil(math.degrees(abs(turn)) / 2.4))
    ahead = lambda y: pl["ahead"] - slope * abs(y)
    at = [-hw, *([math.sin(turn * k / n) * r for k in range(-n, n + 1)] if r else [0.0]), hw]
    loops = []
    for y in at:
        lead = ahead(y) if not r or abs(y) >= math.sin(abs(turn)) * r - 1e-6 else ahead(math.sin(turn) * r) + (math.sqrt(r * r - y * y) - math.cos(turn) * r) * math.copysign(1, slope)
        x = x0 - lead
        loops.append([(x, y, pl["top"]), (x - rake, y, pl["bottom"]), (x - rake + thick, y, pl["bottom"]), (x + thick, y, pl["top"])])
    train().put(lofted("plough", loops, [paint("plough", srgb(pl["color"]))]))
    # The brackets that hang it from the body, behind it.
    for side in (-1, 1):
        y = min(0.55, hw * 0.6)
        x = x0 - (pl["ahead"] + (pl["sides"] - pl["ahead"]) * y / hw)
        over = train().floor(x + 0.16, y)
        if pl["top"] < over < pl["top"] + 0.6:
            train().put(box("plough bracket", x - rake, x + 0.28, side * (y - 0.04), side * (y + 0.04), max(pl["bottom"] + 0.05, pl["top"] - 0.2), over + 0.01, p.under, bevel=0))
    report("plough", "snowplough", True, f"{2 * hw:.2f} m wide, {pl['bottom']:.2f}-{pl['top']:.2f} m up, point {pl['ahead']:.2f} m ahead of the face")
