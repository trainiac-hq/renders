import spec800 from '../classes/800/spec.json';
import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

export const HT: Record<string, Livery> = {
  // The 802 as measured on the 800's body (classes/800/spec.json, liveries.HT).
  '802': liveryFromSpec(spec800 as unknown as DmuSpec, 'HT'),
};
