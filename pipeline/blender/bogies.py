"""Bogies: wheels pressed onto their axles, axleboxes on the axles' ends, springs on
those, a frame on the springs and air springs on the frame to the body above. One is
built about the middle of the track, all of its near side, and the rest is that mirrored."""

import math

import bpy
from mathutils import Matrix, Vector

from body import box, link
from built import Built
from common import FEATURES, HALF, H, SCENE, half_width, report
from forms import bar, coil, joined, mirrored, pin, plate, softened, turned
from solid import Shape, fit, weld

GAUGE = 0.7175
# What the bogies stand under: the sides may come down past it (model/types.ts ClassArt.floor).
FLOOR = SCENE.get("floor", H["bottom"])
# How near a part comes to the body: any more and there'd be a line of daylight over it.
JOINT = 0.0006


def floor_over(wheel):
    """How high the floor is over wheels that big: where they'd come up through the body's, there's a well in it for them."""
    return FLOOR if FLOOR > wheel + 0.045 else wheel + 0.1


def well(top):
    """How far out from the middle a well that high goes: the body's sides are left outside it."""
    return min(half_width(H["bottom"] + (top - H["bottom"]) * k / 8) for k in range(9)) - 0.07


def openings(kind, c, car, cuts):
    """What's cut out of a car over a bogie of a kind that's at c."""
    reach = (kind["wheelbase"] + kind["wheel"]) / 2
    return [cut["outline"] for cut in cuts if cut["car"] == car and min(q[0] for q in cut["outline"]) < c + reach and max(q[0] for q in cut["outline"]) > c - reach]


def level(outline, z):
    """How far along a closed outline [x, z] goes at a height, or nothing if it isn't there."""
    at = [a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) for a, b in zip(outline, [*outline[1:], outline[0]]) if (a[1] <= z) != (b[1] <= z)]
    return (min(at), max(at)) if at else None


def ceiling(kind):
    """How high the body is over a kind's bogies: its floor, or where what's cut out of it for them ends, if that's lower."""
    top, cuts = floor_over(kind["wheel"]), FEATURES.get("cutaways") or []
    for c in kind["centres"]:
        for i, car in enumerate(SCENE["cars"]):
            if car.get("bare") and car["x0"] - 0.1 <= c <= car["x0"] + car["length"] + 0.1:
                top = min([top, *(max(q[1] for q in line) for line in openings(kind, c, i, cuts))])
    return top


def wells():
    """Cuts a well in the body over each bogie whose wheels would come up through its floor, or that the body comes down over with an opening in its side that's narrower than the bogie (body.py `cutaway`)."""
    cuts = FEATURES.get("cutaways") or []
    for kind in SCENE["bogieSets"]:
        top = floor_over(kind["wheel"])
        reach = kind["wheelbase"] / 2 + max(0.6, kind["wheel"] / 2 + 0.09) if kind["wheelbase"] > 0.1 else kind["wheel"] / 2 + 0.09
        for c in kind["centres"]:
            for i, car in enumerate(SCENE["cars"]):
                if not (car["x0"] < c + reach and car["x0"] + car["length"] > c - reach):
                    continue
                up = top
                if top <= FLOOR:
                    over = openings(kind, c, i, cuts)
                    # Not in one that's shorter than its bogie, which would have nothing left of its ends.
                    if not over or not car.get("bare") or car["length"] < 2 * reach + 0.2:
                        continue
                    # Where its wheels and its frame are, the body's opening has to be as wide as they are.
                    lo, hi = c - (kind["wheelbase"] + kind["wheel"]) / 2, c + (kind["wheelbase"] + kind["wheel"]) / 2
                    wide = [level(line, z) for line in over for z in (0.15, kind["wheel"] / 2, 0.5)]
                    if all(w for w in wide) and min(w[0] for w in wide) <= lo + 0.02 and max(w[1] for w in wide) >= hi - 0.02:
                        continue
                    up = min(max(q[1] for q in line) for line in over) - 0.004
                line = [[c - reach, H["bottom"] - 0.3], [c - reach, up], [c + reach, up], [c + reach, H["bottom"] - 0.3]]
                FEATURES.setdefault("cutaways", []).append({"car": i, "outline": line, "radius": 0.03, "within": well(up), "color": "paint:under"})


wells()


def toned(colour, by):
    """A hex colour made lighter or darker."""
    return "#" + "".join(f"{max(0, min(255, round(int(colour[i : i + 2], 16) * by))):02X}" for i in (1, 3, 5))


def span(pts, x):
    """How low and how high an outline [x, z] is at x."""
    at = [a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(pts, [*pts[1:], pts[0]]) if min(a[0], b[0]) <= x <= max(a[0], b[0]) and abs(b[0] - a[0]) > 1e-9]
    return (min(at), max(at)) if at else (None, None)


def wheelset(p, x, gauge, end, discs=(), mounted=None, hub=None, cover=None):
    """Two wheels on their axle, with the brake discs on it or on the wheels' own faces, as one piece: `end` is how far out
    the axle goes, `discs` how far out each disc is and how big, `mounted` a disc on each wheel's outer face, and `cover`
    the cover on the axle's end, where that can be seen: how big and how far out it is."""
    R = SCENE["wheel"] / 2
    # A wheel's flange is this far out, and its axle this thick.
    w, axle = gauge - 0.005, min(0.08, R * 0.2)
    half = [(0.0, axle)]
    for y, r in discs:
        y = min(y, w - 0.12)
        half += [(y - 0.055, axle), (y - 0.055, axle + 0.05), (y - 0.032, axle + 0.05), (y - 0.032, r), (y + 0.032, r), (y + 0.032, axle + 0.05), (y + 0.055, axle + 0.05), (y + 0.055, axle)]
    boss = axle + 0.03
    # Its hub, the dished web, and the rim with its flange and tread.
    half += [(w - 0.03, axle), (w - 0.03, boss), (w - 0.005, boss + 0.015), (w + 0.03, boss + 0.05), (w + 0.02, R - 0.09), (w, R - 0.075), (w - 0.026, R - 0.05), (w - 0.026, R + 0.02), (w - 0.018, R + 0.03),
             (w - 0.004, R + 0.028), (w + 0.006, R + 0.006), (w + 0.02, R), (w + 0.13, R), (w + 0.13, R - 0.055), (w + 0.07, R - 0.07)]
    if mounted:
        rim, eye = min(mounted["outer"], R - 0.085), mounted["inner"]
        half += [(w + 0.05, rim + 0.01), (w + 0.05, rim), (w + 0.105, rim), (w + 0.105, eye), (w + 0.113, eye)]
    else:
        half += [(w + 0.045, R - 0.09), (w + 0.06, boss + 0.05), (w + 0.085, boss + 0.02), (w + 0.11, boss)]
    out = half[-1][0]
    if cover:
        size, reach = cover
        reach = max(reach, out + 0.02)
        half += [(out, size), (reach, size), (reach, size * 0.55), (reach + 0.01, size * 0.55)]
    elif end > out + 0.004:
        half += [(out, axle * 0.9), (end, axle * 0.9)]
    else:
        half += [(out, axle * 0.9), (out + 0.008, axle * 0.9)]
    half = softened(half, 0.007)
    # A long face is a chain of short ones.
    for k in range(len(half) - 1, 0, -1):
        (y0, r0), (y1, r1) = half[k - 1], half[k]
        n = math.ceil(abs(y1 - y0) / 0.07)
        half[k:k] = [(y0 + (y1 - y0) * i / n, r0 + (r1 - r0) * i / n) for i in range(1, n)]
    far = half[-1][0]

    def pick(d, r):
        y = abs(d - far)
        if w - 0.04 < y < w + 0.135 and r > R - 0.004:
            return 1
        if y < w - 0.031:
            return 2
        if mounted and y > w + 0.06 and rim + 0.002 > r > eye + 0.001:
            return 3
        if mounted and y > w + 0.104 and r > (cover[0] if cover else axle):
            return 4
        if y > out + 0.001:
            return 6 if cover and y > reach + 0.0005 else 5
        return 0

    # Straight across the middle, without a ring of places on it if it's the same all the way there.
    middle = [] if abs(half[0][1] - half[1][1]) < 1e-9 else [(far, half[0][1])]
    line = [(far - y, r) for y, r in half[:0:-1]] + middle + [(far + y, r) for y, r in half[1:]]
    mats = [p.wheel, p.tread, p.frame, (mounted or {}).get("paint") or p.disc, hub or p.wheel, (cover and p.axlebox) or p.frame, p.metal]
    return turned("wheelset", (x, -far, R), (x, far, R), line, mats, pick, sides=56)


def damper(a, b, r, sleeve, rod):
    """A telescopic damper: a rod in a thicker sleeve, and at each end the eye it's hung by."""
    far = (Vector(b) - Vector(a)).length
    eye = min(1.5 * r, far / 6)
    line = [(0, 0.5 * r), (0.2 * eye, 0.72 * r), (eye, 0.72 * r), (eye, 0.5 * r), (1.35 * eye, 0.5 * r), (1.35 * eye, r), (0.62 * far, r), (0.62 * far, 0.55 * r), (far - eye, 0.55 * r), (far - eye, 0.72 * r), (far - 0.2 * eye, 0.72 * r), (far, 0.5 * r)]
    return turned("damper", a, b, softened(line, 0.004), [sleeve, rod], lambda d, _: 1 if d > 0.62 * far else 0)


def cushion(x, y, foot, lo, hi, R, bag, seat):
    """An air spring: a bag of rubber that bulges between two plates, from `lo` to `hi`, its seat standing on `foot`."""
    tall = hi - 0.014 - lo
    line = []
    if lo - 0.018 - foot > 0.004:
        line += [(0, min(0.66 * R, 0.24)), (lo - 0.018 - foot, min(0.66 * R, 0.24))]
    line += [(lo - 0.018 - foot, 0.88 * R), (lo - foot, 0.88 * R)]
    line += [(lo - foot + tall * t, R * (0.78 + 0.22 * math.sin(math.pi * t) ** 0.6)) for t in (k / 18 for k in range(19))]
    line += [(hi - 0.014 - foot, 0.9 * R), (hi - foot, 0.9 * R)]
    return turned("airspring", (x, y, foot), (x, y, hi), line, [bag, seat], lambda d, _: 0 if lo - foot + 1e-4 < d < hi - 0.014 - foot - 1e-4 else 1, sides=48)


def chevron(x, y0, y1, z0, z1, lean, rubber, plates, step=0.006):
    """A spring of rubber with steel plates bonded into it, standing on edge and leaning along the train: the rubber stands `step` in from the plates."""
    shift = math.tan(lean) * (z1 - z0) / 2
    if plates is rubber:
        return plate("chevron", [(x - 0.066 - shift, z0), (x + 0.066 - shift, z0), (x + 0.066 + shift, z1), (x - 0.066 + shift, z1)], y0, y1, rubber, radius=0.0, bevel=0.0)
    layers = []
    n, each = 5, 0.026
    for m in range(n):
        at = x + (m - (n - 1) / 2) * each
        shift = math.tan(lean) * (z1 - z0) / 2
        # Each goes a hair into the next, so that they're one.
        a, b = at - each / 2 - 0.0005, at + each / 2 + 0.0005
        inset = step if m % 2 == 0 else 0.0
        layers.append(plate("chevron", [(a - shift, z0 + inset), (b - shift, z0 + inset), (b + shift, z1 - inset), (a + shift, z1 - inset)], y0 + inset, y1 - inset, plates if m % 2 else rubber, radius=0.0, bevel=0.0))
    return weld("chevron", layers)


class Making:
    """A bogie as it's being made: what's on its near side (across from the middle, y from 0 up) and what runs right across."""

    def __init__(self, p, shape):
        self.p, self.shape, self.b = p, shape, Built()
        self.r, self.wb = SCENE["wheel"] / 2, SCENE["wheelbase"] / 2
        self.floor = min(floor_over(SCENE["wheel"]), SCENE.get("ceiling", 9.0))
        self.deck = self.floor - JOINT
        self.r0, self.kx = shape["wheel"] / 2, self.wb / (shape["wheelbase"] / 2)
        top = max(y for _, y in shape["frame"])
        self.k = min(1.0, (self.floor - 0.03 - self.r) / (top - self.r0))
        # A measured colour has its dust in it already.
        dirt = shape.get("dirt", 0.3 if shape.get("color") else 0.75)
        plain = shape.get("plain")
        self.paint = p.frame if plain else p.geared(shape.get("color") or "#33322F", dirt)
        self.own = lambda colour, usual: p.geared(colour, dirt) if colour else usual
        # What isn't said is in the frame's dust: a damper a little lighter, its rod and the air springs darker.
        self.dusty = lambda by, usual: p.geared(toned(shape["color"], by), dirt) if shape.get("color") else usual
        self.axles = [x * self.kx for x in shape["axles"]] if shape.get("axles") else [-self.wb, self.wb]
        self.gauge = shape["gauge"] / 2 if shape.get("gauge") else GAUGE
        self.z0, self.z1 = shape.get("frameZ") or (0.93, 1.06)
        # The frames run between the wheels.
        self.inside = self.z1 < self.gauge
        half = [(x * self.kx, self.up(y)) for x, y in shape["frame"]]
        # Its other half mirrored, without the points on the middle twice.
        self.outline = half if shape.get("whole") else half + [(-x, z) for x, z in half[::-1] if x > 0.005]
        self.box = shape.get("axlebox") or {}
        # How far out an axlebox's inner and outer faces are, not where the frame's are.
        a0, a1 = self.box.get("z") or ((self.z0, self.z1) if self.inside else (0.93, 1.07))
        self.a0, self.a1 = a0 - (0.004 if abs(a0 - self.z0) < 0.004 else 0), a1 + (0.004 if abs(a1 - self.z1) < 0.004 else 0)
        self.bags = [s for s in shape.get("springs") or [] if s["kind"] == "air"]
        # Those that only some of a train's bogies have, and which: {what they are for: its parts}.
        self.some = {}
        self.over = self.above()

    def above(self):
        """The body over it where there's a well in that, for its parts to keep out of."""
        if self.floor <= FLOOR:
            return None
        reach, out = self.wb + max(0.6, self.r + 0.09) - JOINT, well(self.floor) - JOINT
        slab = box("body", -self.wb - 3, self.wb + 3, -HALF - 0.1, HALF + 0.1, FLOOR - JOINT, self.floor + 0.6, self.paint, bevel=0)
        hole = box("well", -reach, reach, -out, out, -1, self.floor - JOINT, self.paint, bevel=0)
        slab = fit(slab, hole)
        bpy.data.objects.remove(hole, do_unlink=True)
        bpy.context.scene.collection.objects.unlink(slab)
        return self.b.add(slab)

    def up(self, y):
        return self.r + (y - self.r0) * (self.k if y > self.r0 else 1.0)

    # --- From the rails up ---

    def wheels(self):
        p, d = self.p, self.shape.get("disc")
        outer = self.a0 if self.box.get("outline") else self.z0
        mounted = d and {**d, "paint": p.geared(d["color"], 0.35)}
        cover = None
        if self.inside and self.box.get("cover"):
            # On the axle's end, where the frames are inside the wheels.
            cover = (self.box["cover"], self.box.get("coverZ") or self.gauge + 0.16)
        discs = [(0.45, self.r * 0.72)] if not self.inside else [] if mounted else [(0.2, self.r * 0.66)]
        for x in self.axles:
            self.b.add(wheelset(p, x, self.gauge, 0 if self.inside else outer, discs, mounted, d and self.own(d.get("hub"), p.wheel), cover))
            if d:
                # The ring of bolts that holds a disc to its wheel.
                face, out = self.gauge + 0.1, (d["inner"] + min(d["outer"], self.r - 0.085)) / 2
                spots = [(x + out * math.cos(t), self.r + out * math.sin(t)) for t in (k / 8 * math.tau for k in range(8))]
                self.b.add(joined("disc bolts", [pin("disc bolt", (bx, face - 0.001, bz), (bx, face + 0.008, bz), 0.016, p.frame) for bx, bz in spots]))

    def axleboxes(self):
        """On each axle's end, or where the frames are inside the wheels, round the axle between them."""
        p, a = self.p, self.box
        z0, z1 = self.a0, self.a1
        metal = self.own(a.get("color"), self.paint if self.shape.get("color") else p.axlebox)
        outline = [(dx, self.up(y)) for dx, y in a["outline"]] if a.get("outline") else None
        if outline is None:
            # An arm from the frame's end to the axle.
            end = max(x for x, _ in self.outline)
            reach = max(0.2, self.wb - end + 0.12)
            r = self.r
            outline = [(0.16, r + 0.07), (0.08, r + 0.15), (-0.1, r + 0.15), (-reach, r + 0.1), (-reach, r - 0.07), (-0.1, r - 0.14), (0.08, r - 0.14), (0.16, r - 0.07)]
        self.boxes = []
        for x in self.axles:
            sx = -1 if x < 0 else 1
            obj = plate("axlebox", [(x + sx * dx, z) for dx, z in outline], z0, z1, metal, radius=0.04, bevel=0 if self.inside else 0.012)
            if a.get("cover") and not self.inside:
                out, c = a.get("coverZ") or z1 + 0.05, a["cover"]
                deep = out - z1 + 0.012
                line = softened([(0, c), (deep, c), (deep, c * 0.55), (deep + 0.01, c * 0.55)], 0.006)
                lid = turned("axlebox cover", (x, z1 - 0.012, self.r), (x, out, self.r), line, [metal, p.metal], lambda d, _: 1 if d > deep + 0.0005 else 0)
                obj = weld("axlebox", [obj, lid])
            if not self.inside:
                # Round the end of the axle, where it goes into it.
                axle = min(0.08, self.r * 0.2) * 0.9
                obj = weld("axlebox", [obj, turned("axlebox", (x, z0 - 0.02, self.r), (x, z0 + 0.02, self.r), [(0, axle + 0.012), (0.04, axle + 0.012)], metal)])
            self.boxes.append(self.b.put(obj))

    def frame(self):
        """Two sides and what joins them across the middle, welded, with the motors or the brakes bolted to that."""
        p, r, wb = self.p, self.r, self.wb
        # Its edges are square if it'll be cut to a floor that's lower than its top.
        side = plate("frame", self.outline, self.z0, self.z1, self.paint, radius=0.05, bevel=0 if self.inside or H["bottom"] < 0.5 else 0.012)
        # It's open round each axlebox.
        side = fit(side, *self.boxes) or side
        middles = [0.0] if len(self.axles) == 2 else [(a + b) / 2 for a, b in zip(self.axles, self.axles[1:])]
        room = min(abs(x - m) for x in self.axles for m in middles) - r
        wide = max(0.12, min(0.3, room - 0.04))
        lots, tops, self.high = [side, mirrored(side)], [], 0.0
        # As far along as the bolster goes over the middle.
        bag = max((s["r"] + 0.07 for s in self.bags), default=0.35)
        for m in middles:
            foot, top = span(self.outline, m)
            # Clear of the frame's rounded edges, which it would come out ragged against.
            lo, hi = max(foot + 0.026, r - 0.05), min(top - 0.026, r + 0.14)
            if hi - lo < 0.08:
                lo, hi = foot + 0.012, top - 0.012
            out = self.z0 + 0.02 if not self.inside else max([self.z1 - 0.01] + [min(0.95, s.get("z", 1.0) + 0.45 * s["r"]) for s in self.bags])
            lots.append(box("frame", m - wide, m + wide, -out, out, lo, hi, self.paint, bevel=0))
            tops.append(hi)
            # What's hung under it, and the motors, which fill what the frames leave open.
            across = self.z0 - 0.05 if self.inside else 0.62
            lots.append(box("frame", m - wide - 0.02, m + wide + 0.02, 0.1 - across, across - 0.1, max(0.16, r - 0.12), lo + 0.03, p.frame, bevel=0))
            for sx in (-1, 1):
                reach = min(abs(x - m) for x in self.axles if (x - m) * sx > 0) - 0.42
                if reach > wide + 0.1:
                    head = max(hi + 0.003, min(r + 0.22, self.floor - 0.14))
                    lots.append(box("frame", m + sx * (wide - 0.02), m + sx * reach, -across, across, max(0.165, r - 0.115), head, p.frame, bevel=0))
                    self.high = max(self.high, head)
                    # Up to just under the floor, clear of the air springs.
                    if len(middles) == 1 and reach > max(wide, bag) + 0.08 and self.floor - 0.05 > head + 0.02:
                        lots.append(box("frame", m + sx * max(wide, bag), m + sx * (reach - 0.002), 0.003 - across, across - 0.003, head - 0.03, self.floor - 0.05, p.frame, bevel=0))
        if len(middles) > 1:
            lots.append(box("frame", middles[0], middles[-1], -0.4, 0.4, r + 0.12, max(max(tops), r + 0.2) + 0.02, p.frame, bevel=0))
            tops.append(max(max(tops), r + 0.2) + 0.02)
        self.base, self.wide = max(tops), wide
        self.body = weld("frame", lots)
        # The axles go through it where it's inside the wheels.
        through = [s.obj for s in self.b.meets(Shape(self.body)) if s.obj.name.startswith("wheelset") or s.obj is self.over]
        self.body = self.b.add(fit(self.body, *through) if through else self.body)
        self.firm = [self.body, *self.boxes]

    def springs(self):
        p = self.p
        for s in self.shape.get("springs") or []:
            lo, hi, y = self.up(s["lo"]), min(self.deck - 0.02, self.up(s["hi"])), s.get("z") or 1.0
            if s["kind"] == "air" or hi - lo < 0.03:
                continue
            for x in sorted({s["x"] * self.kx, -s["x"] * self.kx}):
                if s["kind"] == "chevron":
                    # Leaning in to its axle at the foot.
                    axle = min(self.axles, key=lambda a: abs(a - x))
                    lean = math.copysign(0.3, x - axle)
                    # With its plates, or with them flush, or all rubber: whichever comes out clean where it's cut.
                    ends = y - 0.0585, y + 0.0572
                    self.b.try_([lambda: chevron(x, *ends, lo, hi, lean, p.rubber, p.metal), lambda: chevron(x, *ends, lo, hi, lean, p.rubber, p.metal, 0.0), lambda: chevron(x, *ends, lo, hi, lean, p.rubber, p.rubber, 0.0)]) or self.b.put(chevron(x, *ends, lo, hi, lean, p.rubber, p.rubber, 0.0))
                else:
                    self.spring(s, x, y, lo, hi)

    def spring(self, s, x, y, lo, hi):
        """A spring that's wanted from lo to hi, on a seat on what's under it and to one under what's over it."""
        p, axle, want = self.p, min(self.axles, key=lambda a: abs(a - x)), x
        # Clear of what's beside it: a little further from the axle, or a little thinner, or shorter. If it can't be, there's a pocket for it.
        thinner = ((0, 1), (0.01, 1), (0.02, 1), (0.03, 1), (0.02, 0.94), (0.03, 0.94), (0.04, 0.94), (0.03, 0.88), (0.05, 0.88), (0.0, 0.82), (0.05, 0.82))
        for away, thin, rim, pocket in (*((q, t, 0.6, 0) for q, t in thinner), *((q, t, 0.98, 0) for q, t in thinner), (0.0, 0.7, 0.98, 0), (0.05, 0.7, 0.98, 0), (0.02, 0.9, 0.6, 1)):
            x, R = want + (math.copysign(away, want - axle) if abs(want - axle) > 0.02 else 0.0), s["r"] * thin
            ring = lambda far: [(R * far * math.cos(t), R * far * math.sin(t)) for t in (k / 12 * math.tau for k in range(12))]
            under, over = self.b.gap(x, y, lo, hi, (0.05, self.deck), self.firm, [*ring(0.6), *(ring(rim) if rim > 0.6 else [])])
            a = lo if under is None or lo - under > 0.08 else under
            b = self.deck if over is None and self.deck - hi < 0.2 else hi if over is None or over - hi > 0.08 else over
            if pocket and b - a < 0.08:
                a, b = lo, hi
            if b - a < (0.05 if rim < 0.9 else 0.07):
                continue
            trial = turned("trial", (x, y, a + 0.01), (x, y, b - 0.01), [(0, R), (b - a - 0.02, R)], self.paint)
            hit = self.b.meets(Shape(trial))
            if hit and pocket:
                self.pocket(hit, trial)
            bpy.data.objects.remove(trial, do_unlink=True)
            if not hit:
                break
        if b - a < 0.05:
            return
        # What's over it or under it may be hollow: a block fills that, between its faces.
        for at, faces, up in ((b, (self.z0, self.z1), True), (a, (self.a0, self.a1), False)):
            ends = [e for dx, dy in ((0, 0), *ring(0.5)) for lo_, hi_ in self.b.column(x + dx, y + dy, self.firm) for e in ([lo_] if up else [hi_]) if -0.001 < (e - at if up else at - e) < 0.07]
            y0, y1 = max(faces[0] + 0.015, y - R * 0.8), min(faces[1] - 0.015, y + R * 0.8)
            if ends and max(abs(e - at) for e in ends) > 0.005 and y1 - y0 > 0.03:
                z0, z1 = sorted((at + (-0.004 if up else 0.004), (max(ends) + 0.002) if up else (min(ends) - 0.002)))
                self.b.put(box("spring seat", x - R * 0.55, x + R * 0.55, y0, y1, z0, z1, self.paint, bevel=0))
        seat = min(0.012, (b - a) / 8)
        for z0, z1 in ((a - 0.03 if under is None else min(a, under) - 0.001, a + seat), (b - seat, b + 0.03 if over is None else max(b, over) + 0.001)):
            z1 = min(z1, self.deck)
            # Round, or square or smaller where a round one doesn't come out clean.
            round_ = lambda z0=z0, z1=z1: turned("spring seat", (x, y, z0), (x, y, z1), softened([(0, R + 0.006), (z1 - z0, R + 0.006)], 0.003), self.paint)
            plain = lambda k: lambda z0=z0, z1=z1: turned("spring seat", (x, y, z0), (x, y, z1), [(0, R * k), (z1 - z0, R * k)], self.paint)
            square = lambda k: lambda z0=z0, z1=z1: box("spring seat", x - R * k, x + R * k, y - R * k, y + R * k, z0, z1, self.paint, bevel=0)
            self.b.try_([round_, square(0.95), plain(1.0), plain(0.85), square(0.8), plain(0.7)]) or self.b.put(square(0.95)())
        a, b = a + seat, b - seat
        if s["kind"] == "coil":
            self.b.add(coil("spring", x, y, a, b, R, min(0.019, R * 0.16, (b - a) / 8), self.own(s.get("color"), p.spring)))
        else:
            # Rubber, a little fatter in its middle.
            self.b.put(turned("rubber spring", (x, y, a), (x, y, b), [((b - a) * k / 12, R * (0.9 + 0.08 * math.sin(math.pi * k / 12))) for k in range(13)], p.rubber))

    def pocket(self, hit, spring):
        """Makes room for a spring in the frame and the axlebox beside it."""
        far = mirrored(spring)
        for old in [h.obj for h in hit if h.obj in self.firm]:
            whole = old is self.body
            new = self.b.recut(old, spring, far) if whole else self.b.recut(old, spring)
            k = next(i for i, o in enumerate(self.firm) if o is old or o not in self.b)
            self.firm[k] = new
            if whole:
                self.body = new
        self.boxes = [o for o in self.firm if o is not self.body]
        bpy.data.objects.remove(far, do_unlink=True)

    def cushions(self):
        """The air springs, between the frame and the bolster that's under the body."""
        p, self.seat = self.p, self.deck - 0.06
        for s in self.bags:
            lo, R = self.up(s["lo"]), s["r"]
            hi = min(self.floor - 0.02, self.up(s["hi"]) + 0.12)
            if hi - lo < 0.05:
                lo = hi - 0.05
            # Inside the body's sides.
            y = min(s.get("z") or 1.0, HALF - 0.06 - R)
            over = not (y - R > self.z1 or y + R < self.z0)
            for x in sorted({s["x"] * self.kx, -s["x"] * self.kx}):
                tops = [t for t in (span(self.outline, x + R * k / 8)[1] for k in range(-7, 8)) if t is not None]
                at, foot = y, lo
                if over and tops and max(tops) > lo - 0.02:
                    if max(tops) > lo + 0.35 * (hi - lo):
                        # It's behind the frame, not on it.
                        at = self.z0 - R - 0.015
                    else:
                        foot = max(tops) + 0.02
                under, _ = self.b.gap(x, at, foot - 0.02, hi, (0.05, self.deck), [self.body], ((0.1, 0), (-0.1, 0), (0, 0.08), (0, -0.08)))
                base = under if under is not None and under < hi - 0.06 else self.base
                foot = min(max(foot, base + 0.018), hi - 0.045)
                self.b.put(cushion(x, at, min(base, foot - 0.018), foot, hi, R, self.own(s.get("color"), self.dusty(0.8, p.rubber)), self.paint))
            # A hair over it, as what's cut to it is.
            self.seat = hi + 0.0008

    def bolster(self):
        """What the body stands on the bogie by: a beam across it over the air springs, and the pivot in the middle that it turns about."""
        p, wide = self.p, min(HALF - 0.22, well(self.floor) - 0.03 if self.over else 9)
        # Not level with the outside of a coil, or what's beside that would be cut to a sliver.
        if any(abs((s.get("z") or 1.0) + s["r"] - wide) < 0.01 for s in self.shape.get("springs") or [] if s["kind"] == "coil"):
            wide -= 0.03
        parts = []
        if self.seat - self.base > 0.02:
            post = max(0.12, self.wide - 0.03)
            parts.append(box("bolster", -post, post, -0.2, 0.2, self.base, self.seat + 0.001, p.under, bevel=0))
        # What's between the air springs, as wide as the beam over them.
        inner = min([min(s.get("z") or 1.0, HALF - 0.06 - s["r"]) - s["r"] for s in self.bags], default=0.6)
        y, x = min(inner - 0.04, self.z0 - 0.05 if self.inside else 0.6), max([s["r"] + 0.06 for s in self.bags], default=0.34)
        foot = max(self.base, self.high) + 0.02
        if parts and y > 0.3 and self.seat - foot > 0.05:
            parts.append(box("bolster", -x, x, -y, y, foot, self.seat + 0.002, p.under, bevel=0))
        if self.deck - self.seat > 0.006:
            parts.append(box("bolster", -x, x, -wide, wide, self.seat, self.deck - 0.0004, p.under, bevel=0))
        if parts:
            # All of it, or as much of it as comes out clean.
            made = lambda some: weld("bolster", [link(q.copy()) for q in some]) if some else None
            self.b.try_([lambda k=k: made(parts[: len(parts) - k]) for k in range(len(parts))]) or self.b.put(made(parts))
            for q in parts:
                bpy.data.objects.remove(q, do_unlink=True)

    # --- What's hung on it ---

    def dampers(self):
        p, self.rods = self.p, []
        for d in self.shape.get("dampers") or []:
            for m in (1, -1) if d.get("both") else (1,):
                (x0, y0), (x1, y1) = d["from"], d["to"]
                # Under the body, or the well in it if it's that far in.
                top = FLOOR - JOINT if self.over and d["z"] + d["r"] > well(self.floor) - 0.02 else self.deck
                ends = [Vector((m * x * self.kx, d["z"], min(top - d["r"], self.up(y)))) for x, y in ((x0, y0), (x1, y1))]
                if (ends[1] - ends[0]).length < 4 * d["r"]:
                    continue
                for out in range(14):
                    # Out past what it would go through.
                    a, b = (q + Vector((0, 0.01 * out, 0)) for q in ends)
                    obj = damper(a, b, d["r"], self.own(d.get("color"), self.dusty(1.18, p.damper)), self.dusty(0.75, p.metal))
                    if out == 13 or not self.b.meets(Shape(obj)):
                        break
                    bpy.data.objects.remove(obj, do_unlink=True)
                obj = self.b.put(obj)
                if obj:
                    self.rods.append((obj, a, b, d["r"]))

    def anchors(self):
        """What each damper's ends are bolted to: whatever is inside of them, or the body over them."""
        for obj, a, b, r in self.rods:
            way = (b - a).normalized()
            for at, inward in ((a, way), (b, -way)):
                eye = at + inward * r
                others = [s for s in self.b.shapes if s.obj is not obj]
                if any(s.tree.find_nearest(eye, r * 0.72 + 0.006)[0] is not None for s in others):
                    continue
                firm = [s for s in others if s.obj in self.firm or s.obj.name.startswith("bogie box")]
                hits = [h for h in (s.tree.ray_cast(eye, Vector((0, -1, 0)), 0.35) for s in firm) if h[0] is not None]
                if hits:
                    to = min(hits, key=lambda h: h[3])[0]
                    self.b.put(pin("damper bracket", eye, to - Vector((0, 0.01, 0)), 0.5 * r, self.paint))
                elif self.deck - at.z < 0.3:
                    self.b.put(bar("damper bracket", eye, (eye.x, eye.y, self.deck), 0.09, 0.02, self.p.under, bevel=0, up=(1, 0, 0)))

    def face(self, x0, x1, z0, z1, y0, y1):
        """How far out the face of the frame or an axlebox is that's behind a place, or nothing if none is."""
        spots = [Vector((x0 + (x1 - x0) * (i + 0.5) / 6, y1, z0 + (z1 - z0) * (j + 0.5) / 6)) for i in range(6) for j in range(6)]
        faces = [h[0].y for q in spots for h in (s.tree.ray_cast(q, Vector((0, -1, 0)), y1 - y0) for s in self.b.shapes if s.obj in self.firm) if h[0] is not None and h[1].y > 0]
        return max(faces, default=None)

    def fixed(self):
        """The boxes, brackets and painted spots on it."""
        for k, b in enumerate(self.shape.get("boxes") or []):
            for m in (1, -1) if b.get("both") else (1,):
                # Each a hair smaller, and not by as much as the next: two faces in the same place can't be cut from each other.
                hair = 0.0011 + 0.0004 * (k % 4)
                lo, hi = self.up(b["y0"]) + hair, min(self.deck, self.up(b["y1"]) - hair * 1.2)
                x0, x1 = sorted((m * b["x0"] * self.kx, m * b["x1"] * self.kx))
                y0, y1 = b["z0"] + hair * 0.9, b["z1"] - hair * 1.1
                if hi - lo < 0.012:
                    continue
                # In front of something, it's on its face.
                face = self.face(x0, x1, lo, hi, y0, y1)
                if face and face < y1 - 0.02:
                    y0 = face
                colour = self.own(b.get("color"), self.paint)
                for out in (0.0, 0.0009, -0.0009, 0.0017):
                    made = self.b.put(box("bogie box", x0 + hair, x1 - hair * 0.8, y0 - out, y1 + out, lo, hi, colour, bevel=0.012))
                    # Not with a face where another part has one.
                    if not made or not self.b.flush(self.b.shapes[-1]) or out == 0.0017:
                        break
                    self.b.shapes.pop()
                    bpy.data.objects.remove(made, do_unlink=True)
        for d in self.shape.get("spots") or []:
            for m in (1, -1):
                x, z = m * d["x"] * self.kx, self.up(d["y"])
                self.b.put(pin("spot", (x, d["z"] - 0.02, z), (x, d["z"], z), d["r"], self.p.geared(d["color"], 0.1)))

    def shoes(self):
        """A third-rail collector: an insulating beam slung between the axleboxes
        outside the wheels, its shoe in the middle out over the conductor rail;
        or, where it's measured (model/bogies.ts), between brackets on the frame."""
        p, r, wb, beam = self.p, self.r, self.wb, self.shape.get("beam")
        if beam:
            bar_ = p.geared(beam["color"], 0.2) if beam.get("color") else p.beam
            y, at, lo, hi, to = beam["z"], beam["shoe"], beam["lo"], beam["hi"], beam["to"]
            parts = [box("shoe gear", -to - 0.1, to + 0.1, y - 0.03, y + 0.03, lo, hi, bar_, bevel=0.01)]
            for x in (-to, to):
                face = self.face(x - 0.08, x + 0.08, lo, hi + 0.11, 0.9, y - 0.03) or min(self.z1 - 0.01, y - 0.06)
                parts.append(box("shoe gear", x - 0.08, x + 0.08, face + 0.0005, y - 0.025, lo + 0.004, hi + 0.11, p.frame, bevel=0))
            foot = lo - 0.12
        else:
            y, at, lo, hi = 1.22, 0.0, r - 0.16, r - 0.07
            parts = [box("shoe gear", -wb - 0.09, wb + 0.09, y - 0.03, y + 0.03, lo, hi, p.beam, bevel=0.01)]
            for x in (-wb, wb):
                face = self.face(x - 0.06, x + 0.06, r - 0.12, r - 0.02, 0.9, y - 0.03) or 1.02
                parts.append(box("shoe gear", x - 0.06, x + 0.06, face + 0.0005, y - 0.025, r - 0.12, r - 0.02, p.frame, bevel=0))
            foot = r - 0.22
        parts.append(box("shoe gear", at - 0.14, at + 0.14, y + 0.025, y + 0.1, foot, hi - 0.01, p.damper if beam else p.frame, bevel=0.012))
        parts.append(box("shoe gear", at - 0.13, at + 0.13, y + 0.04, y + 0.2, foot - 0.045, foot + 0.005, p.metal, bevel=0.008))
        self.b.put(weld("shoe gear", parts))

    def collector(self):
        """What an Underground car picks up current with: a beam along the bogie
        between its axleboxes, and the shoe on its arm over the outside rail."""
        p, r, wb = self.p, self.r, self.wb
        parts = [box("shoe gear", -wb - 0.32, wb + 0.32, 1.12, 1.2, r - 0.18, r - 0.09, p.beam, bevel=0.01)]
        for x in (-wb, wb):
            face = self.face(x - 0.07, x + 0.07, r - 0.176, r + 0.02, 0.9, 1.12) or 1.04
            parts.append(box("shoe gear", x - 0.07, x + 0.07, face + 0.0005, 1.125, r - 0.176, r + 0.02, p.frame, bevel=0))
        parts.append(box("shoe gear", -0.06, 0.06, 1.1, 1.24, r - 0.245, r - 0.17, p.frame, bevel=0))
        parts.append(box("shoe gear", -0.24, 0.24, 1.15, 1.27, r - 0.28, r - 0.24, p.metal, bevel=0.01))
        self.b.put(weld("shoe gear", parts))

    def guards(self, way):
        """The bars hung ahead of the leading wheels to push things off the rail: the bogie's end that leads is `way` along."""
        p, r = self.p, self.r
        # Where the frame's end really is.
        x, end = min(self.axles) - r - 0.32, min([s.lo[0] for s in self.b.shapes if s.obj.name.startswith("frame")] or [min(q for q, _ in self.outline)])
        lo, hi = span(self.outline, end + 0.1)
        z = (lo + hi) / 2
        # Where the wheel's front is, at the frame's height.
        wheel = min(self.axles) - math.sqrt(max(0.0, (r + 0.03) ** 2 - (z - 0.05 - r) ** 2)) - 0.02
        at = min(end - 0.02, wheel) - 0.1
        across = lambda a, b: (way * a, way * b)
        turn = lambda pts: [(way * q, w) for q, w in pts]
        if end - x < 0.75 and x < at:
            # Bolted to the frame's side, ahead of the wheel, and hung from there over the rail: one piece, its bits' sizes a hair different so that none of their faces are in the same place.
            near, far = (self.z1 + 0.0006, self.z1 + 0.0293) if self.inside else (self.z0 - 0.0293, self.z0 - 0.0006)
            arm = box("lifeguard", *across(at, end + 0.22), near, far, z - 0.05, z + 0.05, p.frame, bevel=0)
            cross = box("lifeguard", *across(at + 0.001, at + 0.079), *((far - 0.01, 0.76) if self.inside else (0.7, near + 0.01)), z - 0.048, z + 0.048, p.frame, bevel=0)
            post = plate("lifeguard", turn([(x - 0.05, 0.1), (x + 0.03, 0.1), (at + 0.077, z - 0.02), (at + 0.003, z - 0.02)]), 0.702, 0.758, p.frame, radius=0.0, bevel=0)
            self.b.put(weld("lifeguard", [arm, cross, post]))
        else:
            top = FLOOR - JOINT
            self.b.put(plate("lifeguard", turn([(x - 0.05, 0.1), (x + 0.03, 0.1), (x + 0.14, r + 0.1), (x + 0.2, top), (x + 0.04, top), (x + 0.02, r + 0.12)]), 0.7, 0.76, p.under, radius=0.02, bevel=0))

    def hold(self):
        """Gives a bracket to what nothing holds: neither the frame nor the body over it."""
        self.b.hold([self.body, *([self.over] if self.over else (s.obj for s in self.b.shapes if s.hi[2] > self.deck - 0.003))], self.paint, half=True)

    def only(self, kind, make):
        """Makes what only some of a train's bogies have, and what holds it."""
        before = len(self.b.shapes)
        make()
        self.hold()
        self.some[kind] = [s.obj for s in self.b.shapes[before:]]

    def finish(self):
        """Makes the far side."""
        for s in [s for s in self.b.shapes if s.lo[1] > -0.005]:
            twin = self.b.add(mirrored(s.obj))
            for objects in self.some.values():
                if s.obj in objects:
                    objects.append(twin)
        self.bolster()
        if self.over:
            bpy.data.objects.remove(self.over, do_unlink=True)


def measured(p, shape, shoes=False, collects=False, leads=0):
    """A bogie as it was measured (model/bogies.ts), drawn out to this class's wheelbase and wheels and kept under its floor."""
    m = Making(p, shape)
    m.wheels()
    m.axleboxes()
    m.frame()
    m.springs()
    m.cushions()
    m.dampers()
    m.fixed()
    if shoes and not shape.get("ownShoes"):
        m.shoes()
    m.anchors()
    m.hold()
    if collects:
        m.only("collector", m.collector)
    if leads:
        m.only("lifeguard", lambda: m.guards(leads))
    m.finish()
    return m.some


# --- Those that aren't measured (model/gear.ts BOGIES) ------------------------------------------


def outside_frame(r, wb):
    """The bogie most multiple units and coaches run on: side frames outside
    the wheels, arching up over the axleboxes and dropping between them, a
    pair of coil springs at each axlebox, an air spring in the middle and a
    yaw damper back to the body."""
    up = lambda z: r + z
    return {
        "wheel": 2 * r, "wheelbase": 2 * wb, "plain": True, "frameZ": (0.93, 1.06),
        "frame": [(0, up(0.29)), (wb - 0.62, up(0.29)), (wb - 0.28, up(0.47)), (wb + 0.3, up(0.47)), (wb + 0.46, up(0.38)), (wb + 0.46, up(0.19)), (wb + 0.14, up(0.25)), (wb - 0.3, up(0.2)), (wb - 0.58, up(-0.04)), (0, up(-0.04))],
        # A housing with wings the springs stand on, its round cover outermost.
        "axlebox": {"outline": [(-0.37, up(-0.13)), (-0.37, up(-0.05)), (-0.13, up(-0.04)), (-0.11, up(0.14)), (0.11, up(0.14)), (0.13, up(-0.04)), (0.37, up(-0.05)), (0.37, up(-0.13))], "z": (0.93, 1.07), "cover": 0.105, "coverZ": 1.12},
        "springs": [{"kind": "coil", "x": wb + dx, "lo": up(-0.05), "hi": up(0.25), "r": 0.105, "z": 1.0} for dx in (-0.25, 0.25)] + [{"kind": "air", "x": 0, "lo": up(0.31), "hi": up(0.5), "r": 0.27, "z": 0.9}],
        "dampers": [{"from": (wb + 0.37, up(-0.06)), "to": (wb + 0.37, up(0.3)), "r": 0.032, "z": 1.12, "both": True}, {"from": (-0.42, up(0.33)), "to": (0.86, up(0.39)), "r": 0.045, "z": 1.22}],
        "boxes": [{"x0": 0.76, "x1": 0.96, "y0": up(0.33), "y1": 9, "z0": 1.1, "z1": 1.17}, {"x0": wb - 0.62, "x1": wb - 0.48, "y0": up(-0.12), "y1": up(0.1), "z0": 0.63, "z1": 0.9, "both": True}],
    }


def inside_frame(r, wb):
    """Inside-frame bogie (model/gear.ts): the side frames and axleboxes run
    between the wheels, so the side shows the wheels' outer faces with
    their wheel-mounted brake discs and axle-end covers, and behind them
    the frame, its rubber primary springs and the air springs."""
    up = lambda z: r + z
    return {
        "wheel": 2 * r, "wheelbase": 2 * wb, "plain": True, "frameZ": (0.42, 0.58),
        "frame": [(0, up(0.3)), (0.35, up(0.3)), (wb - 0.3, up(0.38)), (wb + 0.26, up(0.34)), (wb + 0.26, up(0.2)), (wb - 0.2, up(0.18)), (wb - 0.42, up(-0.04)), (0.4, up(-0.1)), (0, up(-0.1))],
        "axlebox": {"outline": [(-0.15, up(-0.12)), (-0.15, up(0.12)), (0.15, up(0.12)), (0.15, up(-0.12))], "z": (0.44, 0.6), "cover": 0.085, "coverZ": SCENE["gear"]["axlebox"]},
        "springs": [{"kind": "rubber", "x": wb, "lo": up(0.12), "hi": up(0.22), "r": 0.07, "z": 0.51}, {"kind": "air", "x": 0, "lo": up(0.28), "hi": up(0.5), "r": 0.27, "z": 0.66}],
        "dampers": [{"from": (-0.5, up(0.33)), "to": (0.8, up(0.39)), "r": 0.045, "z": 0.99}],
        "boxes": [{"x0": 0.7, "x1": 0.88, "y0": up(0.33), "y1": 9, "z0": 0.93, "z1": 0.98}, {"x0": -0.12, "x1": 0.12, "y0": up(0.02), "y1": up(0.16), "z0": 0.58, "z1": 0.95}],
        "disc": {"inner": r * 0.4, "outer": r * 0.74, "color": "#6A6763"},
    }


def underground(r, wb):
    """A London Underground bogie (model/gear.ts): outside frames of steel
    plate over the wheels, an opening at each axlebox with rubber springs
    leaning in to it."""
    # The frame's foot and top follow the wheel, the top no higher than the floor; its ends run half a metre past the axles.
    lo, top, end = r - 0.11, min(r + 0.27, H["bottom"] - 0.03 if H["bottom"] > r + 0.3 else r + 0.27), wb + 0.49
    return {
        "wheel": 2 * r, "wheelbase": 2 * wb, "plain": True, "frameZ": (0.93, 1.07),
        "frame": [(0, top), (end, top), (end, lo + 0.02), (wb + 0.33, lo + 0.02), (wb + 0.27, r + 0.15), (wb - 0.27, r + 0.15), (wb - 0.33, lo), (0, lo)],
        "axlebox": {"outline": [(-0.13, r - 0.11), (-0.13, r + 0.13), (0.13, r + 0.13), (0.13, r - 0.11)], "z": (0.9, 1.06), "cover": 0.1, "coverZ": 1.1},
        "springs": [{"kind": "chevron", "x": wb + dx, "lo": r - 0.1, "hi": r + 0.15, "r": 0.06, "z": 0.99} for dx in (-0.2, 0.2)] + [{"kind": "air", "x": 0, "lo": top + 0.02, "hi": top + 0.1, "r": 0.25, "z": 0.95}],
        "dampers": [{"from": (0.34, r + 0.02), "to": (0.34, top + 0.06), "r": 0.035, "z": 1.1}],
    }


def three_axle(r, wb):
    """A locomotive's bogie with three axles: a long straight outside frame
    dipping to each axlebox, a pair of coil springs at every one, and the brake
    rigging hung below."""
    up = lambda z: r + z
    return {
        "wheel": 2 * r, "wheelbase": 2 * wb, "plain": True, "frameZ": (0.93, 1.07), "axles": (-wb, 0, wb),
        "frame": [(0, up(0.4)), (wb + 0.65, up(0.4)), (wb + 0.75, up(0.2)), (wb + 0.42, up(0.14)), (wb - 0.42, up(0.14)), (wb - 0.62, up(-0.05)), (0.62, up(-0.05)), (0.42, up(0.14)), (0, up(0.14))],
        "axlebox": {"outline": [(-0.36, up(-0.14)), (-0.36, up(-0.04)), (-0.16, up(0.12)), (0.16, up(0.12)), (0.36, up(-0.04)), (0.36, up(-0.14))], "z": (0.93, 1.08), "cover": 0.125, "coverZ": 1.13},
        "springs": [{"kind": "coil", "x": x, "lo": up(-0.05), "hi": up(0.27), "r": 0.12, "z": 1.0} for x in (0.25, wb - 0.25, wb + 0.25)] + [{"kind": "rubber", "x": wb / 2 + dx, "lo": up(0.4), "hi": up(0.6), "r": 0.1, "z": 0.98} for dx in (-0.28, 0, 0.28)],
        "boxes": [{"x0": wb / 2 + 0.32, "x1": wb / 2 + 0.6, "y0": up(-0.28), "y1": up(0.06), "z0": 0.95, "z1": 1.12, "both": True}],
    }


BOGIES = {"generic": outside_frame, "inside-frame": inside_frame, "underground": underground, "three-axle": three_axle}


def shape_of(kind):
    """What a set of bogies is like: as it's been measured, or as most of its kind are. Nothing of wheels without one."""
    return kind.get("shape") or (BOGIES[kind["bogie"]](kind["wheel"] / 2, kind["wheelbase"] / 2) if kind["wheelbase"] > 0.1 else None)


def four_wheeler(p):
    """One axle of a vehicle that has no bogies: nothing shows of it under the skirts but the wheels' feet."""
    b, r = Built(), SCENE["wheel"] / 2
    top = floor_over(2 * r)
    # Inside the well there is for it in a body whose sides come down outside it.
    out = min(0.96, well(top) - 0.012) if top > FLOOR else 0.96
    b.add(wheelset(p, 0, GAUGE, out - 0.08))
    b.put(plate("axlebox", [(-0.1, r - 0.1), (0.1, r - 0.1), (0.1, top - JOINT), (-0.1, top - JOINT)], out - 0.08, out, p.frame, radius=0.03, bevel=0.006))
    for s in [s for s in b.shapes if s.lo[1] > 0]:
        mirrored(s.obj)
    return {}


def buried(kind, c):
    """Whether a bogie's all inside a body that comes down over it, to near the rail, with nothing cut out of that for it."""
    if floor_over(kind["wheel"]) > FLOOR or H["bottom"] > 0.7 * kind["wheel"]:
        return False
    reach = kind["wheelbase"] / 2 + kind["wheel"] / 2
    for i, car in enumerate(SCENE["cars"]):
        if car["x0"] - 0.1 <= c <= car["x0"] + car["length"] + 0.1:
            xs = [[q[0] for q in cut["outline"]] for cut in FEATURES.get("cutaways") or [] if cut["car"] == i]
            return bool(car.get("bare")) and not any(min(x) < c + reach and max(x) > c - reach for x in xs)
    return False


def only_wheels(p, shape):
    """What shows of a bogie that's all inside the body: the feet of its wheels."""
    m = Making(p, shape)
    for x in m.axles:
        # Plain ones: they're cut off at the body's foot, where what shows of them is only their edge.
        parts = [pin("wheelset", (x, side * (m.gauge - 0.07), m.r), (x, side * (m.gauge + 0.06), m.r), m.r, p.wheel) for side in (-1, 1)]
        m.b.add(weld("wheelset", [*parts, pin("wheelset", (x, -m.gauge, m.r), (x, m.gauge, m.r), 0.07, p.frame)]))
    if m.over:
        bpy.data.objects.remove(m.over, do_unlink=True)
    return {}


def repeat(builder, centres, turned_=(), some=None):
    """Runs `builder` once at the origin, then gives every centre its own copy of what it made, the `turned_` ones the other way round along the train. What the builder says is only for some goes where `some` says that those are."""
    before = set(bpy.data.objects)
    only = {o: kind for kind, objects in (builder() or {}).items() for o in objects}
    made = [o for o in bpy.data.objects if o not in before]
    for obj in made:
        at = (some or {}).get(only.get(obj), centres)
        for i, cx in enumerate(at):
            copy = obj if i == len(at) - 1 else link(obj.copy())
            if any(abs(cx - t) < 0.01 for t in turned_):
                copy.matrix_world = Matrix.Translation((cx, 0, 0)) @ Matrix.Scale(-1, 4, (1, 0, 0)) @ obj.matrix_basis
            else:
                copy.location.x += cx
        if not at:
            bpy.data.objects.remove(obj, do_unlink=True)


def check(built):
    """Says of each bogie whether it was made, with its wheels and its frame: a train without one ought not to be drawn at all."""
    for kind in SCENE["bogieSets"]:
        reach = kind["wheelbase"] / 2 + 0.3
        for c in kind["centres"]:
            top = max(FLOOR, floor_over(kind["wheel"])) + 0.1
            here = [s.obj.name.split(".")[0] for s in built.shapes if s.lo[0] < c + reach and s.hi[0] > c - reach and s.hi[2] < top]
            # One that's behind the body's skirts is only its wheels, and one axle has no frame.
            framed = kind["wheelbase"] < 0.1 or buried(kind, c) or "frame" in here
            ok = "wheelset" in here and framed
            report("bogies", f"{c:.2f} m along", ok, "" if ok else "it has no wheels" if "wheelset" not in here else "it has no frame")


def build(p):
    """All of the train's bogies."""
    gear = SCENE["gear"]
    own = SCENE["wheel"], SCENE["wheelbase"]
    collecting = [x for x, on in zip(SCENE["bogies"], SCENE.get("shoegear") or []) if on]
    away = SCENE.get("turned") or ()
    first = SCENE["bogies"][0]
    for kind in SCENE["bogieSets"]:
        # The builders read the wheels they're for from the scene.
        SCENE["wheel"], SCENE["wheelbase"], SCENE["ceiling"] = kind["wheel"], kind["wheelbase"], ceiling(kind)
        here = lambda xs: [x for x in kind["centres"] if any(abs(x - y) < 0.01 for y in xs)]
        leads = not gear.get("unguarded") and bool(here([first]))
        # One that's turned round leads by its other end.
        ahead = -1 if any(abs(first - t) < 0.01 for t in away) else 1
        shape = shape_of(kind)
        hidden = [c for c in kind["centres"] if shape and buried(kind, c)]
        if hidden:
            repeat(lambda: only_wheels(p, shape), hidden)
            kind = {**kind, "centres": [c for c in kind["centres"] if c not in hidden]}
            if not kind["centres"]:
                continue
        if not shape:
            repeat(lambda: four_wheeler(p), kind["centres"])
            continue
        repeat(lambda: measured(p, shape, bool(gear.get("shoes")), bool(here(collecting)), ahead if leads else 0),
               kind["centres"], away, {"collector": here(collecting), "lifeguard": here([first])})
    SCENE["wheel"], SCENE["wheelbase"] = own
    SCENE.pop("ceiling", None)
