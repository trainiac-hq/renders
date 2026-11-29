import type { ClassArt } from '../model/types';
import spec800 from './800/spec.json';
import spec810 from './810/spec.json';
import { longNose } from './longnose';

// Hitachi AT300: IET, Azuma, Nova 1, Paragon, Lumo, Evero, Aurora.

/** The AT300 as measured (classes/800/spec.json): the 800 to 803, and Avanti's Evero, one body and nose. */
const AT300_OPS = ['GW', 'GR', 'TP', 'HT', 'LD', 'VT'];
export const class800: ClassArt = longNose(spec800.model, 'iet', AT300_OPS, 'GW');

/** EMR's Aurora, from six photographs solved together (classes/810/spec.json): 24 m cars and a shorter, steeper nose. */
export const aurora: ClassArt = longNose(spec810.model, 'iet', ['EM'], 'EM');
