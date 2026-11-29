import type { Livery } from '../model/types';
import specCR4000 from '../classes/CR4000/spec.json';
import specVario from '../classes/VARIO/spec.json';
import { drawn, type DrawnSpec, plain } from './drawn';

// London Trams.

const cr4000 = drawn(specCR4000 as unknown as DrawnSpec);

export const TM: Record<string, Livery> = { CR4000: cr4000, VARIO: drawn(specVario as unknown as DrawnSpec), default: plain(cr4000) };
