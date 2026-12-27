"""Running gear and equipment: the bogies (bogies.py), what hangs under the floor
(under.py) and what stands on the roof (roofs.py)."""

import bpy
from mathutils import Vector

import bogies
import daylight
import roofs
import under
from built import Web, train
from common import H, SCENE


def rounded(pts, radius, steps=5):
    """A closed polygon with each corner cut back to an arc of `radius`, less where its edges are short."""
    out = []
    n = len(pts)
    for i in range(n):
        p, c, q = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        a, b = p - c, q - c
        d = min(radius, a.length / 2.2, b.length / 2.2)
        s, e = c + a.normalized() * d, c + b.normalized() * d
        for k in range(steps + 1):
            t = k / steps
            out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * c + t * t * e)
    return out


def build(p):
    """Builds the running gear and everything on it. Returns what's below the floor of the objects it made, for the lights (studio.lights)."""
    built = train()
    ends = list(built.shapes)
    before = set(bpy.data.objects)
    bogies.build(p)
    for obj in [o for o in bpy.data.objects if o not in before]:
        built.settle(obj)
    bogies.check(built)
    # What's at the ends of the cars keeps out of the bogies' way.
    for s in ends:
        hit = built.meets(s, leave=[q.obj for q in ends])
        if hit:
            built.recut(s.obj, *(h.obj for h in hit), clear=0.004)
    under.build(p, built)
    daylight.shut_out(p, built, 0.08)
    roofs.build(p, built)
    built.hold([o for o in bpy.data.objects if SCENE["gear"].get("drawbar") and o.name.startswith("coupler")], p.under)
    # A lifeguard behind a skirt has nothing left to hang from, and wouldn't be seen.
    for obj in {n[0].obj for lot in Web(built, ()).loose() for n in lot if n[0].obj.name.startswith("lifeguard")}:
        built.shapes = [q for q in built.shapes if q.obj is not obj]
        bpy.data.objects.remove(obj, do_unlink=True)
    low = {s.obj for s in built.shapes if s.hi[2] < H["bottom"] + 0.12}
    return [o for o in bpy.data.objects if o not in before and o in low]
