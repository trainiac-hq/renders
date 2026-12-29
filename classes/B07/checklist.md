# B07: checklist

Compared by eye with the photographs.

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Nose | Red pillars round a black face set back between them, the cap over it | partial (head on, the red is about 3.5 cm a side broader than unit 123's; see the gap under "Look at later") |
| 2 | Face | Exposed panes (the screens and the end door's window), black on their inside, one gap round the black face at the foot of the red pillar's inner wall, narrow flat black gaps between the panels; end door, rails, lever, wipers, lamps in their panels | done (pane widths from unit 123 head on, about 1 cm) |
| 3 | Bumper and coupler | The stepped beam, the coupler's cone and hole, its box and marks | partial (the step's reach judged from one photo) |
| 4 | Body section | 2.53 m over the sides, the cove over them | done |
| 5 | Doors | Hung outside on rails, grey frames, glass to the foot, tape, buttons | done |
| 6 | Windows | Dark frames level with the skin, the hopper's bar | done |
| 7 | Articulation | A narrow black gap, the sides and roof running on to it | done |
| 8 | Livery | The waves, as the drawing has their lines | done |
| 9 | Marks | Roundels, number, web address | done (drawn here) |
| 10 | Bogies and cases | Inside frames, one boxed row of cases | partial (nominal shapes) |
| 11 | Roof edge | The cab's first cover and each pillar are one body surface with flat cut joints (`form.joints`), then four plain covers to a half; over the cab's windows a sunk panel, see below | done (its lean judged by eye) |
| 12 | Skirt | Separate panels standing proud, a red ledge with end caps under each doorway | done (fixing dots not drawn) |
| 13 | Cab side | The first window's frame, the flap under it, the number by the joint | done |

The hard line along the roof covers is the studio reflected in the paint, not the shape, and `livery.coat` wouldn't reach the render
anyway: `liveries/drawn.ts` drops it.

## Cab-end joints

Measured by casting points picked in the photos of units 139 and 148 from their solved cameras back onto the
body (x back from the tip, height above rail). All are real, cut flat through the skin (`form.joints`); don't bend a line to hide a wave in the surface.

- Behind the front: x 0.83 to 0.90 above 3.2 m, coming forward to about 0.70 at the cab window's top corner.
  Both photos agree; don't remove it. Cut as one straight line, (0.70, 3.00) to (0.90, 3.45).
- Across each pillar: one curve from (0.30, 3.105) to (0.70, 3.00), already sloping at the front, cast from 148 and 139
  (148 sits 2.5 cm higher). A plain slot like the others: units 123 and 148 show no overlap. It runs straight into
  the black.
- Behind the cab's cover: x 2.70 to 2.78 from 148, about 3.0 from 139; cut at 2.75, the sunk panel's slant coming out to it from 2.53.

## Look at later

- A saw-toothed diagonal line near the top of each pillar, on the round face 3 to 6 cm out from the black, about 2.9 to
  3.35 m up. At shipping size (hero and plate) it can't be seen on the near pillar; the far pillar has a nick of a pixel
  or two below the joint. Mesh guess, unconfirmed: the mesh lines cut along the plan's bends cross the front's rings at
  a slant there. Cutting the recess instead (`hollow.cut`) buries the flush panes; finer rings (`hollow.fine`) fail
  validation beside a pane.
- A small bite, about 3 cm tall and 5 mm deep, out of the red's inner edge at 2.90 to 2.93 m, in close-ups. Not the
  black paint: the surface itself drops into the recess there. Guess, unconfirmed: long thin triangles cross the recess
  wall at that height and cut its curve short.
- The gap line below 2 m runs 1.95 cm inside the red; one photo reads 2.5 to 3.
- The flank behind the pillar widens to 2.53 m by 0.92 m back, so an exact head-on drawing shows the red 13 to 15 cm
  wide; through unit 123's solved camera the outline is within 2 cm.
- The top joint is 3 to 6 cm under the eight solved traces, but the door and pane tops are 7 cm under the same
  cameras, so it was left.
- Front: dark greys where the one black `#17181A` should be: bumper (`#26282B`, `#2E3033`), corner blocks (`#1F2022`, `#27282A`), the wipers' and handles' feet (`#2E3033`), lamp housing backs (`#2A2B2C`).
- Head lamps: cooler and darker than unit 148's; size not re-measured.
- Black face: about 4 cm a side narrow at bumper height against unit 123 head on, though unit 120 disagrees.
- Joins: not all placed round the cab window and on unit 123's cab side.
- Cab window: a stray sliver by its top corner.
- Red outline: checked against one angled photo only.
- Bumper: the step's depth is judged from one photo.
- Cab glass: flatter and blacker than in the earlier render.
- The panel behind the destination display looks to be a pane of its own too (it mirrors in unit 120); still paint.
- The gaps' top line stands at 3.018, a little above unit 120's, so the door and side panes are level.
- Step's depth and the handles' 7 cm stand-off are estimates.
- Cab side windows: a small notch in the frames at the 2.75 m joint. Their black is the front's `#17181A`, and still reads
  grey from unit 139's camera: flat frames catch the sky there.
- The second car's far end has no joints: the scene marks no cab nose there.
- Sunk panel: the round bend ahead of the front joint barely shows; a shorter ramp there dented the skin.
- Unit 148's roof edge stands about 2.7 cm above ours; units 139 and 125 agree with ours.
- The covers behind the cab's barely stand out past the pillar, where unit 123 shows a flange.

## Roof edge

A red rail about 15 cm wide stands about 7 cm above the grey roof on each side (unit 125 from above): straight
side turning in as one long curve into an 11 cm round over the top, down to the roof at
3.38 m (`form.roofWell`). The black face runs up to that level; no red crosses the front.

## The sunk panel over the cab's windows

Traced on units 139 and 148 from their solved cameras (the ragged skyline on them is a reflection): level at 3.22 m
from the 2.75 m joint, then one round bend of 15.5 cm from 0.79 m back down to the window top at 0.63 m. The panel
under it leans in (`cab.corners`, `sunk`) and comes out again on a slant, from 2.53 m at its foot to the joint at its
top (0.26 m forward on 139, 0.18 m on 148). The panel behind the joint is plain.

The panel leans in 0.5 cm all the way along. Seen from unit 139's camera the lower side still reads as a darker band
under a hard level line: it is what that face reflects, and from 0.7 cm up it goes darker all at once.

## The roof

Only what the hero and plate views show is built: the grey lip across the front and, behind it, a low box (x 0.73 to
1.10, 1.10 m wide, top 3.48). The red rails stand up to 3.45 and hide the rest from those views.

Seen only from above (`uploads/b07-above`, credits in its INDEX.md) and not built. Places are cast through a camera
fitted to photo 01 (car 125), good to about 10 cm near the front and worse further back:

- Ribbed grey roof: a flat strip 0.4 m wide down the middle and four ribs either side, 0.15 m apart, out to 0.80.
- A mesh grille either side of the front box.
- Small domed covers 0.26 m square down the middle at x 2.0, 4.1, 6.2, 8.4, 10.7 and 12.6.
- Cable gear either side from x 11.7 to the car's end, 0.3 to 0.72 from the middle.
