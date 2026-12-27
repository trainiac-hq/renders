import type { Livery } from '../model/types';
import specALC42 from '../classes/ALC42/spec.json';
import specACS64 from '../classes/ACS64/spec.json';
import specAmfleet1 from '../classes/AMFLEET1/spec.json';
import specAmfleet2 from '../classes/AMFLEET2/spec.json';
import specViewliner2 from '../classes/VIEWLINER2/spec.json';
import specP42DC from '../classes/P42DC/spec.json';
import specSuperliner from '../classes/SUPERLINER/spec.json';
import specAvelia from '../classes/AVELIA/spec.json';
import specVenture from '../classes/VENTURE/spec.json';
import specHorizon from '../classes/HORIZON/spec.json';
import specSurfliner from '../classes/SURFLINER/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import { worn } from './america';

// Amtrak, by its reporting marks: longer than two letters, as America's are. No train carries its name or its logo.

export const AMTK: Record<string, Livery> = {
  // Phase VII: navy, a lighter blue behind the white sweep, a red cap over the cab (classes/ALC42/spec.json).
  ALC42: liveryFromSpec(specALC42 as unknown as DmuSpec, 'AMTK'),
  // Silver, a blue top and a red line (classes/ACS64/spec.json).
  ACS64: liveryFromSpec(specACS64 as unknown as DmuSpec, 'AMTK'),
  // Stainless, the Phase VII blue band through the windows (classes/AMFLEET1/spec.json, AMFLEET2).
  AMFLEET1: liveryFromSpec(specAmfleet1 as unknown as DmuSpec, 'AMTK'),
  AMFLEET2: liveryFromSpec(specAmfleet2 as unknown as DmuSpec, 'AMTK'),
  // Stainless with red, white and blue stripes, as delivered (classes/VIEWLINER2/spec.json).
  VIEWLINER2: liveryFromSpec(specViewliner2 as unknown as DmuSpec, 'AMTK'),
  // Phase VII, as on the Charger (classes/P42DC/spec.json).
  P42DC: liveryFromSpec(specP42DC as unknown as DmuSpec, 'AMTK'),
  // Stainless, red, white and blue stripes under the upper windows (classes/SUPERLINER/spec.json).
  SUPERLINER: worn(specSuperliner),
  // Blue over white, red along the foot, blue squares breaking up at the back (classes/AVELIA/spec.json).
  AVELIA: worn(specAvelia),
  // Amtrak Midwest: silver, a navy window band breaking into stars, a red band low (classes/VENTURE/spec.json).
  VENTURE: worn(specVenture),
  // Phase VII: a navy window band, a green wedge (classes/HORIZON/spec.json).
  HORIZON: worn(specHorizon),
  // Pacific Surfliner: blue above, silver below (classes/SURFLINER/spec.json).
  SURFLINER: worn(specSurfliner),
};
