# DSB S-tog class SA: detail checklist

Compared on 23 December 2026 with the free photographs in SOURCES.md, in the
livery repainted from 2019 (`SA-DSB`): the camera matches on the 2019
photographs n01 and n04, the flat elevation, the reference pairs in
`spec.json` `pairs`, and a second reader who saw only the pairs and the photos.

Ticked only where the render and a photo were compared from the same view.

Status: `todo`, `partial` (present, not yet matching), `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile and plan | Rounded, raked front with broad red pillars | partial (matches by eye; neither camera match scores the front, which may be 0.1 m out) |
| 2 | Black mask | One dark glazed panel from the roof to below the lamps | partial (shape right; the roof cap shines more than in the photos) |
| 3 | Sign band over the screen | Line box, centre lamp, square "S" box and a bar under them | partial (box, bar and "S" mark drawn; no centre lamp) |
| 4 | Windscreen and wiper | One screen, one wiper pivoting at the foot | partial (wiper is a plain thin arm, the real one has two) |
| 5 | Lamps | White lamp outboard of a red one in each lower corner, DSB hexagon between | partial (drawn lit; the photos show them dim) |
| 6 | Coupler and blocks | Coupler in a dark pocket, ribbed block either side, yellow stickers | partial (coupler head is pale, the real one dark) |
| 7 | Cab door | Narrow red door, small high window, rain strip | done (the real door's curved foot and the strip's studs are not drawn) |
| 8 | Passenger doors | Two pale grey leaves, tall rounded windows, step | partial (no curved foot, thin joint, no pram sign or buttons) |
| 9 | Windows | Rounded windows in a black band that stops at the cab door | partial (glass greyer than in the photos, no rubber surrounds or stickers) |
| 10 | Door and window places | End car and inner car | done (elevation.py 15 of 15 within 6 cm of the spec; camera matches within 5.6 cm) |
| 11 | Paint | Deep red, black band, dark grey skirt | partial (medians from one sunny photo, not white balanced) |
| 12 | "DSB" and "DOT" | By the passenger door on every car | done for place and size (the lettering is upright, the real "DOT" heavier and slanted) |
| 13 | Unit number | On the front and the skirt of the end car | partial (inner cars' numbers not drawn) |
| 14 | Destination signs | Dark box in a red housing over each door | partial (blank: the line and destination change) |
| 15 | Articulation | Bellows between short cars, one axle per joint | partial (bellows flat at this size, no dampers) |
| 16 | Skirt and axles | Dark panels cut up over single axles, 0.84 m wheels | partial (panel details not drawn) |
| 17 | Roof | Red, with the pantograph on the second car | partial (no roof photograph from above) |
| 18 | Length | The real set is 8 cars | partial (4 are drawn) |

## Checks that do not pass as written

- `edges.py` on a whole render fails twice over for things that are not paint
  edges: the cab door's handle (2.2 px on the elevation) and the joint at the
  end of the first car seen at an angle (0.85 and 0.98 px on the camera-match
  renders). The elevation's band edges alone (`--box 200 100 1800 340`) pass at
  0.41 px, and its skirt line at 0.29 px.
- `validate/facts.json` has no SA entry: no source publishes a length for each
  car, only 83.78 m for the set.
- There is no freely licensed side diagram, so `calibration` points at a side
  photograph and nothing is laid over the elevation.
