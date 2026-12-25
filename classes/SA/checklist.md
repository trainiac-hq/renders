# DSB S-tog class SA: detail checklist

Compared on 23 December 2026 with the free photographs in SOURCES.md, in the
livery repainted from 2019 (`SA-DSB`): the camera matches on the 2019
photographs n01 and n04, the flat elevation, the reference pairs in
`spec.json` `pairs`. A second reader saw the pairs before the front was rebuilt,
and has not seen it since.

Ticked only where the render and a photo were compared from the same view.

Status: `todo`, `partial` (present, not yet matching), `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile and plan | Rounded, raked front with broad red corners | done by eye beside the photos (both side cameras pass; no match scores the front, which may be 0.1 m out) |
| 2 | Black mask | One flat sheet of dark glass from the matt black roof cap to below the lamps, large rounded lower corners | done |
| 3 | Sign band over the screen | Orange line letter, one round lamp, "S" hexagon, behind the glass | done (the real signs are smaller and fainter) |
| 4 | Windscreen and wipers | One screen, a double arm with a tall blade on the right, a short double blade lying on the left | partial (reflection softer than a mirror but plainer than a photo, nothing of the cab seen inside) |
| 5 | Lamps | Dim white lamp outboard of a red LED cluster in a rounded housing each side | done |
| 6 | Coupler and blocks | Wide flat coupler set back in its opening, ribbed bumpers following the corner, warning stickers | partial (coupler drawn as flat plates, with no hooks or hoses) |
| 7 | Cab door | Narrow red door, small high window, rain strip | done (the real door's curved foot and the strip's studs are not drawn) |
| 8 | Passenger doors | Two pale grey leaves, tall rounded windows, curved foot, buttons, pram sign | done |
| 9 | Windows | Rounded windows with rubber surrounds in a black band that stops at the cab door | partial (no window stickers) |
| 10 | Door and window places | End car and inner car | done (elevation.py 15 of 15 within 6 cm of the spec; camera matches within 6 cm) |
| 11 | Paint | Deep red, black band, dark grey skirt | partial (red from two photographs, not white balanced) |
| 12 | "DSB" and "DOT" | By the passenger door on every car | done |
| 13 | Unit number | On the front and the skirt of the end car | partial (inner cars' numbers not drawn) |
| 14 | Destination signs | Black strip with the line's square and white text in a low red housing over each door | done (the text is a plain bar) |
| 15 | Articulation | Bellows between short cars, one axle per joint | partial (bellows flat at this size, no dampers) |
| 16 | Skirt and axles | Dark panels cut up over single axles, 0.84 m wheels | partial (panel details not drawn) |
| 17 | Roof | Red, with the pantograph on the second car | partial (no roof photograph from above) |
| 18 | Length | Eight cars, 83.78 m | partial (four are drawn; model 83.72 m) |

## Checks, and what they do not cover

- Camera matches: n01 worst 5.69 cm and n04 5.95 cm (limit 6). The Nordhavn
  match scores no point (every held-out point is unconstrained in depth), and
  `match.py` scores no point on the front face.
- Render validation 66 of 66, `validate --only SA-DSB` 20 of 20,
  `elevation.py` all within 6 cm, `bun test` 9 of 9.
- `edges.py`, five runs: the elevation's red to black (whole, and the box
  `--box 200 100 1800 340`), its red to skirt grey, and the n04 and n01 flat
  matches; worst wobble 0.25 to 0.46 px (limit 0.6) over 5 to 13 edges.
- There is no freely licensed side diagram, so `calibration` points at a side
  photograph and nothing is laid over the elevation.
