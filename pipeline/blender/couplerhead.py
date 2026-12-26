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


def rubbed(name, clean, grease, mouths):
    """The face's metal, greasy and scuffed round the two mouths, where the other coupler's plate bears on it."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, g = new_material(name)
    at = g.position()
    near = 0.0
    for y, z, r in mouths:
        dy, dz = g.math("SUBTRACT", at["Y"], y), g.math("SUBTRACT", at["Z"], z)
        out = g.math("SUBTRACT", g.math("SQRT", g.math("ADD", g.math("MULTIPLY", dy, dy), g.math("MULTIPLY", dz, dz))), r)
        near = g.math("MAXIMUM", near, g.math("SUBTRACT", 1.0, g.smoothstep(out, 0.0, 0.007)))
    streaked = g.math("MULTIPLY", near, g.math("MULTIPLY", g.smoothstep(g.noise(45.0, detail=4), 0.35, 0.65), 0.8), clamp=True)
    scuffed = g.smoothstep(g.noise(30.0, detail=6, roughness=0.7), 0.62, 0.72)
    base = g.mix(g.mix(srgb(clean), srgb("#7F807C"), scuffed), srgb(grease), streaked)
    rough = g.math("SUBTRACT", 0.55, g.math("MULTIPLY", streaked, 0.25))
    output(g, principled(g, **{"Base Color": base, "Roughness": rough, "Metallic": 0.3}).outputs[0])
    return m


def cast_metal(name, clean, mouths=(), roughness=0.6, metallic=0.3, scuff="#8E908B"):
    """A painted casting, clean, scuffed pale round the mouths where the other plate bears."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, g = new_material(name)
    at = g.position()
    near = 0.0
    for y, z, r in mouths:
        dy, dz = g.math("SUBTRACT", at["Y"], y), g.math("SUBTRACT", at["Z"], z)
        out = g.math("SUBTRACT", g.math("SQRT", g.math("ADD", g.math("MULTIPLY", dy, dy), g.math("MULTIPLY", dz, dz))), r)
        near = g.math("MAXIMUM", near, g.math("SUBTRACT", 1.0, g.smoothstep(out, 0.0, 0.028)))
    scuffed = g.math("MULTIPLY", near, g.smoothstep(g.noise(24.0, detail=4), 0.35, 0.65), clamp=True)
    base = g.mix(srgb(clean), srgb(scuff), scuffed)
    output(g, principled(g, **{"Base Color": base, "Roughness": roughness, "Metallic": metallic}).outputs[0])
    return m


def lined(obj, front, mouths):
    """Gives each hole's walls their own metal: a cut leaves them the casting's (solid.fit)."""
    me = obj.data
    at = {m: k for k, m in enumerate(me.materials)}
    for f in me.polygons:
        x, y, z = f.center
        for cy, cz, r, lip, bore in mouths:
            if x > front + 0.001 and (y - cy) ** 2 + (z - cz) ** 2 < r * r:
                material = lip if x < front + 0.045 else bore
                if material not in at:
                    at[material] = len(me.materials)
                    me.materials.append(material)
                f.material_index = at[material]


def outline(head, y, inset=0.0):
    w, h = head["width"] / 2 - inset, head["height"] / 2 - inset
    if head.get("outline"):
        return [(u * w, y + v * h) for u, v in head["outline"]]
    return [(-w, y - h), (w, y - h), (w, y + h), (-w, y + h)]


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


def build(p, head, front, back, y, colour, nose):
    """`back` is where its shank takes over, `colour` paints its face plate where it isn't bare, `nose` is where the body stands behind its cup."""
    own = p.named(f"matte:{colour}") if colour else None
    s = head["spacing"] / 2
    rc, rp = head["cone"] / 2, head["cup"] / 2
    mouths, cast = ((s, y, rc + 0.006), (-s, y, rp + 0.006)), head.get("cast")
    # A casting with a lip of its own is in service, not scuffed pale.
    finish = {k: cast[k] for k in ("roughness", "metallic") if k in cast} if cast else {}
    if cast and "lip" in cast:
        finish["scuff"] = cast["colour"]
    if own:
        face = own
    elif cast:
        face = cast_metal(f"coupler cast {s:.3f} {y:.3f}", cast["colour"], mouths, **finish)
    else:
        tone = head.get("plate") or "#999DA1"
        face = rubbed(f"coupler plate {tone} {s:.3f} {rc:.3f} {y:.3f}", tone, "#34322D", mouths)
    if cast:
        # Painted, so the cone and the cup are one even tone, not patchy metal.
        cone_metal = cast_metal(f"coupler cast cone {head['coneColour']}", head["coneColour"], **finish)
        bore = p.named(f"matte:{cast['bore']}") if "bore" in cast else cast_metal("coupler cast bore", "#828B91")
    else:
        rough = head.get("coneRoughness", 0.5)
        cone_metal = worn(f"coupler cone {head['coneColour']}", head["coneColour"], "#3A3834", roughness=rough, metallic=0.45, scale=14.0)
        bore = p.named("matte:#141516")
    lip = worn("coupler lip", "#A0A3A5", "#6A665E", roughness=0.4, metallic=0.4)
    if cast and "lip" in cast:
        lip = cast_metal("coupler cast lip", cast["lip"], **finish)
    hook = worn(f"coupler hook {head['pinColour']}", head["pinColour"], "#4A453C" if cast else "#8D8F90", roughness=0.3, metallic=0.8, scale=30.0)

    depth = head["cupDepth"]
    corner = head["corner"]

    skin = plate("coupler", outline(head, y), front, front + 0.022, face, radius=corner, bevel=0.005, axis="x")
    block = plate("coupler", outline(head, y, 0.007), front + 0.016, front + depth + 0.06, p.under, radius=corner, bevel=0.012, axis="x")
    body = weld("coupler", [block, skin])
    # A lip, then a funnel closing to a rounded floor.
    funnel = softened([(0.0, rp + 0.006), (0.03, rp + 0.006), (0.043, rp - 0.004), (0.03 + 0.55 * depth, rp * 0.86), (0.03 + 0.83 * depth, rp * 0.68), (0.03 + depth, rp * 0.34), (0.03 + depth, 0.0)], 0.014)
    square = head.get("squareCup")
    if square:
        mouth = [(-s - rp, y - rp), (-s + rp, y - rp), (-s + rp, y + rp), (-s - rp, y + rp)]
        cup = plate("hole", mouth, front - 0.03, front + depth, bore, radius=rp * 0.62, bevel=0.012, axis="x")
    else:
        cup = turned("hole", (front - 0.03, -s, y), (front + 1, -s, y), funnel, [lip, bore], lambda d, r: 0 if d < 0.075 else 1, sides=56)
    seat = turned("hole", (front - 0.01, s, y), (front + 1, s, y), [(0.0, rc + 0.006), (0.022, rc + 0.006)], bore, sides=56)
    parts = [fit(body, cup, seat)]
    for cutter in (cup, seat):
        bpy.data.objects.remove(cutter, do_unlink=True)
    lined(parts[0], front, ((-s, y, rp * (1.35 if square else 1.0) + 0.008, bore if square else lip, bore), (s, y, rc + 0.008, bore, bore)))
    # A nose that stands inside the cup cuts its bore away, leaving paint to be seen down the mouth.
    if nose is not None and nose < front + 0.03 + depth:
        deep, wide = max(front + 0.006, nose - 0.004), rp + 0.004
        if square:
            floor = [(-s - wide, y - wide), (-s + wide, y - wide), (-s + wide, y + wide), (-s - wide, y + wide)]
            parts.append(plate("coupler", floor, deep, deep + 0.003, bore, radius=rp * 0.62, bevel=0, axis="x"))
        else:
            parts.append(pin("coupler", (deep, -s, y), (deep + 0.003, -s, y), wide, bore))

    # The cone, slotted towards the cup for the hook that stands in it.
    ahead = max(d for d, _ in cone_line(head)) - 0.012
    # Rooted behind its seat's floor: a cone that only stands in the seat floats, and gets braced.
    rooted = [(0.0, rc)] + [(d + 0.012, r) for d, r in cone_line(head)]
    cone = turned("coupler", (front + 0.024, s, y), (front - 1, s, y), rooted, cone_metal, sides=56)
    stepped = head.get("stepped")
    at = front - ahead * (0.55 if stepped else 0.62)
    across = s - rc * (0.38 if stepped else 0.3)
    near, deep = front - 0.008, front - ahead - 0.02
    if stepped:
        slots = [box("hole", deep, near, s - rc - 0.02, s + 0.04, y - 0.012, y + 0.012, bore, bevel=0.003),
                 box("hole", deep, near, across - 0.022, across + 0.022, y - 0.034, y + 0.034, bore, bevel=0.003)]
    else:
        slots = [box("hole", deep, near, s - rc - 0.02, s + 0.014, y - 0.019, y + 0.019, bore, bevel=0.005),
                 box("hole", deep - 0.01, near, across - 0.026, across + 0.022, y - 0.034, y + 0.034, bore, bevel=0.003)]
    parts.append(fit(cone, *slots))
    for cutter in slots:
        bpy.data.objects.remove(cutter, do_unlink=True)
    parts.append(pin("coupler", (at, across, y - 0.036), (at, across, y + 0.036), 0.018 if stepped else 0.02, hook))
    if stepped:
        # The latch: a casting of the cup's own metal from the wall by the cone, tapering to a hooked eye past the cup's middle.
        wall, eye = -s + rp + 0.014, -s - rp * 0.36
        arm = [(wall, y - 0.028), (wall, y + 0.022), (-s + rp * 0.3, y + 0.017), (eye, y + 0.017), (eye, y - 0.013), (-s, y - 0.016), (-s + rp * 0.42, y - 0.036)]
        parts.append(plate("coupler", arm, front + 0.085, front + 0.11, bore, radius=0.008, bevel=0.005, axis="x"))
        parts.append(pin("coupler", (front + 0.079, eye, y), (front + 0.116, eye, y), 0.024, bore))
        claw = [(eye - 0.022, y - 0.004), (eye + 0.004, y - 0.004), (eye + 0.026, y - 0.046), (eye + 0.008, y - 0.05)]
        parts.append(plate("coupler", claw, front + 0.087, front + 0.106, bore, radius=0.006, bevel=0.004, axis="x"))
        parts.append(pin("coupler", (front + 0.073, eye, y), (front + 0.081, eye, y), 0.01, p.under))
    else:
        # The latch: a short bar from the roller to the cone's edge, and the eye it meets deep in the cup.
        parts.append(box("coupler", at - 0.004, at + 0.012, s - rc - 0.006, across, y - 0.008, y + 0.008, hook, bevel=0.003))
        parts.append(box("coupler", front + 0.045, front + 0.07, -s + rp * 0.1, -s + rp * 1.3, y - 0.01, y + 0.01, p.under, bevel=0.003))
    if head.get("fitting"):
        white = p.named("matte:#C9CBC7")
        edge = head["width"] / 2
        parts.append(box("coupler", front + 0.012, front + 0.07, edge - 0.008, edge + 0.028, y - 0.035, y + 0.04, white, bevel=0.006))
        parts.append(pin("coupler", (front + 0.04, edge + 0.02, y), (front + 0.04, edge + 0.052, y), 0.017, white))
    if head.get("bolts"):
        for dy in (-1, 1):
            for dz in (-1, 1):
                c, z = dy * (head["width"] / 2 - 0.022), y + dz * (head["height"] / 2 - 0.022)
                parts.append(pin("coupler", (front + 0.004, c, z), (front - 0.006, c, z), 0.01, p.metal))

    # The air port between them, low down, a bolt either side of it.
    low = y - head["height"] / 2 + 0.033
    boss = [(0.0, 0.026), (0.012, 0.024), (0.012, 0.014), (0.004, 0.012)]
    brass = worn("coupler brass", "#83694A", "#4A3B2A", roughness=0.5, metallic=0.7, scale=40.0) if cast else lip
    parts.append(turned("coupler", (front + 0.004, 0.0, low), (front - 1, 0.0, low), boss, brass, sides=32))
    parts.append(pin("coupler", (front, 0.0, low), (front - 0.006, 0.0, low), 0.0125, p.rubber))
    for z in (0.045, -0.045):
        parts.append(pin("coupler", (front + 0.003, z, low), (front - 0.006, z, low), 0.008, lip))
        parts.append(pin("coupler", (front, z, low), (front - 0.007, z, low), 0.0035, p.under))
    if head.get("tab"):
        foot, drop = y - head["height"] / 2, head["tab"]
        lug = [(-0.065, foot + 0.012), (-0.022, foot - drop), (0.022, foot - drop), (0.065, foot + 0.012)]
        if head.get("handle"):
            # Cast out to the viewer's right, where the handle comes from it.
            lug = [(-0.082, foot + 0.012), (-0.058, foot - drop * 1.25), (-0.028, foot - drop * 1.3), (0.012, foot - drop * 0.7), (0.06, foot + 0.012)]
        parts.append(plate("coupler", lug, front + 0.001, front + 0.022, face, radius=0.014, bevel=0.004, axis="x"))
        parts.append(pin("coupler", (front + 0.004, 0.0, foot - drop * 0.45), (front - 0.006, 0.0, foot - drop * 0.45), 0.012, lip))
        parts.append(pin("coupler", (front, 0.0, foot - drop * 0.45), (front - 0.007, 0.0, foot - drop * 0.45), 0.005, p.under))

    w = head["width"] / 2
    # What carries the head, behind it.
    parts.append(box("coupler", front + depth + 0.04, back, -w + 0.06, w - 0.06, y - head["height"] / 2 + 0.05, y + head["height"] / 2 - 0.05, p.under, bevel=0.03))
    if head.get("cables"):
        # Down the side from behind the box into the head's back.
        for k, reach in enumerate((0.0, 0.022)):
            lead = [(front + 0.09 + reach, -w + 0.07, y + head["height"] / 2 - 0.05), (front + 0.05 + reach, -w - 0.022 - reach, y + 0.07),
                    (front + 0.06 + reach, -w - 0.028 - reach, y - 0.05), (front + 0.1 + reach, -w + 0.01, y - head["height"] / 2 + 0.02),
                    (front + depth + 0.07, -w + 0.09, y - 0.06)]
            parts.append(tube("coupler", lead, 0.009 - 0.002 * k, p.rubber))
    if head.get("lever"):
        # The hook's pivot on the far side, and its lever.
        parts.append(pin("coupler", (front + 0.08, -w - 0.022, y - 0.07), (front + 0.08, -w - 0.022, y + 0.07), 0.028, p.under))
        parts.append(box("coupler", front + 0.05, front + 0.2, -w - 0.035, -w + 0.02, y - 0.028, y + 0.036, p.under, bevel=0.01))
        parts.append(box("coupler", front - 0.012, front + 0.065, -w - 0.06, -w - 0.028, y - 0.02, y + 0.02, lip if head["lever"] == "bare" else p.under, bevel=0.008))
    if head.get("handle"):
        foot = y - head["height"] / 2
        parts.append(pin("coupler", (front + 0.004, -0.04, foot - 0.032), (front - 0.045, -0.155, foot - 0.13), 0.021, face))
    if head.get("ears"):
        ear, top = head["ears"], y + head["height"] / 2 - 0.006
        for side in (-1, 1):
            corners = [(side * (w - 0.008), top - ear["height"]), (side * (w + ear["width"]), top - ear["height"]),
                       (side * (w + ear["width"]), top), (side * (w - 0.008), top)]
            parts.append(plate("coupler", corners, front + 0.003, front + 0.024, face, radius=0.006, bevel=0.004, axis="x"))
    return parts


def top_box(p, head, front, y):
    """The electrical box on top: dark below, its top and ends painted."""
    size = head["box"]
    w = size["width"] / 2
    lift, flat = size.get("lift", 0.0), size.get("flat")
    top = y + head["height"] / 2
    z0 = top - 0.012 + lift
    z1 = z0 + size["height"] + 0.012
    mid = z0 + size["height"] * 0.55
    x0, x1 = front - 0.02, front + 0.15
    # Dirt shows brown on a yellow cover and only as a dulling on a black one.
    # A cast head is drawn clean, as the DLR's cleanest are.
    stain = size["colour"] if head.get("cast") else "#5A4A26" if srgb(size["colour"])[0] > 0.2 else "#2E2D2B"
    paint = worn(f"coupler box {size['colour']}", size["colour"], stain, roughness=0.45, metallic=0.0, scale=9.0)
    dark = worn(f"coupler box base {size.get('base')}", size.get("base", "#4B4640"), size.get("base", "#4B4640") if head.get("cast") else "#2A2825", roughness=0.6, metallic=0.2)
    upper = [(x0, mid), (x1, mid), (x1, z1), (x0, z1)] if flat else [(x0, mid), (x1, mid), (x1, z1), (x0 + 0.06, z1), (x0, mid + 0.028)]
    parts = [plate("coupler", [(x0, z0), (x1, z0), (x1, mid), (x0, mid)], -w + 0.025, w - 0.025, dark, radius=0.006, bevel=0.004),
             plate("coupler", upper, -w + 0.025, w - 0.025, paint, radius=0.008, bevel=0.004)]
    end = [(x0 + 0.004, z0 + 0.022), (x0 + 0.03, z0 + 0.004), (x1 - 0.004, z0 + 0.004), (x1 - 0.004, z1 - 0.004)]
    end += [(x0 + 0.004, z1 - 0.004)] if flat else [(x0 + 0.062, z1 - 0.004), (x0 + 0.004, mid + 0.026)]
    for side in (-1, 1):
        parts.append(plate("coupler", end, side * (w - 0.03), side * w, dark if flat else paint, radius=0.012, bevel=0.012))
        parts.append(pin("coupler", (x0 + 0.02, side * (w - 0.04), z0 + 0.01), (x0 - 0.022, side * (w - 0.04), z0 + 0.01), 0.018, p.metal))
        parts.append(pin("coupler", (x0 - 0.02, side * (w - 0.04), z0 + 0.01), (x0 - 0.026, side * (w - 0.04), z0 + 0.01), 0.008, p.under))
    if lift:
        iron = p.named("matte:#8A8981")
        # The row of brackets it stands on, each with its bolt.
        for share in (-0.37, -0.17, 0.17, 0.37):
            c = share * head["width"]
            parts.append(box("coupler", front + 0.004, front + 0.05, c - 0.018, c + 0.018, top - 0.012, z0 + 0.008, iron, bevel=0.003))
            parts.append(pin("coupler", (front + 0.008, c, top + lift * 0.4), (front - 0.001, c, top + lift * 0.4), 0.008, p.under))
    # Its flange behind, and the lug by one end.
    parts.append(box("coupler", x1 - 0.004, x1 + 0.016, -w + 0.04, w - 0.04, z0 + 0.02, z1 + 0.01, dark, bevel=0.006))
    if not flat:
        parts.append(plate("coupler", [(x0 - 0.012, mid - 0.02), (x0 + 0.004, mid - 0.02), (x0 + 0.07, z1 + 0.012), (x0 + 0.03, z1 + 0.014), (x0 - 0.012, mid + 0.04)], w - 0.11, w - 0.055, paint, radius=0.008, bevel=0.005))
    return parts


def under_box(p, front, y):
    """The mainline's electrical box, as on 701042: ribbed aluminium, a warning label at each end of its face. From `y` down."""
    silver = worn("coupler box silver", "#C3C6C7", "#85857F", roughness=0.35, metallic=0.6)
    yellow, ink = p.named("paint:#E8C02E"), p.named("matte:#141414")
    x0, w, tall = front + 0.01, 0.175, 0.14
    z0 = y - tall
    parts = [box("coupler", x0, front + 0.27, -w, w, z0, y, silver, bevel=0.012)]
    for k in (0.012, tall - 0.026):
        parts.append(box("coupler", x0 - 0.008, x0 + 0.01, -w - 0.006, w + 0.006, z0 + k, z0 + k + 0.014, silver, bevel=0.004))
    for side in (-1, 1):
        c = side * 0.112
        parts.append(box("coupler", x0 - 0.002, x0 + 0.004, c - 0.042, c + 0.042, z0 + 0.032, z0 + 0.108, yellow, bevel=0))
        parts.append(plate("coupler", [(c - 0.03, z0 + 0.043), (c + 0.03, z0 + 0.043), (c, z0 + 0.097)], x0 - 0.0028, x0 - 0.0018, ink, radius=0.004, bevel=0, axis="x"))
        parts.append(plate("coupler", [(c - 0.02, z0 + 0.049), (c + 0.02, z0 + 0.049), (c, z0 + 0.085)], x0 - 0.0035, x0 - 0.0028, yellow, radius=0.003, bevel=0, axis="x"))
        parts.append(plate("coupler", [(c + 0.004, z0 + 0.078), (c - 0.008, z0 + 0.062), (c, z0 + 0.064), (c - 0.005, z0 + 0.051), (c + 0.009, z0 + 0.068), (c + 0.001, z0 + 0.067)], x0 - 0.0042, x0 - 0.0035, ink, radius=0.001, bevel=0, axis="x"))
    # What it hangs by.
    parts.append(box("coupler", front + 0.09, front + 0.21, -0.06, 0.06, y - 0.01, y + 0.07, p.under, bevel=0))
    return parts
