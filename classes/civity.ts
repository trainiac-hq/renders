import type { ClassArt } from '../model/types';
import { aventra, type AventraSpec } from './aventra';
import { fromSpec, type ModelSpec } from './bremu';
import spec195 from './195/spec.json';
import spec331 from './331/spec.json';
import spec196 from './196/spec.json';
import spec197 from './197/spec.json';
import spec397 from './397/spec.json';

// CAF Civity: 195, 331 (Northern), each built from its measured spec
// (classes/<code>/spec.json, every number's source in its `trace`) with
// the same face-in-metres builder as the Aventra.

/** Northern's 331 as measured (classes/331/spec.json). */
export const class331: ClassArt = aventra(spec331.model as unknown as AventraSpec, 'civity');

/** Northern's 195: the 331's body and face (one diagram template), diesel: no pantograph. */
const m195 = spec195.model as unknown as AventraSpec;
export const class195: ClassArt = aventra({ ...m195, next: { ...m195.next, roof: [{ kind: 'pod', x: 3.3, w: 2.4 }, { kind: 'pod', x: 11.5, w: 3.2 }] } }, 'civity');

/** West Midlands Railway's 196: the gangwayed Civity (classes/196/spec.json). */
export const class196: ClassArt = aventra(spec196.model as unknown as AventraSpec, 'civity');

/** Transport for Wales's 197: the same front (classes/197/spec.json). */
export const class197: ClassArt = aventra(spec197.model as unknown as AventraSpec, 'civity');

/**
 * TransPennine's 397 (Nova 2) from its diagram and photographs
 * (classes/397/spec.json): the long pointed Civity nose, its screen, lamps
 * and coupler hatch seen head-on, single-leaf doors at the car ends.
 */
export const class397: ClassArt = fromSpec(spec397.model as unknown as ModelSpec, 'civity');
