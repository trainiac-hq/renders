import type { Livery } from '../model/types';
import { liveryOf } from '../classes/bremu';
import spec507 from '../classes/507/spec.json';
import spec508 from '../classes/508/spec.json';
import spec777 from '../classes/777/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// Merseyrail
export const ME: Record<string, Livery> = {
  // The 507 and 508 as measured (classes/507, 508 spec.json, liveries.ME): the grey scheme they ended in.
  '507': liveryOf(spec507, 'ME'),
  '508': liveryOf(spec508, 'ME'),
  // The 777 as measured (classes/777/spec.json, liveries.ME): black to a slanted edge behind the cab, then yellow with the grey window band.
  '777': liveryFromSpec(spec777 as unknown as DmuSpec, 'ME'),
};
