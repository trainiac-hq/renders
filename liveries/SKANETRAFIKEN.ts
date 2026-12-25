import type { Livery } from '../model/types';
import specX31K from '../classes/X31K/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// Skånetrafiken, whose Øresundståg run over the bridge into Denmark.

export const SKANETRAFIKEN: Record<string, Livery> = {
  // Grey with a red door stripe (classes/X31K/spec.json).
  X31K: liveryFromSpec(specX31K as unknown as DmuSpec, 'SKANETRAFIKEN'),
};
