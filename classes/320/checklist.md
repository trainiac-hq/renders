# Class 320, ScotRail: detail checklist

Compared again on 29 November 2026 with the photographs in SOURCES.md, side on and at
the angle the pictures are drawn from, for ScotRail: dimensions,
front, doors, windows, paint, marks, underframe and roof. The numbers are in
`spec.json` with their sources in `trace`. The rows below are from October and
describe the render of then.

From Commons photos: 320 415 at Airdrie, September 2026 (front three-quarter,
tail lamps lit), a 320 at Motherwell, April 2026 (front three-quarter). Both
in Saltire livery.

Before a shape item is ticked, the render and the photo are compared from
the same view, side by side at the same scale, and the difference checked
is written down. Left and right are judged against the unmirrored photo.

Built from classes/320/spec.json. Rows last compared on 2026-10-06 against
64-sample renders (before that day's door and
number changes; see notes.md).

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile | Near-flat face, slight rake over the windows, rounded dome above | done |
| 2 | Nose plan | Flat face, rounded vertical corners | done |
| 3 | Windscreens | Two large panes split by a narrow central pillar, black surround; no gangway door | done (face-404 and face-304 pairs) |
| 4 | Cab side window | Cab door with drop light right behind the corner | done |
| 5 | Yellow panel | Yellow from under the screens to the lamp strip, its tongue between the housings | done (face-404/face-304 pairs) |
| 6 | Dome and line | Dark dome over the face, thin orange line along its lower edge | done (face-404 pair) |
| 7 | Lamp clusters | One dark strip per side along the bottom of the yellow, inner end rounded up | done (face-404/face-304 pairs) |
| 8 | Lamp order | Marker outboard, headlamp, red tail inboard | done (face-404 pair) |
| 9 | Lower front | Dark blue below the lamps, two black slots, number in white on the near side | partial (face-404/face-304 pairs: the render put the number on the far side; moved to m -0.857, re-render) |
| 10 | Body colour | Saltire dark blue over body and roof edge | done |
| 11 | Saltire dots | White dots wrap the cab corner in a diagonal; blue dots fade back in a diagonal band | partial (cab-316 and dots-316 pairs: white diagonal right; blue dots are a level 3-step block, the photo's fade diagonally and shrink) |
| 12 | Doors | Saloon doors silver-grey, about 1.4 m | partial (corner-door pair: drawn 1.70 m; spec now 1.40 m, re-render) |
| 13 | Corners | No sharp vertex on any outline | done |
| 14 | ScotRail logo | White "X ScotRail / Scotland's Railway" between doors 1 and 2 under the windows, both cars | partial (placed from p304 and the 318's measure; not yet rendered) |
