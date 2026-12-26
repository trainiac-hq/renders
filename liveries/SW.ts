import spec458 from '../classes/458/spec.json';
import type { Livery, Pt, Swoosh } from '../model/types';
import { climb, frontOf } from '../model/curve';
import { fracOf } from '../model/spec';
import spec444 from '../classes/444/spec.json';
import spec450 from '../classes/450/spec.json';
import spec701 from '../classes/701/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec158 from '../classes/158/spec.json';
import spec159 from '../classes/159/spec.json';
import { liveryOf } from '../classes/bremu';
import spec455 from '../classes/455/spec.json';
import spec456 from '../classes/456/spec.json';

type DesiroSpec = typeof spec450 | typeof spec444;

/** The Desiro's face and the moulding round it, beside the navy of its sides (450028, 450031, 444010). */
const CHARCOAL = '#2D2E33';

/**
 * SWR's painted livery on a Desiro, as measured (classes/<code>/spec.json,
 * livery): white with a navy lower band over a yellow line along the
 * bottom; the cab car navy back to a straight diagonal leaning back,
 * rounded where it meets the white roof; the warning yellow wrapping the
 * cab corner as a crescent; first class marked by a yellow line at the
 * cantrail running into an outline over the top of its door; that door
 * pale grey, every other door navy, all with a sky-blue band on top.
 */
export function swrDesiro(spec: DesiroSpec): Livery {
  const l = spec.model.livery;
  const h = spec.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const box = (x0: number, y0: number, x1: number, y1: number, color: string, car: 'cab' | 'next' = 'cab'): Swoosh => ({
    points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]],
    color,
    car,
  });
  const [[xt, yt], [xb, yb]] = l.diagonal;
  const along = (y: number) => xb + ((y - yb) * (xt - xb)) / (yt - yb);
  const top = h.cantrail;
  const r = l.diagonalRadius;
  // Where the navy runs on over the cantrail, the diagonal is rounded up there instead.
  const onRoof = 'navyOverCantrail' in l;
  const navy: Pt[] = [
    [-2, f(l.bottomLine[1]), 1],
    [-2, f(top), 1],
    ...(onRoof
      ? [[along(top), f(top), 1] as Pt]
      : [[along(top) - r, f(top)] as Pt, [along(top - r * 0.3) - r * 0.25, f(top - r * 0.12)] as Pt, [along(top - r * 0.4), f(top - r * 0.4)] as Pt]),
    [along(l.bottomLine[1]), f(l.bottomLine[1]), 1],
  ];
  // The crescent is the yellow's side half. On the cab corner the face's
  // own strip is the yellow (the renderer blends the front and side views
  // there, so only one may draw it), so the crescent starts where the
  // corner has turned to face sideways: 0.9 of the setback behind the
  // nose's front at each height, as the shell builds it.
  const profile = spec.model.nose.profile as unknown as Pt[];
  const sampled = climb(profile, 64);
  const ys = sampled.map((p) => p[1]);
  const [pLo, pHi] = [Math.min(...ys), Math.max(...ys)];
  const noseAt = frontOf(sampled, profile[profile.length - 1][0]);
  const noseFront = (y: number) => noseAt(Math.min(pHi - 1e-4, Math.max(pLo + 1e-4, y)));
  const setback = Math.max(...spec.model.form.setback.map(([, q]) => q));
  const sideways = (y: number) => noseFront(y) + 0.9 * setback;
  const c = l.crescent;
  // The curve over the crescent's top (c[0] to c[2]), as a height for each place along.
  const overTop = (x: number) => {
    const [a, b, d] = [c[0], c[1], c[2]];
    return x <= b[0] ? a[1] + ((b[1] - a[1]) * (x - a[0])) / (b[0] - a[0]) : b[1] + ((d[1] - b[1]) * (x - b[0])) / (d[0] - b[0]);
  };
  const lowest = c.filter(([x, y]) => x > sideways(y) + 0.05).at(-1)![1];
  // The front edge rises up the corner to where it meets that curve,
  let peak = lowest;
  while (peak < c[1][1] && peak + 0.01 < overTop(sideways(peak + 0.01))) peak += 0.01;
  // its last few centimetres rounding back onto the side, so the tip has
  // no corner where the face's strip ends below it.
  const R = 0.12;
  const leading = (y: number) => sideways(y) + (y > peak - R ? R - Math.sqrt(Math.max(0, R * R - (y - (peak - R)) ** 2)) : 0);
  const rearEdge = c.slice(1).filter(([x, y]) => x > leading(Math.min(y, peak)) + 0.05);
  const frontEdge: Pt[] = [];
  for (let y = lowest; y < peak; y += 0.02) frontEdge.push([leading(y), f(y), 1]);
  const crescent: Pt[] = [...frontEdge, [leading(peak), f(peak), 1], ...rearEdge.map(([x, y], i) => (i === rearEdge.length - 1 ? [x, f(y), 1] : [x, f(y)]) as Pt)];
  // The cab's dome over the face is navy back to where the roof starts; the bodyside's white would show through it.
  const domeTo = profile[profile.length - 1][0];
  const dome: Pt[] = [[-2, f(h.cantrail - 0.05), 1], [-2, f(h.roof + 0.1), 1], [domeTo, f(h.roof + 0.1), 1], [domeTo, f(h.cantrail - 0.05), 1]];
  // The face's moulding is charcoal back to a seam just behind the crescent, which leans forward over the dome.
  const seam = Math.max(...c.map(([x]) => x)) + 0.06;
  const moulding: Pt[] = [[-2, f(h.cantrail - 0.05), 1], [-2, f(h.roof + 0.1), 1], [seam - 0.41, f(h.roof + 0.1), 1], [seam - 0.41, f(3.8)], [seam - 0.1, f(3.62)], [seam, f(3.455)], [seam, f(3.395), 1], [c[2][0], f(c[2][1]), 1], [c[1][0], f(h.cantrail - 0.05), 1]];
  // The navy runs a little way on to the roof, and slants forward over the cab's dome behind that seam.
  const overCantrail = (y: number, edge: number[][]): Swoosh => ({
    points: [
      [seam, f(y - 0.1), 1],
      [along(top) - 0.01, f(y - 0.1), 1],
      [along(top) - 0.05, f(y - 0.06)],
      [along(top) - 0.13, f(y - 0.02)],
      [along(top) - r, f(y), 1],
      ...edge.map(([x, at]): Pt => [x, f(at), 1]),
      [seam - 0.41, f(edge[edge.length - 1][1]), 1],
      [seam - 0.1, f(3.62)],
      [seam, f(3.455)],
    ],
    color: l.navy,
    layer: 'doors',
  });
  // Below the bodyside the nose's lower front is dark (skirts, coupler), not body colour.
  const chin: Pt[] = [[-2, f(0.2), 1], [-2, f(h.bottom), 1], [4, f(h.bottom), 1], [4, f(0.2), 1]];
  const cab = spec.model.cab;
  const first = cab.doors[1];
  const [d0, d1] = [first.x - first.w / 2, first.x + first.w / 2];
  const doorTop = first.span[1];
  const { front, rear, w, flag } = l.door1Outline;
  // The first-class line at the cantrail: spans along the car, an open end meeting door 1's outline.
  const spans = l.firstLineSpans.map(([a, b]) => [a ?? d1 + w, b ?? d0 - w] as const);
  // Between the bodyside's navy and the roof's, wherever the yellow line doesn't run.
  const yellowAlong = [...spans, [d0 - w, d1 + flag.w] as const].sort(([p], [q]) => p - q);
  const gaps = [seam, ...yellowAlong.flat(), along(top)].reduce<[number, number][]>((out, x, i, xs) => (i % 2 || x >= xs[i + 1] ? out : [...out, [x, xs[i + 1]]]), []);
  return {
    // The roundel and the wordmark, measured: spec model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    body: l.white,
    roof: l.roof,
    roofKit: '#AEB4BA',
    bands: [
      { lo: f(l.lowerBand[0]), hi: f(l.lowerBand[1]), color: l.navy },
      { lo: 0, hi: f(l.bottomLine[1]), color: l.yellow, ...('bottomLineFrom' in l ? { from: l.bottomLineFrom as number } : {}) },
    ],
    // Right across the door, whether it's one leaf or two.
    doorStripes: [{ from: -first.w / 2, to: first.w / 2, lo: l.doorTopBand[0], hi: l.doorTopBand[1], color: l.blue }],
    face: CHARCOAL,
    panel: l.yellow,
    gangway: l.black,
    surround: l.black,
    glass: l.glass,
    swooshes: [
      { points: navy, color: l.navy },
      { points: dome, color: l.navy },
      { points: moulding, color: CHARCOAL },
      ...('navyOverCantrail' in l ? [overCantrail(l.navyOverCantrail as number, l.domeTo as number[][]), ...gaps.map(([p, q]): Swoosh => ({ ...box(p, top - 0.03, q, (l.navyOverCantrail as number) - 0.09, l.navy), layer: 'doors' }))] : []),
      { points: crescent, color: l.yellow },
      { points: chin, color: l.black, layer: 'under' },
      // Ahead of the yellow line the navy comes down to the foot.
      ...('bottomLineFrom' in l ? [box(-2, h.bottom - 0.02, l.bottomLineFrom as number, l.bottomLine[1] + 0.02, l.navy)] : []),
      // Over the roof's paint, which starts at the cantrail, half way up the line.
      ...[...spans, [d0 - w, d1 + w] as const].map(([a, b]): Swoosh => ({ ...box(a, l.firstLine[0], b, l.firstLine[1], l.yellow), layer: 'doors' })),
      box(d0 - w, front, d0, l.firstLine[1], l.yellow),
      box(d1, rear, d1 + w, l.firstLine[1], l.yellow),
      box(d1, flag.down, d1 + flag.w, l.firstLine[1], l.yellow),
      ...('secondFlag' in l ? [box(cab.doors[2].x + cab.doors[2].w / 2, l.secondFlag.down, cab.doors[2].x + cab.doors[2].w / 2 + l.secondFlag.w, l.firstLine[1], l.blue)] : []),
      box(d0, h.bottom, d1, doorTop, l.firstDoor),
      ...cab.doors.slice(2).map((d) => box(d.x - d.w / 2, h.bottom, d.x + d.w / 2, doorTop, l.navy)),
      ...spec.model.next.doors.map((d) => box(d.x - d.w / 2, h.bottom, d.x + d.w / 2, doorTop, l.navy, 'next')),
    ],
  };
}

/**
 * SWR on the 701 as measured (classes/701/spec.json, livery): the cab car
 * navy back to a diagonal leaning back, white behind it; the first double
 * door white, the others navy; the second car white with navy doors; a
 * thin yellow line along the foot; the face navy with the yellow round the
 * screen and across the lower face (the face's own panel).
 */
function swr701(): Livery {
  const l = spec701.model.livery;
  const h = spec701.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const [[xb, yb], [xt, yt]] = l.diagonal;
  const along = (y: number) => xb + ((y - yb) * (xt - xb)) / (yt - yb);
  const d1 = spec701.model.cab.doors[1];
  // Doors take the colour painted under them (the doors' own colour would cover door 1's white).
  const box = (x0: number, x1: number, color: string, car: 'cab' | 'next' = 'cab', y0 = -0.5, y1 = 3.2): Swoosh => ({
    points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]],
    color,
    car,
  });
  const foot = (car: 'cab' | 'next', from: number) => box(from, 30, l.navy, car, l.foot[0], l.foot[1]);
  const door = (d: { x: number; w: number }, color: string, car: 'cab' | 'next') => box(d.x - d.w / 2, d.x + d.w / 2, color, car, 1.11);
  // The yellow line stops at the doors, which go down past it (701008).
  const between = (doors: { x: number; w: number }[], from: number): [number, number][] =>
    [...doors, { x: 31, w: 2 }].map((d, i): [number, number] => [i === 0 ? from : doors[i - 1].x + doors[i - 1].w / 2, d.x - d.w / 2]);
  return {
    body: l.white,
    roof: l.roof,
    under: l.under,
    face: l.navy,
    panel: l.yellow,
    surround: l.black,
    doorStripes: [{ from: 0, to: d1.w / 2, lo: l.doorTop[0], hi: l.doorTop[1], color: l.doorTopColour }],
    // The roundel, Arterio, the wordmarks and the number, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    swooshes: [
      { points: [[-2, f(0), 1], [-2, f(3.95), 1], [along(3.95), f(3.95), 1], [along(l.foot[1]), f(l.foot[1]), 1], [along(l.foot[1]), f(0), 1]] as Pt[], color: l.navy, layer: 'under' },
      foot('cab', along(l.foot[1]) - 0.3),
      foot('next', -1),
      door(d1, l.door1, 'cab'),
      ...spec701.model.cab.doors.slice(2).map((d) => door(d, l.navy, 'cab')),
      ...spec701.model.next.doors.map((d) => door(d, l.navy, 'next')),
      ...between(spec701.model.cab.doors.slice(1), l.yellowLineFrom).map(([a, b]) => box(a, b, l.yellow, 'cab', l.yellowLine[0], l.yellowLine[1])),
      // The yellow beside the screen turns back over the cantrail and runs to the dome's seam.
      { points: l.yellowTail.map(([x, y, c]) => (c ? [x, f(y), 1] : [x, f(y)]) as Pt), color: l.yellow },
      ...between(spec701.model.next.doors, -1).map(([a, b]) => box(a, b, l.yellow, 'next', l.yellowLine[0], l.yellowLine[1])),
    ],
  };
}

// South Western Railway: white with a navy cab
export const SW: Record<string, Livery> = {
  // The 458 as measured (classes/458/spec.json, liveries.SW).
  '458': liveryFromSpec(spec458 as unknown as DmuSpec, 'SW'),
  // The 158 as measured (classes/158/spec.json, liveries.SW).
  '158': liveryFromSpec(spec158 as unknown as DmuSpec, 'SW'),
  // The 159 as measured (classes/159/spec.json, liveries.SW).
  '159': liveryFromSpec(spec159 as unknown as DmuSpec, 'SW'),
  // The 455 and 456 as measured (classes/455, 456 spec.json, liveries.SW): South West Trains red as SWR ran them.
  '455': liveryOf(spec455, 'SW'),
  '456': liveryOf(spec456, 'SW'),
  '444': swrDesiro(spec444),
  '450': swrDesiro(spec450),
  '701': swr701(),
};
