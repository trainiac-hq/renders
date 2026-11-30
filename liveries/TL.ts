import type { Livery } from '../model/types';
import { fracOf } from '../model/spec';
import spec700 from '../classes/700/spec.json';
import { cityDome, citySlashes, drawn } from './shared';

/**
 * Thameslink on the 700 as measured (classes/700/spec.json, livery): a
 * light grey body with white slashes at the car ends, sky-blue doors, a
 * yellow first-class strip at the cantrail and an orange line over it;
 * the yellow face between black lamp pods.
 */
function thameslink700(): Livery {
  const l = spec700.model.livery;
  const h = spec700.model.heights;
  const f = drawn(fracOf(h.bottom, h.cantrail));
  return {
    // Logos and wordmarks, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    body: l.grey,
    roof: l.roof,
    roofKit: '#26282B',
    doors: l.doors,
    face: l.white,
    panel: l.yellow,
    surround: l.black,
    glass: l.glass,
    bands: [
      { lo: f(3.555), hi: f(3.58), color: l.orange },
      { lo: f(l.firstLine[0]), hi: f(l.firstLine[1]), color: l.yellow1, from: l.firstLineX[0], to: l.firstLineX[1], car: 'cab' },
    ],
    swooshes: [...citySlashes(f, l.white, spec700.model.cab.length, 0), cityDome(f, l.dome)],
  };
}

export const TL: Record<string, Livery> = {
  '700': thameslink700(),
};
