import type { Car, ClassArt, Livery, Nose, Pt, RoofItem, Swoosh } from '../model/types';
import { noseOf } from '../pipeline/shell';

// What the app's flat drawing (a train side on, while its render loads or
// when it can't) reads of a class and of a livery. The app bundles every
// one, so what that drawing has no use for stays here.

const pick = <T extends object, K extends keyof T>(from: T, keys: readonly K[]) =>
  Object.fromEntries(keys.flatMap((k) => (from[k] === undefined ? [] : [[k, from[k]]]))) as Pick<T, K>;

/** A shape smaller than this both ways (metres) is a speck in the drawing. */
const SEEN = 0.3;
/** How far a point may be from the line through its neighbours and not be missed (metres): a third of a pixel. */
const STRAIGHT = 0.012;
/** The bodyside's height, about: a livery's heights are fractions of it. */
const SIDE = 2.2;

/** What stands up off the roof far enough to be seen side on; what lies on it, and what's small, isn't. */
const onRoof = (item: RoofItem): RoofItem[] => {
  switch (item.kind) {
    case 'pantograph':
      return [item];
    case 'block':
      return item.h >= 0.08 && item.w >= 2 * SEEN ? [{ kind: 'pod', x: item.x, w: item.w }] : [];
    case 'cover':
    case 'plate':
    case 'drum':
    case 'wire':
      return [];
    case 'pod':
    case 'dome':
    case 'exhaust':
      return [pick(item, ['kind', 'x', 'w'])];
  }
};

const car = (c: Car) => ({
  ...pick(c, ['length', 'windows', 'window', 'louvres', 'under', 'bogies']),
  doors: c.doors.map((d) => pick(d, ['x', 'w', 'leaves', 'cab', 'window'])),
  ...(c.roof ? { roof: c.roof.flatMap(onRoof) } : {}),
});

/** Several outlines as one, joined by lines there and back. */
const joined = (outlines: Pt[][]): Pt[] | undefined => outlines.length ? (outlines.length === 1 ? outlines[0] : outlines.flatMap((o) => [...o, o[0], outlines[0][0]])) : undefined;

/** A long nose's front has no face of its own in the drawing: what's on its near half, as the side sees it. */
function laidOn(art: ClassArt): Partial<Nose> {
  const { form } = art;
  if (art.nose.face || !form?.front) return {};
  const n = noseOf(art, form);
  const beside = (outline: Pt[]): Pt[] => {
    const fine = outline.flatMap((p, i) => {
      const q = outline[(i + 1) % outline.length];
      const steps = Math.max(1, Math.ceil(Math.hypot((q[0] - p[0]) * form.width, q[1] - p[1]) / 0.08));
      return Array.from({ length: steps }, (_, k) => [p[0] + ((q[0] - p[0]) * k) / steps, p[1] + ((q[1] - p[1]) * k) / steps] as const);
    });
    return simple(
      fine.flatMap(([u, y]) => (u < 0.5 ? [] : [[n.P(y) + n.Q(y) * n.plan(Math.min(1, 2 * u - 1), y), y, 1] as Pt])),
      1,
    );
  };
  const near = (outlines: readonly Pt[][] | undefined) => (outlines ?? []).map(beside).filter((o) => o.length > 2);
  const { front, side } = form;
  const [windscreen, ...rest] = near(front.screens);
  return pick(
    {
      panel: joined([...near(front.panel ? [front.panel] : []), ...near(front.panels), ...(side?.panel ? [side.panel] : [])]),
      surround: joined([...near(front.dark), ...(side?.dark ?? [])]),
      windscreen,
      glazing: [...rest, ...(art.nose.glazing ?? [])],
      lights: [...near(front.lights), ...(side?.lights ?? [])],
    },
    ['panel', 'surround', 'windscreen', 'glazing', 'lights'],
  );
}

const nose = (n: Nose) => ({
  ...pick(n, ['profile', 'panel', 'surround', 'windscreen', 'glazing', 'lines', 'lights', 'buffers']),
  ...(n.face ? { face: pick(n.face, ['depth', 'bottom', 'panel', 'dark', 'gangway', 'screens', 'lights', 'lines']) } : {}),
});

export const flatArt = (art: ClassArt) => ({
  ...pick(art, ['family', 'operators', 'historical', 'articulated', 'endRadius', 'wheel', 'wheelbase', 'heights']),
  nose: { ...nose(art.nose), ...laidOn(art) },
  cab: car(art.cab),
  next: car(art.next),
});

/** The points of an outline that its straight runs need, its heights in `up` metres. */
function simple(points: Pt[], up: number): Pt[] {
  const far = (p: Pt, a: Pt, b: Pt) => {
    const [dx, dy] = [b[0] - a[0], (b[1] - a[1]) * up];
    const [ex, ey] = [p[0] - a[0], (p[1] - a[1]) * up];
    const len = Math.hypot(dx, dy);
    return len < 1e-6 ? Math.hypot(ex, ey) : Math.abs(dx * ey - dy * ex) / len;
  };
  const run = (pts: Pt[]): Pt[] => {
    if (pts.length < 3) return pts;
    const [a, b] = [pts[0], pts[pts.length - 1]];
    const off = pts.map((p) => far(p, a, b));
    const worst = off.indexOf(Math.max(...off));
    return off[worst] <= STRAIGHT ? [a, b] : [...run(pts.slice(0, worst + 1)), ...run(pts.slice(worst)).slice(1)];
  };
  // A curve between its points can't lose any.
  if (points.length < 5 || points.some((p) => p.length === 2)) return points;
  const half = points.length >> 1;
  return [...run(points.slice(0, half + 1)), ...run([...points.slice(half), points[0]]).slice(1, -1)];
}

/** The outline round discs, as its corners. */
function around(discs: readonly (readonly [number, number, number])[]): Pt[] {
  const pts = discs.flatMap(([x, y, r]) => [[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([i, j]) => [x + i * r, y + (j * r) / SIDE] as const)).sort((p, q) => p[0] - q[0] || p[1] - q[1]);
  const chain = (all: typeof pts) =>
    all.reduce<typeof pts>((hull, p) => {
      const turns = (a: typeof p, b: typeof p) => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) <= 0;
      let kept = hull;
      while (kept.length > 1 && turns(kept[kept.length - 2], kept[kept.length - 1])) kept = kept.slice(0, -1);
      return [...kept, p];
    }, []);
  return [...chain(pts).slice(0, -1), ...chain([...pts].reverse()).slice(0, -1)].map(([x, y]) => [x, y, 1]);
}

const shapes = (swooshes: readonly Swoosh[]) =>
  (['under', undefined, 'doors'] as const).flatMap((layer) =>
    swooshes.flatMap((s) => {
      if (s.layer !== layer) return [];
      const points = s.discs ? around(s.discs) : simple(s.points, SIDE);
      if (points.length < 3) return [];
      const span = (i: 0 | 1) => Math.max(...points.map((p) => p[i])) - Math.min(...points.map((p) => p[i]));
      if (span(0) < SEEN && span(1) * SIDE < SEEN) return [];
      const size = s.discs ? s.discs.reduce((sum, d) => sum + d[2], 0) / s.discs.length : s.dotFade ? (s.dotFade.from + s.dotFade.to) / 2 : s.dots;
      return [{ points, color: s.color, ...(s.car ? { car: s.car } : {}), ...(size ? { dots: Math.max(0.03, size) } : {}) }];
    }),
  );

export const flatLivery = (lv: Livery): Partial<Livery> => ({
  ...pick(lv, ['body', 'roof', 'doors', 'bands', 'windowBand', 'windowBandFrom', 'panel', 'surround', 'glass', 'gangway', 'face', 'under']),
  ...(lv.swooshes ? { swooshes: shapes(lv.swooshes) } : {}),
  ...(lv.coach ? { coach: flatLivery(lv.coach as Livery) } : {}),
});
