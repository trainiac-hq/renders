import type { ClassArt } from '../model/types';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import spec165 from './165/spec.json';
import spec166 from './166/spec.json';

// The Networker Turbos (165, 166), built from their measured specs
// (classes/<code>/spec.json).

/** 165: the Networker Turbo, two-leaf plug doors at the thirds. */
export const class165: ClassArt = artFromSpec(spec165 as unknown as DmuSpec, 'networker', 'GW');

/** 166: the 165's body, air-conditioned. */
export const class166: ClassArt = artFromSpec(spec166 as unknown as DmuSpec, 'networker', 'GW');
