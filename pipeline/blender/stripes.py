"""The body in reflection stripes (TRAIN_STRIPES), to judge how smooth it is: a fault pinches, kinks or wobbles them."""

import math

import bpy

from common import new_material, output, srgb

# Leaned along the train, or a bump in the plan of an upright side would show nothing.
LEAN = math.radians(30)
# A stripe and a gap; LEAN is two of these, so a flat side or front falls mid-stripe rather than on an edge.
PERIOD = math.radians(15)


def material():
    m, g = new_material("stripes")
    geometry = g.node("ShaderNodeNewGeometry")

    def vector(operation, a, b, out="Vector"):
        n = g.node("ShaderNodeVectorMath", operation=operation)
        for i, v in enumerate((a, b)):
            if isinstance(v, tuple):
                n.inputs[i].default_value = v
            else:
                g.link(v, n.inputs[i])
        return n.outputs[out]

    normal, incoming = geometry.outputs["Normal"], geometry.outputs["Incoming"]
    facing = vector("DOT_PRODUCT", normal, incoming, "Value")
    twice = g.node("ShaderNodeVectorMath", operation="SCALE")
    g.link(normal, twice.inputs[0])
    g.set(twice.inputs["Scale"], g.math("MULTIPLY", facing, 2.0))
    reflected = vector("SUBTRACT", twice.outputs[0], incoming)
    along = vector("DOT_PRODUCT", reflected, (math.sin(LEAN), 0.0, math.cos(LEAN)), "Value")
    phase = g.math("ADD", g.math("DIVIDE", g.math("ARCSINE", along), PERIOD), 0.25)
    dark = g.math("LESS_THAN", g.math("FRACT", phase), 0.5)
    emission = g.node("ShaderNodeEmission")
    g.link(g.mix(srgb("#D2D2D2"), srgb("#2D2D2D"), dark), emission.inputs["Color"])
    output(g, emission.outputs[0])
    return m


def render(path):
    """Renders what's seen from the camera set, every surface in stripes that depend only on which way it faces."""
    scene = bpy.context.scene
    bpy.context.view_layer.material_override = material()
    scene.cycles.samples, scene.cycles.use_denoising = 16, False
    scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
