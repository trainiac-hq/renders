# Class 803, Lumo: detail checklist

Compared again on 29 November 2026 with the photographs in SOURCES.md, side on and at
the angle the pictures are drawn from, for Lumo: dimensions,
front, doors, windows, paint, marks, underframe and roof. The numbers are in
the 800's `spec.json` with their sources in `trace`. The rows below are from October and
describe the render of then.

From Commons photos: 803 001 at King's Cross, 2026 (front three-quarter,
close, tail lamp lit), 803 001 at Welham Green, December 2024. The 803
shares the 800's body and nose drawing (`hitachi.at300`), so shape items
follow classes/800/checklist.md.

No 803-LD render exists yet: in the 2026-10-04 batch every AT300 render
(800, 801, 802, 803) failed in Blender on a missing `decals.r.bin`. Livery
items below are judged on the flat texture the pipeline wrote
(`out/renders/work/803-LD/side-albedo.png`) and must be rechecked on the
render. Ticked only when a crop of the render beside the same area of a
photo matches in shape, position, size and material.

Before a shape item is ticked, the render and the photo are compared from
the same view, side by side at the same scale, and the difference checked
is written down. Left and right are judged against the unmirrored photo.

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile and plan | AT300 long nose, as on the 800 | todo (no render) |
| 2 | No yellow | No yellow anywhere: the whole nose, cone included, is Lumo blue | todo (no render; the at300 front drawing paints a yellow cone, which must be blue for Lumo) |
| 3 | Body colour | Bright Lumo blue over the whole train, glossy | partial (texture right; not checked on a render) |
| 4 | Nose swoosh | Thin cyan line from under the lamp cluster sweeping forward and down to the cone, with a white highlight stripe under the lamp; a second cyan line along the cab side window's lower edge | todo (texture draws a purple and an orange stripe on the flank instead) |
| 5 | Orange line | Orange line along the top of the windscreen continuing as the cantrail line | partial (cantrail line in the texture; not checked on a render) |
| 6 | Windscreen | One tall rounded pane in a dark frame, wiper from the lower right | todo (no render) |
| 7 | Lamp clusters | One long slanted dark housing on each cheek below the screen corner, under clear glass | todo (no render) |
| 8 | Lamp order | Each housing: red tail lamp low and forward (towards the nose tip), headlamp behind it up the slant (803 001 at King's Cross, unmirrored). This is the reverse of classes/800/checklist.md item 20 | todo (no render; the at300 drawing puts the headlamp forward) |
| 9 | Branding | "lumo" in white on the bodyside, small "lumo" on the upper nose | todo (missing in the texture) |
| 10 | Doors | Silver-grey door leaves | done |
| 11 | Cab window surround | Black surround round the cab side window tapering forward | todo (no render) |
| 12 | Corners | No sharp vertex on any outline | todo (no render) |
