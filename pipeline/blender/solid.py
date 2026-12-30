"""Parts as solids: those that are welded or bolted together made one, one cut to
end where it meets another, a sheet given its thickness, and flat faces shaded flat.

A part can't go through another one, and nothing holds one that doesn't touch
another. So what's fixed for good is welded (a wheel to its axle, a bracket to its
frame), and what isn't is fitted: it stops at the face of what it stands on."""

import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# An edge that turns more than this is a corner, and less is a curve.
CORNER = math.radians(21)


def evened(obj, corner=CORNER):
    """Shades what's round as round and what's flat as flat, whatever its edges are eased by. Gives it back."""
    if obj.type == "MESH":
        obj.data.shade_smooth()
        obj.data.set_sharp_from_angle(angle=corner)
        weighted(obj)
    return obj


def weighted(obj):
    """Leans each corner's shading to the bigger of the faces that meet there. Gives it back."""
    if "even" not in obj.modifiers:
        even = obj.modifiers.new("even", "WEIGHTED_NORMAL")
        even.mode, even.weight, even.keep_sharp = "FACE_AREA", 100, True
    return obj


def straightened(obj):
    """Shades as flat each face that would be shaded as if it faced another way: beside a cut, where strips of a rounded edge end. Gives it back."""
    bench, layer = _bench()
    bench.objects.link(obj)
    for _ in range(4):
        layer.update()
        seen = obj.evaluated_get(layer.depsgraph)
        me = seen.to_mesh()
        faces, size = np.empty(len(me.polygons) * 3), np.empty(len(me.polygons))
        corners, of = np.empty(len(me.loops) * 3), np.empty(len(me.polygons), np.int64)
        me.polygons.foreach_get("normal", faces)
        me.polygons.foreach_get("area", size)
        me.polygons.foreach_get("loop_total", of)
        me.corner_normals.foreach_get("vector", corners)
        seen.to_mesh_clear()
        face = np.repeat(np.arange(len(of)), of)
        turned = (corners.reshape(-1, 3) * faces.reshape(-1, 3)[face]).sum(1) < math.cos(math.radians(20.5))
        wrong = np.unique(face[turned & (size[face] > 1e-4)])
        if not len(wrong):
            break
        sharp = obj.data.attributes.get("sharp_edge") or obj.data.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        for k in wrong:
            poly = obj.data.polygons[k]
            for loop in poly.loop_indices:
                sharp.data[obj.data.loops[loop].edge_index].value = True
        obj.data.update()
    bench.objects.unlink(obj)
    return obj


def _bench():
    """A scene with nothing in it to put things together in: in the train's own, every step would wait for all the rest of it."""
    scene = bpy.data.scenes.get("bench") or bpy.data.scenes.new("bench")
    return scene.collection, scene.view_layers[0]


def free_mesh(me):
    """Frees a mesh that nothing uses. Without the search for who does, which takes longer than most of what a mesh is made for."""
    bpy.data.meshes.remove(me, do_unlink=False)


def _evaluated(obj):
    """What an object on the bench comes out as."""
    _, layer = _bench()
    layer.update()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(layer.depsgraph), depsgraph=layer.depsgraph)


def distinct(me):
    """Gives a mesh each of its materials once, and gives it back. Blender's cuts drop those that are there twice, and then a face has the wrong one: what's cut off by a body came out in the body's colour."""
    if len(set(me.materials)) < len(me.materials):
        slots = list(dict.fromkeys(me.materials))
        to, which = np.array([slots.index(m) for m in me.materials], np.int32), np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", which)
        me.materials.clear()
        for m in slots:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", to[np.clip(which, 0, len(to) - 1)])
    return me


def baked(obj):
    """Its mesh where it stands, with its modifiers done."""
    if obj.type == "MESH" and all(m.type == "WEIGHTED_NORMAL" for m in obj.modifiers):
        me = obj.data.copy()
    else:
        bench, _ = _bench()
        bench.objects.link(obj)
        me = _evaluated(obj)
        bench.objects.unlink(obj)
    stands = obj.matrix_world if obj.parent else obj.matrix_basis
    me.transform(stands)
    if stands.determinant() < 0:
        me.flip_normals()
    _unshaded(me)
    return me


def _unshaded(me):
    for name in ("custom_normal", "sharp_edge", "sharp_face"):
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])


def cross(a, b):
    """np.cross of 3-vectors or rows of them, to the bit: it spends far longer on its arguments than on so few numbers."""
    (x, y, z), (u, v, w) = a.T, b.T
    out = np.array((y * w - z * v, z * u - x * w, x * v - y * u))
    return out if out.ndim == 1 else np.ascontiguousarray(out.T)


def triangles(me):
    """A mesh's corners, and which three of them each of its triangles has."""
    me.calc_loop_triangles()
    v, f = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, np.int64)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", f)
    return v.reshape(-1, 3), f.reshape(-1, 3)


def volume(v, f):
    """How much triangles hold between them."""
    if not len(f):
        return 0.0
    at = v.mean(0)
    a, b, c = (v[f[:, k]] - at for k in range(3))
    return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)


def same_places(points):
    """np.unique's first of each row of `points`, and which each row is, without sorting them as records."""
    order = np.lexsort(points.T[::-1])
    new = np.ones(len(points), bool)
    new[1:] = (points[order[1:]] != points[order[:-1]]).any(1)
    number = np.empty(len(points), np.int64)
    number[order] = np.cumsum(new) - 1
    return order[new], number


def faults(me):
    """What's wrong with a mesh as a solid, once corners in the same place are one: how many of its edges aren't between two
    faces that agree which side is out, and how many of its faces go through each other."""
    v, whole = triangles(me)
    if not len(whole):
        return 1, 0
    torn = through = 0
    # Here, and where the train's last bogie is: the further along, the less finely a place is told from the next.
    for along in (0.0, 47.130003):
        w = (v + (along, 0.0, 0.0)).astype(np.float32).astype(float)
        first, corner = same_places(np.round(w, 5))
        f = corner[whole]
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
        edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        # Each edge as one number: np.unique sorts rows some twenty times slower than numbers.
        _, ways = np.unique(edges[:, 0] * len(first) + edges[:, 1], return_counts=True)
        _, faces = np.unique(edges.min(1) * len(first) + edges.max(1), return_counts=True)
        torn = max(torn, int((ways != 1).sum() + (faces != 2).sum()))
        if not torn:
            own = f.tolist()
            tree = BVHTree.FromPolygons(w[first].tolist(), own)
            through = max(through, sum(1 for i, j in tree.overlap(tree) if i < j and not set(own[i]) & set(own[j])))
    return torn, through


# How much fatter what's cut out is made, and more when a cut came out torn and is tried again: two faces of the parts were in the
# same place. It's never by nothing, or what's put in next would fill the hair between these. What's welded needn't be.
FATTER, WELDED = (3e-4, 4e-4, 5.5e-4, 8e-4, 1.2e-3, 1.7e-3), (0.0, 1e-4, 2e-4, 4e-4)
_CUTS = []
# How near two of its corners are to be one, the first that leaves it a solid.
NEAR = (1e-4, 4e-4, 0.0)


def knit(me, near=3e-5):
    """Splits each edge of a mesh that another of its corners is on: a cut can leave one there, so near to it that further along the train it's on the other side of it. Gives it back."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for _ in range(4):
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        at = np.array([v.co for v in bm.verts])
        ends = np.array([[v.index for v in e.verts] for e in bm.edges])
        a, way = at[ends[:, 0]], at[ends[:, 1]] - at[ends[:, 0]]
        long = np.linalg.norm(way, axis=1)
        on = []
        for k, (p, (i, j)) in enumerate(zip(a, ends)):
            t = (at - p) @ way[k] / max(long[k] ** 2, 1e-18)
            off = np.linalg.norm(at - (p + way[k] * t[:, None]), axis=1)
            for v in np.nonzero((off < near) & (t * long[k] > 2 * near) & ((1 - t) * long[k] > 2 * near))[0]:
                if v not in (i, j):
                    on.append((bm.edges[k], bm.verts[v], float(t[v])))
        if not on:
            break
        done = set()
        for e, v, t in on:
            if e.is_valid and v.is_valid and e not in done:
                done.add(e)
                _, new = bmesh.utils.edge_split(e, e.verts[0], t)
                bmesh.ops.pointmerge(bm, verts=[v, new], merge_co=v.co)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(me)
    bm.free()
    me.update()
    return me


def _combined(name, first, others, operation, keep, clear=0.0):
    """A mesh: `first` with `others` added to it or cut from it, and this far `clear` of them. `keep` keeps what each was made of, or else what a cut lays bare is the first one's own."""
    bench, _ = _bench()
    made = bpy.data.objects.new(name, distinct(baked(first)))
    bench.objects.link(made)
    beside = bpy.data.collections.new("beside")
    bench.children.link(beside)
    stand = [bpy.data.objects.new(name, distinct(baked(o))) for o in others]
    for copy in stand:
        beside.objects.link(copy)
        if not keep:
            copy.data.polygons.foreach_set("material_index", [0] * len(copy.data.polygons))
    mod = made.modifiers.new("with", "BOOLEAN")
    mod.operation, mod.operand_type, mod.collection, mod.solver = operation, "COLLECTION", beside, "MANIFOLD"
    mod.material_mode = "TRANSFER" if keep else "INDEX"
    best, least = None, None
    # Of what's welded all of it, or it wouldn't be as fat on one side as on the other.
    fat = [made, *stand] if operation == "UNION" else stand
    # And of what's cut never quite the same, or a hair that's been left would be as wide as the next.
    _CUTS.append(name)
    if operation == "DIFFERENCE":
        clear += len(_CUTS) * 7 % 11 * 1e-5
    thin = [corners(copy.data.vertices) for copy in fat]
    for by in WELDED if operation == "UNION" else (0.0,) if operation == "INTERSECT" else FATTER:
        for k, (copy, (at, out)) in enumerate(zip(fat, thin) if by + clear else ()):
            # Not all by the same, or they'd still be in one another's way.
            copy.data.vertices.foreach_set("co", (at + out * (clear + by * (1 + 0.05 * (k % 4) if operation != "UNION" else 1))).ravel())
            copy.data.update()
        me = _evaluated(made)
        if operation != "UNION" and not len(me.polygons):
            best = me
            break
        for near in NEAR:
            neat = _tidied(me, near)
            wrong = faults(neat)
            if least is None or wrong < least:
                best, least = neat, wrong
            if wrong == (0, 0):
                break
        if least == (0, 0):
            break
    if least and least[1] and best and len(best.polygons) < 4000 and operation != "INTERSECT":
        neat = knit(best.copy())
        wrong = faults(neat)
        if wrong < least:
            best, least = neat, wrong
        else:
            free_mesh(neat)
    if least and least != (0, 0) and operation != "INTERSECT" and os.environ.get("TRAIN_SOLIDS"):
        print("SOLID", name, operation, "with", [o.name for o in others], "leaves", least)
    for copy in (made, *stand):
        mesh = copy.data
        bpy.data.objects.remove(copy, do_unlink=True)
        free_mesh(mesh)
    bpy.data.collections.remove(beside)
    _unshaded(best)
    best.name = name
    return best


def _tidied(me, near):
    """A mesh without the slivers that a cut leaves along it: corners nearer than that are one."""
    bm = bmesh.new()
    bm.from_mesh(me)
    if near:
        bmesh.ops.dissolve_degenerate(bm, dist=near, edges=bm.edges)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=near)
        # Not of a big one: joining thousands of flat faces one by one takes minutes.
        if len(bm.faces) < 12000:
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.05), use_dissolve_boundaries=False, verts=bm.verts, edges=bm.edges, delimit={"MATERIAL"})
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], quad_method="BEAUTY", ngon_method="BEAUTY")
    neat = me.copy()
    bm.to_mesh(neat)
    bm.free()
    return neat


def corners(vertices):
    """Where each of a mesh's corners is, and which way is out."""
    at, out = np.empty(len(vertices) * 3), np.empty(len(vertices) * 3)
    vertices.foreach_get("co", at)
    vertices.foreach_get("normal", out)
    return at.reshape(-1, 3), out.reshape(-1, 3)


def _instead(name, me, of, gone):
    """An object of a mesh that's already where it stands, in place of others."""
    made = bpy.data.objects.new("new", me)
    for c in of.users_collection or (bpy.context.scene.collection,):
        c.objects.link(made)
    for key in of.keys():
        made[key] = of[key]
    for obj in gone:
        bpy.data.objects.remove(obj, do_unlink=True)
    made.name = name
    return made


def weld(name, objects):
    """One solid of parts that are fixed to each other: what's inside goes, and each face keeps what it's made of. All of them have to be closed."""
    first, *others = objects
    if not others:
        first.name = name
        return evened(first)
    me = _combined(name, first, others, "UNION", True)
    if not len(me.polygons):
        raise RuntimeError(f"{name}: nothing is left, so one of {[o.name for o in objects]} isn't a solid")
    return straightened(evened(_instead(name, me, first, objects)))


def fit(obj, *against, clear=0.0):
    """Cuts away what of a part is inside others, so that it ends where it meets them, or so far `clear` of them. Gives back nothing where all of it was."""
    name = obj.name.split(".")[0]
    me = _combined(name, obj, against, "DIFFERENCE", False, clear)
    if len(against) > 1 and len(me.polygons) and faults(me) != (0, 0):
        # One at a time, if it comes out better that way.
        each = bpy.data.objects.new(name, baked(obj))
        for other in against:
            if len(each.data.polygons):
                each.data = _combined(name, each, [other], "DIFFERENCE", False, clear)
        if len(each.data.polygons) and faults(each.data) < faults(me):
            me = each.data
        bpy.data.objects.remove(each, do_unlink=True)
    if not len(me.polygons):
        bpy.data.objects.remove(obj, do_unlink=True)
        return None
    return straightened(evened(_instead(name, me, obj, [obj])))


def common(a, b):
    """What of two solids is in the same place: its corners and triangles."""
    me = _combined("both", a, [b], "INTERSECT", False)
    v, f = triangles(me)
    free_mesh(me)
    return v, f


def shared(a, b):
    """How much of two solids is in the same place, in cubic centimetres."""
    return abs(volume(*common(a, b))) * 1e6


def thick(obj, by, out=1.0):
    """Gives a sheet its thickness: outwards, the way it faces (`out` 1), inwards (-1) or both (0)."""
    mod = obj.modifiers.new("thick", "SOLIDIFY")
    mod.thickness, mod.offset, mod.use_even_offset = by, out, False
    return obj


def pieces(n, f):
    """Which piece each of n corners is of, by the triangles that join them: one number for each lot."""
    lab = np.arange(n)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]]])
    while True:
        low = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], low)
        np.minimum.at(new, e[:, 1], low)
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new


class Shape:
    """Where a part is: its corners and triangles in the world, the box round it, and a tree to find what's near."""

    def __init__(self, obj):
        me = baked(obj)
        # What's cut out of others for it: itself.
        self.obj = self.whole = obj
        v, f = triangles(me)
        free_mesh(me)
        # Corners in the same place are one.
        first, back = same_places(np.round(v, 5))
        self.v, f = v[first], back[f]
        self.f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
        self.lo, self.hi = self.v.min(0), self.v.max(0)
        self._tree = self._piece = None

    @property
    def tree(self):
        if self._tree is None:
            self._tree = BVHTree.FromPolygons(self.v.tolist(), self.f.tolist())
        return self._tree

    @property
    def piece(self):
        """Which piece each of its corners is of: one number for each lot that are joined."""
        if self._piece is None:
            self._piece = pieces(len(self.v), self.f)
        return self._piece

    def parts(self):
        """The box round each piece of it: its lowest corner and its highest."""
        return [(v.min(0), v.max(0)) for v in (self.v[self.piece == k] for k in np.unique(self.piece[np.unique(self.f)]))]

    def near(self, other, by=0.0):
        """Whether the boxes round two parts are within `by` of each other."""
        return bool((self.lo - by <= other.hi).all() and (other.lo - by <= self.hi).all())

    def holds(self, point):
        """Whether a place is inside it."""
        n, at, way = 0, Vector(point), Vector((0.5773, 0.5211, 0.6286)).normalized()
        for _ in range(64):
            hit = self.tree.ray_cast(at, way)
            if hit[0] is None:
                break
            n += 1
            at = hit[0] + way * 1e-5
        return n % 2 == 1
