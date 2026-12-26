import type { Branding, CarName, Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import { marks } from './tfl';

type Shape = { points: number[][]; color: string; car?: CarName; layer?: 'under' | 'doors'; radius?: number };

export type DrawnSpec = {
  model: { heights: { bottom: number; cantrail: number; roof: number }; cab: { length: number }; next: { length: number }; more?: { length: number }[] };
  livery: Record<'body' | 'roof' | 'under' | 'doors' | 'face' | 'surround', string> & {
    steel?: string[];
    glass?: string;
    saloon?: number;
    mirror?: number;
    brakeDust?: string;
    /** Where the roof's own colour starts, over the body's, and that colour. */
    roofTop?: (number | string)[];
    shapes: Shape[];
    marks: unknown[];
  };
};

/** A shape's points, with those of an arc where there's one between two sharp ones that's the middle of a round corner. */
function rounded(points: number[][]): number[][] {
  return points.flatMap((p, i) => {
    const [before, a, b, after] = [-2, -1, 1, 2].map((k) => points[(i + k + points.length) % points.length]);
    const [ax, ay, bx, by] = [a[0] - p[0], a[1] - p[1], b[0] - p[0], b[1] - p[1]];
    const twice = 2 * (ax * by - ay * bx);
    if (p[2] === 1 || a[2] !== 1 || b[2] !== 1 || Math.abs(twice) < 1e-5) return [p];
    // The middle of the circle through all three.
    const [aa, bb] = [ax * ax + ay * ay, bx * bx + by * by];
    const [x, y] = [p[0] + (by * aa - ay * bb) / twice, p[1] + (ax * bb - bx * aa) / twice];
    // Its sides run on from it.
    const square = (q: number[], end: number[]) => Math.abs((q[0] - end[0]) * (end[0] - x) + (q[1] - end[1]) * (end[1] - y)) < 0.1 * Math.hypot(q[0] - end[0], q[1] - end[1]) * Math.hypot(end[0] - x, end[1] - y);
    if (!square(before, a) || !square(after, b)) return [p];
    const [from, via, to] = [a, p, b].map((q) => Math.atan2(q[1] - y, q[0] - x));
    const on = (angle: number) => (angle - from + 4 * Math.PI) % (2 * Math.PI);
    const turn = on(via) < on(to) ? on(to) : on(to) - 2 * Math.PI;
    const [n, r] = [Math.ceil(Math.abs(turn) / ARC_STEP), Math.hypot(p[0] - x, p[1] - y)];
    return Array.from({ length: n - 1 }, (_, k) => [x + r * Math.cos(from + (turn * (k + 1)) / n), y + r * Math.sin(from + (turn * (k + 1)) / n)]);
  });
}

/** How far an arc turns from one of its points to the next. */
const ARC_STEP = Math.PI / 24;

/** A livery drawn shape by shape (its class's spec.json), in metres along each car and up from the rail. */
export function drawn({ model: m, livery: l }: DrawnSpec): Livery {
  const f = fracOf(m.heights.bottom, m.heights.cantrail);
  const shape = ({ points, color, car, layer, radius = 0.006 }: Shape): Swoosh => ({
    points: rounded(points).map(([x, y, sharp]): Pt => (sharp === 1 ? [x, f(y), 1] : [x, f(y)])),
    color,
    radius,
    ...(car !== undefined ? { car } : {}),
    ...(layer ? { layer } : {}),
  });
  const cars = [m.cab, m.next, ...(m.more ?? [])];
  const top = (length: number, car: CarName): Shape[] =>
    l.roofTop ? [{ points: [[-0.5, +l.roofTop[0], 1], [-0.5, m.heights.roof + 0.2, 1], [length + 0.5, m.heights.roof + 0.2, 1], [length + 0.5, +l.roofTop[0], 1]], color: String(l.roofTop[1]), car, layer: 'doors' }] : [];
  return {
    body: l.body,
    roof: l.roof,
    ...(l.steel ? { steel: l.steel } : {}),
    ...(l.glass ? { glass: l.glass } : {}),
    ...(l.saloon !== undefined ? { saloon: l.saloon } : {}),
    ...(l.mirror !== undefined ? { mirror: l.mirror } : {}),
    ...(l.brakeDust ? { brakeDust: l.brakeDust } : {}),
    under: l.under,
    doors: l.doors,
    face: l.face,
    panel: 'none',
    surround: l.surround,
    bands: [],
    swooshes: [...l.shapes, ...cars.flatMap((c, i) => top(c.length, i))].map(shape),
    branding: marks(l.marks as unknown as Branding[]),
  };
}

/** What a class of the operator's without a livery of its own wears. */
export const plain = (l: Livery): Livery => ({ body: l.body, roof: l.roof, under: l.under, doors: l.doors, panel: 'none', face: l.face, surround: l.surround, bands: [] });
