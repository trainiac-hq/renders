"""What hangs under the floor: a train's cases, tanks and engines, its skirts, the pipes
along it, and the underframe behind them. Each keeps out of the bogies' way, and ends at
what's there already, so what's put up first is whole and the next fills in round it."""

import math

import bpy
import numpy as np

from bogies import GAUGE, shape_of, toned
from body import box, link, lofted
from built import ragged, squared, swept
from common import H, HALF, SCENE, side_z
from forms import joined, pin, plate, turned
from solid import Shape, fit, weld

# The floor's underside, as near as a part comes to it: any less and there'd be a line of daylight over it.
DECK = H["bottom"] - 0.0006

# What hangs under each kind of train (model/gear.ts `under`), repeated along each run of equipment.
UNDER = {
    "electric": [("case", 2.1, 0.56), ("fins", 1.5, 0.5), ("tank", 1.2, 0.22), ("case", 1.3, 0.42), ("case", 2.7, 0.6), ("fins", 1.1, 0.46), ("case", 1.6, 0.36)],
    "diesel": [("case", 1.5, 0.5), ("engine", 4.6, 0), ("tank", 1.5, 0.27), ("case", 1.2, 0.44), ("case", 2.0, 0.54), ("tank", 1.1, 0.2), ("case", 1.4, 0.4)],
}


def tub(name, x0, x1, half, z0, z1, material, chamfer=0.0, lean=0.0, eased=True):
    """A box across under the floor, its sides leaning in by `lean` to its foot and its lower edges cut back by `chamfer`, where they are; its edges `eased`, or square."""
    at = lambda z: half - lean * (z1 - z) / (z1 - z0)
    foot = [(at(z0 + chamfer), z0 + chamfer), (at(z0) - chamfer, z0)] if chamfer else [(at(z0), z0)]
    return plate(name, [(half, z1), *foot, *[(-y, z) for y, z in foot[::-1]], (-half, z1)], x0, x1, material, radius=0.014 if eased or chamfer else 0.0, bevel=0.012 if eased else 0.0, axis="x")


def slab(name, x0, x1, z0, z1, at, out, side, material, rows=1, foot=0.0):
    """A thin plate on a case's face, which is `at(z)` from the centre line at each height: it starts `foot` from it and stands `out` from it; in `rows` up it, where the face is curved."""
    zs = [z0 + (z1 - z0) * k / rows for k in range(rows + 1)]
    line = [(side * (at(z) + foot), z) for z in zs] + [(side * (at(z) + out), z) for z in reversed(zs)]
    return plate(name, line, x0, x1, material, radius=0.0, bevel=0.004 if out - foot > 0.01 else 0.0, axis="x")


def barrel(name, a, b, r, dome, material, straps=(), strap=None, both=True):
    """A tank: a cylinder with domed ends (only the far one, if not `both`), and the straps round it."""
    far = math.dist(a, b)
    cap = [(dome * (1 - math.cos(t)), r * math.sin(t)) for t in (math.pi / 2 * k / 9 for k in range(1, 10))]
    line = [(0, 0), *cap] if both else [(0, r)]
    for d in straps:
        line += [(d - 0.02, r), (d - 0.02, r + 0.008), (d + 0.02, r + 0.008), (d + 0.02, r)]
    line += [(far - d, q) for d, q in reversed(cap)] + [(far, 0)]
    return turned(name, a, b, line, [material, strap or material], lambda _, q: 1 if q > r + 0.001 else 0, sides=40)


def wells():
    """Where each bogie is: from where to where along the train, and how far out it goes."""
    out = []
    for kind in SCENE["bogieSets"]:
        # As far as its frames or its wheels go.
        shape = shape_of(kind) or {}
        y = max((shape.get("frameZ") or (0.93, 1.06))[1], GAUGE + 0.14) + 0.05
        # Its dampers can stick out past its frames.
        ends = [abs(x) for x, _ in shape["frame"]] + [abs(q[k][0]) + q.get("r", 0.04) for q in shape.get("dampers") or [] for k in ("from", "to")] if shape else [0.0]
        end = max(ends) * kind["wheelbase"] / shape["wheelbase"] if shape else 0.0
        reach = max(end + 0.02, kind["wheelbase"] / 2 + kind["wheel"] / 2 + 0.04)
        out += [(c - reach, c + reach, y) for c in kind["centres"]]
    return out


class Under:
    def __init__(self, p, built):
        self.p, self.b, self.wells, self.bags, self.floors = p, built, wells(), [], []
        for kind in SCENE["bogieSets"]:
            # And where its air springs are.
            bag = max((q["r"] for q in (shape_of(kind) or {}).get("springs") or [] if q["kind"] == "air"), default=0.0)
            self.bags += [(c - bag - 0.025, c + bag + 0.025) for c in kind["centres"] if bag]

    def among(self, x0, x1):
        """How far out the bogie goes that's anywhere between two places along the train, or nothing if none is."""
        return max((y for a, b, y in self.wells if x0 < b and x1 > a), default=0.0)

    def clear(self, obj):
        """What of something isn't in the bogies' way, among their wheels."""
        s = Shape(obj)
        out = max(abs(s.lo[1]), abs(s.hi[1]))
        wells = [(a, b, min(y, out - 0.04)) for a, b, y in self.wells if s.lo[0] < b and s.hi[0] > a]
        cuts = [box("well", a, b, -y, y, -0.1, H["bottom"] + 0.2, self.p.under, bevel=0) for a, b, y in wells if s.lo[1] < y and s.hi[1] > -y]
        if cuts:
            obj = fit(obj, *cuts)
        for c in cuts:
            bpy.data.objects.remove(c, do_unlink=True)
        return obj

    def put(self, obj):
        """Puts something up, out of the bogies' way."""
        obj = self.clear(obj)
        return obj and self.b.put(obj)

    def behind(self, name, x0, x1, y0, y1, z0, z1, material):
        """Puts up what's behind the rest, a box, in lengths: from where one thing that's in its way starts or stops to the next, so that each is cut straight across."""
        trial = box(name, x0, x1, y0, y1, z0, z1, material, bevel=0)
        own = Shape(trial)
        ends = [q for h in self.b.meets(own) for lo, hi in h.parts() if (lo < own.hi).all() and (hi > own.lo).all() for q in (lo[0], hi[0]) if x0 + 0.015 < q < x1 - 0.015]
        bpy.data.objects.remove(trial, do_unlink=True)
        at = [x0]
        for q in sorted(ends):
            if q - at[-1] > 0.015:
                at.append(q)
        for a, b in zip(at, [*at[1:], x1]):
            # Not a hair's width from what it ends at, which may have been cut there too: then they'd both have a face in the same place.
            obj = box(name, a + 0.0011, b - 0.0011, y0, y1, z0, z1, material, bevel=0)
            own = Shape(obj)
            # Square to what's square: not in behind its rounded edges.
            boxes = [q for h in self.b.meets(own) if not h.obj.name.startswith(("tank", "drum", "silencer", "airspring", "wheelset", "frame")) for q in h.parts()]
            boxes = [(lo, hi) for lo, hi in boxes if (lo < own.hi).all() and (hi > own.lo).all()]
            # Round all of them that are on the same side at once, or it'd be in steps.
            groups = [[q for q in boxes if q[0][1] > 0.15], [q for q in boxes if q[1][1] < -0.15], [q for q in boxes if q[0][1] <= 0.15 and q[1][1] >= -0.15]]
            groups = [boxes] if groups[2] else groups
            cuts = [box("room", *[q for k in range(3) for q in (min(lo[k] for lo, _ in g) - 0.0003, max(hi[k] for _, hi in g) + 0.0003)], material, bevel=0) for g in groups if g]
            obj = swept(fit(obj, *cuts)) if cuts else obj
            for c in cuts:
                bpy.data.objects.remove(c, do_unlink=True)
            if not obj:
                continue
            was = link(obj.copy())
            made = self.b.put(obj)
            if made and ragged(self.b.shapes[-1]):
                # Square to what's round too, if that's cleaner.
                other = squared(was, [h.obj for h in self.b.meets(Shape(was), leave=[made])])
                if other and not ragged(Shape(other)):
                    self.b.shapes.pop()
                    bpy.data.objects.remove(made, do_unlink=True)
                    self.b.put(other)
                elif other:
                    bpy.data.objects.remove(other, do_unlink=True)
            else:
                bpy.data.objects.remove(was, do_unlink=True)

    # --- Cases ---

    def face(self, kind, x0, x1, lo, hi, at, lid, doors=None):
        """What's on both faces of a case: its lids, its cooling fins, louvres or mesh."""
        p, w = self.p, x1 - x0
        if hi - lo < 0.08 or w < 0.2:
            return
        for side in (-1, 1):
            if kind == "fins":
                n = max(1, int((w - 0.16) / 0.07))
                self.b.put(joined("fins", [slab("fin", x, x + 0.022, lo, hi, at, 0.03, side, p.frame) for x in (x0 + 0.1 + c * (w - 0.2) / n for c in range(n))]))
            elif kind == "louvres":
                n = max(2, round((hi - lo) / 0.055))
                z = [lo + c * (hi - lo) / n for c in range(n)]
                self.b.put(joined("louvres", [slab("louvre", x0 + 0.06, x1 - 0.06, a + 0.026, a + (hi - lo) / n, at, 0.02, side, lid) for a in z]))
                self.b.put(joined("louvre backs", [slab("louvre", x0 + 0.06, x1 - 0.06, a + 0.001, a + 0.025, at, 0.004, side, p.seam) for a in z]))
            elif kind == "mesh":
                n = max(2, round(w / 0.5))
                bars = [x0 + k * w / n for k in range(1, n)]
                edges = [x0 + 0.06, *[q for x in bars for q in (x - 0.02, x + 0.02)], x1 - 0.06]
                self.b.put(joined("mesh", [slab("mesh", a, b, lo, hi, at, 0.006, side, p.roof_grille) for a, b in zip(edges[::2], edges[1::2])]))
                self.b.put(joined("mesh bars", [slab("mesh bar", x - 0.02, x + 0.02, lo, hi, at, 0.016, side, lid) for x in bars]))
            else:
                n = doors if doors is not None else max(1, round(w / 0.85))
                lw = (w - 0.1) / max(n, 1)
                for c in range(n):
                    x = x0 + 0.05 + c * lw
                    self.b.put(slab("lid", x + 0.012, x + lw - 0.012, lo, hi, at, 0.014, side, lid))
                    self.b.put(joined("latches", [slab("latch", q - 0.03, q + 0.03, lo + 0.035, lo + 0.065, at, 0.026, side, p.metal, foot=0.014) for q in (x + lw * 0.22, x + lw * 0.78)]))

    def tub(self, x0, x1, *shape):
        """Puts up a case, shorter if its end would be among a bogie's wheels. One that's cut to what's there already has square edges, and so has one that's little more than a plate under a floor."""
        w = x1 - x0
        for a, b, _ in self.wells:
            if x0 < a < x1 and x1 - a < 0.35 * w:
                x1 = a - 0.005
            if x0 < b < x1 and b - x0 < 0.35 * w:
                x0 = b + 0.005
        # No higher than the floor is anywhere over it, or its top would be cut to that. Between sills there's one under the car's own.
        half, z0, z1, *rest = shape
        low = min((self.b.floor(x0 + (x1 - x0) * k / 6, y) or 9.0) for k in range(7) for y in (0.0, half * 0.5, half * 0.9, half - 0.02))
        low = min([low, *(z for a, b, z in self.floors if a < x0 and x1 < b)])
        if z0 + 0.05 < low - 0.0006 < z1:
            z1 = low - 0.0006
        shape = (half, z0, z1, *rest)
        obj = tub("case", x0, x1, *shape)
        if self.among(x0, x1) or self.b.meets(Shape(obj)) or z1 == low - 0.0006 and z1 - z0 < 0.15:
            bpy.data.objects.remove(obj, do_unlink=True)
            obj = tub("case", x0, x1, *shape, eased=False)
        return self.put(obj)

    def case(self, x, w, depth, inset, kind="case", material=None):
        """An equipment case: lids on its face, or a cooling grille."""
        p, top, half = self.p, H["bottom"] - 0.03, HALF - inset
        foot = max(0.3, top - depth)
        if self.tub(x, x + w, half, foot, DECK, material or p.under) and kind != "plain":
            self.face(kind, x, x + w, foot + 0.05, top - 0.06, lambda z: half, material or p.lid)

    def tank(self, x, w, radius=0.28, y=0.5):
        z = H["bottom"] - 0.05 - radius
        for side in (-1, 1):
            self.b.put(barrel("tank", (x + 0.05, side * y, z), (x + w - 0.1, side * y, z), radius, 0.06, self.p.under, (w * 0.2, w * 0.7), self.p.metal))

    def engine(self, x, w):
        """A diesel engine on its raft: the raft's rails, the block, the radiator's grille, the silencer along the side."""
        p, top = self.p, H["bottom"] - 0.03
        z0 = max(0.28, top - 0.62)
        for side in (-1, 1):
            rail = [box("raft rail", x, x + w, side * (HALF - 0.42), side * (HALF - 0.32), top - 0.1, DECK, p.frame, bevel=0)]
            rail += [box("raft rail", x + w * f, x + w * f + 0.07, side * (HALF - 0.4), side * (HALF - 0.34), z0, top - 0.05, p.frame, bevel=0) for f in (0.06, 0.5, 0.92)]
            self.put(weld("raft rail", rail))
        block = [box("engine", x + 0.5, x + w * 0.56, -HALF + 0.5, HALF - 0.5, z0 + 0.04, top - 0.1, p.frame, bevel=0.05), box("engine", x + 0.6, x + w * 0.5, -HALF + 0.62, HALF - 0.62, z0 - 0.04, z0 + 0.1, p.under, bevel=0.05)]
        for k in range(6):
            cx = x + 0.65 + k * (w * 0.5 - 0.5) / 6
            block += [box("engine", cx, cx + 0.06, side * (HALF - 0.56), side * (HALF - 0.44), z0 + 0.12, top - 0.18, p.under, bevel=0.015) for side in (-1, 1)]
        self.put(weld("engine", block))
        x0, x1 = x + w * 0.8, x + w
        self.put(box("radiator", x0, x1, -HALF + 0.3, HALF - 0.3, z0, DECK, p.under, bevel=0.02))
        for side in (-1, 1):
            face = side * (HALF - 0.3)
            self.b.put(box("radiator grille", x0 + 0.07, x1 - 0.07, face, face + side * 0.01, z0 + 0.08, top - 0.08, p.grille, bevel=0.004))
            silencer = barrel("silencer", (x + w * 0.58, side * (HALF - 0.52), z0 + 0.22), (x + w * 0.78, side * (HALF - 0.52), z0 + 0.22), 0.17, 0.05, p.dust)
            pipe = pin("silencer", (x + w * 0.5, side * (HALF - 0.5), z0 + 0.3), (x + w * 0.6, side * (HALF - 0.52), z0 + 0.24), 0.05, p.dust)
            self.put(weld("silencer", [silencer, pipe]))

    # --- As measured ---

    def hung(self, k, item):
        """One thing hung under the floor, as measured (model/types.ts Hung)."""
        # Each a hair smaller than the next: two faces in the same place can't be cut from each other.
        hair = 0.0007 + 0.0003 * (k % 5)
        p, kind, x0, x1 = self.p, item["kind"], item["x"] + hair, item["x"] + item["w"] - hair * 0.9
        z0, z1, half = item["foot"] + hair, min(item["top"] - hair, DECK), HALF - item.get("in", 0.15) - hair
        own = item["color"] and p.cased(item["color"])
        main, lid = own or p.under, own or p.lid
        # What's on the body's side, not under it, may go on up it.
        outside = item.get("in", 0.15) < 0.04 and kind in ("rail", "panel", "case")
        if outside:
            z1 = item["top"] - hair
            skin = self.b.side(x0, x1, z0, z1)
            if skin and z1 - z0 > 0.01:
                # It lies on the skin, where that's furthest out.
                inner = max(half - 0.07, skin + 0.003)
                for side in (-1, 1):
                    self.put(box("post" if x1 - x0 < 0.16 else f"hung {kind}", x0, x1, side * inner, side * max(half, inner + 0.008), z0, z1, lid if kind == "panel" else main, bevel=0))
                    if kind == "rail" and x1 - x0 > 0.3:
                        # A bracket from each end back to the skin, which falls away under it there: the rail's ends stood off it.
                        for a, b in ((x0 + 0.0013, x0 + 0.04), (x1 - 0.04, x1 - 0.0013)):
                            here = self.b.side(a, b, z0, z1)
                            if here and inner - here > 0.002:
                                self.put(box("rail bracket", a, b, side * (here - 0.01), side * (inner + 0.0004), z0 + 0.0021, z1 - 0.0019, main, bevel=0))
                return
            z1 = min(z1, DECK)
        if z1 - z0 < 0.01:
            return
        if kind == "skirt":
            self.leaning(item)
        elif kind == "engine":
            self.block(x0, x1, z0, min(z1, H["bottom"] - 0.03), HALF - item.get("in", 0.4), own)
        elif kind == "rail" and z1 - z0 > 0.3 and x1 - x0 < 0.7:
            # Steps: two uprights and the treads between them, no deeper than there's room for beside a bogie.
            inner = min(half - 0.05, max(half - 0.17, self.among(x0, x1) and self.among(x0, x1) + 0.012))
            for side in (-1, 1):
                parts = [box("step", x, x + 0.035, side * half, side * (inner + 0.01), z0, z1, p.frame, bevel=0) for x in (x0, x1 - 0.035)]
                parts += [box("step", x0 - 0.001, x1 + 0.001, side * (half + 0.01), side * inner, z - 0.0005, z + 0.035, main, bevel=0) for z in (z0, z0 + 0.62 * (z1 - z0))]
                self.put(weld("step", parts))
        elif kind in ("rail", "panel"):
            self.strip(f"hung {kind}", x0, x1, half - (0.07 if kind == "rail" else 0.04), half, z0, z1, main if kind == "rail" else lid)
        elif kind in ("tank", "silencer"):
            # Not up against the floor, or what's round it would be cut along the top of it.
            z1 = min(z1, DECK - 0.03)
            r, shell = (z1 - z0) / 2, own or (p.dust if kind == "silencer" else p.under)
            w = x1 - x0
            for side in (-1, 1):
                y, z = side * (half - r), z0 + r
                self.b.put(barrel("tank", (x0, y, z), (x1, y, z), r, min(0.35 * r, 0.1), shell, (w * 0.2, w * 0.78) if kind == "tank" and w > 0.5 else (), p.metal))
        elif kind == "drum":
            # Nor is that.
            x, z = (x0 + x1) / 2, (z0 + z1) / 2
            r = min((x1 - x0) / 2, DECK - 0.03 - z)
            for side in (-1, 1):
                self.put(barrel("drum", (x, side * (half - 0.7), z), (x, side * (half + 0.04), z), r, 0.045, main, both=False))
        elif x1 - x0 < 0.16 or outside:
            # A post, or a strip along the side.
            self.strip("post" if x1 - x0 < 0.16 else "case", x0, x1, half - 0.07, half, z0, z1, main)
        elif x1 - x0 < 0.9 and self.among(x0, x1):
            # Beside a bogie, on each side of it.
            inner = min(self.among(x0, x1) + 0.006, half - 0.06)
            for side in (-1, 1):
                self.b.put(box("case", x0, x1, side * half, side * inner, z0, z1, main, bevel=0))
        else:
            lean, chamfer = item.get("lean", 0.0), item.get("chamfer", 0.0)
            if self.tub(x0, x1, half, z0, z1, main, chamfer, lean):
                self.face(kind, x0, x1, z0 + max(0.035, chamfer), min(z1, H["bottom"]) - 0.045, lambda z: half - lean * (z1 - z) / (z1 - z0), lid, item.get("doors"))

    def strip(self, name, x0, x1, y0, y1, z0, z1, material):
        """Puts up a strip on either side, up to what's over it: the body's lower by its nose."""
        n = max(2, math.ceil((x1 - x0) / 0.05))
        line = []
        for x in (x0 + (x1 - x0) * k / n for k in range(n + 1)):
            over = min(self.b.floor(x, y) or 9 for y in (y0, (y0 + y1) / 2, y1))
            line.append((x, min(z1, over - (0.0006 if over > H["bottom"] - 1e-4 else 0.003))))
        tall = [(x, z) for x, z in line if z > z0 + 0.012]
        if len(tall) < 2:
            return
        for side in (-1, 1):
            if all(z == z1 for _, z in line):
                self.put(box(name, x0, x1, side * y0, side * y1, z0, z1, material, bevel=0))
            else:
                self.put(lofted(name, [[(x, side * y0, z0), (x, side * y1, z0), (x, side * y1, z), (x, side * y0, z)] for x, z in tall], [material]))

    def ladders(self, items):
        """The steps that are measured bar by bar: each lot of rails and posts that meet, as one. Gives back the rest."""
        bars = [k for k, i in enumerate(items) if i["kind"] == "rail" and not (i["top"] - i["foot"] > 0.3 and i["w"] < 0.7) or i["kind"] == "case" and i["w"] < 0.16]
        of = {k: [items[k]["x"], items[k]["x"] + items[k]["w"], items[k]["foot"], min(items[k]["top"], DECK)] for k in bars}
        lots = []
        for k in bars:
            a = of[k]
            joined_ = [lot for lot in lots if any(abs(items[k].get("in", 0.15) - items[j].get("in", 0.15)) < 0.03 and a[0] < of[j][1] + 0.02 and of[j][0] < a[1] + 0.02 and a[2] < of[j][3] + 0.02 and of[j][2] < a[3] + 0.02 for j in lot)]
            lots = [lot for lot in lots if lot not in joined_] + [[k, *(j for lot in joined_ for j in lot)]]
        done = set()
        for lot in lots:
            if len(lot) < 2:
                continue
            # What's all but in line with another's edge is in line with it.
            for axis in (0, 1), (2, 3):
                for e in axis:
                    for k in lot:
                        for j in lot:
                            if 0 < abs(of[k][e] - of[j][e]) < 0.035:
                                of[k][e] = of[j][e] = (min if e in (0, 2) else max)(of[k][e], of[j][e])
            # And what stops just short of another goes into it: they're one.
            for near, far in ((0, 1), (2, 3)):
                for k in lot:
                    for j in lot:
                        if k != j and 0 <= of[j][near] - of[k][far] < 0.02 and of[k][2 - near] < of[j][3 - near] + 0.02 and of[j][2 - near] < of[k][3 - near] + 0.02:
                            of[k][far] = of[j][near] + 0.006
            for side in (-1, 1):
                parts = []
                for n, k in enumerate(sorted(lot, key=lambda k: items[k]["kind"] != "rail")):
                    own = items[k]["color"] and self.p.cased(items[k]["color"])
                    half = HALF - items[lot[0]].get("in", 0.15)
                    x0, x1, z0, z1 = of[k]
                    # A post's a hair thinner than a rail.
                    thin = 0.0 if items[k]["kind"] == "rail" else 0.003
                    parts.append(box("hung step", x0 + thin, x1 - thin, side * (half - thin), side * (half - 0.07 + thin), z0 + thin, z1 - thin, own or self.p.under, bevel=0))
                self.put(weld("hung step", parts))
            done |= set(lot)
        return [i for k, i in enumerate(items) if k not in done]

    def block(self, x0, x1, z0, z1, y, colour):
        """An engine as measured: only the block and the rails of its raft, out to y from the middle."""
        p, w = self.p, x1 - x0
        parts = [box("engine", x0, x1, -y + 0.06, y - 0.06, z0 + 0.06, z1 - 0.04, colour or p.frame, bevel=0.04), box("engine", x0 + 0.15 * w, x0 + 0.75 * w, -y + 0.2, y - 0.2, z0, z0 + 0.14, p.under, bevel=0.04)]
        for k in range(6):
            cx = x0 + w * (0.1 + 0.14 * k)
            parts += [box("engine", cx, cx + 0.06, side * (y - 0.1), side * y, z0 + 0.14, z1 - 0.14, colour or p.under, bevel=0.015) for side in (-1, 1) if z1 - z0 > 0.32]
        self.put(weld("engine", parts))
        for side in (-1, 1):
            self.put(box("raft rail", x0 - 0.1, x1 + 0.1, side * (y + 0.04), side * (y - 0.06), z1 - 0.1, z1, p.frame, bevel=0))

    def leaning(self, item):
        """A skirt as measured: panels along both sides from joint to joint, leaning or curving in to their foot."""
        p, x0, x1, z0, z1 = self.p, item["x"], item["x"] + item["w"], item["foot"], min(item["top"], DECK)
        half, lean, curved = HALF - item.get("in", 0.04), item.get("lean", 0.0), item.get("curved", False)
        paint = p.cased(item["color"]) if item["color"] else p.lid

        def at(z):
            t = min(1.0, max(0.0, (item["top"] - z) / (item["top"] - z0)))
            return half - lean * (t ** 2.2 if curved else t)

        edges = [x0, *[x for x in item.get("joints") or [] if x0 + 0.1 < x < x1 - 0.1], x1]
        zs = [z0 + (z1 - z0) * k / 12 for k in range(13)] if curved else [z0, z1]
        for side in (-1, 1):
            # Its foot turns in.
            line = [(side * at(z), z) for z in zs] + [(side * (at(z) - 0.02), z) for z in reversed(zs[1:])] + [(side * (at(z0) - 0.02), z0 + 0.02), (side * (at(z0) - 0.06), z0 + 0.02), (side * (at(z0) - 0.06), z0)]
            for a, b in zip(edges, edges[1:]):
                self.put(plate("skirt", line, a + 0.007, b - 0.007, paint, radius=0.0, bevel=0.005, axis="x"))
            for a, b, lo, hi in item.get("vents") or []:
                n = max(1, round((hi - lo) / 0.045))
                self.b.put(joined("skirt vent", [slab("skirt vent", a, b, z, z + 0.022, at, 0.004, side, p.seam) for z in (lo + k * (hi - lo) / n for k in range(n))]))
            for a, b, lo, hi in item.get("mesh") or []:
                # In the skirt's own dust, darker.
                self.b.put(slab("skirt mesh", a, b, lo, hi, at, 0.005, side, p.geared(toned(item["color"], 0.65), 0.1) if item.get("color") else p.roof_grille, rows=8 if curved else 1))
            n = item.get("notches")
            for x in n["at"] if n else []:
                if x0 + n["w"] < x < x1 - n["w"]:
                    self.b.put(slab("skirt notch", x - n["w"] / 2, x + n["w"] / 2, z0 + 0.008, z0 + n["h"], at, 0.004, side, p.frame))
                    self.b.put(slab("skirt catch", x - n["w"] * 0.3, x + n["w"] * 0.3, z0 + 0.012, z0 + 0.012 + n["h"] * 0.5, at, 0.012, side, p.named(f"paint:{n['color']}"), foot=0.004))
        self.put(box("skirt floor", x0, x1, -at(z0) + 0.06, at(z0) - 0.06, z0 + 0.02, z0 + 0.07, p.frame, bevel=0))

    def skirts(self, a, b):
        """Panels carried down the sides between the bogies, in sections, some with a vent: a high-speed train's."""
        p = self.p
        measured = next((s for s in SCENE.get("skirts", []) if s["x0"] - 0.1 < (a + b) / 2 < s["x1"] + 0.1), None)
        foot = 0.27
        if measured:
            foot = measured["foot"] or foot
            edges = [a, *[x for x in measured["joints"] if a + 0.1 < x < b - 0.1], b]
            vents = measured["vents"]
        else:
            n = max(1, round((b - a) / 1.75))
            edges = [a + i * (b - a) / n for i in range(n + 1)]
            vents = [(edges[i] + 0.3, edges[i + 1] - 0.3, foot + 0.2, foot + 0.49) for i in range(1, n, 3)]
        y = HALF - 0.04
        at = lambda _: y + 0.03
        notches = measured and measured["notches"]
        for side in (-1, 1):
            for x0, x1 in zip(edges, edges[1:]):
                self.put(box("skirt", x0 + 0.008, x1 - 0.008, side * (y - 0.03), side * (y + 0.03), foot, DECK, p.lid, bevel=0.01))
            for x0, x1, lo, hi in vents:
                n = max(1, round((hi - lo) / 0.045))
                self.b.put(joined("skirt vent", [slab("skirt vent", x0, x1, z, z + 0.02, at, 0.006, side, p.frame) for z in (lo + k * (hi - lo) / n for k in range(n))]))
            for x in notches["at"] if notches else []:
                if a + notches["w"] < x < b - notches["w"]:
                    w, h = notches["w"] / 2, notches["h"]
                    self.b.put(slab("skirt notch", x - w, x + w, foot + 0.01, foot + h, at, 0.004, side, p.frame))
                    self.b.put(slab("skirt catch", x - w * 0.6, x + w * 0.6, foot + 0.014, foot + 0.014 + h * 0.5, at, 0.014, side, p.named(f"paint:{notches['color']}"), foot=0.004))
        self.put(box("skirt floor", a, b, -HALF + 0.1, HALF - 0.1, foot + 0.03, foot + 0.08, p.frame, bevel=0))

    # --- The rest ---

    def sills(self):
        """The edge of the floor, where that comes down below the body's sides."""
        p, top = self.p, H["bottom"]
        for sill in SCENE["features"]["sills"]:
            # Along the body's side, as far in as that is where it comes round to the nose, and up to what's over it. Close enough together to look like a curve there.
            n = max(2, math.ceil((sill["x1"] - sill["x0"]) / 0.02))
            line = []
            for x in (sill["x0"] + (sill["x1"] - sill["x0"]) * k / n for k in range(n + 1)):
                y = side_z(x, top + 0.02) - 0.012
                over = min(self.b.floor(x, q) or 9 for q in (y - 0.038, y - 0.02, y - 0.002))
                if over < 9 and over > sill["foot"] + 0.02:
                    line.append((x, y, top - 0.0006 if over > top - 1e-4 else over - 0.004))
            if len(line) < 2 or line[-1][0] - line[0][0] < 0.12:
                continue
            paint = p.named(sill["color"])
            for side in (-1, 1):
                self.put(lofted("sill", [[(x, side * (y - 0.04), sill["foot"]), (x, side * y, sill["foot"]), (x, side * y, z), (x, side * (y - 0.04), z)] for x, y, z in line], [paint]))
            y = min(q for _, q, _ in line) - 0.06
            if line[-1][0] - line[0][0] > 0.15:
                floor = lambda wide: lambda: self.clear(box("sill floor", line[0][0] + 0.02, line[-1][0] - 0.02, -wide, wide, sill["foot"] + 0.01, sill["foot"] + 0.05, p.under, bevel=0))
                if self.b.try_([floor(y * k) for k in (1.0, 0.93, 0.85, 0.7, 0.5)]):
                    self.floors.append((line[0][0] + 0.02, line[-1][0] - 0.02, sill["foot"] + 0.01))

    def runs(self):
        """Between the bogies, the equipment for the kind of train it is."""
        kinds = UNDER[SCENE["gear"].get("under", "electric")]
        for j, (a, b) in enumerate(SCENE["under"]):
            if SCENE["gear"].get("skirts"):
                self.skirts(a, b)
                continue
            x, k = a, 0
            while x < b - 0.5:
                kind, w, depth = kinds[(j * 3 + k) % len(kinds)]
                w = min(w, b - x)
                if kind == "engine" and w > 3.2:
                    self.engine(x, w - 0.15)
                elif kind == "tank" and w > 0.8:
                    self.tank(x, w, depth or 0.25)
                else:
                    self.case(x, max(0.45, w - 0.14), depth or 0.45, 0.2 + 0.07 * (k % 3), kind if kind == "fins" else "case" if w > 0.8 else "plain")
                x += w
                k += 1

    def frames(self):
        """The underframe itself, dark and set in from the sides so the body overhangs it."""
        top = H["bottom"]
        for car in SCENE["cars"]:
            if car.get("bare"):
                continue
            # A long nose's floor starts just ahead of its first wheels.
            wheels = SCENE["bogies"][0] - SCENE["wheelbase"] / 2 - SCENE["wheel"] / 2 - 0.15
            front = car["x0"] + (max(0.4, min(SCENE["noseLength"] - 0.6, wheels)) if car["nose"] else 0.35)
            # And where the body's own is as high as that, all the way back from there: under a nose, it slopes up to it.
            for x in [front + 0.02 * k for k in range(200)]:
                if x < car["x0"] + 6 and not all(self.b.floor(x, y) > top - 0.0006 for y in (0, 0.3, 0.6, 0.9, HALF - 0.25, HALF - 0.2, HALF - 0.16)):
                    front = x + 0.06
            # A low floor's clears the rails all the same. A hair in from where a class's own parts of it, measured from the same drawings, have their faces.
            foot = max(top - 0.13, 0.12) + 0.0009
            if DECK - foot < 0.02:
                continue
            back, up = max(front + 0.1, car["x0"] + car["length"] - 0.35), DECK - 0.0004
            # As far out as nothing of the floor hangs down to it: some are ribbed along their sides, and it'd be cut like a saw.
            spots = [front + (back - front) * k / 5 for k in range(1, 5)]
            wide = next((y for y in (HALF - 0.16 - 0.01 * k for k in range(40)) if sum(self.clear_of(x, y, up) for x in spots) > 2), HALF - 0.16) - 0.0009
            # Nor any further than a sole bar that a class has of its own.
            bars = [q["box"][4] for q in SCENE.get("parts") or [] if "box" in q and q["box"][1] - q["box"][0] > 0.6 * car["length"] and q["box"][0] < back and q["box"][1] > front and q["box"][2] < up and q["box"][3] > foot]
            wide = min([wide, *(y - 0.004 for y in bars if y > 0.7)])
            # Right across between the bogies, and over each only along the sides, but for where its air springs are.
            wells = sorted((max(a, front), min(b, back), y) for a, b, y in self.wells if a < back and b > front)
            at = front
            for a, b, y in [*wells, (back, back, 0)]:
                if a - at > 0.02:
                    self.behind("underframe", at, a, -wide, wide, foot, up, self.p.under)
                y = min(y + 0.004, wide - 0.04)
                bags = sorted((max(p, a), min(q, b)) for p, q in self.bags if p < b and q > a)
                here = a
                for p, q in [*bags, (b, b)]:
                    if p - here > 0.02:
                        for side in (-1, 1):
                            self.behind("underframe", here, p, *sorted((side * y, side * wide)), foot, up, self.p.under)
                    here = max(here, q)
                at = max(at, b)

    def clear_of(self, x, y, up):
        """Whether the floor stays over a height for a little way along, at a distance out from the middle."""
        return all(self.b.floor(x + d, y) > up + 0.0003 for d in (0.004 * k for k in range(60)))

    def middle(self):
        """What lies along the middle of the leading car, behind what's been measured: beams and the other side's cases, all in its shadow."""
        top = H["bottom"]
        (a, b), reach = SCENE["bogies"][:2], SCENE["wheelbase"] / 2 + SCENE["wheel"] / 2 + 0.2
        deep = (0.3, 0.2, 0.38, 0.24, 0.34) if SCENE["gear"].get("under", "electric") == "electric" else (0.46, 0.34, 0.52, 0.4, 0.3)
        n = 0 if SCENE["features"]["sills"] or SCENE["cars"][0].get("bare") or SCENE["cars"][0].get("open") else max(1, round((b - a - 2 * reach) / 1.3))
        for k in range(n):
            x0, x1 = (a + reach + (b - a - 2 * reach) * (k + t) / n for t in (0, 1))
            # A hair off what else may end at the same places, and up to the floor that holds it: it had hung 13 cm under it, held by nothing.
            # Its top a hair under the cases' tops, which are at DECK too.
            self.behind("core", x0 + 0.0013, x1 - 0.0053, -0.6187, 0.6187, top - deep[k % len(deep)] + 0.0009, DECK - 0.0007, self.p.frame)
        return (a + reach, b - reach, HALF - 0.4) if n else None

    def pipes(self, a, b, y):
        """A pair of pipes along each side, from one thing that's in their way to the next."""
        for z, r in ((0.2, 0.026), (0.11, 0.02)):
            z = H["bottom"] - z
            for side in (-1, 1):
                whole = pin("pipe", (a, side * y, z), (b, side * y, z), r + 0.004, self.p.metal)
                way = sorted((max(a, s.lo[0]), min(b, s.hi[0])) for s in self.b.meets(Shape(whole)))
                bpy.data.objects.remove(whole, do_unlink=True)
                at = a
                for x0, x1 in [*way, (b, b)]:
                    if x0 - at > 0.12:
                        made = self.b.put(pin("pipe", (at + 0.001, side * y, z), (x0 - 0.001, side * y, z), r, self.p.metal))
                        if made:
                            # An end that nothing's at is held by a hanger from the floor, or it'd stop in the air:
                            # what was in its way may only have been in the way of its box, and not of it.
                            for end, way_in in ((at + 0.001, 1), (x0 - 0.001, -1)):
                                if not self.meets_end((end, side * y, z), r, made):
                                    self.hanger(end, way_in, side * y, z, r)
                    at = max(at, x1)

    def meets_end(self, tip, r, own):
        """Whether something other than the pipe is at its end: within a few millimetres of the round of its end face."""
        from mathutils import Vector
        spots = [Vector((tip[0], tip[1] + r * math.cos(t), tip[2] + r * math.sin(t))) for t in (k * math.pi / 4 for k in range(8))] + [Vector(tip)]
        near = lambda s: (s.lo - 0.01 < np.array(tip) + r).all() and (np.array(tip) - r < s.hi + 0.01).all()
        trees = [s.tree for s in self.b.shapes if s.obj is not own and near(s)] + [o.tree for o, _ in self.b.bodies if near(o)]
        return any(tree.find_nearest(q, 0.005)[0] is not None for tree in trees for q in spots)

    def hanger(self, x, way_in, y, z, r):
        """A strap down to just over a pipe's end from what's first over it: the floor, or a case under it."""
        # A little in from the end, which other things may end at too: two faces in one place.
        x0, x1 = sorted((x + way_in * 0.0023, x + way_in * 0.0317))
        w = r * 0.7
        corners = [(dx, dy) for dx in (x0 - x, x1 - x) for dy in (-w, w)]
        _, over = self.b.gap((x0 + x1) / 2, y, z + r + 0.001, z + r + 0.01, around=corners)
        top = min(self.b.floor(x, y), over if over is not None else 9.0)
        if top > z + r + 0.02:
            # Into what holds it by a little, its top inside that.
            self.b.put(box("pipe hanger", x0, x1, y - w, y + w, z + r + 0.0006, top + 0.0043, self.p.metal, bevel=0), small=True)


def build(p, built):
    u = Under(p, built)
    u.sills()
    for c in SCENE.get("cases", []):
        u.case(c["x"], c["w"], c["h"], 0.16, material=p.cased(c["color"]))
    things = SCENE.get("hung", [])
    for k, item in enumerate(u.ladders(things)):
        u.hung(k, item)
    u.runs()
    u.frames()
    runs = [u.middle()] if things else []
    if not SCENE["gear"].get("skirts"):
        runs += [(a, b, HALF - 0.24) for a, b in SCENE["under"]]
    for run in runs:
        if run:
            u.pipes(*run)
