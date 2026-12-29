"""A recess in the front (model/types.ts Face.recess): a floor with a curve of
its own, and round it a flare to a sharp edge on the front's surface.

It's cut into the shell before anything else, so that lamps, wipers and the rest
are placed on the recessed front."""

import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from mathutils.interpolate import poly_3d_calc

import body
import materials
from common import report, srgb
from shapes import moved, rounded, spaced, within

# The sheet seen through a banded pane stays this close behind it: the cab's lining runs not far further back and would cross it.
BACKING = 0.006
# Between cross-sections round the outline, and the points down the flare of each.
ALONG, FLARE = 0.005, 12
# How far the outline is eased along itself (m).
EASE = 0.02
# Between the floor's points.
FLOOR = 0.02


class Skin:
    """The front as it was, to stand places on."""

    def __init__(self, car):
        me = body.WHOLE[body.SCENE["cars"][car]["mesh"]]
        self.faces = body.Faces(me)
        self.tree = BVHTree.FromPolygons(self.faces.points.tolist(), [self.faces.corner[a : a + n].tolist() for a, n in zip(self.faces.start, self.faces.count)])

    def normal(self, at):
        at, flat, under, _ = self.tree.find_nearest(at)
        f = self.faces
        ring = range(f.start[under], f.start[under] + f.count[under])
        weights = poly_3d_calc([Vector(f.points[f.corner[k]]) for k in ring], at)
        return Vector(np.dot(weights, f.normals[ring.start : ring.stop])).normalized()

    def on(self, q):
        return Vector((body.face_x(*q), *q))


def smooth_round(at, values, total):
    """Station values eased round a closed line, without overshooting any of them."""
    order = np.argsort(at)
    x, v = np.array(at)[order], np.array(values, float)[order]
    n = len(x)
    x = np.concatenate([x - total, x, x + total])
    v = np.concatenate([v] * 3)
    rise = np.diff(v, axis=0) / np.diff(x).reshape(-1, *[1] * (v.ndim - 1))
    a, b = rise[:-1], rise[1:]
    slope = np.zeros_like(v)
    slope[1:-1] = np.where(a * b > 0, 2 * a * b / np.where(a + b == 0, 1, a + b), 0)

    def value(s):
        i = int(np.searchsorted(x, s, "right")) - 1
        i = min(max(i, n - 1), 2 * n)
        h = x[i + 1] - x[i]
        t = (s - x[i]) / h
        return (2 * t**3 - 3 * t**2 + 1) * v[i] + (t**3 - 2 * t**2 + t) * h * slope[i] + (-2 * t**3 + 3 * t**2) * v[i + 1] + (t**3 - t**2) * h * slope[i + 1]

    return value


def eased(values, sigma):
    """Samples evenly spaced round a closed line, each averaged with its neighbours, `sigma` samples either way."""
    k = np.arange(-int(3 * sigma), int(3 * sigma) + 1)
    weight = np.exp(-((k / sigma) ** 2) / 2)
    return sum(w * np.roll(values, i, 0) for i, w in zip(k, weight)) / weight.sum()


def curve(points):
    """One smooth closed curve through the outline's places, sampled every `ALONG`: the floor, the sharp edge, the gap and the border all come off it, so they can't disagree."""
    p = np.array(points, float)

    def even(line):
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0, append=line[:1]), axis=1))])
        closed = np.concatenate([line, line[:1]])
        u = np.arange(int(round(s[-1] / ALONG))) * s[-1] / round(s[-1] / ALONG)
        return np.stack([np.interp(u, s, closed[:, i]) for i in (0, 1)], axis=1)

    dense = []
    for i in range(len(p)):
        a, b, c, d = (p[(i + k) % len(p)] for k in (-1, 0, 1, 2))
        t1 = np.linalg.norm(b - a) ** 0.5
        t2 = t1 + np.linalg.norm(c - b) ** 0.5
        t3 = t2 + np.linalg.norm(d - c) ** 0.5
        for t in np.linspace(t1, t2, 24, endpoint=False):
            a1 = a + (b - a) * t / t1
            a2 = b + (c - b) * (t - t1) / (t2 - t1)
            a3 = c + (d - c) * (t - t2) / (t3 - t2)
            b1 = a1 + (a2 - a1) * t / t2
            b2 = a2 + (a3 - a2) * (t - t1) / (t3 - t1)
            dense.append(b1 + (b2 - b1) * (t - t1) / (t2 - t1))
    return [Vector(q) for q in even(eased(even(np.array(dense)), EASE / ALONG))]


def offset(line, by):
    """A closed line `by` inside a smooth anticlockwise one, without the loops a tighter curve than that would leave."""
    a = np.array(line)
    run = np.roll(a, -1, 0) - np.roll(a, 1, 0)
    run /= np.linalg.norm(run, axis=1)[:, None]
    q = a + by * np.stack([-run[:, 1], run[:, 0]], axis=1)
    near = np.sqrt(((q[:, None] - a[None]) ** 2).sum(2)).min(1)
    return [Vector(v) for v in q[near > by - 0.0005]]


def sweep(line, s, given, corner, beside=None):
    """Where each cross-section round the outline points, how far out of it the sharp edge is and how wide the flare is from there. `beside` gives the half-width of what stands on the front beside the straight inner side, which the edge there follows."""
    n = len(line)
    out = [Vector((r.y, -r.x)).normalized() for r in (line[(i + 1) % n] - line[i - 1] for i in range(n))]
    said = [given(s[i]) for i in range(n)]
    ways = [(out[i], float(said[i][0]), float(said[i][1])) for i in range(n)]
    edges = [line[i] + out[i] * ways[i][1] for i in range(n)]
    feet = [edges[i] - out[i] * ways[i][2] for i in range(n)]
    if beside:
        edges = [Vector((beside(line[i].y), edges[i].y)) if out[i].x < -0.999 else e for i, e in enumerate(edges)]
    if corner:
        i, j = (min(range(n), key=lambda k: (line[k] - Vector(corner[end])).length) for end in ("from", "to"))
        run = [(i + k) % n for k in range((j - i) % n + 1)]
        apex, lead = Vector(corner["apex"]), corner["lead"]
        if beside:
            apex.x = beside(apex.y)
        start, end = (line[k] + out[k] * ways[k][1] for k in (i, j))
        if beside:
            end.x = beside(end.y)
        c1 = start + (start - (line[i - 3] + out[i - 3] * ways[i - 3][1])).normalized() * lead
        low = apex.y - lead
        over = Vector((beside(low) if beside else end.x, low))
        rise = [start * (1 - t) ** 3 + c1 * 3 * t * (1 - t) ** 2 + apex * 3 * t**2 * (1 - t) + over * t**3 for t in np.linspace(0, 1, 60)]
        fall = [Vector((beside(y) if beside else end.x, y)) for y in np.linspace(low, end.y, 40)]
        # The floor's own corner points up into the turn's top, so no section crosses the edge.
        turn = max(run, key=lambda k: line[k].y - line[k].x)
        way = lambda k: (s[k] - s[i]) % s[-1]
        half = max(range(len(rise)), key=lambda a: rise[a].y - rise[a].x)
        rise, fall = rise[: half + 1], rise[half:] + fall[1:]
        for k in run:
            past = way(k) > way(turn)
            path, f = (fall, (way(k) - way(turn)) / (way(j) - way(turn))) if past else (rise, way(k) / way(turn))
            along = np.concatenate([[0], np.cumsum([(b - a).length for a, b in zip(path, path[1:])])])
            edges[k] = Vector(tuple(float(np.interp(f * along[-1], along, [q[c] for q in path])) for c in (0, 1)))
    return out, edges, feet


def clipped(line, foot):
    """A closed line, what's below `foot` cut off it."""
    out = []
    for a, b in zip(line, line[1:] + line[:1]):
        if a[1] >= foot:
            out.append(a)
        if (a[1] >= foot) != (b[1] >= foot):
            out.append(a.lerp(b, (foot - a[1]) / (b[1] - a[1])))
    return [Vector(q[:2]) for q in spaced(out, ALONG * 2, 0.0001, ALONG / 2)]


def triangles(outer, holes=()):
    """The inside of a closed line but for its holes: the places, which start with the lines' own, and the triangles."""
    loops, points = [], []
    for line in (outer, *holes):
        loops.append(list(range(len(points), len(points) + len(line))))
        points += [Vector(q[:2]) for q in line]
    z, y = np.array(points).T
    grid = np.stack(np.meshgrid(np.arange(z.min(), z.max(), FLOOR), np.arange(y.min(), y.max(), FLOOR)), axis=2).reshape(-1, 2)
    keep = within(grid, moved(outer, -FLOOR / 3))
    for hole in holes:
        keep &= ~within(grid, moved(hole, FLOOR / 3))
    got, _, three, *_ = delaunay_2d_cdt([*points, *(Vector(q) for q in grid[keep])], [], loops, 2, 1e-7, False)
    return got, [list(f) for f in three]


class Solid:
    """The cutter being built: places shared by their position, and each face's material and the normals it's to be shaded with."""

    def __init__(self):
        self.verts, self.faces, self.mats, self.normals, self.number = [], [], [], [], {}

    def vert(self, at):
        key = tuple(round(c, 6) for c in at)
        if key not in self.number:
            self.number[key] = len(self.verts)
            self.verts.append(Vector(at))
        return self.number[key]

    def face(self, corners, mat, normals=None):
        ids, kept = [], []
        for i, at in enumerate(corners):
            v = self.vert(at)
            if v not in ids:
                ids.append(v)
                kept.append(i)
        if len(ids) > 2:
            self.faces.append(ids)
            self.mats.append(mat)
            self.normals.append([normals[i] for i in kept] if normals else None)


def cut(spec, p, shell, car, collection, pane, backed, swell=None):
    """Sets the recess into each side of a front, and lays the dim cab behind its pane, which is `backed` with black round its edge."""
    skin = Skin(car)
    paint = spec["paint"]
    mats = [p.named(f"paint:{paint['red']}"), p.named(f"paint:{paint['grey']}"), p.rubber, pane, backed]
    red, grey, black, glass, banded = range(5)
    outline = [Vector(q) for q in spec["outline"]]
    line = curve(outline if body.signed_area(outline) > 0 else outline[::-1])
    n = len(line)
    s = np.concatenate([[0], np.cumsum([(line[(i + 1) % n] - line[i]).length for i in range(n)])])
    stations = spec["stations"]
    at = [s[min(range(n), key=lambda i: (line[i] - Vector(q["at"])).length)] for q in stations]
    given = smooth_round(at, [[q["w"], q["red"]] for q in stations], s[-1])
    gap, deep, sill = spec["gap"], spec["gapDepth"], spec["paneFoot"]

    beside = None
    if swell:
        high, half = np.array(swell["sides"])[:, :2].T
        beside = lambda y: float(np.interp(y, high, half))
    outward, edge_line, feet = sweep(line, s, given, spec.get("corner"), beside)
    # Where the edge has turned off the floor's own outline, its own direction says which way is off it.
    turned = set()
    if spec.get("corner"):
        first, last = (min(range(n), key=lambda k: (line[k] - Vector(spec["corner"][end])).length) for end in ("from", "to"))
        turned = {(first + k) % n for k in range((last - first) % n + 1)}
    for i, to in zip(*untangled(edge_line)):
        edge_line[i] = to
    for i, to in zip(*untangled(feet)):
        feet[i] = to

    glass_curve = spec["floor"]
    heights, behind_at, drawn = np.array(glass_curve["rows"]).T

    def floor_x(q):
        swept = glass_curve["by"] * max(abs(q[0]) - glass_curve["from"], 0.0) ** glass_curve["power"]
        return float(np.interp(q[1], heights, behind_at) + np.interp(q[1], heights, drawn) * swept)

    def on_floor(q, sunk=0.0):
        return Vector((floor_x(q) + sunk, q[0], q[1]))

    def facing_of(q):
        dz = (floor_x((q[0] + 0.005, q[1])) - floor_x((q[0] - 0.005, q[1]))) / 0.01
        dy = (floor_x((q[0], q[1] + 0.005)) - floor_x((q[0], q[1] - 0.005))) / 0.01
        return Vector((-1.0, dz, dy)).normalized()

    solid = Solid()
    glass_at, rims, behind_edge = [], [], []
    for side in (1, -1):
        mirror = lambda v: Vector((side * v.x, v.y))
        rim_at = [mirror(q) for q in feet]

        rings = []
        for i in range(n):
            edge = mirror(edge_line[i])
            top, foot_at = skin.on(edge), on_floor(rim_at[i])
            behind_edge.append(top.x - foot_at.x)
            facing = Vector((-1.0, *(-mirror(outward[i])))).normalized()
            rings.append([(top.lerp(foot_at, k), facing) for k in np.linspace(0, 1, FLARE + 1)])
        edges = [mirror(q) for q in edge_line]
        rows = len(rings[0])

        shading = []
        for i in range(n):
            row = []
            for j in range(rows):
                round_it = rings[(i + 1) % n][j][0] - rings[i - 1][j][0]
                if round_it.length < ALONG / 5:
                    # At the square corner the sections share their edge, so the foot says which way the face turns.
                    round_it = rings[(i + 1) % n][-1][0] - rings[i - 1][-1][0]
                across = rings[i][min(j + 1, rows - 1)][0] - rings[i][max(j - 1, 0)][0]
                face = across.cross(round_it).normalized()
                row.append(face if face.dot(rings[i][j][1]) > 0 else -face)
            shading.append(row)
        for i in range(n):
            k = (i + 1) % n
            for j in range(rows - 1):
                solid.face([rings[i][j][0], rings[k][j][0], rings[k][j + 1][0], rings[i][j + 1][0]], red, [shading[i][j], shading[k][j], shading[k][j + 1], shading[i][j + 1]])
        rim = []
        for i, (ring, edge) in enumerate(zip(rings, edges)):
            # Just past a sharp edge, or the normal there may be the one below it.
            on_face = beside and abs(edge.x) < abs(beside(edge.y)) + 0.002
            at = Vector((edge.x - math.copysign(0.003, edge.x) if on_face else edge.x, edge.y))
            if i in turned:
                along = edges[(i + 1) % n] - edges[i - 1]
                at = edge + Vector((along.y, -along.x)).normalized() * side * 0.006
            rim.append((ring[0][0], skin.normal(skin.on(at))))
        rims.append([q for i, q in enumerate(rim) if (q[0] - rim[i - 1][0]).length > 1e-5])
        normals = [[normal for _, normal in ring] for ring in rings]
        rings = [[at for at, _ in ring] for ring in rings]

        rim = [ring[-1] for ring in rings]
        own = {(round(a.x, 6), round(a.y, 6)): rim[i] for i, a in enumerate(rim_at)}

        def down(q, sunk=0.0):
            """The bottom of the gap."""
            return on_floor(q, deep)

        def lying(q, sunk=0.0, on=on_floor):
            # At the rim the flare's own foot, in the floor's own shading: the corner between them is a hard one.
            foot_at = own.get((round(q[0], 6), round(q[1], 6)))
            return foot_at if foot_at and not sunk else on(q, sunk), facing_of(q)

        def inset(by, above, radius):
            inner_line = [mirror(q) for q in offset(feet, by)]
            return [Vector(q[:2]) for q in spaced(rounded(clipped(inner_line, above), radius), ALONG * 2, 0.0001, ALONG / 2)]

        ledge = inset(0.001, sill - gap, spec["paneRadius"] + gap)
        glazed = inset(gap, sill, spec["paneRadius"])

        def floor(outer, holes, mat, on=on_floor):
            places, three = triangles(outer, holes)
            stand = [lying(q, on=on) for q in places]
            for f in three:
                # Above the pane's foot there's no floor beside the pane, only the flare's own foot.
                paint_here = red if mat == grey and sum(places[v][1] for v in f) / 3 > sill + 0.02 else mat
                solid.face([stand[v][0] for v in f], paint_here, [stand[v][1] for v in f])

        def wall(line, on=on_floor):
            for a, b in zip(line, line[1:] + line[:1]):
                solid.face([on(a), on(b), down(b), down(a)], black)

        floor(rim_at, [ledge], grey)
        floor(ledge, [glazed], black, on=down)
        band = spec.get("band")
        if band:
            # One flat pane: the band is what's printed on its inside, so it mirrors as the clear does.
            clear = inset(gap + band["width"], sill + band.get("foot", band["width"]), 0.02)
            floor(clear, [], glass, on=on_floor)
            floor(glazed, [clear], banded, on=on_floor)
            behind(band, side, clear, on_floor, collection)
        else:
            floor(glazed, [], glass, on=on_floor)
        wall(ledge)
        wall(glazed)

        glass_at += [(q, on_floor) for q in triangles(moved(glazed, -0.02))[0]]

    set_into(shell, skin, rims, solid, mats, red)

    me = shell.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [f.vertices[:] for f in me.polygons])
    hits = [tree.ray_cast(Vector((-3.0, *q)), Vector((1.0, 0.0, 0.0)))[2] for q, _ in glass_at]
    over = sum(f is None or me.materials[me.polygons[f].material_index] not in (pane, backed) for f in hits)
    proud = spec.get("proud", 0.002)
    report("body", "the sharp edge stands ahead of the flare's foot", max(behind_edge) < proud, f"{sum(v >= proud for v in behind_edge)} of {len(behind_edge)} sections run back from it, by up to {max(behind_edge) * 1000:.0f} mm")
    report("body", "nothing of the front is left over the recessed pane", not over, f"{over} of {len(hits)} places on it show something else")


def untangled(ends, reach=60):
    """Where a closed line runs back over itself at a tight turn, which of its places to move and where to: the crossing, so the loop between is gone."""
    line = [Vector(p) for p in ends]
    n, moved_to = len(line), {}
    for i in range(n):
        for gap_ in range(reach, 1, -1):
            a, b, c, d = (line[k % n] for k in (i, i + 1, i + gap_, i + gap_ + 1))
            r, s = b - a, d - c
            turn = r.cross(s)
            if abs(turn) < 1e-14:
                continue
            u, v = (c - a).cross(s) / turn, (c - a).cross(r) / turn
            if 0 <= u <= 1 and 0 <= v <= 1:
                for k in range(i + 1, i + gap_ + 1):
                    line[k % n] = moved_to[k % n] = a + r * u
                break
    return list(moved_to), list(moved_to.values())


def set_into(shell, skin, rims, solid, mats, red):
    """Sets the recesses into the shell without cutting it: the faces inside and by each rim come out, what's left is joined to the rim, and the recess's own faces are joined on inside it."""
    me = shell.data
    co = body.column(me.vertices, "co", np.float32, 3).astype(float)
    bm = body.bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    fills = []
    for side, rim in zip((1, -1), rims):
        line = [Vector((p.y, p.z)) for p, _ in rim]
        a = np.array(line)
        ab = np.roll(a, -1, axis=0) - a
        near = np.nonzero((co[:, 0] < 0.95) & (side * co[:, 1] > 0) & (co[:, 2] > a[:, 1].min() - 0.05) & (co[:, 2] < a[:, 1].max() + 0.05))[0]
        p = co[near][:, 1:]
        s = np.clip(((p[:, None] - a) * ab).sum(2) / np.maximum((ab**2).sum(1), 1e-12), 0, 1)
        out = within(p, line) | (np.linalg.norm(p[:, None] - a - s[..., None] * ab, axis=2).min(1) < 0.008)
        taken = {f for i in near[out] for f in bm.verts[i].link_faces}
        while True:
            edge = [e for f in taken for e in f.edges if sum(g in taken for g in e.link_faces) == 1]
            by = {}
            for e in edge:
                a_, b_ = e.verts
                for v, w in ((a_, b_), (b_, a_)):
                    by.setdefault(v, []).append(w)
            pinched = [v for v, ws in by.items() if len(ws) != 2]
            if pinched:
                taken |= {f for v in pinched for f in v.link_faces}
                continue
            loops = []
            left = set(by)
            while left:
                loop, at = [], next(iter(left))
                while at is not None:
                    loop.append(at)
                    left.remove(at)
                    at = next((w for w in by[at] if w in left), None)
                loops.append(loop)
            loops.sort(key=len, reverse=True)
            # A few slivers left standing inside the hole, as at a sharp tip over creased faces, go too.
            if len(loops) == 1 or len(loops[1]) > 40:
                break
            taken |= {f for v in loops[1] for f in v.link_faces}
        if len(loops) != 1:
            raise ValueError(f"recess: the hole for it has {len(loops)} edges, not one")
        fills.append((taken, [v.co.copy() for v in loops[0]], line, rim))
    body.bmesh.ops.delete(bm, geom=[f for taken, *_ in fills for f in taken], context="FACES")
    for m in mats:
        me.materials.append(m)
    first = len(me.materials) - len(mats)
    number = {tuple(round(c, 5) for c in v.co): v for v in bm.verts if v.is_boundary}
    shaded = {}

    def join(corners, material, normals, smooth=True):
        vs = []
        for at in corners:
            key = tuple(round(c, 5) for c in at)
            if key not in number:
                number[key] = bm.verts.new(at)
            vs.append(number[key])
        kept = [i for i, v in enumerate(vs) if v not in vs[:i]]
        if len(kept) < 3 or bm.faces.get([vs[i] for i in kept]):
            return
        face = bm.faces.new([vs[i] for i in kept])
        face.material_index, face.smooth = material, smooth
        if normals:
            for i in kept:
                shaded[face, vs[i]] = normals[i]

    for _, hole, line, rim in fills:
        places = [Vector((q.y, q.z)) for q in hole] + line
        loops = [list(range(len(hole))), list(range(len(hole), len(places)))]
        got, _, three, *_ = delaunay_2d_cdt(places, [], loops, 2, 1e-7, False)
        given = [*hole, *(q for q, _ in rim)]
        facing = [*(skin.normal(q) for q in hole), *(n for _, n in rim)]
        at = [min(range(len(places)), key=lambda i: (places[i] - q).length_squared) for q in got]
        for f in three:
            corners = [given[at[i]] for i in f]
            join(corners, 0, [facing[at[i]] for i in f])
    for face, material, normals in zip(solid.faces, solid.mats, solid.normals):
        join([solid.verts[v] for v in face], first + material, normals)
    body.bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()
    bm.faces.index_update()
    given = {(face.index, v.index): Vector(n) for (face, v), n in shaded.items() if face.is_valid}
    bm.to_mesh(me)
    bm.free()
    normals = [c.vector.copy() for c in me.corner_normals]
    for poly in me.polygons:
        for loop in poly.loop_indices:
            n = given.get((poly.index, me.loops[loop].vertex_index))
            if n is not None:
                normals[loop] = n if n.dot(poly.normal) > 0 else -n
    me.normals_split_custom_set([tuple(v) for v in normals])
    report("body", "the shell is closed round the recess", body.closed(shell), "it has an edge that isn't between two faces")


def behind(band, side, clear, stood, collection):
    """What's seen through the pane."""
    places, three = triangles(clear)
    material = materials.emissive(f"behind{side}", srgb(band["color"]), band["glow"])
    body.link(body.mesh_from(f"pane behind{side}", [stood(q, BACKING) for q in places], [tuple(f) for f in three], [material]), collection)
