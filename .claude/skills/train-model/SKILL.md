---
name: train-model
description: Make or improve a 3D train model in this repo until it matches photos of the real train. Use when asked to add a class, model a train, or fix how one looks.
---

# Make a train model

Read README.md and CONTRIBUTING.md first. This adds how to build a model so that it comes out right.

## Axes and views

Use these names in talk and labels: x is across the train, y is up, z is along it, the way the rails
run. The front view is xy, the side view yz, the view from above xz.

The code is named differently and stays so: in `spec.json` x is along the train, y up and z across;
in Blender x is along the train, y across and z up.

## Start

- Take a class whose `spec.json` needs bringing up to the photos (an old `done` in its `checklist.md` is not
  checked). Look in `gh pr list` and `git log --all -- classes/<code>`, then tell the team: unpushed work shows in neither.
- A full build can take 11 GB of memory. Aim at the app's `hero` and `plate` views, one end of the train; interiors matter little.

## Shape: measure from photos first

For every train, curvy too (CONTRIBUTING.md, "Measure from photos"); skip only for lack of photos, and say so.

1. **Gather** photos from clearly different sides, some from above; check units match.
2. **Mark** the same corners, edges and lamp centres on each, the rails, a published width for scale, and
   three points along any straight edge.
3. **Solve**, leaving each photo out in turn: change a shape only if the difference keeps its side whichever
   goes, and give the spread.
4. **Overlay** the right version of the model, each point at its own distance along the train, never sliding
   it to fit. Sample colours from the original, never an evened photo.
5. **Check** the finished model, without tuning to its list: change the curve that defines the shape, or write
   the difference down.

On smooth curves claim no more than seams, paint edges and the skyline show; points from our model prove
nothing. Then build the main curves (cab, door, mid-car) and roof units, smooth through few
points, then panels and gaps, doors and windows, small parts, paint and lettering. No section or roof unit may
pass the loading gauge or cleared outline (published figures), though fitting proves no shape right.

## Build

**One half, mirrored.** Trains are nearly always symmetrical.

- The body comes from half a section and half a plan; keep it so. A part across the centre line (roof,
  nose) is one piece from a half profile. Make the far end copy the near one.
- Describe a part on each side once: `parts` and `pockets` default to both sides, a face item takes
  `mirror`, a cut takes `both`, your own builder has `mirrored()` in `pipeline/blender/forms.py`.
  Lettering must still read the right way round.
- Make one-sided only what a photo shows so. Fit both sides' photos together; if they seem to
  disagree, suspect a camera.

**Two angles.** Before building anything intricate or 3D, work out its depth and direction from at
least two: a pipe's bend can go out or down, what seems to hang below it may be only its shadow, and a
bend in one photo alone may be dirt or the camera. Check how it's made on two units or more.

**Few clean curves.** Trains are streamlined: a surface usually curves one way, out or in. Loft it from a few
smooth curves with few control points, never point by point, and reverse the curve only where two photos show
it. Check with `bun scripts/render-all.ts --only <code> --stripes` (pictures in `out/stripes/`): the stripes
and the blue lines across them should run even and flowing, left mirroring right. A pinch, kink or wobble
where the train has no edge is a fault: fix it with fewer, cleaner sections, not local smoothing. Where a
shape is wrong, change or replace the curve that defines it; never add a correction on top. If a fix would
stack one correction on another, stop and redefine the base curve: stacked ones on the S7's front made
ripples, wavy sides and a corner in a smooth ridge, each fix breaking another part. A door frame's edge
against a ruled line, on an undistorted photo, shows the cross-section: straight where the side is flat,
bending where it curves.

**Designed lines.** Before tracing, look at the part and decide what shape or path it should end up as
(straight, arc, bent rod, one smooth sweep, flat panel with a soft corner), and from that how many points it
needs; the trace only places them. A wiper rod is a bent rod: three points and a bend radius. This holds for
panel gaps, pipes, handrails, stripes, lining and paint edges too: a clean line 2 to 3 cm off beats a wobbly
one closer to the trace. A long list of points for one line or edge in the spec or code means the trace was
copied: refit it before rendering. Lines that meet at one point on the real train share that point. Related
edges (an opening, its black band, glass and ridge), paired rods and a line following a panel's edge hang off
one parent curve at constant offsets. A closed outline may be two curves meeting at a soft corner: find it
first.

**Count the pieces.** For a part with corners (a window, a hatch, a frame, a short panel gap),
`scripts/accuracy/pieces.py` says from dots traced on the photo how many sides it has, which are straight and
which curved, and how round the corners are (NumPy, SciPy):

```sh
python3 scripts/accuracy/pieces.py dots.json --closed --noise 2.5 --svg outline.svg
```

`dots.json` is `[[x, y], ...]` in order, leave out `--closed` for an open line. Give it dense dots snapped to a
sharp photo's edge, a hundred or so; it has not been tried on a dozen picked by hand. `--noise` is how far a dot may be off, in the
dots' units: left to itself it comes out low on a large photo, so give 2 to 4 px and believe what stays the
same. Take the count and the radii as a suggestion and lay the outline over the photo:

- A single gentle sweep can come out as several straights, and an S gets short extra pieces.
- A small, dim or steeply seen part (a headlamp) gets corners it hasn't got; a small rounded corner can come
  out sharp.
- It works in the dots' own flat plane, perspective and all.
- To check a line you have drawn, look at where its curvature changes sign; this adds little.

**As the real one is made.** This is what goes wrong most. Decide whether each part is glass, seal, frame,
recess, separate piece or the surface changing shape, and how far it stands out or in; don't carry that over
from another class. Paint, glass and brackets differ between trains of one class: match the one you're
modelling.

- The body is one piece with its panel gaps cut in: narrow, square-edged, no bevel or lip, each running
  until it meets another line or edge, never stopping in mid air. Uneven paint is each panel's own, none
  running across a gap; glass stays smooth. Only parts that move (nose, doors, hatches) are built
  separately, from the start, joined where the real ones are.
- A change of colour is usually paint, which has no thickness: colours, patterns, stripes and most
  lettering lie on the surface of their part. Give something its own thickness or edge only if the real
  one has it, as raised cast letters. Let shape cast the shadows.
- Lettering scales evenly in width and height: if it doesn't fit, the font or spacing is wrong.
- A dark line round a part may be its frame's outer edge, not the glass's: find both. Seals are rounded
  and barely proud, their highlight no second ridge. A real fold or lip is often under 1 cm wide, on
  pale or shiny paint only a change of shading.
- Look up the coupler type, count the wipers, see which way lamps face; model nothing no photo shows.
- Don't copy dirt, wet, sun or reflections into shape or paint: take colours from a clean unit in shade.
  Black in light photographs as grey: judge it where least lit or beside a known black, and neighbouring
  panels that differ only by glare are one colour.

## Work in small rounds

Two or three fixes, a low-resolution render of just the view that shows them (`--quick`, or `--grey --body`
for shape, with `--crop`), then for the reviewer: real | before | now, numbered arrows on what changed, and
what the render leaves out. Full quality at the end. Show a shape as soon as it builds, in quick plain grey
beside the photo; colour and full comparison sheets come after the shape is agreed.

## Look at every join

Before showing it, look at the whole train beside a photo: one look, not a list of checks. At the end,
render `--views face,close,side --scale 2` and go through `out/large/<train>-<view>-crops/` wherever paints,
seams or parts meet: would this be acceptable on a real train, with real customers?

- Paint stopping short of an edge or running past it, a sliver of a third colour, a tip poking through.
- A line ending at nothing, a part fixed to nothing, something seen through a window or gap that couldn't be.
- A surface, edge or corner straight, curved or smooth where the real one isn't.

## Photos

Outside Commons, take only the licences `scripts/fetch-ref.ts` keeps, checked on the photo's own page,
and credit them. A contributor's own photos are credited to them and never committed; crop passers-by
and strip metadata from any sheet you post.
