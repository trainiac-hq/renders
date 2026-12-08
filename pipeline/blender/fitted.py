"""Parts fitted together. They're drawn straight through each other, and real ones
can't be: so what of one is inside another is cut away, which nobody sees."""

import copy
import functools
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from shapes import CORNER
from solid import distinct, evened, straightened, pieces

# How far apart two fitted parts are: too little to see, and more than rounding moves them. The others are for trying again.
GAP, *GAPS = 0.0004, 0.0006, 0.0009, 0.0013, 0.0018
# How far a part is moved that only just goes into the body.
NUDGES = 0.0008, 0.0014, 0.002, 0.003, 0.004
# One that goes no further than this into another is made that much shorter instead of being cut.
SLIGHT = 0.0025
# What's left of a part that's smaller than this (cubic metres) goes, and what's finer than this of what's left.
CRUMB, FINE = 3e-8, 0.00002


class Solid:
    """An object's mesh where it stands."""

    def __init__(self, obj, me):
        me.calc_loop_triangles()
        v, t = np.zeros(len(me.vertices) * 3), np.zeros(len(me.loop_triangles) * 3, np.int64)
        me.vertices.foreach_get("co", v)
        me.loop_triangles.foreach_get("vertices", t)
        turn = np.array(obj.matrix_world)
        self.obj, self.v, self.t = obj, v.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3], t.reshape(-1, 3)
        if np.linalg.det(turn[:3, :3]) < 0:
            self.t = self.t[:, ::-1]
        self.lo, self.hi = self.v.min(0), self.v.max(0)

    @functools.cached_property
    def plain(self):
        """It before its edges were rounded, which makes a cleaner cut."""
        return Solid(self.obj, self.obj["plain"]) if "plain" in self.obj else self

    @functools.cached_property
    def tree(self):
        return BVHTree.FromPolygons(self.v.tolist(), self.t.tolist())

    @functools.cached_property
    def volume(self):
        a, b, c = self.v[self.t[:, 0]], self.v[self.t[:, 1]], self.v[self.t[:, 2]]
        return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)

    @functools.cached_property
    def closed(self):
        edges = np.concatenate([self.t[:, [0, 1]], self.t[:, [1, 2]], self.t[:, [2, 0]]])
        _, count = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
        return bool((count == 2).all()) and self.volume > 0

    def moved(self, way, by):
        """It so far one way."""
        other = copy.copy(self)
        other.__dict__.pop("tree", None)
        other.__dict__.pop("spots", None)
        other.v = self.v + np.array(way) * by
        other.lo, other.hi = other.v.min(0), other.v.max(0)
        return other

    def near(self, other):
        return bool((self.lo - GAP <= other.hi).all() and (other.lo - GAP <= self.hi).all())

    def holds(self, place):
        """Whether a place is inside it."""
        at, way, crossed = Vector(place), Vector((0.5773, 0.5211, 0.6286)).normalized(), 0
        while crossed < 64 and (hit := self.tree.ray_cast(at, way)[0]) is not None:
            crossed, at = crossed + 1, hit + way * 1e-5
        return crossed % 2 == 1

    @functools.cached_property
    def spots(self):
        """A corner of each of its pieces, or one of all of it if it's as big as a car."""
        if len(self.t) > 20000:
            return self.v[:1]
        lab = pieces(len(self.v), self.t)
        first = np.unique(lab[self.t[:, 0]], return_index=True)[1] if len(self.t) else []
        return self.v[self.t[first, 0]] if len(first) else self.v[:1]

    def meets(self, other):
        """Whether the two go into each other: where they cross, or where any piece of one is all inside the other."""
        return self.near(other) and bool(self.tree.overlap(other.tree) or any(other.holds(q) for q in self.spots) or any(self.holds(q) for q in other.spots))

    def swollen(self, name, gap=GAP, material=None):
        """An object to cut others with: this, and a little more all round. What it cuts is of its material, or another."""
        a, b, c = self.v[self.t[:, 0]], self.v[self.t[:, 1]], self.v[self.t[:, 2]]
        face = np.cross(b - a, c - a)
        face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-15)
        out = np.zeros_like(self.v)
        for k in range(3):
            p, q, r = (self.v[self.t[:, (k + i) % 3]] for i in range(3))
            d, e = q - p, r - p
            angle = np.arccos(np.clip((d * e).sum(1) / np.maximum(np.linalg.norm(d, axis=1) * np.linalg.norm(e, axis=1), 1e-15), -1, 1))
            np.add.at(out, self.t[:, k], face * angle[:, None])
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-15)
        least = np.ones(len(self.v))
        for k in range(3):
            np.minimum.at(least, self.t[:, k], (out[self.t[:, k]] * face).sum(1))
        me = bpy.data.meshes.new(name)
        me.from_pydata((self.v + out * (gap / np.maximum(least, 0.35))[:, None]).tolist(), [], self.t.tolist())
        for m in [material] if material else self.obj.data.materials:
            me.materials.append(m)
        obj = bpy.data.objects.new(name, me)
        obj.hide_render, obj.display_type = True, "WIRE"
        return obj


def solids(objects):
    """Objects as they'd be rendered."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    out = []
    for obj in objects:
        seen = obj.evaluated_get(depsgraph)
        me = seen.to_mesh()
        if len(me.polygons):
            out.append(Solid(obj, me))
        seen.to_mesh_clear()
    return out


def nudged(parts, bodies):
    """Moves each of some parts that only just goes into a body out of it."""
    bpy.context.view_layer.update()
    for s in solids(parts):
        for body in bodies:
            if not s.near(body) or not s.meets(body):
                continue
            out = 1 if s.lo[1] + s.hi[1] > 0 else -1
            for way in ((0, 0, -1), (0, out, 0), (-1, 0, 0)):
                by = next((by for by in NUDGES if not s.moved(way, by).meets(body)), None)
                if by:
                    s.obj.location += Vector(way) * by
                    break


def drawn_in(parts, others):
    """Makes each part that only just goes into another a little shorter: if it were cut to that, its rounded edges would be too, all along."""
    bpy.context.view_layer.update()
    mine = sorted(solids(parts), key=lambda s: -s.volume)
    if not mine:
        return
    lo, hi = np.min([s.lo for s in mine], axis=0), np.max([s.hi for s in mine], axis=0)
    there = solids(o for o in others if _reaches(o, lo, hi))
    for k, s in enumerate(mine):
        for t in (*there, *mine[:k]):
            both = np.minimum(s.hi, t.hi) - np.maximum(s.lo, t.lo)
            axis = int(both.argmin())
            by, long = both[axis] + GAP + 0.0001, s.hi[axis] - s.lo[axis]
            # At its end, and not where something thin goes through it.
            at_end = t.hi[axis] >= s.hi[axis] or t.lo[axis] <= s.lo[axis]
            if -GAP < both[axis] < SLIGHT and at_end and long > 3 * by and s.meets(t):
                fixed = s.lo[axis] if s.hi[axis] < t.hi[axis] else s.hi[axis]
                less = lambda q: fixed + (q - fixed) * (1 - by / long)
                turn = s.obj.matrix_world
                for me in {s.obj.data, s.obj.get("plain") or s.obj.data}:
                    for v in me.vertices:
                        at = turn @ v.co
                        at[axis] = less(at[axis])
                        v.co = turn.inverted() @ at
                    me.update()
                s.v[:, axis] = less(s.v[:, axis])
                s.lo, s.hi = s.v.min(0), s.v.max(0)
                for key in ("tree", "volume", "closed", "plain", "spots"):
                    s.__dict__.pop(key, None)


def fit(parts, others):
    """Fits parts to what's there already, and to each other: of two that meet, the smaller loses what's inside the bigger. Gives back those with anything left."""
    bpy.context.view_layer.update()
    for obj in parts:
        distinct(obj.data)
    mine = sorted(solids(parts), key=lambda s: -s.volume)
    if not mine:
        return []
    lo, hi = np.min([s.lo for s in mine], axis=0), np.max([s.hi for s in mine], axis=0)
    there = [s for s in solids(o for o in others if _reaches(o, lo, hi)) if s.closed]
    todo = {s: against for k, s in enumerate(mine) if s.closed and (against := [t for t in (*there, *mine[:k]) if t.closed and s.meets(t)])}
    gone = []
    for gap in (GAP, *GAPS):
        cutters = {t: carver(t, gap) for t in {t for against in todo.values() for t in against}}
        for obj in cutters.values():
            bpy.context.scene.collection.objects.link(obj)
        cuts = {s: [s.obj.modifiers.new("fitted", "BOOLEAN") for _ in against] for s, against in todo.items()}
        for s, mods in cuts.items():
            for mod, t in zip(mods, todo[s]):
                mod.operation, mod.object, mod.solver = "DIFFERENCE", cutters[t], "MANIFOLD"
        # What isn't sound is cut again, a hair further off: a cut can leave slivers.
        done = baked([s.obj for s in todo], None if gap == GAPS[-1] else sound)
        gone += [obj for obj, left in done.items() if not left]
        todo = {s: against for s, against in todo.items() if s.obj not in done}
        for s in todo:
            for mod in cuts[s]:
                s.obj.modifiers.remove(mod)
        for obj in cutters.values():
            bpy.data.objects.remove(obj, do_unlink=True)
        if not todo:
            break
    kept = [s.obj for s in mine if s.obj not in gone]
    for obj in gone:
        bpy.data.objects.remove(obj, do_unlink=True)
    return kept


def carver(t, gap):
    """What others are cut back from a part by: it, a little bigger all round; or, where that would go through itself, all the room it takes up."""
    obj = t.plain.swollen("fitted", gap)
    if sound(obj.data):
        return obj
    bm = bmesh.new()
    for q in t.v:
        bm.verts.new(q)
    bmesh.ops.convex_hull(bm, input=bm.verts, use_existing_faces=False)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new("room")
    bm.to_mesh(me)
    bm.free()
    room = copy.copy(t)
    for key in ("tree", "volume", "closed", "plain", "spots"):
        room.__dict__.pop(key, None)
    me.calc_loop_triangles()
    v, f = np.zeros(len(me.vertices) * 3), np.zeros(len(me.loop_triangles) * 3, np.int64)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", f)
    room.v, room.t = v.reshape(-1, 3), f.reshape(-1, 3)
    bpy.data.meshes.remove(me)
    # Not for what's hollow or bent, which takes up much less room than that.
    if not 0 < room.volume < 1.35 * t.volume:
        return obj
    other = room.swollen("fitted", gap)
    if not sound(other.data):
        bpy.data.objects.remove(other, do_unlink=True)
        return obj
    bpy.data.objects.remove(obj, do_unlink=True)
    return other


def _reaches(obj, lo, hi):
    """Whether an object may be within a space."""
    if obj.type != "MESH" or obj.hide_render:
        return False
    box = np.array([obj.matrix_world @ Vector(c) for c in obj.bound_box])
    return bool((box.min(0) <= hi).all() and (box.max(0) >= lo).all())


def baked(objects, good=None):
    """Makes what's been done to objects all that they are, without crumbs, if that's `good`. Says of which it was, and whether anything's left of each."""
    from body import mended

    depsgraph = bpy.context.evaluated_depsgraph_get()
    done = [(obj, bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), depsgraph=depsgraph)) for obj in objects]
    out = {}
    for obj, me in done:
        me = whole(mended(divided(mended(me, FINE)))) if len(me.polygons) else me
        if good and len(me.polygons) and not good(me):
            bpy.data.meshes.remove(me)
            continue
        out[obj] = bool(len(me.polygons))
        if not out[obj]:
            continue
        for name in ("custom_normal", "sharp_edge", "sharp_face"):
            if name in me.attributes:
                me.attributes.remove(me.attributes[name])
        obj.modifiers.clear()
        obj.data = me
        straightened(evened(obj, CORNER))
    return out


def sound(me):
    """Whether a mesh of triangles is closed, and doesn't go through itself, to the hundredth of a millimetre."""
    me.calc_loop_triangles()
    v, t = np.zeros(len(me.vertices) * 3), np.zeros(len(me.loop_triangles) * 3, np.int64)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", t)
    _, first, number = np.unique(np.round(v.reshape(-1, 3), 5), axis=0, return_index=True, return_inverse=True)
    v, t = v.reshape(-1, 3)[first], number.ravel()[t].reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    edges = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    if (np.unique(edges, axis=0, return_counts=True)[1] != 2).any():
        return False
    tree, corners = BVHTree.FromPolygons(v.tolist(), t.tolist()), [set(f) for f in t.tolist()]
    return all(i >= j or corners[i] & corners[j] for i, j in tree.overlap(tree))


def tidied(obj):
    """A part that's been put together from others, without what that leaves where two of their corners are all but in the same place."""
    from body import mended

    obj.modifiers.clear()
    obj.data = mended(obj.data.copy(), FINE)
    return evened(obj, CORNER)


def divided(me, flat=0.1):
    """A mesh with each of its flat faces divided into triangles as well shaped as they can be: a cut leaves slivers. Those within so many degrees of each other are one, if that's any."""
    bm = bmesh.new()
    bm.from_mesh(me)
    if flat:
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(flat), use_dissolve_boundaries=False, verts=bm.verts, edges=bm.edges, delimit={"MATERIAL"})
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    return me


def whole(me):
    """A mesh without those of its pieces that are too small to be a part of anything."""
    me.calc_loop_triangles()
    v, t = np.zeros(len(me.vertices) * 3), np.zeros(len(me.loop_triangles) * 3, np.int64)
    of = np.zeros(len(me.loop_triangles), np.int64)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", t)
    me.loop_triangles.foreach_get("polygon_index", of)
    v, t = v.reshape(-1, 3), t.reshape(-1, 3)
    piece = np.arange(len(v))
    while True:
        low = piece[t].min(1)
        new = piece.copy()
        for k in range(3):
            np.minimum.at(new, t[:, k], low)
        new = new[new]
        if (new == piece).all():
            break
        piece = new
    a, b, c = v[t[:, 0]] - v[0], v[t[:, 1]] - v[0], v[t[:, 2]] - v[0]
    size = np.zeros(len(v))
    np.add.at(size, piece[t[:, 0]], np.einsum("ij,ij->i", a, np.cross(b, c)) / 6)
    small = size[piece[t[:, 0]]] < CRUMB
    if not small.any():
        return me
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.unique(of[small]).tolist()], context="FACES")
    bm.to_mesh(me)
    bm.free()
    return me
