import type { Livery } from '../model/types';
import spec387 from '../classes/387/spec.json';
import { electrostarLivery, type SpecLivery } from './electrostar';

export const HX: Record<string, Livery> = {
  // The 387 as measured (classes/387/spec.json, liveries.HX): Heathrow Express grey with the purple panel.
  // The gangway door is black above 2.06 m (its yellow lower part is the class's byOperator face).
  '387': { ...electrostarLivery(spec387.liveries.HX as SpecLivery, spec387.model.heights), gangway: spec387.liveries.HX.doorTop },
};
