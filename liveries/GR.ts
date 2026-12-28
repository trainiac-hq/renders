import spec91 from '../classes/91/spec.json';
import spec800 from '../classes/800/at300.json';
import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import { numbered } from './shared';

// LNER: white, a red band sweeping up from the nose
export const GR: Record<string, Livery> = {
  // The Azumas as measured on the 800's body (classes/800/at300.json, liveries.GR).
  '800': liveryFromSpec(spec800 as unknown as DmuSpec, 'GR'),
  '801': numbered(liveryFromSpec(spec800 as unknown as DmuSpec, 'GR'), '801 220'),
  // The 91 and its Mark 4s as measured (classes/91/spec.json, liveries.GR).
  '91': liveryFromSpec(spec91 as unknown as DmuSpec, 'GR'),
};
