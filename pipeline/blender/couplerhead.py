"""The cone-and-cup coupler head at a given size (model/couplers.ts): the face
plate, the cone with its hook, the cup the other's cone goes into, and the
electrical box some carry on top. Its face is at `front`, +y is the viewer's
left, and the cone is on that side."""

import bpy

from body import box
from common import new_material, output, principled, srgb
from forms import pin, plate, softened, tube, turned
from solid import fit, weld


def worn(name, clean, dirty, roughness=0.5, metallic=0.3, scale=8.0):
    """Metal rubbed bright in places and stained in others."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, g = new_material(name)
    patchy = g.smoothstep(g.noise(scale, detail=8, roughness=0.7), 0.4, 0.75)
    base = g.mix(srgb(clean), srgb(dirty), patchy)
    rough = g.math("ADD", roughness - 0.1, g.math("MULTIPLY", g.noise(scale * 2.5), 0.2))
    output(g, principled(g, **{"Base Color": base, "Roughness": rough, "Metallic": metallic}).outputs[0])
    return m


def outline(head, y, inset=0.0):
    w, h = head["width"] / 2 - inset, head["height"] / 2 - inset
    if not head.get("clipped"):
        return [(-w, y - h), (w, y - h), (w, y + h), (-w, y + h)]
    c = head["corner"]
    return [(-w + c, y - h), (w - c, y - h), (w, y - h + c), (w, y + h - c), (w - c, y + h), (-w + c, y + h), (-w, y + h - c), (-w, y - h + c)]


def cone_line(head):
    """(How far out of its seat, how far from its axis) along the cone."""
    r, long, tip = head["cone"] / 2, head["coneLength"], head["coneTip"]
    line = [(0.0, r)]
    n = 18
    if tip:
        # A blunt cone, its nose rounded over.
        line += [(0.012 + long * k / n, r - (r - tip) * (k / n) ** 1.35) for k in range(n + 1)]
        line += [(0.012 + long + tip * 0.5 * (1 - (1 - k / 8) ** 2) ** 0.5, tip * (1 - k / 8)) for k in range(1, 9)]
    else:
        line += [(0.012 + long * k / n, r * (1 - (k / n) ** 2.2) ** 0.55) for k in range(n + 1)]
    return line


def build(p, head, front, back, y, colour):
    """`back` is where its shank takes over, `colour` paints its metal where it isn't bare."""
    own = p.named(f"matte:{colour}") if colour else None
    face = own or worn("coupler plate", "#A3A5A4", "#7E7971")
    cone_metal = own or worn(f"coupler cone {head['coneColour']}", head["coneColour"], "#46453F", roughness=0.42, metallic=0.35)
    lip = own or worn("coupler lip", "#A0A3A5", "#6A665E", roughness=0.4, metallic=0.4)
    bore = worn("coupler bore", "#8A8D8E", "#55524C", roughness=0.5, metallic=0.1)
    hook = worn(f"coupler hook {head['pinColour']}", head["pinColour"], "#4A453C", roughness=0.4, metallic=0.7, scale=30.0)

    s = head["spacing"] / 2
    rc, rp = head["cone"] / 2, head["cup"] / 2
    depth = head["cupDepth"]
    corner = 0.012 if head.get("clipped") else head["corner"]

    skin = plate("coupler", outline(head, y), front, front + 0.022, face, radius=corner, bevel=0.005, axis="x")
    cast = plate("coupler", outline(head, y, 0.007), front + 0.016, front + depth + 0.06, p.under, radius=corner, bevel=0.012, axis="x")
    body = weld("coupler", [cast, skin])
    # A lip, then a funnel closing to a rounded floor.
    funnel = softened([(0.0, rp + 0.006), (0.03, rp + 0.006), (0.043, rp - 0.004), (0.03 + 0.55 * depth, rp * 0.86), (0.03 + 0.83 * depth, rp * 0.68), (0.03 + depth, rp * 0.34), (0.03 + depth, 0.0)], 0.014)
    cup = turned("hole", (front - 0.03, -s, y), (front + 1, -s, y), funnel, [lip, bore], lambda d, r: 0 if d < 0.075 else 1, sides=56)
    seat = turned("hole", (front - 0.01, s, y), (front + 1, s, y), [(0.0, rc + 0.006), (0.022, rc + 0.006)], bore, sides=56)
    parts = [fit(body, cup, seat)]
    for cutter in (cup, seat):
        bpy.data.objects.remove(cutter, do_unlink=True)

    # The cone, slotted towards the cup for the hook that stands in it.
    ahead = max(d for d, _ in cone_line(head)) - 0.012
    cone = turned("coupler", (front + 0.012, s, y), (front - 1, s, y), cone_line(head), cone_metal, sides=56)
    slot = box("hole", front - ahead - 0.02, front - 0.008, s - rc - 0.02, s + 0.014, y - 0.019, y + 0.019, bore, bevel=0.005)
    parts.append(fit(cone, slot))
    bpy.data.objects.remove(slot, do_unlink=True)
    at = front - ahead * 0.55
    across = s - rc * 0.22
    parts.append(pin("coupler", (at, across, y - 0.03), (at, across, y + 0.03), 0.013, hook))
    parts.append(box("coupler", at - 0.009, at + 0.009, s - rc - 0.006, across, y - 0.007, y + 0.007, hook, bevel=0.002))
    # The hook's plate reaching into the cup from the side by the cone.
    parts.append(box("coupler", front + 0.038, front + 0.072, -s + rp * 0.08, -s + rp + 0.004, y - 0.008, y + 0.008, hook, bevel=0.003))
    parts.append(pin("coupler", (front + 0.052, -s + rp * 0.12, y - 0.018), (front + 0.052, -s + rp * 0.12, y + 0.018), 0.012, hook))

    # The air port between them, low down, a bolt either side of it.
    low = y - head["height"] / 2 + 0.033
    boss = [(0.0, 0.026), (0.012, 0.024), (0.012, 0.014), (0.004, 0.012)]
    parts.append(turned("coupler", (front + 0.004, 0.0, low), (front - 1, 0.0, low), boss, lip, sides=32))
    parts.append(pin("coupler", (front, 0.0, low), (front - 0.006, 0.0, low), 0.0125, p.rubber))
    for z, c, r in ((0.045, low, 0.008), (-0.045, low, 0.008), (0.0, y + head["height"] / 2 - 0.024, 0.013)):
        parts.append(pin("coupler", (front + 0.003, z, c), (front - 0.007, z, c), r, cone_metal))
        parts.append(pin("coupler", (front, z, c), (front - 0.008, z, c), r * 0.45, p.under))

    w = head["width"] / 2
    # What carries the head, behind it.
    parts.append(box("coupler", front + depth + 0.04, back, -w + 0.06, w - 0.06, y - head["height"] / 2 + 0.05, y + head["height"] / 2 - 0.05, p.under, bevel=0.03))
    # The hook's pivot on the far side, and its lever.
    parts.append(pin("coupler", (front + 0.08, -w - 0.022, y - 0.07), (front + 0.08, -w - 0.022, y + 0.07), 0.028, p.under))
    parts.append(box("coupler", front + 0.05, front + 0.2, -w - 0.035, -w + 0.02, y - 0.028, y + 0.036, p.under, bevel=0.01))
    parts.append(box("coupler", front - 0.012, front + 0.065, -w - 0.06, -w - 0.028, y - 0.02, y + 0.02, lip, bevel=0.008))
    if head.get("handle"):
        foot = y - head["height"] / 2
        bend = [(front + 0.012, -0.015, foot + 0.01), (front - 0.006, -0.025, foot - 0.025), (front - 0.022, -0.06, foot - 0.055), (front - 0.038, -0.105, foot - 0.085)]
        parts.append(tube("coupler", bend, 0.017, lip))
    return parts


def top_box(p, head, front, y):
    """The electrical box on top: dark below, its sloped top and ends painted."""
    size = head["box"]
    w = size["width"] / 2
    z0 = y + head["height"] / 2 - 0.012
    z1 = z0 + size["height"] + 0.012
    mid = z0 + size["height"] * 0.55
    x0, x1 = front - 0.02, front + 0.15
    paint = worn(f"coupler box {size['colour']}", size["colour"], "#5A4A26", roughness=0.45, metallic=0.0, scale=9.0)
    dark = worn("coupler box base", "#4B4640", "#2A2825", roughness=0.6, metallic=0.2)
    parts = [plate("coupler", [(x0, z0), (x1, z0), (x1, mid), (x0, mid)], -w + 0.025, w - 0.025, dark, radius=0.006, bevel=0.004),
             plate("coupler", [(x0, mid), (x1, mid), (x1, z1), (x0 + 0.06, z1), (x0, mid + 0.028)], -w + 0.025, w - 0.025, paint, radius=0.008, bevel=0.004)]
    end = [(x0 + 0.004, z0 + 0.022), (x0 + 0.03, z0 + 0.004), (x1 - 0.004, z0 + 0.004), (x1 - 0.004, z1 - 0.004), (x0 + 0.062, z1 - 0.004), (x0 + 0.004, mid + 0.026)]
    for side in (-1, 1):
        parts.append(plate("coupler", end, side * (w - 0.03), side * w, paint, radius=0.012, bevel=0.012))
        parts.append(pin("coupler", (x0 + 0.02, side * (w - 0.04), z0 + 0.01), (x0 - 0.022, side * (w - 0.04), z0 + 0.01), 0.018, p.metal))
        parts.append(pin("coupler", (x0 - 0.02, side * (w - 0.04), z0 + 0.01), (x0 - 0.026, side * (w - 0.04), z0 + 0.01), 0.008, p.under))
    # Its flange behind, and the lug by one end.
    parts.append(box("coupler", x1 - 0.004, x1 + 0.016, -w + 0.04, w - 0.04, z0 + 0.02, z1 + 0.01, dark, bevel=0.006))
    parts.append(plate("coupler", [(x0 - 0.012, mid - 0.02), (x0 + 0.004, mid - 0.02), (x0 + 0.07, z1 + 0.012), (x0 + 0.03, z1 + 0.014), (x0 - 0.012, mid + 0.04)], w - 0.11, w - 0.055, paint, radius=0.008, bevel=0.005))
    if size.get("signs"):
        for side in (-1, 1):
            at = side * (w - 0.085)
            parts.append(box("coupler", x0 - 0.003, x0 + 0.002, at - 0.04, at + 0.04, z0 + 0.012, mid + 0.012, p.named("paint:#E2A93A"), bevel=0))
    return parts
