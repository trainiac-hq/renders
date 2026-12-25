"""Renders the banner at the top of the README: trains built by train.py, side by side on parallel tracks with their
noses towards the camera, on a summer's day with woods behind.

    Blender -b --factory-startup --python banner.py -- <out.jpg> <train.blend>...

Each .blend is a train saved by train.py with TRAIN_BLEND, and <train.blend>.json beside it has its width. They stand
left to right in the order given. BANNER_SAMPLES (128 by default) sets the quality and BANNER_SCALE (1 by
default) the size, a half for a quick look.
"""

import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
OUT, BLENDS = argv[0], argv[1:]
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = int(os.environ.get("BANNER_SAMPLES", "128"))
SCALE = float(os.environ.get("BANNER_SCALE", "1"))
SIZE = (3000, 1000)
# The JPEG may be no bigger than this.
MOST_BYTES = 600_000
# Rendered at twice the size and scaled down, as train.py does: edges come out crisp where the denoiser alone would soften them.
SUPERSAMPLE = int(os.environ.get("BANNER_SUPERSAMPLE", "2"))

# Track centres, as close as tracks side by side without platforms between them are laid.
SPACING = float(os.environ.get("BANNER_SPACING", "3.6"))
# The camera: how far it's turned from looking straight up the tracks (degrees, to the left), how far it is from the
# middle of the row of noses, how high above the rails, and how much room is left round the row (a share of the width).
AZIMUTH = float(os.environ.get("BANNER_AZIMUTH", "35"))
DISTANCE = float(os.environ.get("BANNER_DISTANCE", "50"))
HEIGHT = float(os.environ.get("BANNER_HEIGHT", "2.4"))
MARGIN = float(os.environ.get("BANNER_MARGIN", "0.04"))
FOOT = float(os.environ.get("BANNER_FOOT", "0.24"))
# How much of the train behind its nose has to be in the picture.
SEEN = 14.0
# Where the trains stand along their tracks: not quite in line, as trains at a terminus stop short of the buffers by
# different amounts. Metres back from the line, repeating.
STOPS = (0.0, 0.7, 0.3, 1.0, 0.5, 0.1, 0.8, 0.3, 0.6, 0.0, 0.4, 0.9, 0.2, 0.6)

# How the rails, sleepers and ballast are, as studio.ground has them: the rail head on 0, the gauge, the sleepers' pitch.
GAUGE_HEAD = 0.7175 + 0.035
SLEEPER_TOP, SLEEPER_FOOT, SLEEPER_PITCH = -0.172, -0.37, 0.65
BALLAST = -0.30
TRACK_FROM, TRACK_TO = -120.0, 80.0
# How far the flat top of the ballast reaches past the outer tracks, and its shoulder down to the grass: how wide, how deep.
BED_EDGE = 2.4
SHOULDER = (1.2, 0.35)
# The sun and sky, as studio.py's sun has them (TRAIN_LIGHT=sun): which way round the sun is (degrees from +X, the way the
# trains point back, towards +Y, the camera's left), how high, how bright and how warm, and how bright the blue sky is.
SUN_AT = float(os.environ.get("BANNER_SUN_AT", "145"))
SUN_UP = float(os.environ.get("BANNER_SUN_UP", "24"))
SUN = float(os.environ.get("TRAIN_SUN", "4.4"))
SUN_COLOUR = (1.0, 0.93, 0.82)
SKY_BLUE = float(os.environ.get("TRAIN_SKY_BLUE", "0.5"))
# Which way round clear.hdr's brightest sky is before it's turned (studio.CLEAR_SUN).
CLEAR_SUN = -39.6
# How many sprigs of leaves fill each cubic metre of a tree's crown.
SPRIGS = float(os.environ.get("BANNER_SPRIGS", "10"))

scene = bpy.context.scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def srgb(hex_colour):
    h = hex_colour.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def link(obj):
    scene.collection.objects.link(obj)
    return obj


# --- The trains ------------------------------------------------------------------------------


def offset_positions(material, by):
    """A train's textures are laid on by where each point is in the world (common.projection), so where it's moved
    to, each position its material reads is moved back by as much."""
    tree = material.node_tree
    if tree is None:
        return
    for node in [n for n in tree.nodes if n.bl_idname == "ShaderNodeNewGeometry"]:
        out = node.outputs["Position"]
        for l in list(out.links):
            back = tree.nodes.new("ShaderNodeVectorMath")
            back.operation = "SUBTRACT"
            back.inputs[1].default_value = by
            tree.links.new(out, back.inputs[0])
            # Taking the input's place, the new link takes the old one away.
            tree.links.new(back.outputs[0], l.to_socket)


def place(path, y, x):
    """Puts the train saved at `path` on the track `y` across, its nose `x` back from the line. Returns its width."""
    with bpy.data.libraries.load(path, link=False) as (there, here):
        here.objects = list(there.objects)
    objects = [o for o in here.objects if o is not None]
    by = Vector((x, y, 0.0))
    for obj in objects:
        link(obj)
        if obj.parent is None:
            obj.location += by
    for material in {s.material for o in objects for s in o.material_slots if s.material}:
        offset_positions(material, by)
    return json.load(open(f"{path}.json"))["width"]


# --- The ground ------------------------------------------------------------------------------


def material(name):
    m = bpy.data.materials.new(name)
    m.node_tree.nodes.clear()
    return m, m.node_tree.nodes, m.node_tree.links


def noise(nodes, links, scale, detail=6.0, roughness=0.6, stretch=(1, 1, 1), kind="FBM"):
    n = nodes.new("ShaderNodeTexNoise")
    n.noise_type = kind
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = tuple(1 / s for s in stretch)
    links.new(nodes.new("ShaderNodeNewGeometry").outputs["Position"], mapping.inputs["Vector"])
    links.new(mapping.outputs[0], n.inputs["Vector"])
    return n.outputs["Fac"]


def mix(nodes, links, a, b, factor):
    n = nodes.new("ShaderNodeMix")
    n.data_type, n.clamp_factor = "RGBA", True
    for socket, v in ((n.inputs[6], a), (n.inputs[7], b), (n.inputs[0], factor)):
        if isinstance(v, (tuple, float, int)):
            socket.default_value = v
        else:
            links.new(v, socket)
    return n.outputs[2]


def ramp(nodes, links, value, lo, hi):
    n = nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
    links.new(value, n.inputs["Value"])
    return n.outputs[0]


def ballast_material():
    """Ballast: angular stones of a few greys and browns, deep gaps between them; how big, how brown and how dark
    they are changes slowly from place to place, as tracks are topped up at different times and rust runs off rails."""
    m, nodes, links = material("ballast")
    position = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    size = nodes.new("ShaderNodeMath")
    size.operation = "MULTIPLY_ADD"
    links.new(noise(nodes, links, 0.08, detail=2), size.inputs[0])
    size.inputs[1].default_value, size.inputs[2].default_value = 14.0, 15.0
    stones = []
    for feature in ("F1", "DISTANCE_TO_EDGE"):
        v = nodes.new("ShaderNodeTexVoronoi")
        v.feature = feature
        v.inputs["Randomness"].default_value = 0.9
        links.new(position, v.inputs["Vector"])
        links.new(size.outputs[0], v.inputs["Scale"])
        stones.append(v)
    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(stones[0].outputs["Color"], sep.inputs[0])
    old = noise(nodes, links, 0.05, detail=3)
    base = mix(nodes, links, srgb("#6A655D"), srgb("#958D80"), sep.outputs[0])
    base = mix(nodes, links, base, srgb("#5A4636"), ramp(nodes, links, old, 0.45, 0.75))
    rust = nodes.new("ShaderNodeMath")
    rust.operation = "MULTIPLY"
    links.new(sep.outputs[1], rust.inputs[0])
    links.new(ramp(nodes, links, noise(nodes, links, 0.6, detail=4), 0.4, 0.8), rust.inputs[1])
    base = mix(nodes, links, base, srgb("#4A382B"), rust.outputs[0])
    gap = ramp(nodes, links, stones[1].outputs["Distance"], 0.0, 0.14)
    base = mix(nodes, links, srgb("#1E1C1A"), base, gap)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.7
    bump.inputs["Distance"].default_value = 0.03
    links.new(gap, bump.inputs["Height"])
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(base, bsdf.inputs["Base Color"])
    links.new(ramp(nodes, links, noise(nodes, links, 3.0, detail=3), 0.2, 0.8), bsdf.inputs["Roughness"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def plain_material(name, colour, roughness, metallic=0.0, vary=0.25):
    """One colour, shine and metal, with how dark and how rough it is changing along it."""
    m, nodes, links = material(name)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    patch = noise(nodes, links, 0.7, detail=5, stretch=(4, 1, 1))
    dark = tuple(c * (1 - vary) for c in colour[:3]) + (1.0,)
    links.new(mix(nodes, links, dark, colour, patch), bsdf.inputs["Base Color"])
    shine = nodes.new("ShaderNodeMapRange")
    links.new(noise(nodes, links, 2.0, detail=4), shine.inputs["Value"])
    shine.inputs["To Min"].default_value, shine.inputs["To Max"].default_value = roughness * 0.7, min(1.0, roughness * 1.3)
    links.new(shine.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = metallic
    links.new(bsdf.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def box(name, x0, x1, y0, y1, z0, z1, mat):
    me = bpy.data.meshes.new(name)
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def track(y, head, rail, sleeper):
    """One track: its two rails and a sleeper repeated under them all the way."""
    for side in (-1, 1):
        r = y + side * GAUGE_HEAD
        box("rail head", TRACK_FROM, TRACK_TO, r - 0.036, r + 0.036, -0.045, 0.0, head)
        box("rail web", TRACK_FROM, TRACK_TO, r - 0.009, r + 0.009, -0.15, -0.04, rail)
        box("rail foot", TRACK_FROM, TRACK_TO, r - 0.075, r + 0.075, -0.172, -0.15, rail)
    one = box("sleeper", TRACK_FROM, TRACK_FROM + 0.26, y - 1.25, y + 1.25, SLEEPER_FOOT, SLEEPER_TOP, sleeper)
    repeat = one.modifiers.new("along", "ARRAY")
    repeat.use_relative_offset, repeat.use_constant_offset = False, True
    repeat.constant_offset_displace = (SLEEPER_PITCH, 0, 0)
    repeat.count = int((TRACK_TO - TRACK_FROM) / SLEEPER_PITCH)


def ground(ys):
    """The tracks on a bed of ballast with sloping shoulders, and grass all round it."""
    head = plain_material("rail head", (0.62, 0.62, 0.63, 1), 0.25, 1.0, vary=0.1)
    rail = plain_material("rail", srgb("#4E3B2F"), 0.75, 0.2)
    sleeper = plain_material("sleeper", srgb("#8F8A82"), 0.85, vary=0.3)
    for y in ys:
        track(y, head, rail, sleeper)
    # The bed: flat over the tracks, then down a shoulder to the grass.
    y0, y1 = min(ys) - BED_EDGE, max(ys) + BED_EDGE
    x0, x1 = TRACK_FROM, TRACK_TO + BED_EDGE
    low = BALLAST - SHOULDER[1]
    out = SHOULDER[0]
    verts = [(x0, y0, BALLAST), (x1, y0, BALLAST), (x1, y1, BALLAST), (x0, y1, BALLAST),
             (x0, y0 - out, low), (x1 + out, y0 - out, low), (x1 + out, y1 + out, low), (x0, y1 + out, low)]
    faces = [(0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2)]
    me = bpy.data.meshes.new("ballast")
    me.from_pydata(verts, [], faces)
    me.materials.append(ballast_material())
    link(bpy.data.objects.new("ballast", me))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, low + 0.01))
    grass = bpy.context.active_object
    grass.name = "grass"
    grass.scale = (6000, 6000, 1)
    grass.data.materials.append(grass_material())


def grass_material():
    """Summer grass: greens of several shades in patches, drier and yellower in places, never one colour."""
    m, nodes, links = material("grass")
    patch = noise(nodes, links, 0.15, detail=5)
    fine = noise(nodes, links, 6.0, detail=8, roughness=0.7)
    dry = noise(nodes, links, 0.04, detail=3)
    base = mix(nodes, links, srgb("#3E5A22"), srgb("#64802F"), patch)
    base = mix(nodes, links, base, srgb("#8C8A45"), ramp(nodes, links, dry, 0.55, 0.8))
    base = mix(nodes, links, srgb("#2A3D17"), base, ramp(nodes, links, fine, 0.25, 0.65))
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.05
    links.new(fine, bump.inputs["Height"])
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(base, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


# --- Trees -------------------------------------------------------------------------------------


def leaves_material(name, colour):
    """Leaves: a green that changes from clump to clump (Object Info's random), lit through from behind a little."""
    m, nodes, links = material(name)
    info = nodes.new("ShaderNodeObjectInfo")
    light = tuple(min(1.0, c * 1.6) for c in colour[:3]) + (1.0,)
    dark = tuple(c * 0.55 for c in colour[:3]) + (1.0,)
    base = mix(nodes, links, dark, light, info.outputs["Random"])
    base = mix(nodes, links, base, srgb("#7A7A2E"), ramp(nodes, links, noise(nodes, links, 0.6, detail=3), 0.6, 0.85))
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(base, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Diffuse Roughness"].default_value = 0.5
    # Light through the leaves from behind, as the sun shows on a tree's edge.
    translucent = nodes.new("ShaderNodeBsdfTranslucent")
    links.new(base, translucent.inputs["Color"])
    both = nodes.new("ShaderNodeMixShader")
    both.inputs[0].default_value = 0.25
    links.new(bsdf.outputs[0], both.inputs[1])
    links.new(translucent.outputs[0], both.inputs[2])
    links.new(both.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def bark_material():
    m, nodes, links = material("bark")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(mix(nodes, links, srgb("#3A332B"), srgb("#5E564B"), noise(nodes, links, 4.0, stretch=(1, 1, 6))), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    links.new(bsdf.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def shape(name, make, mat, collection):
    """An object of a mesh that `make` builds into a bmesh, in a collection of its own."""
    bm = bmesh.new()
    make(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    return obj


def clump_mesh(rng, mat):
    """A sprig: a dozen leaves at all angles within half a metre, which a crown is filled with by the thousand."""
    verts, faces = [], []
    for _ in range(12):
        centre = Vector(rng.normal(0.0, 0.18, 3))
        turn = Vector(rng.normal(0.0, 1.0, 3)).normalized().to_track_quat("Z", "Y")
        size = rng.uniform(0.7, 1.3)
        first = len(verts)
        verts.append(tuple(centre))
        for k in range(6):
            t = k * math.tau / 6
            verts.append(tuple(centre + turn @ Vector((0.1 * size * math.cos(t), 0.055 * size * math.sin(t), 0.0))))
        faces += [(first, first + 1 + k, first + 1 + (k + 1) % 6) for k in range(6)]
    me = bpy.data.meshes.new("sprig")
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    return bpy.data.objects.new("sprig", me)


def tree_kind(n, rng, bark, bush=False):
    """A tree (or a bush) of its own shape, in a collection to stand anywhere: a trunk, and a crown of several lumps,
    each filled with sprigs of leaves through its whole volume, so its edge is ragged and the sky shows through it
    in places, round a dark core where the leaves are too thick to see past."""
    c = bpy.data.collections.new(f"tree {n}")
    height = rng.uniform(2.0, 3.5) if bush else rng.uniform(10.0, 20.0)
    spread = height * (rng.uniform(0.45, 0.7) if bush else rng.uniform(0.22, 0.38))
    colour = srgb(rng.choice(["#3A5420", "#44602A", "#33491C", "#4C6629", "#2E4520", "#55692F"]))
    green = leaves_material(f"leaves {n}", colour)
    core = leaves_material(f"core {n}", tuple(v * 0.35 for v in colour[:3]) + (1.0,))
    sprig = clump_mesh(rng, green)
    if not bush:
        trunk = shape("trunk", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=height * 0.03, radius2=height * 0.012, depth=height * 0.75), bark, c)
        trunk.location = (rng.uniform(-0.3, 0.3), 0, height * 0.375)
    crown_low = 0.0 if bush else rng.uniform(0.25, 0.4) * height
    for k in range(int(rng.integers(2, 4) if bush else rng.integers(4, 8))):
        r = spread * rng.uniform(0.45, 0.75)
        at = Vector((rng.uniform(-0.5, 0.5) * spread, rng.uniform(-0.5, 0.5) * spread, crown_low + r + rng.uniform(0.0, 1.0) * max(0.0, height - crown_low - 2 * r)))
        squash = (1.0, rng.uniform(0.85, 1.15), rng.uniform(0.7, 1.0))
        inner = shape("core", lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r * 0.6), core, c)
        inner.location, inner.scale = at, squash
        knobs = bpy.data.textures.new(f"knobs {n} {k}", "CLOUDS")
        knobs.noise_scale = r * 0.4
        d = inner.modifiers.new("knobs", "DISPLACE")
        d.texture, d.strength = knobs, r * 0.3
        lump = shape("lump", lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r), green, c)
        lump.location, lump.scale = at, squash
        p = lump.modifiers.new("sprigs", "PARTICLE_SYSTEM")
        s = p.particle_system.settings
        s.type, s.frame_start, s.frame_end, s.lifetime = "EMITTER", 1, 1, 10000
        s.count = int(SPRIGS * (4 / 3) * math.pi * r ** 3 * squash[1] * squash[2])
        s.emit_from, s.distribution, s.use_emit_random = "VOLUME", "RAND", True
        s.physics_type = "NO"
        s.normal_factor = 0.0
        s.render_type, s.instance_object = "OBJECT", sprig
        lump.show_instancer_for_render = False
        s.particle_size, s.size_random = rng.uniform(0.9, 1.3), 0.5
        s.use_rotations, s.rotation_mode, s.rotation_factor_random = True, "GLOB_X", 1.0
        p.particle_system.seed = int(rng.integers(0, 10000))
    return c


def trees(ys):
    """Woods along the back, well past the end of the tracks, and down each side beyond a line of bushes: trees of
    several kinds, heights and greens, never in a row, so the trains stand in front of a summer's day."""
    rng = np.random.default_rng(11)
    bark = bark_material()
    kinds = [tree_kind(n, rng, bark) for n in range(7)]
    bushes = [tree_kind(n + 7, rng, bark, bush=True) for n in range(4)]
    edge = max(ys) + BED_EDGE + SHOULDER[0], min(ys) - BED_EDGE - SHOULDER[0]

    def stand(kind, x, y, scale):
        e = bpy.data.objects.new("tree", None)
        e.instance_type, e.instance_collection = "COLLECTION", kind
        e.location = (x, y, BALLAST - SHOULDER[1])
        e.rotation_euler = (0, 0, rng.uniform(0, math.tau))
        e.scale = (scale, scale, scale * rng.uniform(0.85, 1.15))
        link(e)

    for _ in range(220):
        stand(kinds[rng.integers(len(kinds))], rng.uniform(TRACK_TO + 40, TRACK_TO + 180), rng.uniform(-170, 170), rng.uniform(0.75, 1.25))
    for side, near in ((1, edge[0]), (-1, edge[1])):
        for _ in range(70):
            stand(kinds[rng.integers(len(kinds))], rng.uniform(0, TRACK_TO + 40), near + side * rng.uniform(14, 60), rng.uniform(0.75, 1.25))
        for _ in range(45):
            stand(bushes[rng.integers(len(bushes))], rng.uniform(0, TRACK_TO + 40), near + side * rng.uniform(7, 12), rng.uniform(0.7, 1.4))


# --- The sky -----------------------------------------------------------------------------------


def world():
    """A clear summer sky with a few clouds (sky/clear.hdr, as studio.world's sun has it), turned so its brightest part is
    round the sun, and the sun itself as a lamp: low, warm and in front of the trains, off to the camera's left, so their
    faces are in it and their near sides catch it."""
    w = bpy.data.worlds.new("summer")
    scene.world = w
    nodes, links = w.node_tree.nodes, w.node_tree.links
    nodes.clear()
    img = bpy.data.images.load(os.path.join(HERE, "..", "pipeline", "sky", "clear.hdr"))
    img.colorspace_settings.name = "Linear Rec.709"
    tex = nodes.new("ShaderNodeTexEnvironment")
    tex.image, tex.interpolation = img, "Cubic"
    turn = nodes.new("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (0, 0, math.radians(CLEAR_SUN - SUN_AT))
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"], turn.inputs["Vector"])
    links.new(turn.outputs[0], tex.inputs["Vector"])
    bg = nodes.new("ShaderNodeBackground")
    links.new(tex.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = SKY_BLUE
    links.new(bg.outputs[0], nodes.new("ShaderNodeOutputWorld").inputs[0])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 1024
    a, e = math.radians(SUN_AT), math.radians(SUN_UP)
    d = bpy.data.lights.new("sun", "SUN")
    d.energy, d.color, d.angle = SUN, SUN_COLOUR, math.radians(0.53)
    sun = bpy.data.objects.new("sun", d)
    sun.rotation_mode = "QUATERNION"
    sun.rotation_quaternion = (-Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))).to_track_quat("-Z", "Y")
    link(sun)


# --- The camera ----------------------------------------------------------------------------------


def camera(corners):
    """Level, so upright edges stay upright, turned AZIMUTH from straight up the tracks, DISTANCE from the middle of
    the row of noses. The lens takes in every train's face and its first metres, and the picture is shifted up or
    down so the row sits a little below the middle, with sky over it."""
    turn = math.radians(AZIMUTH)
    ahead = Vector((math.cos(turn), -math.sin(turn), 0.0))
    eye = Vector((0.0, 0.0, HEIGHT)) - ahead * DISTANCE
    data = bpy.data.cameras.new("banner")
    cam = link(bpy.data.objects.new("banner", data))
    cam.location = eye
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = ahead.to_track_quat("-Z", "Y")
    scene.camera = cam
    bpy.context.view_layer.update()
    inverse = cam.matrix_world.inverted()
    # Each corner as it falls on a picture plane one unit in front: x across, y up.
    seen = []
    for p in corners:
        q = inverse @ p
        seen.append((q.x / -q.z, q.y / -q.z))
    xs, ys = [s[0] for s in seen], [s[1] for s in seen]
    left, right, bottom, top = min(xs), max(xs), min(ys), max(ys)
    # Ground under the row, FOOT of the picture's height, and at least room enough over it.
    foot = FOOT
    width = max((right - left) / (1 - 2 * MARGIN), (top - bottom) / (1 - foot - 2 * MARGIN) * SIZE[0] / SIZE[1])
    height = width * SIZE[1] / SIZE[0]
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 36.0
    data.lens = 36.0 / width
    data.shift_x = (left + right) / 2 / width
    data.shift_y = (bottom - foot * height + height / 2) / width
    data.clip_end = 3000
    print(f"banner: lens {data.lens:.1f} mm, shift {data.shift_x:.3f} {data.shift_y:.3f}, the row {(top - bottom) / height:.0%} of the height", flush=True)
    return cam


# --- Rendering -----------------------------------------------------------------------------------


def render():
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL" if sys.platform == "darwin" else "OPTIX"
    prefs.get_devices()
    prefs.kernel_optimization_level = "OFF"
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.seed = 7
    scene.render.film_transparent = False
    scene.render.filter_size = 1.2
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = float(os.environ.get("BANNER_EXPOSURE", "0"))
    w, h = round(SIZE[0] * SCALE), round(SIZE[1] * SCALE)
    scene.render.resolution_x, scene.render.resolution_y = w * SUPERSAMPLE, h * SUPERSAMPLE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    # The render before it's scaled down, kept beside the trains' .blend files.
    big = os.path.join(os.path.dirname(os.path.abspath(BLENDS[0])), "banner-full.png")
    scene.render.filepath = big
    print("banner: rendering", flush=True)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(big)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h * SUPERSAMPLE, w * SUPERSAMPLE, 4)
    px = px.reshape(h, SUPERSAMPLE, w, SUPERSAMPLE, 4).mean(axis=(1, 3))
    px[..., 3] = 1.0
    small = bpy.data.images.new("banner", w, h, alpha=False)
    small.pixels.foreach_set(np.ascontiguousarray(px, dtype=np.float32).ravel())
    # The pixels are already as they're seen: saved as they are, with nothing more done to them.
    scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0.0
    # The best JPEG that's small enough.
    for quality in range(92, 40, -4):
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.quality = quality
        small.save_render(OUT, scene=scene)
        if os.path.getsize(OUT) <= MOST_BYTES:
            break
    print(f"banner: {OUT}, {os.path.getsize(OUT)} bytes at quality {quality}", flush=True)


# Blender's y is to the left as the camera looks up the tracks, so the first train is at the most y.
ys = [((len(BLENDS) - 1) / 2 - i) * SPACING for i in range(len(BLENDS))]
corners = []
for i, (path, y) in enumerate(zip(BLENDS, ys)):
    x = STOPS[i % len(STOPS)]
    half = place(path, y, x) / 2
    for cx in (x, x + SEEN):
        for cy in (y - half, y + half):
            for cz in (BALLAST, 4.3):
                corners.append(Vector((cx, cy, cz)))
ground(ys)
trees(ys)
world()
camera(corners)
render()
