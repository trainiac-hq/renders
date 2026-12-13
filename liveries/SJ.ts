import type { Livery } from '../model/types';
import spec399 from '../classes/399/spec.json';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';

// Sheffield's Supertram (SJ): its tram-trains, the only trains of its in the national timetable.

const supertram = liveryFromSpec(spec399 as unknown as DmuSpec, 'SJ');

export const SJ: Record<string, Livery> = {
  // The 399 as measured (classes/399/spec.json, liveries.SJ): the far end car is painted as the near one, reversed.
  '399': { ...supertram, swooshes: supertram.swooshes?.flatMap((s) => (s.car === 'next' ? [s, { ...s, car: 2 }] : [s])) },
};
