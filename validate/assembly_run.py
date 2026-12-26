"""Builds a train as train.py does, and has validate/assembly.py look at every part of it.

    Blender -b --factory-startup --python validate/assembly_run.py -- <dir> <out-prefix>

<dir> is what scene.ts wrote (bun validate/assembly.ts does both). Writes
<out-prefix>-assembly.json, a list of what's wrong. ASSEMBLY_ONLY=clips,floats looks for
those alone (none, for nothing); ASSEMBLY_WITHIN=0,26 only at parts between those x (m back from the nose);
ASSEMBLY_LOOK=close,side renders those views in grey (a spec's own views, such as match-p042,
need TRAIN_VIEWS as render-all sets it), with a red ball at each fault, to
<out-prefix>-assembly-<view>.png."""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "pipeline", "blender")]

import bpy  # noqa: E402

import assembly  # noqa: E402
import body  # noqa: E402
import gear  # noqa: E402
import parts  # noqa: E402
import studio  # noqa: E402
from common import OUT, SCENE  # noqa: E402
from materials import Palette  # noqa: E402

T0 = time.time()
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
palette = Palette()
body.build(palette)
body.bellows(palette)
body.coupler(palette)
body.buffers(palette)
body.plough(palette)
gear.build(palette)
parts.build(palette)
body.shade_cuts()
print(f"assembly: built in {time.time() - T0:.0f} s", flush=True)

kinds = {car["mesh"]: "frame" for car in SCENE["cars"]}
within = tuple(float(x) for x in os.environ["ASSEMBLY_WITHIN"].split(",")) if os.environ.get("ASSEMBLY_WITHIN") else None
only = os.environ.get("ASSEMBLY_ONLY", "").split(",") if os.environ.get("ASSEMBLY_ONLY") else None
things = assembly.gather(list(bpy.data.objects), kinds, within)
print(f"assembly: {len(things)} parts, {sum(len(t.f) for t in things)} triangles", flush=True)
# ASSEMBLY_PROBE="x,y,z;x,y,z" prints the parts nearest each place (as the faults give places), to see what an end is short of.
for spot in filter(None, os.environ.get("ASSEMBLY_PROBE", "").split(";")):
    from mathutils import Vector
    q = Vector(tuple(float(c) for c in spot.split(",")))
    near = sorted((d, t.name) for t in things for _, _, _, d in [t.bvh().find_nearest(q, 0.2)] if d is not None)
    print(f"assembly: near {spot}: " + ", ".join(f"{n} {d * 1000:.1f} mm" for d, n in near[:6]), flush=True)
# ASSEMBLY_NAMES="wiper,lamp" prints each part whose name has one of those in it, and its box.
for t in things:
    if any(n and n in t.name for n in os.environ.get("ASSEMBLY_NAMES", "").split(",")):
        print(f"assembly: part {t.name} from {tuple(round(float(c), 3) for c in t.lo)} to {tuple(round(float(c), 3) for c in t.hi)}", flush=True)
# ASSEMBLY_ONLY=none only builds it, for a grey look.
bad, marks = ([], {}) if only == ["none"] else assembly.run(things, only)
print(f"assembly: looked in {time.time() - T0:.0f} s", flush=True)
out = [{"check": sort, "detail": text, "parts": [t.name for t in who]} for sort, text, who in bad]
json.dump(out, open(f"{OUT}-assembly.json", "w"), indent=1)
for sort in assembly.ORDER:
    for b in out:
        if b["check"] == sort:
            print(f"FAIL {sort:7s} {b['detail']}")
print("FAILURES", len(out), " ".join(f"{s}:{sum(1 for b in out if b['check'] == s)}" for s in assembly.ORDER if any(b["check"] == s for b in out)), flush=True)

views = [v for v in os.environ.get("ASSEMBLY_LOOK", "").split(",") if v]
if views:
    # Grey, as it's judged beside a photo: shapes without paint.
    clay = bpy.data.materials.new("clay")
    clay.use_nodes = True
    clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.3, 0.3, 0.3, 1)
    clay.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.55
    # Glass stays clear, or a lamp's cover would hide the hollow it closes and the lamps in it.
    glass = bpy.data.materials.new("clear")
    glass.use_nodes = True
    glass.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 1.0
    glass.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.0

    def see_through(m):
        if m is None or not m.use_nodes:
            return False
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and (n.inputs["Transmission Weight"].default_value > 0.5 or n.inputs["Alpha"].default_value < 0.5):
                return True
            if n.type in ("BSDF_GLASS", "BSDF_TRANSPARENT", "BSDF_REFRACTION"):
                return True
        return False

    for o in bpy.data.objects:
        for slot in o.material_slots:
            clear = see_through(slot.material)
            slot.link = "OBJECT"
            slot.material = glass if clear else clay
    for sort, places in marks.items():
        assembly.balls(places, name=f"marks {sort}")
    studio.ground()
    studio.lights([o for o in bpy.data.objects if o.type == "MESH"])
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL" if sys.platform == "darwin" else "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
    scene.cycles.samples = int(os.environ.get("TRAIN_SAMPLES", "24"))
    scene.cycles.use_denoising = True
    scene.render.film_transparent = False
    for view in views:
        studio.camera(view)
        scene.render.filepath = f"{OUT}-assembly-{view}.png"
        bpy.ops.render.render(write_still=True)
