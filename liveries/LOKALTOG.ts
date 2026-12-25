import type { Livery } from '../model/types';
import spec from '../classes/LINT41/spec.json';
import specIC2 from '../classes/IC2/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// Lokaltog, the local railway of Zealand, in the red, white and navy it carries under the DOT brand.

export const LOKALTOG: Record<string, Livery> = {
  LINT41: liveryFromSpec(spec as unknown as DmuSpec, 'LOKALTOG'),
  // The IC2's silver with the red behind its front and the navy band and V (classes/IC2/spec.json).
  IC2: liveryFromSpec(specIC2 as unknown as DmuSpec, 'LOKALTOG'),
};
