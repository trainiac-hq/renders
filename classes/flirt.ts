import type { ClassArt, Family } from '../model/types';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import spec231 from './231/spec.json';
import spec745 from './745/spec.json';
import spec755 from './755/spec.json';
import spec756 from './756/spec.json';

// Stadler's FLIRTs, each built from its measured spec
// (classes/<code>/spec.json): articulated, the roof dropping behind the
// saloon to the pantograph's gear.

const flirt = (spec: unknown, operator: string, family: Family = 'flirt'): ClassArt => ({ ...artFromSpec(spec as DmuSpec, family, operator), articulated: true });

/** Transport for Wales's 231 and, with a pantograph, 756. */
export const class231 = flirt(spec231, 'AW');
export const class756 = flirt(spec756, 'AW');

/** Greater Anglia's bi-mode 755 and electric 745. */
export const class755 = flirt(spec755, 'LE');
export const class745 = flirt(spec745, 'LE');
