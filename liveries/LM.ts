import spec139 from '../classes/139/spec.json';
import type { Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec323 from '../classes/323/spec.json';
import spec350 from '../classes/350/spec.json';
import spec730 from '../classes/730/spec.json';
import spec196 from '../classes/196/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec150 from '../classes/150/spec.json';
import specGeneric from '../classes/generic/spec.json';
import spec170 from '../classes/170/spec.json';
import spec172 from '../classes/172/spec.json';
import { soleSeam } from './shared';

/**
 * West Midlands Railway on the 323 as measured (classes/323/spec.json,
 * livery): a silver body with a dark panel round the saloon windows; the
 * cab end in WMR gold back to a band of silver shards with gold diamonds
 * ahead of the first door; gold doors; the yellow face wrapping a little
 * onto the side; a dark slate valance; an orange line at the cantrail.
 * (London Midland's grey, green and black is not used: West Midlands
 * Trains took over in December 2017.)
 */
function wmr323(): Livery {
  const l = spec323.model.livery;
  const h = spec323.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  // The shards' edges and diamonds are drawn with sharp points.
  const sharp = (pts: number[][]): Pt[] => pts.map(([x, y]) => [x, f(y), 1] as Pt);
  const top = 1.3;
  const zone = l.shardZone;
  const rect = (x0: number, y0: number, x1: number, y1: number, color: string, car: 'cab' | 'next' = 'cab', layer?: 'under'): Swoosh => ({
    points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]],
    color,
    car,
    ...(layer ? { layer } : {}),
  });
  const length = spec323.model.cab.length;
  // A slate panel round each bay of windows, its corners round, silver between it and the doors (323214).
  const bays = (car: 'cab' | 'next'): Swoosh[] => {
    const { doors, windows } = spec323.model[car];
    const between = doors.map((d) => d.x).concat(99);
    return between.flatMap((to, i): Swoosh[] => {
      if (car === 'cab' && i < 2) return [];
      const own = windows.filter(([a]) => a < to && a > (i === 0 ? -1 : between[i - 1]));
      return own.length ? [{ ...rect(own[0][0] - 0.05, l.panelBand[0] - 0.1, own[own.length - 1][1] + 0.05, l.panelBand[1] - 0.04, l.panel, car, 'under'), radius: 0.1 }] : [];
    });
  };
  return {
    body: l.silver,
    roof: l.roof,
    dome: l.roof,
    doors: l.doors,
    face: l.roof,
    branding: [
      { logo: 'LM-oneline', at: [10.5, 1.71], height: 0.28 },
      { logo: 'LM-oneline', at: [10.3, 1.71], height: 0.28, car: 'next' },
    ],
    panel: l.face,
    glass: l.glass,
    swooshes: [
      // The cab end's gold, its back edge the shards' zigzag.
      { points: [[-2, -0.4, 1], [-2, top, 1], [zone[0][0], top, 1], ...sharp(zone), [zone[zone.length - 1][0], -0.4, 1]], color: l.gold, layer: 'under', radius: 0.02 },
      { points: [[zone[0][0], top, 1], ...sharp(zone), [zone[zone.length - 1][0], -0.4, 1], [l.shardRight, -0.4, 1], [l.shardRight, top, 1]], color: l.shard, layer: 'under', radius: 0.02 },
      ...l.diamonds.map((d): Swoosh => ({ points: sharp(d), color: l.gold, layer: 'under', radius: 0.015 })),
      ...bays('cab'),
      ...bays('next'),
      // The yellow face wraps onto the side; the valance runs back under the cab.
      rect(-2, 0.2, spec323.model.face.wrap, l.orangeLine[0], l.face, 'cab', 'under'),
      // Round the corner at the face's own height (Face shape `wraps`), dropping to the skirt about a metre back (323210: the slate band runs on round the corner before falling to the solebar).
      { points: [[-2, f(-0.2), 1], [-2, f(spec323.model.face.valanceTop), 1], [1.0, f(spec323.model.face.valanceTop), 1], [1.4, f(h.bottom), 1], [2.0, f(h.bottom), 1], [2.0, f(-0.2), 1]], color: l.valance, car: 'cab', layer: 'under', radius: 0.1 },
      ...(['cab', 'next'] as const).map((car) => rect(-2, l.orangeLine[0], length + 2, l.orangeLine[1], l.orange, car)),
      // The sole bar, slate in every livery (323214).
      ...(['cab', 'next'] as const).map((car) => rect(car === 'cab' ? 1.4 : -2, l.solebar[0], length + 2, l.solebar[1], '#5B5E63', car)),
    ],
  };
}

// West Midlands Trains: WMR gold or purple-and-orange, LNR green
/**
 * London Northwestern on the 350 as measured (classes/350/spec.json,
 * livery): a grey body; the cab end, the doors and the car ends in LNR
 * green; green and pale-green stripes leaning back across the side;
 * black bands round the windows; an orange line at the cantrail. The
 * shapes are traced from the diagram, in metres along each car.
 */
function lnr350(): Livery {
  const l = spec350.model.livery;
  const h = spec350.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const colour = { darkGreen: l.darkGreen, green: l.green, pale: l.pale, black: l.black, body: l.body } as Record<string, string>;
  const shapes = (car: 'cab' | 'next') =>
    l.shapes[car].map((s): Swoosh => ({ points: s.pts.map(([x, y]) => [x, f(y), 1] as Pt), color: colour[s.colour], car, radius: 0.02, ...('layer' in s ? { layer: s.layer as Swoosh['layer'] } : {}) }));
  return {
    body: l.body,
    roof: l.roof,
    doors: l.darkGreen,
    face: l.faceUpper,
    dome: l.faceUpper,
    chin: l.black,
    panel: l.darkGreen,
    gangway: l.yellow,
    surround: l.black,
    glass: l.glass,
    // The LNR W, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    bands: [{ lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: l.orange }],
    swooshes: [...shapes('cab'), ...shapes('next')],
  };
}

/** West Midlands Railway's palette: the plum, the 730s' and 196s' orange, the 172s' yellower one (medians over twelve photographs). */
const WMR = { plum: '#5E2A4D', orange: '#EF7B2E', gold: '#EC962E', band: '#17181B', gangway: '#151618', roof: '#7C838A' };

type Frac = (y: number) => number;

/** The orange's zigzag edge up a side: its corners' heights, peaks every `pitch` metres from `peak`. */
const zigzagSteps = (peak = 1.1, pitch = 0.65) => Array.from({ length: 15 }, (_, k) => [peak + ((k - 4) * pitch) / 2, k % 2 === 0] as const);

/** Orange from `far` to a zigzag edge with its peaks at `peak` and its valleys at `valley` (metres along). */
const zigzag = (f: Frac, far: number, peak: number, valley: number, car: 'cab' | 'next'): Swoosh => {
  const steps = zigzagSteps();
  return {
    points: [[far, f(steps[0][0]), 1], ...steps.map(([y, top]): Pt => [top ? peak : valley, f(y), 1]), [far, f(steps[steps.length - 1][0]), 1]],
    color: WMR.orange,
    car,
    radius: 0.01,
  };
};

/** The column of small orange diamonds beyond that edge. */
const diamonds = (f: Frac, x: number, car: 'cab' | 'next', w = 0.11, h = 0.16): Swoosh[] =>
  zigzagSteps()
    .filter(([, top]) => top)
    .map(([y]) => ({ points: [[x - w, f(y), 1], [x, f(y + h), 1], [x + w, f(y), 1], [x, f(y - h), 1]], color: WMR.orange, car, radius: 0.01 }));

/** The edges of a car: orange back to the zigzag and the diamonds beyond it. */
type Ends = { peak: number; valley: number; diamonds: number[] };
const ends = (f: Frac, o: { cab: Ends; rear: Ends; next: Ends }, length: number): Swoosh[] => [
  zigzag(f, -2, o.cab.peak, o.cab.valley, 'cab'),
  ...o.cab.diamonds.flatMap((x) => diamonds(f, x, 'cab')),
  zigzag(f, length + 1, o.rear.peak, o.rear.valley, 'cab'),
  ...o.rear.diamonds.flatMap((x) => diamonds(f, x, 'cab')),
  zigzag(f, -1, o.next.peak, o.next.valley, 'next'),
  ...o.next.diamonds.flatMap((x) => diamonds(f, x, 'next')),
];

/**
 * Orange to a traced edge, and the diamonds beyond it, as traced behind a
 * cab: the far end's are those turned round, the next car's moved along.
 */
type Lattice = { edge: number[][]; diamonds: number[][][]; rear: number; next: number };
const lattice = (f: Frac, l: Lattice, length: number, cantrail: number, color: string = WMR.orange, foot = 0.9): Swoosh[] => {
  // Over the cab's dome too, but not over the roof at the other ends.
  const orange = (along: (x: number) => number, far: number, car: 'cab' | 'next', top = cantrail): Swoosh[] => [
    { points: [[far, f(top), 1], ...l.edge.map(([x, y]): Pt => [along(x), f(Math.max(foot, Math.min(y, top))), 1]), [far, f(foot), 1]], color, car, radius: 0.01, layer: 'under' },
    ...l.diamonds.map((d): Swoosh => ({ points: d.map(([x, y]): Pt => [along(x), f(y), 1]), color, car, radius: 0.01, layer: 'under' })),
  ];
  return [...orange((x) => x, -2, 'cab', 3.45), ...orange((x) => l.rear - x, length + 1, 'cab'), ...orange((x) => x + l.next, -1, 'next')];
};

/**
 * West Midlands Railway on the 730/0 as measured (classes/730/spec.json,
 * livery; the green 730/2 is recorded there as liveryLNR): plum with black
 * glazing from door to door, the cab and the car ends orange to a zigzag
 * edge with a row of small diamonds beyond it, orange doors, the diamonds
 * emblem by the cab and the wordmark between the doors.
 */
function wmr730(): Livery {
  const l = spec730.model.livery;
  const h = spec730.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const band = ([a, b]: number[], car: 'cab' | 'next'): Swoosh => ({
    points: [[a, f(l.bandY[0]), 1], [a, f(l.bandY[1]), 1], [b, f(l.bandY[1]), 1], [b, f(l.bandY[0]), 1]],
    color: WMR.band,
    car,
    radius: 0.05,
  });
  const { cab, next } = l;
  // Orange to an edge, and diamonds in two oranges thinning out beyond it: traced at the cab, the car ends' the same turned or moved along.
  const scattered = (along: (x: number) => number, far: number, car: 'cab' | 'next'): Swoosh[] => [
    { points: [[far, f(h.cantrail), 1], ...cab.orangeTo.map(([x, y]): Pt => [along(x), f(y), 1]), [far, f(1.1), 1]], color: WMR.orange, car, radius: 0.01 },
    ...cab.diamondsAt.map((d): Swoosh => ({ points: d.pts.map(([x, y]): Pt => [along(x), f(y), 1]), color: d.color, car, radius: 0.01 })),
  ];
  return {
    body: WMR.plum,
    roof: WMR.roof,
    under: l.under,
    // The skirt under the cab is orange too.
    chin: WMR.orange,
    dome: WMR.orange,
    doors: WMR.orange,
    face: WMR.orange,
    panel: 'none',
    surround: WMR.band,
    gangway: WMR.gangway,
    branding: l.branding as unknown as Livery['branding'],
    numbers: l.numbers as unknown as Livery['numbers'],
    swooshes: [
      ...scattered((x) => x, -2, 'cab'),
      ...scattered((x) => cab.rear - (x - cab.orangeTo[0][0]), spec730.model.cab.length + 1, 'cab'),
      ...scattered((x) => next.front + (x - cab.orangeTo[0][0]), -1, 'next'),
      // The dome's orange goes back to the cab door's seam.
      { points: [[0.6, f(3.28), 1], [l.domeTo[0], f(3.28), 1], [l.domeTo[1], f(3.8), 1], [0.6, f(3.8), 1]], color: WMR.orange, layer: 'doors' },
      ...cab.band.map((b) => band(b, 'cab')),
      ...next.band.map((b) => band(b, 'next')),
    ],
  };
}

/** West Midlands Railway on the 172 (classes/172/spec.json, liveries.LM): a slate band from door to door, the accessible door blue. */
function wmr172(): Livery {
  const spec = spec172 as unknown as DmuSpec;
  const l = spec172.liveries.LM;
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const box = ([a, b]: number[], [lo, hi]: number[], color: string, car: 'cab' | 'next', over: Partial<Swoosh> = {}): Swoosh => ({
    points: [[a, f(lo), 1], [a, f(hi), 1], [b, f(hi), 1], [b, f(lo), 1]],
    color,
    car,
    radius: 0.04,
    ...over,
  });
  return {
    ...liveryFromSpec(spec, 'LM'),
    body: WMR.plum,
    roof: '#9A9FA4',
    dome: WMR.gold,
    doors: WMR.gold,
    face: WMR.gold,
    panel: WMR.gold,
    chin: '#3A3B3E',
    bands: [{ lo: f(l.line.y[0]), hi: f(l.line.y[1]), color: l.line.color }],
    branding: [
      { logo: 'LM-oneline', at: [11.65, 1.65], height: 0.27 },
      { logo: 'LM-oneline', at: [11.0, 1.65], height: 0.27, car: 'next' },
      { logo: 'LM-mark', at: [0.86, 2.33], height: 0.3, color: '#F2F2F2' },
    ],
    swooshes: [
      ...lattice(f, l.lattice, spec.model.cab.length, h.cantrail, WMR.gold, h.bottom),
      ...l.band.cab.map((x) => box(x, l.band.y, l.band.color, 'cab')),
      ...l.band.next.map((x) => box(x, l.band.y, l.band.color, 'next')),
      box(l.accessible.x, l.accessible.y, l.accessible.color, 'next', { layer: 'doors', radius: 0.01 }),
      box(l.accessible.strip, [l.accessible.y[1], l.accessible.top], l.accessible.color, 'next', { layer: 'doors', radius: 0.01 }),
    ],
  };
}

/**
 * West Midlands Railway on the 196 (classes/196/spec.json, livery): the
 * 730's scheme, its glazing a black ribbon in each bay.
 */
function wmr196(): Livery {
  const l = spec196.model.livery;
  const h = spec196.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  return {
    body: WMR.plum,
    roof: l.roof,
    dome: l.dome,
    chin: l.chin,
    under: l.under,
    doors: WMR.orange,
    face: WMR.orange,
    panel: 'none',
    surround: l.band,
    gangway: '#1E1F21',
    ribbon: WMR.band,
    bands: [{ lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: l.lineColour }, ...soleSeam(l.sole, f)],
    branding: l.branding as unknown as Livery['branding'],
    swooshes: [
      ...lattice(f, l.lattice, spec196.model.cab.length, h.cantrail),
      // The cab's skirt is dark, the orange a narrow triangle at its front corner (196002, 196111).
      { points: [[-0.5, f(0.3), 1], [-0.5, f(1.13), 1], [1.6, f(1.13), 1], [1.6, f(0.3), 1]], color: l.chin },
      { points: [[-0.5, f(1.13), 1], [1.45, f(1.13), 1], [1.1, f(1.12)], [0.75, f(1.07)], [0.45, f(0.95)], [0.35, f(0.8)], [0.28, f(0.3), 1], [-0.5, f(0.3), 1]], color: WMR.orange },
    ],
  };
}

/** The stand-in in West Midlands Railway's colours (classes/generic/spec.json). */
function wmrStandIn(): Livery {
  const spec = specGeneric as unknown as DmuSpec;
  const h = spec.model.heights;
  return {
    ...liveryFromSpec(spec, 'LM'),
    panel: 'none',
    swooshes: ends(
      fracOf(h.bottom, h.cantrail),
      { cab: { peak: 4.6, valley: 4.2, diamonds: [4.95, 5.3] }, rear: { peak: 20.4, valley: 20.8, diamonds: [20.05, 19.7] }, next: { peak: 2.0, valley: 1.6, diamonds: [2.35, 2.7] } },
      spec.model.cab.length,
    ),
  };
}

export const LM: Record<string, Livery> = {
  // The 139 as measured (classes/139/spec.json, liveries.LM).
  '139': liveryFromSpec(spec139 as unknown as DmuSpec, 'LM'),
  default: wmrStandIn(),
  // The 170 in the 323's silver and orange (classes/170/spec.json, liveries.LM).
  '170': liveryFromSpec(spec170 as unknown as DmuSpec, 'LM'),
  // The 172 as measured (classes/172/spec.json, liveries.LM).
  '172': wmr172(),
  // The 150 as measured (classes/150/spec.json, liveries.LM).
  '150': liveryFromSpec(spec150 as unknown as DmuSpec, 'LM'),
  '323': wmr323(),
  '730': wmr730(),
  '196': wmr196(),
  // London Northwestern: dark green all over, only the gangway door yellow.
  '350': lnr350(),
};
