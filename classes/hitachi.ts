import type { ClassArt } from '../model/types';
import spec800 from './800/at300.json';
import spec810 from './810/spec.json';
import { longNose } from './longnose';
import { withSkin } from './800/skin';
import iet800 from './800/spec.json';
import { artFromSpec, type DmuSpec } from './dmu-spec';

// Hitachi AT300: IET, Azuma, Nova 1, Paragon, Lumo, Evero, Aurora.

/** The AT300 as measured (classes/800/at300.json): the 800 to 803, and Avanti's Evero, one body and nose. */
const AT300_OPS = ['GW', 'GR', 'TP', 'HT', 'LD', 'VT'];
export const class800: ClassArt = longNose(spec800.model, 'iet', AT300_OPS, 'GW');

/** GWR's own 800 from classes/800/spec.json; LNER's still draws from the shared AT300. */
const { byOperator: at300Ops, ...at300 } = class800;
export const gwr800: ClassArt = { ...artFromSpec(withSkin(iet800) as unknown as DmuSpec, 'iet', 'GW'), byOperator: { GR: { ...at300, ...at300Ops?.GR } } };

/** Clears every key `art` lacks, or the shared AT300's would show through under it. */
const instead = ({ byOperator: _, ...art }: ClassArt): Partial<ClassArt> => ({ ...Object.fromEntries(Object.keys(at300).map((k) => [k, undefined])), ...art });
export const class802: ClassArt = { ...class800, byOperator: { ...at300Ops, GW: instead(gwr800) } };

/** EMR's Aurora, from six photographs solved together (classes/810/spec.json): 24 m cars and a shorter, steeper nose. */
export const aurora: ClassArt = longNose(spec810.model, 'iet', ['EM'], 'EM');
