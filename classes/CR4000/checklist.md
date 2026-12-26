# CR4000: checklist

Compared by eye with the photographs.

Status: `todo`, `partial`, `done`.

| # | Detail | Where and what | Status |
|---|--------|----------------|--------|
| 1 | Cab | A flat face leaning back over the screen, sides slanting in, a facet to the roof | done |
| 2 | Face | Screen, lamp panels, ribbed bumper with its sloping top, tail lamps | done (edges within 2 cm) |
| 3 | Cab side | Windows, door seams, louvre, mirrors, side lamps | done |
| 4 | Doors | Black, glass to the foot, tape, steps | done |
| 5 | Windows | Dark band, hoppers | done |
| 6 | Middle section | Between two bellows, over its bogie's skirt | done |
| 7 | Roof | Slopes, boxes, the headlamp over the cab, pantograph | done (boxes by outline, pantograph nominal) |
| 8 | Livery | Lime green, grey, dark band, green line, blue foot | done |
| 9 | Marks | Roundel, numbers, destinations | done (drawn here) |

## Glazing

All glass is bonded flush (`glazing: bonded`, the pipeline's default), with no rubber and nothing standing out: on 2540, 2541
and 2545 glass and black band read as one surface. The windows that open have a slim flat frame a few millimetres proud,
made here as parts. The saloon's glass is clear with a simple inside behind it (`form.clearSaloon`), compared with
the painted picture on 2026-12-26 and chosen as closer to the photographs.

## Known differences: the headlight clusters

Left as they are (2026-12-25), for if they're wanted later. Against `refs/close/lamps.jpg`:

- The panel's outer edge has no dark gap; the photo has a sharp dark line down it.
- The screw holes' walls show grey where the photo's holes are nearly black.
- The indicator's middle is flat dark orange where the photo's is a lighter, rough red-brown, and its LEDs are pale where the photo's are yellow-white at the core.
- The middle lamp is dark with a black pupil where the photo's is bright chrome.
- The head lamp glows flat white with no reflector shape showing.

## Cameras re-solved

The `match` cameras had been solved with the windscreen's corners on the old, leaning-back
surface, so they had bent to it. They are now solved from lamps, doors and other points the
nose correction didn't move. Scores from before and after aren't comparable.

- `side`: lens centre was 430 px off centre and k1 0.082, both fitted to the screen corners.
  Focal length now from the original's EXIF, centre central.
- `front`: lens centre was 350 px off. EXIF's 24 mm (1280 px) fits at 4.3 px, so the focal
  length is searched instead (1144 px, 1.6 px; the camera corrects its own distortion).
  Low confidence: ten fixed points, and the face's depth is uncertain to 6 cm.
- `held`: focal length was 4673 px; EXIF's 147 mm makes it 15876. Bumper screws added.
- `trees`: its lens was right; only the screen corners are dropped.

## Left to do

- The paint's shine coat was tested off (2026-12-26): it doesn't show in the app's views, so it's left as it is.
- The headlamps are accepted as they are (2026-12-26).
- Interiors (the dashboard's shape and slope, the seats, the cab) are parked (2026-12-26).
- The cab side window's front edge is left where it is: the `front` (2540) and `day` (2547)
  cameras put it about 15 cm apart, which is more likely the camera match than the trams.
- Unsure: which side the rear cab's roof vent is on. It's taken to be the same cab as the front
  turned round (vent on the driver's right); no photo tells the two ends apart. 2548 shows one
  cab with none on its driver's left.
- The rear end's face is blank (no windscreen, sign, number, lamp panels, seams or cab inside):
  the pipeline repeats the front's face only on a later cab facing the same way. Neither of the
  app's views shows it, so it's left.
- The rear cab's side lamps and door rails differ from the front's: out of the app's views too.
  bends at the joint.
- Door decals follow 2545 (2026-12-26). The yellow zigzag strips and red sticker are gone: 2545, 2540 and 2541 don't show them, though 2552 does. The pale plate by the meeting edge is seen on 2545 only.
