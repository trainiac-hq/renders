import type { Livery } from '../model/types';
import { fracOf } from '../model/spec';
import spec717 from '../classes/717/spec.json';
import { cityDome, citySlashes, drawn } from './shared';
import spec379 from '../classes/379/spec.json';
import { electrostarLivery, type SpecLivery } from './electrostar';
import spec387 from '../classes/387/spec.json';

/**
 * Great Northern on the 717 as measured (classes/717/spec.json, livery):
 * light grey with white slashes behind the cab and at the car ends, mid
 * blue doors, an orange line along the cantrail, a white cab with no
 * yellow under a black dome.
 */
function greatNorthern717(): Livery {
  const l = spec717.model.livery;
  const h = spec717.model.heights;
  const f = drawn(fracOf(h.bottom, h.cantrail));
  return {
    body: l.grey,
    roof: l.roof,
    roofKit: '#26282B',
    doors: l.doors,
    face: l.white,
    // The gangway door's lower half, under its glass: a lighter grey than the body (717023).
    panel: (l as { panel?: string }).panel ?? l.white,
    surround: l.black,
    glass: l.glass,
    // The Great Northern label, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    bands: [{ lo: f(3.555), hi: f(3.58), color: l.orange }],
    swooshes: [...citySlashes(f, l.white, spec717.model.cab.length, 0), cityDome(f, l.dome)],
  };
}

export const GN: Record<string, Livery> = {
  '717': greatNorthern717(),
  // The 379 as carried since 2025, unrepainted from Greater Anglia: white, near-black doors, the yellow first-class strip.
  '379': electrostarLivery(spec379.liveries.GN as SpecLivery, spec379.model.heights),
  // The 387 in GTR white (classes/387/spec.json, liveries.GN).
  '387': electrostarLivery(spec387.liveries.GN as SpecLivery, spec387.model.heights),
};
