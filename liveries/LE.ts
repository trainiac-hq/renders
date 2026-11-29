import type { Livery } from '../model/types';
import spec379 from '../classes/379/spec.json';
import { electrostarLivery, type SpecLivery } from './electrostar';
import { aventra720 } from './aventra720';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec745 from '../classes/745/spec.json';
import spec755 from '../classes/755/spec.json';

// Greater Anglia: white, red doors
export const LE: Record<string, Livery> = {
  // The 720 as measured (classes/720/spec.json); colours from the photos by eye: no clean neutral patch
  '720': aventra720({ body: '#E3E6EA', accent: '#B8152E', roof: '#4A4D54', yellow: '#F2C318', skirt: '#8B9199' }, 'LE'),
  // The FLIRTs as measured (classes/<code>/spec.json, liveries.LE).
  '745': liveryFromSpec(spec745 as unknown as DmuSpec, 'LE'),
  '755': liveryFromSpec(spec755 as unknown as DmuSpec, 'LE'),
  // The 379 as Greater Anglia last ran it (2019-21): the same paint as GN carries now.
  '379': electrostarLivery(spec379.liveries.LE as SpecLivery, spec379.model.heights),
};
