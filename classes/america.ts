import type { ClassArt } from '../model/types';
import { tube, type TubeSpec } from './tube';
import specLRV4 from './LRV4/spec.json';
import specR142 from './R142/spec.json';
import specR142A from './R142A/spec.json';
import specR160 from './R160/spec.json';
import specR188 from './R188/spec.json';
import specR211 from './R211/spec.json';
import specR211S from './R211S/spec.json';
import specR62 from './R62/spec.json';
import specR62A from './R62A/spec.json';
import specR68 from './R68/spec.json';

// The trains of San Francisco, New York and Boston. Each is built from its
// measured spec (classes/<code>/spec.json) as London's are (tube.ts).

const from = (spec: { model: unknown }): ClassArt => tube(spec.model as TubeSpec, 'other');

/** San Francisco Muni's Siemens LRV4. */
export const classLRV4 = from(specLRV4);

// The New York subway's.
export const classR62 = from(specR62);
export const classR62A = from(specR62A);
export const classR68 = from(specR68);
export const classR142 = from(specR142);
export const classR142A = from(specR142A);
export const classR160 = from(specR160);
export const classR188 = from(specR188);
export const classR211 = from(specR211);
export const classR211S = from(specR211S);
