---
name: train-model
description: Make or improve a 3D train model in this repo until it matches photos of the real train. Use when asked to add a class, model a train, or fix how one looks.
---

# Make a train model

Read README.md and CONTRIBUTING.md first: they say how to add a class, measure it, render it and
check it. This adds what they don't, mostly the mistakes people have caught in finished-looking work.

## Start

- Pick one class. Nearly all have a `spec.json` already, so the job is usually to bring one up to the
  photos. Its `checklist.md` may be old: a `done` there is not checked.
- Tell the team which class you're taking before you start, and look for it with `gh pr list` and
  `git log --all --oneline -- classes/<code>`. Work not yet pushed shows in neither.
- Set `BLENDER` to Blender's path (the default is the macOS app). The measuring tools need the Python
  packages under CONTRIBUTING.md's "Set up". A full build can take about 11 GB of memory.
- Aim at what the app shows: the `hero` and `plate` views, one end of the train. Get the outside right;
  interiors matter little.

## Cameras

A wrong camera makes a good model look wrong and a wrong one look good.

- Fix the focal length from the photo's EXIF: `"focalPx": "exif"` in the match file. The copy in
  `refs/` usually has none, so copy the 35 mm focal length and the original's width and height from the
  photo's Commons page into the file's `exif` (the top of `scripts/accuracy/match.py` has the form; a
  cropped copy can't use it). A focal length left to the solver has come out 2.6 times off.
- Spread the points along the whole side, not only near the cab, with some off its flat (axle boxes,
  bogie frames).
- List the front's points under `holdout`, so the front tests the model, and read the errors printed
  for them: a solve can say `ok` with the front far out, under `face NOT scored`.
- Check against the rails, which don't depend on the model: render the view with `--track` (1.435 m
  gauge) and see that they lie on the photo's rails and run to the same vanishing point.
- Put the model in the photo's camera and light early. Faults that close-ups hide show there at once.

## Work in small rounds

Two or three fixes, a low-resolution render of only the view that shows them (`--quick`, or `--grey
--body` for shape, with `--crop`), then a picture for whoever is reviewing. Full quality at the end.

The picture is real | before | now, with numbered arrows on what changed, wide enough to tell what is
being looked at. Say what a test render leaves out.

## Check before showing anyone

In order of how often a person had to point it out.

1. **Built the wrong way.** The most common by far. For every part, decide from two or more units
   whether it is glass, seal, frame, recess, a separate piece or just the surface changing shape, and
   how far it stands out or in. Don't carry it over from another class. Seen: bonded glass given raised
   rubber seals; a flush hatch drawn as a box; a recessed screen standing proud; a surface that swells
   out stuck on as a block; a coupler hung in front of the opening it sits up inside. Seals are rounded
   but barely proud; a highlight along one is not a second ridge; a curve made of flat strips shows lines.
2. **Light or dirt modelled as the train.** Don't copy dirt, fading, sun or reflections into shape or
   paint. A shadow is not a black line: make the shape cast it. Don't take a colour from a part in
   direct sun or wet (black wipers, skirts and fronts have come out grey): check a second photo, in
   shade, of a clean or newly painted unit.
3. **Outline not the real one.** Lay the traced lines over two photos. A straight edge stays straight:
   a bend seen in only one photo is more likely dirt, perspective or the camera. Do the sides as
   carefully as the front, down to where each panel splits.
4. **Small parts.** Wipers (how many, their shape and weight), coupler (look up the type), lamp rims,
   display size, numbers clear of panel gaps. Nothing on the model that no photo shows. Make the far
   end copy the near one, so the two can't drift apart.
5. **Creases missed or soft.** Look for a second change of angle in a panel, and small lips along top
   edges. A real fold is often under 1 cm wide. On white or shiny paint it may show only as shading:
   crop that panel, look at the brightness across it, and compare photos from different angles to tell
   a crease from a reflection.

Photos from outside Commons need the same licences `scripts/fetch-ref.ts` keeps (public domain, CC0,
CC BY, CC BY-SA), checked on the file's own page, with their credit.
