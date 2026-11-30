import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec158 from '../classes/158/spec.json';
import spec170 from '../classes/170/spec.json';
import spec156 from '../classes/156/spec.json';
import spec150 from '../classes/150/spec.json';
import spec155 from '../classes/155/spec.json';
import spec333 from '../classes/333/spec.json';
import { liveryOf } from '../classes/bremu';
import spec319 from '../classes/319/spec.json';
import spec769 from '../classes/769/spec.json';
import spec195 from '../classes/195/spec.json';
import spec331 from '../classes/331/spec.json';
import { fracOf } from '../model/spec';
import type { Pt } from '../model/types';
import spec323 from '../classes/323/spec.json';
import { soleSeam } from './shared';

// Northern: white, the cab end in a dusky purple
/**
 * Northern on the Civity (195, 331) as measured (classes/331/spec.json,
 * livery; one diagram for both): white, the cab end blue back to a curved
 * edge with a black panel from its side window to behind the cab door,
 * blue doors with yellow marks by the joint, the face yellow round its
 * black screen frame under a grey dome.
 */
function northernCivity(spec: typeof spec331 | typeof spec195): Livery {
  const l = spec.model.livery;
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const edge = l.cabBlue.map(([x, y]) => [x, f(y)] as Pt);
  return {
    body: l.white,
    roof: l.roof,
    dome: l.dome,
    chin: l.chin,
    under: l.under,
    doors: l.blue,
    face: l.blue,
    panel: l.yellow,
    surround: l.band,
    bands: [{ lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: l.orange }, ...soleSeam(l.sole, f)],
    // The Northern logo and the three roundels, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    swooshes: [
      { points: [[-2, f(l.sole.seam[1]), 1], [-2, 1.3, 1], [edge[0][0], 1.3, 1], ...edge, [edge[edge.length - 1][0] - 0.2, f(l.sole.seam[1]), 1]], color: l.blue },
      { points: l.cabPanel.map(([x, y]) => [x, f(y), 1] as Pt), color: l.panel, radius: 0.03 },
      // The cab's foot: blue down to the bumper box that runs back from the corner to the seam.
      { points: [[-2, f(0.2), 1], [-2, f(1.2), 1], [1.66, f(1.2), 1], [1.66, f(0.2), 1]], color: l.blue },
      { points: [[-2, f(0.2), 1], [-2, f(1.31), 1], [0.2, f(1.31), 1], [0.5, f(1.19)], [0.8, f(1.08)], [1.1, f(1.03)], [1.66, f(1.05), 1], [1.66, f(0.2), 1]], color: l.bumper },
      // The yellow tapers back under the orange line to the seam.
      { points: [[0.95, f(3.27), 1], [1.05, f(3.305)], [1.2, f(3.345)], [1.62, f(3.385), 1], [1.62, f(3.41), 1], [1.2, f(3.44)], [1.05, f(3.455), 1], [0.95, f(3.4), 1]], color: l.yellow, layer: 'doors' },
    ],
  };
}

/**
 * Northern's 323s as measured (classes/323/spec.json, liveryNT): white,
 * the cab end navy back to an edge curving down and forward ahead of the
 * first doors, navy doors with yellow marks by the joint, the face's
 * yellow carried round the corner under a grey dome.
 */
function northern323(): Livery {
  const l = spec323.liveryNT;
  const h = spec323.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const top = spec323.model.face.valanceTop;
  const edge = l.cabEnd.map(([x, y]) => [x, f(y)] as Pt);
  const line = spec323.model.livery.orangeLine;
  return {
    body: l.white,
    roof: l.roof,
    dome: l.dome,
    doors: l.navy,
    doorStripes: Array.from({ length: 11 }, (_, k) => ({ from: 0.03, to: 0.08, lo: 2.27 + k * 0.05, hi: 2.3 + k * 0.05, color: l.doorMark })),
    face: l.dome,
    panel: l.yellow,
    bands: [{ lo: f(line[0]), hi: f(line[1]), color: l.orange }],
    branding: l.branding as unknown as Livery['branding'],
    swooshes: [
      // The sole bar, slate in every livery (323214).
      ...(['cab', 'next'] as const).map((car) => {
        const [lo, hi] = spec323.model.livery.solebar.map(f);
        const from = car === 'cab' ? 1.0 : -2;
        return { points: [[from, lo, 1], [from, hi, 1], [25, hi, 1], [25, lo, 1]] as Pt[], color: '#5B5E63', car };
      }),
      { points: [[-2, f(0.9), 1], [-2, f(3.38), 1], [edge[0][0], f(3.38), 1], ...edge.slice(1, -1), [edge[edge.length - 1][0], f(0.95), 1]], color: l.navy, layer: 'under' },
      { points: l.corner.map(([x, y], k) => (k < 3 || k === 6 ? [x, f(y), 1] : [x, f(y)]) as Pt), color: l.yellow, layer: 'under' },
      { points: [[-2, f(-0.2), 1], [-2, f(top), 1], [0.42, f(top), 1], [0.62, f(h.bottom), 1], [2.0, f(h.bottom), 1], [2.0, f(-0.2), 1]], color: l.valance, layer: 'under', radius: 0.05 },
    ],
  };
}

export const NT: Record<string, Livery> = {
  // The 155 as measured (classes/155/spec.json, liveries.NT).
  '155': liveryFromSpec(spec155 as unknown as DmuSpec, 'NT'),
  // The 150 as measured (classes/150/spec.json, liveries.NT).
  '150': liveryFromSpec(spec150 as unknown as DmuSpec, 'NT'),
  // The 156 as measured (classes/156/spec.json, liveries.NT).
  '156': liveryFromSpec(spec156 as unknown as DmuSpec, 'NT'),
  // The 170 as measured (classes/170/spec.json, liveries.NT).
  '170': liveryFromSpec(spec170 as unknown as DmuSpec, 'NT'),
  // The 158 as measured (classes/158/spec.json, liveries.NT).
  '158': liveryFromSpec(spec158 as unknown as DmuSpec, 'NT'),
  '323': northern323(),

  // The 333 as measured (classes/333/spec.json, liveries.NT).
  '333': liveryFromSpec(spec333 as unknown as DmuSpec, 'NT'),

  '195': northernCivity(spec195),
  '331': northernCivity(spec331),
  // The 319 as measured (classes/319/spec.json, liveries.NT).
  '319': liveryOf(spec319, 'NT'),
  // The 769 as measured (classes/769/spec.json, liveries.NT).
  '769': liveryOf(spec769, 'NT'),
};
