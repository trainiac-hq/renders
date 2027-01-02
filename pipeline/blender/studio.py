"""The studio: soft area lights for shape, an environment for reflections,
a floor that only keeps the shadow, the optional length of track, and the
cameras."""

import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

from body import box, link
from common import DEBUG, SCENE, TRACK, Graph, new_material, output, principled, report, srgb

# How bright the sky all round, the light on the running gear, the floor's own sky, and what is mirrored are: a haze over the
# horizon, the strip lamp along the near side, the pale wall behind and the lamp by the cab. And the lights themselves.
AMBIENT = float(os.environ.get("TRAIN_AMBIENT", "0.34"))
# Pictures to look at closely (render-all --scale): every view this many times its usual size.
SCALE = int(os.environ.get("TRAIN_SCALE", "1"))
GEAR_LIGHT = float(os.environ.get("TRAIN_GEAR_LIGHT", "1.8"))
FLOOR_SKY = float(os.environ.get("TRAIN_FLOOR_SKY", "30000"))
REFLECTION = float(os.environ.get("TRAIN_REFLECTION", "0.32"))
STRIP = float(os.environ.get("TRAIN_STRIP", "6"))
WALL = float(os.environ.get("TRAIN_WALL", "0.8"))
SPARKLE = float(os.environ.get("TRAIN_SPARKLE", "40"))
KEY = float(os.environ.get("TRAIN_KEY", "8800"))
FILL = float(os.environ.get("TRAIN_FILL", "3500"))
RIM = float(os.environ.get("TRAIN_RIM", "2000"))
OVERHEAD = float(os.environ.get("TRAIN_OVERHEAD", "3800"))
# What the paint and glass mirror: a photograph all round (Poly Haven's, CC0), or "studio", the drawn one. How it's
# turned (degrees: at 135 its open side faces both the cab and the near side), and how bright it is just over the horizon.
SKY = os.environ.get("TRAIN_SKY", "alte_veste_station_2k.exr")
if SKY not in ("studio",) and not os.path.isabs(SKY):
    SKY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sky", SKY)
SKY_TURN = float(os.environ.get("TRAIN_SKY_TURN", "135"))
SKY_LEVEL = float(os.environ.get("TRAIN_SKY_LEVEL", "0.30"))
# "studio": soft lamps light the train and the sky is only mirrored; "sky": one overcast sky (sky/overcast.hdr, made
# by sky/make.py) lights everything and is what everything mirrors. It's scaled so that a white side gives back its
# paint's albedo; SKY_LIGHT is how much more or less light than that there is.
LIGHT = os.environ.get("TRAIN_LIGHT", "sun")
SKY_LIGHT = float(os.environ.get("TRAIN_SKY_LIGHT", "1.0"))
# "sun", the default: a clear day, as the train cards' midday.py had it for the 345's photo: a blue sky and the sun, from
# SUN_AT degrees round from the train's +X towards +Y and SUN_UP over the horizon, SUN times as bright as the sky's
# scale. Under one overcast sky gloss black mirrors that sky and goes grey, and a windscreen goes pale; in the sun
# they're black and dark, and the cab shows through, as in photos. The sun stands behind the camera's shoulder, as a
# photographer would have it, so it falls on the near side rather than along it: from 200 degrees round and 50 up it met
# the side at a glancing angle, and a dark livery and everything under the floor went nearly black.
SUN_AT = float(os.environ.get("TRAIN_SUN_AT", "225"))
SUN_UP = float(os.environ.get("TRAIN_SUN_UP", "45"))
SUN = float(os.environ.get("TRAIN_SUN", "4.4"))
SKY_BLUE = float(os.environ.get("TRAIN_SKY_BLUE", "0.5"))
# How many times brighter clouds are right by the sun than far from it, and over how many degrees that falls off.
SILVER = float(os.environ.get("TRAIN_SILVER", "1"))
SILVER_WIDTH = float(os.environ.get("TRAIN_SILVER_WIDTH", "45"))
# How bright the sky's clouds are in sky/clear.hdr. A view can say there was a bank of cloud with the sun on it where the
# windscreen nearest its camera mirrored, as 345042's pale windscreen shows: `bank`, [how wide in degrees, how many times
# as bright as the sky's own clouds]. TRAIN_BANK=width,times gives every view one; TRAIN_BANK= none at all.
CLOUD_WHITE = 1.74
BANK = [float(v) for v in os.environ["TRAIN_BANK"].replace("/", ",").split(",")] if os.environ.get("TRAIN_BANK") else None
BANK_AT = []
CLEAR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sky", os.environ.get("TRAIN_CLEAR", "clear.hdr"))
# Which way round, in degrees, clear.hdr's brightest sky is before it's turned (its sun was there).
CLEAR_SUN = -39.6
OVERCAST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sky", os.environ.get("TRAIN_OVERCAST", "overcast.hdr"))


def area(name, location, target, size, power, colour=(1, 1, 1)):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.size, data.size_y = size
    data.energy = power
    data.color = colour
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y")
    # Diffuse light only: reflections come from the environment, so paint
    # takes its shape from these and never a hot highlight.
    obj.visible_glossy = False
    return link(obj)


def sun(name, way, strength, spread):
    """A soft light from one way, the same all along the train."""
    data = bpy.data.lights.new(name, "SUN")
    data.energy, data.angle = strength, math.radians(spread)
    obj = bpy.data.objects.new(name, data)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (-Vector(way)).to_track_quat("-Z", "Y")
    obj.visible_glossy = False
    return link(obj)


def collect(name, objects):
    c = bpy.data.collections.new(name)
    for obj in objects:
        c.objects.link(obj)
    return c


def exposure():
    """How much more or less light a train gets for how dark its paint is, as a photographer would expose it: a dark green one would be lost on a black screen, a white one burn out."""
    if LIGHT != "studio":
        # Under one sky a photographer exposes for the sky, not the paint: a dark green stays dark, as in the photos.
        return 1.0
    dark = min(1.0, max(0.0, math.log(SCENE["lightness"] / 0.6) / math.log(0.05 / 0.6)))
    return 0.92 + 0.38 * dark


def lights(gear):
    """The lights, all soft. `gear` is what hangs under the floor: in the
    train's own shade, so it has a light of its own, low and from ahead, or
    it would be a black bar on white and nothing at all on black."""
    nose, end = SCENE["extent"]
    mid = (nose + end) / 2
    by = exposure()
    train = [o for o in bpy.context.scene.objects if o.type in {"MESH", "CURVE"} and not o.is_shadow_catcher]
    lit, under = collect("lit", train), collect("under", gear)
    if LIGHT == "studio":
        # The key stands by the nose, so the train is brightest there and dims as it goes away.
        key = area("key", (nose - 13, -25, 16), (nose + 7, 0, 1.6), (20, 14), KEY * by, (1.0, 0.975, 0.94))
        fill = area("fill", (mid, -40, 3), (mid, 0, 2), (60, 10), FILL * by, (0.94, 0.97, 1.0))
        rim = area("rim", (mid + 10, 25, 12), (mid, 0, 2), (60, 10), RIM * by)
        over = area("overhead", (mid, 0, 12), (mid, 0, 0), (60, 10), OVERHEAD * by)
        for light in (key, fill, rim, over):
            light.light_linking.receiver_collection = lit
    if LIGHT == "sun":
        a, e = math.radians(SUN_AT), math.radians(SUN_UP)
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = SUN, (1.0, 0.95, 0.87), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (-Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))).to_track_quat("-Z", "Y")
        link(o)
    if LIGHT == "studio":
        low = sun("low", (-0.62, -0.76, 0.16), GEAR_LIGHT, 24)
        low.light_linking.receiver_collection = under
        # The floor has a sky of its own, wide and high, so the shadow gathers
        # under the train and thins out evenly, with no edge of a lamp in it.
        sky = area("floor sky", (mid, 0, 30), (mid, 0, 0), (110, 80), FLOOR_SKY)
        sky.light_linking.receiver_collection = collect("floor", [o for o in bpy.context.scene.objects if o.is_shadow_catcher])
        sky.light_linking.blocker_collection = collect("blockers", train)
    world(by)


class view_light:
    """A view's own daylight and ground, for one that's matched to a photo: its spec's `light` ({sky: "overcast" |
    "sun", sunAt, sunUp, sun, skyLight, skyTurn, exposure}, what isn't said as for any sun or overcast render) and
    `ground` (the hex the floor sends back and the glass and paint mirror), and `surround` (the hex of the buildings
    or trees about, which only glass and paint mirror) up to `surroundUp` degrees, and `blocks` (plain boxes standing
    about, [x0, x1, y0, y1, z0, z1, hex]: platforms, canopies), and `switch` which of the train's own lamps are on in
    that photo: {material name: "#hex" for off, or "glow:#hex:strength"}. A view with none of these is lit as the run is."""

    KEYS = {"sunAt": "SUN_AT", "sunUp": "SUN_UP", "sun": "SUN", "skyLight": "SKY_LIGHT", "skyTurn": "SKY_TURN"}

    def __init__(self, view):
        self.view = view
        spec = VIEW.get(view, {})
        self.light, self.ground = spec.get("light"), spec.get("ground")
        self.surround, self.surround_up = spec.get("surround"), spec.get("surroundUp", 15.0)
        self.blocks = spec.get("blocks", [])
        self.switch = spec.get("switch", {})

    def __enter__(self):
        scene = bpy.context.scene
        self.undo = []
        if self.light:
            names = globals()
            keep = {k: names[k] for k in ("LIGHT", *self.KEYS.values())}
            # The view's own world takes over the bank of cloud's sockets, which would dangle for the next view.
            bank = list(BANK_AT)
            names["LIGHT"] = "sun" if self.light.get("sky") == "sun" else "sky"
            names.update({self.KEYS[k]: v for k, v in self.light.items() if k in self.KEYS})
            hidden = [o for o in scene.objects if o.type == "LIGHT" and not o.hide_render]
            for o in hidden:
                o.hide_render = True
            world_was, exposure_was = scene.world, scene.view_settings.exposure
            before = set(bpy.data.objects)
            lights([])
            new = set(bpy.data.objects) - before
            place_bank(scene.camera, self.view)
            scene.view_settings.exposure = self.light.get("exposure", 0.0)

            def back():
                for o in new:
                    bpy.data.objects.remove(o, do_unlink=True)
                for o in hidden:
                    o.hide_render = False
                scene.world, scene.view_settings.exposure = world_was, exposure_was
                names.update(keep)
                BANK_AT[:] = bank

            self.undo.append(back)
        if self.surround:
            self.undo.append(mirrored_surround(scene, self.surround, self.surround_up))
        # A lamp can be a shadow catcher too.
        floor = [o for o in scene.objects if o.type == "MESH" and o.is_shadow_catcher]
        bpy.context.view_layer.update()
        if floor and not floor[0].hide_render and scene.camera.matrix_world.translation.z < floor[0].matrix_world.translation.z:
            # Taken from below the rails (off a viaduct), and would otherwise be looking through the floor.
            floor[0].hide_render = True
            self.undo.append(lambda: setattr(floor[0], "hide_render", False))
        if self.ground and floor:
            colour = next(n for n in floor[0].data.materials[0].node_tree.nodes if n.type == "BSDF_DIFFUSE").inputs["Color"]
            was, seen = tuple(colour.default_value), floor[0].visible_glossy
            colour.default_value = srgb(self.ground)
            floor[0].visible_glossy = True

            def back_ground():
                colour.default_value, floor[0].visible_glossy = was, seen

            self.undo.append(back_ground)
        if self.blocks:
            self.undo.append(standing_blocks(scene, self.blocks))
        if self.switch:
            self.undo.append(switched(scene, self.switch))

    def __exit__(self, *exc):
        for back in reversed(self.undo):
            back()


def switched(scene, switch):
    """Swaps the materials a view switches, by name. Returns what swaps them back."""
    made, was = {}, []
    for obj in scene.objects:
        for slot in getattr(obj, "material_slots", ()):
            name = slot.material.name if slot.material else None
            if name not in switch:
                continue
            if name not in made:
                made[name], g = new_material(f"switched {name}")
                kind, *rest = switch[name].split(":")
                colour = srgb(rest[0] if rest else kind)
                glow = {"Emission Color": colour, "Emission Strength": float(rest[1])} if rest else {}
                output(g, principled(g, **{"Base Color": colour, "Roughness": 0.2}, **glow).outputs[0])
            was.append((slot, slot.material))
            slot.material = made[name]

    def back():
        for slot, material in was:
            slot.material = material
        for material in made.values():
            bpy.data.materials.remove(material)

    return back


def standing_blocks(scene, blocks):
    """Puts plain matt boxes round the train, which shade it and show in what it mirrors. Returns what takes them away."""
    made, paints = [], {}
    for *ends, colour in blocks:
        if colour not in paints:
            paints[colour] = bpy.data.materials.new(f"block {colour}")
            paints[colour].use_nodes = True
            g = Graph(paints[colour].node_tree)
            g.nodes.clear()
            diffuse = g.node("ShaderNodeBsdfDiffuse")
            diffuse.inputs["Color"].default_value = srgb(colour)
            g.link(diffuse.outputs[0], g.node("ShaderNodeOutputMaterial").inputs[0])
        x0, x1, y0, y1, z0, z1 = ends
        mesh = bpy.data.meshes.new("block")
        mesh.from_pydata([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], [],
                         [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        mesh.materials.append(paints[colour])
        made.append(bpy.data.objects.new("block", mesh))
        scene.collection.objects.link(made[-1])

    def back():
        for o in made:
            mesh = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        for m in paints.values():
            bpy.data.materials.remove(m)

    return back


def mirrored_surround(scene, colour, up):
    """Puts `colour` all round, from below up to `up` degrees, in a copy of the world that only mirrored rays see it
    in: the light on the train stays the sky's. Returns what puts the world back."""
    was = scene.world
    scene.world = was.copy()
    g = Graph(scene.world.node_tree)
    out = next(n for n in scene.world.node_tree.nodes if n.type == "OUTPUT_WORLD").inputs[0]
    sky = out.links[0].from_socket
    way = g.node("ShaderNodeSeparateXYZ")
    g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], way.inputs[0])
    edge = [math.sin(math.radians(up + d)) for d in (-1.5, 1.5)]
    below = g.math("SUBTRACT", 1.0, g.smoothstep(way.outputs["Z"], *edge))
    there = g.node("ShaderNodeBackground")
    there.inputs["Color"].default_value = srgb(colour)
    mix = g.node("ShaderNodeMixShader")
    g.link(g.math("MULTIPLY", g.node("ShaderNodeLightPath").outputs["Is Glossy Ray"], below), mix.inputs[0])
    g.link(sky, mix.inputs[1])
    g.link(there.outputs[0], mix.inputs[2])
    g.link(mix.outputs[0], out)

    def back():
        copy, scene.world = scene.world, was
        bpy.data.worlds.remove(copy)

    return back


def light_up(objects):
    """Lets objects made after the lights (logos) be lit by them too."""
    for obj in objects:
        if obj.type in {"MESH", "CURVE"}:
            bpy.data.collections["lit"].objects.link(obj)


def photographed(g, path, level):
    """What's really round a station, photographed all round: the paint and the glass mirror that and nothing drawn.
    Its open side, the track and the houses beyond it, is turned to face the train's near side. It's as bright
    just over the horizon as SKY_LEVEL says, which is the one number that sets how much of it is mirrored."""
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Linear Rec.709"
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    lat = -90 + (np.arange(h) + 0.5) / h * 180
    light = px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    horizon = float(light[(lat > 2) & (lat < 10)].mean())
    tex = g.node("ShaderNodeTexEnvironment", image=img, interpolation="Cubic")
    turn = g.node("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (0, 0, math.radians(SKY_TURN))
    g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], turn.inputs["Vector"])
    g.link(turn.outputs[0], tex.inputs["Vector"])
    bg = g.node("ShaderNodeBackground")
    g.link(tex.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = level / horizon
    return bg.outputs[0]


def place_bank(cam, view):
    """Puts the view's bank of cloud where the windscreen nearest the camera mirrors, seen from the camera: the line from
    the camera to the middle of that glass, turned about the glass's own slope. Never lower than 10 degrees up."""
    if not BANK_AT:
        return
    direction, width, strength = BANK_AT
    wide, times = BANK if BANK is not None else (VIEW.get(view, {}).get("bank") or (25.0, 0.0))
    if "TRAIN_BANK" in os.environ and not os.environ["TRAIN_BANK"]:
        times = 0.0
    width.default_value, strength.default_value = math.radians(wide), CLOUD_WHITE * times
    car = bpy.data.objects[SCENE["cars"][0]["mesh"]]
    me, to_world = car.data, car.matrix_world
    glass = {i for i, m in enumerate(me.materials) if m and m.name.split(".")[0] == "glass"}
    eye = cam.matrix_world.translation
    ends = {}
    for f in me.polygons:
        if f.material_index in glass:
            n = (to_world.to_3x3() @ f.normal).normalized()
            if abs(n.x) > 0.3:
                c = to_world @ f.center
                end = ends.setdefault(n.x < 0, [Vector(), Vector(), 0.0])
                end[0] += c * f.area
                end[1] += n * f.area
                end[2] += f.area
    if not ends:
        return
    centre, normal, area = min(ends.values(), key=lambda e: (e[0] / e[2] - eye).length)
    centre, normal = centre / area, normal.normalized()
    look = (centre - eye).normalized()
    out = look - 2 * look.dot(normal) * normal
    out.z = max(out.z, math.sin(math.radians(10)))
    direction.default_value = tuple(out.normalized())


def world(by=1.0):
    """What lights and reflects from all round. For light, an overcast sky
    over pale ground, the same at every point of the compass, so shadows
    gather evenly. For reflections, a studio: a dark floor up to a crisp
    horizon, a bright haze over it that thins out upwards, a strip lamp over
    the near side the length of the train, which draws a line of light along
    its shoulder, and a pale wall behind, which the roof catches."""
    w = bpy.data.worlds.new("studio")
    bpy.context.scene.world = w
    g = Graph(w.node_tree)
    g.nodes.clear()
    way = g.node("ShaderNodeSeparateXYZ")
    g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], way.inputs[0])
    across, up = way.outputs["Y"], way.outputs["Z"]
    height = g.math("ADD", 0.5, g.math("MULTIPLY", up, 0.5))

    def sky(stops):
        """A colour by the sine of the angle above the horizon."""
        ramp = g.node("ShaderNodeValToRGB")
        g.link(height, ramp.inputs[0])
        els = ramp.color_ramp.elements
        for k, (z, c) in enumerate(stops):
            e = els[k] if k < 2 else els.new((z + 1) / 2)
            e.position = (z + 1) / 2
            e.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        return ramp.outputs["Color"]

    def background(colour, strength):
        bg = g.node("ShaderNodeBackground")
        g.set(bg.inputs["Strength"], strength)
        g.set(bg.inputs["Color"], colour)
        return bg.outputs[0]

    def between(value, a, b, c, d):
        """0 up to a, 1 from b to c, 0 from d."""
        return g.math("MULTIPLY", g.smoothstep(value, a, b), g.math("SUBTRACT", 1.0, g.smoothstep(value, c, d)))

    if LIGHT == "sun":
        # A blue sky with clouds overhead, which glass mirrors (sky/clear.hdr, made by sky/make.py), turned so the
        # brightest of it is round the sun, whose own light is a lamp.
        img = bpy.data.images.load(CLEAR)
        img.colorspace_settings.name = "Linear Rec.709"
        tex = g.node("ShaderNodeTexEnvironment", image=img, interpolation="Cubic")
        turn = g.node("ShaderNodeMapping")
        turn.inputs["Rotation"].default_value = (0, 0, math.radians(CLEAR_SUN - SUN_AT))
        g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], turn.inputs["Vector"])
        g.link(turn.outputs[0], tex.inputs["Vector"])
        colour = tex.outputs["Color"]
        rgb = g.node("ShaderNodeSeparateColor")
        g.link(colour, rgb.inputs[0])
        blue = g.math("DIVIDE", g.math("SUBTRACT", rgb.outputs[2], rgb.outputs[0]), g.math("MAXIMUM", rgb.outputs[2], 0.001))
        cloud = g.math("SUBTRACT", 1.0, g.smoothstep(blue, 0.08, 0.3))
        gain = 1.0
        # Clouds near the sun are lit through and round their edges, so they're far brighter than those opposite it:
        # SILVER times brighter towards the sun, falling off over SILVER_WIDTH degrees. And BANK, a bank of cloud with
        # the sun on it somewhere else in the sky (across, up, how wide and how many times brighter). The blue isn't.
        bank = None
        for k, (at, up, wide, times) in enumerate([(SUN_AT, SUN_UP, SILVER_WIDTH, SILVER), (0.0, 90.0, 25.0, 0.0)]):
            if k == 0 and times == 1:
                continue
            a, e = math.radians(at), math.radians(up)
            towards = g.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
            g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], towards.inputs[0])
            towards.inputs[1].default_value = (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))
            off = g.math("DIVIDE", g.math("ARCCOSINE", g.math("MAXIMUM", g.math("MINIMUM", towards.outputs["Value"], 1.0), -1.0)), math.radians(wide))
            if k:
                # Where it is, how wide and how bright depend on the view: place_bank sets them.
                BANK_AT[:] = [towards.inputs[1], off.node.inputs[1]]
            near = g.math("EXPONENT", g.math("MULTIPLY", g.math("MULTIPLY", off, off), -1.0))
            if k == 0:
                gain = g.math("ADD", gain, g.math("MULTIPLY", g.math("MULTIPLY", near, cloud), times - 1.0))
            else:
                # The bank is cloud wherever it is, broken up at its edges, as bright as the sky's own clouds times `times`.
                lumps = g.node("ShaderNodeTexNoise")
                lumps.inputs["Scale"].default_value = 6.0
                lumps.inputs["Detail"].default_value = 6.0
                g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], lumps.inputs["Vector"])
                bank = g.math("MULTIPLY", g.smoothstep(g.math("MULTIPLY", near, g.math("ADD", 0.6, lumps.outputs["Fac"])), 0.35, 0.8), CLOUD_WHITE * times)
                BANK_AT.append(bank.node.inputs[1])
        if gain != 1.0:
            bright = g.node("ShaderNodeVectorMath", operation="SCALE")
            g.link(colour, bright.inputs[0])
            g.link(gain, bright.inputs["Scale"])
            colour = bright.outputs[0]
        if bank is not None:
            add = g.node("ShaderNodeVectorMath", operation="ADD")
            g.link(colour, add.inputs[0])
            g.link(bank, add.inputs[1])
            colour = add.outputs[0]
        g.link(background(colour, SKY_BLUE), g.node("ShaderNodeOutputWorld").inputs[0])
        w.cycles.sampling_method = "MANUAL"
        w.cycles.sample_map_resolution = 1024
        return
    if LIGHT == "sky":
        # One sky: what lights the train is what it mirrors, as bright as a photographer would expose it for its paint.
        img = bpy.data.images.load(OVERCAST)
        img.colorspace_settings.name = "Linear Rec.709"
        tex = g.node("ShaderNodeTexEnvironment", image=img, interpolation="Cubic")
        turn = g.node("ShaderNodeMapping")
        turn.inputs["Rotation"].default_value = (0, 0, math.radians(SKY_TURN))
        g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], turn.inputs["Vector"])
        g.link(turn.outputs[0], tex.inputs["Vector"])
        bg = g.node("ShaderNodeBackground")
        g.link(tex.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = SKY_LIGHT * by
        g.link(bg.outputs[0], g.node("ShaderNodeOutputWorld").inputs[0])
        w.cycles.sampling_method = "MANUAL"
        w.cycles.sample_map_resolution = 1024
        return
    ambient = background(sky([(-1.0, 0.30), (0.0, 0.55), (0.25, (0.8, 0.82, 0.85)), (1.0, 1.0)]), AMBIENT)
    # The camera looks down a little, so an upright side mirrors what's just under the level: the horizon is there.
    low = -math.sin(math.radians(VIEW["hero"]["elevation"]))
    haze = background(sky([(-1.0, 0.05), (-0.3, 0.10), (low - 0.04, 0.22), (low - 0.015, 0.24), (low + 0.008, (0.90, 0.93, 0.98)), (0.0, (0.80, 0.84, 0.90)),
                           (0.2, (0.45, 0.49, 0.55)), (0.6, (0.25, 0.28, 0.33)), (1.0, (0.30, 0.33, 0.38))]), REFLECTION)
    near = g.math("SUBTRACT", 1.0, g.smoothstep(across, -0.25, -0.02))
    strip = background((1.0, 0.99, 0.97, 1), g.math("MULTIPLY", g.math("MULTIPLY", between(up, 0.50, 0.56, 0.70, 0.78), near), STRIP))
    wall = background((0.95, 0.97, 1.0, 1), g.math("MULTIPLY", g.math("MULTIPLY", between(up, 0.0, 0.1, 0.35, 0.6), g.smoothstep(across, 0.15, 0.5)), WALL))
    # A small bright lamp over the cab, for a point of light on the nose.
    toward = g.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], toward.inputs[0])
    toward.inputs[1].default_value = Vector((-0.5, -0.5, 0.7)).normalized()
    bulb = background((1.0, 0.98, 0.95, 1), g.math("MULTIPLY", g.smoothstep(toward.outputs["Value"], math.cos(math.radians(7)), math.cos(math.radians(3.5))), SPARKLE))
    if SKY == "studio":
        mirrored = haze
        for lamp in (strip, wall, bulb):
            add = g.node("ShaderNodeAddShader")
            g.link(mirrored, add.inputs[0])
            g.link(lamp, add.inputs[1])
            mirrored = add.outputs[0]
    else:
        mirrored = photographed(g, SKY, SKY_LEVEL)
    pick = g.node("ShaderNodeMixShader")
    g.link(g.node("ShaderNodeLightPath").outputs["Is Glossy Ray"], pick.inputs[0])
    g.link(ambient, pick.inputs[1])
    g.link(mirrored, pick.inputs[2])
    out = g.node("ShaderNodeOutputWorld")
    g.link(pick.outputs[0], out.inputs[0])


# --- The ground ---------------------------------------------------------------------------


def fading(g, shader, x0, x1, fade=4.0):
    """`shader` fading to nothing over `fade` metres at each end of [x0, x1]."""
    pos = g.position()
    shown = g.math("MULTIPLY", g.smoothstep(pos["X"], x0, x0 + fade), g.smoothstep(pos["X"], x1, x1 - fade))
    mix = g.node("ShaderNodeMixShader")
    g.link(shown, mix.inputs[0])
    g.link(g.node("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    g.link(shader, mix.inputs[2])
    return mix.outputs[0]


def track_material(name, x0, x1, colour, roughness, metallic=0.0, stones=False):
    m, g = new_material(name)
    base = colour
    normal = None
    if stones:
        # Ballast: angular stones of a few greys and browns, deep gaps.
        cells = g.node("ShaderNodeTexVoronoi", feature="F1")
        cells.inputs["Scale"].default_value = 22.0
        g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], cells.inputs["Vector"])
        edges = g.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        edges.inputs["Scale"].default_value = 22.0
        g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], edges.inputs["Vector"])
        sep = g.node("ShaderNodeSeparateColor")
        g.link(cells.outputs["Color"], sep.inputs[0])
        base = g.mix(srgb("#5C574F"), srgb("#8C8478"), sep.outputs[0])
        base = g.mix(base, srgb("#4A3A2E"), g.math("MULTIPLY", sep.outputs[1], 0.35))
        gap = g.smoothstep(edges.outputs["Distance"], 0.0, 0.12)
        base = g.mix(srgb("#1E1C1A"), base, gap)
        bump = g.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.8
        bump.inputs["Distance"].default_value = 0.02
        g.link(gap, bump.inputs["Height"])
        normal = bump.outputs["Normal"]
    values = {"Base Color": base, "Roughness": roughness, "Metallic": metallic}
    if normal is not None:
        values["Normal"] = normal
    output(g, fading(g, principled(g, **values).outputs[0], x0, x1))
    return m


def ground():
    x0, x1 = SCENE["extent"][0] - 5, SCENE["extent"][1] + 3
    floor_z = 0.0
    if TRACK:
        head = track_material("rail head", x0, x1, (0.62, 0.62, 0.63, 1), 0.25, 1.0)
        web = track_material("rail", x0, x1, srgb("#4E3B2F"), 0.75, 0.2)
        sleeper = track_material("sleeper", x0, x1, srgb("#8F8A82"), 0.85)
        ballast = track_material("ballast", x0, x1, srgb("#77716A"), 0.95, stones=True)
        for side in (-1, 1):
            y = side * (0.7175 + 0.035)
            box("rail head", x0, x1, y - 0.036, y + 0.036, -0.045, 0.0, head, bevel=0.01)
            box("rail web", x0, x1, y - 0.009, y + 0.009, -0.15, -0.04, web, bevel=0)
            box("rail foot", x0, x1, y - 0.075, y + 0.075, -0.172, -0.15, web, bevel=0.005)
        x = x0
        while x < x1:
            box("sleeper", x, x + 0.26, -1.25, 1.25, -0.37, -0.172, sleeper, bevel=0.02)
            x += 0.65
        # The ballast shoulder, a low trapezoid.
        verts = [(x0, -1.9, -0.55), (x1, -1.9, -0.55), (x1, 1.9, -0.55), (x0, 1.9, -0.55),
                 (x0, -1.45, -0.3), (x1, -1.45, -0.3), (x1, 1.45, -0.3), (x0, 1.45, -0.3)]
        faces = [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]
        me = bpy.data.meshes.new("ballast")
        me.from_pydata(verts, [], faces)
        me.materials.append(ballast)
        link(bpy.data.objects.new("ballast", me))
        floor_z = -0.55
    bpy.ops.mesh.primitive_plane_add(size=1, location=((x0 + x1) / 2, 0, floor_z))
    floor = bpy.context.active_object
    floor.scale = (x1 - x0 + 60, 80, 1)
    floor.is_shadow_catcher = True
    # Reflections see the world's ground, the same under every train, not this.
    floor.visible_glossy = False
    floor.data.materials.append(catcher_material())


# How far in from each edge of the frame the shadow fades to nothing, in
# pixels of the finished render: under the train's end and where the train
# leaves the picture over long enough to look like a shadow's own edge.
SHADOW_FADE_PX = {"left": 90, "right": 66, "foot": 30, "top": 30}
# How much wider than the picture, all round, it is rendered before being
# cropped, in pixels of the finished render: the denoiser leaves junk along
# the edges of what it denoises (alpha up to 50 in a corner, where there
# is nothing), and that belongs outside the picture.
OVERSCAN_PX = 16


def catcher_material():
    """The floor as the camera sees it fades out towards the frame's edges,
    so the shadow never meets one: the floor is wide and the overhead light
    long, and without this the shadow runs out of the picture and is cut
    off in a straight line. Only camera rays see the fade; light bouncing
    off the floor onto the train is the same everywhere. `set_shadow_fade`
    places the fade, in the rendered frame's own units, for each view."""
    m, g = new_material("shadow catcher")
    window = g.node("ShaderNodeSeparateXYZ")
    g.link(g.node("ShaderNodeTexCoord").outputs["Window"], window.inputs[0])
    shown = 1.0
    x, y = window.outputs["X"], window.outputs["Y"]
    for edge, distance in (("left", x), ("right", g.math("SUBTRACT", 1.0, x)), ("foot", y), ("top", g.math("SUBTRACT", 1.0, y))):
        # No fade until a view places one.
        start = g.node("ShaderNodeValue", name=f"fade {edge} start").outputs[0]
        start.default_value = -1.0
        end = g.node("ShaderNodeValue", name=f"fade {edge} end").outputs[0]
        end.default_value = -0.5
        ramp = g.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        g.link(start, ramp.inputs["From Min"])
        g.link(end, ramp.inputs["From Max"])
        g.link(distance, ramp.inputs["Value"])
        shown = g.math("MULTIPLY", shown, ramp.outputs[0])
    camera_ray = g.node("ShaderNodeLightPath").outputs["Is Camera Ray"]
    shown = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", camera_ray, g.math("SUBTRACT", 1.0, shown)))
    mix = g.node("ShaderNodeMixShader")
    g.link(shown, mix.inputs[0])
    g.link(g.node("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    # What Cycles gives a surface with no material, as the floor had before; under the sky it's ground, which sends
    # back as much as the sky's own ground does.
    ground = g.node("ShaderNodeBsdfDiffuse")
    if LIGHT in ("sky", "sun"):
        ground.inputs["Color"].default_value = (0.125, 0.12, 0.113, 1)
    g.link(ground.outputs[0], mix.inputs[2])
    output(g, mix.outputs[0])
    return m


def set_shadow_fade(width, height, margin=0):
    """Fades the shadow out over the SHADOW_FADE_PX pixels inside each edge
    of a width x height picture, rendered with `margin` more all round."""
    m = bpy.data.materials.get("shadow catcher")
    if m is None:
        return
    for edge, fade in SHADOW_FADE_PX.items():
        full = (width if edge in ("left", "right") else height) + 2 * margin
        m.node_tree.nodes[f"fade {edge} start"].outputs[0].default_value = margin / full
        m.node_tree.nodes[f"fade {edge} end"].outputs[0].default_value = (margin + fade * SCALE) / full


class cropped:
    """Renders only `box` of the frame ([x0, y0, x1, y1] in fractions of it from its top left), or all of it for None."""

    def __init__(self, box):
        self.box = box

    def __enter__(self):
        r = bpy.context.scene.render
        if self.box:
            x0, y0, x1, y1 = self.box
            r.use_border, r.use_crop_to_border = True, True
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0

    def __exit__(self, *exc):
        bpy.context.scene.render.use_border = False


class overscan:
    """Widens the render by `margin` pixels all round without moving or
    scaling anything in it: the camera sees the same picture with a border."""

    def __init__(self, cam, margin):
        self.cam, self.margin = cam, margin

    def __enter__(self):
        scene, data = bpy.context.scene, self.cam.data
        w, h = scene.render.resolution_x, scene.render.resolution_y
        self.keep = (w, h, data.sensor_width, data.ortho_scale, data.shift_x, data.shift_y)
        # The sensor fits the width, so a pixel stays the same size when
        # the sensor grows with the width; shifts are in sensor widths.
        k = (w + 2 * self.margin) / w
        scene.render.resolution_x, scene.render.resolution_y = w + 2 * self.margin, h + 2 * self.margin
        data.sensor_width *= k
        data.ortho_scale *= k
        data.shift_x /= k
        data.shift_y /= k
        return self

    def __exit__(self, *exc):
        scene, data = bpy.context.scene, self.cam.data
        w, h, data.sensor_width, data.ortho_scale, data.shift_x, data.shift_y = self.keep
        scene.render.resolution_x, scene.render.resolution_y = w, h


def read_png(path):
    """An 8-bit PNG as (h, w, 4) floats 0..1, top row first."""
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return px


# A lit lamp's glow: how strong it is at the lamp and round it, and how far each reaches, in lamp radii.
GLOW = ((0.85, 1.2), (0.24, 3.2), (0.07, 6.5))
GLOW_COLOUR = (1.0, 0.985, 0.95)
GLOW_FADE_PX = 36


def glows(cam, heads):
    """Each head lamp the camera sees, as (x, y, radius, strength): px from the top left of the picture."""
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    w, h = scene.render.resolution_x, scene.render.resolution_y
    seen, eye = [], cam.matrix_world.translation
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def hidden(start, to):
        """Whether anything that's rendered is in the way. What cut the openings is still about, and isn't."""
        while True:
            hit, at, _, _, obj, _ = scene.ray_cast(depsgraph, start, to)
            if not hit or not obj.hide_render:
                return hit
            start = at + to * 0.001

    for centre, glass, normal, r in heads:
        to = (eye - glass).normalized()
        facing = normal.dot(to)
        if facing < 0.05 or hidden(glass + normal * 0.03, to):
            continue
        at = world_to_camera_view(scene, cam, centre)
        seen.append((at.x * w, (1 - at.y) * h, r * w * cam.data.lens / cam.data.sensor_width / at.z, facing ** 0.5))
    return seen


def glow(px, lamps):
    """Light round each lamp, laid over the picture as a lens would see it: it brightens what's there and shows over nothing too, short of the picture's edges."""
    h, w = px.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w] + 0.5
    light = np.zeros((h, w))
    for x, y, r, strength in lamps:
        d2 = (xs - x) ** 2 + (ys - y) ** 2
        light = np.maximum(light, strength * sum(s * np.exp(-d2 / (reach * r) ** 2) for s, reach in GLOW))
    light = light[..., None]
    a = px[..., 3:]
    inside = (np.minimum(np.minimum(xs, w - xs), np.minimum(ys, h - ys)) / GLOW_FADE_PX).clip(0, 1)[..., None]
    light = light * (a + (1 - a) * inside**2 * (3 - 2 * inside))
    alpha = a + light * (1 - a)
    colour = px[..., :3] * a * (1 - light) + np.array(GLOW_COLOUR) * light
    return np.concatenate([np.where(alpha > 0, colour / np.maximum(alpha, 1e-8), 0), alpha], axis=-1).clip(0, 1)


# How much crisper a picture is made after it's scaled down, and over how far (px).
SHARPEN, SHARPEN_PX = float(os.environ.get("TRAIN_SHARPEN", "0.4")), 0.7


def sharpened(px):
    """The picture with each colour pushed away from what's round it. Only
    the train's own colours count, weighted by how solid they are, so its
    outline gets no halo."""
    reach = int(3 * SHARPEN_PX) + 1
    k = np.exp(-(np.arange(-reach, reach + 1) ** 2) / (2 * SHARPEN_PX**2))
    k /= k.sum()

    def blur(c):
        c = np.pad(c, reach, mode="edge")
        c = np.apply_along_axis(lambda r: np.convolve(r, k, mode="valid"), 1, c)
        return np.apply_along_axis(lambda r: np.convolve(r, k, mode="valid"), 0, c)

    a = px[..., 3]
    round_a = np.maximum(blur(a), 1e-3)
    out = px.copy()
    for i in range(3):
        mean = blur(px[..., i] * a) / round_a
        out[..., i] = (px[..., i] + SHARPEN * (px[..., i] - mean)).clip(0, 1)
    out[..., :3] = np.where(px[..., 3:] > 0, out[..., :3], 0)
    return out


def finish(path, factor, margin, lamps=()):
    """Crops the overscan border off a render and scales it down by a whole
    factor, averaging each block with its colour weighted by alpha, then
    crispens it and lights the lamps."""
    px = read_png(path)
    cut = margin * factor
    if cut:
        px = px[cut:-cut, cut:-cut]
    h, w = px.shape[0] // factor, px.shape[1] // factor
    alpha = px[..., 3:]
    blocks = np.concatenate([px[..., :3] * alpha, alpha], axis=-1).reshape(h, factor, w, factor, 4).mean(axis=(1, 3))
    a = blocks[..., 3:]
    blocks[..., :3] = np.where(a > 0, blocks[..., :3] / np.maximum(a, 1e-8), 0)
    if SHARPEN:
        blocks = sharpened(blocks)
    if lamps:
        blocks = glow(blocks, lamps)
    # A viewer that ignores alpha shows the colour under a clear pixel, so there is none.
    blocks[blocks[..., 3] < 0.5 / 255, :3] = 0
    img = bpy.data.images.new("finished", w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(blocks[::-1], dtype=np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def train_mask(path):
    """Renders the frame again with only the train in it, flat and quick,
    and returns where the train is: the shadow is whatever else has alpha.
    Widened by two pixels, since this pass and the render anti-alias the
    silhouette a little differently and the render is sharpened."""
    scene = bpy.context.scene
    keep = scene.render.filepath
    with flat_albedo():
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
    scene.render.filepath = keep
    train = read_png(path)[..., 3] > 0
    for _ in range(2):
        grown = train.copy()
        grown[1:] |= train[:-1]
        grown[:-1] |= train[1:]
        grown[:, 1:] |= train[:, :-1]
        grown[:, :-1] |= train[:, 1:]
        train = grown
    return train


# The most alpha the shadow may have where it meets the frame's edge, out
# of 255: none, but for the noise the denoiser leaves.
SHADOW_EDGE_ALPHA = 2


def shadow_edge_check(view, path, train):
    """The shadow must fade out before every edge of the frame, or the app
    shows it cut off in a straight line. The train itself may run out of
    the frame (it does, on the right)."""
    alpha = np.round(read_png(path)[..., 3] * 255).astype(np.int32)
    alpha[train] = 0
    edges = {"top": alpha[0], "bottom": alpha[-1], "left": alpha[:, 0], "right": alpha[:, -1]}
    worst = {k: int(v.max()) for k, v in edges.items()}
    report("shadow edges", f"{view}: the shadow fades out before the frame's edges", max(worst.values()) <= SHADOW_EDGE_ALPHA,
           "most shadow alpha at each edge (limit %d): %s" % (SHADOW_EDGE_ALPHA, ", ".join(f"{k} {v}" for k, v in worst.items())))


# --- Cameras --------------------------------------------------------------------------------

# Render sizes, 3x what publish.ts calls their size.
SIZES = {"hero": (1554, 336), "plate": (672, 378), "close": (900, 700), "corner": (900, 900), "side": (1200, 420), "face": (600, 700), "top": (900, 400), "plan": (900, 400)}

# The azimuth of the camera from straight ahead (90 is side on), its
# elevation, the lens, and how far back from the nose the frame reaches;
# the train runs on out of the frame beyond that. As someone on the
# platform sees it come in: from about as high as they are, and near enough
# for its face to be the biggest thing in the picture.
VIEW = {
    "hero": {"azimuth": 52, "elevation": 2, "lens": 65, "frame": "cab+5"},
    "plate": {"azimuth": 48, "elevation": 2, "lens": 65, "frame": 9.5},
    # A close look at the cab end, for checking against photos.
    "close": {"azimuth": 38, "elevation": 4, "lens": 120, "frame": 4.5},
    # The lower corner of the cab end on the near side, close: the regression crop for livery edges.
    "corner": {"azimuth": 45, "elevation": 4, "lens": 120, "frame": 1.3, "below": 2.0, "near": True},
    "side": {"azimuth": 90, "elevation": 0, "lens": None, "frame": 7},
    "face": {"azimuth": 0, "elevation": 0, "lens": None, "frame": 12},
    "top": {"azimuth": 90, "elevation": 89, "lens": None, "frame": 7},
    # Square on from above, where `top` leans a degree and would show one side more than the other.
    "plan": {"azimuth": 90, "elevation": 90, "lens": None, "frame": 7},
}

# The flat side elevation the accuracy checks measure: orthographic, the
# leading car and the next whole, at a fixed scale, every surface its paint
# colour unlit (see flat_albedo).
ELEVATION_PX_PER_M = 80

# Views a class's spec asks for, to match the camera of a reference photo:
# {name: {azimuth, elevation, lens, frame, size: [w, h]}}.
# A view may instead give the camera outright, as scripts/accuracy/match.py
# solves it from a photo: {matrix (camera to world, Blender axes), lens
# (mm on a 36 mm wide sensor), size, flat (render unlit paint colours)}.
for _name, _spec in json.loads(os.environ.get("TRAIN_VIEWS", "{}")).items():
    VIEW[_name] = dict(_spec) if "matrix" in _spec else {k: _spec[k] for k in ("azimuth", "elevation", "lens", "frame")}
    SIZES[_name] = tuple(_spec.get("size", (900, 700)))


def camera_view(cam):
    """bpy_extras' world_to_camera_view, to the bit, as a function of the place alone: the camera's matrix and frame
    are worked out once, not again for each of the million places that framing a train asks about."""
    data = cam.data
    inverse = cam.matrix_world.normalized().inverted()
    corners = [v.copy() for v in data.view_frame(scene=bpy.context.scene)[:3]]
    ortho = data.type == "ORTHO"

    def view(coord):
        co = inverse @ coord
        z = -co.z
        frame = corners
        if not ortho:
            if z == 0.0:
                return Vector((0.5, 0.5, 0.0))
            frame = [-(v / (v.z / z)) for v in frame]
        min_x, max_x = frame[2].x, frame[1].x
        min_y, max_y = frame[1].y, frame[0].y
        return Vector(((co.x - min_x) / (max_x - min_x), (co.y - min_y) / (max_y - min_y), z))

    return view


def outline_points():
    """Points on the train itself, for framing it."""
    pts = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.is_shadow_catcher or obj.hide_render:
            continue
        if obj.name.startswith(("rail", "sleeper", "ballast")):
            continue
        step = 7 if obj.name.startswith("car") else 1
        m = obj.matrix_world
        verts = obj.data.vertices
        pts.extend(m @ verts[i].co for i in range(0, len(verts), step))
    return pts


def elevation_camera():
    """An orthographic camera square onto the near side, framing the leading
    car and the next exactly, ELEVATION_PX_PER_M pixels to the metre."""
    scene = bpy.context.scene
    cars = SCENE["cars"][:2]
    x0 = SCENE["extent"][0] - 0.4
    x1 = cars[-1]["x0"] + cars[-1]["length"] + 0.4
    y0, y1 = -0.3, SCENE["heights"]["roof"] + 0.5
    w, h = round((x1 - x0) * ELEVATION_PX_PER_M), round((y1 - y0) * ELEVATION_PX_PER_M)
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = 100
    data = bpy.data.cameras.new("elevation")
    data.type = "ORTHO"
    data.sensor_fit = "HORIZONTAL"
    data.ortho_scale = x1 - x0
    obj = link(bpy.data.objects.new("elevation", data))
    scene.camera = obj
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 1, 0)).to_track_quat("-Z", "Y")
    obj.location = Vector(((x0 + x1) / 2, -40, (y0 + y1) / 2))
    return obj


def write_camera(obj, path):
    """What a render's camera was, so a point on the train can be found in
    the image: scripts/accuracy projects feature boxes with it."""
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    data = obj.data
    info = {
        "width": scene.render.resolution_x,
        "height": scene.render.resolution_y,
        "type": data.type,
        "lens": data.lens,
        "sensor": data.sensor_width,
        "orthoScale": data.ortho_scale,
        "shift": [data.shift_x, data.shift_y],
        # World to camera, row-major. Blender's axes: X = x back from the
        # nose, Y = z across (the near side negative), Z = y up.
        "worldToCamera": [list(row) for row in obj.matrix_world.inverted()],
        # Where each car starts along the train, x back from the nose tip.
        "cars": [{"x0": c["x0"], "length": c["length"]} for c in SCENE["cars"]],
    }
    with open(path, "w") as f:
        json.dump(info, f, indent=1)


class flat_albedo:
    """Every material shows its paint colour, unlit and unweathered, through
    a Standard view transform, so a pixel's colour is the livery's hex: the
    `albedo` node a material marks, else its Principled BSDF's base colour."""

    def __enter__(self):
        scene = bpy.context.scene
        self.keep = (scene.view_settings.view_transform, scene.view_settings.exposure, scene.render.filter_size,
                     scene.cycles.samples, scene.cycles.use_denoising)
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.exposure = 0
        scene.render.filter_size = 0.01
        scene.cycles.samples, scene.cycles.use_denoising = 4, False
        self.swaps = []
        for mat in bpy.data.materials:
            if not mat.node_tree:
                continue
            nodes, links = mat.node_tree.nodes, mat.node_tree.links
            out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
            if out is None:
                continue
            source = None
            marked = nodes.get("albedo")
            if marked is not None and marked.inputs[0].is_linked:
                source = marked.inputs[0].links[0].from_socket
            emit = nodes.new("ShaderNodeEmission")
            if source is None:
                bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
                base = bsdf.inputs["Base Color"] if bsdf else None
                if base is not None and base.is_linked:
                    source = base.links[0].from_socket
                elif base is not None:
                    emit.inputs["Color"].default_value = base.default_value
                else:
                    emit.inputs["Color"].default_value = (0, 0, 0, 1)
            if source is not None:
                links.new(source, emit.inputs["Color"])
            surface = out.inputs["Surface"]
            before = surface.links[0].from_socket if surface.is_linked else None
            links.new(emit.outputs[0], surface)
            self.swaps.append((mat, emit, before))
        self.hidden = [o for o in scene.objects if o.type == "LIGHT" or o.is_shadow_catcher]
        for o in self.hidden:
            o.hide_render = True
        world = scene.world
        self.world_strength = None
        bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None) if world else None
        if bg is not None:
            self.world_strength = (bg, bg.inputs["Strength"].default_value)
            bg.inputs["Strength"].default_value = 0
        return self

    def __exit__(self, *exc):
        scene = bpy.context.scene
        for mat, emit, before in self.swaps:
            out = next(n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
            if before is not None:
                mat.node_tree.links.new(before, out.inputs["Surface"])
            mat.node_tree.nodes.remove(emit)
        for o in self.hidden:
            o.hide_render = False
        if self.world_strength:
            bg, v = self.world_strength
            bg.inputs["Strength"].default_value = v
        (scene.view_settings.view_transform, scene.view_settings.exposure, scene.render.filter_size,
         scene.cycles.samples, scene.cycles.use_denoising) = self.keep


# A hero's train starts this far in from the left, with at least this much above and below it (less where a pantograph stands up), px.
HERO_LEFT, HERO_CLEAR, HERO_HEAD = 30, 22, 14.5


def settle(cam, data, pts, direction, centre, w, h):
    """A short train fills the frame's height before its width: back off
    until there's room over and under it, then put its nose as far from the
    left as every other train's (a railcar alone goes in the middle)."""

    def box():
        bpy.context.view_layer.update()
        view = camera_view(cam)
        seen = [view(p) for p in pts]
        return min(s.x for s in seen) * w, max(s.x for s in seen) * w, min(s.y for s in seen) * h, max(s.y for s in seen) * h

    _, _, low, high = box()
    room = h - 2 * HERO_CLEAR
    if high - low > room:
        cam.location -= direction * (cam.location - centre).length * ((high - low) / room - 1)
    left, right, low, high = box()
    if left > HERO_LEFT * 1.5:
        data.shift_x = (left - HERO_LEFT) / w if len(SCENE["cars"]) > 1 else ((left + right) / 2 - w / 2) / w
        data.shift_y = ((low + high) / 2 - h / 2) / w


def headroom(cam, data, pts, direction, centre, w, h):
    """Gives room to what stands further back than what's framed and higher (a pantograph on the second car):
    backs off till the frame holds it and the train's foot, then lifts the view to it. The second car still
    runs out of the frame, as every train's does: the nose goes a little further in if it would end in it."""

    def seen(points):
        bpy.context.view_layer.update()
        view = camera_view(cam)
        at = [view(p) for p in points]
        return [(s.x * w, s.y * h) for s in at]

    def top():
        return max(y for x, y in seen(outline_points()) if 0 <= x <= w)

    if top() <= h - HERO_HEAD:
        return
    tall, room = top() - min(y for _, y in seen(pts)), h - 2 * HERO_HEAD
    if tall > room:
        cam.location -= direction * (cam.location - centre).length * (tall / room - 1)
        data.shift_x += (min(x for x, _ in seen(pts)) - HERO_LEFT) / w
    data.shift_y += (top() - (h - HERO_HEAD)) / w
    rear = [p for p in outline_points() if p.x > SCENE["extent"][1] - 0.1]
    near = min(p.y for p in rear)
    end = min(x for x, _ in seen([p for p in rear if p.y < 0.8 * near]))
    if len(SCENE["cars"]) > 1 and 0 < w + 2 - end < 2 * HERO_LEFT:
        data.shift_x -= (w + 2 - end) / w


def run_off(cam, data, pts, w, h):
    """Every train of more than one car leaves the picture on the right: goes in closer on one that would end in it, its nose
    and its middle where they were, as far as there's room over and under it."""
    if len(SCENE["cars"]) < 2:
        return

    def seen(points):
        bpy.context.view_layer.update()
        view = camera_view(cam)
        return [(s.x * w, s.y * h) for s in (view(p) for p in points)]

    def at(points):
        xs, ys = zip(*seen(points))
        return min(xs), (min(ys) + max(ys)) / 2

    rear = [p for p in outline_points() if p.x > SCENE["extent"][1] - 0.1]
    near = min(p.y for p in rear)
    rear = [p for p in rear if p.y < 0.8 * near]
    end = min(x for x, _ in seen(rear))
    nose, middle = at(pts)
    if end >= w + 2:
        return
    shown = [y for x, y in seen(outline_points()) if 0 <= x <= w]
    data.lens *= min((w + 2 - nose) / (end - nose), (h - 2 * HERO_HEAD) / (max(shown) - min(shown)))
    x, y = at(pts)
    data.shift_x += (x - nose) / w
    data.shift_y += (y - middle) / w


def around(view):
    """What stood round the train in a matched photo, as a view gives it (`around`: boxes [x0, x1, y0, y1, z0, z1] in a
    colour): a platform, its canopy, the wall behind. The photo shows them, so they aren't drawn in the render, but they're
    there for the train to mirror and be shaded by, in the same light as it. Returns them, to be taken away after."""
    made = []
    sun = bpy.data.objects.get("sun")
    if sun is not None:
        # Where the sun was when the photo was taken, [degrees round from +X towards +Y, degrees up], or SUN_AT and SUN_UP.
        at, up = (math.radians(v) for v in VIEW.get(view, {}).get("sun") or (SUN_AT, SUN_UP))
        sun.rotation_quaternion = (-Vector((math.cos(up) * math.cos(at), math.cos(up) * math.sin(at), math.sin(up)))).to_track_quat("-Z", "Y")
    for k, part in enumerate(VIEW.get(view, {}).get("around") or []):
        x0, x1, y0, y1, z0, z1 = part["box"]
        m, g = new_material(f"around{k}")
        output(g, principled(g, **{"Base Color": srgb(part["color"]), "Roughness": part.get("roughness", 0.85)}).outputs[0])
        obj = box(f"around{k}", x0, x1, y0, y1, z0, z1, m, bevel=0.0)
        # They cast no shadow: the floor, which keeps the train's shadow to lay over the photo, would keep theirs too.
        obj.visible_camera = obj.visible_shadow = False
        made.append(obj)
    # So what lies in the shadow of something over it in the photo (a platform under its canopy, `shaded`) is kept out
    # of the sun's light, as that would do; the sky still lights it.
    shaded = [o for o, part in zip(made, VIEW.get(view, {}).get("around") or []) if part.get("shaded")]
    if sun is not None and shaded:
        out = bpy.data.collections.new(f"in shade {view}")
        for o in shaded:
            out.objects.link(o)
        for entry in out.collection_objects:
            entry.light_linking.link_state = "EXCLUDE"
        sun.light_linking.receiver_collection = out
    elif sun is not None:
        sun.light_linking.receiver_collection = None
    return made


def camera(view):
    if view == "elevation":
        return elevation_camera()
    scene = bpy.context.scene
    spec = VIEW[view]
    if "matrix" in spec:
        from mathutils import Matrix
        w, h = (side * SCALE for side in SIZES[view])
        scene.render.resolution_x, scene.render.resolution_y = w, h
        scene.render.resolution_percentage = 100
        data = bpy.data.cameras.new(view)
        data.sensor_fit = "HORIZONTAL"
        data.sensor_width = 36.0
        data.lens = spec["lens"]
        data.shift_x, data.shift_y = spec.get("shift", (0, 0))
        data.clip_start, data.clip_end = 0.05, 1000
        obj = link(bpy.data.objects.new(view, data))
        obj.matrix_world = Matrix(spec["matrix"])
        scene.camera = obj
        return obj
    w, h = (side * SCALE for side in SIZES[view])
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = 100
    data = bpy.data.cameras.new(view)
    if spec["lens"]:
        data.lens = spec["lens"]
    else:
        data.type = "ORTHO"
    data.sensor_fit = "HORIZONTAL"
    obj = link(bpy.data.objects.new(view, data))
    scene.camera = obj
    az, el = math.radians(spec["azimuth"]), math.radians(spec["elevation"])
    direction = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), -math.sin(el)))
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = direction.to_track_quat("-Z", "Y")
    reach = spec["frame"]
    if view == "hero" and SCENE.get("heroReach"):
        reach = SCENE["heroReach"]
    if isinstance(reach, str):
        reach = SCENE["cars"][0]["length"] + float(reach.split("+")[1])
    pts = [p for p in outline_points() if p.x < SCENE["extent"][0] + reach]
    if "below" in spec:
        pts = [p for p in pts if p.z < spec["below"] and (not spec.get("near") or p.y < 0)]
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    co, scale = obj.camera_fit_coords(depsgraph, [c for p in pts for c in p])
    if spec["lens"]:
        # Back off a little so the train has room inside the frame.
        centre = sum(pts, Vector()) / len(pts)
        obj.location = Vector(co) - direction * (Vector(co) - centre).length * 0.04
        if view == "hero":
            settle(obj, data, pts, direction, centre, w, h)
            headroom(obj, data, pts, direction, centre, w, h)
            run_off(obj, data, pts, w, h)
    else:
        data.ortho_scale = scale * 1.05
        obj.location = Vector(co) - direction * 40
    if DEBUG:
        exec(open(DEBUG).read())
    return obj


# --- The gap check ---------------------------------------------------------------------------


def id_check(out):
    """Renders the cab end with every material a flat colour of its own and
    no anti-aliasing, then looks for the body's colour showing through
    between two other regions: a sliver where two areas of livery meant to
    meet don't. Writes the ID image beside the renders."""
    scene = bpy.context.scene
    keep = {k: getattr(scene.cycles, k) for k in ("samples", "use_denoising")}
    keep_filter, keep_transform = scene.render.filter_size, scene.view_settings.view_transform
    camera("close")
    scene.render.resolution_x, scene.render.resolution_y = 1800, 1400
    scene.cycles.samples, scene.cycles.use_denoising = 1, False
    scene.render.filter_size = 0.01
    scene.view_settings.view_transform = "Standard"

    # One flat colour per material.
    # Slots belong to the object or, shared, to its mesh: each is swapped once.
    originals, flats, ids, seen = [], {}, {}, set()
    for obj in scene.objects:
        if obj.type not in {"MESH", "CURVE"} or obj.is_shadow_catcher:
            continue
        for k, slot in enumerate(obj.material_slots):
            owner = obj.data if slot.link == "DATA" else obj
            if (owner.name, type(owner).__name__, k) in seen:
                continue
            seen.add((owner.name, type(owner).__name__, k))
            mat = slot.material
            if mat is None:
                continue
            if mat.name not in flats:
                k = len(flats) + 1
                colour = ((k * 37) % 255 / 255, (k * 91) % 255 / 255, (k * 173) % 255 / 255, 1)
                m, g = new_material(f"id {mat.name}")
                emit = g.node("ShaderNodeEmission")
                emit.inputs["Color"].default_value = colour
                output(g, emit.outputs[0])
                flats[mat.name] = m
                ids[mat.name] = tuple(round(c * 255) for c in colour[:3])
            originals.append((slot, mat))
            slot.material = flats[mat.name]
    path = f"{out}-ids.png"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

    img = bpy.data.images.load(path)
    w, h = img.size
    px = (np.array(img.pixels[:]).reshape(h, w, 4) * 255).round().astype(np.int32)
    code = px[:, :, 0] * 65536 + px[:, :, 1] * 256 + px[:, :, 2]
    code[px[:, :, 3] < 128] = -1
    body = ids.get("body")
    flagged = 0
    if body is not None:
        body_code = body[0] * 65536 + body[1] * 256 + body[2]
        for k in (1, 2):
            for axis in (0, 1):
                a, b = np.roll(code, k, axis=axis), np.roll(code, -k, axis=axis)
                sliver = (code == body_code) & (a != body_code) & (b != body_code) & (a >= 0) & (b >= 0)
                flagged += int(sliver.sum())
    report("gaps", "body colour showing between regions", flagged == 0, f"{flagged} pixels in the ID pass at {w}x{h}")

    for slot, mat in originals:
        slot.material = mat
    for k, v in keep.items():
        setattr(scene.cycles, k, v)
    scene.render.filter_size, scene.view_settings.view_transform = keep_filter, keep_transform


# --- The model on its own ----------------------------------------------------------------------


def grey(path):
    """Renders the train from the camera set, in one grey with no paint and no floor, to judge its shape by."""
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.is_shadow_catcher:
            obj.hide_render = True
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light, shading.color_type, shading.single_color = "STUDIO", "SINGLE", (0.55, 0.55, 0.55)
    # Creases and joints darkened, or a shallow one is lost in the one colour.
    shading.show_cavity, shading.cavity_type = True, "BOTH"
    shading.cavity_valley_factor = shading.curvature_ridge_factor = shading.curvature_valley_factor = 2
    scene.display.render_aa = "16"
    scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def save_model(path):
    """Saves the train as it would be rendered, for a scene of its own elsewhere: every modifier applied, what only
    cut or measured it and the floor gone, its pictures packed in. Beside it, <path>.json has its extent and its
    width."""
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    gone = [o for o in scene.objects if o.hide_render or o.is_shadow_catcher]
    # Every mesh is evaluated before any changes, while what cuts it is still there.
    made = {o: bpy.data.meshes.new_from_object(o.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)
            for o in scene.objects if o.type == "MESH" and o.modifiers and o not in gone}
    for obj, mesh in made.items():
        obj.modifiers.clear()
        obj.data = mesh
    placed = {o: o.matrix_world.copy() for o in scene.objects if o not in gone}
    for obj in gone:
        bpy.data.objects.remove(obj, do_unlink=True)
    for obj, matrix in placed.items():
        obj.matrix_world = matrix
    for light in [o for o in scene.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(light, do_unlink=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=path)
    json.dump({"extent": SCENE["extent"], "width": SCENE["width"]}, open(f"{path}.json", "w"))
