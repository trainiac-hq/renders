import type { ClassArt } from '../model/types';
import facts from './facts.json';

// What a class is, against what is published of it. A difference is worth a
// look, not always a fault: published lengths are over couplers here and
// over the body there.

export type Note = { check: string; name: string; detail: string };

/**
 * How far a car may be from a published length (metres): those over
 * couplers are longer than a drawing's car, which ends at its body, a
 * gangway or a coupler short of it at either end.
 */
const OVER = 0.6;
const UNDER = 0.85;

const published: Record<string, { lengths: number[]; also?: { lengths: number[] } }> = facts.classes;

/** A class's cars that match none of the vehicle lengths published for it (facts.json). */
export function carLengths(classCode: string, art: ClassArt): Note[] {
  const known = published[classCode];
  if (!known) return [];
  const lengths = [...known.lengths, ...(known.also?.lengths ?? [])];
  // The cars of an articulated train share their ends, and a single railcar has no next one.
  const cars = art.articulated || art.single ? (['cab'] as const) : (['cab', 'next'] as const);
  return cars.flatMap((car) => {
    const drawn = art[car].length;
    if (lengths.some((l) => drawn <= l + OVER && drawn >= l - UNDER)) return [];
    return [{ check: 'facts', name: `${car} length`, detail: `${drawn} m drawn; published ${lengths.join(', ')} m` }];
  });
}
