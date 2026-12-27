"""The body in reflection stripes (TRAIN_STRIPES), to judge how smooth and symmetrical it is: a fault pinches, kinks or
wobbles them, and mirrored from left to right they're alike."""

import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from common import new_material, output, srgb

# A stripe and a gap; a flat face square to any of the train's axes falls mid-stripe, not on an edge.
PERIOD = math.radians(15)


def material(centre_line):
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

    def band(axis):
        along = vector("DOT_PRODUCT", reflected, axis, "Value")
        return g.math("FRACT", g.math("ADD", g.math("DIVIDE", g.math("ARCSINE", along), PERIOD), 0.25))

    level, across = band((0.0, 0.0, 1.0)), band((1.0, 0.0, 0.0))
    colour = g.mix(srgb("#D2D2D2"), srgb("#2D2D2D"), g.math("LESS_THAN", level, 0.5))
    # Without the lines across, a bump in the plan of an upright side would show nothing.
    line = g.math("MULTIPLY", g.math("GREATER_THAN", across, 0.55), g.math("LESS_THAN", across, 0.68))
    colour = g.mix(colour, srgb("#2F7FD0"), line)
    if centre_line:
        y = g.math("ABSOLUTE", vector("DOT_PRODUCT", geometry.outputs["Position"], (0.0, 1.0, 0.0), "Value"))
        colour = g.mix(colour, srgb("#E0201A"), g.math("LESS_THAN", y, 0.006))
    emission = g.node("ShaderNodeEmission")
    g.link(colour, emission.inputs["Color"])
    output(g, emission.outputs[0])
    return m


def square_on(camera):
    """Frames the whole head-on outline with the centre line in the middle, as the usual fit cuts into an upright frame."""
    corners = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    size = bpy.context.scene.render
    half = max(abs(q.y) for q in corners)
    low, high = min(q.z for q in corners), max(q.z for q in corners)
    camera.location = (min(q.x for q in corners) - 40, 0.0, (low + high) / 2)
    camera.data.ortho_scale = 1.06 * max(2 * half, (high - low) * size.resolution_x / size.resolution_y)


def symmetry():
    """How far what's drawn is from its own mirror image, left to right, at the worst."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points, faces = [], []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        whole = obj.evaluated_get(depsgraph)
        mesh = whole.to_mesh()
        first = len(points)
        points += [whole.matrix_world @ v.co for v in mesh.vertices]
        faces += [[first + i for i in p.vertices] for p in mesh.polygons]
        whole.to_mesh_clear()
    tree = BVHTree.FromPolygons(points, faces)
    off, at = max(((tree.find_nearest(Vector((q.x, -q.y, q.z)))[3], q) for q in points), key=lambda found: found[0])
    where = f", {at.x:.1f} m back and {at.z:.1f} m up" if off >= 0.0005 else ""
    return f"stripes: left and right differ by at most {off * 100:.1f} cm{where}"


def render(path, centre_line):
    """Renders what's seen from the camera set, every surface in stripes that depend only on which way it faces."""
    scene = bpy.context.scene
    bpy.context.view_layer.material_override = material(centre_line)
    scene.cycles.samples, scene.cycles.use_denoising = 16, False
    scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
