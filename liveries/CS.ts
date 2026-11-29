import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec73 from '../classes/73/spec.json';
import spec92 from '../classes/92/spec.json';

// Caledonian Sleeper: midnight teal, the stag across it
export const CS: Record<string, Livery> = {
  // The 73/9 and 92 as measured (classes/<code>/spec.json, liveries.CS).
  '73': liveryFromSpec(spec73 as unknown as DmuSpec, 'CS'),
  '92': liveryFromSpec(spec92 as unknown as DmuSpec, 'CS'),
};
