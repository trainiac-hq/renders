import spec800 from '../classes/800/at300.json';
import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import { liveryOf } from '../classes/bremu';
import spec222 from '../classes/222/spec.json';

export const LD: Record<string, Livery> = {
  // The 803 as measured on the 800's body (classes/800/at300.json, liveries.LD).
  '803': liveryFromSpec(spec800 as unknown as DmuSpec, 'LD'),
  // The 222 as measured (classes/222/spec.json, liveries.LD).
  '222': liveryOf(spec222, 'LD'),
};
