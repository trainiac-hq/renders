import type { Livery } from '../model/types';

/** A shape's colour: a hex, or the livery's own for one of its parts (`doors`, `under`, ...). */
export function colourOf(livery: Livery, colour: string): string {
  if (colour.startsWith('#')) return colour;
  if (colour === 'under') return livery.under ?? '#2B2E33';
  return ((livery as Record<string, unknown>)[colour] as string | undefined) ?? livery.body;
}
