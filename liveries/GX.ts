import type { Livery } from '../model/types';
import spec387 from '../classes/387/spec.json';
import { electrostarLivery, type SpecLivery } from './electrostar';

// Gatwick and Heathrow Express
export const GX: Record<string, Livery> = {
  // The 387 as measured (classes/387/spec.json, liveries.GX): Gatwick Express red, grey doors, the white line.
  '387': electrostarLivery(spec387.liveries.GX as SpecLivery, spec387.model.heights),
};
