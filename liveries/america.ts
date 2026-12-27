import type { Branding, Livery } from '../model/types';
import spec0700 from '../classes/0700/spec.json';
import spec1400 from '../classes/1400/spec.json';
import spec1700 from '../classes/1700/spec.json';
import spec1800 from '../classes/1800/spec.json';
import spec1900 from '../classes/1900/spec.json';
import spec900 from '../classes/900/spec.json';
import specCalCar from '../classes/CALCAR/spec.json';
import specCalifornia from '../classes/CALIFORNIA/spec.json';
import specC3 from '../classes/C3/spec.json';
import specCTC4 from '../classes/CTC4/spec.json';
import specCTC5 from '../classes/CTC5/spec.json';
import specDMU from '../classes/DMU/spec.json';
import specFOTF from '../classes/FOTF/spec.json';
import specLRV4 from '../classes/LRV4/spec.json';
import specM7 from '../classes/M7/spec.json';
import specM7A from '../classes/M7A/spec.json';
import specM8 from '../classes/M8/spec.json';
import specM9 from '../classes/M9/spec.json';
import specPCC from '../classes/PCC/spec.json';
import specPowellHyde from '../classes/POWELLHYDE/spec.json';
import specPowellMason from '../classes/POWELLMASON/spec.json';
import specR142 from '../classes/R142/spec.json';
import specR142A from '../classes/R142A/spec.json';
import specR143 from '../classes/R143/spec.json';
import specR160 from '../classes/R160/spec.json';
import specR179 from '../classes/R179/spec.json';
import specR188 from '../classes/R188/spec.json';
import specR211 from '../classes/R211/spec.json';
import specR211S from '../classes/R211S/spec.json';
import specR62 from '../classes/R62/spec.json';
import specR62A from '../classes/R62A/spec.json';
import specR46 from '../classes/R46/spec.json';
import specR68 from '../classes/R68/spec.json';
import specType7 from '../classes/TYPE7/spec.json';
import specType8 from '../classes/TYPE8/spec.json';
import specType9 from '../classes/TYPE9/spec.json';
import { drawn, type DrawnSpec } from './drawn';

// America's railways, each by letters of its own that no British operator
// has: those have two. No train here carries its agency's logo or its lines'
// symbols: those places are left plain.

type Spec = { livery: { marks: unknown[]; numbers?: unknown[] } };

/** A livery drawn in its class's spec, with the marks and numbers the spec places. */
export const worn = (spec: Spec): Livery => ({
  ...drawn({ ...spec, livery: { ...spec.livery, marks: [] } } as unknown as DrawnSpec),
  branding: spec.livery.marks as Branding[],
  ...(spec.livery.numbers ? { numbers: spec.livery.numbers as Livery['numbers'] } : {}),
});

/** San Francisco Muni. */
export const MUNI: Record<string, Livery> = { CALIFORNIA: worn(specCalifornia), LRV4: worn(specLRV4), POWELLHYDE: worn(specPowellHyde), POWELLMASON: worn(specPowellMason) };

/** Bay Area Rapid Transit. */
export const BA: Record<string, Livery> = { FOTF: worn(specFOTF) };

/** Sonoma-Marin Area Rail Transit. */
export const SMART: Record<string, Livery> = { DMU: worn(specDMU) };

/** The Capitol Corridor Joint Powers Authority. */
export const CCJPA: Record<string, Livery> = { CALCAR: worn(specCalCar) };

/** Santa Clara Valley Transportation Authority. */
export const VTA: Record<string, Livery> = { 900: worn(spec900) };

/** New York City Subway. */
export const NYCT: Record<string, Livery> = { R62: worn(specR62), R62A: worn(specR62A), R46: worn(specR46), R68: worn(specR68), R142: worn(specR142), R142A: worn(specR142A), R143: worn(specR143), R160: worn(specR160), R179: worn(specR179), R188: worn(specR188), R211: worn(specR211), R211S: worn(specR211S) };

/** The Massachusetts Bay Transportation Authority, in Boston. */
export const MBTA: Record<string, Livery> = { '0700': worn(spec0700), 1400: worn(spec1400), 1700: worn(spec1700), 1800: worn(spec1800), 1900: worn(spec1900), CTC4: worn(specCTC4), CTC5: worn(specCTC5), PCC: worn(specPCC), TYPE7: worn(specType7), TYPE8: worn(specType8), TYPE9: worn(specType9) };

/** Metro-North Railroad. */
export const MNR: Record<string, Livery> = { M7A: worn(specM7A), M8: worn(specM8) };

/** The Long Island Rail Road. */
export const LIRR: Record<string, Livery> = { M7: worn(specM7), M9: worn(specM9), C3: worn(specC3) };

