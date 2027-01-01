"""Materials: lacquered paint carrying the livery, dark glass with the saloon
dimly behind it, rubber, metal and the running gear's grime. Weathering is procedural (height, ambient occlusion,
noise in world space), so it lands the same way on every class."""

import math
import os

import bpy
import numpy as np

from common import FEATURES, H, SCENE, SRC, Graph, from_tip, image, new_material, output, principled, projection, srgb

# How much lacquer is over the paint, and how deep its ripples are (metres).
COAT = float(os.environ.get("TRAIN_COAT", "1.0"))
RIPPLE = float(os.environ.get("TRAIN_RIPPLE", "0.003"))
# A saloon window as it looks by day. Through its dark glass, dimly: the far side's windows, the seats (or the poles,
# where those stand along the sides) and the ceiling's light. On it: the sky along its top, and a slant of light.
DARK_GLASS, FAR_WINDOW = (0.028, 0.032, 0.038, 1), (0.045, 0.050, 0.056, 1)
FAR_SEAT, NEAR_SEAT = (0.024, 0.027, 0.033, 1), (0.019, 0.022, 0.028, 1)
POLES = {"yellow": (0.070, 0.054, 0.024, 1), "steel": (0.060, 0.063, 0.066, 1)}
WARM, SKY, GLINT = (0.030, 0.021, 0.011, 1), (0.064, 0.079, 0.097, 1), (0.012, 0.015, 0.019, 1)
# What a window mirrors where a livery asks for it (Livery.mirror).
MIRROR_SKY, MIRROR_GROUND = (0.22, 0.28, 0.36, 1), (0.028, 0.036, 0.026, 1)
# How much of what's inside shows.
INSIDE = float(os.environ.get("TRAIN_INSIDE", "1.0"))
# How brightly the head lamps shine.
LAMPS = float(os.environ.get("TRAIN_LAMPS", "2.5"))
GRIME = srgb("#3A3228")
# What running gear is the colour of, whatever it was painted: brake dust.
BRAKE_DUST = srgb(SCENE.get("brakeDust") or "#403D39")


def weathered(g, colour, z, amount=1.0, dusty=True):
    """Colour with the dirt a train in service carries: grime rising from the
    solebar, dirt settled in joints and corners, a little roof staining.
    Grime only darkens (a DARKEN mix): paint darker than the grime itself,
    a black bumper say, stays as it is rather than turning brown."""
    # Grime rising from the bottom of the body, patchy.
    low = g.math("SUBTRACT", 1.0, g.smoothstep(z, H["bottom"] - 0.1, H["bottom"] + 1.1))
    patchy = g.math("ADD", 0.55, g.math("MULTIPLY", g.noise(1.4, detail=6), 0.6))
    grime = g.math("MULTIPLY", g.math("MULTIPLY", low, patchy), 0.45 * amount)
    colour = g.mix(colour, GRIME, grime, blend="DARKEN")
    # Dirt in panel joints, round doors and windows: where light can't reach.
    ao = g.node("ShaderNodeAmbientOcclusion", samples=8, only_local=True)
    ao.inputs["Distance"].default_value = 0.06
    crevice = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, ao.outputs["AO"]), 0.55 * amount)
    colour = g.mix(colour, GRIME, crevice, blend="DARKEN")
    # Faint streaks down the sides and staining along the roof.
    streaks = g.noise(5.0, stretch=(0.35, 0.35, 3.0), detail=3)
    colour = g.mix(colour, GRIME, g.math("MULTIPLY", g.math("MAXIMUM", g.math("SUBTRACT", streaks, 0.5), 0.0), 0.12 * amount), blend="DARKEN")
    # Fine specks of road dirt, thickest low down and at the front.
    specks = g.smoothstep(g.noise(70.0, detail=1), 0.66, 0.72)
    low_front = g.math("MAXIMUM", low, g.math("SUBTRACT", 1.0, g.smoothstep(g.position()["X"], 0.0, 3.0)))
    colour = g.mix(colour, GRIME, g.math("MULTIPLY", g.math("MULTIPLY", specks, low_front), 0.3 * amount * SCENE.get("roadSpecks", 1.0)), blend="DARKEN")
    roof = g.smoothstep(z, H["cantrail"] - 0.05, H["cantrail"] + 0.2)
    stain = g.math("MULTIPLY", roof, g.math("MULTIPLY", g.noise(1.2, stretch=(4.0, 1.0, 1.0), detail=5), 0.35 * amount))
    colour = g.mix(colour, GRIME, stain, blend="DARKEN")
    if SPOTS:
        # Pale spots where rain has dried on the nose (Livery.spots): over dark paint only, as yellow hides them.
        spots = g.smoothstep(g.noise(55.0, detail=1), 0.7, 0.74)
        nose = g.math("SUBTRACT", 1.0, g.smoothstep(g.position()["X"], 1.0, 4.0))
        colour = g.mix(colour, srgb("#8C918C"), g.math("MULTIPLY", g.math("MULTIPLY", spots, nose), SPOTS * amount), blend="LIGHTEN")
    if dusty:
        colour = dust(g, colour, z, amount)
    if WEAR:
        # The train cards' wear.paint: no paint is one colour all over. It's blotchy at a few sizes and washed down in
        # streaks, and a thin film of dust lies over all of it, black included, thickest low down.
        tone = g.math("ADD", 1.0, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(1.7, detail=7, roughness=0.68), 0.5), 0.12 * WEAR))
        tone = g.math("ADD", tone, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(9.0, detail=9, roughness=0.78), 0.5), 0.2 * WEAR))
        tone = g.math("ADD", tone, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(170.0, detail=3), 0.5), 0.15 * WEAR))
        wash = g.noise(30.0, stretch=(1.0, 1.0, 50.0), detail=4, roughness=0.65)
        tone = g.math("ADD", tone, g.math("MULTIPLY", g.math("SUBTRACT", wash, 0.5), 0.07 * WEAR))
        scaled = g.node("ShaderNodeVectorMath", operation="SCALE")
        g.set(scaled.inputs[0], tuple(colour[:3]) if isinstance(colour, tuple) else colour)
        g.link(tone, scaled.inputs["Scale"])
        film = g.math("ADD", 0.02, g.math("ADD", g.math("MULTIPLY", low, 0.10), g.math("MULTIPLY", wash, 0.03)))
        colour = g.mix(scaled.outputs[0], srgb("#7A736A"), g.math("MULTIPLY", film, WEAR))
    return colour, g.math("ADD", grime, crevice)


def dust(g, colour, z, amount=1.0):
    """Brake and track dust settles on everything low down and at the front, in patches. Over black it's what shows
    most: a bumper in service is a dusty dark grey, never black."""
    if not DUST:
        return colour
    low = g.math("SUBTRACT", 1.0, g.smoothstep(z, H["bottom"] - 0.1, H["bottom"] + 1.1))
    low_front = g.math("MAXIMUM", low, g.math("SUBTRACT", 1.0, g.smoothstep(g.position()["X"], 0.0, 3.0)))
    patches = g.math("MULTIPLY", low_front, g.math("ADD", 0.5, g.math("MULTIPLY", g.noise(3.0, detail=6, roughness=0.6), 0.8)))
    return g.mix(colour, DUST_COLOUR, g.math("MULTIPLY", g.math("ADD", 0.02, g.math("MULTIPLY", patches, 0.12)), DUST * amount))


# How much brake and track dust a train carries, 0 to 1, and its colour.
DUST = float(os.environ.get("TRAIN_DUST", "0"))
DUST_COLOUR = srgb("#7A736A")


# How many pale spots dried rain leaves on a nose, 0 to 1 (Livery.spots).
SPOTS = float(SCENE.get("spots") or 0)


# How much of the train cards' paint wear (blotches, streaks, a film of dust) a train has, 0 to 1.
WEAR = float(os.environ.get("TRAIN_WEAR", "0"))


def albedo_of(g, colour):
    """Marks a material's paint colour before weathering, for the flat
    elevation the accuracy checks measure (studio.flat_albedo)."""
    if isinstance(colour, tuple):
        rgb = g.node("ShaderNodeRGB")
        rgb.outputs[0].default_value = colour
        colour = rgb.outputs[0]
    n = g.node("NodeReroute", name="albedo", label="albedo")
    g.link(colour, n.inputs[0])


# How bare steel looks: how much of a mirror it is, how dull, and how much duller it is along the car than up it.
STEEL_METAL = float(os.environ.get("TRAIN_STEEL_METAL", "0.6"))
STEEL_ROUGH = float(os.environ.get("TRAIN_STEEL_ROUGH", "0.34"))


def steel_shader(g, colour, z, height=None):
    """Brushed stainless steel: it mirrors what's round it dimly, smeared up
    and down since its grain runs along the car, and each sheet of it a
    little its own way. `height` is how far out it's pressed, for its ribs."""
    base, dirt = weathered(g, colour, z, 0.7)
    grain = g.noise(26.0, stretch=(40.0, 1.0, 1.0), detail=3)
    sheet = g.noise(0.5, stretch=(1.0, 1.0, 2.5), detail=1)
    base = g.mix(base, (0.0, 0.0, 0.0, 1), g.math("MULTIPLY", grain, 0.10))
    rough = g.math("ADD", STEEL_ROUGH, g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", grain, 0.5), 0.16), g.math("MULTIPLY", g.math("SUBTRACT", sheet, 0.5), 0.12)))
    rough = g.math("ADD", rough, g.math("MULTIPLY", dirt, 0.2), clamp=True)
    brushed = g.node("ShaderNodeBump")
    brushed.inputs["Strength"].default_value = 0.25
    brushed.inputs["Distance"].default_value = 0.0006
    g.link(grain, brushed.inputs["Height"])
    normal = brushed.outputs["Normal"]
    if height is not None:
        ribs = g.node("ShaderNodeBump")
        ribs.inputs["Strength"].default_value = 1.0
        ribs.inputs["Distance"].default_value = SCENE["steel"]["ribs"]
        g.link(height, ribs.inputs["Height"])
        g.link(normal, ribs.inputs["Normal"])
        normal = ribs.outputs["Normal"]
    return principled(g, **{"Base Color": base, "Metallic": STEEL_METAL, "Roughness": rough, "Specular IOR Level": 0.5, "Normal": normal})


def steel(name, colour):
    """Bare steel by itself, for what's made of it but isn't the body."""
    m, g = new_material(name)
    albedo_of(g, colour)
    output(g, steel_shader(g, colour, g.position()["Z"]).outputs[0])
    return m


def body(head_on=False):
    """The bodyshell: livery from the textures, nose features from the side
    or front view by which faces the point more squarely, satin paint over
    faint orange peel, weathered. `head_on`: the front view alone, for a
    front cut back further than its nose is deep."""
    m, g = new_material("front" if head_on else "body")
    tex = SCENE["textures"]
    side_uv = projection(g, tex["side"], "side")
    front_uv = projection(g, tex["front"], "front")
    albedo = image(g, "side-albedo.png", side_uv, colour=True)
    glass_s, seams_s, louvres = image(g, "side-mat.png", side_uv)[:3]
    tip = from_tip(g)
    sn = image(g, "side-nose.png", projection(g, tex["sideNose"], "side", tip))
    fn = image(g, "front-nose.png", front_uv)
    fm = image(g, "front-mat.png", front_uv)

    # How squarely a point faces forward rather than sideways, 1 on the face
    # and 0 on the flanks. Both views carry the same features where they
    # meet, so this only chooses the sharper projection; it changes smoothly
    # so nothing shows where it turns.
    geo = g.node("ShaderNodeNewGeometry")
    normal = g.node("ShaderNodeSeparateXYZ")
    g.link(geo.outputs["Normal"], normal.inputs[0])
    pos = g.position()
    lean = g.math("SUBTRACT", g.math("ABSOLUTE", normal.outputs["X"]), g.math("ABSOLUTE", normal.outputs["Y"]))
    ahead = g.smoothstep(lean, -0.2, 0.2)
    forward = g.smoothstep(g.math("MULTIPLY", normal.outputs["X"], -1.0), -0.05, 0.2)
    on_nose = g.math("SUBTRACT", 1.0, g.smoothstep(tip, SCENE["noseLength"] - 0.5, SCENE["noseLength"]))
    zone = image(g, "side-zone.png", projection(g, tex["sideNose"], "side", tip))[0]
    w = g.math("MULTIPLY", g.math("MULTIPLY", g.math("MULTIPLY", ahead, forward), on_nose), zone)
    if head_on:
        w = g.math("MAXIMUM", w, 1.0)

    panel, dark, screen, lamp = (g.mixf(sn[i], fn[i], w) for i in range(4))
    gangway = g.math("MULTIPLY", fm[0], w)
    seams = g.math("MAXIMUM", seams_s, g.math("MULTIPLY", fm[1], w), clamp=True)

    c = SCENE["colours"]
    # The face's own colour, and the shapes painted on it, are mixed in
    # together where the front view takes over: mixing the face colour in
    # first and the shapes after would show the face colour wherever the
    # views blend, round a corner where a shape carries on as the side's paint.
    face_colour = g.node("ShaderNodeTexImage", image=bpy.data.images.load(os.path.join(SRC, "front-albedo.png")), interpolation="Linear", extension="EXTEND")
    face_colour.image.colorspace_settings.name = "sRGB"
    face_colour.image.alpha_mode = "STRAIGHT"
    g.link(front_uv, face_colour.inputs["Vector"])
    front_paint = g.mix(srgb(c["face"]), face_colour.outputs["Color"], face_colour.outputs["Alpha"])
    colour = g.mix(albedo, front_paint, w)
    colour = g.mix(colour, srgb(c["panel"]), panel)
    # Shapes painted on a flat face in their own colours, over the panel.
    fa = g.node("ShaderNodeTexImage", image=bpy.data.images.load(os.path.join(SRC, "front-albedo.png")), interpolation="Linear", extension="EXTEND")
    fa.image.colorspace_settings.name = "sRGB"
    fa.image.alpha_mode = "STRAIGHT"
    g.link(front_uv, fa.inputs["Vector"])
    colour = g.mix(colour, fa.outputs["Color"], g.math("MULTIPLY", fa.outputs["Alpha"], w))
    # Lamps are modelled, set in housings; whatever of their outline the
    # housing's cut leaves on the paint is housing too.
    colour = g.mix(colour, srgb(c["dark"]), g.math("MAXIMUM", g.math("MAXIMUM", dark, lamp), g.math("MULTIPLY", louvres, 0.7)))
    colour = g.mix(colour, srgb(c["gangway"]), gangway)
    colour = g.mix(colour, (0.02, 0.02, 0.022, 1), g.math("MULTIPLY", seams, 0.5))
    unweathered = colour
    colour, dirt = weathered(g, colour, pos["Z"], dusty=False)

    # Satin paint: rough, with a little variation from panel to panel.
    variation = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(0.8, detail=2), 0.5), 0.12)
    rough = g.math("ADD", 0.64, variation)
    rough = g.mixf(rough, 0.56, panel)
    rough = g.mixf(rough, 0.45, g.math("MAXIMUM", dark, lamp))
    rough = g.math("ADD", rough, g.math("MULTIPLY", dirt, 0.25), clamp=True)

    # Seams pressed in, and the faintest orange peel.
    peel = g.node("ShaderNodeBump")
    peel.inputs["Strength"].default_value = 0.05
    peel.inputs["Distance"].default_value = 0.0004
    g.link(g.noise(260.0, detail=2), peel.inputs["Height"])
    bump = g.node("ShaderNodeBump", invert=True)
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.003
    g.link(seams, bump.inputs["Height"])
    g.link(peel.outputs["Normal"], bump.inputs["Normal"])
    normal_out = bump.outputs["Normal"]

    coat = lacquer(g, dirt)
    black = None
    if BLACK_GLASS:
        # What's black on a nose is mostly black glass, or as glossy as glass (the train cards' crossrail.glass_black): no
        # light comes back out of it, and it mirrors with hard edges.
        split = g.node("ShaderNodeSeparateColor")
        g.link(colour, split.inputs[0])
        most = g.math("MAXIMUM", split.outputs[0], g.math("MAXIMUM", split.outputs[1], split.outputs[2]))
        least = g.math("MINIMUM", split.outputs[0], g.math("MINIMUM", split.outputs[1], split.outputs[2]))
        # Black is dark and grey: a dark green or a navy is paint, however dark.
        grey = g.math("SUBTRACT", 1.0, g.smoothstep(g.math("DIVIDE", g.math("SUBTRACT", most, least), g.math("MAXIMUM", most, 0.001)), 0.25, 0.45))
        # A bumper is paint, though: the glass is from the solebar up.
        up = g.smoothstep(pos["Z"], H["bottom"] + 0.2, H["bottom"] + 0.3)
        black = g.math("MULTIPLY", g.math("MULTIPLY", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, g.smoothstep(most, 0.03, 0.06)), grey), on_nose), up)
        colour = g.mix(colour, (0.006, 0.006, 0.007, 1), black)
        rough = g.mixf(rough, 0.2, black)
        coat["Coat Weight"] = g.math("MAXIMUM", coat["Coat Weight"], black)
        coat["Coat Roughness"] = g.mixf(coat["Coat Roughness"], 0.012, black)
        # Only its smooth face mirrors: under it there's nothing that shines, or the bright sky's blur would make it grey.
        shine = g.mixf(0.2, 0.0, black)
        if SCENE.get("blackCoat") is not None:
            coat["Coat Weight"] = g.mixf(coat["Coat Weight"], SCENE["blackCoat"], black)
            coat["Coat Roughness"] = g.mixf(coat["Coat Roughness"], 0.08, black)
            rough = g.mixf(rough, 0.6, black)
    else:
        shine = 0.2
    if SCENE["features"].get("moulding"):
        # A rubber moulding over the cab end (Form.moulding): no lacquer, and satin.
        rubbery = g.math("SUBTRACT", 1.0, g.smoothstep(pos["X"], SCENE["features"]["moulding"] - 0.004, SCENE["features"]["moulding"] + 0.004))
        coat["Coat Weight"] = g.math("MULTIPLY", coat["Coat Weight"], g.math("SUBTRACT", 1.0, rubbery))
        rough = g.mixf(rough, 0.7, rubbery)
    coat = uneven(g, coat, black)
    if SCENE.get("roofMatt"):
        # The roof's grey and the joints drawn on it, but not its red or white.
        split = g.node("ShaderNodeSeparateColor")
        g.link(unweathered, split.inputs[0])
        most = g.math("MAXIMUM", split.outputs[0], g.math("MAXIMUM", split.outputs[1], split.outputs[2]))
        least = g.math("MINIMUM", split.outputs[0], g.math("MINIMUM", split.outputs[1], split.outputs[2]))
        dull = g.math("SUBTRACT", 1.0, g.smoothstep(g.math("SUBTRACT", most, least), 0.04, 0.09))
        dull = g.math("MULTIPLY", dull, g.math("SUBTRACT", 1.0, g.smoothstep(most, 0.36, 0.46)))
        dull = g.math("MULTIPLY", dull, g.smoothstep(pos["Z"], H["cantrail"] - 0.1, H["cantrail"]))
        coat["Coat Weight"] = g.math("MULTIPLY", coat["Coat Weight"], g.math("SUBTRACT", 1.0, dull))
        rough = g.mixf(rough, 0.9, dull)
        shine = g.mixf(shine, 0.04, dull)
    if SCENE.get("frameMatt"):
        # The black painted round a side's windows: its coat would mirror the sky at a glance, and show it grey.
        split = g.node("ShaderNodeSeparateColor")
        g.link(unweathered, split.inputs[0])
        most = g.math("MAXIMUM", split.outputs[0], g.math("MAXIMUM", split.outputs[1], split.outputs[2]))
        dull = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, g.smoothstep(most, 0.015, 0.03)), g.math("SUBTRACT", 1.0, on_nose))
        dull = g.math("MULTIPLY", dull, g.math("SUBTRACT", 1.0, g.smoothstep(pos["Z"], H["cantrail"] - 0.2, H["cantrail"] - 0.15)))
        coat["Coat Weight"] = g.math("MULTIPLY", coat["Coat Weight"], g.math("SUBTRACT", 1.0, dull))
        rough = g.mixf(rough, 0.6, dull)
        shine = g.mixf(shine, 0.08, dull)
    colour = dust(g, colour, pos["Z"])
    paint = principled(g, **{"Base Color": as_paint(g, colour), "Roughness": rough, "Specular IOR Level": shine, "Normal": normal_out, **coat})
    if SCENE.get("steel"):
        # Where the body's colour is its steel's, there's no paint on it.
        ss = image(g, "side-steel.png", side_uv)
        bare = g.mixf(ss[0], image(g, "front-steel.png", front_uv)[0], w)
        for over in (panel, dark, lamp, gangway):
            bare = g.math("MULTIPLY", bare, g.math("SUBTRACT", 1.0, over))
        metal = steel_shader(g, unweathered, pos["Z"], g.math("MULTIPLY", ss[1], g.math("SUBTRACT", 1.0, w)))
        both = g.node("ShaderNodeMixShader")
        g.link(bare, both.inputs[0])
        g.link(paint.outputs[0], both.inputs[1])
        g.link(metal.outputs[0], both.inputs[2])
        paint = both
    # Painted-on glass, for flush glazing the model doesn't cut: on a long
    # nose's windscreen, say.
    screen_colour = SCENE["features"]["face"].get("screenColour")
    glass = glass_shader(g, normal_out, g.mix(srgb(c["glass"]), srgb(screen_colour), screen) if screen_colour else None)
    glazed = g.math("MAXIMUM", glass_s, screen)
    albedo_of(g, g.mix(unweathered, srgb(SCENE["colours"]["glass"]), glazed))
    s = g.node("ShaderNodeMixShader")
    g.link(glazed, s.inputs[0])
    g.link(paint.outputs[0], s.inputs[1])
    g.link(glass.outputs[0], s.inputs[2])
    out = s.outputs[0]
    if GLASS == "clear":
        # Its inside, which is seen through a clear windscreen, is a cab's pale grey lining, not paint.
        lining = principled(g, **{"Base Color": srgb("#8E9092"), "Roughness": 0.8, "Specular IOR Level": 0.3})
        inner = g.node("ShaderNodeMixShader")
        g.link(g.node("ShaderNodeNewGeometry").outputs["Backfacing"], inner.inputs[0])
        g.link(out, inner.inputs[1])
        g.link(lining.outputs[0], inner.inputs[2])
        out = inner.outputs[0]
    output(g, out)
    return m


# The most of the light that falls on it any paint sends back: white paint, about 70% (the train cards' measurements).
WHITE = float(os.environ.get("TRAIN_WHITE", "0.70"))


def as_paint(g, colour):
    """A colour as paint can be: no channel of it sends back more than WHITE, and its hue is kept."""
    if not WHITE:
        return colour
    split = g.node("ShaderNodeSeparateColor", mode="HSV")
    g.set(split.inputs[0], colour)
    join = g.node("ShaderNodeCombineColor", mode="HSV")
    g.link(split.outputs[0], join.inputs[0])
    g.link(split.outputs[1], join.inputs[1])
    g.link(g.math("MINIMUM", split.outputs[2], WHITE), join.inputs[2])
    return join.outputs[0]


def paint(name, colour, painted=False):
    """Plain satin paint in one colour, weathered like the body."""
    m, g = new_material(name)
    pos = g.position()
    albedo_of(g, colour)
    base, dirt = weathered(g, colour, pos["Z"])
    rough = g.math("ADD", 0.56, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(0.8, detail=2), 0.5), 0.1))
    rough = g.math("ADD", rough, g.math("MULTIPLY", dirt, 0.25), clamp=True)
    output(g, principled(g, **{"Base Color": as_paint(g, base), "Roughness": rough, "Specular IOR Level": 0.2, **(uneven(g, lacquer(g, dirt)) if painted else lacquer(g, dirt))}).outputs[0])
    return m


def matte(name, colour):
    """Paint with no clear coat over it, as a roof's is."""
    m, g = new_material(name)
    pos = g.position()
    albedo_of(g, colour)
    base, _ = weathered(g, colour, pos["Z"])
    output(g, principled(g, **{"Base Color": as_paint(g, base), "Roughness": 0.75, "Specular IOR Level": 0.15}).outputs[0])
    return m


def sheets(g):
    """How far a side stands off flat, in metres: nothing on a train is. Each sheet between two frames and two seams
    is dished its own way and by its own amount, and leans a little, so what's mirrored wanders and jumps from one to
    the next; over that, waves as long as an arm and ripples as long as a hand, stronger in some places than others.
    The nose is moulded, so it has only the long waves. (From the train cards' measurements of a real side: sheets
    lean by 2 to 4 thousandths, waves 1, ripples 0.3 to 0.5.)"""
    pos = g.position()
    x, z = pos["X"], pos["Z"]
    # Sides of long extrusions have no sheets along them: each strip runs the car's length, and its waves are long.
    extruded = SCENE.get("extruded")
    along, up = g.math("DIVIDE", x, 30.0 if extruded else SHEET[0]), g.math("DIVIDE", z, SHEET[1])
    fx, fz = g.math("FRACT", along), g.math("FRACT", up)
    cell = g.node("ShaderNodeCombineXYZ")
    g.link(g.math("FLOOR", along), cell.inputs[0])
    g.link(g.math("FLOOR", up), cell.inputs[1])
    g.set(cell.inputs[2], g.math("GREATER_THAN", pos["Y"], 0.0))
    rnd = g.node("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
    g.link(cell.outputs[0], rnd.inputs["Vector"])
    r = g.node("ShaderNodeSeparateColor")
    g.link(rnd.outputs["Color"], r.inputs[0])
    # 0 at a sheet's edges and 1 in its middle, so nothing jumps where two meet but what's mirrored.
    dish = g.math("MULTIPLY", g.math("MULTIPLY", g.math("MULTIPLY", fx, g.math("SUBTRACT", 1.0, fx)), g.math("MULTIPLY", fz, g.math("SUBTRACT", 1.0, fz))), 16.0)
    deep = g.math("MULTIPLY", g.math("SUBTRACT", r.outputs[0], 0.35), 2 * SHEET[2])
    lean = g.math("MULTIPLY", g.math("MULTIPLY", g.math("SUBTRACT", r.outputs[1], 0.5), g.math("SUBTRACT", fx, 0.5)), 2 * SHEET[3] * SHEET[0])
    h = g.math("ADD", g.math("MULTIPLY", dish, deep), g.math("MULTIPLY", lean, g.math("SINE", g.math("MULTIPLY", fx, math.pi))))
    body_side = g.smoothstep(x, SCENE["noseLength"] - 0.3, SCENE["noseLength"] + 0.6)
    h = g.math("MULTIPLY", h, body_side)
    waves = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(1.1, stretch=(6.0 if extruded else 1.8, 1.0, 1.0), detail=1.0), 0.5), SHEET[4])
    # How rippled it is changes slowly along the train: no constant amount of random.
    much = g.math("ADD", 0.3, g.math("MULTIPLY", g.smoothstep(g.noise(0.25, detail=0.5), 0.35, 0.7), 1.4))
    ripples = g.math("MULTIPLY", g.math("MULTIPLY", g.math("SUBTRACT", g.noise(9.0, stretch=(1.0, 1.0, 2.2), detail=1.0), 0.5), SHEET[5]), much)
    h = g.math("ADD", h, g.math("ADD", waves, g.math("MULTIPLY", ripples, body_side)))
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = SCENE["features"].get("sheetWaves", 1.0)
    g.link(h, bump.inputs["Height"])
    return bump.outputs["Normal"]


# A sheet's length and height, how deep it's dished and how far it leans (m, m, m, slope), and how high the long
# waves and the ripples are (m). TRAIN_SHEETS=0 for the old ripple alone.
SHEET = (1.25, 0.85, 0.0011, 0.003, 0.0012, 0.00006)
SHEETS = os.environ.get("TRAIN_SHEETS", "1") == "1"
# Under the one sky, the train cards' lacquer (kit/lacquer.py: 1.47); 1.65 made up for the studio's dim reflections.
COAT_IOR = float(os.environ.get("TRAIN_COAT_IOR", "1.47" if os.environ.get("TRAIN_LIGHT", "sun") != "studio" else "1.65"))
COAT_ROUGH = float(os.environ.get("TRAIN_COAT_ROUGH", SCENE.get("coat") or "0.03"))
# How much duller the coat is on the roof, 0 to 1.
ROOF_DULL = float(os.environ.get("TRAIN_ROOF_DULL", "1"))


def lacquer(g, dirt):
    """The clear coat over a train's paint: it mirrors the studio
    (studio.world), the more so at a glance, dulls where it's dirty, and
    ripples a little, as a side of welded plates does."""
    dull = g.math("MULTIPLY", dirt, 0.5)
    if SHEETS:
        normal = sheets(g)
        # Never one shine all over: a little rougher here, smoother there, and finer than that too.
        rough = g.math("MULTIPLY", COAT_ROUGH, g.math("ADD", 0.7, g.math("MULTIPLY", g.noise(1.3, detail=5, roughness=0.6), 0.6)))
        rough = g.math("ADD", rough, g.math("MULTIPLY", g.noise(60.0, detail=3), 0.006))
        if ROOF_DULL:
            # A roof isn't washed or polished, and the sky it faces would make a mirror of it: its coat is worn and dull.
            roof = g.math("MULTIPLY", g.smoothstep(g.position()["Z"], H["cantrail"] + 0.08, H["cantrail"] + 0.4), ROOF_DULL)
            dull = g.math("ADD", dull, g.math("MULTIPLY", roof, 0.6))
            rough = g.math("ADD", rough, g.math("MULTIPLY", roof, 0.2))
    else:
        ripple = g.node("ShaderNodeBump")
        ripple.inputs["Strength"].default_value = 1.0
        ripple.inputs["Distance"].default_value = RIPPLE
        g.link(g.noise(0.9, stretch=(1.6, 1.0, 0.7), detail=1.5), ripple.inputs["Height"])
        normal, rough = ripple.outputs["Normal"], COAT_ROUGH
    return {"Coat Weight": g.math("SUBTRACT", COAT, dull, clamp=True), "Coat Roughness": g.math("ADD", rough, g.math("MULTIPLY", dull, 0.4)), "Coat IOR": COAT_IOR,
            "Coat Normal": normal}


# Over what a panel map runs (m): back from the tip for a side's, out to each side for the front's, and up.
PANEL_MAPS = {"side": (0.0, 56.0), "front": (0.0, 1.5)}
PANEL_HEIGHT, PANEL_STEP = 4.0, 0.008


def panel_map(view):
    """An image of which panel is where: each outline filled with its number."""
    name = f"panels {view}"
    if name in bpy.data.images:
        return bpy.data.images[name]
    lo, hi = PANEL_MAPS[view]
    w, h = round((hi - lo) / PANEL_STEP), round(PANEL_HEIGHT / PANEL_STEP)
    ids = np.zeros((h, w), np.float32)
    for k, panel in enumerate(SCENE["features"].get("unevenPanels", []), 1):
        ring = panel.get(view)
        if not ring:
            continue
        x, y = np.array(ring, float).T
        for row in range(max(0, int(y.min() / PANEL_STEP)), min(h, int(y.max() / PANEL_STEP) + 1)):
            at = (row + 0.5) * PANEL_STEP
            x1, y1 = np.roll(x, -1), np.roll(y, -1)
            cross = (y > at) != (y1 > at)
            for a, b in np.sort(x[cross] + (at - y[cross]) / (y1[cross] - y[cross]) * (x1[cross] - x[cross])).reshape(-1, 2):
                ids[row, max(0, round((a - lo) / PANEL_STEP)) : max(0, round((b - lo) / PANEL_STEP))] = k
    image = bpy.data.images.new(name, w, h, float_buffer=True, is_data=True)
    image.pixels.foreach_set(np.dstack([ids, ids, ids, np.ones_like(ids)]).ravel())
    image.pack()
    return image


def panel_place(g):
    """Where to read a panel's noise, turned and shifted its own way, and how strong it is: the two sides differ too."""
    pos = g.position()
    found = []
    for view, along in (("side", pos["X"]), ("front", g.math("ABSOLUTE", pos["Y"]))):
        lo, hi = PANEL_MAPS[view]
        uv = g.node("ShaderNodeCombineXYZ")
        g.link(g.math("DIVIDE", g.math("SUBTRACT", along, lo), hi - lo), uv.inputs[0])
        g.link(g.math("DIVIDE", pos["Z"], PANEL_HEIGHT), uv.inputs[1])
        read = g.node("ShaderNodeTexImage", image=panel_map(view), interpolation="Closest", extension="EXTEND")
        g.link(uv.outputs[0], read.inputs["Vector"])
        split = g.node("ShaderNodeSeparateColor")
        g.link(read.outputs["Color"], split.inputs[0])
        found.append(split.outputs[0])
    side, front = found
    # A front's outlines hold only over the nose.
    ahead = g.math("MULTIPLY", g.math("GREATER_THAN", front, 0.5), g.math("LESS_THAN", pos["X"], 4.2))
    code = g.math("ADD", g.math("MULTIPLY", g.mixf(side, front, ahead), 2.0), g.math("GREATER_THAN", pos["Y"], 0.0))
    rnd = g.node("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    g.link(code, rnd.inputs["W"])
    own = g.node("ShaderNodeSeparateColor")
    g.link(rnd.outputs["Color"], own.inputs[0])
    turned = g.node("ShaderNodeVectorRotate", rotation_type="Y_AXIS")
    g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], turned.inputs["Vector"])
    g.link(g.math("MULTIPLY", g.math("SUBTRACT", own.outputs[0], 0.5), 0.8), turned.inputs["Angle"])
    shifted = g.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    g.link(rnd.outputs["Color"], shifted.inputs[0])
    shifted.inputs[1].default_value = (37.0, 37.0, 37.0)
    g.link(turned.outputs[0], shifted.inputs[2])
    return shifted.outputs[0], g.math("ADD", 0.75, g.math("MULTIPLY", own.outputs[1], 0.5))


def uneven(g, coat, smooth=None):
    """A painted panel that isn't flat (Form.uneven), wherever it isn't `smooth`."""
    high = SCENE["features"].get("uneven")
    if not high:
        return coat
    where, strength = panel_place(g)
    much = g.math("SUBTRACT", 1.0, smooth) if smooth is not None else 1.0
    normal = coat["Coat Normal"]
    for scale, share in ((28.0, 0.2), (7.0, 0.45), (2.2, 1.0)):
        waved = g.node("ShaderNodeBump")
        g.set(waved.inputs["Strength"], much)
        g.link(g.math("MULTIPLY", strength, high * share), waved.inputs["Distance"])
        g.link(g.noise(scale, vector=where, detail=1.5), waved.inputs["Height"])
        g.link(normal, waved.inputs["Normal"])
        normal = waved.outputs["Normal"]
    gloss = g.math("MULTIPLY", g.math("MULTIPLY", g.math("SUBTRACT", g.noise(5.0, vector=where, detail=4), 0.5), 4.0), much)
    rough = g.math("MULTIPLY", coat["Coat Roughness"], g.math("ADD", 1.0, gloss), clamp=True)
    return {**coat, "Coat Normal": normal, "Coat Roughness": rough}


def glass_shader(g, normal=None, colour=None, roughness=0.015):
    """Dark tinted glass: where the reflections belong, with faint smudging."""
    smudge = g.math("ADD", roughness, g.math("MULTIPLY", g.noise(6.0, detail=4), 0.035))
    values = {"Base Color": colour if colour is not None else srgb(SCENE["colours"]["glass"]), "Roughness": smudge, "Specular IOR Level": 0.5, "IOR": 1.9}
    if normal is not None:
        values["Normal"] = normal
    return principled(g, **values)


# Whether what's black on a nose is black glass (TRAIN_BLACK_GLASS=0 for the old satin paint).
BLACK_GLASS = os.environ.get("TRAIN_BLACK_GLASS", "1") == "1"
# "clear": a windscreen is thin clear glass with the cab behind it (the train cards' glass); "dark": the old opaque dark glass.
GLASS = os.environ.get("TRAIN_GLASS", "clear")
# How much of a windscreen wipers have smeared at the most, and how far that blurs what it mirrors.
SMEAR = float(os.environ.get("TRAIN_SMEAR", "0.2"))
SMEAR_ROUGH = float(os.environ.get("TRAIN_SMEAR_ROUGH", "0.25"))
# What of the light on it a windscreen's sun coating mirrors, head on.
SCREEN_COAT = float(os.environ.get("TRAIN_SCREEN_COAT", "0"))
# How thick the film of dirt in the smear is: what of the light on it it scatters.
FILM = float(os.environ.get("TRAIN_FILM", "0.015"))
# And how thick the haze of dirt all over it is.
HAZE = float(os.environ.get("TRAIN_HAZE", "0.008"))


def mirrors(g, normal):
    """How much of what's in front of it a pane mirrors. It has two faces, so it mirrors more than one face would,
    and it's as clear from inside as from outside: Blender would take its back for the top of a block of glass, which
    lets hardly any light through, and the cab would be dark."""
    f = g.node("ShaderNodeFresnel")
    g.link(g.mixf(1.52, 1 / 1.52, g.node("ShaderNodeNewGeometry").outputs["Backfacing"]), f.inputs["IOR"])
    if normal is not None:
        g.link(normal, f.inputs["Normal"])
    f = f.outputs[0]
    return g.math("DIVIDE", g.math("MULTIPLY", f, 2.0), g.math("ADD", f, 1.0), clamp=True)


def clear_screen(name="glass", tint=(0.74, 0.81, 0.80), roughness=0.0, mirror=1.0, through_share=1.0, behind=None):
    """A windscreen as the train cards have it: thin clear glass, a little green, that mirrors with hard edges over what's
    behind it. It isn't quite flat, so what it mirrors swims a little, and there's a thin film of dirt on it in clouds.
    `roughness` spreads what it mirrors, where a photo shows a windscreen's reflections soft; `mirror` is how much of
    that it has, where one shows them weak."""
    m, g = new_material(name)
    dirt = FEATURES["face"].get("glassDirt", 1.0)
    share = through_share * FEATURES["face"].get("screenThrough", 1.0)
    tint = tuple(t * share for t in tint)
    through = g.node("ShaderNodeBsdfTransparent")
    through.inputs["Color"].default_value = (*tint, 1)
    wave = g.node("ShaderNodeBump")
    wave.inputs["Strength"].default_value = 1.0
    wave.inputs["Distance"].default_value = 0.0 if FEATURES["face"].get("glassFlat") else 0.0012
    g.link(g.math("ADD", g.noise(1.0, detail=0.4), g.math("MULTIPLY", g.noise(2.6, detail=0.0), 0.14)), wave.inputs["Height"])
    sharp = g.node("ShaderNodeBsdfGlossy")
    sharp.inputs["Roughness"].default_value = roughness
    g.link(wave.outputs["Normal"], sharp.inputs["Normal"])
    # Wipers leave a smear across the glass, so where it is, what's mirrored is blurred: the sun in it is a wide glare.
    smeared = g.node("ShaderNodeBsdfGlossy")
    smeared.inputs["Roughness"].default_value = SMEAR_ROUGH
    smeared_where = g.smoothstep(g.noise(2.0, stretch=(1, 4, 1), detail=6, roughness=0.65), 0.35, 0.75)
    smear = g.math("MULTIPLY", smeared_where, SMEAR * dirt)
    shine = g.node("ShaderNodeMixShader")
    g.link(smear, shine.inputs[0])
    g.link(sharp.outputs[0], shine.inputs[1])
    g.link(smeared.outputs[0], shine.inputs[2])
    mix = g.node("ShaderNodeMixShader")
    # A windscreen coated against the sun mirrors more than plain glass (TRAIN_SCREEN_COAT); plain is the default.
    share = g.math("ADD", SCREEN_COAT, g.math("MULTIPLY", mirrors(g, wave.outputs["Normal"]), 1 - SCREEN_COAT))
    g.link(share if mirror == 1 else g.math("MULTIPLY", share, mirror), mix.inputs[0])
    if behind:
        dim = g.node("ShaderNodeBsdfDiffuse")
        dim.inputs["Color"].default_value = behind
    g.link((dim if behind else through).outputs[0], mix.inputs[1])
    g.link(shine.outputs[0], mix.inputs[2])
    cloud = g.smoothstep(g.noise(3.2, detail=7, roughness=0.7), 0.30, 0.80)
    film = g.node("ShaderNodeBsdfDiffuse")
    film.inputs["Color"].default_value = srgb("#B7AE9F")
    last = g.node("ShaderNodeMixShader")
    # A thin haze all over, as on the train cards, and the smear is a film of dirt too, in streaks that are milky where
    # the sun is on them. Much more than this and the glass goes pale, and the cab can't be seen through it.
    film_much = g.math("ADD", g.math("MULTIPLY", g.math("ADD", 0.35, cloud), HAZE), g.math("MULTIPLY", smeared_where, FILM))
    # Black printed behind the glass has to read black, which the film's grey over it wouldn't let it.
    g.link(g.math("MULTIPLY", film_much, 0.0 if through_share == 0 else dirt), last.inputs[0])
    g.link(mix.outputs[0], last.inputs[1])
    g.link(film.outputs[0], last.inputs[2])
    output(g, last.outputs[0])
    return m


def glass(name="glass", roughness=None, mirror=1.0, through=1.0, behind=None):
    """A windscreen's glass; `roughness`, where it's given, spreads what it mirrors, `mirror` weakens it, and `through`
    is how much of what's behind it shows, unless the colour of something dim `behind` it is given."""
    if GLASS == "clear":
        return clear_screen(name, roughness=roughness or 0.0, mirror=mirror, through_share=0.0 if behind else through, behind=behind)
    m, g = new_material(name)
    output(g, glass_shader(g, colour=behind, roughness=roughness or 0.015).outputs[0])
    return m


def glass_back():
    """The inner face of a cab's glass: the outer face does the mirroring, so this only lets light through."""
    m, g = new_material("glass back")
    output(g, g.node("ShaderNodeBsdfTransparent").outputs[0])
    return m


def cab_material(name, colour, roughness):
    """What's in a cab, seen through its windscreen: plain, as dull as a cab's things are."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": as_paint(g, srgb(colour)), "Roughness": roughness, "Specular IOR Level": 0.3}).outputs[0])
    return m


FAR_STEP = 0.02


def inside():
    """The train's side as a picture along it and up: where its windows and
    its doors' glass are (red), through which light comes in on the far
    side, and where seats stand, which is clear of its doors and its cab
    (green). And as another, how high the pane there begins (red) and ends
    (green), and whether it's a saloon's rather than the cab's (blue)."""
    x0, x1 = SCENE["extent"]
    y0, y1 = H["bottom"], H["roof"]
    w, h = math.ceil((x1 - x0) / FAR_STEP), math.ceil((y1 - y0) / FAR_STEP)
    light = np.zeros((h, w), np.float32)
    foot, top, saloon = np.full((h, w), H["window"][0], np.float32), np.full((h, w), H["window"][1], np.float32), np.ones((h, w), np.float32)
    # Where the cab's back wall is.
    cab = max([x0 + 1.9] + [d["x"] + d["w"] / 2 + 0.1 for d in FEATURES["doors"] if d.get("cab")])
    for n, pane in enumerate(FEATURES["panes"]):
        px, py = [q[0] for q in pane], [q[1] for q in pane]
        i0, i1 = max(0, int((min(px) - x0) / FAR_STEP) - 1), min(w, int((max(px) - x0) / FAR_STEP) + 2)
        j0, j1 = max(0, int((min(py) - y0) / FAR_STEP) - 1), min(h, int((max(py) - y0) / FAR_STEP) + 2)
        if i1 <= i0 or j1 <= j0:
            continue
        xs, ys = np.meshgrid(x0 + (np.arange(i0, i1) + 0.5) * FAR_STEP, y0 + (np.arange(j0, j1) + 0.5) * FAR_STEP)
        within = np.zeros(xs.shape, bool)
        for k in range(len(pane)):
            (ax, ay), (bx, by) = (px[k], py[k]), (px[k - 1], py[k - 1])
            if ay != by:
                within ^= ((ay > ys) != (by > ys)) & (xs < (bx - ax) * (ys - ay) / (by - ay) + ax)
        # Daylight comes through only where the far side has the window too.
        if "paneSides" not in FEATURES or FEATURES["paneSides"][n] == "both":
            light[j0:j1, i0:i1] = np.maximum(light[j0:j1, i0:i1], within)
        foot[j0:j1, i0:i1], top[j0:j1, i0:i1], saloon[j0:j1, i0:i1] = min(py), max(py), (min(px) + max(px)) / 2 > cab
    # Two panes of glass soften it.
    for axis in (0, 1):
        light = sum(np.roll(light, k, axis) for k in (-2, -1, 0, 1, 2)) / 5
    along = x0 + (np.arange(w) + 0.5) * FAR_STEP
    seated = np.ones(w, np.float32)
    for door in FEATURES["doors"]:
        seated[np.abs(along - door["x"]) < door["w"] / 2 + 0.25] = 0
        if door.get("cab"):
            seated[along < door["x"]] = 0
    seated[along < x0 + 2.2] = 0

    def picture(name, *channels):
        img = bpy.data.images.new(name, w, h, is_data=True, float_buffer=True)
        rgba = np.ones((h, w, 4), np.float32)
        for k, c in enumerate(channels):
            rgba[..., k] = c
        img.pixels.foreach_set(rgba.ravel())
        img.pack()
        return img

    return picture("inside", light, seated[None, :]), picture("panes", foot, top, saloon), (x0, y0, w * FAR_STEP, h * FAR_STEP)


def saloon(g):
    """What shows through a bodyside window by day, dimly, each thing as far
    in as it stands: the far side's own windows with the daylight behind
    them, the seats' backs against those, and a little of the light from the
    ceiling. And over it what the glass mirrors: the sky, along its top, and
    a slant of light every few metres."""
    geo = g.node("ShaderNodeNewGeometry")
    pos, to = g.node("ShaderNodeSeparateXYZ"), g.node("ShaderNodeSeparateXYZ")
    g.link(geo.outputs["Position"], pos.inputs[0])
    g.link(geo.outputs["Incoming"], to.inputs[0])
    across = g.math("MAXIMUM", g.math("ABSOLUTE", to.outputs["Y"]), 0.05)
    side, panes, (x0, y0, w, h) = inside()

    def sight(depth):
        """Along and up, where the line of sight through this point of the glass is `depth` in from it."""
        far = g.math("DIVIDE", depth, across)
        return [g.math("SUBTRACT", pos.outputs[axis], g.math("MULTIPLY", to.outputs[axis], far)) for axis in ("X", "Z")]

    def look(x, z, img=side):
        """The picture of the train's side there."""
        at, out = g.node("ShaderNodeCombineXYZ"), g.node("ShaderNodeSeparateColor")
        g.link(g.math("DIVIDE", g.math("SUBTRACT", x, x0), w), at.inputs["X"])
        g.set(at.inputs["Y"], g.math("DIVIDE", g.math("SUBTRACT", z, y0), h))
        tex = g.node("ShaderNodeTexImage", image=img, interpolation="Linear", extension="CLIP")
        g.link(at.outputs[0], tex.inputs["Vector"])
        g.link(tex.outputs["Color"], out.inputs[0])
        return out.outputs

    here = look(pos.outputs["X"], pos.outputs["Z"], panes)
    lo, tall = here["Red"], g.math("SUBTRACT", here["Green"], here["Red"])
    lit = g.math("MULTIPLY", here["Blue"], INSIDE)
    up = g.math("DIVIDE", g.math("SUBTRACT", pos.outputs["Z"], lo), tall)

    def seats(depth, offset, top):
        """1 over a row of headrests: round-shouldered, so the taller the point the narrower the seat there."""
        x, z = sight(depth)
        t = g.math("DIVIDE", g.math("SUBTRACT", z, lo), tall)
        f = g.math("FRACT", g.math("ADD", g.math("DIVIDE", x, 0.9), offset))
        row = g.math("SUBTRACT", 1.0, g.smoothstep(g.math("ABSOLUTE", g.math("SUBTRACT", f, 0.5)), 0.14, 0.34))
        seat = g.smoothstep(g.math("MULTIPLY", row, g.math("SUBTRACT", 1.0, g.smoothstep(t, top - 0.18, top))), 0.25, 0.6)
        return g.math("MULTIPLY", seat, look(x, y0 + h / 2)["Green"])

    half = g.math("ABSOLUTE", pos.outputs["Y"])
    shown = [(FAR_WINDOW, look(*sight(g.math("MULTIPLY", half, 2.0)))["Red"])]
    if SCENE["along"]:
        # The poles people hold, down the middle.
        x, _ = sight(half)
        f = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("FRACT", g.math("DIVIDE", x, 1.45)), 0.5))
        shown.append((POLES[SCENE["along"]], g.math("SUBTRACT", 1.0, g.smoothstep(f, 0.010, 0.020))))
    else:
        shown += [(FAR_SEAT, seats(2.15, 0.3, 0.46)), (NEAR_SEAT, seats(0.35, 0.0, 0.42))]
    colour = DARK_GLASS
    for what, where in shown:
        colour = g.mix(colour, what, g.math("MULTIPLY", where, lit))
    above_seats = g.math("MULTIPLY", g.smoothstep(up, 0.25, 0.65), g.math("SUBTRACT", 1.0, g.smoothstep(up, 0.65, 1.0)))
    colour = g.mix(colour, WARM, g.math("MULTIPLY", above_seats, lit), blend="ADD")
    colour = g.mix(colour, SKY, g.math("POWER", g.smoothstep(up, 0.6, 1.06), 1.8), blend="ADD")
    wander = g.math("MULTIPLY", g.noise(0.35, detail=0), 1.6)
    slant = g.math("FRACT", g.math("ADD", g.math("DIVIDE", g.math("ADD", pos.outputs["X"], g.math("MULTIPLY", pos.outputs["Z"], 0.55)), 4.3), wander))
    streak = g.math("MULTIPLY", g.smoothstep(slant, 0.30, 0.36), g.math("SUBTRACT", 1.0, g.smoothstep(slant, 0.50, 0.66)))
    colour = g.mix(colour, GLINT, streak, blend="ADD")
    mirror = FEATURES.get("mirror")
    return mirrored_day(g, colour, pos, up, lo, mirror) if mirror else colour


def mirrored_day(g, colour, pos, up, lo, strength):
    """A window's colour with the day in it: ground low down, sky above a soft, uneven skyline."""
    skyline = g.math("ADD", up, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(0.9, detail=2), 0.5), 0.5))
    sky = g.smoothstep(skyline, 0.3, 0.85)
    # The upper deck's windows lean back with the roof, so they take in far more of the sky.
    upper = g.smoothstep(lo, 2.8, 3.3)
    colour = g.mix(colour, MIRROR_GROUND, g.math("MULTIPLY", g.math("SUBTRACT", 1.0, sky), strength), blend="ADD")
    return g.mix(colour, MIRROR_SKY, g.math("MULTIPLY", sky, g.math("MULTIPLY", g.math("ADD", 0.35, g.math("MULTIPLY", upper, 0.65)), strength)), blend="ADD")


def clear_pane():
    """A saloon window one sees through: tinted, mirroring the day. From inside the train it's the daylight outside,
    which is what makes the far side's windows."""
    m, g = new_material("pane")
    albedo_of(g, srgb(SCENE["colours"]["glass"]))
    geo = g.node("ShaderNodeNewGeometry")
    pos = g.node("ShaderNodeSeparateXYZ")
    g.link(geo.outputs["Position"], pos.inputs[0])
    clear = g.node("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (0.105, 0.105, 0.102, 1)
    gloss = g.node("ShaderNodeBsdfPrincipled")
    gloss.inputs["Base Color"].default_value = (0, 0, 0, 1)
    gloss.inputs["Roughness"].default_value = 0.02
    gloss.inputs["IOR"].default_value = 1.5
    lo, hi = H["window"]
    up = g.math("DIVIDE", g.math("SUBTRACT", pos.outputs["Z"], lo), hi - lo)
    g.link(mirrored_day(g, (0.0, 0.0, 0.0, 1), pos, up, pos.outputs["Z"], 0.05), gloss.inputs["Emission Color"])
    gloss.inputs["Emission Strength"].default_value = 1.0
    front = g.node("ShaderNodeAddShader")
    g.link(clear.outputs[0], front.inputs[0])
    g.link(gloss.outputs[0], front.inputs[1])
    day = g.node("ShaderNodeEmission")
    day.inputs["Color"].default_value = (0.075, 0.074, 0.070, 1)
    side = g.node("ShaderNodeMixShader")
    g.link(geo.outputs["Backfacing"], side.inputs[0])
    g.link(front.outputs[0], side.inputs[1])
    g.link(day.outputs[0], side.inputs[2])
    output(g, side.outputs[0])
    return m


def inside_paint(name, colour, glow):
    """Something inside a clear saloon, which gets no daylight of its own: it glows a little with its own colour."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": srgb(colour), "Roughness": 0.6, "Emission Color": srgb(colour), "Emission Strength": glow}).outputs[0])
    return m


def pane():
    """A saloon window: dark glass, what's dimly behind it and what it mirrors."""
    if FEATURES.get("clearSaloon"):
        return clear_pane()
    m, g = new_material("pane")
    albedo_of(g, srgb(SCENE["colours"]["glass"]))
    glazed = glass_shader(g, colour=(0.002, 0.002, 0.003, 1))
    glazed.inputs["IOR"].default_value = 1.5
    g.link(saloon(g), glazed.inputs["Emission Color"])
    # What's drawn behind it is seen from outside only: from inside the train, through a clear windscreen, it's dark.
    g.link(g.math("MULTIPLY", g.math("SUBTRACT", 1.0, g.node("ShaderNodeNewGeometry").outputs["Backfacing"]), SCENE["features"].get("saloon", 1.0)), glazed.inputs["Emission Strength"])
    output(g, glazed.outputs[0])
    return m


def lens_off(name):
    """Frosted glass over an unlit lamp: neutral pale grey, with a smooth glossy face over the frosting."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": srgb("#BDBFC0"), "Roughness": 0.45, "Specular IOR Level": 0.5, "Coat Weight": 1.0, "Coat Roughness": 0.06, "Coat IOR": 1.5}).outputs[0])
    return m


def plain(name, colour, roughness=0.6, metallic=0.0, specular=0.5, grime=0.0, saturation=0.5, coat=0.0):
    """A plain material, dirtied towards the rails by `grime`, which leaves it `saturation` of its colour, under a clear
    coat as glossy as the body's where `coat` is given (its weight)."""
    m, g = new_material(name)
    base = colour
    if grime:
        # Thickest low down, patchy, and lighter on what faces up.
        pos = g.position()
        low = g.math("SUBTRACT", 1.0, g.smoothstep(pos["Z"], 0.3, 1.5))
        up = g.node("ShaderNodeSeparateXYZ")
        g.link(g.node("ShaderNodeNewGeometry").outputs["Normal"], up.inputs[0])
        settled = g.math("MULTIPLY", g.math("MAXIMUM", up.outputs["Z"], 0.0), 0.35)
        patchy = g.math("ADD", 0.35, g.math("MULTIPLY", g.noise(2.2, detail=6), 0.8))
        dust = g.math("MULTIPLY", g.math("ADD", g.math("MULTIPLY", low, patchy), settled), grime, clamp=True)
        base = g.mix(colour, BRAKE_DUST, dust)
        # Oil and dark where parts meet and light can't reach.
        ao = g.node("ShaderNodeAmbientOcclusion", samples=6)
        ao.inputs["Distance"].default_value = 0.22
        base = g.mix(base, srgb("#0E0D0C"), g.math("MULTIPLY", g.math("SUBTRACT", 1.0, ao.outputs["AO"]), 0.8, clamp=True))
        grey = g.node("ShaderNodeHueSaturation")
        grey.inputs["Saturation"].default_value = saturation
        g.link(base, grey.inputs["Color"])
        base = grey.outputs[0]
    variation = g.math("ADD", roughness, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(4.0), 0.5), 0.1))
    lacquered = {"Coat Weight": coat, "Coat Roughness": g.math("ADD", COAT_ROUGH, g.math("MULTIPLY", g.noise(1.3, detail=5, roughness=0.6), 0.02)), "Coat IOR": COAT_IOR} if coat else {}
    output(g, principled(g, **{"Base Color": base, "Roughness": variation, "Metallic": metallic,
                               "Specular IOR Level": specular, **lacquered}).outputs[0])
    return m


def studded(name, colour):
    """Black rubber with rows of rivet heads, as on a gangway's surround."""
    m, g = new_material(name)
    dots = g.node("ShaderNodeTexVoronoi", feature="F1")
    dots.inputs["Scale"].default_value = 14.0
    dots.inputs["Randomness"].default_value = 0.0
    g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], dots.inputs["Vector"])
    head = g.math("SUBTRACT", 1.0, g.smoothstep(dots.outputs["Distance"], 0.08, 0.14))
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.7
    bump.inputs["Distance"].default_value = 0.004
    g.link(head, bump.inputs["Height"])
    rough = g.mixf(0.8, 0.5, head)
    output(g, principled(g, **{"Base Color": colour, "Roughness": rough, "Specular IOR Level": 0.3,
                               "Normal": bump.outputs["Normal"]}).outputs[0])
    return m


def grille(name, bars="#7A7F85", scale=70.0, painted=False, staggered=False):
    """Perforated metal: bars catching the light between rows of holes onto a black void. `painted`: its bars are
    painted, so they're no longer bare metal. `staggered`: each row of holes is set half a hole along from the last,
    as a punched plate's are, rather than in a square grid."""
    m, g = new_material(name)
    holes = g.node("ShaderNodeTexVoronoi", feature="F1")
    holes.inputs["Scale"].default_value = scale
    holes.inputs["Randomness"].default_value = 0.0
    at = g.node("ShaderNodeNewGeometry").outputs["Position"]
    g.link(at, holes.inputs["Vector"])
    distance = holes.outputs["Distance"]
    if staggered:
        # A second grid of holes, half a hole along every way: between them the holes of a plane through both are staggered.
        shifted = g.node("ShaderNodeVectorMath", operation="ADD")
        g.link(at, shifted.inputs[0])
        shifted.inputs[1].default_value = (0.5 / scale, 0.5 / scale, 0.5 / scale)
        between = g.node("ShaderNodeTexVoronoi", feature="F1")
        between.inputs["Scale"].default_value = scale
        between.inputs["Randomness"].default_value = 0.0
        g.link(shifted.outputs["Vector"], between.inputs["Vector"])
        distance = g.math("MINIMUM", distance, between.outputs["Distance"])
    hole = g.math("SUBTRACT", 1.0, g.smoothstep(distance, 0.3, 0.36))
    base = g.mix(srgb(bars), (0.0, 0.0, 0.0, 1), hole)
    bump = g.node("ShaderNodeBump", invert=True)
    bump.inputs["Strength"].default_value = 0.6
    g.link(hole, bump.inputs["Height"])
    output(g, principled(g, **{"Base Color": base, "Metallic": g.mixf(0.0 if painted else 0.85, 0.0, hole), "Roughness": g.mixf(0.45 if painted else 0.3, 0.9, hole),
                               "Normal": bump.outputs["Normal"]}).outputs[0])
    return m


def faceted(name, colour=(0.93, 0.93, 0.94, 1)):
    """A headlamp's reflector of many small facets: bright metal whose facets each catch the light from somewhere
    else, so the bowl reads bright all over rather than mirroring what's right in front of it."""
    m, g = new_material(name)
    cells = g.node("ShaderNodeTexVoronoi", feature="F1")
    cells.inputs["Scale"].default_value = 160.0
    g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], cells.inputs["Vector"])
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    g.link(cells.outputs["Distance"], bump.inputs["Height"])
    output(g, principled(g, **{"Base Color": colour, "Metallic": 1.0, "Roughness": 0.2, "Normal": bump.outputs["Normal"]}).outputs[0])
    return m


def lens(name):
    """A lamp's polished reflector bowl seen through its clear cover: bright
    chrome under a glossy glass coat, a little milky."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": (0.88, 0.89, 0.9, 1), "Metallic": 1.0, "Roughness": 0.14,
                               "Coat Weight": 1.0, "Coat Roughness": 0.05, "Coat Tint": (0.97, 0.97, 0.98, 1),
                               "Emission Color": (1.0, 0.98, 0.95, 1), "Emission Strength": 0.25}).outputs[0])
    return m


def lamp_module(name):
    """The lamp unit in the middle of the reflector: white, lit, behind glass."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": (0.95, 0.95, 0.93, 1), "Roughness": 0.3, "Coat Weight": 1.0,
                               "Coat Roughness": 0.05, "Emission Color": (1.0, 0.97, 0.92, 1),
                               "Emission Strength": 2.0}).outputs[0])
    return m


def tail_lamp(name):
    """A red tail lamp behind its lens, faintly lit."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": srgb("#8C0F12"), "Roughness": 0.15, "Coat Weight": 1.0, "Coat Roughness": 0.03,
                               "Emission Color": srgb("#FF2A1F"), "Emission Strength": 0.6}).outputs[0])
    return m


def side_lens(name, colour):
    """An unlit coloured lens: a lamp on a car's side."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": colour, "Roughness": 0.25, "Coat Weight": 1.0, "Coat Roughness": 0.05,
                               "Emission Color": colour, "Emission Strength": 0.12}).outputs[0])
    return m


def ribbed(name):
    """Clear plastic finely ribbed up and down, as round a headlamp's lens: pale and darker stripes 8 mm apart."""
    m, g = new_material(name)
    place = g.node("ShaderNodeSeparateXYZ")
    g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], place.inputs["Vector"])
    stripe = g.smoothstep(g.math("FRACT", g.math("MULTIPLY", place.outputs["Y"], 125.0)), 0.35, 0.6)
    colour = g.mix(srgb("#4E545C"), srgb("#C4C9CF"), stripe)
    albedo_of(g, colour)
    output(g, principled(g, **{"Base Color": colour, "Roughness": 0.2, "Specular IOR Level": 0.6}).outputs[0])
    return m


def led_cluster(name, board="#202326", lit="#E8E2D6"):
    """A round LED cluster seen unlit through its cover: a dark disc packed
    with small emitters in a honeycomb, pale unless `lit` says."""
    m, g = new_material(name)
    dots = g.node("ShaderNodeTexVoronoi", feature="F1")
    dots.inputs["Scale"].default_value = 70.0
    dots.inputs["Randomness"].default_value = 0.0
    g.link(g.node("ShaderNodeNewGeometry").outputs["Position"], dots.inputs["Vector"])
    led = g.math("SUBTRACT", 1.0, g.smoothstep(dots.outputs["Distance"], 0.18, 0.28))
    colour = g.mix(srgb(board), srgb(lit), led)
    albedo_of(g, colour)
    output(g, principled(g, **{"Base Color": colour, "Roughness": 0.3, "Specular IOR Level": 0.6}).outputs[0])
    return m


def emissive(name, colour, strength, roughness=0.3, metallic=0.0):
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": colour, "Emission Color": colour, "Emission Strength": strength,
                               "Roughness": roughness, "Metallic": metallic}).outputs[0])
    return m


def unlit(name, colour):
    """A surface one brightness wherever it is: it reflects nothing, so no sun or shadow shows on it."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": (0.0, 0.0, 0.0, 1.0), "Specular IOR Level": 0.0, "Emission Color": colour, "Emission Strength": 1.0}).outputs[0])
    return m


def backlit(name, colour, glow):
    """Something behind a lamp's glass that reads bright though the lamp is off: its own colour, giving off `glow` of it."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": colour, "Roughness": 0.4, "Emission Color": colour, "Emission Strength": glow}).outputs[0])
    return m


def led_dot(name):
    """An unlit LED emitter: a small pale dome, warm amber-white, faintly glowing."""
    m, g = new_material(name)
    output(g, principled(g, **{"Base Color": srgb("#F0D49A"), "Roughness": 0.2, "Coat Weight": 1.0, "Coat Roughness": 0.05,
                               "Emission Color": (1.0, 0.85, 0.6, 1), "Emission Strength": 0.35}).outputs[0])
    return m


def clear_glass(name, tint=None, reflect=0.45, sheen=0.0, haze_by=0.02):
    """A lamp's clear cover: light passes straight through (so what's
    behind it stays lit), the surface reflects by Fresnel, a touch milky;
    `tint` colours what passes, `reflect` scales the reflection, and
    `sheen` is the sky it shows in its upper part."""
    m, g = new_material(name)
    through = g.node("ShaderNodeBsdfTransparent")
    if tint is not None:
        through.inputs["Color"].default_value = tint
    milky = g.node("ShaderNodeBsdfDiffuse")
    milky.inputs["Color"].default_value = (0.9, 0.92, 0.95, 1)
    haze = g.node("ShaderNodeMixShader")
    haze.inputs[0].default_value = haze_by
    if sheen:
        at = g.node("ShaderNodeSeparateXYZ")
        g.link(g.node("ShaderNodeTexCoord").outputs["Generated"], at.inputs[0])
        up = g.math("ADD", at.outputs["Z"], g.math("MULTIPLY", at.outputs["Y"], 0.35))
        g.link(g.math("ADD", 0.02, g.math("MULTIPLY", g.smoothstep(up, 0.6, 1.1), sheen)), haze.inputs[0])
    g.link(through.outputs[0], haze.inputs[1])
    g.link(milky.outputs[0], haze.inputs[2])
    shine = g.node("ShaderNodeBsdfGlossy")
    shine.inputs["Roughness"].default_value = 0.05
    fresnel = g.node("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.5
    mix = g.node("ShaderNodeMixShader")
    g.link(g.math("MULTIPLY", fresnel.outputs[0], reflect), mix.inputs[0])
    g.link(haze.outputs[0], mix.inputs[1])
    g.link(shine.outputs[0], mix.inputs[2])
    output(g, mix.outputs[0])
    return m


def unseen(name):
    """The back of a sheet of glass: what it mirrors is on its face already."""
    m, g = new_material(name)
    output(g, g.node("ShaderNodeBsdfTransparent").outputs[0])
    return m


def face_paint(z, y):
    """The colour a flat face is painted at (z across, y up), as the body's material has it there: the front view's
    own colour over the face's, then its panel and its dark parts. Linear RGBA."""
    c, dom = SCENE["colours"], SCENE["textures"]["front"]

    def at(name):
        img = bpy.data.images.load(os.path.join(SRC, name), check_existing=True)
        w, h = img.size
        i = min(w - 1, max(0, int((z - dom["x0"]) / (dom["x1"] - dom["x0"]) * w)))
        j = min(h - 1, max(0, int((y - dom["y0"]) / (dom["y1"] - dom["y0"]) * h)))
        k = (j * w + i) * 4
        return img.pixels[k : k + 4]

    def over(a, b, t):
        return tuple(a[n] * (1 - t) + b[n] * t for n in range(3)) + (1.0,)

    paint = srgb(c["face"])
    fa = at("front-albedo.png")
    paint = over(paint, fa, fa[3])
    fn = at("front-nose.png")
    if c.get("panel") and c["panel"] != "none":
        paint = over(paint, srgb(c["panel"]), fn[0])
    return over(paint, srgb(c["dark"]), max(fn[1], fn[3]))


def kept(colour):
    """How much of a measured colour under the floor is kept: half of a dusty brown, so that not all of it is one brown, and all of what's painted or rusty."""
    parts = [int(colour.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    strong = (max(parts) - min(parts)) / max(1, max(parts))
    return 0.5 + 0.5 * min(1.0, max(0.0, (strong - 0.35) / 0.15))


class Palette:
    """Every material the model uses, made once."""

    def __init__(self):
        c = SCENE["colours"]
        self.body = body()
        self._front = None
        self.glass = glass()
        self.pane = pane()
        self.panel = paint("panel", srgb(c["panel"]), painted=True)
        self.rubber = plain("rubber", srgb("#121314"), roughness=0.85, specular=0.25)
        # Between the cars, lit only by what finds its way in.
        self.corridor = plain("corridor bellows", srgb("#2B2C2E"), roughness=0.8, specular=0.3)
        self.studded = studded("gangway surround", srgb("#161718"))
        self.black = plain("black plastic", srgb("#16181A"), roughness=0.5)
        self.metal = plain("metal", srgb("#2C2E31"), roughness=0.4, metallic=0.7)
        self.wiper = plain("wiper black", srgb("#24272A"), roughness=0.28, metallic=0.55)
        self.wiper_metal = plain("wiper metal", srgb("#585B5E"), roughness=0.55, metallic=0.52)
        self.coupler = plain("coupler face", srgb("#A9ABAC"), roughness=0.5, metallic=0.35, grime=0.3)
        self.chrome = plain("reflector", (0.8, 0.8, 0.82, 1), roughness=0.12, metallic=1.0)
        self.reflector_grey = plain("dim reflector", (0.22, 0.23, 0.25, 1), roughness=0.25, metallic=1.0)
        self.bright_strip = plain("bright strip", (0.62, 0.65, 0.69, 1), roughness=0.18, metallic=0.65)
        self.smoked = clear_glass("smoked lamp glass", tint=(0.6, 0.65, 0.72, 1), reflect=0.8)
        self.faceted = faceted("faceted reflector")
        self.faceted_dark = faceted("dark faceted reflector", (0.2, 0.21, 0.23, 1))
        self.lamp_bowl = plain("lamp bowl", (0.95, 0.96, 0.98, 1), roughness=0.55, metallic=0.65)
        # A small clear lamp reads bright by day, more than what it mirrors alone would give.
        self.small_lens = emissive("small lamp lens", srgb("#E4EAED"), 0.22, roughness=0.08, metallic=0.6)
        self.lamp_dish = plain("lamp reflector box", (0.045, 0.049, 0.054, 1), roughness=0.5, specular=0.5, grime=0.0)
        self.under = plain("under", srgb(c["under"]), roughness=0.6, specular=0.4, grime=0.6)
        self.lid = plain("under lid", srgb(c["under"]), roughness=0.55, specular=0.4, grime=0.4)
        self.frame = plain("bogie", srgb("#2E2E2E"), roughness=0.55, specular=0.4, grime=0.6)
        self.axlebox = plain("axlebox", srgb("#383736"), roughness=0.5, specular=0.45, grime=0.6)
        self.wheel = plain("wheel", srgb("#5E5A56"), roughness=0.5, specular=0.4, grime=0.35)
        self.disc = plain("brake disc", srgb("#6A6763"), roughness=0.5, metallic=0.5, grime=0.5)
        self.tread = plain("tread", (0.5, 0.5, 0.5, 1), roughness=0.3, metallic=1.0)
        self.spring = plain("spring", srgb("#2E2D2B"), roughness=0.65, specular=0.4, grime=0.6)
        self.damper = plain("damper", srgb("#7E7C78"), roughness=0.55, specular=0.4, grime=0.5)
        self.beam = plain("shoe beam", srgb("#4A3F33"), roughness=0.85, specular=0.2, grime=0.35)
        self.dust = plain("silencer", srgb("#57493E"), roughness=0.85, specular=0.2, grime=0.5)
        self.roof_grille = plain("roof grille", srgb("#23262A"), roughness=0.7, specular=0.3)
        self.roof = plain("roof", srgb(c["roof"]), roughness=0.7, grime=0.0)
        self.kit = plain("roof kit", srgb(c["kit"]), roughness=0.6, grime=0.0) if c.get("kit", c["roof"]) != c["roof"] else self.roof
        self.insulator = plain("insulator", srgb("#C8BBA0"), roughness=0.3)
        self.bulb = emissive("lamp", (1.0, 0.96, 0.9, 1), 6.0)
        self._lit = {}
        self.lit = emissive("lit lamp", (1.0, 0.98, 0.94, 1), LAMPS)
        self.lit_low = emissive("low lit lamp", (1.0, 0.98, 0.94, 1), 0.7)
        self.lit_red = emissive("lit red lamp", srgb("#FF2418"), 3.0)
        self.tail = plain("tail lamp", srgb("#5A0A0A"), roughness=0.15)
        # Lit, an LED tail lamp is as bright as a head lamp, and a deep red.
        self.tail_lit = emissive("lit tail lamp", srgb("#FF2216"), LAMPS * 4)
        # Between its LEDs the board glows red too, from the light they throw about inside the lens.
        self.tail_glow = emissive("lit tail board", srgb("#C8140E"), LAMPS * 0.6)
        self.cover = clear_glass("lamp glass")
        self.unseen = unseen("glass back")
        self.lens = lens("lamp lens")
        self.lamp_silver = plain("lamp silver", srgb("#B4BAC0"), roughness=0.3, metallic=0.3)
        self.lamp_bar = emissive("lamp bars", srgb("#E4E8EC"), 0.2)
        # Unlit, a barred lamp's prisms are only clear glass over its grey reflector.
        self.lamp_prism = plain("lamp prisms", srgb("#B9C4CD"), roughness=0.04, metallic=0.7)
        self.lamp_dot = plain("lamp small prisms", srgb("#23282E"), roughness=0.2, metallic=0.3)
        self.lamp_dish_clear = plain("lamp dish behind prisms", srgb("#67717C"), roughness=0.1, metallic=0.7)
        self.module = lamp_module("lamp module")
        self.grille = grille("grille")
        # A flat face's mesh grille is painted as the face round it is (black on a 345, orange on a 710): face_grille_at.
        self._face_grilles = {}
        # The dark round a windscreen is painted and lacquered like the rest of the cab: it mirrors as the body does.
        self.surround = plain("surround", srgb(c["dark"]), roughness=0.45, coat=1.0)
        self.tail_lamp = tail_lamp("tail lamp lens")
        self.steel_bright = plain("handrail", (0.7, 0.71, 0.72, 1), roughness=0.25, metallic=1.0)
        self.steel = steel("steel", srgb("#B7B9BB"))
        self.white = plain("white lettering", (0.9, 0.9, 0.9, 1), roughness=0.4)
        self.seam = plain("seam", srgb("#1C1A17"), roughness=0.8)
        # An unlit LED tail lamp behind its frosted cover: pale, faintly pink.
        self.diffuser = plain("led diffuser", srgb("#D6C3BB"), roughness=0.35, specular=0.6)
        # An unlit lamp behind a frosted glass lens of its own: neutral pale grey, glossy over its frosting (345042).
        self.lens_off = lens_off("lamp lens off")
        # Inside a coupler's cave: castings and primer, a rough dark grey with no tint.
        self.cave = plain("coupler cave", srgb("#26282A"), roughness=0.85, specular=0.3)
        self.led = led_cluster("led cluster")
        self.led_red = led_cluster("red led cluster", "#3A0A0C", "#E8303A")
        # A glazed lamp's parts (body.glazed_lamp).
        self.recess = plain("lamp recess", srgb("#3C444C"), roughness=0.5)
        # Matt, so that a pair of unlit lamps looks alike with the sun to one side.
        self.led_pale = plain("pale led", srgb("#A4ABB4"), roughness=0.65, specular=0.3)
        self.satin = plain("satin silver", (0.6, 0.62, 0.65, 1), roughness=0.38, metallic=0.85)
        self.ribbed = ribbed("ribbed ring")
        self.led_board = plain("led board", srgb("#3E4246"), roughness=0.45, metallic=0.3)
        self.led_dot = led_dot("led emitter")
        self.lamp_glass = clear_glass("glazed lamp glass", tint=(0.93, 0.95, 0.97, 1), reflect=0.6)
        self.bowl_cover = clear_glass("bowl lamp cover", tint=(0.93, 0.95, 0.97, 1), reflect=0.7, sheen=0.07)
        self.square_lens = clear_glass("square lamp lens", tint=(0.98, 0.92, 0.88, 1), reflect=0.9, sheen=0.08, haze_by=0.02)
        self.square_slope = clear_glass("square lamp lit slope", tint=(0.98, 0.92, 0.88, 1), reflect=0.9, haze_by=0.18)
        # A glazed tail lamp's own red lens over its LEDs (Face.glazedTail 'red').
        self.red_lens = clear_glass("glazed tail lens", tint=(0.85, 0.06, 0.05, 1), reflect=0.5)
        self.bellows = plain("bellows", srgb("#2C2D2F"), roughness=0.8, specular=0.3)
        self.gangway_door = paint("gangway door", srgb(c["gangway"]), painted=True)
        self._paints = {}

    def face_grille_at(self, z, y):
        """The perforated grille for that place on a flat face, its bars in the face's paint there."""
        lin = face_paint(z, y)
        hexed = "#" + "".join("%02X" % round(255 * min(1.0, v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)) for v in lin[:3])
        if hexed not in self._face_grilles:
            self._face_grilles[hexed] = grille(f"face grille {hexed}", bars=hexed, scale=90.0, painted=True)
        return self._face_grilles[hexed]

    def cased(self, colour):
        """A case under the floor in a colour of its own, which is as it looks in the open: it hangs in the train's shade."""
        name = f"case {colour}"
        if name not in self._paints:
            self._paints[name] = plain(name, tuple(v * 0.55 for v in srgb(colour)[:3]) + (1,), roughness=0.7, specular=0.3, grime=0.25, saturation=kept(colour))
        return self._paints[name]

    def lump(self, colour):
        """Something standing on the roof in a colour of its own, which is as it looks in the open light up there."""
        name = f"roof {colour}"
        if name not in self._paints:
            self._paints[name] = plain(name, tuple(v * 0.68 for v in srgb(colour)[:3]) + (1,), roughness=0.75, specular=0.25)
        return self._paints[name]

    def geared(self, colour, dirt):
        """A bogie's paint under its brake dust."""
        name = f"bogie {colour} {dirt}"
        if name not in self._paints:
            self._paints[name] = plain(name, tuple(v * 0.8 for v in srgb(colour)[:3]) + (1,), roughness=0.8, specular=0.3, grime=dirt, saturation=kept(colour))
        return self._paints[name]

    def rubbery(self, colour):
        """Rubber of a colour of its own, as bellows are made of: dull, where paint would mirror the lamps beside it."""
        name = f"rubber {colour}"
        if name not in self._paints:
            self._paints[name] = plain(name, srgb(colour), roughness=0.75, specular=0.35)
        return self._paints[name]

    def lamp_of(self, colour):
        """The lens of a lamp on the side, by its colour."""
        name = f"side lens {colour}"
        if name not in self._paints:
            self._paints[name] = side_lens(name, srgb(colour))
        return self._paints[name]

    def lit_in(self, colour):
        """A lit lamp, white unless the class gives its colour."""
        if not colour:
            return self.lit
        if colour not in self._lit:
            self._lit[colour] = emissive(f"lit lamp {colour}", srgb(colour), LAMPS)
        return self._lit[colour]

    @property
    def front(self):
        """The body's paint as the front view alone has it, made when something asks."""
        self._front = self._front or body(head_on=True)
        return self._front

    def named(self, name):
        """A material by the name scene.ts gives it."""
        fixed = {"glass": self.glass, "dark": self.surround, "frame": self.surround, "black": self.black, "panel": self.panel,
                 "grille": self.grille, "chrome": self.chrome, "module": self.module, "tail": self.tail_lamp,
                 "cover": self.cover, "lens": self.lens, "seam": self.seam}
        if name in fixed:
            return fixed[name]
        if name.startswith("matte:"):
            if name not in self._paints:
                self._paints[name] = matte(name, srgb(name[len("matte:"):]))
            return self._paints[name]
        if name.startswith("backlit:"):
            if name not in self._paints:
                self._paints[name] = backlit(name, srgb(name[len("backlit:"):]), 0.8)
            return self._paints[name]
        if name.startswith("tint:"):
            # Tinted glass with nothing behind it: one surface, mirroring less than a windscreen.
            if name not in self._paints:
                self._paints[name] = plain(name, srgb(name[len("tint:"):]), roughness=0.03, specular=0.25)
            return self._paints[name]
        if name.startswith("satin:"):
            # Rubber that takes a soft line of light along its rounded face, as a window's seal does.
            if name not in self._paints:
                self._paints[name] = plain(name, srgb(name[len("satin:"):]), roughness=0.36)
            return self._paints[name]
        if name.startswith("cab:"):
            # Something in a cab, seen through its windscreen (a blind, say): plain and dull, with no paint's dirt on it.
            if name not in self._paints:
                self._paints[name] = cab_material(name, name[len("cab:"):], 0.9)
            return self._paints[name]
        if name.startswith("grille:"):
            # A painted plate with round holes: grille:<their pitch, metres>:<the bars' colour>.
            if name not in self._paints:
                pitch, bars = name[len("grille:"):].split(":")
                self._paints[name] = grille(name, bars=bars, scale=1.0 / float(pitch), painted=True, staggered=True)
            return self._paints[name]
        if name.startswith("paint:"):
            colour = name[len("paint:"):]
            if colour == "under":
                colour = SCENE["colours"]["under"]
            if colour not in self._paints:
                self._paints[colour] = paint(f"paint {colour}", srgb(colour), painted=True)
            return self._paints[colour]
        raise KeyError(f"no material named {name}")
