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
- Work from the latest `origin/main` (`git fetch` first), and bring it in again when it gets something you need.

## Shape: measure from photos first

For every class and every change of shape, before anything is drawn, not only when something looks wrong
(CONTRIBUTING.md, "Measure from photos"); skip only for lack of photos, and say so. In this order:

1. **Gather** photos from clearly different sides, some from above and some close up; check units match.
2. **Mark** the same corners, edges and lamp centres across them, the rails, and a published width for scale.
3. **Place** them with `scripts/accuracy/bundle.py solve`, which finds every camera and mark from the photos alone
   (a camera `match.py` poses on our model can't show the model wrong). Leaving each photo out in turn, change a
   shape only if the difference keeps its side whichever goes, and give the spread.
4. **Check the whole shape** (below) before any outline or close-up.
5. **Fit every outline** (below).
6. **Overlay and check** the right version of the model, each point at its own distance, never slid to fit or
   tuned to the list: fix the defining curve, or write down the gap. Take colours from originals, not evened photos.

**Always use the photo's real lens data** for its camera, for placing, overlaying and matching alike: hold the
focal length to it, corrected for cropping, resizing and digital zoom, and say so when a photo has none. Fit long
lines along the train, not only points on the front, which can't tell distance from focal length, and the rails
where the track is straight and level: 1435 mm between inner edges (CONTRIBUTING.md, "Measure from photos").

On smooth curves claim no more than seams, paint edges and the skyline show. No section or roof unit may pass
the published loading gauge or cleared outline.

## The whole shape before any detail

Start as soon as the cameras are placed and there is a body to render: close-ups don't show a low roof or a
corner tucked in too far.

1. **Whole front.** Take a photo showing front and side together, render from its own camera (`bundle.py
   overlay`) and put the whole front beside it. Do it again after each round of changes, and show it with every
   set of close-ups.
2. **Silhouette.** Lay the real roof, shoulders, corners and bottom over ours, with the gaps in cm. Confirm
   them on a second photo before moving the body.
3. **Cross-sections.** Check the passenger coach's, and the cab's at a few places, against head-on photos and
   published sizes. Settle the coach first, as the cab blends into it; mark what no photo can settle as unknown.
4. **List** every difference, region by region, biggest first, and fix in this order: body shape; large parts
   missing or wrong, and colours; then details (panels and gaps, doors and windows, small parts, lettering).
5. **Compare with `origin/main`'s version** from the same camera, and list what changed since the class's reference
   (CONTRIBUTING.md, "Nothing gets worse"). The photo judges each change; an older model is never the target.

## Outlines: fitted, never drawn by eye

Every visible one (paint edges, panel gaps, frames, windows, lamps, hatches, doors): a few points traced by eye
give the wrong shape. Logos and lettering follow CONTRIBUTING.md, "Adding a livery".

1. **Sample** a hundred or so dots along the real edge, in order and snapped to it, in the closest, squarest,
   sharpest photo of it, and again in every other photo that shows it.
2. **Split** each photo's dots into straight lines, single curves and corners (NumPy, SciPy):
   ```sh
   python3 scripts/accuracy/pieces.py dots.json --closed --noise 2.5 --out pieces.json --svg outline.svg
   ```
   `dots.json` is `[[x, y], ...]` in the photo's pixels; no `--closed` for an open line. Left to itself the noise
   comes out low on a large photo, so give 2 to 4 px and keep what stays the same.
3. **Solve one shape:** mark the joins as points, give each piece a `fits` entry between two of them (`along` its
   longest axis, `degree` 1 straight, 2 curved) with every photo's dots for it in `curves`, and solve again.
4. **Look** at it over each photo before any render: `outline` in `pieces.json` is in the photo's pixels, and
   `lines.py` draws it where `match.py` has a camera (CONTRIBUTING.md, "Draw the lines").

Where the split looks wrong, give it better evidence, never your eye:
- Several straights for one sweep, or extra pieces in an S: raise `--noise`, compare photos, halve the S.
- Corners a small, dim or steeply seen part (a headlamp) hasn't got, or a small round one come out sharp: use a
  closer or squarer photo and more dots there, and keep what two photos agree on.
- It works in the photo's flat plane, perspective and all: take sizes and depth from the solve.

**Designed lines.** From one corner to the next, each line, pipe, handrail or stripe is straight or one simple curve
with few points (a wiper rod: three and a bend radius); a clean run 2 to 3 cm off beats a wobbly one on the dots.
That is for each run, never a whole outline: a gap round a nose is several runs, not one oval. Find the corners the
photos show, however subtle, before fitting anything, and keep every one. A long list of points for
one in the spec or code was copied: refit. Lines that meet on the real train share that point. Related edges (an
opening, its black band, glass and ridge), paired rods and a line along a panel's edge run parallel, off one curve.

## Build

**One half, mirrored.** Trains are nearly always symmetrical.

- The body comes from half a section and half a plan; keep it so. A part across the centre line (roof,
  nose) is one piece from a half profile. Make the far end copy the near one.
- Describe a part on each side once: `parts` and `pockets` default to both sides, a face item takes
  `mirror`, a cut takes `both`, your own builder has `mirrored()` in `pipeline/blender/forms.py`.
  Lettering must still read the right way round.
- Make one-sided only what a photo shows so. Fit both sides' photos together; if they seem to
  disagree, suspect a camera.

**Two angles.** Before building anything intricate or 3D, get its depth and direction from at least two: a pipe's
bend can go out or down, what seems to hang below it may be its shadow, and a bend in one photo may be dirt or
the camera. Check how it's made on two units or more.

**Lamps face forward.** Headlights are generally made so: the glass and its ring follow the slope and curve of
the skin, and the lamp behind faces straight ahead along the train, set back in its housing, deeper where the
skin falls away. Never lay the lamp itself on the skin, or put a flat disc at the surface. The photos decide:
mark points round the lamp's own ring, not the glass's, on several, solve them and take the way their plane
faces. A round lamp or glass in a sloping skin has an oval opening, so an oval outline is no proof of an oval
lamp. Look from the side and three-quarters before calling it done, as head-on hides the fault. `Face.lampRake`
lays lamps along the skin, so set it only where the photos show the lamps themselves lean.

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
- Look up the coupler type, count the wipers; model nothing no photo shows.
- Don't copy dirt, wet, sun or reflections into shape or paint: take colours from a clean unit in shade.
  Black in light photographs as grey: judge it where least lit or beside a known black, and neighbouring
  panels that differ only by glare are one colour.

## Work in small rounds

Two or three fixes, `bun scripts/drift.ts <train>` to see what else they moved, a low-resolution render of just the
view that shows them (`--quick`, or `--grey --body` for shape, with `--crop`), then for the reviewer: real | before |
now, each change judged against the photo, numbered arrows on what changed, what
the render leaves out, and the whole front beside its photo. Full quality at the end. Show a shape as soon as it
builds, in quick plain grey beside the photo; colour and full comparison sheets come after the shape is agreed.

## Look at every join

At the end, render `--views face,close,side --scale 2` and go through `out/large/<train>-<view>-crops/` wherever
paints, seams or parts meet: would this be acceptable on a real train, with real customers?

- Paint stopping short of an edge or running past it, a sliver of a third colour, a tip poking through.
- A line ending at nothing, a part fixed to nothing, something seen through a window or gap that couldn't be.
- A surface, edge or corner straight, curved or smooth where the real one isn't.

## Photos

Also collect photos of the class when new, or just after an overhaul or repaint: our models are clean trains, and
these show what is design and what is age (clear or cloudy glass, true colours, crisp panel lines, what a leftover
mark or recess is; the 43's lamp glass, cloudy on worn trains, was clear in 1979). List what has changed since
(lamps, grilles, doors, livery; prototypes differ from production) and take only what is still the same. The
licence rules below still apply: unlicensed photos are for looking only.

Outside Commons, take only the licences `scripts/fetch-ref.ts` keeps, checked on the photo's own page,
and credit them. A contributor's own photos are credited to them and never committed; crop passers-by
and strip metadata from any sheet you post.
