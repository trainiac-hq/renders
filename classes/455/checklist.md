# Class 455, South Western Railway: detail checklist

Compared again on 29 November 2026 with the photographs in SOURCES.md, side on and at
the angle the pictures are drawn from, for South Western: dimensions,
front, doors, windows, paint, marks, underframe and roof. The numbers are in
`spec.json` with their sources in `trace`. The rows below are from October and
describe the render of then.

From Commons photos: 455 701 (front, close; read for the lamps), 455 861 at
Vauxhall, June 2025 (front three-quarter). Compared against
out/renders/455-SW-hero.png, -plate.png and -ids.png (re-rendered 2026-10-04
23:38). Ticked only when a crop of the render beside the same area of a
photo matches in shape, position, size and material.

Before a shape item is ticked, the render and the photo are compared from
the same view, side by side at the same scale, and the difference checked
is written down. Left and right are judged against the unmirrored photo.

Status: `todo`, `partial` (present, not yet matching), `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile | Flat upright face, slight lean back of the upper half, rounded roof edge with two horns on the roof | partial (upright face and rounded roof edge right; no horns) |
| 2 | Nose plan | Flat face, small-radius corners, central door in a dark grey frame | done |
| 3 | Central door | Door with a window, yellow below, red strip at the bottom, in a dark grey frame from roof to headstock | partial (frame and door window present; door in the face colour throughout, no red strip) |
| 4 | Windscreens | One each side, blue-framed, destination display at the top of each, wiper parked up the outer edge | partial (blue moulded surrounds now; destination displays in the spec but not visible in the 06:30 render; wipers hang outwards as on p861) |
| 5 | Warning panel | Yellow lower half of the face below the windscreens, a red band under it, blue above | partial (blue upper face, yellow panel, red band present; heights lifted 2026-10-06, headstock added below, re-render pending) |
| 6 | Lamp layout | Each side: one rectangular recessed box low on the yellow, two round lamps side by side | partial (one box each side at the right place; housing renders black, the photo's box is yellow with a dark rim) |
| 7 | Lamp order | Each box: headlamp outboard, LED marker/tail lamp inboard (455 701, unmirrored) | done (head outboard, LED inboard, both sides, f-lamps-l/r-861 pairs) |
| 8 | Front fittings | Orange jumper sockets and air hoses hanging on the yellow, unit number "5701" in black above each lamp box | todo |
| 9 | Lower front | Red headstock with buffing plates, coupler under the door | todo (yellow to the bottom, small coupler block) |
| 10 | Livery colours | Ex-SWT: red bodyside, blue cab end sweeping back with an orange line, blue door surrounds with yellow edges, dark grey roof | partial (sweep, orange lines and yellow surrounds match on elevation.py 27/27 and the sweep/door pairs; roof grey) |
| 11 | Corners | No sharp vertex on any outline | done |

## Compared 2026-10-06 (renders 06:30, lo/455-SW-pairs)

elevation.py 27/27 (doors, windows, sweep at 1.4 and 3.5 m, cantrail and
waist lines, door surrounds). Pairs: corner-door, cab-door, first-door,
door2, logo and sweep match in shape and position; windows lack the hopper
vents (glass only). face/panel showed the red band 0.5 m deep after the face
lift: fixed with a dark headstock below it (re-render needed). gangway: door
is one yellow leaf without its window or blue top (pipeline). lamps and
number pairs missed (boxes at the old heights): boxes moved, re-render.
