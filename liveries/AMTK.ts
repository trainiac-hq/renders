import type { Livery } from '../model/types';
import specALC42 from '../classes/ALC42/spec.json';
import specACS64 from '../classes/ACS64/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// Amtrak, by its reporting marks: longer than two letters, as America's are. No train carries its name or its logo.

export const AMTK: Record<string, Livery> = {
  // Phase VII: navy, a lighter blue behind the white sweep, a red cap over the cab (classes/ALC42/spec.json).
  ALC42: liveryFromSpec(specALC42 as unknown as DmuSpec, 'AMTK'),
  // Silver, a blue top and a red line (classes/ACS64/spec.json).
  ACS64: liveryFromSpec(specACS64 as unknown as DmuSpec, 'AMTK'),
};
