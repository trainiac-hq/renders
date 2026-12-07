"""Parts as solids: those that are welded or bolted together made one, one cut to
end where it meets another, a sheet given its thickness, and flat faces shaded flat.

A part can't go through another one, and nothing holds one that doesn't touch
another. So what's fixed for good is welded (a wheel to its axle, a bracket to its
frame), and what isn't is fitted: it stops at the face of what it stands on."""

import math

import bpy

# An edge that turns more than this is a corner, and less is a curve.
CORNER = math.radians(35)


def evened(obj, corner=CORNER):
    """Shades what's round as round and what's flat as flat, whatever its edges are eased by. Gives it back."""
    if obj.type == "MESH":
        obj.data.shade_smooth()
        obj.data.set_sharp_from_angle(angle=corner)
        even = obj.modifiers.new("even", "WEIGHTED_NORMAL")
        even.mode, even.weight, even.keep_sharp = "FACE_AREA", 100, True
    return obj


def _baked(obj, depsgraph):
    """Its mesh where it stands, with its modifiers done."""
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), depsgraph=depsgraph)
    me.transform(obj.matrix_world)
    if obj.matrix_world.determinant() < 0:
        me.flip_normals()
    for name in ("custom_normal", "sharp_edge", "sharp_face"):
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])
    return me


def _combined(name, first, others, operation):
    """A new object: `first` with `others` added to it or cut from it."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    stand = []
    for obj in (first, *others):
        copy = bpy.data.objects.new(name, _baked(obj, depsgraph))
        bpy.context.scene.collection.objects.link(copy)
        stand.append(copy)
    made = stand[0]
    for other in stand[1:]:
        mod = made.modifiers.new("with", "BOOLEAN")
        mod.operation, mod.object, mod.solver, mod.material_mode = operation, other, "MANIFOLD", "TRANSFER"
    depsgraph = bpy.context.evaluated_depsgraph_get()
    me = _baked(made, depsgraph)
    if others and not len(me.polygons):
        raise RuntimeError(f"{name}: nothing is left, so one of {[o.name for o in (first, *others)]} isn't a solid")
    made.modifiers.clear()
    for copy in stand[1:]:
        bpy.data.objects.remove(copy, do_unlink=True)
    made.data, made.name = me, name
    for m in list(first.users_collection):
        if made.name not in m.objects:
            m.objects.link(made)
    return made


def _gone(objects):
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)


def weld(name, objects):
    """One solid of parts that are fixed to each other: what's inside goes, and each face keeps what it's made of. All of them have to be closed."""
    first, *others = objects
    made = _combined(name, first, others, "UNION")
    _gone(objects)
    return evened(made)


def fit(obj, *against):
    """Cuts away what of a part is inside others, so that it ends where it meets them."""
    name = obj.name
    made = _combined(name, obj, against, "DIFFERENCE")
    _gone([obj])
    made.name = name
    return evened(made)


def thick(obj, by, out=1.0):
    """Gives a sheet its thickness: outwards, the way it faces (`out` 1), inwards (-1) or both (0)."""
    mod = obj.modifiers.new("thick", "SOLIDIFY")
    mod.thickness, mod.offset, mod.use_even_offset = by, out, False
    return obj
