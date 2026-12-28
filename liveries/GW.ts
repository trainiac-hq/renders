import spec57 from '../classes/57/spec.json';
import spec230 from '../classes/230/spec.json';
import spec175 from '../classes/175/spec.json';
import spec43 from '../classes/43/spec.json';
import type { Livery } from '../model/types';
import spec800 from '../classes/800/spec.json';
import specAT300 from '../classes/800/at300.json';
import { numbered } from './shared';
import spec387 from '../classes/387/spec.json';
import { electrostarLivery, type SpecLivery } from './electrostar';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec158 from '../classes/158/spec.json';
import spec150 from '../classes/150/spec.json';
import spec165 from '../classes/165/spec.json';
import spec166 from '../classes/166/spec.json';
import { liveryOf } from '../classes/bremu';
import spec769 from '../classes/769/spec.json';

// Great Western Railway: dark green; a pale green line under the windows
// of its diesel units, a gold one at the cantrail of its electrics
export const GW: Record<string, Livery> = {
  // The 800 as measured (classes/800/spec.json); the 802 is still on the shared AT300 (at300.json).
  '800': liveryFromSpec(spec800 as unknown as DmuSpec, 'GW'),
  '802': numbered(liveryFromSpec(specAT300 as unknown as DmuSpec, 'GW'), '802 101'),
  // The 57/6 as measured (classes/57/spec.json, liveries.GW).
  '57': liveryFromSpec(spec57 as unknown as DmuSpec, 'GW'),
  // The HST's power car, from a drawing (classes/43/spec.json, liveries.GW).
  '43': liveryFromSpec(spec43 as unknown as DmuSpec, 'GW'),
  // The 150 as measured (classes/150/spec.json, liveries.GW).
  '150': liveryFromSpec(spec150 as unknown as DmuSpec, 'GW'),
  // The 165 and 166 as measured (classes/<code>/spec.json, liveries.GW).
  '165': liveryFromSpec(spec165 as unknown as DmuSpec, 'GW'),
  '166': liveryFromSpec(spec166 as unknown as DmuSpec, 'GW'),
  // The 158 as measured (classes/158/spec.json, liveries.GW).
  '158': liveryFromSpec(spec158 as unknown as DmuSpec, 'GW'),
  // GWR green on the 387 (classes/387/spec.json, liveries.GW): grey door leaves with a lime line across them, a lighter green band leaning back behind the cab door and at the car's far end.
  '387': {
    ...electrostarLivery(spec387.liveries.GW as unknown as SpecLivery, spec387.model.heights),
    doorStripes: [{ from: 0, to: 0.8, lo: spec387.liveries.GW.doorLineY[0], hi: spec387.liveries.GW.doorLineY[1], color: spec387.liveries.GW.doorLine }],
  },
  // The 175 and 230 as measured (classes/<code>/spec.json, liveries.GW).
  '175': liveryFromSpec(spec175 as unknown as DmuSpec, 'GW'),
  '230': liveryFromSpec(spec230 as unknown as DmuSpec, 'GW'),
  // The 769 as measured (classes/769/spec.json, liveries.GW).
  '769': liveryOf(spec769, 'GW'),
};
