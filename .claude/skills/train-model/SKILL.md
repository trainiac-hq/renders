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

- Take a class whose `spec.json` needs bringing up to the photos (an old `done` in its
  `checklist.md` is not checked). Look in `gh pr list` and `git log --all -- classes/<code>`, then tell
  the team: unpushed work shows in neither.
- A full build can take 11 GB of memory. Aim at the app's `hero` and `plate` views, one end of the
  train; interiors matter little.
- Get photos from several directions, some from above the train: side views alone mislead.
- Work in this order, each right before the next, as reshaping the body moves everything on it:
  cross-sections at a few points (cab, a door, mid-car) and the roof units, compared with photos;
  panels and gaps; doors and windows; small parts; paint and lettering.
  No section or roof unit may pass the loading gauge of its lines, or the train's own cleared outline
  where that applies: use published figures, not copied drawings. Fitting inside proves no shape right.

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

**Few clean curves.** Trains are streamlined: a surface usually curves one way, out or in. Loft it
from a few smooth curves with few control points, never point by point, and reverse the curve only
where two photos show it. Check with `bun scripts/render-all.ts --only <code> --stripes` (pictures in
`out/stripes/`): the stripes and the blue lines across them should run even and flowing, left mirroring
right. A pinch, kink or wobble where the train has no edge is a fault: fix it with fewer, cleaner
sections, not local smoothing.
Where a shape is wrong, change or replace the curve that defines it; never add a correction on top. If
a fix would stack one correction on another, stop and redefine the base curve: stacked ones on the
S7's front made ripples, wavy sides and a corner in a smooth ridge, each fix breaking another part.
A door frame's edge against a ruled line, on an undistorted photo, shows the cross-section: straight
where the side is flat, bending where it curves.

**Designed lines.** Before tracing, look at the part and decide what shape or path it should end up as
(straight, arc, bent rod, one smooth sweep, flat panel with a soft corner), and from that how many
points it needs; the trace only places them. A wiper rod is a bent rod: three points and a bend radius.
This holds for panel gaps, pipes, handrails, stripes, lining and paint edges too: a clean line 2 to
3 cm off beats a wobbly one closer to the trace. A long list of points for one line or edge in the spec
or code means the trace was copied: refit it before rendering. Lines that meet at one point on the real
train share that point. Related edges (an opening, its black band, glass and ridge), paired rods and a
line following a panel's edge hang off one parent curve at constant offsets. A closed outline may be
two curves meeting at a soft corner: find it first.

**As the real one is made.** This is what goes wrong most. Decide whether each part is glass, seal,
frame, recess, separate piece or the surface changing shape, and how far it stands out or in; don't
carry that over from another class. Paint, glass and brackets differ between trains of one class:
match the one you're modelling.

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

## Cameras and comparing

- Fix the focal length, which the solver can get badly wrong: `"focalPx": "exif"` in the match file,
  with the Commons page's figures in its `exif`, as `refs/` copies usually lack them (form at the top
  of `scripts/accuracy/match.py`; not for a cropped copy).
- Solve on fixed points that don't depend on the part in doubt (rails, buffers, screws, plate
  corners), along the whole side, some off its flat (axle boxes, bogie frames).
- With the focal length fixed, `match.py` fits no lens distortion: undistort a photo that bows.
- Hold out the front's points (`holdout`) and read their errors: a solve can say `ok` with it far out.
- A part that fits from one angle only: solve the views together first, and never slide an overlay.
  The fault may be in the skin round it.
- Trace the full-size photo with dense points, checked at 200 to 300%, to measure from: build from few.
- Early on, compare the model with the photo, not your trace: its edges drawn on the photo, or the two
  blended (`match.py overlay`). Faults that close-ups hide show at once.

## Work in small rounds

Two or three fixes, a low-resolution render of just the view that shows them (`--quick`, or `--grey
--body` for shape, with `--crop`), then for the reviewer: real | before | now, numbered arrows on what
changed, and what the render leaves out. Full quality at the end.

Show a shape as soon as it builds, as a quick plain grey picture beside the photo; colour and full
comparison sheets come after the shape is agreed.

Before showing it, look once at the whole train beside a photo, going round by part: nose, lights,
windscreen, doors, roof, underneath. One look, not a list of checks.

## Photos

Outside Commons, take only the licences `scripts/fetch-ref.ts` keeps, checked on the photo's own page,
and credit them. A contributor's own photos are credited to them and never committed; crop passers-by
and strip metadata from any sheet you post.
