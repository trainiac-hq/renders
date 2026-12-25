# DSB S-tog class SE: detail checklist

Compared on 23 December 2026 with the photographs in SOURCES.md. Status:
`todo`, `partial` (present, not yet matching), `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Front, cab door, doors, windows, paint | As the SA | see classes/SA/checklist.md |
| 2 | Cars | SE, SF, SG with two-window bays; SH one window shorter, a cab at each end | done |
| 3 | Axles | Two under SE, one under each of the others | done (within 0.08 m of published) |
| 4 | Pantograph | On SF | done |
| 5 | Bicycle stickers | Big white bicycles on the windows either side of the SE and SF joint | done |
| 6 | "DSB" and "DOT", pram and wheelchair marks | On every car | done for place |
| 7 | SH's front and side | Seen only from behind in the render | partial (not compared from the same view) |
| 8 | Unit numbers | SE car only, front and skirt | partial (other cars' numbers not drawn) |

## Checks, and what they do not cover

- Render validation 73 of 73, `validate --only SE-DSB` 21 of 21, `bun test`
  no failures, `edges.py` red to black 0.38 px and red to skirt 0.25 px
  (limit 0.6).
- `elevation.py`: four windows fail as rendered, because the big bicycles lie
  across the middle of the glass where the check reads it. With those stickers
  left off, all of its checks pass within 0.04 m (limit 0.06).
- No camera is matched on an SE photograph.
