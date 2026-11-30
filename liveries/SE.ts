import spec395 from '../classes/395/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import type { Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec375 from '../classes/375/spec.json';
import spec376 from '../classes/376/spec.json';
import spec377 from '../classes/377/spec.json';
import spec707 from '../classes/707/spec.json';
import { cityDome, drawn, YELLOW } from './shared';
import { cabSeams, electrostarBranding, type SpecLogo } from './electrostar';
import { liveryOf } from '../classes/bremu';
import spec465 from '../classes/465/spec.json';
import spec466 from '../classes/466/spec.json';

/**
 * Southeastern on the 375 as measured (classes/375/spec.json, liveries.SE):
 * navy body, roof and face, cyan door leaves, the orange line at the
 * cantrail, a black ribbon of glazing from door to door, and the maroon
 * frame round the first bay of the car behind the cab.
 */
function southeastern375(): Livery {
  const l = spec375.liveries.SE;
  const h = spec375.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const at = (pts: number[][]): Pt[] => pts.map(([x, y, c]) => (c ? [x, f(y), 1] : [x, f(y)]) as Pt);
  const colours: Record<string, string> = { maroon: l.maroon };
  return {
    body: l.body,
    roof: l.roof,
    dome: l.dome,
    face: l.face,
    doors: l.doors,
    panel: YELLOW,
    gangway: l.gangwayDoor,
    glass: l.glass,
    ribbon: l.ribbon,
    bands: [{ lo: f(l.orangeLineY[0]), hi: f(l.orangeLineY[1]), color: l.orange }],
    swooshes: [
      ...l.shapes.map((sh): Swoosh => ({ points: at(sh.poly), color: colours[sh.colour], car: sh.car as 'cab' | 'next', ...('layer' in sh && sh.layer === 'doors' ? { layer: 'doors' as const } : {}) })),
      // The ribbon of the second car's front bay runs on forward to where its maroon begins.
      { points: [[0.8, f(h.window[0] - 0.09), 1], [0.8, f(h.window[1] + 0.09), 1], [1.8, f(h.window[1] + 0.09), 1], [1.8, f(h.window[0] - 0.09), 1]], color: l.ribbon, car: 'next' },
      ...cabSeams(1.1, h),
    ],
    branding: electrostarBranding(l.logos as SpecLogo[]),
  };
}

/**
 * Southeastern navy on the 376 as measured (classes/376/spec.json,
 * liveries.SE; the white livery is now on a minority): navy body and face,
 * light grey roof, light blue doors, a black ribbon of glazing between them,
 * the orange line at the cantrail, and on the cab car an orange ring round
 * the first saloon window and an orange head over the first door.
 */
function southeastern376(): Livery {
  const l = spec376.liveries.SE;
  const h = spec376.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const rect = (x0: number, y0: number, x1: number, y1: number): Swoosh => ({
    points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]],
    color: l.orange,
  });
  const r = l.ring;
  const head = l.doorHeads[0];
  return {
    body: l.body,
    roof: l.roof,
    face: l.face,
    doors: l.doors,
    panel: YELLOW,
    glass: l.glass,
    ribbon: l.ribbon,
    bands: [{ lo: f(l.cantrailLine.y[0]), hi: f(l.cantrailLine.y[1]), color: l.orange }],
    swooshes: [
      rect(r.panel[0][0], r.panel[0][1], r.panel[1][0], r.panel[1][1]),
      ...r.bars.map(([[x0, y0], [x1, y1]]) => rect(x0, y0, x1, y1)),
      rect(r.bottom[0][0], r.bottom[0][1], r.bottom[1][0], r.bottom[1][1]),
      { ...rect(head.x[0], head.y[0], head.x[1], head.y[1]), layer: 'doors' },
    ],
    branding: electrostarBranding(l.logos as SpecLogo[]),
  };
}

// Southeastern: navy with light blue doors; the Networkers still white
/**
 * Southeastern on the 707 as measured (classes/707/spec.json, livery):
 * navy with sky-blue doors, an orange line at the cantrail, the yellow
 * across the lower front.
 */
function southeastern707(): Livery {
  const l = spec707.model.livery;
  const h = spec707.model.heights;
  const f = drawn(fracOf(h.bottom, h.cantrail));
  return {
    // Logos and wordmarks, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    body: l.navy,
    roof: l.roof,
    roofKit: '#26282B',
    doors: l.doors,
    face: l.navy,
    panel: l.yellow,
    surround: l.black,
    glass: l.glass,
    bands: [{ lo: f(3.555), hi: f(3.58), color: l.orange }],
    swooshes: [
      cityDome(f, l.dome),
      // The grey the windows stand in, from the cab door to the car's end (707020, 707022).
      ...([['cab', 2.7, 20.1], ['next', 0.4, 19.76]] as const).map(
        ([car, a, b]): Swoosh => ({ points: [[a, f(1.92), 1], [a, f(3.03), 1], [b, f(3.03), 1], [b, f(1.92), 1]], color: l.windowBand, car }),
      ),
    ],
  };
}

/** Southeastern on the 377/5 as the 375 wears it (classes/377/spec.json for the body): navy under a light grey roof, light blue doors, a black ribbon. */
function southeastern377(): Livery {
  const l = spec375.liveries.SE;
  const h = spec377.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  return {
    body: l.body,
    roof: '#B4BABF',
    face: l.face,
    doors: l.doors,
    panel: YELLOW,
    gangway: l.gangwayDoor,
    glass: l.glass,
    ribbon: l.ribbon,
    bands: [{ lo: f(l.orangeLineY[0]), hi: f(l.orangeLineY[1]), color: l.orange }],
    // The ribbon of the second car's front bay starts at the car's end, as on the 375.
    swooshes: [
      { points: [[0.8, f(h.window[0] - 0.09), 1], [0.8, f(h.window[1] + 0.09), 1], [1.8, f(h.window[1] + 0.09), 1], [1.8, f(h.window[0] - 0.09), 1]], color: l.ribbon, car: 'next' },
      ...cabSeams(0.9, h),
      // The handle box on the cab's side.
      { points: [[0.535, f(1.28), 1], [0.535, f(1.58), 1], [0.705, f(1.58), 1], [0.705, f(1.28), 1]], color: '#1B2447', radius: 0.01 },
    ],
    branding: [
      { logo: 'SE-wordmark', at: [10.2, 1.66], height: 0.21 },
      { logo: 'SE-wordmark', at: [10.0, 1.66], height: 0.21, car: 'next' },
    ],
  };
}

/**
 * The Networkers as measured (classes/465, 466 spec.json, liveries.SE),
 * still the older white: the navy foot breaks up towards the cab in nine
 * rows of dots, each row's dots growing into the navy over 1.75 m and
 * starting 0.166 m further forward than the row above (465035).
 */
function networker(code: '465' | '466'): Livery {
  const spec = { 465: spec465, 466: spec466 }[code];
  const l = liveryOf(spec, 'SE');
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const color = '#1A2036';
  const marks: Swoosh[] = [
    {
      points: [],
      color,
      discs: Array.from({ length: 9 }, (_, i) => i).flatMap((i) =>
        Array.from({ length: 31 }, (_, j) => j * 0.0575).map((x) => [2.93 - 0.166 * i + x, f(1.535 - 0.0465 * i), 0.01 + 0.0225 * (x / 1.75) ** 0.6] as const),
      ),
    },
  ];
  return { ...l, swooshes: [...marks, ...(l.swooshes ?? []).map((w) => (w.color === '#171822' ? { ...w, color } : w))] };
}

export const SE: Record<string, Livery> = {
  // The 395 as measured (classes/395/spec.json, liveries.SE): the 2026 scheme.
  '395': liveryFromSpec(spec395 as unknown as DmuSpec, 'SE'),
  '377': southeastern377(),
  '707': southeastern707(),
  '375': southeastern375(),
  '376': southeastern376(),
  // The Networkers as measured (classes/465, 466 spec.json, liveries.SE): still the older white.
  '465': networker('465'),
  '466': networker('466'),
};
