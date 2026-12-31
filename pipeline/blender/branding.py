"""Logos and wordmarks (pipeline/branding.ts places them): each built from
its SVG's own curves, filled, as a film laid on the train, so it is as
sharp at any size as the artwork is. On a bodyside it follows the side's
tumblehome. On the front it is laid onto whatever is there (the shell, or a
long nose's panel over it) along the face's normal at the artwork's centre,
so its size is measured on the surface: on a raked nose the lettering keeps
its proportions instead of being squashed as a projection along the train
would squash it."""

import collections
import math
import os

import addon_utils
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt, interpolate_bezier

from body import out_at
from common import FEATURES, SCENE, SRC, half_width, leaf_width, leant, per_view, report
from materials import matte, paint
from common import srgb
from shapes import CORNER, apart, caster, first_x, made, within

# How far the artwork stands off what it is laid on: well clear of the paint's own texture.
LIFT = 0.0035
# Curve resolution: segments per Bezier span of the outlines.
RESOLUTION = 24
# Vinyl has no thickness to see: each of its colours is a bare face, only as far off what's under it as keeps the two apart.
FLAT_LIFT, FLAT_STACK = 0.0003, 0.0001
# Each shape stands this much further off than the one drawn before it, as
# the SVG paints them (later over earlier), so a letter on a box is clear
# of the box: on a side, on the front, and on a nose's flank, where each
# bends to the curve in its own facets. And how much of that the film is.
STACK = {"side": 0.001, "front": 0.0006, "flank": 0.0015}
FILM = 0.5
# How far round a lamp's lens there's none, and either side of the middle of a joint.
LAMP_ROOM, JOINT_ROOM = 0.016, 0.006


def artwork(path):
    """The SVG's filled shapes, in the order it draws them: each the closed lines round it, where the straight parts of those end, and its colour."""
    addon_utils.enable("io_curve_svg", default_set=False)
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=path)
    # The importer names its curves Curve, Curve.001, ... in document order.
    curves = sorted((o for o in bpy.data.objects if o not in before and o.type == "CURVE"), key=lambda o: o.name)
    if not curves:
        raise SystemExit(f"branding: nothing to draw in {path}")
    shapes = [(*outlines(o.data, o.matrix_world), o.active_material.diffuse_color[:] if o.active_material else (1, 1, 1, 1)) for o in curves]
    for obj in curves:
        bpy.data.objects.remove(obj, do_unlink=True)
    return shapes


def lettering(text, slant):
    """Figures set in Inter, as `artwork` gives a logo."""
    curve = bpy.data.curves.new("lettering", "FONT")
    curve.body = text
    curve.shear = slant
    path = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "Inter.woff2")
    if os.path.exists(path):
        curve.font = bpy.data.fonts.load(path, check_existing=True)
    obj = bpy.data.objects.new("lettering", curve)
    bpy.context.scene.collection.objects.link(obj)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    drawn = obj.evaluated_get(depsgraph)
    lines, ends = outlines(drawn.to_curve(depsgraph), drawn.matrix_world)
    drawn.to_curve_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    # Its 1 stands on a foot, as no train's does. And a touch heavier than the typeface's regular: vinyl figures are.
    lines, ends = heavier([line for line in lines if not _foot(line)], ends, 0.008)
    lines, crossings = united(lines)
    return [(lines, ends + crossings, (1, 1, 1, 1))]


def _foot(line):
    (x0, x1), (y0, y1) = ((min(c), max(c)) for c in zip(*line))
    return x1 - x0 > 0.2 and y1 - y0 < 0.08 and abs(y0) < 0.005


def united(lines):
    """The closed lines round everything that some closed lines go round, which a typeface's can cross each other and themselves to do; and where they cross."""
    points, loops = [q for line in lines for q in line], []
    for line in lines:
        loops.append(list(range(sum(map(len, loops)), sum(map(len, loops)) + len(line))))
    got, _, three, was, *_ = delaunay_2d_cdt(points, [], loops, 0, 1e-7, True)
    at = np.array([q[:] for q in got])
    x, y = at[np.array(three)].mean(1).T[..., None]
    turns = np.zeros(len(three), int)
    for line in lines:
        a = np.array([q[:] for q in line])
        b = np.roll(a, -1, 0)
        left = (b[:, 0] - a[:, 0]) * (y - a[:, 1]) > (x - a[:, 0]) * (b[:, 1] - a[:, 1])
        turns += ((a[:, 1] <= y) & (b[:, 1] > y) & left).sum(1) - ((b[:, 1] <= y) & (a[:, 1] > y) & ~left).sum(1)
    sides = {(f[i - 1], f[i]) for f, n in zip(three, turns) if n for i in range(3)}
    after = collections.defaultdict(list)
    for a, b in sides:
        if (b, a) not in sides:
            after[a].append(b)
    out = []
    while after:
        line = [next(iter(after))]
        while line[-1] in after:
            line.append(after[line[-1]].pop())
            if not after[line[-2]]:
                del after[line[-2]]
        out.append([got[k] for k in line[:-1]])
    # Without the specks that are left where one turns back on itself.
    big = [line for line in out if abs(sum(a.cross(b) for a, b in zip(line, line[1:] + line[:1]))) > 0.001]
    return big, [q for q, of in zip(got, was) if not of]


def heavier(lines, ends, by):
    """Closed lines, and the ends of their straight parts, all moved out by so much."""
    way = math.copysign(by, sum(a.cross(b) for line in lines for a, b in zip(line, line[1:] + line[:1])))
    out, moved = [], {}
    for line in lines:
        # What's so far into a corner that its two sides meet before it isn't there any more.
        gone = set()
        for i, b in enumerate(line):
            u, v = (b - line[i - 1]).normalized(), (line[(i + 1) % len(line)] - b).normalized()
            if u.cross(v) * way < 0 and u.dot(v) < 0.97:
                for step in (-1, 1):
                    k, left = i + step, by * min(6.0, math.tan(math.acos(max(-1.0, u.dot(v))) / 2))
                    while (left := left - (line[k % len(line)] - line[(k - step) % len(line)]).length) > 0:
                        gone.add(k % len(line))
                        k += step
        line = [q for k, q in enumerate(line) if k not in gone]
        for a, b, c in zip(line[-1:] + line[:-1], line, line[1:] + line[:1]):
            m, n = (Vector((q.y - p.y, p.x - q.x)).normalized() for p, q in ((a, b), (b, c)))
            moved[tuple(b)] = b + (m + n) / max(0.5, 1 + m.dot(n)) * way
        out.append([moved[tuple(q)] for q in line])
    return out, [moved[min(moved, key=lambda p: math.dist(p, q))] for q in ends]


def outlines(curve, matrix):
    """A curve's closed lines, as points in its plane, and those that a straight part of one ends at."""
    out, ends = [], []
    for spline in curve.splines:
        if spline.type == "BEZIER":
            spans = list(zip(spline.bezier_points, [*spline.bezier_points[1:], spline.bezier_points[0]]))
            line = [q for a, b in spans for q in interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, RESOLUTION + 1)[:-1]]
            ends += [q.co for a, b in spans if all((h - a.co).cross(b.co - a.co).length < 1e-4 * (b.co - a.co).length_squared for h in (a.handle_right, b.handle_left)) for q in (a, b)]
        else:
            line = [Vector(q.co[:3]) for q in spline.points]
            ends += line
        out.append([(matrix @ q).to_2d() for q in line])
    return out, [(matrix @ q).to_2d() for q in ends]


def drawn_in(line, finest):
    """A closed line without the points that are within `finest` of where it would be without them (Ramer, Douglas and Peucker)."""
    far = max(range(len(line)), key=lambda i: (line[i] - line[0]).length)

    def some(a, b):
        p, q = line[a], line[b % len(line)]
        off = lambda i: abs((q - p).cross(line[i] - p)) / (q - p).length if (q - p).length > 1e-12 else (line[i] - p).length
        worst = max(range(a + 1, b), key=off, default=None)
        return [p] if worst is None or off(worst) < finest else some(a, worst) + some(worst, b)

    return some(0, far) + some(far, len(line)) if far else []


def meshed(shapes, finest, longest, around=()):
    """Shapes as one flat mesh, centred and 1 unit high, with nothing of them in the rectangles that they go `around`: its points, its triangles and each one's colour, how wide it is, each point's layer: its shape's place over the earlier ones it may overlap; how many pieces there are in the shapes, and how many of them in it; and which of its points are corners of the drawing that a straight line runs to."""
    every = [q for lines, *_ in shapes for line in lines for q in line]
    x0, x1, y0, y1 = (f(q[i] for q in every) for i in (0, 1) for f in (min, max))
    middle, k = Vector((x0 + x1, y0 + y1)) / 2, 1 / (y1 - y0)
    flat, faces, colours, layers, pieces, laid, corners = [], [], [], [], [0, 0], Laid(), []
    for lines, ends, fill in shapes:
        whole = [[(q - middle) * k for q in line] for line in lines]
        lines = [line for line in (drawn_in(line, finest) for line in whole) if len(line) > 2]
        points, loops = [], []
        for line in lines:
            at = len(points)
            points += line
            loops.append(list(range(at, len(points))))
        got, tris, edges = [], [], []
        for a, b, c, d in around if loops else ():
            edges += [(len(points) + i, len(points) + (i + 1) % 4) for i in range(4)]
            points += [Vector(q) for q in ((a, b), (c, b), (c, d), (a, d))]
        if loops:
            got, _, tris, *_ = delaunay_2d_cdt(points, edges, loops, 0, 1e-7, False)
            # Filled where an odd number of its lines goes round, whatever the SVG says.
            at = np.array(got)
            tris = turned_over(at, np.array(tris)[inside_odd(at[np.array(tris)].mean(1), lines)].tolist(), finest / 10)
        three = np.array([[got[v][:] for v in f] for f in tris]).reshape(-1, 3, 2)
        pieces = [a + b for a, b in zip(pieces, counted(whole, three, finest))]
        for rect in around:
            out = ((three.mean(1) < rect[:2]) | (three.mean(1) > rect[2:])).any(1)
            tris, three = [f for f, keep in zip(tris, out) if keep], three[out]
        if not tris:
            continue
        layer = laid.over(three, finest, tuple(fill))
        laid.add(three, np.full(len(three), layer), tuple(fill))
        base = len(flat)
        at = np.array([q[:] for q in got])
        ends = {tuple(round(c, 6) for c in (q - middle) * k) for q in ends}
        corners += [base + int(np.linalg.norm(at - q[:], axis=1).argmin()) for line in whole for q in corners_of(line) if tuple(round(c, 6) for c in q) in ends]
        flat += [tuple(q) for q in got]
        layers += [layer] * len(got)
        mine, was = apart(flat, [tuple(base + v for v in f) for f in tris], finest)
        layers += [layer] * len(was)
        faces += mine
        colours += [tuple(fill)] * len(mine)
    faces, colours = split(flat, faces, colours, layers, longest)
    return flat, faces, colours, (x1 - x0) * k, layers, pieces, corners


def corners_of(line):
    """Where a closed line turns sharply."""
    line = [q for i, q in enumerate(line) if (q - line[i - 1]).length > 1e-7]
    ends = zip(line[-1:] + line[:-1], line, line[1:] + line[:1])
    return [q for p, q, r in ends if (q - p).dot(r - q) < math.cos(CORNER) * (q - p).length * (r - q).length]


class Laid:
    """Triangles that have been laid, which layer each is in, and their colours."""

    def __init__(self):
        self.three, self.layers, self.colours = np.zeros((0, 3, 2)), np.zeros(0, int), []

    def add(self, three, layers, colour=None):
        self.three, self.layers = np.concatenate([self.three, three]), np.concatenate([self.layers, layers])
        self.colours += [colour] * len(three)

    def over(self, three, slack, colour=None):
        """The lowest layer that some more triangles can be laid in: over all of those of another colour that they overlap, and with none that they touch."""
        if not len(self.layers):
            return 0
        lo, hi, layer = self.three.min(1) - slack, self.three.max(1) + slack, 0
        other = np.array([c is None or c != colour for c in self.colours])
        some, touched = np.nonzero(((lo < three.max((0, 1))) & (hi > three.min((0, 1)))).all(1))[0], set()
        for part in np.array_split(some, max(1, math.ceil(len(some) * len(three) / 1e6))):
            i, j = np.nonzero(((lo[part][:, None] < three.max(1)) & (hi[part][:, None] > three.min(1))).all(2))
            by, at = _overlap(self.three[part[i]], three[j]), part[i]
            layer = max([layer, *(self.layers[at[(by > slack) & other[at]]] + 1).tolist()])
            touched |= set(self.layers[at[by > -slack]].tolist())
        return next(k for k in range(layer, layer + len(touched) + 1) if k not in touched)


def _overlap(a, b):
    """How far each of some pairs of triangles overlap, or are apart if it's less than nothing: the least of how far they do seen along a side of either."""
    out = np.full(len(a), np.inf)
    for of in (a, b):
        for k in range(3):
            side = of[:, (k + 1) % 3] - of[:, k]
            across = np.stack([-side[:, 1], side[:, 0]], axis=1) / np.maximum(np.linalg.norm(side, axis=1), 1e-12)[:, None]
            (p, q), (r, t) = (((m * across[:, None]).sum(2).min(1), (m * across[:, None]).sum(2).max(1)) for m in (a, b))
            out = np.minimum(out, np.minimum(q, t) - np.maximum(p, r))
    return out


def inside_odd(points, lines):
    """Which of some places are inside an odd number of some closed lines."""
    return np.logical_xor.reduce([within(points, line) for line in lines])


def turned_over(at, tris, flat):
    """Triangles without those that have no height, which would stand on edge on something curved: what's across the longest side of one goes to its point instead."""
    tris = [tuple(t) for t in tris]
    by = {(t[i - 1], t[i]): k for k, t in enumerate(tris) for i in range(3)}
    for k in range(len(tris)):
        t = tris[k]
        i = max(range(3), key=lambda i: math.dist(at[t[i - 1]], at[t[i]]))
        a, b, p = t[i - 1], t[i], t[(i + 1) % 3]
        other = by.get((b, a))
        (ux, uy), (vx, vy) = at[b] - at[a], at[p] - at[a]
        if other is None or abs(ux * vy - uy * vx) > flat * math.hypot(ux, uy):
            continue
        x = next(v for v in tris[other] if v not in (a, b))
        for side in ((b, a), (a, b)):
            del by[side]
        # It and what's across from it, split the other way.
        tris[k], tris[other] = (b, p, x), (p, a, x)
        for n in (k, other):
            by.update({(tris[n][i - 1], tris[n][i]): n for i in range(3)})
    return tris


def counted(lines, faces, finest):
    """How many of a shape's lines go round a piece of it, not round a hole in it or nothing at all, and how many of those pieces are built."""
    pieces = built = 0
    for line in lines:
        ends = list(zip(line, line[1:] + line[:1]))
        if abs(sum(a.cross(b) for a, b in ends)) < finest * sum((b - a).length for a, b in ends):
            continue
        xs, ys = zip(*(q[:] for q in line))
        u, v = np.meshgrid((np.arange(20) + 0.5) / 20, (np.arange(20) + 0.5) / 20)
        spots = np.stack([min(xs) + u.ravel() * (max(xs) - min(xs)), min(ys) + v.ravel() * (max(ys) - min(ys))], axis=1)
        spots = spots[within(spots, line)]
        spots = spots[inside_odd(spots, lines)]
        if len(spots) < 4:
            continue
        pieces += 1
        a, d, e = faces[:, 0], faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]
        det = d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]
        det = np.where(abs(det) < 1e-15, np.inf, det)
        x, y = (spots[:, None] - a)[..., 0], (spots[:, None] - a)[..., 1]
        s, t = (x * e[:, 1] - y * e[:, 0]) / det, (d[:, 0] * y - d[:, 1] * x) / det
        built += bool(((s > -1e-6) & (t > -1e-6) & (s + t < 1 + 1e-6)).any(1).mean() > 0.9)
    return pieces, built


# Longest triangle edge laid on: in artwork heights, and in metres, so that a shape on a tight curve stays over the one
# drawn before it.
MAX_EDGE = 0.25
EDGE = {"side": 0.06, "front": 0.02, "flank": 0.03}
# How far from the artwork's own curves its edges may be.
FINEST = 0.0001


def split(flat, faces, colours, layers, longest=MAX_EDGE):
    """Triangles cut across their longest edge until every edge is short, so a
    large shape (a sign's panel) follows a curved face rather than cutting
    under it. Adds the new points to `flat` and `layers`."""
    out_f, out_c, mids = [], [], {}

    def middle(p, q):
        key = (min(p, q), max(p, q))
        if key not in mids:
            flat.append(((flat[p][0] + flat[q][0]) / 2, (flat[p][1] + flat[q][1]) / 2))
            layers.append(layers[p])
            mids[key] = len(flat) - 1
        return mids[key]

    for f, c in zip(faces, colours):
        todo = [f] if len(f) == 3 else []
        if len(f) != 3:
            out_f.append(f)
            out_c.append(c)
        while todo:
            i, j, k = todo.pop()
            edges = sorted(((math.dist(flat[p], flat[q]), p, q, r) for p, q, r in ((i, j, k), (j, k, i), (k, i, j))), reverse=True)
            length, p, q, r = edges[0]
            if length <= longest:
                out_f.append((i, j, k))
                out_c.append(c)
                continue
            m = middle(p, q)
            todo += [(p, m, r), (m, q, r)]
    return out_f, out_c


def materials_for(colours, override, vinyl):
    """One paint per fill colour, or the one the placement gives: satin, or matt for a sticker, whose colour a coat's mirroring would wash out."""
    out, index = [], []
    by = {}
    for c in colours:
        key = override or "#%02X%02X%02X" % tuple(round(max(0.0, min(1.0, v)) ** (1 / 2.2) * 255) for v in c[:3])
        if key not in by:
            by[key] = len(out)
            out.append((matte if vinyl else paint)(f"branding {'matt ' if vinyl else ''}{key}", srgb(key)))
        index.append(by[key])
    return out, index


def build():
    places = SCENE.get("branding") or []
    laid, under = [], {}
    for k, b in enumerate(places):
        on, h = b["on"], b["height"]
        shapes = lettering(b["text"], b["slant"]) if b.get("text") else artwork(os.path.join(SRC, b["file"]))
        edge = EDGE[on]
        sticker = "-sticker-" in os.path.basename(b.get("file") or "")
        flat_on = sticker or b.get("flat")
        if on == "side":
            # Shorter where the side curves, so that a shape doesn't cut through what it's on.
            ys = np.linspace(b["at"][1] - h / 2, b["at"][1] + h / 2, 40)
            off = max(abs(half_width(y) - (half_width(y - edge / 2) + half_width(y + edge / 2)) / 2) for y in ys)
            edge *= max(0.25, min(1.0, math.sqrt(0.0003 / max(off, 1e-9))))
        size = FINEST / h, min(MAX_EDGE, edge / h)
        made = meshed(shapes, *size)
        # And where a car's end starts to lean in: there it's all in smaller triangles, and further apart where one shape's on another.
        bent = on == "side" and leans(b["at"][0], made[3] * h)
        stack = STACK[on] * (3 if bent else 1)
        if bent:
            size = FINEST / h, min(size[1], (0.01 if made[3] * h < 0.6 else 0.02) / h)
            made = meshed(shapes, *size)
        around = joints_in(b) if on == "front" else lamps_in(b, made[3]) if on == "side" and len(b["sides"]) == 1 else []
        flat, faces, colours, width, layers, (pieces, built), corners = meshed(shapes, *size, around) if around else made
        if flat_on:
            stack = FLAT_STACK
        mats, index = materials_for(colours, b["color"], sticker)
        t = math.radians(b["rotate"])
        c, s = math.cos(t), math.sin(t)
        cx, cy = b["at"]

        def turned(x, y, flip):
            # Mirrored, it is turned the other way too, so that seen from
            # the far side it is turned as `rotate` says.
            if flip:
                return cx + (-x * c + y * s) * h, cy + (x * s + y * c) * h
            return cx + (x * c - y * s) * h, cy + (x * s + y * c) * h

        lay = {"side": side_at, "flank": flank_at, "front": front_at}[on]
        for side in b["sides"]:
            # Seen from the far side the train runs the other way: the
            # artwork is turned round so it reads, unless it is a mirror image there.
            flip = side == "far" and b["far"] == "reads"
            placed = [turned(x, y, flip) for x, y in flat]
            # It lies over any that's there already.
            three, there = np.array(placed)[np.array(faces)], under.setdefault((on, side), Laid())
            over = there.over(three, 2 * FINEST)
            there.add(three, over + np.array(layers)[np.array(faces)[:, 0]])
            points = lay(b, side, placed)
            if on == "side" and not any(k in b and b[k] for k in ("sign", "sink", "inset", "leaf")):
                points = rested(points, faces, -1 if side == "near" else 1)
            obj = film(f"branding {k} {on if on == 'front' else side}", points, [over + layer for layer in layers], stack, faces, mats, index, FLAT_LIFT if flat_on else LIFT, solid=not flat_on)
            if flat_on:
                obj.visible_shadow = False
            obj["drawn"] = [c for v in corners for c in obj.data.vertices[v].co]
            per_view(obj, b)
            # What reads from left to right on one side isn't what's on the other.
            if len(b["sides"]) == 1 and (on != "front" or abs(cx) > 0.003) or b["far"] == "reads" and not even(flat):
                obj["one side"] = True
            if on == "side":
                laid.append((f"{b['file'] or b['text']} on the {side} side", -1 if side == "near" else 1, [at + way * LIFT for at, way in points]))
        report("branding", f"{b['file'] or b['text']}", built == pieces, f"{built} of its {pieces} pieces on the {' and '.join(b['sides'])} side, {width * h:.3f} x {h:.3f} m")
    if laid:
        showing(laid)


def leans(x, wide):
    """Whether any of a mark so wide is where a car's end starts to lean in."""
    ends = SCENE.get("ends")
    return bool(ends) and any(abs(x - at - way * ends["from"]) < wide / 2 for at, way in ends["at"])


def lamps_in(b, width):
    """Where lamps stand on a side in a mark that's on it, as rectangles in the mark."""
    (cx, cy), h = b["at"], b["height"]
    sign = -1 if b["sides"] == ["far"] and b["far"] == "reads" else 1
    out = []
    for f in FEATURES["fittings"] if not b["rotate"] else ():
        x, y, across, up = sign * (f["x"] - cx) / h, (f["y"] - cy) / h, (f["w"] / 2 + LAMP_ROOM) / h, (f["h"] / 2 + LAMP_ROOM) / h
        if f["kind"] == "lamp" and abs(x) < width / 2 + across and abs(y) < 0.5 + up:
            out.append((x - across, y - up, x + across, y + up))
    return out


def joints_in(b):
    """Where the joints of a gangway's door are in a mark that's on it, as rectangles in the mark."""
    face = FEATURES["face"]
    if not (face and face.get("gangway") and face.get("gangwayFrame")) or b["rotate"]:
        return []
    (cz, cy), h, across, up = b["at"], b["height"], *zip(*face["gangway"])
    middles = (min(across) + (max(across) - min(across)) * f for f in face["gangwayFrame"]["seams"])
    return [((cz - z - JOINT_ROOM) / h, (min(up) - cy) / h, (cz - z + JOINT_ROOM) / h, (max(up) - cy) / h) for z in middles if min(across) < cz < max(across)]


def rested(points, faces, sgn):
    """A side's artwork, with any piece of it that's all over something let into the side lying on that."""
    piece = list(range(len(points)))

    def of(i):
        while piece[i] != i:
            piece[i] = piece[piece[i]]
            i = piece[i]
        return i

    for f in faces:
        for a, b in zip(f, f[1:]):
            piece[of(a)] = of(b)
    gap = {}
    for i, (at, _) in enumerate(points):
        behind = abs(at.y) - out_at(at.x, at.z, sgn, True)
        gap[of(i)] = min(gap.get(of(i), behind), behind)
    return [(at - way * gap[of(i)], way) if gap[of(i)] > 0.004 else (at, way) for i, (at, way) in enumerate(points)]


def even(flat):
    """Whether artwork is the same the other way round."""
    cells = {(round(x * 25), round(y * 25)) for x, y in flat}
    return all(any((round(-x * 25) + i, round(y * 25) + j) in cells for i in (-1, 0, 1) for j in (-1, 0, 1)) for x, y in flat)


def film(name, points, layers, stack, faces, mats, index, lift=LIFT, solid=True):
    """Artwork as a solid: its face, its back, and a wall round the edge of every shape; or its face alone. Each of its points is a place on the train and which way is out from there."""
    out = [at + way * (lift + layer * stack) for (at, way), layer in zip(points, layers)]
    if not solid:
        return made(name, out, faces, mats, index)
    back = [at - way * stack * FILM for at, (_, way) in zip(out, points)]
    n = len(out)
    sides = collections.Counter(tuple(sorted(e)) for f in faces for e in zip(f, f[1:] + f[:1]))
    walls = [((a, b, n + b, n + a), m) for f, m in zip(faces, index) for a, b in zip(f, f[1:] + f[:1]) if sides[tuple(sorted((a, b)))] == 1]
    return made(name, out + back, [*faces, *(tuple(n + v for v in reversed(f)) for f in faces), *(w for w, _ in walls)], mats, [*index, *index, *(m for _, m in walls)])


def side_at(b, side, points):
    """Where artwork's points are on a side: on the bodyside, on glass or a door that stands in from it, or on a sign that stands out."""
    sgn = -1 if side == "near" else 1

    def out(x, y):
        if "sign" in b:
            return b["sign"]
        if b.get("leaf"):
            return leaf_width(y)
        return out_at(x, y, sgn, True) if b.get("sink") else leant(x, y, half_width(y)) - (b.get("inset") or 0)

    return [(Vector((x, sgn * out(x, y), y)), Vector((0.0, sgn, 0.0))) for x, y in points]


def showing(laid):
    """Checks that what's laid on the sides stands clear of the body as built, so that it shows."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(bpy.data.objects[car["mesh"]], depsgraph) for car in SCENE["cars"]]
    sunk = []
    for name, sgn, verts in laid:
        some = verts[:: max(1, len(verts) // 80)]
        hits = [(v, tree.ray_cast(Vector((v.x, sgn * 3.0, v.z)), Vector((0.0, -sgn, 0.0)), 3.0)[0]) for v in some for tree in trees]
        under = {tuple(v) for v, loc in hits if loc is not None and abs(loc.y) > abs(v.y)}
        if under:
            sunk.append(f"{name}: {len(under)} of {len(some)} points")
    report("branding", "marks on the sides show", not sunk, "; ".join(sunk) or f"{len(laid)} stand clear of the body")


def flank_at(b, side, points):
    """Where artwork's points are on the nose's flank: each is placed in the side view and dropped onto the curved surface from that side."""
    reach, sgn = max(x for x, _ in points) + 1.0, -1 if side == "near" else 1
    cast = caster(lambda o: first_x(o) < reach)
    out, missed = [], 0
    for x, y in points:
        got = cast(Vector((x, sgn * 3.0, y)), Vector((0.0, -sgn, 0.0)))
        missed += not got
        at, way = got or (Vector((x, sgn * half_width(y), y)), Vector((0.0, sgn, 0.0)))
        out.append((at, way if way.y * sgn > 0 else -way))
    report("branding", f"{b['file'] or b['text']} on the {side} flank", missed == 0, f"{len(out) - missed} of {len(out)} points laid on the nose")
    return out


def front_at(b, side, points):
    """Where artwork's points are on the front: its plane is the face's tangent plane where
    its centre lands (seen head-on, the near side, negative Y, is on the
    right), and each point is dropped onto the surface along that normal."""
    cast = caster(lambda o: first_x(o) < 6.0, past=0.05)
    cz, cy = b["at"]
    hit = cast(Vector((-5.0, cz, cy)), Vector((1.0, 0.0, 0.0)))
    if not hit:
        raise ValueError(f"{b['file'] or b['text']}: there's nothing on the front at [{cz:.3f}, {cy:.3f}]")
    centre, n = hit
    if n.x > 0:
        n = -n
    # Level, whichever way the face turns there; and up the face in a plane straight along the train, so that
    # seen head-on its uprights are upright even where the face both leans back and turns aside (the 720's
    # number, at the corner of a raked face, had leant like italics).
    across = Vector((0.0, 0.0, 1.0)).cross(n).normalized()
    up = Vector((n.z, 0.0, -n.x)).normalized()
    if up.z < 0:
        up = -up
    out, missed = [], 0
    for x, y in points:
        # In metres from the centre, turned as placed.
        flat = centre + across * (x - cz) + up * (y - cy)
        got = cast(flat + n * 0.5, -n)
        missed += not got
        at, way = got or (flat, n)
        out.append((at, way if way.dot(n) > 0 else -way))
    if b.get("behind"):
        # Behind the glass, in the cab: a destination display, a flat panel standing upright however the glass leans.
        n, up = Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))
        across = up.cross(n)
        back = centre - n * b["behind"]
        out, missed = [(back + across * (x - cz) + up * (y - cy), n) for x, y in points], 0
    report("branding", f"{b['file'] or b['text']} on the front", missed == 0,
           f"{len(out) - missed} of {len(out)} points laid on the front, centre at x {centre.x:.3f}, face normal {tuple(round(v, 2) for v in n)}")
    return out
