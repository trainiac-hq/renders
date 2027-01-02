"""Renders one train from a directory written by scene.ts.

    Blender -b --factory-startup --python train.py -- <dir> <out-prefix> [views...]

Writes <out-prefix>-<view>.png for each view (hero, plate) with a
transparent background and a soft contact shadow, and beside it
<out-prefix>-<view>.camera.json, the camera it was taken with. The
`elevation` view is the flat, unlit side the accuracy checks measure.
TRAIN_TRACK=track stands the train on a short length of track;
TRAIN_SAMPLES sets the sample count; TRAIN_QUICK leaves out the checks that
take a render of their own; TRAIN_GREY renders in one grey with no paint; TRAIN_CHECKER renders in a 3D checkerboard; TRAIN_BODY builds the body with nothing put
on it; TRAIN_STRIPES renders only the body's surfaces, uncut, in reflection stripes; TRAIN_VIEWS adds views (a class's spec.json `views`); TRAIN_BLEND=<path> saves the built train there instead of
rendering it. The parts are in blender/; logos and wordmarks
(blender/branding.py) are added after the ID check, since the body
showing between their letters is meant.

TRAIN_WITHOUT=bellows,gear leaves those parts off a quick build.
TRAIN_KEEP=<path> saves the scene there before rendering it. Run on that
saved .blend with TRAIN_REDRAW=cab,branding (or none), it draws only those
again instead of building (blender/redraw.py). TRAIN_CROP=x0,y0,x1,y1
renders only that part of each view, to <out-prefix>-<view>-crop.png.
"""

import importlib.util
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender"))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import body  # noqa: E402
import branding  # noqa: E402
import checker  # noqa: E402
import components  # noqa: E402
import gear  # noqa: E402
import parts  # noqa: E402
import redraw  # noqa: E402
import stripes  # noqa: E402
import studio  # noqa: E402
import json  # noqa: E402

from common import OUT, REPORT, SAMPLES, SCENE, VIEWS  # noqa: E402
from materials import Palette  # noqa: E402

REDRAW = os.environ.get("TRAIN_REDRAW")
STRIPES = os.environ.get("TRAIN_STRIPES")
CHECKER = os.environ.get("TRAIN_CHECKER")
WITHOUT = set(filter(None, os.environ.get("TRAIN_WITHOUT", "").split(",")))
# Only a quick build, under a name that says so (render-all --without), so it's never taken for the whole train.
if WITHOUT and not (os.environ.get("TRAIN_QUICK") and "-without-" in os.path.basename(OUT)):
    raise SystemExit("TRAIN_WITHOUT is for render-all --quick --without alone")
CROP = [float(v) for v in os.environ["TRAIN_CROP"].split(",")] if os.environ.get("TRAIN_CROP") else None
scene = bpy.context.scene
if not REDRAW:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL" if sys.platform == "darwin" else "OPTIX"
prefs.get_devices()
# The kernels as shipped, not recompiled to suit each scene: a render here is too short to earn that back.
prefs.kernel_optimization_level = "OFF"
# Cycles falls back to the CPU without a word.
if not any(d.type == prefs.compute_device_type for d in prefs.devices):
    print(f"warning: no {prefs.compute_device_type} GPU found, so this renders on the CPU", flush=True)
# The GPU alone: with the CPU sharing its samples a render takes several times as long.
for d in prefs.devices:
    d.use = d.type != "CPU"
scene.cycles.device = "GPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
# Off by default, and on the CPU a large view takes minutes.
scene.cycles.denoising_use_gpu = os.environ.get("TRAIN_DENOISE") != "cpu"
scene.cycles.seed = 7
scene.render.film_transparent = True
scene.render.filter_size = 1.2
# Rendered at twice the size and scaled down: edges come out crisp
# where the denoiser alone would soften them.
SUPERSAMPLE = int(os.environ.get("TRAIN_SUPERSAMPLE", "2"))
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "8"
# Keeps a colour as it's painted, deep, and lets a highlight roll off to white rather than clip.
scene.view_settings.view_transform = os.environ.get("TRAIN_VIEW", "Khronos PBR Neutral")
scene.view_settings.look = "None"
# Under the one overcast sky a white side already comes out as its paint's albedo (studio.LIGHT), so it needs no push. In
# the sun it's exposed as a photographer would for the paint in the light, a little over the sky's own level: at 0 a
# dark green train on a white card looked dim. The view transform keeps highlights from clipping.
LIGHT = os.environ.get("TRAIN_LIGHT", "sun")
scene.view_settings.exposure = float(os.environ.get("TRAIN_EXPOSURE", {"sky": "0", "sun": "0.2"}.get(LIGHT, "0.15")))

# Each stage announced, for render-all's progress line and <train>.log.
T0 = time.time()


def stage(name):
    print(f"train: {name} ({time.time() - T0:.0f} s in)", flush=True)


def narrow_cars(objects, bogie_objects):
    """Squeezes a car that's narrower than the rest in across (model/types.ts Car.width), all but its running gear.
    It's done after the car is built, so the checks before it see it at its full width."""
    # So that each object's place is known, however lately it was made.
    bpy.context.view_layer.update()
    for car in SCENE["cars"]:
        if car["squeeze"] == 1:
            continue
        for obj in objects:
            if obj.type != "MESH" or obj in bogie_objects:
                continue
            middle = sum((obj.matrix_world @ Vector(c)).x for c in obj.bound_box) / 8
            if car["x0"] <= middle <= car["x0"] + car["length"]:
                obj.matrix_world = Matrix.Scale(car["squeeze"], 4, (0, 1, 0)) @ obj.matrix_world
    bpy.context.view_layer.update()


def write_report():
    """Writes what the checks have found, and stops the render if one failed."""
    json.dump(REPORT, open(f"{OUT}-validate.json", "w"), indent=1)
    if os.environ.get("TRAIN_STRICT", "1") == "1" and not all(r["ok"] for r in REPORT):
        raise SystemExit("validation failed: see " + f"{OUT}-validate.json")


def still_exists(obj):
    """Whether something is still there: what's put on after it may have been made one with it."""
    try:
        return obj.name != ""
    except ReferenceError:
        return False


def build_own():
    """A class with a builder of its own (own.ts)."""
    stage("building the model")
    path = SCENE["builder"]
    spec = importlib.util.spec_from_file_location("builder", path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    low = builder.build()
    if STRIPES:
        for obj in bpy.context.scene.objects:
            # Without the number Blender adds to a second object of one name.
            obj.hide_render = obj.hide_render or obj.name.split(".")[0] not in SCENE["body"]
        return
    studio.ground()
    studio.lights(low)


def build():
    if SCENE.get("builder"):
        build_own()
        return
    stage("building the model")
    palette = Palette()
    if STRIPES:
        # Without their openings, whose edges would break up the stripes.
        narrow_cars([body.load_shell(car, palette.body) for car in SCENE["cars"]], set())
        return
    body.build(palette)
    if os.environ.get("TRAIN_BODY"):
        body.shade_cuts()
        narrow_cars(list(bpy.data.objects), set())
        return
    if "bellows" not in WITHOUT:
        body.bellows(palette)
    before = set(bpy.data.objects)
    body.coupler(palette)
    body.buffers(palette)
    body.plough(palette)
    low = [o for o in bpy.data.objects if o not in before]
    before = set(bpy.data.objects)
    if "gear" not in WITHOUT:
        low += gear.build(palette)
    bogie_objects = set(bpy.data.objects) - before
    low += parts.build(palette)
    # After the fittings, which are cut to what they meet: a component is left as it's written.
    low += components.build(palette)
    body.shade_cuts()
    narrow_cars(list(bpy.data.objects), bogie_objects)
    studio.ground()

    # Skirts stand out at the body's side, in its light.
    studio.lights([o for o in filter(still_exists, low) if not o.name.startswith("skirt") or o.name.startswith("skirt floor")])
    # Geometry checks first; the gap check renders an ID pass of the cab end.
    stage("checking for gaps")
    if not os.environ.get("TRAIN_QUICK"):
        studio.id_check(OUT)
    # Logos after the ID pass: the body shows through their lettering by design.
    stage("laying on logos")
    before = set(bpy.data.objects)
    branding.build()
    laid = [o for o in bpy.data.objects if o not in before]
    narrow_cars(laid, set())
    studio.light_up(laid)


if REDRAW:
    stage("drawing again")
    redraw.draw(REDRAW.split(","), narrow_cars)
else:
    build()
write_report()
surroundings = []
if os.environ.get("TRAIN_BLEND"):
    # The built train as a .blend of its own instead of pictures, for a scene of many (scripts/banner.ts).
    stage("saving the model")
    studio.save_model(os.environ["TRAIN_BLEND"])
    VIEWS = []
if os.environ.get("TRAIN_KEEP"):
    stage("keeping the scene")
    redraw.keep(os.environ["TRAIN_KEEP"])
if STRIPES:
    print(stripes.symmetry(), flush=True)
if CHECKER:
    checker.apply(float(CHECKER) / 100)
for view in VIEWS:
    stage(f"rendering {view}")
    for obj in surroundings:
        bpy.data.objects.remove(obj, do_unlink=True)
    for obj in bpy.data.objects:
        if "views" in obj or "notViews" in obj:
            obj.hide_render = ("views" in obj and view not in obj["views"].split(",")) or view in obj.get("notViews", "").split(",")
    cam = studio.camera(view)
    if STRIPES:
        if view == "face":
            stripes.square_on(cam)
        with studio.cropped(CROP):
            stripes.render(f"{OUT}-{view}{'-crop' if CROP else ''}.png", view in ("face", "plan"))
        continue
    if CHECKER:
        studio.write_camera(cam, f"{OUT}-{view}.camera.json")
        with studio.cropped(CROP):
            scene.render.filepath = f"{OUT}-{view}{'-crop' if CROP else ''}.png"
            bpy.ops.render.render(write_still=True)
        continue
    if os.environ.get("TRAIN_GREY"):
        studio.write_camera(cam, f"{OUT}-{view}.camera.json")
        with studio.cropped(CROP):
            studio.grey(f"{OUT}-{view}{'-crop' if CROP else ''}.png")
        continue
    surroundings = studio.around(view)
    studio.place_bank(cam, view)
    w, h = scene.render.resolution_x, scene.render.resolution_y
    path = f"{OUT}-{view}{'-crop' if CROP else ''}.png"
    # A view that switches the head lamps off has no halo round them either.
    lamps = studio.glows(cam, [] if "lit lamp" in studio.VIEW.get(view, {}).get("switch", {}) else body.HEADS)
    scene.render.filepath = path
    studio.write_camera(cam, f"{OUT}-{view}.camera.json")
    if view == "elevation" or studio.VIEW.get(view, {}).get("flat"):
        # Measured, not looked at: flat paint colours, no supersampling.
        with studio.flat_albedo(), studio.cropped(CROP):
            bpy.ops.render.render(write_still=True)
        continue
    if CROP:
        # No soft shadow edge or lamp glow: studio.finish works on the whole frame.
        with studio.view_light(view), studio.cropped(CROP):
            bpy.ops.render.render(write_still=True)
        continue
    with studio.view_light(view), studio.overscan(cam, studio.OVERSCAN_PX):
        studio.set_shadow_fade(w, h, studio.OVERSCAN_PX)
        scene.render.resolution_percentage = 100 * SUPERSAMPLE
        bpy.ops.render.render(write_still=True)
        scene.render.resolution_percentage = 100
    studio.finish(path, SUPERSAMPLE, studio.OVERSCAN_PX, lamps)
    if os.environ.get("TRAIN_MASK"):
        # Where the train is, without its shadow, for scoring against a photo.
        studio.train_mask(f"{OUT}-{view}-train.png")
    if view in ("hero", "plate") and studio.SCALE == 1 and not os.environ.get("TRAIN_QUICK"):
        # What the app shows: its shadow must not be cut off by the frame. The limits are in the app's pixels.
        studio.shadow_edge_check(view, path, studio.train_mask(f"{OUT}-{view}-train.png"))
write_report()
