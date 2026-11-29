import { artFromSpec, type DmuSpec } from './dmu-spec';
import spec175 from './175/spec.json';
import type { ClassArt } from '../model/types';

/** 175: the Coradia, the 180's body with another front, from two photographs solved together. */
export const class175: ClassArt = artFromSpec(spec175 as unknown as DmuSpec, 'other', 'GW');
