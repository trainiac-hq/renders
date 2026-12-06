import spec230 from '../classes/230/spec.json';
import spec170 from '../classes/170/spec.json';
import spec175 from '../classes/175/spec.json';
import spec67 from '../classes/67/spec.json';
import spec398 from '../classes/398/spec.json';
import type { Livery } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import spec158 from '../classes/158/spec.json';
import spec153 from '../classes/153/spec.json';
import spec150 from '../classes/150/spec.json';
import { liveryOf } from '../classes/bremu';
import spec769 from '../classes/769/spec.json';
import spec197 from '../classes/197/spec.json';
import spec231 from '../classes/231/spec.json';
import spec756 from '../classes/756/spec.json';
import { fracOf } from '../model/spec';
import { soleSeam } from './shared';

// Transport for Wales: grey, red doors, red roof on the new fleet
/**
 * Transport for Wales on the 197 as measured (classes/197/spec.json,
 * livery): light grey, red doors, the windows in a black band, the cab's
 * top red down to an orange line, the gangway door red.
 */
function tfw197(): Livery {
  const l = spec197.model.livery;
  const h = spec197.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const [lo, hi] = l.joint;
  return {
    body: l.body,
    roof: l.roof,
    dome: l.dome,
    chin: l.chin,
    under: l.under,
    doors: l.red,
    // Black and yellow on the leaves' meeting edges.
    doorStripes: [
      { from: 0, to: 0.035, lo, hi, color: '#1C1C1C' },
      { from: 0.035, to: 0.07, lo, hi, color: '#E8C32A' },
    ],
    face: l.body,
    panel: 'none',
    surround: l.band,
    gangway: l.red,
    // The TfW logo, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    bands: [
      { lo: f(l.shoulder[0]), hi: f(l.shoulder[1]), color: l.red },
      { lo: f(l.shoulder[1]), hi: f(l.shoulder[1] + 0.1), color: l.red },
      { lo: f(l.shoulder[0]) - 0.012, hi: f(l.shoulder[0]), color: l.orange },
      ...soleSeam(l.sole, f),
    ],
    // The body's white comes down the cab's skirt and tapers to a point at its foot.
    swooshes: [
      // The cab's skirt is dark, the white a narrow triangle at its front corner (197003).
      { points: [[-0.5, f(0.3), 1], [-0.5, f(1.13), 1], [1.6, f(1.13), 1], [1.6, f(0.3), 1]], color: l.chin },
      { points: [[-0.5, f(1.13), 1], [1.45, f(1.13), 1], [1.1, f(1.12)], [0.75, f(1.07)], [0.45, f(0.95)], [0.35, f(0.8)], [0.28, f(0.3), 1], [-0.5, f(0.3), 1]], color: l.body },
    ],
  };
}

const metro = liveryFromSpec(spec398 as unknown as DmuSpec, 'AW');

export const AW: Record<string, Livery> = {
  // The 67 and 230 as measured (classes/<code>/spec.json, liveries.AW).
  '67': liveryFromSpec(spec67 as unknown as DmuSpec, 'AW'),
  '230': liveryFromSpec(spec230 as unknown as DmuSpec, 'AW'),
  // The 170 as it was until January 2024, as measured (classes/170/spec.json, liveries.AW).
  '170': liveryFromSpec(spec170 as unknown as DmuSpec, 'AW'),
  // The 175 as it was until Great Western took it on in the same white and red: with the operator's name.
  '175': { ...liveryFromSpec(spec175 as unknown as DmuSpec, 'GW'), branding: [{ logo: 'AW', at: [11.9, 1.5], height: 0.42 }] },
  // The 398 as measured (classes/398/spec.json, liveries.AW): Metro's scheme, its third car painted as its second.
  '398': { ...metro, swooshes: metro.swooshes?.flatMap((s) => (s.car === 'next' ? [s, { ...s, car: 2 }] : [s])) },
  // The 150 as measured (classes/150/spec.json, liveries.AW).
  '150': liveryFromSpec(spec150 as unknown as DmuSpec, 'AW'),
  // The 153 as measured (classes/153/spec.json, liveries.AW).
  '153': liveryFromSpec(spec153 as unknown as DmuSpec, 'AW'),
  // The 158 as measured (classes/158/spec.json, liveries.AW).
  '158': liveryFromSpec(spec158 as unknown as DmuSpec, 'AW'),
  '197': tfw197(),
  // The FLIRTs as measured (classes/<code>/spec.json, liveries.AW).
  '231': liveryFromSpec(spec231 as unknown as DmuSpec, 'AW'),
  '756': liveryFromSpec(spec756 as unknown as DmuSpec, 'AW'),
  // The 769 as measured (classes/769/spec.json, liveries.AW).
  '769': liveryOf(spec769, 'AW'),
};
