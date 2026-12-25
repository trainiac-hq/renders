import type { Livery } from '../model/types';
import specEB from '../classes/EB/spec.json';
import specER from '../classes/ER/spec.json';
import specLINT41 from '../classes/LINT41/spec.json';
import specMQ from '../classes/MQ/spec.json';
import specMF from '../classes/MF/spec.json';
import specSA from '../classes/SA/spec.json';
import specSE from '../classes/SE/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// DSB, Denmark's state railway. Its operator code is longer than two letters because Britain's are two.

export const DSB: Record<string, Livery> = {
  // The S-tog's red (classes/SA/spec.json).
  SA: liveryFromSpec(specSA as unknown as DmuSpec, 'DSB'),
  // The Vectron's red and its coaches' white and navy (classes/EB/spec.json).
  EB: liveryFromSpec(specEB as unknown as DmuSpec, 'DSB'),
  // The IR4's red (classes/ER/spec.json).
  ER: liveryFromSpec(specER as unknown as DmuSpec, 'DSB'),
  // The IC3's grey and navy (classes/MF/spec.json).
  MF: liveryFromSpec(specMF as unknown as DmuSpec, 'DSB'),
  SE: liveryFromSpec(specSE as unknown as DmuSpec, 'DSB'),
  // DSB Vores Tog's Lint 41s, still in Arriva's turquoise as they came from GoCollective (classes/LINT41/spec.json).
  LINT41: liveryFromSpec(specLINT41 as unknown as DmuSpec, 'DSB'),
  // DSB Vores Tog's Desiros, still in GoCollective's white (classes/MQ/spec.json).
  MQ: liveryFromSpec(specMQ as unknown as DmuSpec, 'DSB'),
};
