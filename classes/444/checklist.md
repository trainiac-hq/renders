# Class 444 Desiro, South Western Railway: detail checklist

Compared again on 29 November 2026 with the photographs in SOURCES.md, side on and at
the angle the pictures are drawn from, for South Western: dimensions,
front, doors, windows, paint, marks, underframe and roof. The numbers are in
`spec.json` with their sources in `trace`. The rows below are from October and
describe the render of then.

From Commons photos: 444 010 at Vauxhall, June 2025 (front three-quarter),
444 043 at Weymouth (front three-quarter, close, tail lamp lit; read for the
lamps). Compared against out/renders/444-SW-hero.png, -plate.png and
-ids.png (re-rendered 2026-10-04 23:32). Ticked only when a crop of the
render beside the same area of a photo matches in shape, position, size and
material.

Before a shape item is ticked, the render and the photo are compared from
the same view, side by side at the same scale, and the difference checked
is written down. Left and right are judged against the unmirrored photo.

Status: `todo`, `partial` (present, not yet matching), `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile | Gangwayed Desiro: upright face, rounded roof edge, lower front stepping back under black ribbed skirts either side of the coupler | partial (upright face and rounded roof edge right; render's lower face steps out then back in a zigzag at lamp height rather than stepping back under skirts) |
| 2 | Nose plan | Flat face, rounded corners, central gangway with rubber bellows | partial (flat face, corners and central gangway right; no bellows) |
| 3 | Gangway | Black door with a yellow lower panel, in a grey frame with ribbed bellows sides, from roof to coupler | partial (frame from roof to coupler present, jogging sideways where the lower face steps; door drawn in body navy with no yellow lower panel) |
| 4 | Windscreens | One each side, black frame, wiper parked up the inner edge; black band above carrying the unit number in white | partial (screens and black frame right; wipers parked up the outer edges, no number band) |
| 5 | Cab side window | Cab door with droplight behind the corner | done |
| 6 | Warning panel | Yellow C round the outer edge of each cab face from the roof to the lamps and across under the windscreen; dark navy elsewhere | todo (render yellow only on the lower face round the lamps and coupler; nothing up the outer edges to the roof) |
| 7 | Lamp layout | Each side: three round lamps flush on the yellow in a triangle, no housing: large headlamp and small marker side by side, red tail lamp below between them | todo (one small dark housing per side tucked into the step of the lower face, its lamps barely visible; no triangle of three) |
| 8 | Lamp order | Each side: headlamp inboard, small marker outboard, red tail lamp below between them (444 043 at Weymouth, unmirrored) | todo (data default gives the headlamp outboard, tail beside it; needs `headlamps: 'inboard'` and a third lamp below) |
| 9 | Lower front | Black ribbed skirts either side of a black coupler recess | todo (yellow lower face, small coupler block) |
| 10 | Livery colours | SWR dark navy cab end and lower bodyside, white upper bodyside beyond the first section, thin yellow line along the solebar, light blue door edges | partial (navy cab section with a diagonal into a white upper bodyside, light grey roof and yellow solebar line right; first door rendered white where the photo's is white with light blue edges, and the cab section doors navy) |
| 11 | Corners | No sharp vertex on any outline | done |
