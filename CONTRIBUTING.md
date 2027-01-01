# Contributing

## Adding a class

1. **Reference photos.** Find several on Wikimedia Commons, from different
   angles, and take the shape from them first ("Measure from photos", below).
   Fetch those to keep with their attribution:

   ```sh
   bun scripts/fetch-ref.ts 397 "File:Some photo of a 397.jpg" "File:Another.jpg"
   ```

   This saves freely licensed photos to `classes/397/refs/` and lists every
   one in `classes/397/SOURCES.md`.

2. **Spec.** Write `classes/397/spec.json`: the class and its liveries in
   metres, as `DmuSpec` in `classes/dmu-spec.ts` says it (x back from the
   nose tip, y up from the rail head, across from the centre line on the
   face). Good ones to copy from: `333` (a flat electric), `745` (a raked
   nose), `166` (a diesel), `800` (a long nose). It holds
   - `model`: `heights`, `cab` and `next` (lengths, doors, windows, opening
     lights, bogies, roof kit, what hangs under the floor), `nose.profile`
     (its outline from the side), `form` (how round it is in plan, the
     bodyside's shape) and `face` (the front drawn head-on);
   - `liveries`: per operator, its colours, bands, painted shapes, logos
     and lettering;
   - `trace`: where every block was measured and what is unsure.

3. **Wiring.** Build it in its family file (`artFromSpec`; `longNose` in
   `classes/longnose.ts` for a long nose), give the operators their
   liveries (`liveryFromSpec` in `liveries/<ATOC code>.ts`), and add the
   class number and its operators to `classes/fleet.ts`, its bogies and
   coupler to `model/gear.ts` and how deep its doors stand in to
   `model/doors.ts`. A railcar that runs alone says `single`, two cars
   sharing a bogie `articulated`.

4. **Checklist.** Write `classes/<code>/checklist.md`: every visible detail
   of the cab end and side, one line each, with its status. At least: nose
   shape, windscreen and cab window shapes, lamp layout and order (which
   side the headlamp is) and which way the lamps point (nearly always ahead,
   behind a glass that follows the skin: the train-model skill, "Lamps face
   forward"; `bun validate/lamps.ts` lists those turned off ahead), the
   warning panel's shape, livery bands. Tick an
   item only after comparing the render and a photo from the same view,
   side by side at the same scale, and say what you compared. Judge left
   and right on the unmirrored photo.

   Before building any part, look at how the real one is made, on at least two
   units: which pieces it has, what sits in or on what, what stands out and what
   is flush, and what moves. Write that in two or three lines, then model those
   pieces; a flap set in a frame isn't an outline drawn on the side.

5. **Check and render.**

   ```sh
   bun run validate
   bun scripts/render-all.ts --only 397-TP --views hero,plate,close,face,side
   ```

## A class the car pipeline can't draw

A steam locomotive, say, brings a builder of its own instead of steps 2 to 5's
spec and wiring. `classes/<code>/own.json` names its operators and builder and
gives its `length`, `width`, `heights` and `lightness`; the builder is a Python
file with a `build()` that makes the whole train in Blender and returns the
objects the studio should light. `body` names the objects `--stripes` draws
(default `body`). `classes/A4/` is the worked example. Such a
train is rendered only when named with `--only`, has no `--quick` redraw (it is
rebuilt each time) and has none of the pipeline's checks, so look at it.

## Measure from photos

The first step for every class and every change of shape.
`scripts/accuracy/bundle.py` works out, from several photos alone, where each
camera stood and where each marked point is in 3D. Nothing from our model goes
in, so the result can check the model. It needs NumPy, SciPy, OpenCV and
Pillow (`pip install numpy scipy opencv-python-headless pillow`).

**Always use real lens data.** Every camera fitted to a photo takes its focal
length from that photo: the 35 mm equivalent, or the focal length and the
sensor's size, read from the original file (Wikimedia Commons keeps it, and its
API gives it without the full download) and corrected for cropping, resizing and
digital zoom. Hold the fit to it, allowing only a few per cent for rounding and
zoom. Keep the value and its source with the photo's other details, and no GPS
positions, serial numbers or owners' names. If a photo has no lens data, say so
wherever its camera is used and how uncertain its focal length is.

`fetch-ref.ts` keeps each photo's lens data in `classes/<code>/lens.json`
(`--lens` records it alone, for a photo already fetched or only looked at), and
both `bundle.py` and `match.py` hold their cameras to it. A photo with none has
to pin its focal length with points or lines 8 m or more apart along the train,
or the solve fails. The right lens doesn't aim a camera (the 800's, aimed on
nose points alone, drifted 2 to 2.5 degrees, up to 14 cm on lines along the
car), so both also warn when nothing they're fitted on is 8 m or more back from
the front, and give the error there apart from the front's. `python3 scripts/accuracy/lens.py check <code>` lists every
stored camera more than 5% off its photo's lens (`validate` warns of them
too): refit one before shaping or measuring from it. An upload smaller than its
camera's frame may have been resized or cropped, so its lens data is a range;
where you know which, give the record `frame`, the camera's whole frame in the
upload's pixels.

Fit long lines along the train, or other known sizes over a long reach, not only
points on the front: points close together can't tell a near camera with a short
lens from a far one with a long lens, and the fit won't complain. The 390's
cameras came out 16 to 18% short that way, and its nose was shaped to suit them.

The rails are a known line too: 1435 mm between their inner edges, parallel to
the train, at ground height (pick along the middle of each head's top, 1505 mm
apart). Trace both far back wherever the track in the photo is straight and
level, which you check first; they help most where a photo has no lens data.

1. **Photos.** Six or more, at least one nearly head-on. Fetch each at full
   size, with its EXIF:

   ```sh
   bun scripts/fetch-ref.ts --original 397 "File:Some photo of a 397.jpg"
   ```

   It lands in `out/photos/397/`, which stays out of the repository (the
   credit goes in `SOURCES.md`). The marks are what gets committed.

2. **Marks.** First say what each name means (which corner, which edge), under
   `"means"` in the file, so every photo is marked alike. Read rough pixel
   positions off `grid.py`, then place each on a zoomed panel:

   ```sh
   python3 scripts/accuracy/grid.py out/photos/397/a.jpg out/grid.png --step 200
   python3 scripts/accuracy/pick.py out/photos/397/a.jpg out/pick.png door_t=1812,930 door_b=1801,2410
   ```

   Both even out a photo's brightness, to see into dark fronts and washed-out
   roofs (`--raw` doesn't). Colours are still taken from the original.

3. **The file**, `classes/397/points.json`:

   ```jsonc
   { "means": { "door_t": "top corners of the end door leaf, at the gap round it" },
     "front": {
       "reference": "a",            // the most head-on photo
       "width": ["door_t", 0.8],    // a point it shows both sides of, and about how far apart: a start, not the scale
       "zero": "door_b",            // depth is measured from this point, so mark it wherever it shows
       "zero_x": 0.0,               // metres it is back from the model's nose tip, if "model" doesn't name its place
       "side_points": { "cwin_tf": [1.3, 2.7, -1.1] }  // rough x, y, z of points the reference doesn't show
     },
     "photos": { "a": { "file": "Some-photo-of-a-397.jpg", "author": "…", "licence": "CC BY-SA 4.0",
                        "size": [6000, 4000], "f35": 75 } },
     "points": [["a", "door_t", "L", 1812.0, 930.0, 4]],   // photo, name, side, u, v, pixels you could be out
     "rails":  [["a", "L", 1053, 2461, 8]],                // photo, side, u, v: along the top of a rail head
     "priors": [["blue_f", 0, 1.3145, 0.01]],              // a published size: point, axis (x y z as 0 1 2), metres, how sure
     "fits":   { "gutter": { "along": "x", "ends": ["scr_in", "scr_out"], "through": true },
                 "cut": { "along": "x", "ends": ["turn_t", "turn_b"], "degree": 1, "model": "dark" } },
     "model":  { "door_t": "groove top-outer", "head": "lamp-head" },   // check: what a mark is on our model
     "curves": [["a", "gutter", "R", 2100, 1210, 4]] }     // pixels traced along a fitted edge
   ```

   - x is across (positive to the right as you face the front), y up from the
     rail head, z forward out of the front. So side `L` and `R` are your left
     and right facing the front, in every photo, and `C` is the centre line. An
     `L` point is solved as the mirror of the `R` one, so give anything on one
     side only a name of its own.
   - `size` is the file's, in pixels. The focal length comes from `lens.json`,
     found by `file` (or `commons`, its Commons name). `f35`, the 35 mm
     equivalent, is for a photo with no record there, as a contributor's own. A
     cropped photo also gives `native`, the camera's full size. A phone's digital
     zoom is read from the file and counted on top (`"zoom": 1` if its `f35`
     already includes it). `from`, the degrees the camera stood off head-on (positive towards `R`), stops a long
     lens solving mirrored.
   - A `fits` edge is a smooth curve with no point to match (a gutter, a paint
     edge): how its other two coordinates vary `along` one axis, between two
     marked points, `through` them if it meets them. `degree` is 2 unless said.
   - Scale comes from the rails (standard gauge) and `priors`, never from our
     model.

4. **Solve.**

   ```sh
   python3 scripts/accuracy/bundle.py solve 397 --between door_t.L door_t.R
   ```

   Run it with `--once` until the marks are right: a worst pick far above the
   median is usually a wrong mark, and a camera's height and distance should be
   where a person could have stood. Then without `--once`, which also leaves
   each photo out in turn and gives how far every number moves. Quote that with
   the number. Heights move together with the rails each run stands on, so for
   a size ask `--between`. `--drop-point` tries without a doubtful point. `WEAK` is a point
   in under three photos, or all from much the same angle.

5. **Overlay** the model on photos, from their solved cameras:

   ```sh
   python3 scripts/accuracy/bundle.py overlay 397 a b --train 397-TP
   ```

   It renders the train (so give it `BLENDER` and the memory a build takes) and
   writes `out/photo/397-a.png`: the model's edges in cyan and your marks in
   yellow on the photo, with how much of the train is clipped to white or
   black. Swap a badly clipped photo for a better one.

6. **Check** the finished model:

   ```sh
   python3 scripts/accuracy/bundle.py check 397 --train 397-TP   # --tolerance 2, in cm
   ```

   Nothing is judged without a real size: put a published body width, or a
   length between door centres or the like, in `priors`, on marks seen from
   well apart (a width point every photo sees from much the same angle
   leaves everything "can't tell"). On the B07 the final check judged
   nothing because its photos were too alike, so take photos from clearly
   different sides. Each mark named under `"model"` gets a line: how far the
   model is from the photos, and pass, FAIL (over the tolerance and over the
   range as each photo is left out) or can't tell (the photos don't fix it
   that well). Across and up are judged. Depth is only listed unless views
   45 degrees apart or more hold it within the tolerance, and never compared
   for what is sunk behind the skin (lamps, glass). `check.py` lists the
   names. Heights are compared from the `zero` mark, whose own height above
   the rails has its own line, judged only with rails picked on two photos
   or more. A straight edge is a `fits` entry of `degree` 1 with a `model`
   kind, traced in `curves` at three points or more on a photo, so a curve
   where there should be a line shows even when the corners match. It is a
   list to read, not a score to tune: change the curve that defines the
   shape, or leave it and write it down.

## Measuring a class (the accuracy method)

Eyeballing a whole photo misses things; one feature at a time, measured,
does not. The 377, 323 and 800 were done this way, and every class should be.

0. **Fleet first.** Check FLEET.md: render only the operators that run (or
   recently ran) the class, in the livery they carry now.
1. **Evidence.** Fetch the side diagram (Commons has series by Unisouth,
   Chiltern006, WestRail642fan and others; keep PNGs whole with
   `fetch-ref.ts`) and several current photos (`--width 2400`): side,
   three-quarter, head-on, close-ups. List them in `evidence.json` with
   their licence. Only freely licensed files go in `refs/`.
2. **Crops.** In `evidence.json`, one crop per feature: lamp cluster,
   windscreen, warning panel, gangway, cab door, each bodyside door,
   window rows, livery edges at each car end, roof line, bogies.
   `crops.py` cuts them and draws every box on its photo
   (`crops/_boxes-*.jpg`): check the boxes landed before trusting a number.
   Look at each crop on its own and write what it shows in `reading`; give
   the important ones (front, livery, doors) to a second reader too, and
   settle any disagreement with a tighter crop.
3. **Colours** are sampled, never guessed: the median of a clean patch,
   normalised against a white or silver patch on the same surface in the
   same light (`neutral`). Front colours rarely have one; say so.
4. **Measure.** `measure.py runs` along a row of the diagram gives every
   door and window edge in pixels. Calibrate each axis separately: these
   drawings are often stretched (the 323's is 13% taller than it is long,
   the 800's 20%), so scale lengths to published car lengths and heights
   to published heights, and cross-check against a photo along one line
   (a 1D projective fit through door edges; proportions up one vertical).
   Where a photo and the diagram disagree, the photo wins; write down why.
   Never take heights between the skirt and the roof from a side drawing
   alone: many are stretched there (the 150's bodyside was drawn 20% too
   tall, the Electrostars' 17 cm too deep). Check the lower edge, the doors'
   feet and tops, the windows and the cantrail on a photograph with the
   rails in view, or on a side-on one against the scale along the car.
5. **Spec.** Put every number in `spec.json` `model`, its source in `trace`.
   Build the class and its livery from the spec (`classes/electric.ts`
   `electrostar377`, `hunslet323`; `hitachi.ts` `iet800`).
6. **Verify.** Render the `elevation` view and the `ref-…` views; run
   `elevation.py` (fails beyond tolerance) and `compare.py`; judge each
   pair on its own, have a second reader judge the front, livery and door
   pairs, fix, re-render, until they pass. Include a `corner-door` pair
   (the cab corner and first door, three-quarter): a door wrapped round
   the corner measures right from the side and only shows there. Update
   the checklist with what was compared.
7. **Camera match.** This poses one photo on points taken from our model, so
   it finds a camera to render from but can't show the model's shape is wrong
   (for that, "Measure from photos"). For two or three photos (the leading car, straight
   track), pick 8-12 well-spread points whose place on the model is exact
   (`landmarks.py` lists them: door corners, lamp centres, windscreen
   corners, gangway frame, axles; a match file can add spec points such as
   a livery corner). Place each with `pick.py`, one zoomed panel per point,
   and write them to `classes/<code>/match/<photo>.json` with two or three
   held out, the front's among them. The focal length is held to the photo's
   lens data (above): a solve left to find it can say `ok` with the front far
   out.
   Solve on fixed points that don't depend on the part in doubt (rails,
   buffers, screws, plate corners), along the whole side, some off its flat
   (axle boxes, bogie frames). With lens data `match.py` fits no
   lens distortion, so undistort a photo that bows. Then:

   ```sh
   python3 scripts/accuracy/match.py solve 323 p214 --train 323-LM     # camera, held-out error in cm
   python3 scripts/accuracy/match.py measure 323 p214 --train 323-LM   # where the photo puts each point
   bun scripts/render-all.ts --only 323-LM --views match-p214,match-p214-flat
   python3 scripts/accuracy/match.py overlay 323 p214 out/renders/323-LM out/match
   ```

   `solve` fails when a held-out point lands more than 6 cm off on the
   train. A point the solve can't fit, or `measure` puts somewhere else
   than the spec, is a wrong pick or a wrong model: zoom in again, and if
   the pick holds, the model moves (the 323's cab door and face heights
   were found this way). A solve from the bodyside points alone, then
   measuring the face's points with it, separates a face error from a
   side error. `test_match.py` checks the solver on a synthetic camera.

8. **Draw the lines.** Lay on the photo the lines the model has to match,
   then lay the same lines over the render. Do it for every shape and crease,
   above all where the photo has no clear edge for the score to compare: a
   crease in one colour of paint, a panel behind glass.

   - Cover outlines, creases, corners, panel gaps, and the tops and bottoms
     of letters. No outline is drawn by eye: sample dots densely along the
     real edge and split them with `pieces.py`. Find its corners first, however
     subtle: each run between two is straight or one curve, never the whole
     outline. For anything regular, such as
     the dots of a destination display, fit its grid to the photo and draw
     the grid's outline.
   - Use a sharp, well-lit photo with a solved camera. Zoom in (`pick.py`
     draws a pixel grid) and give points in the photo's own pixels at full
     size. A line is solid where the photo shows the edge and dashed where
     you infer it.
   - Something set back behind an opening, as a display behind glass, can be
     partly hidden by the surround. Where it disappears is the surround's edge:
     name it so, and don't measure from it. Take each edge only from photos
     that really show it, fit one shape to all the views together (photos from
     opposite sides usually show both ends), and read how deep it sits from how
     much is hidden.
   - Have someone else look at the lines on the photo before you build to
     them.
   - Lay them over the grey render from the same camera, then the painted
     one. Measure how far the model is from each line, fix the largest first,
     and repeat on a second photo, so the shape isn't fitted to one view.

   The lines go in `classes/<code>/lines/<photo>.json`, `<photo>` being the
   camera's name. `classes/CR4000/lines/front.json` is one:

   ```jsonc
   { "crop": [952, 748, 1050, 820],            // optional, in photo pixels
     "lines": [
       { "name": "lamp plate, outline",
         "points": [[965, 760], [991, 763]],   // in photo pixels, full size
         "inferred": true,                     // optional: dashed
         "x": 0.1,                             // optional: metres back from the nose tip
         "ours": [[800, 640], [826, 643]] }    // optional: the same edge on the render
     ] }
   ```

   ```sh
   python3 scripts/accuracy/lines.py CR4000 front      # the lines on the photo, to check them
   bun scripts/render-all.ts --only CR4000-TM --views match-front --grey
   python3 scripts/accuracy/lines.py CR4000 front new=out/grey/CR4000-TM-match-front.png
   ```

   The sheet goes to `out/lines/`: photo, each render with the lines, and the
   last render without. Add `old=<render>` for the model before your change.
   For distances in cm, trace the same edge on the last render as `ours`, in
   its pixels; they're listed largest first. `x` says how deep the line is
   (`y`, how far across, for a line on a side), which the scale depends on.

   ![A photo of a tram's nose with its creases traced in pink, the lines over grey renders of the old and new model, and the new model alone](docs/drawing-lines.jpg)

   This example's lines were laid by hand over square-on views, with no solved
   camera, and following them misled us about the lower panel's width. Solve
   the camera wherever you can; where you can't, use a sheet to see shapes,
   never to measure.

   `python3 scripts/accuracy/pieces.py dots.json --closed --noise 2.5` splits
   the dots into straight lines, arcs and single curves (`--svg` draws them).
   The train-model skill says how to fit one shape across photos, and what to
   do where the split looks wrong.

Geometry the pipeline checks for every class (`pipeline/bodyside.ts`):
every door (with a cab door's grab rails) and window must lie on the flat
of the bodyside, clear of the nose's corner and the car ends; the check
names the feature and how far it reaches. A long nose's own cab window,
which sits on the curve by design, is marked `glazingOnNose`.

## Shape, then paint

Get the shape right in plain grey, with no paint. Then paint, then score.
This section comes from three light-rail trains (VARIO, CR4000, B92).

- **Build it as it's built.** Before modelling a part, find out how the real
  one is made and fixed on, from sharp close-ups and any documents: which
  piece is in front, what overlaps what, what's flush and what's recessed.
  Then model those pieces. A windscreen pane, say, can be bigger than its
  opening, so that its dark border is behind the glass, not a frame on top.
  What you find goes in the class's own files.
- **Look at it grey.** `--grey` renders the model in one colour, with creases
  darkened, to `out/grey/`, from any view, a photo's camera included:

  ```sh
  bun scripts/render-all.ts --only CR4000-TM --views match-front,match-side --grey
  ```

- **Work in centimetres.** List how far each feature is from where the solved
  photos put it, and work down from the largest. Trust them over an overlay on
  an unsolved photo. A remark made by eye says what to measure, not what to
  change: enlarging the B92's glass on one, without its surround, covered the
  window frames.
- **Suspect the picking.** When one feature measures far out, check that each
  point is on the same edge in the photo and the model: glass measured against
  its surround showed 8 cm of error that wasn't there.
- **Move a part with what surrounds it.**

### Flat faces: `folds`, `facets` or `cuts`

A hard edge on a shell comes three ways:

- A car's `folds` keep sharp an edge the shell already has, along a height of
  its section or its centre line.
- A form's `facets` build a whole front out of flat faces and creases.
- A car's `cuts` slice a flat face off the finished shell, where neither can
  put an edge: a panel that runs on into a rounded front, or a roof that slopes
  down to it. Draw the section full (beyond the face you want), then cut it
  back. Each cut is three points on the face, [x from the car's front, y, z
  across]; `both` mirrors it. A cut that misses the body, or goes more than
  20 cm into it, fails the build. A rounded corner can't be followed by one
  flat face, so use a cut for each straight run of it.

A vent or other hollow in a side is a car's `pockets`: each an outline the side
sees, sunk and dark inside unless it has a `color`, its floor sloped by giving a depth at its foot and
its top. They're cut with the body's other openings.

A cab's own side window is a car's `cabWindows`, cut and glazed as the other
side windows are. `sides` puts it, or a pocket, on one side only: `near` is the
one the hero view sees, `far` the other. A cab window on one side only is
dark glass, as nothing opposite would show through it. `border` is glass
bonded onto the side: all but level with it, black that wide round the edge. A door's `paneBorder` does the same for its panes.

### Depth

Raised or sunk shows in two photos from opposite sides. In a hole, the wall
you see is on the far side from the camera; on something that sticks out, the
side you see is the near one. Either changes sides between the two photos. A
dark line or disc painted where depth belongs looks right from one angle only.

To measure how deep:

1. Take two photos of the same vehicle standing still, from places at least
   1/8 of the distance apart, ideally 1/4 (a metre or more at 4 to 8 m).
   10 cm apart at 8 m gave about 15 cm of error.
2. Solve both cameras ("Camera match").
3. In `classes/<code>/depth/<name>.json`, pick the same points in both: three
   or more on a flat reference beside the part, such as the number panel, and
   the ones to measure. If you know a true distance between two, give it as
   the scale.

   ```jsonc
   { "views": ["a", "b"],                          // the solved cameras
     "points": { "p1": [[812, 640], [1204, 655]] },  // a point in each photo
     "plane": ["p1", "p2", "p3"],
     "scale": [["p1", "p2"], 0.52] }               // optional, metres
   ```

4. `python3 scripts/accuracy/depth.py <code> <name>` lists how far each point
   stands out of the plane, and how far its two sight lines miss.
5. Repeat with other points, and write down a range.

A good set of photos gives about 1 to 1.5 cm. That figure comes from two cameras
refined together on many matched points. Two cameras solved separately can do
worse, so distrust a point whose sight lines miss by as much as its depth.

### Lost parts

Before each set of pictures, check that nothing has gone missing. A score can
improve when a part is lost: B92's pale window frames made few edges against
its hazy glass.

```sh
python scripts/lost-parts.py B92           # against where the branch left origin/main
python scripts/lost-parts.py B92 <commit>  # against an earlier state of your own
```

It needs the Python packages under "Set up" below. It lists what has gone or
shrunk on the front and among the cars' parts, deliberate changes too, so read
each line. It reads `spec.json` alone, not the code, and can't see a change of
colour.

### Nothing gets worse

Comparing each build with the one before lets small losses add up. Every round, list what changed since an older
version that stays put: the outlines kept in `classes/<code>/reference/<train>.json`, or, for a class that keeps
none, where the branch left `origin/main`.

```sh
bun scripts/drift.ts 800-GR                  # or --since <commit|worktree>
```

No render: it draws both versions' front, side paint and lettering flat, and writes a list and two pictures to
`out/drift/<train>/`. First come corners gone or added, straights that bow, borders no longer even, edges that turn
back on themselves, lettering across two paints and places repainted; then what merely moved; then faults both
versions share. It fails nothing.

The older version only says where to look. The verdict on each change comes from the photo, never from how we drew
it before:

- Read every line of the first part. Put each in your report with the photo that shows the change is right, or fix
  it to the photo.
- Look at what moved for things you didn't mean to touch.
- A fault in both versions is still a fault if the photos say so.

It doesn't see the body's shape in 3D, roof or underframe parts (`lost-parts.py` lists those that shrank), gloss,
or anything only Blender draws. A clean list is not a comparison: still look at the pictures.

A class may have no approved version: then the photo is the only standard. A reference's `note` says what it is:
approved, picked as the closest so far, or provisional. Only Archey's own word makes it either of the first two.
It holds the outlines themselves, not a commit, so squashing or deleting a branch doesn't lose it. To write one:

```sh
bun scripts/drift.ts <train> --keep "<what Archey said of it, and when>" --since <commit|worktree>   # without --since, this checkout
```

A class that keeps references for other trains but not this one says so and compares nothing.

### Comparison pictures

Put photo, old model and new side by side from the same camera, for at least
two photos, and add close-ups. Compare new with old as well as with the photo,
and list what got worse: VARIO's new nose hid half a lamp that the old one
showed whole. A picture you share carries each photo's author and licence, as
the score's `-comparison.png` (below) does.

### When it's done

- Every difference the photos can show (about 2 cm on a solved photo) is gone,
  or listed with why it stays.
- Nothing `lost-parts.py` or `drift.ts` reports is unexplained.
- Nothing looks worse than the old model in the comparison pictures.
- A photo kept out of all fitting and tracing (the score's `held`) agrees too.

### One part, start to finish

CR4000's headlight plate, rebuilt on the `train-cr4000` branch:

- **How it's built:** a raised plate on the white panel, a hole in it for each
  lamp, and each lens set back in its hole.
- **Lines:** the plate's outline and the three holes, traced on the front photo
  (`classes/CR4000/lines/front.json`).
- **Depth:** from the wall seen in two photos from opposite sides, each through
  its solved camera (visible width over the pixels one metre of depth moves):
  plate 15 to 30 mm proud, built at 20; lamps 20 to 45 mm behind its face,
  built at 30 to 45.
- **Grey:** the plate reads as a step all round and the lamps sit in holes.
- **Painted:** judged by eye against the photos, as the score can't tell a
  raised plate from a slot cut round it.

## Trying a change without a full build

```sh
bun scripts/render-all.ts --only VARIO-TfL --views match-w --quick
```

The first run builds the train and keeps its scene in `out/quick/scenes/`.
Run it again after a change and it draws only what changed into that scene,
and renders in about a minute. `--crop 0.3,0.5,0.6,0.9` renders just that part of
each view (left, top, right, bottom, as fractions of the frame), without the
soft shadow edge or lamp glow.

It redraws two things:

- what's in the cab (`face.cabin`, in the classes `classes/tube.ts` builds,
  VARIO and CR4000 among them);
- logos, wordmarks and numbers (`branding` and `numbers`).

It also follows a change to a view's camera. It refuses everything else: the
run stops, says what changed and draws nothing. That covers windows, doors,
the face's openings and lamps, paint, roof kit, outside `parts`, and the code
in `pipeline/blender/`. It also refuses a cab change where a thing that moved
or changed is against an outside part, as a build cuts that part round it.
`--force` builds and keeps the scene afresh.

Changing the body's shape needs a new build each time. `--without` leaves whole
parts off one, to get to the picture sooner:

```sh
bun scripts/render-all.ts --only 800-GR --views side --quick --force --without bellows,gear
```

`bellows` is what joins the cars, and `gear` the running gear, what's under the
floor and what's on the roof. The pictures, the log and the kept scene take names
that say so (`800-GR-without-bellows-gear-side.png`). Without its roof kit and
wheels a train may be framed a little differently in `hero` and `plate`; a
photo's `match-` view is not.

Quick pictures are only for trying things (24 samples, no supersampling, the
slow checks left out; `TRAIN_SAMPLES`, `TRAIN_SUPERSAMPLE` and `TRAIN_QUICK`
still apply). Finished pictures and scores come from a normal full build,
without `--quick`.

To try the body's shape, `--quick` won't do, as it needs a full build for that:

```sh
bun scripts/render-all.ts --only CR4000-TM --views match-front --grey --body
```

It builds the body alone, with its openings cut and nothing put on it (no
coupler, running gear, parts or logos) and draws it in grey in `out/body/`.
`--crop` works here too. Failed checks are listed but don't stop it.

A class can name groups of parts as components (`cab.components`, or a file of
`components.json` beside its spec, picked up where it exists). Each part is written
like any other, but is built after the fittings and never cut to fit them, so
a change to a component is drawn again alone by `--quick`. Lettering (`text`)
can't be a component, only one of the car's `parts`. The side paint is the
underframe's colour between two cars, so a `body`-coloured part run past a
car's end needs a livery shape painted under it there.

## Scoring against photographs

`scripts/score.py` renders a class in the cameras and light of a set of its
photographs, whole trains and close-ups, and scores each image against the
photo. `classes/CR4000/score/` is the worked example.

### Set up

It needs Python 3 with three packages, Bun and Blender (`BLENDER` is its
path). From the repository's root:

```sh
python3 -m venv ~/.venvs/score && . ~/.venvs/score/bin/activate
pip install numpy pillow opencv-python-headless
bun install
python scripts/score.py CR4000-TM --quick
```

### Add a photo scene

1. **Photo.** Save it in `classes/<code>/refs/` with its row in `SOURCES.md`
   (`fetch-ref.ts` does both), and give it an id in
   `classes/<code>/evidence.json`: `file`, `commons` (the source link),
   `author`, `licence` and `date`.
2. **Camera.** Pick points into `classes/<code>/match/<name>.json` and solve,
   as in "Camera match" above:

   ```sh
   python scripts/accuracy/match.py solve <code> <name> --train <code>-<operator>
   ```

   This writes the view `match-<name>` into `spec.json`.
3. **Light and surroundings.** Add to that view, by eye from the photo,
   whichever of these it needs (a new solve keeps them):

   | Key | What it sets |
   |-----|--------------|
   | `light` | `{"sky": "overcast" or "sun", "sunAt", "sunUp", "sun", "skyLight", "skyTurn", "exposure"}` |
   | `ground` | the floor's colour, also mirrored by glass and paint |
   | `surround`, `surroundUp` | the colour of buildings or trees about, up to that many degrees, only seen mirrored |
   | `blocks` | plain boxes, `[x0, x1, y0, y1, z0, z1, "#colour"]`: platforms, canopies, walls |

   A view can also use `around`, `sun` and `bank` (pipeline/blender/studio.py).
   `light` puts its own lamps and sky in place of the run's, so with it `sun`,
   `bank` and `around`'s `shaded` don't apply.

4. **Scene.** Write `classes/<code>/score/<name>.json`: the photo's id, the
   view, polygons round the train (`train`) and round what stands in front of
   it (`hidden`), in the photo's pixels, and a `backdrop`. The top of
   `scripts/score.py` says every field. Trace the outline closely: anything
   5 px out counts. `glass` (reflections) and `number` (the photo shows another
   unit) are left out of the edge and colour numbers. A close-up inherits its
   photo's polygons, `glass` and `number` too, unless it has its own. The script
   prints how much of each close-up is ignored and warns when that is over half,
   or few of the photo's edges are counted.
5. **Close-ups.** `{"of": "<name>", "crop": [x0, y0, x1, y1]}` in its own
   file. The script writes the close-up's view into `spec.json`; commit it.
   `"held": true` keeps an image out of the average, to check the model isn't
   being fitted to the set. Keep that photo out of measuring and tracing too,
   and check against it at the end.

   Where the full-size photo is sharper than the copy kept, give the close-up
   its own crop of it, which lamps and signs need:

   ```sh
   python scripts/score.py <train> --cut <close-up> <full-size photo>
   ```

### Run it

```sh
python scripts/score.py <train> --baseline   # the model as last merged from origin/main
python scripts/score.py <train>              # the model as it is now
```

`--quick` is faster and grainier, and its scores only compare with other quick
runs (pass it to both). `--held` adds the held-out images. `--renders <dir>`
scores renders already made. `--threads N` caps Blender's CPU threads.

### Read the result

Three numbers come out, lower is better in all:

| Number | Measured on | What it is |
|--------|-------------|------------|
| DETAIL | close-ups | the photo's edges (Canny) missing from the render, with the edges the photo lacks beside it |
| WHOLE | whole-train photos | pixel difference plus how far the outline is out |
| COLOUR | every image | colour difference of the flat paint |

Beside each is its nudge: how much it moves when the same render is shifted
3 cm. A change no bigger than that doesn't count, and less missing detail
isn't a gain if the extra edges rise by more than theirs.

Start with small close-up crops: faults barely show on a whole train.
For edges, prefer sharp photos in bright, even daylight, without deep shadows,
glare or blur, and check the photo's own edges by eye before relying on them.
If a photo changes, score the old and new model again on the new one.

`out/score/<train>/` (`quick/` under it with `--quick`) has, per image,
`-compare.png` (photo and render), `-heat.png` (where they differ),
`-comparison.png` (photo, old, new and heatmap; needs a baseline) and
`score.json`.

Changing a scene, its view, `train.py` or `studio.py` changes the scene's
version, so run `--baseline` again.

### What it can and can't see

Tried by taking CR4000 apart, and on no other train yet. For DETAIL, each
figure is how far the missing edges moved over the nudge: the median of nine
runs (nudges of 2, 3 and 4 cm, three edge thresholds) on full-size renders.
It depends on the size of the nudge, so one run's ratio can be far off it.

| Removed | Times the nudge |
|---------|-----------------|
| destination sign | 13.0 |
| cab door | 3.4 |
| head lamps | 2.3: caught, but not by much |
| head lamps, on the held-out photo | 1.2 (0.8 to 3.5): not reliably |

- A missing pantograph shows clearly in WHOLE on one full photo, weakly on
  the other.
- Black lines drawn where real gaps belong are not caught at all: check them
  as under "Depth" above.
- Nothing no photo shows.

Judge the rest by eye. A table in `classes/<code>/score/parts.md`, one row a
part (`| part | right, wrong, missing or black | photograph | what's wrong |`),
is counted into the comparison picture.

## Adding a livery

Liveries are per operator in `liveries/<ATOC code>.ts`: a `default`, and
entries by class number or family (`iet`, `sprinter`, ...) where the
operator paints a kind of train differently. Colours are hex; bands are
fractions of the bodyside height; shapes on the leading car are metres
from the nose tip. Add the operator to `liveries/index.ts` and its classes'
`operators` in `classes/fleet.ts`, and record the photos you worked from.

## America's trains

They're built as London's are: `tube` in `classes/tube.ts` makes one from the
`model` in its spec.json (a `TubeSpec`), and that file has its `livery` too
(`worn` in `liveries/america.ts`). Copy from `R160` (a subway car), `LRV4` (a
tram), `M7` (a commuter train) or `CALIFORNIA` (a cable car).

- An operator's code is longer than two letters, because Britain's have two:
  `NYCT`, `MBTA`, `MUNI`.
- No train carries its agency's logo, or its line's symbol: leave those places
  plain. Street names and destinations are fine.

These came with them, and any class can use them (`model/types.ts` has each):

- `cab.cutaways`: what's cut out of a car right across it, as round a tram's
  bogies or all of a cable car's open ends; `floor`: how high the floor is over
  the bogies then;
- `cab.cabAt`: another cab like the first, at a car's rear or on the tram
  coupled behind;
- `flutes`: sides or a roof of steel pressed into ribs; `steel` in a livery:
  the colours that are bare stainless steel, not paint;
- `form.plans`: the front's plan where it isn't the same at every height;
- a part that's a `hull` is the solid stretched round some points. A part's
  colour can be `matte:` and a hex, for a roof that doesn't shine, `satin:` and a hex, for
  rubber with a soft shine, or `clear`,
  for glass one sees through;
- `sign` in a piece of branding: it's on a sign that stands off the side;
- `gauge` in a bogie's file: rails that aren't 1.435 m apart.

## Bogies and couplers

`model/gear.ts` holds the types that look different from a platform
(bogies: `generic`, on outside frames, and `inside-frame`; couplers:
`generic`, `dellner`, `scharfenberg`, `bsi`, `tightlock`, `gf`; what hangs under
the floor, third-rail shoes, skirts) and one table, `GEAR`, of which class
runs on which:

```ts
// model/gear.ts
export const GEAR = {
  '345': { bogie: 'inside-frame', coupler: 'dellner' },
};
```

Add your classes when you have photos of their gear (cite them in the
spec.json `trace`); a class not in the table gets the generic ones. A type's
numbers are nominal: if your drawings disagree, refine the type (it is
shared) or add one. A part many trains share, as a coupler is, is fixed once
here, from photos of each make, not in each class. Put the Blender builder
beside the others (`BOGIES` in `pipeline/blender/gear.py`, `typed_coupler`
in `pipeline/blender/body.py`). `landmarks.py` reads the axle-end covers'
offset from the type, so camera matches stay right.

`dellner`, `scharfenberg` and `light-rail` are one cone-and-cup head
(`pipeline/blender/couplerhead.py`) at the sizes in `model/couplers.ts`,
sized by contour. A class that has measured its own says so in
`model.gear.head`: any of the plate, cone, cup and spacing sizes, and the
electrical `box` if it carries one on top. A spec that sets `gear.head` must
also set `gear.coupler` to one of those three. The side `fitting`, the lower
`tab`, the arm's `lever: 'bare'` end and the `plate` grey are a class's to
ask for, where its own photograph shows them.

To do: check connectors against each class's own photographs.

- Shared head (fittings, tab, plate tone, box): 171 185 195 196 197 220 221
  222 231 331 333 334 345 350 360 375 376 377 378 379 380 385 387 444 450
  458 700 701 707 710 717 720 730 745 755 756 777 KISS LINT41 MQ B07; 175,
  180 and 397 are typed for it but draw none yet.
- B07's plate grey, the rust at its edges and its air port's brass.
- 717's plate is brown where its photograph's is grey with rust.
- 195: the box belongs on top, as photographed, but the nose's lower edge is
  in its way.
- 331: the box belongs on top, as photographed, but the nose's lower edge is
  in its way.
- 385: the box with the warning signs is above the coupler in the photograph
  and ours is below; on top, the nose's lower edge is in its way.
- 220, 221, 222: the box belongs on top, as photographed; not yet checked
  against the nose.
- 376, 385, 710, 720: in the photographs the coupler sits in an open recess in
  the front, dark all round it. Ours comes straight out of closed bodywork,
  which is why the nose reaches into the cup (1.5 to 8 cm behind the face).
  The dark floor in the cup only covers for that; the real fix is the opening.
- 360: the nose cuts away the upper part of the head, as it did before the
  shared head; in the photographs it stands whole, clear below the front.
- Then the plain block: 139 230 398 399 484 `generic`.

A bogie whose side has been measured is a file of its own,
`model/bogies/<name>.json`: the outline of its frame, its axleboxes,
springs, dampers and whatever else shows, in metres from its middle
(`BogieShape` in `model/bogies.ts`, which also says which classes run on
which). A square-on photograph of a standing train is enough for one. The
builder (`measured` in `pipeline/blender/gear.py`) draws it out to each
class's wheelbase and wheels, and turns it round for a car's second bogie.
The generic ones are for the classes that have none.

## The small things on the sides

Where the saloon shows, `"clearSaloon": true` in `form` makes the side windows real tinted glass with a simple inside
behind them, placed by the class's doors and windows, instead of the picture painted on the glass. It's off unless a
class asks for it.

Only what a photograph shows, where it shows it: somebody who rides the
train would see a guess.

- `cab.fittings` and `next.fittings`: the amber lamps that light while a
  door is open (`lamp`), and plates and marks bright enough to see
  (`label`), each with its centre and size;
- `cab.buttons` and `next.buttons`: the passenger doors' buttons, so far
  from each door's centre, on the leaves or on the side by them;
- `numbers` in a livery: the unit's number and other lettering, set in a
  typeface rather than drawn;
- `cab.handrails` and `next.handrails`: upright rails that stand off the
  side, as an intercity unit's have either side of the cab door;
- `cab.skirt` and `next.skirt`: on a class with panels between its bogies,
  where their joints and their grilles are;
- `joints` and `ribs`: creases along the bodyside and ribs along the roof,
  by their heights; `doorSeal`: black rubber round the doors, where it's
  wide enough to see;
- `cab.hung` and `next.hung`: what hangs under the floor, as measured: each
  thing's place and size, how far in its face stands, and what it shows
  (lids, louvres, fins, a mesh, a tank, an engine, a skirt and its joints).
  Without it there's a generic row of cases;
- `cab.cases` and `next.cases`: cases under the floor that stand out by
  their colour or size, on a class whose kit isn't measured;
- roof items of kind `plate` (a lid, a slot or a grille that follows the
  roof's curve, between two heights `y` or two places across it `z`),
  `block` (a box standing on it) and `drum` (a round one);
- `cab.crown`: the roof's own line along the car, where a nose's hump or a
  casing is one skin with it;
- `model/saloon.ts`: the classes whose seats stand along the sides, so that
  none show over the windows' sills;
- a roof item of kind `cover`: a casing along the roof with slots low on
  its sides; a unit less than 8 cm high (`pod` with a small `h`) lies on the
  roof's curve in `roofKit`'s colour, with slots on its shoulders;
- `closure`: what closes the gap between the cars: a panel, a moulding in
  the car's own paint, or bellows of their own colour and size;
- `ends`: how the car ends' sides lean in towards the joint;
- `cab.seal`: the black rubber joint some have down the side by the cab door;
- `next.running`: the wheels of a coach behind a locomotive;
- `model/doors.ts`: how far in from the side the leaves of plug doors and
  pocket doors stand.

### Warning stickers and signs

Model each from photos: its place, size, tilt and shape, and its symbol as
straight and centred as on the real one. On signs and labels (door notices,
numbers and so on) use the real wording; never make up real-looking wording,
and if no photo can be read, say so.

The yellow overhead line warning stickers carry no real wording: the symbol,
then "Danger" as a larger title, then an easter egg as the only other text, at
the size of the real main text, picked at random for each sticker: "Do not
lick the train", "May contain a train", "Not to be used as a boat", "Training
in progress", "This sign is not in use", "Wheels are round", "You have zoomed
in too far", "Nothing to see here", "Train will become sad if not patted",
"Do not shout. Train startles easily", "Train is bigger on the outside",
"Train may toot if tickled on this side", "Do not feed the train", "No
unauthorised trains beyond this point" or "Contents may be asleep". Each text
has to work under "Danger". None is reserved for a particular train, and none
should appear twice on one train (all its cars, both sides), though repeats
are fine where avoiding them means extra work, as on a second cab car.
Stickers left over once the texts run out get the symbol and "Danger". The
text needn't be readable in our renders but must be in the model up close, for
people who use the models elsewhere. Write the pick into the class's data, so
it's the same in every build.

## Snowploughs

A class whose units carry a plough under the cab end sets `plough` on its
ClassArt (model/types.ts `Plough`), measured from a head-on or three-quarter
photo: `top` and `bottom` heights above the rail, `halfWidth` seen head-on,
`ahead` (how far the V's point leads the face) and `sides` (how far its outer
ends do), optional `rake` (foot ahead of top, default 0.08) and `color` (a
livery field such as `panel` or `under`, or a hex; default `panel`). Off
unless given. pipeline/blender/body.py `plough()` builds it.

## Logos and wordmarks

Every train carries its operator's branding where the real one does (decided
2026-10-05: every class x livery), measured like any other
feature. The artwork is vector, one SVG per piece in `logos/` (`GW.svg`;
add a wordmark or emblem as `GW-wordmark.svg`), with its source and licence,
or how it was drawn, in `logos/SOURCES.md`. A livery lists what it carries in `branding`; the
numbers come from the class's spec.json like everything else, with their
source in `trace` (the 800 is the worked example: `classes/800/spec.json`
`model.livery.branding` and `trace["livery.branding"]`):

```jsonc
// a class spec.json, model.livery
"branding": [
  // the GWR logo between the cab door and door 1, level, on both sides
  { "logo": "GW", "at": [6.43, 2.12], "height": 0.62, "color": "#AEB4B4" },
  // the logo on the yellow: at is [u across, y up], height on the surface
  { "logo": "GW", "on": "front", "at": [0.5, 2.24], "height": 0.31, "color": "#3A3D3B" }
]
```

```ts
// liveries/GW.ts
'800': { ..., branding: spec800.model.livery.branding as unknown as Livery['branding'] },
```

- Blender fills an outline even-odd, whatever the SVG says: one that crosses
  itself, as the letters of a variable typeface do, comes out with parts
  missing. Draw it clean first.
- `at` is the artwork's centre: on a side, [x back from that car's front,
  y up]; on the front, [u across 0..1, y up]. `car: 'next'` puts it on the
  second car. `height` is the artwork's own height before `rotate`
  (degrees anticlockwise as seen; 90 for lettering reading upwards).
- On the front, the artwork lies in the face's tangent plane where its
  centre lands and is dropped onto the surface along that normal, so
  `height` is measured on the surface: on a raked nose the lettering keeps
  its proportions. Measure its width against something across the face
  (the lamps' spacing on a head-on photo) and divide by the artwork's
  aspect.
- `color` paints every shape one colour (most files in `logos/` are white,
  fitted for the app's badges); leave it out to keep the artwork's colours.
- Both sides by default (`sides: 'near' | 'far'` for one). On the far side
  the artwork is turned round so it reads (and its rotation with it);
  `far: 'mirrored'` where the real train carries a mirror image there.
- Measuring: pick the logo's extremes and the doors beside it on two
  photos; read them on the bodyside plane through a solved match camera,
  or, where the camera was solved far from the cab, as proportions between
  door edges whose model positions are known. Go by its width: no train's
  logo is stretched, so `height` is that over the artwork's proportions. A
  height read off a photo misses a letter's thin tips.
- A mark made of an operator's own file (its shapes in the colours a train
  wears, some of them alone, or set on one line) goes into
  `liveries/marks.ts`, which makes it as a train is built: no copy of it in
  `logos/`.
- No published artwork (a class's own lettering, "First class", an old
  wordmark)? Draw it: shapes of your own with the photograph beside you, and
  letters as outlines of a typeface under the SIL Open Font License (Inter,
  as Blender ships it, STIX Two, or Cinzel). Nothing is traced off a photograph's
  pixels. Say in `logos/SOURCES.md` how it was made.
- The check (`pipeline/branding.ts`) fails a missing file, and a side logo
  that reaches onto the nose's corner or a car end, off the bodyside, or
  over a door or window. Blender reports each piece it lays on, and a
  front logo any of whose points found no surface.

## Pull requests

- [ ] `bun run validate` passes for every class
- [ ] `bun run typecheck` passes
- [ ] reference photos fetched, SOURCES.md complete
- [ ] `bun scripts/drift.ts <train>` read, each change to a line shown by a photo
- [ ] checklist written, items marked honestly
- [ ] renders of the cab end (`close`) and `hero` attached to the PR, beside a photo
- [ ] each photo view in `spec.json` checked for test lights or scene changes
      left in (they once reached main)
- [ ] shared code changed: two or three other classes that use it rendered,
      before and after
