import type { Lettering, Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec720 from '../classes/720/spec.json';

type Colours = { body: string; accent: string; roof: string; yellow: string; skirt: string };

/**
 * The 720's livery as measured (classes/720/spec.json, livery) in an
 * operator's colours: a pale body, the panes of each bay in one black
 * frame, an accent on the doors and on the cheeks round the screen.
 * Greater Anglia adds greys below the windows and a red wedge behind the
 * cab door; c2c a swoosh of the accent rising through the first doors.
 */
export function aventra720(c: Colours, own: 'LE' | 'CC'): Livery {
  const l = spec720.model.livery;
  const h = spec720.model.heights;
  const f = fracOf(h.bottom, h.cantrail);
  const rect = (x0: number, y0: number, x1: number, y1: number, color: string, car: 'cab' | 'next'): Swoosh => ({
    points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]],
    color,
    car,
    radius: 0.04,
  });
  const poly = (pts: number[][], color: string): Swoosh => ({ points: pts.map(([x, y]) => [x, f(y), 1] as Pt), color, radius: 0.03 });
  const cars = ['cab', 'next'] as const;
  const edge = l.nose.map(([x, y]) => [x, f(y)] as Pt);
  const cheek: Swoosh = {
    points: [
      [edge[0][0] + l.cheekW, edge[0][1], 1],
      ...edge.slice(1, -1).map(([x, y]) => [x + l.cheekW, y] as Pt),
      [edge[edge.length - 1][0] + l.cheekW, edge[edge.length - 1][1], 1],
      // Ahead of the corner, under the face's own paint.
      [edge[edge.length - 1][0] - 0.5, edge[edge.length - 1][1], 1],
      [edge[0][0] - 0.5, edge[0][1], 1],
    ],
    color: c.accent,
    radius: 0.02,
  };
  const greys: Swoosh[] = [
    poly(l.grey.wedge, '#9BA1A9'),
    rect(l.grey.from, 1.0, 24.2, l.grey.top, '#9BA1A9', 'cab'),
    rect(-0.1, 1.0, 24.2, l.grey.top, '#9BA1A9', 'next'),
    ...cars.flatMap((car) => l.foot[car].map(([a, b]) => rect(a, 1.0, b, l.foot.top, '#4C5057', car))),
    poly(l.wedge, c.accent),
  ];
  return {
    body: c.body,
    roof: c.roof,
    dome: c.roof,
    doors: c.accent,
    face: c.body,
    chin: c.skirt,
    panel: c.yellow,
    surround: '#17191C',
    glass: '#1A1E23',
    under: '#3A3C3F',
    branding: (own === 'CC' ? l.brandingCC : l.branding) as unknown as Livery['branding'],
    numbers: (l.numbers as unknown as Lettering[]).map((n) => (own === 'CC' ? { ...n, text: '720 606' } : n)),
    // The face carries the same unit's last three figures (720606 and 720610 at Grays; 720511 at Ipswich).
    frontNumber: own === 'CC' ? '606' : '511',
    bands: [{ lo: f(l.orangeLine[0]), hi: f(l.orangeLine[1]), color: '#E9802E', from: 1.2 }],
    swooshes: [
      // The skirt under the cab.
      { points: [[-1, f(0.2), 1], [-1, f(1.17), 1], [1.1, f(1.17), 1], [1.25, f(1.1), 1], [2.1, f(1.1), 1], [2.1, f(0.2), 1]], color: c.skirt, radius: 0.03 },
      ...(own === 'LE' ? greys : [poly(l.swoosh, c.accent)]),
      rect(l.strip[0], l.strip[2], l.strip[1], l.strip[3], own === 'LE' ? '#2A93DC' : '#7CC0EE', 'cab'),
      ...cars.flatMap((car) => l.bands[car].map(([a, b]) => rect(a, l.band[0], b, l.band[1], '#17191C', car))),
      cheek,
      // Over the orange line at the cab's shoulder, up to where the roof starts: Greater Anglia's red, c2c's dome.
      { ...poly(l.shoulder.pts, own === 'LE' ? c.accent : c.roof), layer: 'doors' },
    ],
  };
}
