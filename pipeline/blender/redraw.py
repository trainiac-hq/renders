"""Keeps a built train's scene, and draws again in it what a change to its data touched, for render-all's --quick.
pipeline/redraw.ts decides what that is from the data; here the cab is refused too where only the scene shows it would not be as a build's."""

import json

import bpy
import numpy as np
from mathutils import Vector

import body
import branding
import components
import fitted
import materials
import studio
from common import FEATURES, NOSE_AT, SCENE
from materials import Palette

# Further than a build's fitting reaches to cut a part back from what it meets, or to shorten or nudge it (fitted.py).
CLEAR = 0.01


def keep(path):
    """Saves the scene, with what building it left in the modules that rendering it reads."""
    bpy.context.scene["kept"] = json.dumps({
        "heads": [[list(at), list(glass), list(way), r] for at, glass, way, r in body.HEADS],
        "bank": [[s.node.name, list(s.node.inputs).index(s)] for s in studio.BANK_AT],
        "cabin": (FEATURES["face"] or {}).get("cabin") or [],
    })
    # The lights' collections have no other user when the sun is the only lamp, and marks are linked into one.
    for collection in bpy.data.collections:
        collection.use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)


def draw(what, narrow_cars):
    kept = json.loads(bpy.context.scene["kept"])
    body.HEADS[:] = [(Vector(at), Vector(glass), Vector(way), r) for at, glass, way, r in kept["heads"]]
    nodes = bpy.context.scene.world.node_tree.nodes
    studio.BANK_AT[:] = [nodes[node].inputs[i] for node, i in kept["bank"]]
    if "cab" in what:
        cab(kept["cabin"], narrow_cars)
    if "components" in what:
        remove("component ")
        before = set(bpy.data.objects)
        made = components.build(Palette())
        narrow_cars([o for o in bpy.data.objects if o not in before], set())
        studio.light_up(made)
    if "branding" in what:
        marks(narrow_cars)


def remove(prefix):
    for obj in [o for o in bpy.data.objects if o.name.startswith(prefix)]:
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)
    for material in [m for m in bpy.data.materials if m.name.startswith((prefix, "cab glow")) and not m.users]:
        bpy.data.materials.remove(material)


def room(lo, hi):
    """A box as fitted.py sees a solid, and no part of the scene: adding one to it for each thing updates it all each time."""
    mesh = bpy.data.meshes.new("room")
    mesh.from_pydata([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], [],
                     [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    obj = bpy.data.objects.new("room", mesh)
    solid = fitted.Solid(obj, mesh)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    return solid


def against(things, others):
    """The outside parts that any of `things`, of those in the cab, is against: a build cuts them round it."""
    if not things:
        return set()
    names = {f"cab thing{k}" for k, thing in enumerate(others[0]) if thing not in others[1]}
    changed = [o for o in bpy.data.objects if o.name.split(".")[0] in names]
    found = set()
    for obj in changed:
        corners = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
        space = room(corners.min(0) - CLEAR, corners.max(0) + CLEAR)
        found |= {part.obj.name for part in things if space.meets(part)}
    return found


def cab(was, narrow_cars):
    face = FEATURES["face"]
    now = (face or {}).get("cabin") or []
    bpy.context.view_layer.update()
    parts = fitted.solids(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("part"))
    cut = against(parts, (was, now))
    remove("cab thing")
    # The hood is in every cab that's drawn, and in the same light as the class's own things.
    hood = bpy.data.objects.get("cab hood")
    if not hood:
        return
    before = set(bpy.data.objects)
    for car, x in [(0, 0.0), *((c["car"], c["x"]) for c in SCENE.get("cabs", []))]:
        NOSE_AT[:] = x, car
        body.cabin(face)
    NOSE_AT[:] = 0.0, 0
    made = [o for o in bpy.data.objects if o not in before]
    for obj in made:
        for collection in hood.users_collection:
            if obj.name not in collection.objects:
                collection.objects.link(obj)
    narrow_cars(made, set())
    bpy.context.view_layer.update()
    cut |= against(parts, (now, was))
    if cut:
        some = ", ".join(sorted(cut)[:5])
        print(f"needs a full build (add --force): a changed thing in the cab is against outside parts ({some}), which are cut round it", flush=True)
        raise SystemExit(1)


def marks(narrow_cars):
    remove("branding ")
    before = set(bpy.data.objects)
    branding.build()
    laid = [o for o in bpy.data.objects if o not in before]
    narrow_cars(laid, set())
    studio.light_up(laid)
