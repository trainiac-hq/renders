import type { Livery } from '../model/types';
import { liveryOf } from '../classes/bremu';
import spec221 from '../classes/221/spec.json';
import spec180 from '../classes/180/spec.json';

// Open access
export const GC: Record<string, Livery> = {
  // The 221 as measured (classes/221/spec.json, liveries.GC).
  '221': liveryOf(spec221, 'GC'),
  // The 180 as measured (classes/180/spec.json, liveries.GC).
  '180': liveryOf(spec180, 'GC'),
};
