import spec800 from '../classes/800/at300.json';
import type { Livery, Pt, Swoosh } from '../model/types';
import { liveryFromSpec, type DmuSpec } from '../classes/dmu-spec';
import { fracOf } from '../model/spec';
import spec185 from '../classes/185/spec.json';
import spec397 from '../classes/397/spec.json';

/**
 * TransPennine on the 185 as measured (classes/185/spec.json, livery):
 * silver, the cab end in blues with navy rays to door 1, purple low on
 * the nose and on car 2, an orange line at the cantrail; the face yellow
 * under a black screen band. Shapes traced from the diagram.
 */
function tpe185(): Livery {
  const l = spec185.model.livery;
  const h = spec185.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const colour = l as unknown as Record<string, string>;
  const shapes = (car: 'cab' | 'next') =>
    l.shapes[car].map((s): Swoosh => ({ points: s.pts.map((p) => (p.length === 3 ? [p[0], f(p[1]), 1] : [p[0], f(p[1])]) as Pt), color: colour[s.colour], car, layer: 'under', radius: 0.02 }));
  return {
    // Logos and wordmarks, measured: the spec's model.livery.branding.
    branding: l.branding as unknown as Livery['branding'],
    numbers: l.numbers as unknown as Livery['numbers'],
    body: l.body,
    roof: l.roof,
    dome: l.dome,
    chin: l.chin,
    doors: l.doors,
    doorStripes: [-1, 1].map((side) => ({ from: side < 0 ? -0.7 : 0.67, to: side < 0 ? -0.67 : 0.7, lo: 1.22, hi: 3.18, color: l.doorEdge })),
    face: l.blue,
    panel: l.yellow,
    surround: l.black,
    glass: l.glass,
    bands: [{ lo: f(3.35), hi: f(3.385), color: l.orange }],
    swooshes: [...shapes('cab'), ...shapes('next')],
  };
}

/**
 * TransPennine on the 397 as measured (classes/397/spec.json, livery):
 * silver; the leading car's front in blues with navy rays and a purple
 * foot, re-traced from the diagram; an orange line at the cantrail.
 */
function tpe397(): Livery {
  const l = spec397.model.livery;
  const h = spec397.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const colour = l as unknown as Record<string, string>;
  const shapes = (car: 'cab' | 'next') =>
    l.shapes[car].map((s): Swoosh => ({ points: s.pts.map((p) => (p.length === 3 ? [p[0], f(p[1]), 1] : [p[0], f(p[1])]) as Pt), color: colour[s.colour], car, layer: 'under', radius: 0.02 }));
  return {
    branding: l.branding as unknown as Livery['branding'],
    numbers: l.numbers as unknown as Livery['numbers'],
    body: l.body,
    roof: l.roof,
    dome: l.dome,
    domeFrom: 3.4,
    chin: l.chin,
    under: l.under,
    doors: l.doors,
    ribbon: l.ribbon,
    face: l.blue,
    panel: 'none',
    surround: '#3A3E43',
    bands: [{ lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: l.orange }],
    swooshes: [...shapes('cab'), ...shapes('next')],
  };
}

// TransPennine Express: teal, a navy nose
export const TP: Record<string, Livery> = {
  // The 802 as measured on the 800's body (classes/800/at300.json, liveries.TP).
  '802': liveryFromSpec(spec800 as unknown as DmuSpec, 'TP'),
  '185': tpe185(),
  '397': tpe397(),
};
