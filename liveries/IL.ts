import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec484 from '../classes/484/spec.json';

export const IL: Record<string, Livery> = {
  // The 484 as measured (classes/484/spec.json, liveries.IL).
  '484': liveryFromSpec(spec484 as unknown as DmuSpec, 'IL'),
};
