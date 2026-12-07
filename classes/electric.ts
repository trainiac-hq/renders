import type { Car, ClassArt, Face, Form, Hung, Pt } from '../model/types';
import { box, panes, peanut, rrect } from '../model/shapes';
import { besides, carOf, faceU, mirror, type CarSpec } from '../model/spec';
import spec323 from './323/spec.json';

// Electric multiple units and the electric locomotive.

// --- The 323 ---------------------------------------------------------------

/**
 * The 323 as measured (classes/323/spec.json): an all-yellow face with
 * one black band round both screens, split by a yellow divider, a wiper
 * bar across it and a strip of lower glass; a yellow box each side with
 * the headlamp outboard of the tail, the same size; a dark valance.
 */
function hunslet323(): ClassArt {
  const m = spec323.model;
  const f = m.face;
  const u = faceU(f.halfWidth);
  const both = (pts: Pt[]) => [u(pts), u(mirror(pts))];
  const s = f.surround;
  const g = f.glass;
  const lg = f.lowerGlass;
  const lb = f.lampBox;
  const { head, tail } = f.lamps;
  // Each lamp in its own black ring, the two rings just touching.
  const lamp = peanut([tail.m, tail.y, tail.r + 0.02], [head.m, head.y, head.r + 0.02], 0.06);
  const outline = (pts: Pt[]) => [...pts, pts[0]];
  const h = f.hatch;
  const w = f.wiper;
  const face: Face = {
    depth: 1.7,
    // Yellow up to the orange line; the dome over it is the roof's grey.
    panel: box(0, f.valanceTop, 1, f.yellowTop),
    dark: both(rrect(s.inner, s.lo, s.outer, s.hi, [0.02, 0.02, s.rOuterTop, s.rOuterBottom])),
    screens: [
      ...both(rrect(g.inner, g.lo, g.outer, g.hi, [0.02, 0.02, g.rOuterTop, 0.03])),
      ...both(rrect(lg.inner, lg.lo, lg.outer, lg.hi, [0.02, 0.02, 0.02, 0.1])),
    ],
    lights: both(lamp),
    lines: [...both(outline(rrect(lb.inner, lb.lo, lb.outer, lb.hi, [0.04, 0.04, 0.04, 0.04]))), ...both(outline(rrect(h.inner, h.lo, h.outer, h.hi, [0.02, 0.02, 0.02, 0.02])))],
    shapes: [
      { pts: u(rrect(-1.5, 0.2, 1.5, f.valanceTop, [0, 0, 0, 0])), color: spec323.model.livery.valance, wraps: true },
      { pts: u(rrect(-1.5, f.yellowTop - 0.03, 1.5, f.yellowTop, [0, 0, 0, 0])), color: spec323.model.livery.orange },
    ],
    wipers: [
      { pivot: u([[w.pivot[0], w.pivot[1]]])[0] as [number, number], tip: u([[w.tip[0], w.tip[1]]])[0] as [number, number] },
      { pivot: u([[-w.pivot[0], w.pivot[1]]])[0] as [number, number], tip: u([[-w.tip[0], w.tip[1]]])[0] as [number, number] },
    ],
    number: { text: f.number.text, at: u([[f.number.m, f.number.y]])[0] as [number, number], height: f.number.height, color: '#1A1A1A' },
    lampRim: 'black',
  };
  return {
    family: 'other',
    nose: { profile: m.nose.profile as unknown as Pt[], face },
    form: m.form as unknown as Form,
    heights: { ...m.heights, window: m.heights.window as [number, number] },
    wheel: m.wheel,
    wheelbase: m.wheelbase,
    ...besides(m),
    cab: { ...carOf(m.cab as unknown as CarSpec), under: [[5.4, 17.4]], hoppers: m.cab.hoppers as unknown as Car['hoppers'] },
    next: { ...carOf(m.next as unknown as CarSpec), roof: [{ kind: 'pantograph', x: m.next.pantograph }], under: [[5.4, 17.4]], hoppers: m.next.hoppers as unknown as Car['hoppers'] },
  };
}

export const class323: ClassArt = hunslet323();

// The measured families live in files of their own.
export { class357, class375, class376, class377, class378, class379, class387 } from './electrostar';
export { class350, class360, class380, class444, class450, class700, class707, class717 } from './desiro';
export { class345, class701, class710, class720, class730 } from './aventra';
export { class331, class397 } from './civity';

// --- Stadler KISS (Caltrain) -------------------------------------------------

// Measured off a line-scan photo of set 321-322 (classes/KISS/SOURCES.md),
// a true side elevation: the Caltrain logo's circle comes out round, so its
// two axes share one scale, set by the 157.1 m length of a six-car set.
// Heights are from the rail; the front is read from private photos.

const kissHigh = (x: number, lo: number) => ({ x, w: 1.64, span: [lo, 3.65] as const, window: [2.28, 3.09] as const, panes: [-0.47, 0.47] as const, paneRadius: 0.1 });
const kissLow = (x: number) => ({ x, w: 1.62, leaves: 2 as const, span: [0.79, 2.91] as const, window: [1.4, 2.62] as const, panes: [0.205, 0.615] as const, paneRadius: 0.07 });
/** The upper deck's panes, each set in the black band the livery paints round them. */
const upper = (...spans: (readonly [number, number])[]) => spans.map(([a, b]) => [a, b, 1, [3.64, 4.37]] as const);
const white = '#E3E5E7';
/** Small marks off the line scan: red exit stickers, a grille and a plate by each door, the two buttons on a low door's rear leaf. */
const kissMark = (x: number, y: number, w: number, h: number, color: string) => ({ kind: 'label' as const, x, y, w, h, color });
const kissButtons = (x: number) => [2.55, 2.36].map((y) => kissMark(x + 0.09, y, 0.07, 0.07, '#1C1F22'));
const kissSticker = (x: number, orange = false) => (orange ? [kissMark(x, 1.2, 0.38, 0.12, '#C8501E')] : [kissMark(x, 1.21, 0.33, 0.07, '#C8302A'), kissMark(x, 1.13, 0.33, 0.07, '#E4E6E6')]);
const kissExit = (x: number, y: number) => kissMark(x, y, 0.33, 0.08, '#C8302A');
const kissGrille = (x: number) => kissMark(x, 1.83, 0.4, 0.4, '#CFD5D8');
/** The drop centre's side below the paint, in its dust, and the low doors' feet coming down through it. */
const kissSills = (from: number, to: number, doors: readonly [number, number]) => {
  const [a, b] = doors;
  const dark = (x0: number, x1: number) => ({ from: x0, to: x1, foot: 0.55, color: '#62605B' });
  const door = (x: number) => ({ from: x - 0.81, to: x + 0.81, foot: 0.55, color: white });
  return [dark(from, a - 0.81), door(a), dark(a + 0.81, b - 0.81), door(b), dark(b + 0.81, to)];
};
/** Below that it turns in under the car, a black step under each low door. */
const kissHung = (from: number, to: number, doors: readonly number[]): Hung[] => [
  { kind: 'skirt', x: from, w: to - from, foot: 0.26, in: 0.05, lean: 0.2, color: '#62605B', joints: [to - 0.4] },
  ...doors.map((x): Hung => ({ kind: 'panel', x: x - 0.825, w: 1.65, foot: 0.5, top: 0.55, in: -0.01, color: '#1E2124' })),
];
/** The lamp housings: black wedges whose tops follow the white's V (324 at Palo Alto, its camera solved). */
const kissLamps: Pt[][] = [
  [[0.1762, 1.515, 1], [0.1493, 1.56, 1], [0.1478, 1.878, 1], [0.351, 1.715, 1], [0.3783, 1.45, 1]],
  [[0.6217, 1.45, 1], [0.649, 1.715, 1], [0.8522, 1.878, 1], [0.8507, 1.56, 1], [0.8238, 1.515, 1]],
];

/**
 * Caltrain's double-deck EMU: a raked FLIRT-like cab over a high-floor end,
 * the double deck slung between the bogies. Inactive high-level doors (for
 * future high platforms) stand at each end, the low doors open onto the
 * lower deck.
 */
export const kiss: ClassArt = {
  family: 'kiss',
  nose: {
    // Traced row by row off the line scan of 321 (454 px/m), smoothed by a quartic:
    // upright to the lamps, then one curve whose slope only grows, over into the roof.
    profile: [[0.48, 0.53, 1], [0.2, 0.58], [0.04, 0.75], [0.0, 1.0], [0.0, 1.35], [0.0, 1.6], [0.01, 1.75], [0.07, 2.0], [0.17, 2.25], [0.28, 2.5], [0.42, 2.75], [0.58, 3.0], [0.76, 3.25], [0.96, 3.5], [1.2, 3.75], [1.47, 4.0], [1.73, 4.2], [2.03, 4.4], [2.28, 4.55], [2.49, 4.66], [2.7, 4.74], [2.95, 4.8, 1]],
    // The cab side window and the droplight behind it, in one black band.
    glazingOnNose: true,
    glazing: [[[1.02, 2.4, 1], [1.6, 3.26, 1], [2.36, 3.26, 1], [2.36, 2.4, 1]], [[2.5, 2.4, 1], [2.5, 3.26, 1], [3.52, 3.26, 1], [3.52, 2.4, 1]]],
    // The automatic coupler out ahead of the skirt, between the anticlimbers.
    coupler: { x: 0.0, y: 0.88 },
  },
  // Bottom at the paint's edge over the bogies; the drop centre below it is dark (`under`).
  // The roof drops into a well over each high-floor end (the line scan: 4.52 m), the pods down in it.
  heights: { bottom: 0.75, cantrail: 4.45, roof: 4.8, well: 4.52, window: [1.42, 2.2] },
  wheel: 0.92,
  wheelbase: 2.8,
  cab: {
    length: 27.7,
    doors: [kissHigh(6.305, 1.33), kissLow(9.68), kissLow(20.555), kissHigh(23.925, 1.45)],
    windows: [...panes([10.99, 12.32], [12.75, 14.03], [14.46, 15.77], [16.22, 17.5], [17.93, 19.25]), ...upper([9.29, 10.07], [10.99, 12.32], [12.75, 14.03], [14.46, 15.77], [16.22, 17.5], [17.93, 19.22], [20.17, 20.96])],
    bogies: [5.26, 24.53],
    roof: [{ kind: 'pod', x: 5.4, w: 1.4 }, { kind: 'pod', x: 23.7, w: 0.8 }, { kind: 'pod', x: 25.0, w: 1.5 }],
    // The scan's ramp starts at 3.4 m; here at 3.6, once the nose has reached the crown across its width.
    wells: [[4.1, 6.3], [23.9, 27.7]],
    sills: kissSills(7.4, 22.3, [9.68, 20.555]),
    hung: kissHung(7.25, 22.35, [9.68, 20.555]),
    fittings: [
      ...kissButtons(9.68), ...kissButtons(20.555),
      kissExit(6.3, 2.165), kissExit(23.92, 2.165), kissExit(13.38, 3.47), kissExit(18.59, 3.47),
      ...kissSticker(10.87), ...kissSticker(11.36, true), ...kissSticker(11.98), ...kissSticker(16.85), ...kissSticker(18.86, true), ...kissSticker(19.34),
      kissGrille(8.42), kissGrille(21.84), kissMark(8.02, 1.6, 0.2, 0.16, '#BFC6CA'), kissMark(22.18, 1.6, 0.2, 0.16, '#BFC6CA'),
      { kind: 'outline', x: 4.61, y: 1.58, w: 0.4, h: 0.16 }, { kind: 'outline', x: 25.6, y: 1.58, w: 0.4, h: 0.16 },
    ],
  },
  next: {
    length: 25.13,
    doors: [kissHigh(3.775, 1.45), kissLow(7.145), kissLow(17.985), kissHigh(21.36, 1.45)],
    windows: [...panes([8.46, 9.74], [10.17, 11.48], [11.93, 12.82]), ...upper([6.73, 7.54], [8.46, 9.74], [10.2, 11.46], [11.93, 13.21], [13.66, 14.94], [15.38, 16.66], [17.6, 18.4])],
    bogies: [2.92, 22.12],
    roof: [{ kind: 'pod', x: 1.1, w: 1.3, h: 0.05 }, { kind: 'pod', x: 2.95, w: 1.1 }, { kind: 'pod', x: 21.4, w: 3.0 }],
    wells: [[0, 4.0], [21.5, 25.13]],
    sills: kissSills(5.3, 19.8, [7.145, 17.985]),
    hung: kissHung(5.15, 19.95, [7.145, 17.985]),
    fittings: [
      ...kissButtons(7.145), ...kissButtons(17.985), kissExit(3.77, 2.165), kissExit(10.84, 3.47),
      ...kissSticker(8.33), ...kissSticker(8.83, true), ...kissSticker(9.44), ...kissSticker(12.36),
      kissGrille(5.89), kissMark(5.5, 1.6, 0.2, 0.16, '#BFC6CA'), { kind: 'outline', x: 2.07, y: 1.58, w: 0.4, h: 0.16 }, { kind: 'outline', x: 13.39, y: 2.29, w: 0.2, h: 0.2 },
    ],
  },
  form: {
    width: 3.0,
    tumblehome: 0.15,
    // The front's corners sweep back: the lamps' outer ends 0.27 m behind the tip 1.05 m out (the line scan, 324 at Palo Alto).
    setback: [[0.5, 0.9], [1.5, 1.05], [2.5, 1.15], [3.5, 1.2], [4.6, 1.2]],
    squareness: 2.6,
    // Flat on top with tight shoulders: the cab's face stays broad to the crown (a private head-on photo).
    roofSquareness: 4,
    glazing: 'bonded',
    // Laid on as a long nose's are, so the white round the screen keeps a
    // crisp edge over the nose's curved top rather than blending with the side's red.
    front: {
      depth: 0,
      // Off 324 at Palo Alto, its camera solved (rms 2.7 px): the screen's black to a shallow V at 2.085 m, its
      // lower corners at ±0.94 m; the top lamps' black a trapezoid standing on it.
      dark: [
        [[0.5, 2.085, 1], [0.7995, 2.275, 1], [0.8169, 2.33, 1], [0.8265, 2.63], [0.8331, 3], [0.8359, 3.4], [0.8343, 3.7], [0.8317, 3.83, 1], [0.1683, 3.83, 1], [0.1657, 3.7], [0.1641, 3.4], [0.1669, 3], [0.1735, 2.63], [0.1831, 2.33, 1], [0.2005, 2.275, 1]],
        [[0.6756, 3.82, 1], [0.5817, 4.35, 1], [0.4183, 4.35, 1], [0.3244, 3.82, 1]],
      ],
      // Bonded flush, the glass stopping above the black lip.
      screens: [
        [[0.5, 2.36, 1], [0.7821, 2.445, 1], [0.8012, 2.5, 1], [0.8084, 2.7], [0.8137, 3], [0.8165, 3.4], [0.8148, 3.66], [0.8113, 3.78, 1], [0.1887, 3.78, 1], [0.1852, 3.66], [0.1835, 3.4], [0.1863, 3], [0.1916, 2.7], [0.1988, 2.5, 1], [0.2179, 2.445, 1]],
        [[0.6527, 3.87, 1], [0.5735, 4.31, 1], [0.4265, 4.31, 1], [0.3473, 3.87, 1]],
      ],
      lights: kissLamps,
      lampStyle: 'glazed',
      lampRim: 'black',
      // White up both sides of the screen to the top, down to a straight V under the logo; red outside it,
      // the white skirt below, the coupler's wide dark opening in the skirt.
      shapes: [
        { pts: [[0.5, 1.588, 1], [0.8608, 1.915, 1], [0.8644, 2.3], [0.8689, 2.6], [0.8796, 2.9], [0.8934, 3.25], [0.9115, 3.6], [0.9292, 3.95], [0.9452, 4.25], [0.9472, 4.45], [0.95, 4.6], [0.9504, 4.69], [0.9545, 4.74, 1], [0.0455, 4.74, 1], [0.0496, 4.69], [0.05, 4.6], [0.0528, 4.45], [0.0548, 4.25], [0.0708, 3.95], [0.0885, 3.6], [0.1066, 3.25], [0.1204, 2.9], [0.1311, 2.6], [0.1356, 2.3], [0.1392, 1.915, 1]], color: white },
        { pts: [[0.1, 0.54, 1], [0, 0.64, 1], [0, 1.0], [0, 1.4, 1], [1, 1.4, 1], [1, 1.0], [1, 0.64, 1], [0.9, 0.54, 1]], color: white },
        // Grey the screen's width from it up to the crown (the livery greys the crown); its foot under the black.
        { pts: [[0.8122, 3.6, 1], [0.8198, 3.75], [0.8328, 3.9], [0.8407, 4.05], [0.8398, 4.3], [0.8296, 4.5], [0.8373, 4.64], [0.8636, 4.74, 1], [0.1364, 4.74, 1], [0.1627, 4.64], [0.1704, 4.5], [0.1602, 4.3], [0.1593, 4.05], [0.1672, 3.9], [0.1802, 3.75], [0.1878, 3.6, 1]], color: '#6A7076' },
        { pts: [[0.297, 0.54, 1], [0.297, 1.22, 1], [0.703, 1.22, 1], [0.703, 0.54, 1]], color: '#17191B' },
      ],
      // The coupler's opening in the skirt, and the ribbed anticlimbers either side of it.
      pockets: [{ outline: box(0.31, 0.6, 0.69, 1.2, 0.04), depth: 0.3 }],
      blocks: [{ outline: box(0.155, 0.79, 0.28, 1.21, 0.04), depth: 0.08, ribs: 6 }, { outline: box(0.72, 0.79, 0.845, 1.21, 0.04), depth: 0.08, ribs: 6 }],
      // The unit's number, small, in the red under the V.
      number: { text: '308', at: [0.572, 1.5], height: 0.085, color: '#5A1416' },
    },
  },
  gear: { coupler: 'scharfenberg' },
  // The line scan: a dark brown gangway narrower than the gap, hoses under it.
  closure: { kind: 'bellows', color: '#2B251C', half: 0.6, span: [0.75, 3.6] },
};
