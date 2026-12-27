import type { ClassArt } from '../model/types';
import { tube, type TubeSpec } from './tube';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import { longNose } from './longnose';
import specALC42 from './ALC42/spec.json';
import specACS64 from './ACS64/spec.json';
import specAmfleet1 from './AMFLEET1/spec.json';
import specAmfleet2 from './AMFLEET2/spec.json';
import specViewliner2 from './VIEWLINER2/spec.json';
import specP42DC from './P42DC/spec.json';
import specSuperliner from './SUPERLINER/spec.json';
import specAvelia from './AVELIA/spec.json';
import specVenture from './VENTURE/spec.json';
import specHorizon from './HORIZON/spec.json';
import specSurfliner from './SURFLINER/spec.json';
import spec0700 from './0700/spec.json';
import spec1400 from './1400/spec.json';
import spec1700 from './1700/spec.json';
import spec1800 from './1800/spec.json';
import spec1900 from './1900/spec.json';
import spec900 from './900/spec.json';
import specCalCar from './CALCAR/spec.json';
import specCalifornia from './CALIFORNIA/spec.json';
import specC3 from './C3/spec.json';
import specCTC4 from './CTC4/spec.json';
import specCTC5 from './CTC5/spec.json';
import specDMU from './DMU/spec.json';
import specFOTF from './FOTF/spec.json';
import specLRV4 from './LRV4/spec.json';
import specM7 from './M7/spec.json';
import specM7A from './M7A/spec.json';
import specM8 from './M8/spec.json';
import specM9 from './M9/spec.json';
import specPCC from './PCC/spec.json';
import specPowellHyde from './POWELLHYDE/spec.json';
import specPowellMason from './POWELLMASON/spec.json';
import specR142 from './R142/spec.json';
import specR142A from './R142A/spec.json';
import specR143 from './R143/spec.json';
import specR160 from './R160/spec.json';
import specR179 from './R179/spec.json';
import specR188 from './R188/spec.json';
import specR211 from './R211/spec.json';
import specR211S from './R211S/spec.json';
import specR62 from './R62/spec.json';
import specR62A from './R62A/spec.json';
import specR46 from './R46/spec.json';
import specR68 from './R68/spec.json';
import specType7 from './TYPE7/spec.json';
import specType8 from './TYPE8/spec.json';
import specType9 from './TYPE9/spec.json';

// The trains of San Francisco, New York and Boston. Each is built from its
// measured spec (classes/<code>/spec.json) as London's are (tube.ts).

const from = (spec: { model: unknown }): ClassArt => tube(spec.model as TubeSpec, 'other');

/** San Francisco Muni's Siemens LRV4. */
export const classLRV4 = from(specLRV4);

/** BART's Fleet of the Future, its D and E cars (classes/FOTF/spec.json). */
export const classFOTF = from(specFOTF);

/** San Francisco's cable cars: California Street's, and Powell Street's, signed for either of its lines. */
export const classCalifornia = from(specCalifornia);
export const classPowellHyde = from(specPowellHyde);
export const classPowellMason = from(specPowellMason);

/** The Capitol Corridor's California Cars, led by a cab car. */
export const classCalCar = from(specCalCar);

/** The Nippon Sharyo diesel trains of SMART, in Sonoma and Marin. */
export const classDMU = from(specDMU);

/** The Kinki Sharyo cars of VTA's light rail, in San Jose. */
export const class900 = from(spec900);

// The New York subway's.
export const classR62 = from(specR62);
export const classR62A = from(specR62A);
export const classR46 = from(specR46);
export const classR68 = from(specR68);
export const classR142 = from(specR142);
export const classR142A = from(specR142A);
export const classR143 = from(specR143);
export const classR160 = from(specR160);
export const classR179 = from(specR179);
export const classR188 = from(specR188);
export const classR211 = from(specR211);
export const classR211S = from(specR211S);

// Boston's.
export const class0700 = from(spec0700);
export const class1400 = from(spec1400);
export const class1700 = from(spec1700);
export const class1800 = from(spec1800);
export const class1900 = from(spec1900);
export const classC3 = from(specC3);
export const classCTC4 = from(specCTC4);
export const classCTC5 = from(specCTC5);
export const classPCC = from(specPCC);
export const classType7 = from(specType7);
export const classType8 = from(specType8);
export const classType9 = from(specType9);

// New York's commuter railroads'.
export const classM7 = from(specM7);
export const classM7A = from(specM7A);
export const classM8 = from(specM8);
export const classM9 = from(specM9);

// Amtrak's (AMTK). Its locomotives are built as Britain's are (dmu-spec.ts), each with a coach behind.

/** The Siemens ALC-42 Charger, with an Amfleet II behind. */
export const classALC42: ClassArt = artFromSpec(specALC42 as unknown as DmuSpec, 'loco', 'AMTK');

/** The Siemens ACS-64, with an Amfleet I behind. */
export const classACS64: ClassArt = artFromSpec(specACS64 as unknown as DmuSpec, 'loco', 'AMTK');

/** Budd's Amfleet coaches, two together, the end of the first leading: the I, with a door at each end, and the II, with one. */
export const classAmfleet1: ClassArt = artFromSpec(specAmfleet1 as unknown as DmuSpec, 'other', 'AMTK');
export const classAmfleet2: ClassArt = artFromSpec(specAmfleet2 as unknown as DmuSpec, 'other', 'AMTK');

/** CAF's Viewliner II, as two of its baggage cars, the end of the first leading. */
export const classViewliner2: ClassArt = artFromSpec(specViewliner2 as unknown as DmuSpec, 'other', 'AMTK');

/** GE's P42DC Genesis, with an Amfleet II behind. */
export const classP42DC: ClassArt = artFromSpec(specP42DC as unknown as DmuSpec, 'loco', 'AMTK');

/** The Superliner: Amtrak's double-deck long-distance cars, seen from the end of the train. */
export const classSuperliner = from(specSuperliner);

/** The Avelia Liberty, the new Acela: a long nose, as the 810's is built (longnose.ts). */
export const classAvelia = longNose(specAvelia.model, 'other', ['AMTK'], 'AMTK');

/** Amtrak Midwest's Siemens Venture coaches, seen from the end of the train. */
export const classVenture = from(specVenture);

/** The Horizon coaches, seen from the end of the train. */
export const classHorizon = from(specHorizon);

/** The Pacific Surfliner's cab car: the California Car's body in the Surfliner's paint. */
export const classSurfliner = from(specSurfliner);

