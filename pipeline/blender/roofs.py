"""What stands on the roof: air-conditioning units, covers, plates, drums, the pantograph.
Each is let a little way down into the roof, and cut to it."""

import math

import bmesh
import bpy
import numpy as np

from body import box, link, lofted, sphere
from built import ragged
from common import H, HALF, SCENE, half_width
from forms import joined, pin, plate, softened, turned
from shapes import made
from solid import Shape, baked, evened, faults, fit, weld


def frustum(name, x0, x1, y0, y1, z0, z1, inset, material, bevel=0.03, sides=None, ends=None, joints=(), joint=None):
    """A box whose top is `inset` smaller all round than its foot (`sides` at its sides, `ends` at its two ends, where those differ), its edges eased: a roof unit's casing."""
    bm = bmesh.new()
    # As far as it can be without meeting in the middle.
    across = min(inset if sides is None else sides, (y1 - y0) / 2.6)
    front, rear = (min(q, (x1 - x0) / 2.6) for q in ends or (inset, inset))
    foot = [bm.verts.new(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))]
    head = [bm.verts.new(v) for v in ((x0 + front, y0 + across, z1), (x1 - rear, y0 + across, z1), (x1 - rear, y1 - across, z1), (x0 + front, y1 - across, z1))]
    bm.faces.new(foot[::-1])
    bm.faces.new(head)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((foot[i], foot[j], head[j], head[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    by = min(bevel, (z1 - z0) / 2.6, (x1 - x0 - front - rear) / 2.6, (y1 - y0 - 2 * across) / 2.6)
    if by > 0.001:
        # All but round its foot, in steps that turn too little to be edges themselves, or too much to look like flats.
        edges = [e for e in bm.edges if not all(v in foot for v in e.verts)]
        turns = [math.degrees(e.calc_face_angle(0.0)) for e in edges]
        steps = next((n for n in (7, 8, 9, 10, 11, 12, 13, 14, 6, 5) if not any(2.6 < t / n < 4.0 for t in turns)), 7)
        bmesh.ops.bevel(bm, geom=edges, offset=by, segments=steps, profile=0.5, affect="EDGES", clamp_overlap=True)
    # Joints are painted on its own surface, so they can't stand proud of it.
    for q in joints:
        for x in (q, q + 0.012):
            bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(x, 0, 0), plane_no=(1, 0, 0))
        for f in bm.faces:
            if q < f.calc_center_median().x < q + 0.012:
                f.material_index = 1
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    if joints:
        me.materials.append(joint)
    return evened(link(bpy.data.objects.new(name, me)))


def roof_height(z, top):
    """How high the roof is at z from the centre line, its crown at `top` (pressed down or drawn out to it as shell.ts `remapTop` does)."""
    lo, hi = H["cantrail"], H["roof"]
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if half_width(mid) > abs(z) else (lo, mid)
    brow = H["cantrail"] - 0.15
    return brow + (lo - brow) * (top - brow) / (H["roof"] - brow)


def across(z0, z1, top, turn=1.6):
    """The roof's curve from z0 to z1 across it: places on it, smoothly through a few of its own heights, in steps that each turn too little to look like flats."""
    # The same on either side of the middle.
    if z0 < 0 < z1:
        return [(-z, y) for z, y in across(0.0, -z0, top, turn)[:0:-1]] + across(0.0, z1, top, turn)
    if z1 <= 0:
        return [(-z, y) for z, y in reversed(across(-z1, -z0, top, turn))]
    knots = max(4, math.ceil((z1 - z0) / 0.07))
    # From the other side of the middle, if it starts there, so that it's level over it.
    at = [z0 + (z1 - z0) * i / knots for i in range(-3 if z0 < 1e-6 else 0, knots + 1)]
    smooth = spline(at, [roof_height(z, top) for z in at])
    fine = [z0 + (z1 - z0) * i / 600 for i in range(601)]
    up = [smooth(z) for z in fine]
    out, way = [(fine[0], up[0])], math.atan2(up[1] - up[0], fine[1] - fine[0])
    for i in range(1, 600):
        now = math.atan2(up[i + 1] - up[i], fine[i + 1] - fine[i])
        if abs(now - way) > math.radians(turn) or fine[i] - out[-1][0] > 0.12:
            out.append((fine[i], up[i]))
            way = now
    return [*out, (fine[-1], up[-1])]


# How far what stands on the roof is off it: a joint, no more. At 4 mm the whole of a casing stood clear of the roof, held by nothing.
JOINT = 0.0015
# How far above the roof a folded pantograph's head is.
FOLDED = 0.685


def raised(line, by):
    """A line across the roof with every place on it moved out of the roof by so much."""
    out = []
    for i, (z, y) in enumerate(line):
        (z0, y0), (z1, y1) = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        far = math.hypot(z1 - z0, y1 - y0)
        out.append((z - (y1 - y0) / far * by, y + (z1 - z0) / far * by))
    return out


def on_roof(name, x0, x1, z0, z1, top, over, material, least=0.0075):
    """A slab that follows the roof's curve across it from z0 to z1, its top `over` the roof."""
    line, over = across(z0, z1, top), max(over, least)
    return plate(name, raised(line, -0.02) + raised(line, over)[::-1], x0, x1, material, radius=0.0, bevel=0.0, axis="x")


def crown(x0, x1, top, material, turn=1.6):
    """The roof itself under something, as what stands on it is cut to it: a joint's thickness above the body's own, and smooth."""
    edge = half_width(H["cantrail"] + 0.03) - 0.01
    line = raised(across(-edge, edge, top, turn), JOINT)
    return plate("crown", [*line, (line[-1][0], H["cantrail"] - 0.6), (line[0][0], H["cantrail"] - 0.6)], x0, x1, material, radius=0.0, bevel=0.0, axis="x")


def spline(xs, ys):
    """A smooth curve through places, straight at its ends."""
    n = len(xs) - 1
    h = [b - a for a, b in zip(xs, xs[1:])]
    m = np.zeros((n + 1, n + 1))
    v = np.zeros(n + 1)
    m[0, 0] = m[n, n] = 1.0
    for i in range(1, n):
        m[i, i - 1 : i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        v[i] = 6 * ((ys[i + 1] - ys[i]) / h[i] - (ys[i] - ys[i - 1]) / h[i - 1])
    c = np.linalg.solve(m, v)

    def at(x):
        i = min(n - 1, max(0, int((x - xs[0]) / h[0])))
        a, b = xs[i + 1] - x, x - xs[i]
        return (c[i] * a**3 + c[i + 1] * b**3) / (6 * h[i]) + (ys[i] / h[i] - c[i] * h[i] / 6) * a + (ys[i + 1] / h[i] - c[i + 1] * h[i] / 6) * b

    return at


def insulator(x, y, z0, z1, r, material):
    """A stack of sheds."""
    n = max(3, round((z1 - z0) / 0.03)) | 1
    line = [((z1 - z0) * q / n, r * (0.6 if d % 2 else 1.0)) for d in range(n) for q in (d, d + 1)]
    return turned("insulator", (x, y, z0), (x, y, z1), softened(line, 0.004), material)


class Roof:
    def __init__(self, p, built):
        self.p, self.b, self.top = p, built, H["roof"]

    def put(self, obj, single=False):
        """Puts something on the roof; `single` is for what's on one side of it only."""
        if single:
            obj["one side"] = True
        s = Shape(obj)
        # What's cut to it is cut to all of it, down into the roof.
        whole = bpy.data.objects.new("whole", baked(obj))
        roofs = [lambda turn=turn: crown(s.lo[0] - 0.1, s.hi[0] + 0.1, self.top, self.p.kit, turn) for turn in (1.6, 1.9, 1.25)] if self.even(s) else [lambda: self.ground(s)]
        for make in roofs:
            roof = make()
            made = fit(link(obj.copy()), roof) if s.tree.overlap(Shape(roof).tree) else obj
            bpy.data.objects.remove(roof, do_unlink=True)
            # If that doesn't come out clean it's drawn otherwise, or in the end cut to the body itself.
            if made is None or made is obj or faults(made.data) == (0, 0):
                break
            bpy.data.objects.remove(made, do_unlink=True)
            made = obj
        if made is not obj:
            name = obj.name.split(".")[0]
            bpy.data.objects.remove(obj, do_unlink=True)
            obj = made
            if obj:
                obj.name = name
        return obj and self.b.put(obj, whole=whole)

    def attempt(self, makes, single=False):
        """Puts the first of some ways of making something on the roof that doesn't come out ragged, or with a face where another thing's is, or the first of them if they all do."""
        for k, make in enumerate([*makes, makes[0]]):
            made = self.put(make(), single)
            if not made or k == len(makes) or faults(made.data) == (0, 0) and not ragged(self.b.shapes[-1]) and not self.b.flush(self.b.shapes[-1]):
                return made
            self.b.shapes.pop()
            bpy.data.objects.remove(made, do_unlink=True)

    def free(self, x0, x1, y0, y1, up):
        """From where to where something as high as `up` stands clear of the roof: its ends aren't in the back of the nose."""
        across = [y0 + (y1 - y0) * k / 4 for k in range(5)]
        low = lambda x: not any(z > up - 0.09 and z > roof_height(y, self.top) + 0.02 for y, z in ((y, self.b.roof(x, y)) for y in across))
        a, b = x0, x1
        while a < x0 + 0.5 * (x1 - x0) and not low(a + 0.005):
            a += 0.02
        while b > x1 - 0.4 * (x1 - x0) and not low(b - 0.005):
            b -= 0.02
        return a, b

    def ground(self, s):
        """The roof under something as it is there, and smooth."""
        x0, x1, y0, y1 = s.lo[0] - 0.05, s.hi[0] + 0.05, s.lo[1] - 0.05, s.hi[1] + 0.05
        nx, ny = max(4, math.ceil((x1 - x0) / 0.04)), max(4, math.ceil((y1 - y0) / 0.016))
        # Off the body's end or over its side there's none.
        low = s.lo[2] - 0.05
        # The same on both sides, though the body's may not quite be.
        fine = np.array([[max(low, self.b.roof(x, y), self.b.roof(x, -y)) for y in np.linspace(y0, y1, 2 * ny + 1)] for x in np.linspace(x0, x1, 2 * nx + 1)])
        # As high as the highest near each place, and evened out, but never below that.
        pad = np.pad(fine, 1, mode="edge")
        most = np.max([pad[i : i + fine.shape[0], j : j + fine.shape[1]] for i in range(3) for j in range(3)], axis=0)
        xs, ys, up = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1), most[::2, ::2]
        for _ in range(8):
            pad = np.pad(up, 1, mode="edge")
            up = np.maximum(up, (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]) / 4)
        up = up + JOINT
        foot = low - 0.3
        loops = [[(x, y, z) for y, z in zip(ys, row)] + [(x, y1, foot), (x, y0, foot)] for x, row in zip(xs, up)]
        return lofted("ground", loops, [self.p.kit])

    def even(self, s):
        """Whether the roof under something is as it's drawn: it isn't where it's still coming up from the nose."""
        n = max(3, math.ceil((s.hi[0] - s.lo[0]) / 0.6))
        spots = [(s.lo[0] + 0.01 + (s.hi[0] - s.lo[0] - 0.02) * i / n, s.lo[1] + (s.hi[1] - s.lo[1]) * j / 6) for i in range(n + 1) for j in range(7)]
        return all(-0.0045 < self.b.roof(x, y) - roof_height(y, self.top) < 0.0028 for x, y in spots if abs(y) < half_width(H["cantrail"] + 0.05))

    def unit(self, x0, x1, top, height=0.17, wide=0.92):
        """An air-conditioning unit: a low casing following the roof's width, chamfered, louvred along both sides and grilled on top."""
        p = self.p
        if height < 0.08:
            # Let into the roof: hatches that follow it, with slots along each shoulder.
            n = max(1, round((x1 - x0) / 1.1))
            w = (x1 - x0) / n
            for i in range(n):
                a, b = x0 + i * w + 0.02, x0 + (i + 1) * w - 0.02
                self.put(on_roof("flush unit", a, b, -0.68, 0.68, top, height, p.kit))
                for side in (-1, 1):
                    for z in (0.3, 0.41, 0.52):
                        self.put(on_roof("flush slot", a + 0.08, b - 0.08, *sorted((side * z, side * (z + 0.06))), top, height + 0.004, p.roof_grille))
            return
        # Down to the roof all the way out, or there'd be an edge under it.
        foot = min(top - 0.16, roof_height(wide, top) - 0.012)
        self.put(frustum("pod", x0, x1, -wide, wide, foot, top + height, 0.17, p.kit))
        n = max(1, round((x1 - x0 - 0.4) / 0.8))
        w = (x1 - x0 - 0.4) / n
        for i in range(n):
            a = x0 + 0.2 + i * w
            # Fan and condenser grilles on top.
            self.put(box("pod grille", a + 0.08, a + w - 0.08, -0.5, 0.5, top + height, top + height + 0.012, p.roof_grille, bevel=0.004))
            for side in (-1, 1):
                # Louvres lie on the casing's sloping side.
                rows = []
                for k in range(3):
                    z = top - 0.02 + k * 0.05
                    y = side * (wide - 0.17 * (z - foot) / (top + height - foot) - 0.004)
                    rows.append(box("pod louvre", a + 0.1, a + w - 0.1, y - 0.012, y + 0.012, z - 0.008, z + 0.012, p.roof_grille, bevel=0))
                self.put(joined("pod louvre", rows))

    def rounded_cover(self, x0, x1, top, profile, slots, grilles, seams=()):
        """A casing of one half profile (model/types.ts RoofItem.profile), mirrored and run along the roof."""
        p = self.p
        half = [(float(y), top + z) for y, z in profile]
        wide, foot = half[-1][0], min(half[-1][1], roof_height(half[-1][0], top)) - 0.05
        ring = [(wide, foot), *half[::-1], *((-y, z) for y, z in half[1:]), (-wide, foot)]
        cuts = sorted({x0, x1, *(q + d for q in seams for d in (0.0, 0.012))})
        n = len(ring)
        verts = [(x, y, z) for x in cuts for y, z in ring]
        faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(cuts) - 1) for j in range(n)]
        which = [1 if cuts[i] in seams else 0 for i in range(len(cuts) - 1) for _ in range(n)]
        faces += [tuple(range(n))[::-1], tuple(range((len(cuts) - 1) * n, len(cuts) * n))]
        self.put(made("cover", verts, faces, [p.kit, p.roof_grille], which + [0, 0]))
        ys, zs = [y for y, _ in half], [z for _, z in half]

        def patch(a, b, y0, y1):
            across_ = [y0 + (y1 - y0) * k / 8 for k in range(9)]
            upper = [(x, y, float(np.interp(abs(y), ys, zs)) + 0.004) for x in (a, b) for y in across_]
            sheet = upper + [(x, y, z - 0.02) for x, y, z in upper]
            m, k = len(upper), len(across_)
            f = [(j, k + j, k + j + 1, j + 1) for j in range(k - 1)]
            f += [tuple(m + v for v in face[::-1]) for face in f]
            edge = [*range(k), *range(m - 1, k - 1, -1)]
            f += [(b_, a_, m + a_, m + b_) for a_, b_ in zip(edge, edge[1:] + edge[:1])]
            self.put(made("cover patch", sheet, f, [p.roof_grille]))

        for a, b in grilles:
            patch(a, b, -wide * 0.4, wide * 0.4)
        for a, b in slots:
            count = max(1, round((b - a) / 0.36))
            w = (b - a) / count
            for i in range(count):
                for side in (-1, 1):
                    patch(a + i * w + 0.04, a + (i + 1) * w - 0.04, *sorted((side * wide * 0.7, side * wide * 0.86)))

    def cover(self, x0, x1, top, height, slots, grilles, sag=0.1, round_=None, seams=()):
        """A casing along the middle of the roof, out to where the roof has fallen `sag` below its crown."""
        p = self.p
        wide = next(z / 100 for z in range(1, 140) if roof_height(z / 100, top) < top - sag)
        self.put(frustum("cover", x0, x1, -wide - 0.05, wide + 0.05, top - sag - 0.04, top + height, round_ or 0.05, p.kit, bevel=round_ or 0.02, ends=(0.02, 0.02) if round_ else None, joints=seams, joint=p.roof_grille))
        for a, b in grilles:
            self.put(box("cover grille", a, b, -wide * 0.75, wide * 0.75, top + height, top + height + 0.006, p.roof_grille, bevel=0.002))
        for a, b in slots:
            n = max(1, round((b - a) / 0.36))
            w = (b - a) / n
            for i in range(n):
                for side in (-1, 1):
                    y = side * (wide + 0.03)
                    self.put(box("cover slot", a + i * w + 0.04, a + (i + 1) * w - 0.04, y - 0.02, y + 0.02, top - sag + 0.01, top - sag + 0.075, p.roof_grille, bevel=0.004))

    def lump(self, item, top):
        """A plate, box or drum on the roof, as measured (model/types.ts RoofItem)."""
        p, x0, x1 = self.p, item["x"], item["x"] + item["w"]
        paint = p.lump(item["color"]) if item.get("color") else p.body
        if item["kind"] == "drum":
            x, y, foot = (x0 + x1) / 2, -item["z"], roof_height(item["z"], top)
            single = abs(y) > 0.003
            if item.get("ribbed"):
                self.put(insulator(x, y, foot - 0.02, foot + item["h"], item["w"] / 2, paint), single)
            else:
                r = item["w"] / 2
                self.put(turned("roof drum", (x, y, foot - 0.05), (x, y, foot + item["h"]), softened([(0, r), (item["h"] + 0.05, r)], min(0.01, r / 4)), paint), single)
            return
        if item.get("laid"):
            (za, zb), n = item["laid"], 24
            rows = max(2, math.ceil((x1 - x0) / 0.04))
            at = [(x0 + (x1 - x0) * i / rows, (za + (zb - za) * i / rows) * (2 * j / n - 1)) for i in range(rows + 1) for j in range(n + 1)]
            top, m = [(x, z, self.b.roof(x, z) + item["h"]) for x, z in at], len(at)
            faces = [(k, k + 1, k + n + 2, k + n + 1) for i in range(rows) for k in range(i * (n + 1), i * (n + 1) + n)]
            faces += [tuple(m + v for v in face[::-1]) for face in faces]
            # Closed round its edge, its underside let into the roof.
            edge = [*range(n + 1), *range(2 * n + 1, m, n + 1), *range(m - 2, m - n - 2, -1), *range(m - 2 * n - 2, 0, -(n + 1))]
            faces += [(b_, a_, m + a_, m + b_) for a_, b_ in zip(edge, edge[1:] + edge[:1])]
            self.put(made("roof sheet", top + [(x, y, z - 0.02) for x, y, z in top], faces, [paint]), True)
            return
        if item.get("y"):
            # Where the roof falls to each height.
            at = lambda y: next((z / 200 for z in range(200, 290) if roof_height(min(z / 200, HALF - 0.002), top) <= y), HALF - 0.01) if roof_height(1.0, top) > y else next((z / 200 for z in range(0, 201) if roof_height(z / 200, top) <= y), 1.0)
            a, b = at(item["y"][1]), at(item["y"][0])
        else:
            a, b = item["z"]
        if b - a < 0.004:
            return
        # One that starts at the middle of the roof is right across it.
        spans = [(-b, b)] if not a else [(-b, -a)] if item.get("near") else [(-b, -a), (a, b)]
        for lo, hi in spans:
            single = bool(item.get("near")) and bool(a)
            if item["kind"] == "plate":
                # Lower, where it would come out ragged: one that crosses a higher one right at the roof's edge, where the roof turns down most, can come out just over it.
                over = max(item["h"], 0.0075)
                self.attempt([lambda d=d: on_roof("roof plate", x0, x1, lo, hi, top, over - d, paint, 0.0045) for d in (0.0, 0.0015, 0.003)], single)
            else:
                foot = min(roof_height(lo, top), roof_height(hi, top)) - 0.04
                a, b = self.free(x0, x1, lo, hi, top + item["h"])
                make = lambda bevel: frustum("roof block", a, b, lo, hi, foot, top + item["h"], item.get("lean", 0.03), paint, bevel=bevel, sides=min(0.06, item.get("lean", 0.03)), ends=item.get("ends"))
                obj = make(0.015)
                if self.b.meets(Shape(obj)):
                    # One that's cut to another has square edges.
                    bpy.data.objects.remove(obj, do_unlink=True)
                    obj = make(0.0)
                self.put(obj, single)

    def wire(self, x0, x1, z, top, up):
        """A cable along the roof, on insulators."""
        p, y = self.p, -z
        self.put(pin("roof wire", (x0, y, top + up), (x1, y, top + up), 0.02, p.black), abs(y) > 0.003)
        # Its insulators at its very ends, as in photos: further in, its ends stood out in the air.
        for x in (x0 + 0.03, x1 - 0.03):
            self.put(insulator(x, y, roof_height(z, top) - 0.02, top + up - 0.012, 0.045, p.insulator), abs(y) > 0.003)

    def raised_pantograph(self, x, top, head):
        """A single-arm pantograph up at the wire: a stout post leaning forward to its knee, and from there a frame
        widening back up to the collector head, whose contact strips are `head` above the rail."""
        p = self.p
        for sx in (-0.55, 0.55):
            for y in (-0.36, 0.36):
                self.put(insulator(x + sx, y, roof_height(y, top) - 0.03, top + 0.14, 0.06, p.insulator))
        self.put(box("pan base", x - 0.75, x + 0.75, -0.44, 0.44, top + 0.14, top + 0.22, p.metal, bevel=0.012))
        rise = head - top
        foot, knee, neck = (x + 0.65, 0.0, top + 0.26), (x - 0.42, 0.0, top + 0.55 * rise), (x + 1.0, head - 0.16)
        parts = [pin("pantograph", foot, knee, 0.065, p.black), pin("pantograph", (foot[0] - 0.55, 0, foot[2]), (knee[0] + 0.12, 0, knee[2] - 0.10), 0.022, p.black),
                 pin("pantograph", (knee[0], -0.17, knee[2]), (knee[0], 0.17, knee[2]), 0.05, p.black), pin("pantograph", (foot[0], -0.34, foot[2]), (foot[0], 0.34, foot[2]), 0.05, p.metal),
                 pin("pantograph", (neck[0], -0.47, neck[1]), (neck[0], 0.47, neck[1]), 0.032, p.black)]
        for s in (-1, 1):
            low, high = (knee[0], s * 0.13, knee[2]), (neck[0], s * 0.45, neck[1])
            parts.append(pin("pantograph", low, high, 0.032, p.black))
            # The frame's cross brace, corner to corner.
            parts.append(pin("pantograph", low, (neck[0], -s * 0.45, neck[1]), 0.011, p.black))
            strip = neck[0] + s * 0.17
            parts.append(box("pantograph", strip - 0.028, strip + 0.028, -0.58, 0.58, head - 0.045, head, p.black, bevel=0.008))
            for y in (-0.36, 0.36):
                parts.append(pin("pantograph", (neck[0], y, neck[1]), (strip, y, head - 0.03), 0.016, p.black))
            # The horns, curving down off each end.
            for side in (-1, 1):
                bend = [(strip, side * 0.56, head - 0.025), (strip, side * 0.74, head - 0.045), (strip, side * 0.87, head - 0.11), (strip, side * 0.92, head - 0.20)]
                parts += [pin("pantograph", a, b, 0.018, p.black) for a, b in zip(bend, bend[1:])]
        self.put(weld("pantograph", parts))

    def pantograph(self, x, top, head_height=None):
        """A single-arm pantograph, lowered unless `head_height` says how far above the roof its head stands."""
        p = self.p
        for sx in (-0.75, 0.75):
            for y in (-0.36, 0.36):
                self.put(insulator(x + sx, y, roof_height(y, top) - 0.03, top + 0.12, 0.055, p.insulator))
        self.put(box("pan base", x - 0.95, x + 0.95, -0.42, 0.42, top + 0.12, top + 0.18, p.metal, bevel=0.012))
        up = FOLDED if head_height is None else head_height
        low, head = (x - 0.6, top + 0.225), (x - 0.31, top + up)
        if head_height is None:
            elbow = (x + 0.3, top + 0.48)
        else:
            # Raised, its elbow goes further back as it opens, about half way up to the head.
            elbow = (x + 0.7, top + 0.225 + 0.48 * (up - 0.225))
        parts = [pin("pantograph", (low[0], -0.36, low[1]), (low[0], 0.36, low[1]), 0.035, p.metal), pin("pantograph", (elbow[0], -0.16, elbow[1]), (elbow[0], 0.16, elbow[1]), 0.034, p.metal), pin("pantograph", (elbow[0], 0, elbow[1]), (head[0], 0, head[1]), 0.022, p.metal)]
        for s in (-1, 1):
            parts.append(box("pantograph", low[0] - 0.06, low[0] + 0.06, s * 0.27, s * 0.34, top + 0.18, low[1], p.metal, bevel=0.006))
            parts.append(pin("pantograph", (low[0], s * 0.3, low[1]), (elbow[0], s * 0.12, elbow[1]), 0.028, p.metal))
            # The two strips that run along the wire, and the horns at their ends.
            parts.append(box("pantograph", head[0] - 0.05 * s - 0.025, head[0] - 0.05 * s + 0.025, -0.85, 0.85, top + up - 0.015, top + up + 0.025, p.black, bevel=0.008))
            parts.append(box("pantograph", head[0] - 0.06, head[0] + 0.06, s * 0.38, s * 0.42, top + up - 0.01, top + up + 0.015, p.metal, bevel=0.004))
            parts.append(box("pantograph", head[0] - 0.074, head[0] + 0.074, s * 0.82, s * 0.852, top + up - 0.013, top + up + 0.023, p.metal, bevel=0.004))
            parts.append(pin("pantograph", (head[0], s * 0.84, top + up + 0.007), (head[0], s * 0.98, top + up - 0.065), 0.012, p.metal))
        parts.append(box("pantograph", head[0] - 0.06, head[0] + 0.06, -0.03, 0.03, top + up - 0.02, top + up + 0.015, p.metal, bevel=0.004))
        self.put(weld("pantograph", parts))


def one_sided(item):
    """Whether something on the roof is on one side of it only."""
    if item["kind"] == "drum":
        return bool(item.get("z"))
    if not item.get("near"):
        return False
    # One placed at a height, or between two places across that are both off the middle.
    return bool(item.get("y")) or isinstance(item.get("z"), list) and item["z"][0] > 0


def build(p, built):
    r = Roof(p, built)
    # The highest first: what's lower is cut to it, and not it to that.
    # And what's on one side only last of all, or that side of the rest would be another shape.
    heights = []
    for k, item in sorted(enumerate(SCENE["roof"]), key=lambda q: (one_sided(q[1]), -q[1].get("top", H["roof"]) - q[1].get("h", 0.17))):
        # Each stands a hair higher than the last: two faces in the same place can't be cut from each other. But not than what's on it.
        if "h" in item:
            on = [h for a, b, at, was, h in heights if a < item["x"] + item.get("w", 0) and b > item["x"] and at == item.get("top") and was > item["h"]]
            h = min([item["h"] + 0.0007 * (k % 6), *(h - 0.0008 for h in on if h - 0.0008 > item["h"] - 0.002)])
            heights.append((item["x"], item["x"] + item.get("w", 0), item.get("top"), item["h"], h))
            item = {**item, "h": h}
        if item.get("w", 0) > 0.02:
            item = {**item, "x": item["x"] + 0.0004 * (k % 7), "w": item["w"] - 0.0009 * (k % 7)}
        top, x0, x1 = item.get("top", H["roof"]), item["x"], item["x"] + item.get("w", 0)
        r.top = top
        if item["kind"] == "cover" and item.get("profile"):
            r.rounded_cover(x0, x1, top, item["profile"], item.get("slots", []), item.get("grilles", []), seams=item.get("seams", []))
        elif item["kind"] == "cover":
            r.cover(x0, x1, top, item["h"], item.get("slots", []), item.get("grilles", []), round_=item.get("round"), seams=item.get("seams", []))
        elif item["kind"] in ("plate", "block", "drum"):
            r.lump(item, top)
        elif item["kind"] == "wire":
            r.wire(x0, x1, item["z"], top, item["h"])
        elif item["kind"] == "pantograph":
            if item.get("tram") and item.get("raised") is not None:
                r.raised_pantograph(x0, top, top + item["raised"])
            else:
                r.pantograph(x0, top, item.get("raised"))
        elif item["kind"] == "dome":
            r.put(sphere("dome", ((x0 + x1) / 2, 0, top - 0.05), 1, p.kit, scale=((x1 - x0) / 2, 0.6, 0.2)))
            for side in (-1, 1):
                r.put(box("grille", x0 + (x1 - x0) * 0.2, x0 + (x1 - x0) * 0.8, side * 0.54, side * 0.57, top - 0.02, top + 0.08, p.black, bevel=0.005))
        elif item["kind"] == "exhaust":
            r.put(box("pod", x0, x1, -0.35, 0.35, top - 0.12, top + 0.22, p.kit, bevel=0.05))
        else:
            r.unit(x0, x1, top, item.get("h", 0.17))
