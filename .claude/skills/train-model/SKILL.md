---
name: train-model
description: Make or improve a 3D train model in this repo until it matches photos of the real train. Use when asked to add a class, model a train, or fix how one looks.
---

# Make a train model

Read README.md and CONTRIBUTING.md first. This adds how to build a model so that it comes out right.

## Start

- Take a class whose `spec.json` needs bringing up to the photos (an old `done` in its
  `checklist.md` is not checked). Look in `gh pr list` and `git log --all -- classes/<code>`, then tell
  the team: unpushed work shows in neither.
- A full build can take 11 GB of memory.
- Aim at the app's `hero` and `plate` views, one end of the train. Interiors matter little.
- Get photos from several directions, some from above the train: side views alone mislead.

## Build

**One half, mirrored.** Trains are nearly always symmetrical.

- The body comes from half a section and half a plan; keep it so.
- Describe a part on each side once: `parts` and `pockets` default to both sides, a face item takes
  `mirror`, a cut takes `both`, and your own builder has `mirrored()` in `pipeline/blender/forms.py`.
  Lettering must still read the right way round.
- Make a part across the centre line (on the roof or nose) as one piece from a half profile, joining
  cleanly in the middle. Make the far end copy the near one.
- One-sided parts are only those a photo shows so. Fit the half to photos of both sides together; if
  the sides seem to disagree, suspect a camera.

**Few clean curves.** Trains are streamlined: a surface usually curves one way, out or in. Loft it
from a few smooth curves with few control points, never point by point, and reverse the curve only
where two photos show it. A glossy render under striped reflections shows where it is lumpy.

**As the real one is made.** This is what goes wrong most. From two or more units, decide whether
each part is glass, seal, frame, recess, separate piece or the surface changing shape, and how far it
stands out or in; don't carry that over from another class.

- A dark line round a part may be its frame's outer edge, not the glass's: find both.
- A panel line is a real gap; a change of colour is usually paint. Let shape cast the shadows.
- Seals are rounded and barely proud; a highlight along one is not a second ridge.
- A real fold or lip is often under 1 cm wide, on pale or shiny paint only a change of shading.
- Look up the coupler type, count the wipers, and see which way lamps face from a second angle. Model
  nothing that no photo shows.
- Don't copy dirt, fading, wet, sun or reflections into shape or paint. Take colours from a clean unit
  in shade: sun, wet and dirt turn black parts grey.

## Cameras

- Fix the focal length, which the solver can get badly wrong: `"focalPx": "exif"` in the match file.
  The copy in `refs/` usually lacks EXIF, so put the Commons page's figures in the file's `exif` (form
  at the top of `scripts/accuracy/match.py`; not for a cropped copy).
- Solve on fixed points that don't depend on the part in doubt (rails, buffers, screws, plate
  corners), spread along the whole side, some off its flat (axle boxes, bogie frames).
- `match.py` fits lens distortion only when it solves the focal length, so with that fixed,
  undistort a photo whose straight edges bow.
- List the front's points under `holdout`, so the front tests the model, and read their errors: a
  solve can say `ok` with the front far out.
- When a part fits from one angle and not another, solve the views together before changing it, and
  never slide an overlay to fit. The fault may be elsewhere: a headlight can look wrong because the
  skin round it is a few centimetres too far in.

## Trace and compare

- Trace zoomed in on the full-size photo, following the real edge with dense points that make a smooth
  curve, not a few joined by straight lines. Look it over at 200 to 300% before building to it.
- Use two photos or more: a bend seen in only one is likely dirt, perspective or the camera. Give the
  sides the same care as the front.
- Compare the model with the photo itself, not your trace of it: its edges drawn on the photo, or the
  two blended (`match.py overlay`). Do this early; faults that close-ups hide show at once.

## Work in small rounds

Two or three fixes, a low-resolution render of just the view that shows them (`--quick`, or `--grey
--body` for shape, with `--crop`), then for the reviewer: real | before | now, numbered arrows on what
changed, and what the render leaves out. Full quality at the end.

## Photos

Outside Commons, take only the licences `scripts/fetch-ref.ts` keeps, checked on the photo's own
page, and credit them. A contributor's own photos are credited to them and never committed; crop
passers-by and strip metadata from any sheet you post.
