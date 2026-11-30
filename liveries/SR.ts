import type { Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec43 from '../classes/43/spec.json';
import spec380 from '../classes/380/spec.json';
import { cantrailLine, chevron, type DotRow, dotRows, fade, type Halftone, SALTIRE, saltire } from './scotrail';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec158 from '../classes/158/spec.json';
import spec153 from '../classes/153/spec.json';
import spec156 from '../classes/156/spec.json';
import spec170 from '../classes/170/spec.json';
import { liveryOf } from '../classes/bremu';
import spec318 from '../classes/318/spec.json';
import spec320 from '../classes/320/spec.json';
import spec334 from '../classes/334/spec.json';
import specGeneric from '../classes/generic/spec.json';
import spec385 from '../classes/385/spec.json';
import { drawn } from './shared';

/** The badge behind a 380's cab door ("Your ticket to zero carbon travel" on the real one): a white disc in a green ring with a leaf standing on it, 0.41 m across (380107, 380011, 380013, 380002). */
function leafBadge(f: (y: number) => number, x: number, y: number): Swoosh[] {
  const disc = (r: number, color: string): Swoosh => ({ points: Array.from({ length: 32 }, (_, i) => [x + r * Math.cos((i / 16) * Math.PI), f(y + r * Math.sin((i / 16) * Math.PI))] as Pt), color });
  const leaf: [number, number][] = [[-0.18, 0.165], [-0.2, 0.22], [-0.185, 0.28], [-0.15, 0.33], [-0.1, 0.36], [-0.04, 0.38], [0.02, 0.405], [0.075, 0.44], [0.088, 0.39], [0.075, 0.33], [0.045, 0.28], [0.0, 0.245], [-0.06, 0.22], [-0.12, 0.195]];
  return [{ points: leaf.map(([dx, dy]) => [x + dx, f(y + dy)] as Pt), color: '#3C9F45' }, disc(0.205, '#2F9A48'), disc(0.172, '#EEF1EE')];
}

/**
 * ScotRail on the 380 as measured (classes/380/spec.json, livery): light
 * grey doors, an orange line at the cantrail; the face navy with yellow
 * only round the screens and the lamps, the gangway door yellow.
 */
function scotrail380(): Livery {
  const l = spec380.model.livery;
  const h = spec380.model.heights;
  const f = drawn(fracOf(h.bottom, h.cantrail));
  const { cab, next } = spec380.model;
  return {
    body: SALTIRE.blue,
    roof: l.roof,
    doors: l.doors,
    face: SALTIRE.blue,
    panel: l.yellow,
    gangway: l.yellow,
    surround: l.surround,
    glass: l.glass,
    bands: [{ lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: l.orange }],
    swooshes: [
      dotRows(f, DOTS_380, { pitch: 0.126 }),
      // Ahead of door 1 the halftone is short, for the cab (380020, 380013).
      ...doorFades(f, cab.doors.slice(0, 2), 'cab', cab.length, { outer: { ...TONE_380, flat: 0, reach: 1.65 }, inner: TONE_380 }),
      ...doorFades(f, cab.doors.slice(2), 'cab', cab.length, both(TONE_380)),
      jointDots(f, REAR_380, 'cab', (x) => cab.length - x),
      jointDots(f, FRONT_380, 'next', (x) => x),
      ...doorFades(f, next.doors, 'next', next.length, both(TONE_380)),
      ...leafBadge(f, 2.72, 2.45),
    ],
    // The ScotRail logo in white, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
  };
}

// The white dots beside a 380's cab, row by row (380020): the five rows at the point run into the face's corner.
const DOTS_380: readonly DotRow[] = [
  [3.36, 1.23, 1.991, 0.044, 0.032], [3.21, 1.097, 1.85, 0.048, 0.034], [3.07, 0.974, 1.602, 0.051, 0.035], [2.92, 0.841, 1.593, 0.056, 0.039], [2.77, 0.708, 1.46, 0.059, 0.042], [2.62, 0.681, 1.31, 0.062, 0.044], [2.48, 0.664, 1.292, 0.063, 0.044], [2.33, 0.655, 1.407, 0.063, 0.043], [2.18, 0.779, 1.531, 0.059, 0.041],
  [2.04, 0.912, 1.664, 0.055, 0.038], [1.89, 1.018, 1.77, 0.05, 0.035], [1.74, 1.133, 1.885, 0.046, 0.033], [1.6, 1.239, 1.929, 0.042, 0.03], [1.45, 1.239, 1.965, 0.038, 0.027], [1.3, 1.274, 2.027, 0.034, 0.024], [1.15, 1.328, 1.991, 0.029, 0.021], [1, 1.372, 1.903, 0.024, 0.018],
];

// The dots at a 380's car ends, row by row (380013): height, then where each row starts and ends from the car's end. On the rear end the upper arm leans away from the joint, on the front end the lower one.
const REAR_380: [number, number, number][] = [[3.36, 0.6, 1.47], [3.21, 0.49, 1.09], [3.07, 0.36, 1.16], [2.92, 0.19, 1.01], [2.77, 0.09, 0.87], [2.62, 0, 0.71], [2.48, 0, 0.57], [2.33, 0, 0.55], [2.18, 0, 0.57], [2.04, 0.03, 0.58], [1.89, 0.05, 0.6], [1.74, 0.08, 0.6], [1.6, 0.1, 0.62], [1.45, 0.15, 0.68], [1.3, 0.2, 0.75], [1.15, 0.3, 1.0]];
const FRONT_380: [number, number, number][] = [[3.36, 0.18, 0.97], [3.21, 0.18, 1.0], [3.07, 0.17, 0.93], [2.92, 0.12, 0.92], [2.77, 0.08, 0.88], [2.62, 0.06, 0.83], [2.48, 0.04, 0.78], [2.33, 0.02, 0.87], [2.18, 0, 1.06], [2.04, 0.25, 1.27], [1.89, 0.45, 1.4], [1.74, 0.65, 1.63], [1.6, 0.84, 1.8], [1.45, 1.04, 2.0], [1.3, 1.26, 2.06], [1.15, 1.3, 2.04]];

const jointDots = (f: (y: number) => number, rows: [number, number, number][], car: 'cab' | 'next', along: (x: number) => number): Swoosh => ({
  points: [],
  discs: rows.flatMap(([y, a, b]) => Array.from({ length: Math.max(1, Math.round((b - a) / 0.15)) }, (_, j) => [along(a + 0.07 + j * 0.15), f(y), y < 1.5 ? 0.045 : 0.06] as const)),
  color: SALTIRE.white,
  car,
});

type DoorSpot = { x: number; w: number; cab?: boolean };

/** A halftone each side of a door: away from the car's middle, and towards it. */
type Tones = { outer: Halftone; inner: Halftone };
const both = (tone: Halftone): Tones => ({ outer: tone, inner: tone });
// As measured on 170408, 318258, 320316 and 380013.
const TONE_170: Halftone = { pitch: 0.233, row: 0.09, top: 1.74, rows: 7, r: 0.067, flat: 0.2, reach: 2.5 };
const TONE_318: Halftone = { pitch: 0.236, row: 0.1035, top: 1.842, rows: 7, r: 0.073, flat: 0.75, reach: 3.2 };
const TONE_380: Halftone = { pitch: 0.19, row: 0.097, top: 1.64, rows: 7, r: 0.059, flat: 0.5, reach: 2.85 };
const suburbanTones = (reach: number): Tones => ({ outer: { ...TONE_318, reach }, inner: { ...TONE_318, r: 0.036, flat: 0, reach: 1.1 } });

/** The light blue halftone either side of each passenger door. */
function doorFades(f: (y: number) => number, doors: readonly DoorSpot[], car: 'cab' | 'next', length: number, tones: Tones): Swoosh[] {
  return doors
    .filter((d) => !d.cab)
    .flatMap((d) => ([-1, 1] as const).map((dir) => fade(f, { x: d.x + dir * (d.w / 2), dir, tone: (d.x < length / 2) === (dir === -1) ? tones.outer : tones.inner, car })));
}

/** A sign or a thin frame on a side: from and to along, its heights, colour and car. */
type Sign = [x0: number, x1: number, lo: number, hi: number, color: string, car: 'cab' | 'next'];
const signs = (f: (y: number) => number, all: Sign[] = []): Swoosh[] => all.map(([a, b, lo, hi, color, car]): Swoosh => ({ car, layer: 'doors', color, points: [[a, f(lo), 1], [a, f(hi), 1], [b, f(hi), 1], [b, f(lo), 1]] }));

/** A Sprinter's: end doors, so the halftone runs inward from each door, and a half saltire at each end of every car. */
function sprinter(spec: DmuSpec, o: { rows: readonly DotRow[]; pitch: number; tone: Halftone; line?: [number, number]; signs?: Sign[]; extra?: Partial<Livery> }): Livery {
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const { cab, next } = spec.model;
  const inward = (d: DoorSpot, length: number, car: 'cab' | 'next') => {
    const dir = d.x < length / 2 ? 1 : -1;
    return fade(f, { x: d.x + dir * (d.w / 2), dir, tone: o.tone, car });
  };
  return saltire(
    liveryFromSpec(spec, 'SR'),
    [
      dotRows(f, o.rows, { pitch: o.pitch }),
      ...cab.doors.filter((d) => !d.cab).map((d) => inward(d, cab.length, 'cab')),
      dotRows(f, o.rows, { pitch: o.pitch, along: (x) => cab.length - x }),
      // Clear of the car's rounded corner, where they would smear.
      dotRows(f, ends(o.rows, -0.14), { pitch: o.pitch, car: 'next' }),
      ...next.doors.filter((d) => !d.cab).map((d) => inward(d, next.length, 'next')),
      ...signs(f, o.signs),
    ],
    { dome: spec.liveries.SR.roof, ...(o.line ? { bands: cantrailLine(f, ...o.line) } : {}), ...o.extra },
  );
}

/** A suburban unit's: doors at thirds, the halftone either side of them. */
function suburban(l: Livery, spec: { model: { heights: { bottom: number; cantrail: number }; cab: { length: number; doors: readonly DoorSpot[] }; next: { length: number; doors: readonly DoorSpot[] } } }, o: { x: number; y: number; foot: number; tones: Tones; line: [number, number]; rows?: { cab: readonly DotRow[]; ends: readonly DotRow[]; pitch: number }; signs?: Sign[] }): Livery {
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const { cab, next } = spec.model;
  const top = h.cantrail - 0.12;
  return saltire(
    l,
    [
      o.rows ? dotRows(f, o.rows.cab, { pitch: o.rows.pitch }) : chevron(f, { x: o.x, y: o.y, dir: 1, top, foot: o.foot, lean: 0.6 }),
      ...doorFades(f, cab.doors, 'cab', cab.length, o.tones),
      o.rows ? dotRows(f, o.rows.ends, { pitch: o.rows.pitch, along: (x) => cab.length - x }) : chevron(f, { x: cab.length - 0.14, y: o.y, dir: -1, top, foot: o.foot }),
      o.rows ? dotRows(f, o.rows.ends, { pitch: o.rows.pitch, car: 'next' }) : chevron(f, { x: 0.14, y: o.y, dir: 1, top, foot: o.foot, car: 'next' }),
      ...doorFades(f, next.doors, 'next', next.length, o.tones),
      ...signs(f, o.signs),
    ],
    { bands: cantrailLine(f, ...o.line) },
  );
}

// Each row of the cab's dots as photographed (318258, 320316): height, then where it starts and ends behind the nose.
const DOTS_318: [number, number, number][] = [
  [3.17, 0.75, 1.27], [3.06, 0.62, 1.25], [2.95, 0.53, 1.13], [2.84, 0.42, 1.0], [2.73, 0.3, 0.84], [2.62, 0.16, 0.8], [2.51, 0.06, 0.72], [2.4, 0.1, 0.6], [2.29, 0.06, 0.55], [2.18, 0.1, 0.64], [2.07, 0.06, 0.73], [1.95, 0.1, 0.8], [1.84, 0.18, 0.88],
  [1.73, 0.24, 0.96], [1.62, 0.33, 1.03], [1.51, 0.42, 1.11], [1.4, 0.51, 1.12], [1.29, 0.58, 1.14], [1.18, 0.66, 1.1],
];
const DOTS_320: [number, number, number][] = [
  [3.25, 0.62, 1.34], [3.16, 0.55, 1.3], [3.06, 0.43, 1.21], [2.95, 0.32, 1.11], [2.84, 0.21, 1.03], [2.74, 0.16, 0.94], [2.63, 0.12, 0.85], [2.51, 0.14, 0.74], [2.4, 0.1, 0.64], [2.28, 0.1, 0.67], [2.16, 0.1, 0.84], [2.04, 0.17, 1.0], [1.94, 0.38, 1.06],
  [1.83, 0.56, 1.16], [1.72, 0.72, 1.42], [1.62, 0.87, 1.56], [1.52, 1.0, 1.68], [1.41, 1.24, 1.79], [1.31, 1.24, 1.82], [1.21, 1.38, 1.84],
];

// The white dots row by row, as photographs of each class have them: 158711, 156505 and 156430, 170408, 318258.
const DOTS_158: readonly DotRow[] = [
  [3.24, 1.12, 1.62, 0.036, 0.026], [3.142, 0.96, 1.6, 0.044, 0.029], [3.003, 0.81, 1.57, 0.049, 0.033], [2.868, 0.64, 1.43, 0.055, 0.038], [2.735, 0.45, 1.27, 0.06, 0.043], [2.601, 0.29, 1.1, 0.064, 0.048], [2.461, 0.12, 0.96, 0.067, 0.052], [2.314, 0.08, 0.92, 0.068, 0.053],
  [2.172, 0.06, 0.88, 0.068, 0.053], [2.025, 0.05, 0.86, 0.067, 0.052], [1.881, 0.13, 0.95, 0.063, 0.048], [1.743, 0.23, 1.06, 0.058, 0.044], [1.605, 0.34, 1.15, 0.054, 0.037], [1.473, 0.44, 1.24, 0.05, 0.032], [1.34, 0.55, 1.33, 0.045, 0.028], [1.21, 0.65, 1.43, 0.04, 0.024], [1.085, 0.76, 1.53, 0.034, 0.02],
];
const DOTS_156: readonly DotRow[] = [
  [3.075, 0.48, 1.23, 0.036, 0.02], [2.965, 0.37, 1.13, 0.042, 0.023], [2.852, 0.25, 1.0, 0.047, 0.028], [2.735, 0.12, 0.88, 0.051, 0.033], [2.612, 0.06, 0.8, 0.055, 0.037], [2.495, 0.05, 0.77, 0.058, 0.041], [2.375, 0.06, 0.76, 0.06, 0.042], [2.25, 0.09, 0.75, 0.061, 0.043],
  [2.125, 0.13, 0.76, 0.061, 0.044], [2.003, 0.17, 0.8, 0.061, 0.044], [1.88, 0.06, 0.92, 0.062, 0.043], [1.76, 0.24, 1.06, 0.058, 0.039], [1.645, 0.42, 1.19, 0.053, 0.034], [1.53, 0.58, 1.32, 0.047, 0.029], [1.41, 0.7, 1.43, 0.042, 0.025], [1.29, 0.81, 1.52, 0.037, 0.021], [1.17, 0.92, 1.6, 0.031, 0.017],
];
const DOTS_170: readonly DotRow[] = [
  [3.1, 1.2, 2.04, 0.037, 0.021], [2.99, 1.09, 1.95, 0.041, 0.024], [2.88, 0.98, 1.83, 0.045, 0.027], [2.79, 0.92, 1.72, 0.047, 0.03], [2.686, 0.77, 1.61, 0.05, 0.033], [2.582, 0.73, 1.45, 0.053, 0.036], [2.473, 0.58, 1.3, 0.056, 0.041], [2.357, 0.55, 1.27, 0.057, 0.043], [2.245, 0.52, 1.25, 0.057, 0.043],
  [2.127, 0.49, 1.21, 0.056, 0.042], [2.013, 0.59, 1.31, 0.053, 0.037], [1.901, 0.69, 1.41, 0.05, 0.033], [1.794, 0.79, 1.5, 0.046, 0.03], [1.683, 0.89, 1.59, 0.043, 0.027], [1.57, 0.99, 1.69, 0.039, 0.024], [1.455, 1.09, 1.79, 0.035, 0.021], [1.34, 1.19, 1.88, 0.031, 0.019], [1.23, 1.29, 1.97, 0.027, 0.017],
];
// The same at the car's ends, where the point stands at the joint.
const ends = (rows: readonly DotRow[], by: number): readonly DotRow[] => rows.map(([y, a, b, r0, r1]): DotRow => [y, Math.max(0.1, a - by), Math.max(0.1, a - by) + (b - a), r0, r1]);
const DOTS_318_END: readonly DotRow[] = DOTS_318.map(([y, a, b]): DotRow => [y, a, b, 0.06 * (1 - 0.4 * Math.min(1, Math.abs(y - 2.35))), 0.042 * (1 - 0.4 * Math.min(1, Math.abs(y - 2.35)))]);

/** A BR suburban shell's own: the cab's dots row by row, the blue carried over the gutter to the foot of the ribbed roof (a band on the roof's paint, under the orange line), the dome in the roof's grey. */
function shell(l: Livery, spec: { model: { heights: { bottom: number; cantrail: number } } }, rows: [number, number, number][]): Livery {
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const discs = rows.flatMap(([y, a, b]) => {
    const n = Math.max(1, Math.round((b - a) / 0.142));
    const big = 0.064 * (1 - 0.45 * Math.min(1, Math.abs(y - 2.35)));
    return Array.from({ length: n + 1 }, (_, j) => [a + (j * (b - a)) / n, f(y), big * (1 - (0.4 * j) / n)] as const);
  });
  const [, ...rest] = l.swooshes ?? [];
  return {
    ...l,
    dome: l.roof,
    bands: [{ lo: f(h.cantrail), hi: f(3.36), color: SALTIRE.blue }, ...(l.bands ?? [])],
    swooshes: [...rest, { points: [], discs, color: SALTIRE.white, car: 'cab', layer: 'doors' }],
  };
}

const spec = (s: unknown) => s as DmuSpec;

/** A class whose dots were measured on the train itself (the 334, the 385), in the shared palette. */
function measured(own: Livery): Livery {
  const shared: Record<string, string> = { '#242B5E': SALTIRE.blue, '#3F8ED2': SALTIRE.light };
  return saltire(own, (own.swooshes ?? []).map((m) => ({ ...m, color: shared[m.color] ?? m.color })), { gangway: own.gangway, dome: own.dome ?? own.roof });
}

/** The 153's Highland Explorer picture, put simply, between its blue cabs (classes/153/spec.json, liveries.SR). */
function highlandExplorer(): Livery {
  const s = spec(spec153);
  const own = liveryFromSpec(s, 'SR');
  const h = s.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const { length } = s.model.cab;
  return {
    ...own,
    swooshes: [...(own.swooshes ?? []), chevron(f, { x: 0.14, y: 2.2, dir: 1, top: 3.1, foot: 1.15 }), chevron(f, { x: length - 0.14, y: 2.2, dir: -1, top: 3.1, foot: 1.15 }), chevron(f, { x: 0.14, y: 2.2, dir: 1, top: 3.1, foot: 1.15, car: 'next' })],
  };
}

// The few dots at the rear of a 318's or 320's first car, beside its last window (318258, 320317): height, then from and to the car's end.
const REAR_320: [number, number, number][] = [
  [3.06, 0.02, 0.45], [2.93, 0, 0.32], [2.8, 0, 0.27], [2.64, 0, 0.25], [2.48, 0, 0.25], [2.32, 0, 0.25], [2.16, 0, 0.25], [2.0, 0, 0.27], [1.84, 0, 0.3], [1.68, 0, 0.38], [1.52, 0, 0.47], [1.36, 0.13, 0.6], [1.2, 0.28, 0.8],
];

type SuburbanCab = { model: { heights: { bottom: number; cantrail: number }; cab: { length: number; doors: readonly DoorSpot[]; windows: readonly number[][] } } };

/** The turquoise frame round a 318's or 320's door 2 and the window behind it (`window` of the car's), the few dots at its rear, and the 320's leaf badge ahead of door 1 (318258, 320317). */
function besideDoor(l: Livery, spec: SuburbanCab, window: number, badge?: [number, number]): Livery {
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const { doors, windows, length } = spec.model.cab;
  const d = doors[2];
  const [a, b, c, e] = [d.x - d.w / 2 - 0.42, d.x - d.w / 2 - 0.04, d.x + d.w / 2 + 0.04, windows[window][1] + 0.12];
  const rect = (x0: number, x1: number, y0: number, y1: number): Swoosh => ({ points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]], color: '#4FBBD6', radius: 0.005 });
  const rear = (s: Swoosh) => s.car === 'cab' && s.color === SALTIRE.white && s.discs !== undefined && s.discs.every(([x]) => x > length - 3);
  return {
    ...l,
    swooshes: [
      ...(l.swooshes ?? []).filter((s) => !rear(s)),
      jointDots(f, REAR_320, 'cab', (x) => length - x),
      ...(badge ? leafBadge(f, ...badge) : []),
      rect(a, b, 2.95, 3.13), rect(a, a + 0.04, 1.86, 2.95), rect(a, b, 1.82, 1.86),
      rect(c, e, 2.95, 3.13), rect(e - 0.04, e, 1.86, 2.95), rect(c, e, 1.82, 1.86),
    ],
  };
}

// ScotRail: blue with the dotted saltire at the car ends
export const SR: Record<string, Livery> = {
  // The stand-in (classes/generic/spec.json), dotted like the suburban units.
  default: suburban(liveryFromSpec(spec(specGeneric), 'SR'), spec(specGeneric), { x: 0.5, y: 2.2, foot: 1.15, tones: both({ ...TONE_170, top: 1.8 }), line: [3.175, 3.2] }),
  '380': scotrail380(),
  '334': measured(liveryFromSpec(spec(spec334), 'SR')),
  '385': measured(liveryFromSpec(spec(spec385), 'SR')),
  // The 170 as measured (classes/170/spec.json, liveries.SR).
  '170': suburban(liveryFromSpec(spec(spec170), 'SR'), spec(spec170), { x: 0.55, y: 2.15, foot: 1.15, tones: both(TONE_170), line: [3.185, 3.21], rows: { cab: DOTS_170, ends: ends(DOTS_170, 0.31), pitch: 0.12 },
    // First class ahead of door 1, and the wheelchair space's turquoise over door 2 and the pane behind it (170427, 170408, 170405).
    signs: [[2.15, 5.65, 2.835, 2.87, '#F5B70F', 'cab'], [5.71, 5.76, 2.16, 2.5, '#F5B70F', 'cab'], [16.4, 19.9, 3.0, 3.155, '#4FBBD6', 'cab'], [18.02, 19.92, 2.835, 2.885, '#4FBBD6', 'cab'], [18.02, 19.92, 1.82, 1.868, '#4FBBD6', 'cab']] }),
  // The 156 as measured (classes/156/spec.json, liveries.SR).
  '156': sprinter(spec(spec156), {
    rows: DOTS_156, pitch: 0.14, tone: { pitch: 0.285, row: 0.119, top: 1.88, rows: 7, r: 0.088, flat: 2.1, reach: 4.75 }, line: [3.105, 3.13],
    // The wheelchair space's cyan frame behind the front door (Bridge of Orchy, side on; 156505 has the bicycle space's in green).
    signs: [[2.75, 6.92, 2.94, 3.08, '#4FC3E8', 'cab'], [2.75, 6.92, 1.88, 1.92, '#4FC3E8', 'cab'], [6.87, 6.92, 1.88, 3.08, '#4FC3E8', 'cab']],
  }),
  '153': highlandExplorer(),
  // The 158 as measured (classes/158/spec.json, liveries.SR).
  '158': sprinter(spec(spec158), {
    rows: DOTS_158, pitch: 0.133, tone: { pitch: 0.297, row: 0.126, top: 1.812, rows: 7, r: 0.093, flat: 1.75, reach: 4.6 }, line: [3.265, 3.29],
    // The wheelchair space's cyan strip over door 2, its frame round that door and the window ahead of it, and the green bicycle sign over the second car's door (158711, 158730).
    signs: [[17.66, 21.25, 3.05, 3.21, '#4FC3E8', 'cab'], [17.7, 17.75, 1.91, 2.86, '#4FC3E8', 'cab'], [17.7, 19.96, 2.81, 2.86, '#4FC3E8', 'cab'], [17.7, 19.96, 1.91, 1.96, '#4FC3E8', 'cab'], [21.15, 21.2, 1.91, 2.86, '#4FC3E8', 'cab'], [21.04, 21.2, 2.81, 2.86, '#4FC3E8', 'cab'], [21.04, 21.2, 1.91, 1.96, '#4FC3E8', 'cab'], [2.04, 3.04, 3.07, 3.19, '#63C64A', 'next']],
    // The skirt's side is bare and brown, not the body's blue (158711).
    extra: { chin: '#4A423B' },
  }),
  // The 318 and 320 as measured (classes/<code>/spec.json).
  '318': besideDoor(shell(suburban(liveryOf(spec318, 'SR'), spec318, { x: 0.1, y: 2.3, foot: 1.15, tones: suburbanTones(3.2), line: [3.195, 3.22], rows: { cab: DOTS_318_END, ends: DOTS_318_END, pitch: 0.142 } }), spec318, DOTS_318), spec318, 3),
  '320': besideDoor(shell(suburban(liveryOf(spec320, 'SR'), spec320, { x: 0.1, y: 2.3, foot: 1.15, tones: suburbanTones(3.6), line: [3.195, 3.22], rows: { cab: DOTS_318_END, ends: DOTS_318_END, pitch: 0.142 } }), spec320, DOTS_320), spec320, 4, [6.06, 2.35]),
  // The 43 and its Mark 3s as measured (classes/43/spec.json, liveries.SR).
  '43': liveryFromSpec(spec43 as unknown as DmuSpec, 'SR'),
};
