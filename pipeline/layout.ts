import { beziers } from '../model/curve';
import type { Car, CarName, ClassArt, Livery, Pt } from '../model/types';

// Where the windows and doors are along both cars, in metres from the nose
// tip: the one reading of the class data that both the painted textures
// and the modelled glazing follow.

export const GAP = 0.7;

/**
 * The livery's line along the top of the bodyside, if it has one: the
 * band nearest the cantrail, as heights in metres.
 */
export function cantrailBand(art: ClassArt, livery: Livery): { lo: number; hi: number; color: string } | null {
  const h = art.heights;
  const bands = (livery.bands ?? []).filter((b) => carIndex(b.car) === 0 && b.lo >= 0.85 && b.from === undefined);
  if (!bands.length) return null;
  const band = bands.reduce((p, q) => (q.lo > p.lo ? q : p));
  const at = (f: number) => h.bottom + f * (h.cantrail - h.bottom);
  return { lo: at(band.lo), hi: at(band.hi), color: band.color };
}
export const nextStartOf = (art: ClassArt) => art.cab.length + (art.next.gap ?? art.gap ?? (art.articulated ? 0.35 : GAP));

/** Every car drawn, and where along the train it starts: the leading one by itself where it runs alone. */
export function carsOf(art: ClassArt): [Car, number][] {
  const gap = nextStartOf(art) - art.cab.length;
  const out: [Car, number][] = [];
  let x = 0;
  for (const car of art.single ? [art.cab] : [art.cab, art.next, ...(art.more ?? [])]) {
    if (out.length) x += car.gap ?? gap;
    out.push([car, x]);
    x += car.length;
  }
  return out;
}

/** Every cab but the leading one, the nose it has again: where its tip is, and which way that points along the train. */
export function otherCabs(art: ClassArt): { car: number; x: number; way: 1 | -1 }[] {
  return carsOf(art).flatMap(([car, x0], i) => (car.cabAt ? [{ car: i, x: car.cabAt === 'front' ? x0 : x0 + car.length, way: car.cabAt === 'front' ? (1 as const) : (-1 as const) }] : []));
}

/** Which of them a livery means: the leading car when it doesn't say. */
export const carIndex = (name: CarName | undefined): number => (name === undefined || name === 'cab' ? 0 : name === 'next' ? 1 : name);

/** A rectangle with rounded corners. */
export type Rounded = { x0: number; y0: number; x1: number; y1: number; r: number; /** A cab's own (Car.cabWindows), and the one side it's on where it isn't both. */ cab?: true; sides?: 'near' | 'far'; border?: number };

export type DoorPlace = {
  x: number;
  w: number;
  lo: number;
  hi: number;
  leaves: 1 | 2;
  cab: boolean;
  lead: boolean;
  /** Hand rails beside it: a cab door's. */
  rails: 'proud' | 'recessed' | 'none';
  /** A leaf hung outside the body: how far out, and its corners' radius. */
  hung?: number;
  /** How far in it reaches, where its class says. */
  back?: number;
  /** A leaf let into the body: how far in. */
  set?: number;
  leafRadius?: number;
  rubber?: { trailing?: number; meeting?: number; leading?: number };
  margin?: number;
  button?: { from: number; y: number; r: number };
  /** How far in it stands from the side. */
  recess: number;
};

export type Bodyside = {
  doors: DoorPlace[];
  /** Every pane on the bodysides: saloon windows, door windows, the cab's own. */
  panes: (Rounded | Pt[])[];
  /** Bars across opening windows, and between their hoppers: [x0, x1, y0, y1]. */
  bars: [number, number, number, number][];
};

const PILLAR = 0.22;
/** Half the width of a window's bar. */
const BAR = 0.02;

export function bodyside(art: ClassArt): Bodyside {
  const h = art.heights;
  const rails = art.form?.glazing === 'gasket' || art.family === 'loco' || art.family === 'hst' ? 'proud' : 'none';
  const doors: DoorPlace[] = [];
  const panes: (Rounded | Pt[])[] = [];
  const bars: Bodyside['bars'] = [];
  for (const [car, x0] of carsOf(art)) {
    for (const door of car.doors) {
      const [lo, hi] = door.span ?? [h.bottom + 0.18, door.cab ? h.window[1] + 0.12 : Math.min(h.cantrail - 0.04, h.window[1] + 0.22)];
      const place: DoorPlace = {
        x: x0 + door.x,
        w: door.w,
        lo,
        hi,
        leaves: door.leaves ?? 1,
        cab: !!door.cab,
        lead: x0 === 0,
        rails: door.cab ? (door.rails ?? rails) : 'none',
        recess: door.cab ? 0 : (art.doorRecess ?? 0),
        ...(door.hung ? { hung: door.hung, leafRadius: door.leafRadius ?? 0.03, ...(door.back ? { back: door.back } : {}) } : {}),
        ...(door.set ? { set: door.set, leafRadius: door.leafRadius ?? 0.03 } : {}),
        ...(door.rubber ? { rubber: door.rubber } : {}),
        // Only for a flush rubber: other classes that give a margin were approved built without it.
        ...(door.rubber?.flush && door.margin ? { margin: door.margin } : {}),
        ...(door.button ? { button: door.button } : {}),
      };
      doors.push(place);
      if (door.blind) continue;
      const [wlo, whi] = door.window ?? [h.window[0] + 0.08, h.window[1] - 0.02];
      const inset = door.cab ? 0.1 : 0.09;
      const half = door.w / 2;
      if (door.panes) {
        const [a, b] = door.panes;
        const r = door.paneRadius ?? art.windowRadius ?? 0.05;
        const edged = door.paneBorder ? { border: door.paneBorder } : {};
        panes.push({ x0: place.x - b, y0: wlo, x1: place.x - a, y1: whi, r, ...edged });
        if (place.leaves === 2) panes.push({ x0: place.x + a, y0: wlo, x1: place.x + b, y1: whi, r, ...edged });
      } else if (place.leaves === 2) {
        panes.push({ x0: place.x - half + inset, y0: wlo, x1: place.x - 0.06, y1: whi, r: 0.07 });
        panes.push({ x0: place.x + 0.06, y0: wlo, x1: place.x + half - inset, y1: whi, r: 0.07 });
      } else {
        panes.push({ x0: place.x - half + inset, y0: wlo, x1: place.x + half - inset, y1: whi, r: 0.07 });
      }
    }
    for (const { along, heights, radius, sides, border } of car.cabWindows ?? []) {
      panes.push({ x0: x0 + along[0], y0: heights[0], x1: x0 + along[1], y1: heights[1], r: radius, cab: true, ...(sides && sides !== 'both' ? { sides } : {}), ...(border ? { border } : {}) });
    }
    for (const [a, b] of car.hoppers?.windows ?? []) {
      const { at, split } = car.hoppers!;
      bars.push([x0 + a, x0 + b, at - BAR, at + BAR]);
      const mid = x0 + (a + b) / 2;
      if (split) bars.push([mid - BAR, mid + BAR, at, (car.window ?? h.window)[1]]);
    }
    for (const [from, to, count, heights] of car.windows) {
      const [lo, hi] = heights ?? car.window ?? h.window;
      if (count === 0) {
        panes.push({ x0: x0 + from, y0: lo, x1: x0 + to, y1: hi, r: art.windowRadius ?? 0.12 });
        continue;
      }
      const w = (to - from - PILLAR * (count - 1)) / count;
      for (let i = 0; i < count; i++) {
        const a = x0 + from + i * (w + PILLAR);
        panes.push({ x0: a, y0: lo, x1: a + w, y1: hi, r: art.windowRadius ?? 0.12 });
      }
    }
  }
  // A long nose's own glazing is laid on as decals (decals.ts) rather than cut.
  if (!art.form?.front) panes.push(...(art.nose.glazing ?? []));
  // A railcar's rear cab is its front turned round, as is a tram's, and one coupled behind it has a front of its own.
  const turned = (tip: number) => (art.nose.glazing ?? []).map((pts) => pts.map((p): Pt => (p.length === 3 ? [tip - p[0], p[1], 1] : [tip - p[0], p[1]])).reverse());
  if (art.single) panes.push(...turned(art.cab.length));
  if (!art.form?.front) {
    for (const { x, way } of otherCabs(art)) panes.push(...(way < 0 ? turned(x) : (art.nose.glazing ?? []).map((pts) => pts.map((p): Pt => (p.length === 3 ? [x + p[0], p[1], 1] : [x + p[0], p[1]])))));
  }
  return { doors, panes, bars };
}

/** A rounded rectangle as a closed polyline, anticlockwise from its bottom edge. */
export function roundedPolyline({ x0, y0, x1, y1, r }: Rounded, perCorner = 8): [number, number][] {
  const rr = Math.min(r, (x1 - x0) / 2, (y1 - y0) / 2);
  const corners: [number, number, number][] = [
    [x1 - rr, y0 + rr, -Math.PI / 2],
    [x1 - rr, y1 - rr, 0],
    [x0 + rr, y1 - rr, Math.PI / 2],
    [x0 + rr, y0 + rr, Math.PI],
  ];
  const out: [number, number][] = [];
  for (const [cx, cy, start] of corners) {
    for (let i = 0; i <= perCorner; i++) {
      const a = start + (i / perCorner) * (Math.PI / 2);
      out.push([cx + rr * Math.cos(a), cy + rr * Math.sin(a)]);
    }
  }
  return out;
}

/**
 * A closed polyline with every corner sharper than ~150° rounded off by up
 * to `radius`, since nothing on a real train has a knife-edge corner.
 */
export function fillet(pts: [number, number][], radius = 0.035, steps = 5): [number, number][] {
  const n = pts.length;
  const out: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    const [p, c, q] = [pts[(i - 1 + n) % n], pts[i], pts[(i + 1) % n]];
    const [ax, ay] = [p[0] - c[0], p[1] - c[1]];
    const [bx, by] = [q[0] - c[0], q[1] - c[1]];
    const [la, lb] = [Math.hypot(ax, ay), Math.hypot(bx, by)];
    const cos = (ax * bx + ay * by) / (la * lb || 1);
    if (la === 0 || lb === 0 || cos < -0.87) {
      out.push(c);
      continue;
    }
    const d = Math.min(radius, la / 2.5, lb / 2.5);
    const a: [number, number] = [c[0] + (ax / la) * d, c[1] + (ay / la) * d];
    const b: [number, number] = [c[0] + (bx / lb) * d, c[1] + (by / lb) * d];
    for (let k = 0; k <= steps; k++) {
      const t = k / steps;
      const u = 1 - t;
      out.push([u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]]);
    }
  }
  return out;
}

/** A closed curve of the class data as a polyline. */
export function curvePolyline(pts: Pt[], steps = 10, spacing: 'uniform' | 'chordal' = 'uniform'): [number, number][] {
  const out: [number, number][] = [];
  for (const [p1, c1, c2, p2] of beziers(pts, true, spacing)) {
    const straight = c1 === p1 && c2 === p2;
    const n = straight ? 1 : steps;
    for (let i = 0; i < n; i++) {
      const t = i / n;
      const u = 1 - t;
      out.push([
        u * u * u * p1[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p2[0],
        u * u * u * p1[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p2[1],
      ]);
    }
  }
  return out;
}
