import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec170 from '../classes/170/spec.json';
import { liveryOf } from '../classes/bremu';
import spec220 from '../classes/220/spec.json';
import spec221 from '../classes/221/spec.json';

// CrossCountry: silver and maroon; the 170s in the newer red
export const XC: Record<string, Livery> = {
  // The 170 as measured (classes/170/spec.json, liveries.XC).
  '170': liveryFromSpec(spec170 as unknown as DmuSpec, 'XC'),
  // The 220 as measured (classes/220/spec.json, liveries.XC): the 2026 refresh.
  '220': liveryOf(spec220, 'XC'),
  // The 221 as measured (classes/221/spec.json, liveries.XC).
  '221': liveryOf(spec221, 'XC'),
};
