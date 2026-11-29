import type { Livery } from '../model/types';
import specB07 from '../classes/B07/spec.json';
import specB23 from '../classes/B23/spec.json';
import specB92 from '../classes/B92/spec.json';
import { drawn, type DrawnSpec, plain } from './drawn';

// The Docklands Light Railway.

const b07 = drawn(specB07 as unknown as DrawnSpec);

export const DL: Record<string, Livery> = { B07: b07, B23: drawn(specB23 as unknown as DrawnSpec), B92: drawn(specB92 as unknown as DrawnSpec), default: plain(b07) };
