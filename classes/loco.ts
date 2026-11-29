import { artFromSpec, type DmuSpec } from './dmu-spec';
import spec43 from './43/spec.json';
import spec57 from './57/spec.json';
import spec67 from './67/spec.json';
import spec68 from './68/spec.json';
import spec73 from './73/spec.json';
import spec91 from './91/spec.json';
import spec92 from './92/spec.json';
import type { ClassArt } from '../model/types';

// Locomotives and power cars, each with the coach behind it, from drawings
// and photographs (classes/<code>/spec.json).

/** An HST's power car: ScotRail's Inter7City sets, a Mark 3 behind. */
export const class43: ClassArt = artFromSpec(spec43 as unknown as DmuSpec, 'hst', 'SR');

/** LNER's 91 at the head of a Mark 4 set. */
export const class91: ClassArt = artFromSpec(spec91 as unknown as DmuSpec, 'loco', 'GR');

/** Chiltern's 68 at the head of a Mark 5A set. */
export const class68: ClassArt = artFromSpec(spec68 as unknown as DmuSpec, 'loco', 'CH');

/** Great Western's 57/6, with a Mark 3 sleeper behind. */
export const class57: ClassArt = artFromSpec(spec57 as unknown as DmuSpec, 'loco', 'GW');

/** Transport for Wales's 67, with a Mark 4 behind. */
export const class67: ClassArt = artFromSpec(spec67 as unknown as DmuSpec, 'loco', 'AW');

/** Caledonian Sleeper's 73/9 and 92, each with a Mark 5 seated coach behind. */
export const class73: ClassArt = artFromSpec(spec73 as unknown as DmuSpec, 'loco', 'CS');
export const class92: ClassArt = artFromSpec(spec92 as unknown as DmuSpec, 'loco', 'CS');
