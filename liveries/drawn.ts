import type { Branding, CarName, Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import { marks } from './tfl';

type Shape = { points: number[][]; color: string; car?: CarName; layer?: 'under' | 'doors'; radius?: number };

export type DrawnSpec = {
  model: { heights: { bottom: number; cantrail: number; roof: number }; cab: { length: number }; next: { length: number }; more?: { length: number }[] };
  livery: Record<'body' | 'roof' | 'under' | 'doors' | 'face' | 'surround', string> & {
    steel?: string[];
    glass?: string;
    /** Where the roof's own colour starts, over the body's, and that colour. */
    roofTop?: (number | string)[];
    shapes: Shape[];
    marks: unknown[];
  };
};

/** A livery drawn shape by shape (its class's spec.json), in metres along each car and up from the rail. */
export function drawn({ model: m, livery: l }: DrawnSpec): Livery {
  const f = fracOf(m.heights.bottom, m.heights.cantrail);
  const shape = ({ points, color, car, layer, radius = 0.006 }: Shape): Swoosh => ({
    points: points.map(([x, y, sharp]): Pt => (sharp === 1 ? [x, f(y), 1] : [x, f(y)])),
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
