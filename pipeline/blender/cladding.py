"""What a long nose wears over its paint: its glass, the dark round that, its panel
and its lines (pipeline/decals.ts). It's all one skin laid over the body's, in the
material of whatever's on top at each place, so that every edge is where it's drawn
and there's nothing under anything else. The joints in it are gaps, and the body's
cut under them."""

import math
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from mathutils.kdtree import KDTree

from common import SRC, report
from shapes import apart, loosened, made, moved, spaced, within

# How far off the body the skin's back is, and its face.
BACK, FACE = 0.0008, 0.0015
# How far apart its points are.
PITCH = 0.024
# How deep a joint goes into the body.
JOINT_DEPTH = 0.003
# How much the body turns between two of its faces for there to be a ridge there, and how far from how it faces it's shaded where there's a crease.
RIDGE, CREASE = math.radians(3), math.radians(18)


class Surface:
    """The nose's unwrapped surface, as drawn and as built: `tree` is the skin of the body, which is all triangles."""

    def __init__(self, grid, body, tree):
        self.tree, self.low, self.step = tree, np.array([grid["s0"], grid["y0"]]), np.array([grid["ds"], grid["dy"]])
        co, normals = np.zeros(len(body.vertices) * 3), np.zeros(len(body.loops) * 3)
        body.vertices.foreach_get("co", co)
        body.corner_normals.foreach_get("vector", normals)
        three = np.array([t.vertices[:] for t in body.polygons])
        self.faces, self.normals = co.reshape(-1, 3)[three], normals.reshape(-1, 3, 3)
        at = np.fromfile(os.path.join(SRC, "decals.bin"), dtype=np.float32).reshape(grid["ny"], grid["ns"], 2).astype(float)
        up = np.repeat(self.low[1] + self.step[1] * np.arange(grid["ny"])[:, None], grid["ns"], axis=1)
        self.points = np.dstack([at, up])
        across, upward = np.gradient(self.points, axis=1), np.gradient(self.points, axis=0)
        out = np.cross(across, upward)
        # Out is ahead, and away from the train's middle.
        out *= np.where(out[..., 1] * np.sign(self.points[..., 1]) - out[..., 0] < 0, -1, 1)[..., None]
        self.out = out / np.linalg.norm(out, axis=2, keepdims=True)
        # How high each row of it is, and how far up the nose's middle that is.
        middle = self.points[:, int(round(-self.low[0] / self.step[0]))]
        self.rows, self.far = middle[:, 2], np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))])
        self.missed = 0

    def _between(self, table, q):
        """A table's value at places between its own."""
        at = np.clip((q - self.low) / self.step, 0, np.array(table.shape[1::-1]) - 1.001)
        i, j = at.astype(int).T
        a, b = (at - np.floor(at)).T[..., None]
        return (table[j, i] * (1 - a) + table[j, i + 1] * a) * (1 - b) + (table[j + 1, i] * (1 - a) + table[j + 1, i + 1] * a) * b

    def unrolled(self, q):
        """Places [s, y] with how far up the nose's middle they are instead of how high: what's near on its chin or its crown is near there too."""
        q = np.asarray(q, float)
        return np.stack([q[:, 0], np.interp(q[:, 1], self.rows, self.far)], axis=1)

    def rolled(self, q):
        """The same, the other way round."""
        q = np.asarray(q, float)
        return np.stack([q[:, 0], np.interp(q[:, 1], self.far, self.rows)], axis=1)

    def drawn(self, q):
        """Where places [s, y] are on the train as it's drawn."""
        return self._between(self.points, np.asarray(q, float))

    def close(self, line):
        """A closed line with points put in wherever two of it are further apart on the train than they should be."""
        at = self.drawn(line)
        far = np.linalg.norm(np.roll(at, -1, 0) - at, axis=1)
        out = []
        for (a, b), n in zip(zip(line, line[1:] + line[:1]), np.ceil(far / (1.5 * PITCH)).astype(int).tolist()):
            out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(max(1, n))]
        return out

    def spread(self, lo, hi):
        """Places all over a part of it, as far apart on the train as they should be."""
        out = []
        for s in np.arange(lo[0], hi[0], PITCH):
            y = np.arange(lo[1], hi[1], self.step[1] / 4)
            at = self.drawn(np.stack([np.full(len(y), s), y], axis=1))
            along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(at, axis=0), axis=1))])
            out += [(float(s), float(v)) for v in np.interp(np.arange(0, along[-1], PITCH), along, y)]
        return np.array(out)

    def lay(self, q):
        """Where places [s, y] are on the body as it's built, which way is out from each, and how the body's shaded there."""
        q = np.asarray(q, float)
        drawn, out = self._between(self.points, q), self._between(self.out, q)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        built, on = [], []
        for at, way in zip(drawn, out):
            at, way = Vector(at), Vector(way)
            hit, _, face, _ = self.tree.ray_cast(at + way * 0.05, -way, 0.1)
            if hit is None:
                self.missed += 1
                hit, _, face, _ = self.tree.find_nearest(at)
            built.append(hit)
            on.append(face)
        built, corners = np.array(built), self.faces[on]
        # How much of each corner of the face it's on there is in it.
        cross = [np.cross(corners[:, (k + 1) % 3] - built, corners[:, (k + 2) % 3] - built) for k in range(3)]
        whole = sum(cross)
        share = np.stack([(c * whole).sum(1) for c in cross], axis=1) / np.maximum((whole**2).sum(1), 1e-20)[:, None]
        shade = (self.normals[on] * np.clip(share, 0, 1)[..., None]).sum(1)
        return built, out, shade / np.maximum(np.linalg.norm(shade, axis=1, keepdims=True), 1e-12)

    def flat(self, at):
        """Where places on the train are on the unwrapped surface, or nan where they're above it or below."""
        s = np.full(len(at), np.nan)
        j = (at[:, 2] - self.low[1]) / self.step[1]
        for k in np.nonzero((j >= 0) & (j < len(self.points) - 1))[0]:
            i, b = int(j[k]), j[k] % 1
            row = (self.points[i] * (1 - b) + self.points[i + 1] * b)[:, :2]
            way = row[1:] - row[:-1]
            t = np.clip(((at[k, :2] - row[:-1]) * way).sum(1) / np.maximum((way**2).sum(1), 1e-12), 0, 1)
            far = ((row[:-1] + way * t[:, None] - at[k, :2]) ** 2).sum(1)
            n = far.argmin()
            if far[n] < 0.02**2:
                s[k] = self.low[0] + (n + t[n]) * self.step[0]
        return np.stack([s, at[:, 2]], axis=1)


def build(spec, p, body, tree, cutters):
    """Builds a nose's skin, and what cuts its joints into the body."""
    surface = Surface(spec["surface"], body, tree)
    if spec["rise"]:
        # No corner of what stands proud is too tight for the ramp round it.
        spec = {**spec, "rise": {**spec["rise"], "outline": loosened(spec["rise"]["outline"], 1.2 * spec["rise"]["ramp"])}}
    skin(surface, *flat(spec, surface, body), spec, p)
    for k, joint in enumerate(spec["joints"]):
        if joint.get("bead"):
            bead(f"nose bead{k}", surface, joint, p.named(f"paint:{joint['bead']}"))
        else:
            cut_joint(f"nose joint{k}", surface, joint, joint.get("width") or spec["joint"], joint.get("depth") or JOINT_DEPTH, p.seam, cutters)
    report("surface", "a nose's skin laid on the body", not surface.missed, f"{surface.missed} of its points found no body under them")


def closed_joint(joint, width):
    """The middle of a joint that goes all the way round, with no corner too tight for it."""
    return spaced(loosened(joint["line"], 0.75 * width), PITCH)


def strip(line, width, swell=None):
    """The two sides of a line so wide (or swelling to `swell` half way along), with no points nearer each other than that."""
    kept = [line[0]]
    for q in line[1:-1]:
        if min(math.dist(q, kept[-1]), math.dist(q, line[-1])) > width:
            kept.append(q)
    line, sides = [*kept, line[-1]], ([], [])
    along = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(line, line[1:])])])
    widths = width + ((swell or width) - width) * np.sin(math.pi * along / (along[-1] or 1)) ** 2
    for i, ((x, y), width) in enumerate(zip(line, widths.tolist())):
        a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        d = math.dist(a, b) or 1
        nx, ny = -(b[1] - a[1]) / d * width / 2, (b[0] - a[0]) / d * width / 2
        sides[0].append((x + nx, y + ny))
        sides[1].append((x - nx, y - ny))
    return sides


def flat(spec, surface, body):
    """The skin before it's laid: its points, its triangles, and which area each is of."""
    # The lines that bound it, and what's inside each: one of the areas, or what's left out of it, or nothing at all.
    lines, areas, left_out, nothing, joints = [], {}, {}, set(), []
    for k, area in enumerate(spec["areas"]):
        areas[k] = len(lines)
        lines.append(area["outer"])
        if area.get("inner"):
            left_out[k] = len(lines)
            lines.append(area["inner"])
    for hole in spec["holes"]:
        nothing.add(len(lines))
        lines.append(hole)
    for joint in spec["joints"]:
        if joint.get("bead"):
            continue
        wide = joint.get("width") or spec["joint"]
        if joint["closed"]:
            joints.append((len(lines), len(lines) + 1))
            lines += [moved(closed_joint(joint, wide), d * wide / 2) for d in (1, -1)]
        else:
            joints.append((len(lines), None))
            left, right = strip(joint["line"], wide, joint.get("swell"))
            lines.append(left + right[::-1])
    lines = [surface.close(spaced(line, PITCH, 0.0002, 0.004)) for line in lines]
    lines = [line if _area(line) > 0 else line[::-1] for line in lines]
    points, creases = [q for line in lines for q in line], []
    if spec["rise"]:
        # And they follow the ramp round a panel that stands proud.
        ramps = [(spec["rise"]["outline"], -1), *((hole, 1) for hole in spec["holes"])]
        for line in (moved(spaced(line, PITCH, 0.0002, 0.004), way * k * spec["rise"]["ramp"]) for line, way in ramps for k in np.linspace(1 / 10, 1, 10)):
            creases += [(len(points) + i, len(points) + (i + 1) % len(line)) for i in range(len(line))]
            points += line
    # Its edges follow the body's ridges, or they'd come through it.
    at, ridges = _ridges(body, surface.points[..., 0].max())
    drawn, (lo, hi) = surface.flat(at), (f(np.array(points), axis=0) for f in (np.min, np.max))
    ok = np.isfinite(drawn[:, 0]) & (drawn > lo - 0.02).all(1) & (drawn < hi + 0.02).all(1)
    # But for those that all but touch another: it's a sliver between them that'd fold when it's laid.
    runs = ridges[ok[ridges].all(1)]
    start, way = drawn[runs[:, 0]], drawn[runs[:, 1]] - drawn[runs[:, 0]]
    # Only the runs whose box a place is in or by can be that near it: measuring to them all takes seconds.
    lo_run, hi_run = np.minimum(start, start + way) - 0.002, np.maximum(start, start + way) + 0.002
    for k in np.nonzero(ok)[0]:
        near = np.nonzero(((drawn[k] >= lo_run) & (drawn[k] <= hi_run)).all(1) & (runs != k).all(1))[0]
        t = np.clip(((drawn[k] - start[near]) * way[near]).sum(1) / np.maximum((way[near] ** 2).sum(1), 1e-12), 0, 1)
        ok[k] = not (np.linalg.norm(drawn[k] - start[near] - t[:, None] * way[near], axis=1) < 0.001).any()
    number = len(points) + np.cumsum(ok) - 1
    points += map(tuple, drawn[ok].tolist())
    creases += [(int(number[a]), int(number[b])) for a, b in ridges if ok[a] and ok[b]]
    points += _within([lines[k] for k in areas.values()], points, surface)
    ends = np.cumsum([0, *map(len, lines)])
    got, _, triangles, *_ = delaunay_2d_cdt([Vector(q) for q in surface.unrolled(points)], creases, [list(range(a, b)) for a, b in zip(ends, ends[1:])], 0, 1e-4, False)
    middles = surface.rolled(np.array(got)[np.array(triangles)].mean(1))
    got = surface.rolled([tuple(q) for q in got])
    inside = {None: np.zeros(len(middles), bool), **{k: within(middles, line) for k, line in enumerate(lines)}}
    top = np.full(len(triangles), -1)
    for k, line in areas.items():
        top[inside[line] & ~inside[left_out.get(k)]] = k
    for line in nothing:
        top[inside[line]] = -1
    for a, b in joints:
        top[inside[a] & ~inside[b]] = -1
    # There's nothing of it outside a straight edge but triangles with no height.
    three, at = np.array(triangles), np.array(got)[np.array(triangles)]
    long = np.linalg.norm(np.roll(at, -1, 1) - at, axis=2)
    (ax, ay), (bx, by) = (at[:, k].T - at[:, 0].T for k in (1, 2))
    flat_ = np.abs(ax * by - ay * bx) < 2e-5 * long.max(1)
    edges = np.sort(np.stack([three, np.roll(three, -1, 1)], axis=2), axis=2)
    for _ in range(9):
        there, count = np.unique(edges[top >= 0].reshape(-1, 2), axis=0, return_counts=True)
        alone = {tuple(e) for e in there[count == 1].tolist()}
        gone = [t for t in np.nonzero(flat_ & (top >= 0))[0] if tuple(edges[t, long[t].argmax()].tolist()) in alone]
        top[gone] = -1
        if not gone:
            break
    faces, of = [tuple(triangles[i]) for i in np.nonzero(top >= 0)[0]], top[top >= 0].tolist()
    got = [tuple(q) for q in got]
    faces, _ = apart(got, faces, 0.0002)
    # It's at least as big as the biggest of what's drawn, less the lamps.
    biggest, size = max(abs(_area(area["outer"])) - abs(_area(area.get("inner") or [])) for area in spec["areas"]), sum(abs(_area([got[v] for v in f])) for f in faces)
    report("surface", "a nose's skin", size > 0.8 * biggest, f"{size:.2f} square metres of it, and {biggest:.2f} of one of its areas")
    return np.array(got), faces, of


def _area(line):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(line, line[1:] + line[:1])) / 2


def _inside(line, q):
    """Which of some places are inside a closed line."""
    x, y = q.T
    hit = np.zeros(len(q), bool)
    for (ax, ay), (bx, by) in zip(line, line[1:] + line[:1]):
        if ay != by:
            hit ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return hit


def _within(lines, points, surface):
    """Places inside closed lines, evenly over them and clear of some points."""
    near = KDTree(len(points))
    for k, at in enumerate(surface.drawn(points)):
        near.insert(at, k)
    near.balance()
    every = np.array([q for line in lines for q in line])
    q = surface.spread(every.min(0), every.max(0))
    held = np.zeros(len(q), bool)
    for line in lines:
        held |= _inside(line, q)
    q = q[held]
    return [tuple(v) for v, at in zip(q.tolist(), surface.drawn(q)) if near.find(at)[2] > 0.5 * PITCH]


def _risen(spec, q):
    """How far a panel that stands proud lifts each of some places: from nothing at its edge, or at a lamp's, to all of it."""
    if not spec["rise"]:
        return np.zeros(len(q))
    outline, by, ramp = spec["rise"]["outline"], spec["rise"]["by"], spec["rise"]["ramp"]
    edge = np.full(len(q), np.inf)
    for line in (outline, *spec["holes"]):
        a = np.array(line)
        d = np.roll(a, -1, 0) - a
        for start, way in zip(a, d):
            # A place further than the ramp from it is lifted all the way whatever its distance: only those near need it.
            near = np.nonzero(((q >= np.minimum(start, start + way) - ramp - 0.001) & (q <= np.maximum(start, start + way) + ramp + 0.001)).all(1))[0]
            t = np.clip((q[near] - start) @ way / max(way @ way, 1e-12), 0, 1)
            edge[near] = np.minimum(edge[near], np.linalg.norm(q[near] - start - t[:, None] * way, axis=1))
    t = np.clip(edge / ramp, 0, 1) * _inside(outline, q)
    return by * t * t * (3 - 2 * t)


def _ridges(body, far):
    """The ridges between a mesh's faces, nearer the front than `far`: the places they run between, and which each does."""
    body.calc_loop_triangles()
    co, t, way = np.zeros(len(body.vertices) * 3, np.float32), np.zeros(len(body.loop_triangles) * 3, np.int32), np.zeros(len(body.loop_triangles) * 3, np.float32)
    body.vertices.foreach_get("co", co)
    body.loop_triangles.foreach_get("vertices", t)
    body.loop_triangles.foreach_get("normal", way)
    co, t, way = co.reshape(-1, 3).astype(float), t.reshape(-1, 3), way.reshape(-1, 3)
    near = (co[t][:, :, 0] < far).all(1)
    t, way = t[near], way[near]
    edges = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    order = np.lexsort((edges[:, 1], edges[:, 0]))
    edges, of = edges[order], np.tile(np.arange(len(t)), 3)[order]
    i = np.nonzero((edges[1:] == edges[:-1]).all(1))[0]
    i = i[(way[of[i]] * way[of[i + 1]]).sum(1) < math.cos(RIDGE)]
    used, ends = np.unique(edges[i], return_inverse=True)
    return co[used], ends.reshape(-1, 2)


def skin(surface, points, faces, of, spec, p):
    """The skin as a solid: its face, its back on the body, and a wall round its edges. It's shaded as the body is under it, so that what's reflected in them runs on from one to the other, but for the edge of what stands proud of it and what's at a crease in it."""
    used = np.unique(np.array(faces))
    number = {int(v): i for i, v in enumerate(used)}
    q = points[used]
    at, out, shade = surface.lay(q)
    risen = _risen(spec, q)
    face = at + out * (FACE + risen)[:, None]
    verts = np.concatenate([face, at + out * BACK])
    n = len(q)
    f = np.array([[number[v] for v in t] for t in faces])
    normal = np.cross(face[f[:, 1]] - face[f[:, 0]], face[f[:, 2]] - face[f[:, 0]])
    if (normal * out[f].mean(1)).sum() < 0:
        f, normal = f[:, ::-1], -normal
    facing = normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    bent = (np.ptp(risen[f], axis=1) > 1e-5) | ((shade[f] * facing[:, None]).sum(2) < math.cos(CREASE)).any(1)
    own = _own_normals(f, normal, facing, np.nonzero(bent)[0])

    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    _, first, count = np.unique(np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True)
    rim = first[count == 1]
    walls = [(int(b), int(a), int(a) + n, int(b) + n) for a, b in edges[rim]]
    of = np.array(of)
    me = bpy.data.meshes.new("nose skin")
    me.from_pydata(verts.tolist(), [], [*map(tuple, f.tolist()), *map(tuple, (f[:, ::-1] + n).tolist()), *walls])
    for area in spec["areas"]:
        me.materials.append(p.named(area["material"]))
    me.polygons.foreach_set("material_index", np.concatenate([of, of, np.tile(of, 3)[rim]]).astype(np.int32))
    me.shade_smooth()
    flat_ = np.zeros(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("normal", flat_)
    shown = shade[f]
    shown[bent] = own
    corners = [shown.reshape(-1, 3), -shade[f[:, ::-1]].reshape(-1, 3), np.repeat(flat_.reshape(-1, 3)[2 * len(f) :], 4, axis=0)]
    me.normals_split_custom_set(np.concatenate(corners).tolist())
    obj = bpy.data.objects.new("nose skin", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _own_normals(f, normal, facing, some):
    """How the corners of some of a mesh's faces are shaded by the mesh alone: each as the faces round it are that don't turn far from its own."""
    around = {}
    wanted = set(f[some].ravel().tolist())
    for t, corners in enumerate(f.tolist()):
        for v in corners:
            if v in wanted:
                around.setdefault(v, []).append(t)
    out = np.zeros((len(some), 3, 3))
    for i, t in enumerate(some.tolist()):
        for k, v in enumerate(f[t].tolist()):
            near = np.array(around[v])
            out[i, k] = normal[near[facing[near] @ facing[t] > math.cos(CREASE)]].sum(0)
    return out / np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-12)


def bead(name, surface, joint, material):
    """A rounded edge standing half out of the skin along a line."""
    at, out, _ = surface.lay(joint["line"])
    along = np.gradient(at, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, out)
    r, turns, n = joint["width"] / 2, 8, len(at)
    loops = [at + out * FACE + r * (math.cos(a) * side + math.sin(a) * out) for a in np.linspace(0, 2 * math.pi, turns, endpoint=False)]
    faces = [(k * n + i, k * n + i + 1, (k + 1) % turns * n + i + 1, (k + 1) % turns * n + i) for k in range(turns) for i in range(n - 1)]
    made(name, np.concatenate(loops).tolist(), faces, [material])


def cut_joint(name, surface, joint, width, depth, material, cutters):
    """What cuts a joint into the body."""
    line = closed_joint(joint, width) if joint["closed"] else joint["line"]
    sides = [moved(line, width / 2), moved(line, -width / 2)] if joint["closed"] else strip(line, width, joint.get("swell"))
    (a, out_a, _), (b, out_b, _) = (surface.lay(side) for side in sides)
    loops = [a + out_a * 0.02, a - out_a * depth, b - out_b * depth, b + out_b * 0.02]
    n = len(a)
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) % 4 * n + (i + 1) % n, (k + 1) % 4 * n + i) for k in range(4) for i in range(n if joint["closed"] else n - 1)]
    if not joint["closed"]:
        faces += [(0, n, 2 * n, 3 * n), (4 * n - 1, 3 * n - 1, 2 * n - 1, n - 1)]
    obj = made(name, np.concatenate(loops).tolist(), faces, [material])
    obj.modifiers.clear()
    obj.hide_render, obj.display_type = True, "WIRE"
    cutters.objects.link(obj)
