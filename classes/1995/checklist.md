# 1995 Stock: checklist

The 1996 Stock's body and cab (classes/1996), whose photographs were solved and compared; what differs was looked at beside it.

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Shape | The same body and cab as the 1996 | done (compared as the 1996) |
| 2 | Second lamp | Low on one side of the face, where the 1996 has a flap | done |
| 3 | End door | The same grey as the surround, a handle, no plate on 51719 | done |
| 4 | Doors, bays, livery | As the 1996 | done |
| 5 | Marks | Roundel, car numbers, the number on the valance | done |
| 6 | Bogies and cases | As the 1996 | partial (nominal shapes) |
| 7 | Cab sides | As the 1996: a sunk handhold on the left seen head-on, a window on the right; measured on 1995 photographs | done |
| 8 | Grilles | Oval openings, dark behind five level slats and one upright | done |
| 9 | End door window | Its foot 1.79 m up, 8 cm below the 1996's | done |
| 10 | Windscreens | Each outer edge one smooth curve from the flat top to the bottom corner, the black surround parallel to the glass and 4 cm wide, as the photographs have it | done |
| 11 | Bonded windows | Cab side and door windows level with the side, black round their edges | done |
| 12 | Panel gaps and roof boxes | As the 1996; the boxes' place not fitted on a 1995 photograph | done |
| 13 | Lamp openings | As the 1996's: ovals nearer an ellipse than a stadium, a raised red lip round each, the head lamp lens 14 cm across, as the photographs have them | done |
| 14 | Display, step and end door | Their edges where photographs flattened onto the face have them, the display 4.5 cm higher than before | done |
| 15 | Lamp units | One design, mirrored: an oval 0.438 by 0.2 m in the middle of its screwed panel, body-red lip just inside the panel (rim and panel read together on mattbuck's photograph), one glossy cover with some sky in it; head, square and small lamps on its centre line, the square 16 mm towards the small one as photographs have it; head lamp a bare silver bowl behind fine upright lines, with its small blue bulb cap; square lens clear moulded with sloped sides over a glowing orange-red ribbed back, as it looks unlit in daylight; small lamp ringed, on a flat dark panel with a straight edge | done |
| 16 | Roof strips | Thin dark grey strips standing 1.7 cm proud over the cab door and the double doors (thinner over the double doors), ending on the roof with no tabs; the lines traced on a 1996 photograph (t02) with its solved camera | done |
| 17 | End door rails | Flat on screwed feet, no pale fitting at the top | done |
| 18 | Later: LED cells | The tail lens shows hardly any of the cells behind it | todo |
| 19 | Later: marker lamp | Some units may have a cluster of three LEDs rather than the single lens modelled | todo |
| 20 | Boxes over the doors | Louvres that show, a near-white cream end, and the small lamp clear grey (unlit on one photograph, orange when lit) | done |
| 21 | Front number | 0.133 m high, its figures traced from photographs, 8 cm further outboard than before; the sides match as they were | done |
| 22 | Cab red's rear edge | One line from the door over the roof to the crown, 0.84 to 0.89 m back | done |
| 23 | Valance and coupler head | The valance in the face's grey, painted as it is; the coupler head a plain grey | done |
| 24 | Cab door's top corner | The recess over the door's leading corner is the seal's dark grey, so the seal runs up to the roof as one curve; a few pixels of red step out at its top | done |
| 25 | Later: line's name plate | Most photographed units have a "Northern line" plate on the end door (51719's photograph has none); see the line name row | done |
| 26 | Later: stickers | Small green stickers on the end door and the hatch | todo |
| 27 | Roof panels | A matt dull grey that mirrors nothing, with one joint line along it, two rows of small round rivets and joints across 0.96 m apart, read off one photograph (t02) | done |
| 28 | Door seals | Dark grey rubber, not black, near black and matte, 40 mm down a leaf's edge (the data sheet drawing's black edges) and 18 mm where a pair meets; covering the leaf's ends, so no red line shows round a door | done |
| 29 | Lower front panels | Grilles centred in their panels, the panels' outer edges in line with the lamp panel's, the second panel's inner edge in line with its inner one; screws as photographed (on the lamp panels set 13 mm outboard) | done |
| 30 | Line name | "Northern line" on a black plate on the end door, 0.49 by 0.08 m, centred, 1.46 m up (p028), lettered after New Johnston (drawn here, no font file); its second lamp the same square lens as the tail lamps' | done |
| 31 | Lamp and grille panels | Standing slightly proud, rounded corners of one radius, a soft edge with a dark red shadow line, not a cut gap | done |

## Where this stands (2026-12-30)

Done: the rows above. Both trains built at full quality with their checks on; reviewed beside photographs as uploads/jubilee-review-6.jpg and uploads/northern-review-3.jpg (the lamps since as uploads/jubilee-lamps-9.jpg, at quick quality).

Next:
1. Not run since the face changes: the 226-train scene comparison.
2. Rebase onto origin/main, then ask before pushing.

Doubtful: the "Later" rows; the lamp units' depths (no photograph measures them); the roof panels' joints and rivets (one photograph); the red edge near the crown, read on one photograph from above (t69, mattbuck, CC BY-SA 4.0, its camera fitted only near the cab roof); rows that say a rail or colour was judged by eye.

## The front is curved: don't flatten it

It looks flat head-on and people remember it as flat, but seen from above it is flat only to about 0.4 to 0.5 m each side of the centre, then turns back; the cab windows sit on the part that turns. `form.plan` and `form.setback` in spec.json give that curve.

Checked by solving the cameras and 3D points from photographs alone, nothing from the model going in (lamps and panel corners matched across photos; 1995: the `photos` of `scripts/accuracy/bundle-1995.json`, credited in SOURCES.md). Depth behind the middle in cm on the face itself (lamp surrounds and a grille, about lamp height), with the error from leaving out one photograph at a time:

| | 0.5 m | 0.93 m | 1.07 m |
|---|---|---|---|
| Northern, 5 photos | 0.9 ± 0.6 | 8.4 ± 0.9 | 10.5 ± 0.6 |
| our front | 0.5 | 7.9 | 10.5 |

One curve fits both lines: flat to 0.37 m each side of the centre, easing over 30 cm, then straight from 0.67 m, turning back 19 cm for each metre out (chi-square 4.9 on 6 degrees of freedom over both lines' points). Keep it one smooth bend: corners in the plan beside the door showed as ripples in the shading.

The face is upright: no lean, only the rounded edge under the roof.

## The door's surround

Under the leaf is a real gap 6 mm tall and 3 cm deep, down to the step, measured on three photographs.

A lip across the top only, cut through as two slopes to a soft ridge, 2.8 cm tall and 5 mm deep, its ends no wider than the side strips. The three-quarter photos set the depth: its ends barely stand off the panel (an estimate to a few mm). The gap round the leaf is matt black, about 5 mm at the top and 3.5 mm at the sides, and the window's black border has near-square corners (radius 5 mm). Its lofts hang `on: 'face'`, so they follow the front's curve and the door's top edge stays straight.

Inside the lip a flat frame is mitred round the leaf, and there are no screws in the leaf. Archey approved this frame on 2026-12-30.

## Front fittings

The grab handles are flat straps 2.4 cm off the face, their rounded ends bolted flat to it with a small dark screw each (the same on both lines). The step under the door is bowed in plan.
The door's catch is a small plate with a lever on the door's right seen head-on, and the lower light stands about 1.7 cm proud of the curved face.

The small lamp nearest the door is one full round lens 5 cm across, about 2 cm behind the front, solved in 3D from four to eight views a line (1995 19 mm, 1996 32 mm, sd 3 to 5 mm, so both are given one depth). It sits at the oval's mid-height, in a half-moon window inset 16 mm from the black's edge, whose straight side is 3.55 cm from the lamp. Its centre is measured, not centred by eye; head-on it looks level and from above it looks a little high, as the real one does.
