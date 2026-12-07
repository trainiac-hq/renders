import type { ClassArt } from '../model/types';
import { tube, type TubeSpec } from './tube';
import specLRV4 from './LRV4/spec.json';

// The trains of San Francisco, New York and Boston. Each is built from its
// measured spec (classes/<code>/spec.json) as London's are (tube.ts).

/** San Francisco Muni's Siemens LRV4 (classes/LRV4/spec.json). */
export const classLRV4: ClassArt = tube(specLRV4.model as unknown as TubeSpec, 'other');
