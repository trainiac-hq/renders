import type { Livery } from '../model/types';
import specSA from '../classes/SA/spec.json';
import specSE from '../classes/SE/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// DSB, Denmark's state railway. Its operator code is longer than two letters because Britain's are two.

export const DSB: Record<string, Livery> = {
  // The S-tog's red (classes/SA/spec.json).
  SA: liveryFromSpec(specSA as unknown as DmuSpec, 'DSB'),
  SE: liveryFromSpec(specSE as unknown as DmuSpec, 'DSB'),
};
