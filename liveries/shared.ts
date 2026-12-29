import type { Band, Livery, Swoosh } from '../model/types';

// What the operators' liveries share: the neutral fallback, the warning
// panel's yellows and the shapes several liveries are built from. Each
// operator has its own file; index.ts gathers them.

/** No operator: plain grey with a dark window band. */
export const neutral: Livery = { body: '#D5D9DF', roof: '#8C929B', windowBand: '#3A4048', panel: '#F7D117' };

export const YELLOW = '#F5C400';
export const BLACK = '#17191C';

/** A column of white dots rising across the side: ScotRail's saltire. */
export const saltire = (x: number, car: 'cab' | 'next' = 'cab', rising = 1): Swoosh => ({
  points: rising > 0 ? [[x, 0.04], [x + 1.3, 0.04], [x + 3.6, 0.97], [x + 2.3, 0.97]] : [[x + 2.3, 0.04], [x + 3.6, 0.04], [x + 1.3, 0.97], [x, 0.97]],
  color: '#FFFFFF',
  car,
  dots: 0.055,
});

/** The cab end painted in another colour back to `to` metres. */
export const cabEnd = (to: number, color: string, from = 0): Swoosh => ({
  points: [[-2, from, 1], [-2, 1.2, 1], [to, 1.2, 1], [to, from, 1]],
  color,
});

/**
 * A Desiro City's cab dome from the orange line up, in metres: back to a
 * line leaning forward, over the front of the roof.
 */
/**
 * Heights on the drawings the Desiros' liveries were traced from, which are
 * stretched upright below the roof, and where each is on the train.
 */
const DRAWN: [number, number][] = [[-9, -7.643], [3.45, 3.375], [3.54, 3.38], [3.555, 3.39], [3.58, 3.412], [3.65, 3.5], [3.77, 3.77], [9, 9]];
export const drawn = (f: (y: number) => number) => (y: number): number => {
  const k = DRAWN.findIndex(([at]) => at >= y);
  const [[a, b], [c, d]] = [DRAWN[k - 1], DRAWN[k]];
  return f(b + ((y - a) * (d - b)) / (c - a));
};

export const cityDome = (f: (y: number) => number, color: string): Swoosh => ({
  points: [[-1, f(3.585), 1], [1.2, f(3.585), 1], [1.9, f(3.8), 1], [-1, f(3.95), 1]],
  color,
  layer: 'doors',
});

/** The white slashes of Thameslink's and Great Northern's Desiro Citys, on a grey body: on the cab, at its rear and at the next car's front. */
export function citySlashes(f: (y: number) => number, color: string, cabRear: number, nextFront: number): Swoosh[] {
  // The cab's are plain; those at the car ends are hardly lighter than the grey they're on (700032, 700121).
  const slash = (pts: [number, number][], car: 'cab' | 'next', c = color): Swoosh => ({ points: pts.map(([x, y]) => [x, f(y), 1]), color: c, car, layer: 'under', radius: 0.02 });
  const faint = '#D6D9DC';
  return [
    // The nose, white to a leaning edge; the grey slash behind it runs from the seam at the top down the nose's side, and the white one after it the same way (717023, 700121).
    slash([[-2, 0.2], [-2, 3.75], [1.95, 3.75], [1.66, 3.05], [1.3, 2.33], [1.1, 1.93], [0.93, 1.65], [0.65, 1.2], [0.4, 0.8], [0.1, 0.35], [0.1, 0.2]], 'cab'),
    slash([[2.652, 3.75], [2.652, 3.542], [1.49, 2.1], [1.25, 1.65], [0.95, 1.2], [0.72, 0.85], [0.55, 0.6], [1.42, 0.6], [1.634, 0.947], [3.718, 3.542], [3.718, 3.75]], 'cab'),
    slash([[cabRear - 0.735, 3.6], [cabRear - 2.934, 0.715], [cabRear - 1.905, 0.715], [cabRear, 3.124], [cabRear, 3.6]], 'cab', faint),
    slash([[nextFront + 0.759, 3.6], [nextFront + 2.973, 0.715], [nextFront + 1.936, 0.715], [nextFront - 0.2, 3.35], [nextFront - 0.2, 3.6]], 'next', faint),
  ];
}

/** The same livery on another class of the family: its own unit number where the first carries one. */
export const numbered = (l: Livery, text: string): Livery => ({ ...l, ...(l.numbers ? { numbers: l.numbers.map((n) => ({ ...n, text })) } : {}) });

/** The dark seam over a sole bar painted with the body: along the leading car from `from`, and all along the next. */
export function soleSeam(sole: { seam: number[]; from: number }, f: (y: number) => number): Band[] {
  const seam = { lo: f(sole.seam[0]), hi: f(sole.seam[1]), color: '#17181B' };
  return [{ ...seam, from: sole.from, car: 'cab' }, { ...seam, car: 'next' }];
}

/** As `numbered`, for the unit's number alone: the first, and not what else is lettered with it. */
export const renumbered = (l: Livery, text: string): Livery => ({ ...l, numbers: l.numbers?.map((n, i) => (i ? n : { ...n, text })) });
