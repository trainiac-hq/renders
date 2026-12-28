import spec800 from '../classes/800/at300.json';
import type { Livery, Pt, Swoosh } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import { liveryOf } from '../classes/bremu';
import { numbered } from './shared';
import { fracOf } from '../model/spec';

// Avanti West Coast: dark slate, a yellow nose
import spec390 from '../classes/390/spec.json';
import spec221 from '../classes/221/spec.json';

/**
 * Avanti on the 390 as measured (classes/390/spec.json, liveries.VT): teal
 * cab, then near-navy on slants with a teal triangle over it and an orange
 * one at its foot, then white to the end of the car, teal doors, a black
 * ribbon of glazing; the next car white first.
 */
function avanti390(): Livery {
  const l = spec390.liveries.VT;
  const h = spec390.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const colour = l as unknown as Record<string, string>;
  const shapes = (car: 'cab' | 'next') =>
    l.shapes[car].map((s): Swoosh => ({ points: s.pts.map(([x, y]) => [x, f(y), 1] as Pt), color: colour[s.colour], car, layer: 'under', radius: 0.02 }));
  const over = (pts: [number, number][], color: string, car: 'cab' | 'next' = 'cab'): Swoosh => ({ points: pts.map(([x, y]) => [x, f(y), 1] as Pt), color, car, layer: 'doors', radius: 0.01 });
  const [, line] = l.lineY;
  const gutter = 3.21;
  const along = (a: number, b: number, color: string, car: 'cab' | 'next' = 'cab') => over([[a, line], [a, gutter], [b, gutter], [b, line]], color, car);
  // The doors at the coupled ends, a darker teal, and the dark ends beyond their white edge (390156, 390141).
  const end = (door: { x: number; w: number; span: number[] }, from: number, to: number, car: 'cab' | 'next') => {
    const [a, b] = [door.x - door.w / 2, door.x + door.w / 2];
    const edge = car === 'cab' ? from - 0.04 : to;
    return [
      over([[a, door.span[0]], [a, door.span[1]], [b, door.span[1]], [b, door.span[0]]], '#233B48', car),
      over([[from, 1.05], [from, 3.0], [to, 3.0], [to, 1.05]], '#34363A', car),
      over([[edge, 1.05], [edge, 3.0], [edge + 0.04, 3.0], [edge + 0.04, 1.05]], l.white, car),
    ];
  };
  return {
    body: l.body,
    roof: l.roof,
    dome: l.dome,
    domeFrom: h.cantrail,
    doors: l.body,
    panel: l.yellow,
    surround: l.surround,
    under: l.under,
    ribbon: l.ribbon,
    ribbonEdge: { margin: 0.035, radius: 0.18 },
    bands: [{ lo: f(l.lineY[0]), hi: f(l.lineY[1]), color: l.line }],
    swooshes: [
      ...shapes('cab'),
      ...shapes('next'),
      // The side's colours go on over the line to the gutter.
      over([[2.3, line], [2.8, 3.12], [3.2, gutter], [7.9, gutter], [7.9, line]], l.body),
      along(7.9, 18.0, l.dark),
      over([[18.0, line], [18.0, gutter], [21.2, gutter], [20.93, line]], l.body),
      over([[20.93, line], [21.2, gutter], [25.2, gutter], [25.2, line]], l.white),
      along(-0.4, 25, l.white, 'next'),
      // The fairing behind the dome is the dome's grey.
      over([[3.2, gutter], [3.2, 3.65], [6.1, 3.65], [6.1, gutter]], l.dome),
      // The shroud under the nose, and the dark quarter behind it.
      over([[-0.5, 0.2], [-0.5, 0.6], [1.26, 0.68], [2.12, 0.95], [2.44, 1.03], [3.2, 1.03], [3.2, 0.2]], '#33302E'),
      ...end(spec390.model.cab.doors[1], 24.25, 25.2, 'cab'),
      ...end(spec390.model.next.doors[0], -0.4, 0.13, 'next'),
    ],
    branding: l.branding as unknown as Livery['branding'],
    numbers: l.numbers as unknown as Livery['numbers'],
  };
}

export const VT: Record<string, Livery> = {
  // The 221 as measured (classes/221/spec.json, liveries.VT), as it ran until December 2024.
  '221': liveryOf(spec221, 'VT'),
  // The Everos as measured on the 800's body (classes/800/at300.json, liveries.VT).
  '805': liveryFromSpec(spec800 as unknown as DmuSpec, 'VT'),
  '807': numbered(liveryFromSpec(spec800 as unknown as DmuSpec, 'VT'), '807 003'),
  voyager: {
    body: '#3A4146',
    roof: '#2E3336',
    windowBand: '#1A1A1A',
    doors: '#1E5266',
    panel: '#F2C200',
  },
  '390': avanti390(),
};
