# Class 175 Coradia, Transport for Wales: detail checklist

Compared again on 29 November 2026 with the photographs in SOURCES.md, side on and at
the angle the pictures are drawn from, for Great Western and Transport for Wales: dimensions,
front, doors, windows, paint, marks, underframe and roof. The numbers are in
`spec.json` with their sources in `trace`. The rows below are from October and
describe the render of then.

From Commons photos: 175106 at Cardiff Central (three-quarter, side, tail
lamps lit), 175006 at Dawlish (front, close; ex-TfW in TfW livery; read for
the lamps). Compared against out/renders/175-AW-hero.png, -plate.png and
-ids.png (re-rendered 2026-10-04 22:49). Each item is ticked only when a crop
of the render beside the same area of a photo matches in shape, position,
size and material.

Before a shape item is ticked, the render and the photo are compared from
the same view, side by side at the same scale, and the difference checked
is written down. Left and right are judged against the unmirrored photo.

Status: `todo`, `partial` (present, not yet matching), `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile | Raked windscreen, near-upright lower face, rounded roof edge with two horn grilles and a central dome | partial (rake and rounded roof edge read right in the hero; no horn grilles or dome on the roof cap) |
| 2 | Nose plan | No gangway; flat face with rounded corners | done |
| 3 | Windscreen | Two panes split by a centre pillar, black surround, orange line along its top, two wipers parked at the bottom centre | partial (render has one undivided pane with one wiper raked from the lower left; no centre pillar, no orange line) |
| 4 | Cab side window | Cab door with droplight behind the corner, red band running down the corner | partial (cab door with window present; red corner band missing, the render's yellow wraps round the corner instead) |
| 5 | Lamp layout | Two round lamps each side on one line at the bottom of the yellow, sitting on the white lower face | partial (ids pass has two separate rounded-square housings per side on one line near the bottom; photo has two round lamps without separate boxes) |
| 6 | Lamp order | Each side: small LED marker/tail lamp outboard, larger round headlamp inboard (175006 at Dawlish, 175106 at Cardiff with the outer lamps lit red, unmirrored) | todo (data gives two head+tail housings per side, so each side carries two headlamps with the default headlamp-outboard order; needs one housing per side with `headlamps: 'inboard'`) |
| 7 | Warning panel | Yellow rectangle under the windscreen only, carrying the number; the lower face below the lamps is white | todo (render's yellow covers the whole nose: roof cap, round the screen, the lower face down to the coupler, and wraps onto the cab side) |
| 8 | Livery colours | TfW white/light grey body, broad red band down each cab corner and along the cantrail, red door edges, grey roof | partial (grey body, red cantrail line and red doors present; body too dark a grey, black window band over-strong, no red corner band) |
| 9 | Coupler | Coupler in a black rectangular recess low in the centre | partial (small dark coupler block at the bottom; no recess in a white lower face) |
| 10 | Corners | No sharp vertex on any outline | done |
