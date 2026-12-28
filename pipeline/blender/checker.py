"""The train in a 3D checkerboard (TRAIN_CHECKER, a cube's side in cm): space is cut into equal cubes, light and dark
in turn, so the edges of the squares on its surface are contour lines along all three axes at once."""

import bpy

# Or a flat face at a round measurement lies on the planes between cubes and flickers.
SHIFT = 0.37
# Kept dark as they are, to place things by.
KEPT = ("body joint", "panel gap")


def apply(size):
    """Puts everything in the checkerboard, flat lit, with cubes `size` metres a side."""
    m = bpy.data.materials.new("checker")
    m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    nodes.clear()
    place, shift, cubes, glow, out = (nodes.new(f"ShaderNode{kind}") for kind in ("NewGeometry", "VectorMath", "TexChecker", "Emission", "OutputMaterial"))
    shift.inputs[1].default_value = (SHIFT * size,) * 3
    cubes.inputs["Scale"].default_value = 1 / size
    cubes.inputs["Color1"].default_value = (0.66, 0.66, 0.66, 1)
    cubes.inputs["Color2"].default_value = (0.13, 0.13, 0.13, 1)
    link(place.outputs["Position"], shift.inputs[0])
    link(shift.outputs[0], cubes.inputs["Vector"])
    link(cubes.outputs["Color"], glow.inputs["Color"])
    link(glow.outputs[0], out.inputs["Surface"])
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.is_shadow_catcher:
            obj.hide_render = True
        for slot in obj.material_slots:
            if slot.material and not slot.material.name.startswith(KEPT):
                slot.material = m
    scene.cycles.samples, scene.cycles.use_denoising = 64, False
    scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0
