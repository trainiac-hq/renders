"""Turns the A4's wheels and motion through one turn of the drivers, the engine standing still in frame.

    bun -e "import { prepareOwn } from './pipeline/own'; prepareOwn({ classCode: 'A4', operator: 'LNER', key: 'A4-LNER' }, '<work>/scene')"
    blender -b --factory-startup --python classes/A4/animate/wheels.py -- <work>/scene <work>/<name> <close|whole> [frames...]

Writes <work>/<name>-<frame>.png, one per frame of the turn (all 60 unless named), on a clear background.
"""

import importlib.util
import json
import math
import os
import runpy
import sys

import numpy as np

FRAMES = 60


def camera(at, width, size, yaw, pitch):
    """A matrix view taking in `width` metres round `at`, `yaw` degrees round from side-on towards the nose."""
    lens = 120.0
    reach = width * lens / 36.0
    y, p = math.radians(yaw), math.radians(pitch)
    back = np.array([-math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)])
    right = np.cross([0, 0, 1], back)
    right /= np.linalg.norm(right)
    m = np.eye(4)
    m[:3, :3] = np.column_stack([right, np.cross(back, right), back])
    m[:3, 3] = np.array(at) + reach * back
    return {"matrix": m.tolist(), "lens": lens, "size": size}


VIEWS = {
    "close": camera((5.65, -0.9, 1.15), 10.0, [1280, 460], 14, 3),
    "whole": camera((10.6, 0.0, 2.0), 22.6, [1600, 420], 14, 4),
}
os.environ["TRAIN_VIEWS"] = json.dumps(VIEWS)
os.environ.setdefault("TRAIN_QUICK", "1")
os.environ.setdefault("TRAIN_SAMPLES", "16")

args = sys.argv[sys.argv.index("--") + 1 :]
out, view, frames = args[1], args[2], [int(f) for f in args[3:]] or list(range(FRAMES))

pipeline = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pipeline")
sys.path.insert(0, os.path.join(pipeline, "blender"))
import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

import common  # noqa: E402
import studio  # noqa: E402

# train.py builds the train and lights it; the pictures are taken here.
common.VIEWS = []
kept = {}
load = importlib.util.module_from_spec


def keep_builder(spec):
    module = load(spec)
    if spec.name == "builder":
        kept["model"] = module
        run = spec.loader.exec_module

        def executed(m):
            run(m)
            build, materials = m.build, m.materials

            def built():
                kept["gear"] = build()
                return kept["gear"]

            def made_materials():
                kept["mats"] = materials()
                return kept["mats"]

            m.build, m.materials = built, made_materials

        spec.loader.exec_module = executed
    return module


importlib.util.module_from_spec = keep_builder
runpy.run_path(os.path.join(pipeline, "train.py"), run_name="__main__")
importlib.util.module_from_spec = load

model, mats = kept["model"], kept["mats"]
scene = bpy.context.scene
PHASE = model.PHASE
drive_radius = 1.016
SPOKES = {0.483: 10, 1.016: 20, 0.559: 12, 0.635: 12}
turned = [0.0]
base_wheel = model.wheel


def wheel(x, radius, spokes, m, weight=None, pin=None, y=0.76):
    """The wheel as it stands at the start, turned about its axle."""
    now = model.PHASE
    model.PHASE = PHASE
    before = set(bpy.data.objects)
    base_wheel(x, radius, spokes, m, weight=weight and [p + math.pi for p in PHASE], pin=pin and model.pins(x), y=y)
    model.PHASE = now
    # A whole number of spokes a turn of the drivers, so the loop closes: within 1% of rolling.
    pitches = round(drive_radius / radius * SPOKES[radius])
    angle = turned[0] * pitches / SPOKES[radius]
    bpy.context.view_layer.update()
    about = Matrix.Translation((x, 0, radius)) @ Matrix.Rotation(-angle, 4, "Y") @ Matrix.Translation((-x, 0, -radius))
    for o in set(bpy.data.objects) - before:
        o.matrix_world = about @ o.matrix_world


model.wheel = wheel


def turn(angle):
    """Takes the running gear away and builds it again with the drivers `angle` on: forwards, towards -X."""
    for o in kept["gear"]:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data and not data.users:
            bpy.data.meshes.remove(data)
    turned[0] = angle
    model.PHASE = tuple(p + angle for p in PHASE)
    before = set(bpy.data.objects)
    model.running_gear(mats)
    kept["gear"] = [o for o in bpy.data.objects if o not in before]
    for name in ("lit", "under"):
        for o in kept["gear"]:
            if o.type in {"MESH", "CURVE"}:
                bpy.data.collections[name].objects.link(o)


scene.render.use_persistent_data = True
# The processor alongside the graphics card only holds these small frames back.
for device in bpy.context.preferences.addons["cycles"].preferences.devices:
    device.use = device.type == "OPTIX"
# The wheels stand in the casing's shade: a fill for the running gear alone, so their turning reads.
fill = studio.sun("fill", (-0.3, -0.93, 0.2), 2.5, 24)
fill.light_linking.receiver_collection = bpy.data.collections["under"]
cam = studio.camera(view)
studio.around(view)
for frame in frames:
    turn(math.tau * frame / FRAMES)
    studio.place_bank(cam, view)
    w, h = scene.render.resolution_x, scene.render.resolution_y
    path = f"{out}-{frame:02d}.png"
    with studio.view_light(view), studio.overscan(cam, studio.OVERSCAN_PX):
        studio.set_shadow_fade(w, h, studio.OVERSCAN_PX)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
    studio.finish(path, 1, studio.OVERSCAN_PX, [])
    print(f"wheels: frame {frame} done", flush=True)
