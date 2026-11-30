import type { Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec378 from '../classes/378/spec.json';
import spec710 from '../classes/710/spec.json';
import { YELLOW } from './shared';
import { electrostarBranding, type SpecLogo } from './electrostar';

/**
 * Overground on the 378 as measured (classes/378/spec.json,
 * liveries.LO-refreshed, on most units now; LO there is the original):
 * white below the windows and black from their foot up to the orange line
 * at the cantrail, a blue band under an orange waist line, orange doors, a
 * dark cab top, and an orange stripe down the cab's corner that sweeps
 * forward into the face's lower edge.
 */
function overground378(): Livery {
  const l = spec378.liveries['LO-refreshed'];
  const h = spec378.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const at = (pts: number[][]): Pt[] => pts.map(([x, y, c]) => (c ? [x, f(y), 1] : [x, f(y)]) as Pt);
  const [, outer] = l.doorStripes.x;
  const strip = (from: number, to: number, color: string) => ({ from, to, lo: l.doorStripes.y[0], hi: l.doorStripes.y[1], color });
  return {
    body: l.body,
    roof: l.roof,
    glass: l.glass,
    doors: l.doors,
    // The zigzag on each leaf's meeting edge, black by the joint and yellow outside it.
    doorStripes: [strip(0, outer / 2, '#1B1B1B'), strip(outer / 2, outer + 0.02, l.doorStripes.colour)],
    panel: YELLOW,
    face: l.navy,
    dome: l.roof,
    bands: [
      { lo: f(l.upperBodyY[0]), hi: f(l.upperBodyY[1]), color: l.upperBody },
      { lo: f(l.blueBand[0]), hi: f(l.blueBand[1]), color: l.blue },
      { lo: f(l.waistLine[0]), hi: f(l.waistLine[1]), color: l.orange },
      { lo: f(l.cantrailLine[0]), hi: f(l.cantrailLine[1]), color: l.orange },
    ],
    swooshes: [
      // The blue carried round the cab's lower corner, below the bodyside too.
      { points: at(l.cabLowerBlue.poly), color: l.blue, layer: 'under' },
      ...l.sideShapes.map((sh) => ({ points: at(sh.poly.map((p) => [...p, 1])), color: (l as unknown as Record<string, string>)[sh.colour], radius: 0.06, ...(sh.colour === 'navy' ? { layer: 'doors' as const } : {}) })),
    ],
    branding: electrostarBranding(l.logos as SpecLogo[]),
    numbers: l.numbers as unknown as Livery['numbers'],
  };
}

/**
 * London Overground on the 710 as measured (classes/710/spec.json, livery):
 * white, the windows in a black band the length of each car, an orange
 * line over a blue skirt band, orange doors; the face orange with a black
 * mask from the dark roof cap round the screen, a blue bumper; the nose's
 * edge orange where it turns onto the side.
 */
function overground710(): Livery {
  const l = spec710.model.livery;
  const h = spec710.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const edge = l.nose.map(([x, y]) => [x, f(y)] as Pt);
  const length = spec710.model.cab.length;
  const end = (x0: number, x1: number, car: 'cab' | 'next'): Swoosh => ({
    points: [[x0, f(l.orangeLine[1]), 1], [x0, f(l.cantrailLine[0]), 1], [x1, f(l.cantrailLine[0]), 1], [x1, f(l.orangeLine[1]), 1]],
    color: l.white,
    car,
  });
  return {
    body: l.white,
    roof: l.roof,
    dome: l.roof,
    under: l.under,
    doors: l.orange,
    // Black and yellow diamonds at the leaves' meeting edges: black by the joint, yellow outside it.
    doorStripes: [{ from: 0, to: 0.03, lo: l.doorJoint.y[0], hi: l.doorJoint.y[1], color: l.doorJoint.color }, { from: 0.03, to: l.doorJoint.w, lo: l.doorJoint.y[0], hi: l.doorJoint.y[1], color: '#E3C21F' }],
    face: l.orange,
    panel: 'none',
    surround: l.band,
    bands: [
      { lo: 0, hi: f(l.blueTop), color: l.blue },
      { lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: l.orange },
      { lo: f(l.bandLo), hi: f(l.bandHi), color: l.band },
      { lo: f(l.cantrailLine[0]), hi: f(l.cantrailLine[1]), color: l.orange },
    ],
    // The roundel on the grille, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    numbers: l.numbers as unknown as Livery['numbers'],
    swooshes: [
      // The skirt round the cab, blue like the band above it.
      { points: l.skirt.map(([x, y]) => [x, f(y), 1] as Pt), color: l.blue, layer: 'under' },
      // The blue ends over a black sole bar (710268).
      ...(['cab', 'next'] as const).map((car): Swoosh => {
        const from = car === 'cab' ? l.sole.from : -0.4;
        return { points: [[from, f(0.8), 1], [from, f(l.sole.top), 1], [length + 0.4, f(l.sole.top), 1], [length + 0.4, f(0.8), 1]], color: l.sole.color, car };
      }),
      end(length - 0.5, length + 0.4, 'cab'),
      end(-0.4, 0.51, 'next'),
      // The orange of the face carried round the nose's edge onto the side.
      { points: [[-1, f(edge[edge.length - 1][1]) - 0.1, 1], [-1, 1.3, 1], [edge[0][0] + l.noseW, 1.3, 1], ...edge.map(([x, y]) => [x + l.noseW, y] as Pt), [edge[edge.length - 1][0] + l.noseW, f(edge[edge.length - 1][1]) - 0.1, 1]], color: l.orange },
      // The white runs forward under the headlamp to a point.
      { points: l.noseSweep.map(([x, y, c]) => (c ? [x, f(y), 1] : [x, f(y)]) as Pt), color: l.white },
      // The waist stripe and the blue under it drop before they reach the front.
      { points: l.noseStripe.map(([x, y, c]) => (c ? [x, f(y), 1] : [x, f(y)]) as Pt), color: l.orange },
      // Over the cab's side window the orange goes on up to the roof.
      { points: l.hood.map(([x, y]) => [x, f(y)] as Pt), color: l.orange, layer: 'doors' },
    ],
  };
}

// London Overground
export const LO: Record<string, Livery> = {
  '378': overground378(),
  '710': overground710(),
};
