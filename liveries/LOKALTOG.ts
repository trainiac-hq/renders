import type { Livery } from '../model/types';
import spec from '../classes/LINT41/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// Lokaltog, the local railway of Zealand, in the red, white and navy it carries under the DOT brand.

export const LOKALTOG: Record<string, Livery> = {
  LINT41: liveryFromSpec(spec as unknown as DmuSpec, 'LOKALTOG'),
};
