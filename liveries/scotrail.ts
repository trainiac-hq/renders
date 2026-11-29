import type { Livery, Swoosh } from '../model/types';

// ScotRail's saltire livery, as every class wears it: one violet navy, half
// a saltire of white dots at the cab and either side of every gangway, and a
// light blue halftone low on the sides that thins away from the doors.

// The blue from fifteen photographs of seven classes, balanced on the dots:
// hue 233 to 240 in sun, 227 to 256 under cloud, as dark as this in all but one.
export const SALTIRE = { blue: '#1C2270', white: '#F0F0EC', light: '#4A96D2', orange: '#E8782C', doors: '#B4B7B9', yellow: '#F2B90F' };

type Frac = (y: number) => number;

const field = (discs: [number, number, number][], color: string, f: Frac, car: 'cab' | 'next'): Swoosh => ({
  points: [],
  discs: discs.map(([x, y, r]) => [x, f(y), r] as const),
  color,
  car,
});

/**
 * Half a saltire, a chevron of dots: its point at `x`, `y` (metres), each
 * row's dots starting further from the point the further up or down it is
 * (`lean` metres along per metre up), biggest in the middle row and by the
 * point. `dir` 1 opens towards the rear of the car, -1 towards its front.
 */
export function chevron(f: Frac, o: { x: number; y: number; dir: 1 | -1; top: number; foot: number; lean?: number; car?: 'cab' | 'next'; cols?: number }): Swoosh {
  const [pitch, row, biggest] = [0.142, 0.158, 0.067];
  const cols = o.cols ?? 6;
  const lean = o.lean ?? 0.55;
  const discs: [number, number, number][] = [];
  for (let k = -Math.floor((o.y - o.foot) / row); k <= Math.floor((o.top - o.y) / row); k++) {
    const reach = Math.abs(k) / (Math.max(o.top - o.y, o.y - o.foot) / row + 1.5);
    const n = cols + Math.round(1.5 * reach);
    for (let j = 0; j < n; j++) {
      const along = lean * Math.abs(k) * row + (j + (k % 2 ? 0.5 : 0)) * pitch;
      const r = biggest * (1 - 0.35 * reach) * (1 - ((0.2 + 0.5 * reach) * j) / n);
      discs.push([o.x + o.dir * along, o.y + k * row, r]);
    }
  }
  return field(discs, SALTIRE.white, f, o.car ?? 'cab');
}

/** A row of white dots as measured on the train: its height, where the first and last of them stand (metres from the nose or the car's end) and their radii. */
export type DotRow = readonly [y: number, from: number, to: number, first: number, last: number];

/** White dots row by row, about `pitch` apart. */
export function dotRows(f: Frac, rows: readonly DotRow[], o: { pitch: number; car?: 'cab' | 'next'; along?: (x: number) => number }): Swoosh {
  const along = o.along ?? ((x: number) => x);
  return field(
    rows.flatMap(([y, a, b, r0, r1]) => {
      const n = Math.max(1, Math.round((b - a) / o.pitch));
      return Array.from({ length: n + 1 }, (_, j): [number, number, number] => [along(a + ((b - a) * j) / n), y, r0 + ((r1 - r0) * j) / n]);
    }),
    SALTIRE.white,
    f,
    o.car ?? 'cab',
  );
}

/** A class's light blue halftone as measured: how far apart a row's dots stand and the rows, the top row's height and how many there are, the biggest dots' radius, how far from the door they stay that big and where they end. */
export type Halftone = { pitch: number; row: number; top: number; rows: number; r: number; flat: number; reach: number };

/** Light blue halftone away from a door's edge at `x` in `dir`, every other row half a pitch further off. */
export function fade(f: Frac, o: { x: number; dir: 1 | -1; tone: Halftone; car?: 'cab' | 'next' }): Swoosh {
  const { pitch, row, top, rows, r, flat, reach } = o.tone;
  const discs = Array.from({ length: rows }, (_, i) =>
    Array.from({ length: Math.ceil(reach / pitch) }, (__, j): [number, number, number] => {
      const along = 0.2 + (j + (i % 2) / 2) * pitch;
      return [o.x + o.dir * along, top - i * row, along <= flat ? r : r + ((0.014 - r) * (along - flat)) / (reach - flat)];
    }),
  ).flat();
  return field(discs.filter(([, , radius]) => radius > 0.011), SALTIRE.light, f, o.car ?? 'cab');
}

/** A class's ScotRail livery from its measured one: the shared palette, and the dots where that class has them. */
export function saltire(l: Livery, marks: Swoosh[], extra: Partial<Livery> = {}): Livery {
  return {
    ...l,
    body: SALTIRE.blue,
    doors: SALTIRE.doors,
    ...(l.panel ? { panel: SALTIRE.yellow } : {}),
    ...(l.face === l.panel ? { face: SALTIRE.yellow } : { face: SALTIRE.blue }),
    ...(l.gangway ? { gangway: SALTIRE.yellow } : {}),
    swooshes: marks,
    ...extra,
  };
}

/** The thin orange line at the cantrail on both cars, in metres. */
export const cantrailLine = (f: Frac, lo: number, hi: number): Livery['bands'] => [{ lo: f(lo), hi: f(hi), color: SALTIRE.orange }];

