# 1996 Stock: checklist

Compared as `match-t96W`, `match-t96H` and `match-t96C` (the model from the cameras of three photographs) with its edges laid over each.

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Faceted front | Flat in the middle, panels leaning back to tight corners 1.25 m out | done (edges within 3 px) |
| 2 | Cab mask | Flares to the doors' section at its rear edge, its roof piece shorter | done |
| 3 | Grey panel | Round the screens, its foot a V | done |
| 4 | Windscreens | Straight inner edges, one slanting lower corner; each outer edge one smooth curve from the flat top to the bottom corner, the black surround parallel to the glass and 4 cm wide, as the photographs have it | done |
| 5 | End door | Flush, its window, the line's name on a plate | done (lettering drawn here after New Johnston, traced to the proportions of the Northern plate on mattbuck's photograph; no font file) |
| 6 | Lamps | A pill each side: headlamp outboard, square lens, marker | done |
| 7 | Grilles and flap | Two ovals behind slats and an upright, a flap low on one side | done |
| 8 | Handrails, wipers | Wipers hung from over the screens | done |
| 9 | Valance, step, coupler | Grey valance with the number, black ribbed step, wide coupler head | done (drawgear and hoses not drawn) |
| 10 | Body section | Inward lean above the windows, the roof a circle over a lip | done |
| 11 | Doors | Hung outside on their own section, stickers, tape down the meeting edges | done |
| 12 | Bays | Two panes in a black frame, ventilators, bolts; over the doors a box lying along the roof: thin lid, dark louvred front, cream front end, a small domed lamp under it | done |
| 13 | Livery | Blue to 1.022 m up to the doors | done |
| 14 | Marks | Roundel, car numbers | done |
| 15 | Bogies and cases | Outside frames, shoe beam | partial (nominal shapes) |
| 16 | Cab side window | On the right seen head-on only, at both ends of a train | done |
| 17 | Handhold | A sunk slot on the left seen head-on only | done |
| 18 | Bonded windows | Cab side and door windows level with the side, black round their edges | done |
| 19 | Panel gaps | 4.5 mm, near black, round the hatch and end door: photographs read 4 to 8.5 mm (median 6, blur included), and the width is a judgement by eye at the low end | done |
| 20 | Wiper pipes | A thin black pipe above each windscreen: level then down on the right seen head-on, down and inwards on the left | done |
| 21 | Lamp openings | Ovals nearer an ellipse than a stadium, a raised red lip round each, the head lamp lens 14 cm across, as the photographs have them | done |
| 22 | Display, step and end door | Their edges where photographs flattened onto the face have them | done |
| 23 | Lamp units | One design, mirrored: an oval 0.438 by 0.2 m in the middle of its screwed panel, body-red lip just inside the panel (rim and panel read together on mattbuck's photograph), one glossy cover with some sky in it; head, square and small lamps on its centre line, the square 16 mm towards the small one as photographs have it; head lamp a bare silver bowl behind fine upright lines, with its small blue bulb cap; square lens clear moulded with sloped sides over a glowing orange-red ribbed back, as it looks unlit in daylight; small lamp ringed, on a flat dark panel with a straight edge | done |
| 24 | Roof strips | Thin dark grey strips standing 1.7 cm proud over the cab door and the double doors (thinner over the double doors), ending on the roof with no tabs; the lines traced on a 1996 photograph (t02) with its solved camera | done |
| 25 | End door rails | Flat on screwed feet, no pale fitting at the top | done |
| 26 | Later: LED cells | The tail lens shows hardly any of the cells behind it | todo |
| 27 | Later: marker lamp | Some units may have a cluster of three LEDs rather than the single lens modelled | todo |
| 28 | Boxes over the doors | Louvres that show, a near-white cream end, and the small lamp red | done |
| 29 | Front number | 0.128 m high, as on photographs of 2012 to 2023; 2008 and 2010 ones show smaller faded figures, about 0.075 by 0.27 m, not used | done |
| 30 | Cab red's rear edge | One line from the door over the roof to the crown, 0.84 to 0.89 m back | done |
| 31 | Valance and coupler head | The valance in the face's grey, painted as it is; the coupler head a plain grey | done |
| 32 | Cab door's top corner | The recess over the door's leading corner is the seal's dark grey, so the seal runs up to the roof as one curve; a few pixels of red step out at its top | done |
| 33 | Later: stickers | Small green stickers on the end door and the hatch | todo |
| 34 | Roof panels | A matt dull grey that mirrors nothing, with one joint line along it, two rows of small round rivets and joints across 0.96 m apart, read off one photograph (t02) | done |
| 35 | Door seals | Dark grey rubber, not black, near black and matte, 40 mm down a leaf's edge (the data sheet drawing's black edges) and 18 mm where a pair meets; covering the leaf's ends, so no red line shows round a door | done |
| 36 | Lower front panels | Grilles centred in their panels, the panels' outer edges in line with the lamp panel's, the second panel's inner edge in line with its inner one; screws as photographed (on the lamp panels set 13 mm outboard) | done |
| 37 | Lamp and grille panels | Standing slightly proud, rounded corners of one radius, a soft edge with a dark red shadow line, not a cut gap | done |

## Where this stands (2026-12-30)

Done: the rows above. Both trains built at full quality with their checks on; reviewed beside photographs as uploads/jubilee-review-6.jpg and uploads/northern-review-3.jpg (the lamps since as uploads/jubilee-lamps-9.jpg, at quick quality).

Next:
1. Not run since the face changes: the 226-train scene comparison.
2. Rebase onto origin/main, then ask before pushing.

Doubtful: the "Later" rows; the lamp units' depths (no photograph measures them); the roof panels' joints and rivets (one photograph); the red edge near the crown, read on one photograph from above (t69, mattbuck, CC BY-SA 4.0, its camera fitted only near the cab roof); rows that say a rail or colour was judged by eye.

## The front is curved: don't flatten it

It looks flat head-on and people remember it as flat, but seen from above it is flat only to about 0.4 to 0.5 m each side of the centre, then turns back; the cab windows sit on the part that turns. `form.plan` and `form.setback` in spec.json give that curve.

Checked by solving the cameras and 3D points from photographs alone, nothing from the model going in (lamps and panel corners matched across photos; 1996: the `photos` of `scripts/accuracy/bundle-1996.json` on the `stock-1996` branch, credited there and in SOURCES.md). Depth behind the middle in cm on the face itself (lamp surrounds and a grille, about lamp height), with the error from leaving out one photograph at a time:

| | 0.5 m | 0.93 m | 1.07 m |
|---|---|---|---|
| Jubilee, 8 photos | 1.5 ± 0.9 | 8.4 ± 1.2 | 10.4 ± 0.9 |
| our front | 0.5 | 7.9 | 10.5 |

One curve fits both lines: flat to 0.37 m each side of the centre, easing over 30 cm, then straight from 0.67 m, turning back 19 cm for each metre out (chi-square 4.9 on 6 degrees of freedom over both lines' points). Keep it one smooth bend: corners in the plan beside the door showed as ripples in the shading.

The face is upright: no lean, only the rounded edge under the roof.

## The door's surround

Under the leaf is a real gap 2 cm tall and 3 cm deep, down to the step, measured on three photographs.

A lip across the top only, cut through as two slopes to a soft ridge, 2.2 cm tall and 4 mm deep, its ends no wider than the side strips. The three-quarter photos set the depth: its ends barely stand off the panel (an estimate to a few mm). The gap round the leaf is matt black, about 5 mm at the top and 3.5 mm at the sides, and the window's black border has near-square corners (radius 5 mm). Its lofts hang `on: 'face'`, so they follow the front's curve and the door's top edge stays straight.

There is no flat frame and the sides are barely raised: little more than the gap shows. At the leaf's foot each corner has a small flush stepped panel with three screws (not hinges: nothing stands proud). The two screws photos show in its top corners are left off, as Archey asked (2026-12-31).

## Front fittings

The grab handles are flat straps 2.4 cm off the face, their rounded ends bolted flat to it with a small dark screw each (the same on both lines). The step under the door is bowed in plan.

The small lamp nearest the door is one full round lens 5 cm across, about 2 cm behind the front, solved in 3D from four to eight views a line (1995 19 mm, 1996 32 mm, sd 3 to 5 mm, so both are given one depth). It sits at the oval's mid-height, in a half-moon window inset 16 mm from the black's edge, whose straight side is 3.55 cm from the lamp. Its centre is measured, not centred by eye; head-on it looks level and from above it looks a little high, as the real one does.
