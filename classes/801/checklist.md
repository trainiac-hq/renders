# Class 801 Azuma, LNER: detail checklist

Compared again on 29 November 2026 with the photographs in SOURCES.md, side on and at
the angle the pictures are drawn from, for LNER: dimensions,
front, doors, windows, paint, marks, underframe and roof. The numbers are in
the 800's `spec.json` with their sources in `trace`. The rows below are from October and
describe the render of then.

From Commons photos: 801 228 at King's Cross (front three-quarter; lamp
cluster checked in a full-resolution crop, tail lit), 801 203 at King's
Cross (front three-quarter, headlamp lit). The 801 shares the 800's body
and nose drawing (`hitachi.at300`), so shape items follow
classes/800/checklist.md.

No 801-GR render exists yet: in the 2026-10-04 batch every AT300 render
(800, 801, 802, 803) failed in Blender on a missing `decals.r.bin`. Livery
items below are judged on the flat texture the pipeline wrote
(`out/renders/work/801-GR/side-albedo.png`) and must be rechecked on the
render. Ticked only when a crop of the render beside the same area of a
photo matches in shape, position, size and material.

Before a shape item is ticked, the render and the photo are compared from
the same view, side by side at the same scale, and the difference checked
is written down. Left and right are judged against the unmirrored photo.

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose profile and plan | AT300 long nose, as on the 800 | todo (no render; 800 checklist marks the yellow cone shape wrong) |
| 2 | Yellow nose | Yellow cone on the tip plus yellow over the whole upper nose up to the windscreen, "AZUMA" in red under the screen | todo (no render; the 800 drawing only has yellow on the cone) |
| 3 | Red sweep | Red sweep wrapping the nose cheeks from the cone back along the lower flank, rising past the lamp cluster to the cab side window, with a thin gold line above it | partial (texture has a red sweep on the cab flank; no gold line; shape not checked on a render) |
| 4 | Body colour | Silver-white body, satin | partial (texture right; not checked on a render) |
| 5 | Window band | Dark red band through the saloon windows along every car | partial (texture has a maroon band; not checked on a render) |
| 6 | Windscreen | One tall rounded pane in a dark frame, wiper from the lower right | todo (no render) |
| 7 | Lamp clusters | Slanted black recess under clear glass at each side of the yellow, just below the screen's lower corners | todo (no render) |
| 8 | Lamp order | Each cluster: red LED tail lamp low and forward (towards the nose tip), round headlamp high and behind it up the slant (801 228 crop, tail lit; 801 203, headlamp lit; unmirrored). This is the reverse of what classes/800/checklist.md item 20 records | todo (no render; the at300 drawing follows the 800 note, headlamp forward) |
| 9 | Branding | "LNER" on the cab side behind the cab door | todo (missing in the texture) |
| 10 | Doors | Silver leaves with windows | partial (texture has dark grey leaves) |
| 11 | Skirt | Grey valance and underframe | done |
| 12 | Corners | No sharp vertex on any outline | todo (no render) |
