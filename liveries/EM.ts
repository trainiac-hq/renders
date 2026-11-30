import spec810 from '../classes/810/spec.json';
import type { Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec360 from '../classes/360/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec158 from '../classes/158/spec.json';
import spec170 from '../classes/170/spec.json';
import { liveryOf } from '../classes/bremu';
import spec222 from '../classes/222/spec.json';
import { drawn } from './shared';

/** A line this wide along a path, as a shape. */
function stroke(path: [number, number][], w: number): [number, number][] {
  const side = (s: 1 | -1) =>
    path.map(([x, y], i): [number, number] => {
      const [a, b] = [path[Math.max(0, i - 1)], path[Math.min(path.length - 1, i + 1)]];
      const d = Math.hypot(b[0] - a[0], b[1] - a[1]);
      return [x - ((b[1] - a[1]) / d) * s * (w / 2), y + ((b[0] - a[0]) / d) * s * (w / 2)];
    });
  return [...side(1), ...side(-1).reverse()];
}

/**
 * EMR Connect on the 360 as photographed (classes/360/spec.json, livery):
 * purple with blue-grey doors, one thin line that opens into a lens
 * between the cab and the second doors, white and gold lines sweeping
 * over the car ends, yellow up the front's corners round the black screens.
 */
function emr360(): Livery {
  const l = spec360.model.livery;
  const h = spec360.model.heights;
  const f = drawn(fracOf(h.bottom, h.cantrail));
  const n = l.lens;
  const end = spec360.model.cab.length;
  const line = (path: [number, number][], color: string, car: 'cab' | 'next' = 'cab', w = n.w): Swoosh => ({ points: stroke(path, w).map(([x, y]) => [x, f(y), 1] as Pt), color, car, layer: 'under' });
  const [t0, t1] = n.tip;
  const [f0, f1] = n.full;
  // An S from the tip to the lens's full height.
  const opening = (x0: number, x1: number, y: number): [number, number][] =>
    Array.from({ length: 13 }, (_, i) => {
      const t = i / 12;
      return [x0 + (x1 - x0) * t, n.y + (y - n.y) * (3 * t * t - 2 * t * t * t)];
    });
  const lens = [n.hi, n.lo].map((y) => line([[n.from, n.y], ...opening(t0, f0, y), ...opening(t1, f1, y).reverse(), [end + 0.4, n.y]], l.line));
  const nextLens = [n.hi, n.lo].map((y) => line([[-0.5, n.y], ...opening(2.94, 4.87, y), ...opening(17.4, 15.47, y).reverse(), [20.4, n.y]], l.line, 'next'));
  // The bundles at the car ends, as 360109 has them side on: five stripes in the doors' blue-grey falling over the joint, four gold lines under them on this car and over them on the next.
  const nextStripes: [number, number][][] = [
    [[-0.6, 2.78], [-0.14, 2.505], [0.145, 2.315], [0.45, 2.085], [0.72, 1.845], [0.955, 1.58], [1.2, 1.25], [1.35, 0.8]],
    [[-0.6, 2.56], [-0.14, 2.29], [0.22, 2.02], [0.45, 1.81], [0.685, 1.58], [0.97, 1.23], [1.1, 0.8]],
    [[-0.6, 2.36], [-0.12, 2.035], [0.12, 1.84], [0.39, 1.585], [0.72, 1.22], [0.86, 0.8]],
    [[-0.6, 2.15], [-0.1, 1.795], [0.125, 1.59], [0.3, 1.42], [0.55, 1.19], [0.685, 0.8]],
    [[-0.6, 1.98], [-0.07, 1.6], [0.14, 1.4], [0.33, 1.18], [0.45, 0.8]],
  ];
  const ends = [
    ...[0, 1, 2, 3, 4].map((k) =>
      line([[18.95, 3.45], [19.1, 3.12], [19.235, 2.88], [19.4, 2.63], [19.595, 2.39], [19.8, 2.14], [20.02, 1.87], [20.25, 1.6]].map(([x, y]): [number, number] => [x + 0.195 * k, y]), l.doors, 'cab', 0.1),
    ),
    ...nextStripes.map((s) => line(s, l.doors, 'next', 0.11)),
  ];
  const gold = [
    ...([[19.63, 2.15, 19.06], [19.75, 2.02, 19.26], [19.87, 1.88, 19.48], [20.0, 1.73, 19.7]] as const).map(([x1, y1, x0]) => line([[x0, 1.0], [x0 + (x1 - x0) * 0.42, 1.0 + (y1 - 1.0) * 0.5], [x1, y1]], l.gold)),
    ...([[0.11, -0.15, 2.72], [0.33, 0.07, 2.61], [0.54, 0.27, 2.47], [0.8, 0.47, 2.34]] as const).map(([x1, x0, y0]) => line([[x0, y0], [x0 + (x1 - x0) * 0.68, (y0 + 3.43) / 2], [x1, 3.43]], l.gold, 'next')),
  ];
  return {
    // Logos and wordmarks, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    numbers: l.numbers as unknown as Livery['numbers'],
    body: l.body,
    roof: l.roof,
    roofKit: '#7F8891',
    dome: l.dome,
    chin: '#3A3B3E',
    doors: l.doors,
    face: l.roof,
    panel: l.yellow,
    surround: l.black,
    glass: l.glass,
    under: l.under,
    bands: [{ lo: f(3.385), hi: f(3.415), color: l.orange }],
    swooshes: [...lens, ...nextLens, ...ends, ...gold],
  };
}

// East Midlands Railway
export const EM: Record<string, Livery> = {
  '360': emr360(),
  // The 170 as measured (classes/170/spec.json, liveries.EM).
  '170': liveryFromSpec(spec170 as unknown as DmuSpec, 'EM'),
  // The 158 as measured (classes/158/spec.json, liveries.EM).
  '158': liveryFromSpec(spec158 as unknown as DmuSpec, 'EM'),
  // The 810 as measured (classes/810/spec.json, liveries.EM).
  '810': liveryFromSpec(spec810 as unknown as DmuSpec, 'EM'),
  // The 222 as measured (classes/222/spec.json, liveries.EM).
  '222': liveryOf(spec222, 'EM'),
};
