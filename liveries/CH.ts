import spec68 from '../classes/68/spec.json';
import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec165 from '../classes/165/spec.json';
import spec168 from '../classes/168/spec.json';

// Chiltern
export const CH: Record<string, Livery> = {
  // The 165 as measured (classes/165/spec.json, liveries.CH).
  '165': liveryFromSpec(spec165 as unknown as DmuSpec, 'CH'),
  // The 168 as measured (classes/168/spec.json, liveries.CH).
  '168': liveryFromSpec(spec168 as unknown as DmuSpec, 'CH'),
  // The 68 and its coaches as measured (classes/68/spec.json, liveries.CH).
  '68': liveryFromSpec(spec68 as unknown as DmuSpec, 'CH'),
};
