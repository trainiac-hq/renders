import { climb, frontOf, sample } from '../model/curve';
import type { ClassArt, Face, Form, Heights, Pt } from '../model/types';

// The body shells as meshes. A car is one closed surface: a cross-section
// (the loading gauge's flat sides, tumblehome and roof curve) carried
// along the car, its ends shaped by a nose function x = P(y) + Q(y)·f(u).
// P is the side view's centre line, Q how far the sides of the front
// stand behind it (Form.setback), u how far across the body a point is,
// and f the plan shape between them. A flat front is the same surface
// with a small Q and a square f, so every class is built the same way.

/** Where a car's shell starts and ends, along the train. */
/** `tail`: its rear end is its nose turned round. */
export type ShellCar = { x0: number; length: number; nose: boolean; tail?: boolean; wells?: readonly (readonly [number, number])[]; crown?: readonly (readonly [number, number])[]; crownFrom?: number };

const WELL_RAMP = 0.5;
/** How far under the cantrail a well starts pressing the section down. */
const WELL_BAND = 0.15;
/** The roof's height x along a car: `roof`, or lower over a well, eased down over WELL_RAMP either side of it but not before `from`, where the nose ends, or the car's own line (Car.crown). */
export function roofAt(h: Heights, wells: readonly (readonly [number, number])[], x: number, crown?: readonly (readonly [number, number])[], from = -Infinity): number {
  if (crown) return smoothTable(crown)(x);
  let top = h.roof;
  for (const [a, b] of wells) {
    const down = Math.max(a - WELL_RAMP, Math.min(from, a - 0.1));
    const t = Math.min(1, Math.max(0, Math.min((x - down) / (a - down), (b - x + WELL_RAMP) / WELL_RAMP)));
    top = Math.min(top, h.roof - (h.roof - (h.well ?? h.roof)) * t * t * (3 - 2 * t));
  }
  return top;
}

export type Mesh = { vertices: number[]; quads: number[]; tris: number[] };

/** Defaults for classes whose form hasn't been measured: a flat front with rounded corners. */
export const defaultForm: Form = { width: 2.75, tumblehome: 0.1, setback: [[0, 0.22]], squareness: 6 };

/**
 * How a section's line is cut into pieces, in metres and radians: how long they
 * are, how many times shorter at a nose's ledge, how far the line turns in one,
 * how much longer the next may be for each metre along, the shortest there can
 * be, how far it turns at once where there's a corner, how long they are at one,
 * how closely it's read, and how many of those steps either way it's smoothed
 * over.
 */
const CUT = { pitch: 0.045, ledge: 4, turn: 0.036, grow: 0.4, least: 0.003, corner: 0.14, edge: 0.006, read: 0.001, smooth: 5 };
/** How far up from a car's foot it's stretched to reach a nose's. */
const FOOT_BAND = 0.4;
/** How far back the rows behind a nose go each time, at the least. */
const CREEP = 0.001;
/** How far the floor behind a chin turns from one row to the next, in radians. */
const RISE = 0.05;
/** How far in a side and the facet at its end are within of each other where the edge between them is eased. */
const FACET = 0.012;
/** How close together two corners are when they're one. */
const ONE_PLACE = 0.0002;
const RINGS = 80;
const END_RINGS = 14;
/** How close to a step in the body its edges' rows lie. */
const STEP_EDGE = 0.004;
const CORNER = 0.1;

export type Section = {
  /** Half width at a height, for a section whose bottom is at the body's skirt. */
  halfWidth: (y: number) => number;
  /** The closed outline, [y, z] from the bottom centre round the right side, roof and left side. */
  outline: [number, number][];
  /** How high the corners of its sides are. */
  corners: number[];
  bottom: number;
  roof: number;
};

export function section(art: ClassArt, form: Form): Section {
  // The higher of the car's crown and its cab's.
  const crown = form.section && Math.max(form.section[form.section.length - 1][1], form.mask?.section.at(-1)?.[1] ?? 0);
  if (crown !== undefined && Math.abs(crown - art.heights.roof) > 1e-6) throw new Error(`section: its crown is at ${crown} m and the roof at ${art.heights.roof}`);
  return sectionOf(art, form, form.section);
}

/** The leading car's section at its nose: its mask's, where it has one. */
export function noseSection(art: ClassArt, form: Form): Section {
  return sectionOf(art, form, form.mask?.section ?? form.section);
}

/**
 * Where a height on a nose that reaches below the skirt's foot falls on its section (`down`), and back (`up`). Drawn
 * out straight, or with Form.easedFoot by a stretch that starts at none, so no section has a corner at one height.
 */
function footStretch(h: Heights, form: Form, lowest: number): { down: (y: number) => number; up: (y: number) => number; most: number } {
  const top = h.bottom + FOOT_BAND;
  const long = top - lowest;
  if (lowest >= h.bottom) return { down: (y) => y, up: (y) => y, most: 1 };
  if (!form.easedFoot || long < FOOT_BAND * 1.001) {
    // Worked from the bottom up: rounding decides which way some quads are split, so other trains' meshes stay as they were.
    return {
      down: (y) => (y >= top ? y : h.bottom + ((y - lowest) * FOOT_BAND) / long),
      up: (y) => (y >= top ? y : lowest + ((y - h.bottom) / FOOT_BAND) * long),
      most: long / FOOT_BAND,
    };
  }
  // c(1 - exp(-long / c)) = FOOT_BAND, found by halving.
  let [a, b] = [FOOT_BAND, 100];
  for (let i = 0; i < 60; i++) {
    const c = (a + b) / 2;
    [a, b] = c * (1 - Math.exp(-long / c)) < FOOT_BAND ? [c, b] : [a, c];
  }
  const c = a;
  return {
    down: (y) => (y >= top ? y : top - c * (1 - Math.exp(-(top - y) / c))),
    up: (y) => (y >= top ? y : top + c * Math.log(1 - Math.min(top - y, FOOT_BAND) / c)),
    most: Math.min(8, Math.exp(long / c)),
  };
}

type Line = [number, number][];

function sectionOf(art: ClassArt, form: Form, curve: Pt[] | undefined): Section {
  const h = art.heights;
  let cut: { outline: Line; corners: number[] } | null = null;
  // A car's sections are joined point to point, so they're all cut at the same places along them.
  const made = () => {
    if (cut) return cut;
    const ledge = form.section || curve ? null : ledgeOf(art.nose.profile);
    // Over a well it's pressed down, and turns more sharply.
    const from = h.cantrail - WELL_BAND;
    const turn = CUT.turn * Math.min(1, ((h.well ?? h.roof) - from) / (h.roof - from));
    const { bends, lowest } = noseOf(art, form);
    const stretch = footStretch(h, form, lowest);
    const drawnOut = Math.max(1, stretch.most);
    /** How long a piece of it may be: shorter at a ledge, where the nose's foot is drawn out, and on the floor under a nose whose corners are drawn. */
    const pitch = (y: number, z: number) => {
      if (ledge && y > ledge[0] - 0.3 && y < ledge[1] + 0.35) return CUT.pitch / CUT.ledge;
      if (y < h.bottom + 1e-6) return (form.plan || form.plans) && z > 0.4 * form.width ? CUT.pitch / CUT.ledge : CUT.pitch;
      return y < h.bottom + FOOT_BAND ? CUT.pitch / drawnOut : CUT.pitch;
    };
    const base = reading(halfOf(h, form, form.section), pitch, turn);
    const read = (c: Pt[] | undefined) => (c === form.section ? base : matched(reading(halfOf(h, form, c), pitch, turn), base));
    const others = [form.section, form.mask?.section, form.mask?.rear, form.rim?.section].filter((c, i) => i === 0 || c);
    const own = read(curve);
    const [ys, zs] = [0, 1].map((k) => lookUp(own.along, own.pts.map((p) => p[k])));
    // And up the sides wherever the nose bends, so that there's a row along the car from each end of that.
    const heights = bends.map(stretch.down);
    const sides = base.pts.flatMap(([y, z], i) => (z > form.width / 4 ? [{ y, along: base.along[i] }] : []));
    const rows = heights.flatMap((y) => {
      const i = sides.findIndex((p, k) => k > 0 && sides[k - 1].y <= y && p.y > y);
      return i < 0 || y > h.cantrail ? [] : [sides[i - 1].along + ((sides[i].along - sides[i - 1].along) * (y - sides[i - 1].y)) / (sides[i].y - sides[i - 1].y)];
    });
    const half = cutsOf(others.map((c) => (c === curve ? own : read(c))), rows).map((f): [number, number] => [ys(f), zs(f)]);
    // Corners in what's upright: on a floor or a roof, a level line would run along it.
    const at = (f: number) => [0, 1].map((k) => lookUp(own.along, own.pts.map((p) => p[k]))(f));
    const upright = (f: number) => {
      const [a, b] = [at(f), at(f + 0.001)];
      return Math.abs(b[1] - a[1]) < 1.2 * Math.abs(b[0] - a[0]);
    };
    const corners = own.corners.filter((f) => upright(f) && upright(f - 0.001)).map((f) => at(f)[0]);
    cut = { outline: [...half, ...half.slice(1, -1).reverse().map(([y, z]): [number, number] => [y, -z])], corners };
    return cut;
  };
  return {
    halfWidth: widthOf(h, form, curve),
    get outline() {
      return made().outline;
    },
    get corners() {
      return made().corners;
    },
    bottom: h.bottom,
    roof: h.roof,
  };
}

/** Half a section's width by height. */
function widthOf(h: Heights, form: Form, curve: Pt[] | undefined): (y: number) => number {
  if (curve) return sectionCurve(curve, h);
  const W = form.width / 2;
  const waist = Math.min(h.window[0], h.cantrail - 0.3);
  const cant = W - form.tumblehome;
  /** How far in the side leans at the cantrail, for each metre up. */
  const lean = (1.5 * form.tumblehome) / (h.cantrail - waist);
  // How far in the sides stand below the waist, where they curve under (Form.tuck).
  const tuck = form.tuck ? smoothTable(form.tuck) : () => 0;
  return (y) => {
    if (y >= h.cantrail) {
      const t = Math.min(1, (y - h.cantrail) / (h.roof - h.cantrail));
      const p = form.roofSquareness ?? 2;
      // It starts as the side leans, or what's reflected in it would break off there.
      return cant * Math.max(0, 1 - t ** p) ** (1 / p) - lean * (h.roof - h.cantrail) * t * (1 - t) ** 2;
    }
    if (y >= waist) return W - form.tumblehome * ((y - waist) / (h.cantrail - waist)) ** 1.5;
    if (y < h.bottom + CORNER) {
      const d = h.bottom + CORNER - y;
      return W - CORNER + Math.sqrt(Math.max(0, CORNER * CORNER - d * d)) - tuck(y);
    }
    return W - tuck(y);
  };
}

/** A section's right half as [y, z], from the middle of its floor to the middle of its roof, closely. */
function halfOf(h: Heights, form: Form, curve: Pt[] | undefined): Line {
  const halfWidth = widthOf(h, form, curve);
  // A mask's crown may be lower than the roof behind it.
  const crown = curve ? curve[curve.length - 1][1] : h.roof;
  const out: Line = [[h.bottom, 0]];
  const on = (to: [number, number], halvings: number) => {
    const [y, z] = out[out.length - 1];
    if (halvings > 0 && Math.hypot(to[0] - y, to[1] - z) > CUT.read) {
      const mid = (y + to[0]) / 2;
      on([mid, halfWidth(mid)], halvings - 1);
      on(to, halvings - 1);
    } else out.push(to);
  };
  out.push([h.bottom, halfWidth(h.bottom)]);
  for (let i = 1; i < 200; i++) {
    const y = h.bottom + ((crown - h.bottom) * i) / 200;
    on([y, halfWidth(y)], 16);
  }
  on([crown, 0], 24);
  return out;
}

/**
 * Half a body's width by height, read off its section drawn as a curve from
 * the skirt's foot up to the crown. The curve must climb all the way: a
 * height it passes twice would have two widths.
 */
function sectionCurve(drawn: Pt[], h: Heights): (y: number) => number {
  // Level over the middle, where the other half of it starts, unless it'd be higher than that before it.
  const [x, y] = drawn[drawn.length - 2];
  const level = sample([...drawn, [-x, y]], 400).slice(0, 400 * (drawn.length - 1) + 1);
  const pts = level.every((p, i) => i === 0 || p[1] >= level[i - 1][1] - 1e-9) ? level : sample(drawn, 400);
  const [first, last] = [pts[0], pts[pts.length - 1]];
  if (Math.abs(first[1] - h.bottom) > 1e-6 || last[1] > h.roof + 1e-6 || Math.abs(last[0]) > 1e-6)
    throw new Error(`section: it runs from [${first}] to [${last}], not from the skirt's foot (${h.bottom} m) to a crown on the centre line (at most ${h.roof} m up)`);
  for (let i = 1; i < pts.length; i++) if (pts[i][1] < pts[i - 1][1] - 1e-9) throw new Error(`section: it turns down at ${pts[i][1].toFixed(3)} m`);
  return (y) => {
    if (y <= first[1]) return first[0];
    if (y >= last[1]) return 0;
    let lo = 0;
    let hi = pts.length - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (pts[mid][1] <= y) lo = mid;
      else hi = mid;
    }
    const t = (y - pts[lo][1]) / (pts[hi][1] - pts[lo][1] || 1);
    return Math.max(0, pts[lo][0] + (pts[hi][0] - pts[lo][0]) * t);
  };
}

/** Where a nose steps back over a bumper, nearly level and more than 0.14 m deep: the step's foot and top. */
function ledgeOf(profile: ClassArt['nose']['profile']): [number, number] | null {
  for (let i = 1; i < profile.length; i++) {
    const [x0, y0] = profile[i - 1];
    const [x1, y1] = profile[i];
    if (y0 > 0.6 && y1 > y0 && y1 < 1.6 && x1 - x0 > 0.14 && x1 - x0 > 1.9 * (y1 - y0)) return [y0, y1];
  }
  return null;
}

/** A line as it's read: its points, how far along it each of them is (0 to 1), how long a piece of it may be there, where its corners are, and where it crosses another. */
type Reading = { pts: Line; along: number[]; long: number[]; corners: number[]; crossings: number[] };

/** How a line is to be cut so that it looks as smooth as it is: into pieces as long as they may be there, or shorter where it turns, so that each turns by so much at most. Its corners stay where they are. */
function reading(line: Line, pitch: (y: number, z: number) => number, most: number): Reading {
  const pts = line.filter((p, i) => i === 0 || distance(line[i - 1], p) > 1e-9);
  const turns = turnsOf(pts);
  const ends = [0, pts.length - 1];
  // The sharpest corners first, and none too near another.
  const corners = turns.flatMap((t, i) => (t > CUT.corner ? [i] : [])).sort((i, j) => turns[j] - turns[i]);
  for (const i of corners) if (ends.every((e) => distance(pts[e], pts[i]) > CUT.least)) ends.push(i);
  ends.sort((i, j) => i - j);
  const out: Reading = { pts: [pts[0]], along: [0], long: [], corners: [], crossings: [] };
  ends.slice(1).forEach((e, k) => {
    const even = smoothed(evenly(pts.slice(ends[k], e + 1)));
    const bends = turnsOf(even);
    const step = even.map((p, i) => (i ? distance(even[i - 1], p) : 0));
    // How long a piece may be at each point, and no longer than one near by lets it.
    const long = even.map(([y, z], i) => {
      const near = [i - 2, i - 1, i, i + 1, i + 2].filter((j) => j > 0 && j < even.length - 1);
      const turn = near.reduce((sum, j) => sum + bends[j], 0) / Math.max(1e-9, near.reduce((sum, j) => sum + step[j], 0));
      return Math.min(pitch(y, z), Math.max(CUT.least, most / Math.max(1e-9, turn)));
    });
    if (k > 0) long[0] = Math.min(long[0], CUT.edge);
    if (k < ends.length - 2) long[long.length - 1] = Math.min(long[long.length - 1], CUT.edge);
    for (let i = 1; i < long.length; i++) long[i] = Math.min(long[i], long[i - 1] + CUT.grow * step[i]);
    for (let i = long.length - 2; i >= 0; i--) long[i] = Math.min(long[i], long[i + 1] + CUT.grow * step[i + 1]);
    if (!k) out.long.push(long[0]);
    out.pts.push(...even.slice(1));
    out.long.push(...long.slice(1));
    for (const d of step.slice(1)) out.along.push(out.along[out.along.length - 1] + d);
    out.corners.push(out.along[out.along.length - 1]);
  });
  const total = out.along[out.along.length - 1];
  const share = (d: number) => d / total;
  return { pts: out.pts, along: out.along.map(share), long: out.long.map(share), corners: out.corners.slice(0, -1).map(share), crossings: [] };
}

/** A section's reading, put as far along at each of its corners as another is at its own, and as that is where they cross: they're joined point to point, and the step from one to the other would fold there. */
function matched(line: Reading, other: Reading): Reading {
  const side = (r: Reading) => r.pts.flatMap(([y, z], i) => (y > r.pts[0][0] + 0.01 && z > 0.01 ? [{ y, z, along: r.along[i] }] : []));
  const [a, b] = [side(line), side(other)];
  const at = (some: typeof a, y: number) => {
    const i = Math.max(1, some.findIndex((p) => p.y >= y));
    const t = (y - some[i - 1].y) / (some[i].y - some[i - 1].y || 1);
    return { z: some[i - 1].z + (some[i].z - some[i - 1].z) * t, along: some[i - 1].along + (some[i].along - some[i - 1].along) * t };
  };
  const apart = (y: number) => at(a, y).z - at(b, y).z;
  const crossed: [number, number][] = [];
  const [from, top] = [Math.max(a[0].y, b[0].y), Math.min(a[a.length - 1].y, b[b.length - 1].y)];
  for (let y = from + 0.001, was = y; y < top; y += 0.001) {
    if (Math.abs(apart(y)) < 0.001) continue;
    if (apart(y) * apart(was) < 0) {
      let [lo, hi] = [was, y];
      for (let k = 0; k < 20; k++) {
        const mid = (lo + hi) / 2;
        if (apart(mid) * apart(lo) > 0) lo = mid;
        else hi = mid;
      }
      crossed.push([at(a, lo).along, at(b, lo).along]);
    }
    was = y;
  }
  const place = (r: Reading, f: number) => r.pts[r.along.findIndex((g) => g >= f - 1e-9)];
  const corners = line.corners.flatMap((c) => {
    const near = other.corners.map((d) => ({ d, far: distance(place(line, c), place(other, d)) })).sort((p, q) => p.far - q.far)[0];
    return near && near.far < 0.08 ? [[c, near.d]] : [];
  });
  const pairs = [[0, 0], ...corners, ...crossed, [1, 1]].sort((p, q) => p[0] - q[0]).reduce<number[][]>((kept, p) => (kept.length && Math.min(p[0] - kept[kept.length - 1][0], p[1] - kept[kept.length - 1][1]) < 0.002 ? kept : [...kept, p]), []);
  const to = (f: number) => lookUp(...([0, 1].map((k) => pairs.map((p) => p[k])) as [number[], number[]]))(f);
  const stretch = (f: number) => (to(Math.min(1, f + 0.001)) - to(Math.max(0, f - 0.001))) / (Math.min(1, f + 0.001) - Math.max(0, f - 0.001));
  return { ...line, along: line.along.map(to), long: line.long.map((l, i) => l * stretch(line.along[i])), corners: line.corners.map(to), crossings: crossed.map(([c]) => to(c)) };
}

/** A table's value between its entries, for keys that go up. */
function lookUp(keys: number[], values: number[]): (key: number) => number {
  let i = 0;
  return (key) => {
    while (i < keys.length - 2 && keys[i + 1] < key) i++;
    return values[i] + (values[i + 1] - values[i]) * Math.min(1, (key - keys[i]) / (keys[i + 1] - keys[i]));
  };
}

/** How far along some lines to cut them all, each as finely as it has to be, and at some other places. */
function cutsOf(all: Reading[], others: number[]): number[] {
  const STEPS = 8000;
  const corners = [...new Set([...all.flatMap((r) => [...r.corners, ...r.crossings]), ...others])].sort((p, q) => p - q);
  const ends = [0, ...corners.filter((c, i) => i === 0 || c - corners[i - 1] > 2 / STEPS), 1];
  const longs = all.map((r) => lookUp(r.along, r.long));
  return [
    0,
    ...ends.slice(1).flatMap((to, k) => {
      const from = ends[k];
      const n = Math.max(1, Math.ceil((to - from) * STEPS));
      const at = Array.from({ length: n + 1 }, (_, i) => from + ((to - from) * i) / n);
      const count = [0];
      at.slice(1).forEach((f, i) => count.push(count[i] + (f - at[i]) / Math.min(...longs.map((long) => long((f + at[i]) / 2)))));
      const pieces = Math.ceil(count[n] - 1e-6);
      const where = lookUp(count, at);
      return Array.from({ length: pieces }, (_, i) => (i === pieces - 1 ? to : where((count[n] * (i + 1)) / pieces)));
    }),
  ];
}

const distance = (a: [number, number], b: [number, number]) => Math.hypot(b[0] - a[0], b[1] - a[1]);

/** How far a line turns at each of its points. */
function turnsOf(pts: Line): number[] {
  const way = pts.slice(1).map((p, i) => Math.atan2(p[1] - pts[i][1], p[0] - pts[i][0]));
  return pts.map((_, i) => {
    if (i < 1 || i > pts.length - 2) return 0;
    const d = Math.abs(way[i] - way[i - 1]);
    return Math.min(d, 2 * Math.PI - d);
  });
}

/** A line with its points as far apart as it's read. */
function evenly(pts: Line): Line {
  const lengths = [0];
  for (let i = 1; i < pts.length; i++) lengths.push(lengths[i - 1] + distance(pts[i - 1], pts[i]));
  const n = Math.max(1, Math.round(lengths[lengths.length - 1] / CUT.read));
  let j = 0;
  return Array.from({ length: n + 1 }, (_, k): [number, number] => {
    const d = (lengths[lengths.length - 1] * k) / n;
    while (j < pts.length - 2 && lengths[j + 1] < d) j++;
    const t = (d - lengths[j]) / (lengths[j + 1] - lengths[j]);
    return [pts[j][0] + (pts[j + 1][0] - pts[j][0]) * t, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * t];
  });
}

/** A line whose slight bends are rounded: each point's the middle of those either side of it. */
function smoothed(pts: Line): Line {
  return pts.map((_, i) => {
    const reach = Math.min(CUT.smooth, i, pts.length - 1 - i);
    const some = pts.slice(i - reach, i + reach + 1);
    return [0, 1].map((k) => some.reduce((sum, p) => sum + p[k], 0) / some.length) as [number, number];
  });
}

/**
 * A smooth curve through a table of [x, y] by monotone cubic interpolation
 * (Fritsch–Carlson): no creases at the entries, which would show as ripples
 * in the paint's reflections, and no overshoot between them. Flat beyond
 * the ends.
 */
export function smoothTable(table: readonly (readonly [number, number])[]): (x: number) => number {
  const n = table.length;
  if (n === 1) return () => table[0][1];
  const xs = table.map((p) => p[0]);
  const ys = table.map((p) => p[1]);
  const slopes = xs.slice(1).map((x, i) => (ys[i + 1] - ys[i]) / (x - xs[i]));
  const m = xs.map((_, i) => {
    if (i === 0) return slopes[0];
    if (i === n - 1) return slopes[n - 2];
    const [a, b] = [slopes[i - 1], slopes[i]];
    return a * b <= 0 ? 0 : (2 * a * b) / (a + b);
  });
  return (x: number) => {
    if (x <= xs[0]) return ys[0];
    if (x >= xs[n - 1]) return ys[n - 1];
    let i = 0;
    while (x > xs[i + 1]) i++;
    const h = xs[i + 1] - xs[i];
    const t = (x - xs[i]) / h;
    const t2 = t * t;
    const t3 = t2 * t;
    return (
      (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h * m[i + 1]
    );
  };
}

/** A nose bends where it turns by as much as this within so many metres; and it's cut level at each corner in it, where it turns by so much at once, and each time it has turned so much more, but no closer together than this. It's cut this far either side of a corner too: that's all that's shaded as if it were round. */
const BEND = { turn: 0.2, within: 0.03, corner: 0.26, each: 0.1, apart: 0.004, beside: 0.006 };
/** And as seen from above. */
const PLAN_BEND = { ...BEND, each: 0.2, apart: 0.009 };

/** The heights a nose's line bends at, of those it's known at. */
function bendsOf(front: (y: number) => number, known: number[], bend: typeof BEND): number[] {
  const ys = [...new Set(known)].sort((a, b) => a - b).filter((y, i, all) => i === 0 || y - all[i - 1] > 1e-6);
  const way = ys.slice(1).map((y, i) => Math.atan2(front(y - 1e-7) - front(ys[i] + 1e-7), y - ys[i]));
  const turns = ys.map((y, i) => (i > 0 && i < way.length && y > ys[0] + bend.within / 2 && y < ys[ys.length - 1] - bend.within / 2 ? Math.abs(way[i] - way[i - 1]) : 0));
  const out: number[] = [];
  const clear = (y: number) => out.every((level) => Math.abs(level - y) >= bend.apart);
  // The sharpest corners first, each in the middle of its turn.
  const within = (y: number) => {
    const some: number[][] = [];
    for (let j = 0; j < turns.length; j++) if (turns[j] > 0 && Math.abs(ys[j] - y) < bend.apart / 2) some.push([ys[j], turns[j]]);
    return some;
  };
  const total = (some: number[][]) => some.reduce((a, [, t]) => a + t, 0);
  const corners = ys.map(within).filter((some) => total(some) > bend.corner);
  for (const some of corners.sort((p, q) => total(q) - total(p))) {
    const y = some.reduce((a, [at, t]) => a + at * t, 0) / total(some);
    if (clear(y)) out.push(y);
  }
  const sharp = [...out];
  let turned = 0;
  ys.forEach((y, i) => {
    const near = turns.filter((_, j) => Math.abs(ys[j] - y) < bend.within / 2).reduce((a, b) => a + b, 0);
    turned = near > bend.turn && out.every((level) => Math.abs(level - y) >= bend.apart / 2) ? turned + turns[i] : 0;
    if (turned < bend.each || !clear(y)) return;
    out.push(y);
    turned = 0;
  });
  for (const y of sharp.flatMap((y) => [y - bend.beside, y + bend.beside])) if (out.every((level) => Math.abs(level - y) > 0.004)) out.push(y);
  return out.sort((a, b) => a - b);
}

/** Over how many metres either side a nose is settled into its full width, and no more than how much of its setback; and where it's read for that, and how much each place counts. */
const SETTLE = (() => {
  const steps = Array.from({ length: 13 }, (_, i) => (i - 6) / 6.5);
  const bells = steps.map((t) => 1 + Math.cos(Math.PI * t));
  const total = bells.reduce((a, b) => a + b, 0);
  return { reach: 0.2, most: 0.35, steps, weights: bells.map((b) => b / total) };
})();

const smoother = (t: number) => {
  const u = Math.min(1, Math.max(0, t));
  return u * u * u * (u * (u * 6 - 15) + 10);
};

/** The one line of a swept front's red edge (Form.sweep.edge): at a height, how far out it is, and how far back from the nose tip. */
export function redEdge({ line, out, under, depth }: NonNullable<Form['sweep']>['edge']) {
  const across = smoothTable(out);
  const [widest] = out.reduce((a, b) => (b[1] > a[1] ? b : a));
  return {
    across,
    /** The height of the edge's lower run, round the corner and under the lamps, by metres out. */
    under: smoothTable(under),
    /** How far back the lower run is, by metres out, over the stretch it's given for. */
    depth: ((t) => (a: number) => (a > depth[0][0] && a < depth[depth.length - 1][0] ? t(a) : null))(smoothTable(depth)),
    /** How far out the skin is read at: below its widest the edge turns in under the lamps, over a side that carries straight on down to the skirt. */
    side: (y: number) => across(Math.max(y, widest)),
    back: (y: number) => line.back - (y < line.at ? line.below[0] * (line.at - y) ** line.below[1] : line.above[0] * (y - line.at) ** line.above[1]),
  };
}

/** A swept front's side curve as read, kept by form: the nose is asked for over and over, and reading it is slow. */
const swept = new WeakMap<
  Form,
  {
    readings: Map<number, (u: number) => number>;
    inverses: Map<number, number[]>;
    lower: { widest: readonly [number, number]; points: { a: number; y: number; off: number }[] } | null;
  }
>();

/** The nose function's parts for a class: its centre line and setback, by height. */
export function noseOf(art: ClassArt, form: Form) {
  const profile = art.nose.profile;
  const sampled = climb(profile, 64);
  const ys = sampled.map((p) => p[1]);
  const [lo, hi] = [Math.min(...ys), Math.max(...ys)];
  const roofStart = profile[profile.length - 1][0];
  const front = frontOf(sampled, roofStart);
  const P = (y: number) => front(Math.min(hi - 1e-4, Math.max(lo + 1e-4, y)));
  const Q = smoothTable(form.setback);
  const { squareness } = form;
  const m = typeof squareness === 'number' ? () => squareness : smoothTable(squareness);
  const plans = form.plans ?? (form.plan && [{ y: (art.heights.bottom + art.heights.cantrail) / 2, plan: form.plan }]);
  const plan = plans ? plansOf(plans, form.width, Q) : null;
  const { hollow } = form;
  const depth = hollow ? smoothTable(hollow.depth) : () => 0;
  const half = hollow ? smoothTable(hollow.half) : () => 0;
  const deepAt = ys.filter((y) => depth(y) > 1e-3);
  const [deepFrom, deepTo] = [Math.min(...deepAt), Math.max(...deepAt)];
  // A plan pointed in the middle (squareness under 2) is rounded off there over `centre` (Form.centre), so it has no crease down it.
  const c = form.centre ?? 0;
  const norm = Math.sqrt(1 + c * c) - c;
  const rounded = (u: number) => (c ? (Math.sqrt(u * u + c * c) - c) / norm : u);
  const unrounded = (r: number) => (c ? Math.sqrt((r * norm + c) ** 2 - c * c) : r);
  const power = (f: number, y: number) => unrounded(Math.max(0, 1 - (1 - Math.min(1, Math.max(0, f))) ** 2) ** (1 / m(y)));
  const { sweep } = form;
  const drawnAt = plan?.at ?? ((u: number, y: number) => 1 - Math.sqrt(Math.max(0, 1 - rounded(Math.min(1, u)) ** m(y))));
  const edge = sweep && redEdge(sweep.edge);
  const halfAt = sweep && noseHalfWidth(art, form);
  // Read at each height as far along as puts the skin on the red edge's depth.
  let kept = swept.get(form);
  if (!kept) swept.set(form, (kept = { readings: new Map(), inverses: new Map(), lower: null }));
  const { readings, inverses } = kept;
  const read = (u: number, y: number) => {
    let table = readings.get(y);
    if (!table) {
      const { as } = sweep!.edge;
      const wanted = Math.min(0.98, Math.max(0.02, (edge!.back(y) - P(y)) / Q(y)));
      let [low, high] = [0, 1];
      for (let i = 0; i < 30; i++) {
        const mid = (low + high) / 2;
        if (drawnAt(mid, y) < wanted) low = mid;
        else high = mid;
      }
      const held = smoother((3.45 - y) / 0.35);
      const from = as + (edge!.side(y) / halfAt!(y) - as) * held;
      const to = as + (low - as) * held;
      readings.set(y, (table = smoothTable([[0, 0], [from * 0.7, from * 0.7 + (to - from) * 0.5], [from, to], [1, 1]])));
    }
    return table(u);
  };
  // Below the edge the red is one surface from it to the skirt: the drawn nose, moved back by what the edge stands behind it.
  const skirt = Math.min(lo, art.heights.bottom);
  const drawnX = (a: number, y: number) => P(y) + Q(y) * drawnAt(Math.min(1, a / halfAt!(y)), y);
  const lowerRun = () => {
    const widest = sweep!.edge.under[sweep!.edge.under.length - 1];
    const points = Array.from({ length: 129 }, (_, i) => {
      // Closer together towards the side, where the run turns up.
      const a = widest[0] * (1 - (1 - i / 128) ** 2);
      const y = edge!.under(a);
      const deep = edge!.depth(a) ?? (i < 128 ? drawnX(a, y) : P(y) + Q(y) * drawnAt(read(a / halfAt!(y), y), y));
      return { a, y, off: deep - drawnX(a, y) };
    });
    return { widest, points };
  };
  /** How far the red stands behind the drawn nose, `a` metres out and under the edge's widest. */
  const behind = (a: number, y: number) => {
    const { widest, points } = (kept.lower ??= lowerRun());
    const [out, top] = widest;
    const eased = (t: number) => t * t * (3 - 2 * t);
    const rise = Math.max(0, y - skirt);
    // Outside the edge's widest it goes as at the widest, dying away as the side above does.
    const side = (w: number) => Q(top) * (drawnAt(read(w / halfAt!(top), top), top) - drawnAt(w / halfAt!(top), top));
    const beyond = a > out ? side(a) / side(out) : 1;
    a = Math.min(a, out);
    let [near, off] = [Infinity, 0];
    for (let i = 1; i < points.length; i++) {
      const [p, q] = [points[i - 1], points[i]];
      const [da, dy] = [q.a - p.a, q.y - p.y];
      const k = Math.min(1, Math.max(0, ((a - p.a) * da + (y - p.y) * dy) / (da * da + dy * dy || 1)));
      const gap = Math.hypot(a - p.a - k * da, y - p.y - k * dy);
      if (gap < near) [near, off] = [gap, p.off + (q.off - p.off) * k];
    }
    // Above the edge there's only the recess, hung off the edge.
    return beyond * (y >= edge!.under(a) ? off : off * eased(rise / (rise + near || 1)));
  };
  const at = !sweep
    ? drawnAt
    : (u: number, y: number) => {
        const v = Math.min(1, u);
        if (y >= sweep.edge.under[sweep.edge.under.length - 1][1]) return drawnAt(read(v, y), y);
        return drawnAt(v, y) + behind(v * halfAt!(y), y) / Q(y);
      };
  const across = !sweep
    ? (plan?.across ?? power)
    : (f: number, y: number) => {
        // Closer together towards the side, where the curve turns fastest.
        const u = (i: number) => 1 - (1 - i / 256) ** 2;
        const key = Math.round(y * 2000);
        let row = inverses.get(key);
        if (!row) inverses.set(key, (row = Array.from({ length: 257 }, (_, i) => at(u(i), key / 2000))));
        let [low, high] = [0, 256];
        while (high - low > 1) {
          const mid = (low + high) >> 1;
          if (row[mid] < f) low = mid;
          else high = mid;
        }
        const t = Math.min(1, Math.max(0, (f - row[low]) / Math.max(1e-9, row[high] - row[low])));
        return u(low) + (u(high) - u(low)) * t;
      };
  const facets = facetsOf(form, P);
  return {
    P,
    Q,
    facets,
    bends: bendsOf(P, ys, BEND),
    /**
     * How much of its width a long nose has at (x, y), of what's drawn: a
     * little less, just ahead of where it's come to its full width and just
     * behind that. What's reflected in it would turn a sharp corner there otherwise.
     */
    settled: (x: number, y: number) => {
      const q = Q(y);
      const reach = Math.min(SETTLE.most, SETTLE.reach / Math.max(1e-4, q));
      const f = (x - P(y)) / Math.max(1e-4, q);
      const t = (f - (1 - 2 * reach)) / reach;
      if (t <= 0 || t >= 3) return 1;
      const spread = reach * (t < 1 ? t * t * (3 - 2 * t) : 1);
      return SETTLE.weights.reduce((sum, w, i) => sum + w * across(f + spread * SETTLE.steps[i], y), 0) / across(f, y);
    },
    /** How far the front's middle is set back at (y, z) (Form.hollow). */
    hollow: (y: number, z: number) => (hollow ? depth(y) * eased((half(y) - Math.abs(z)) / hollow.ease) : 0) + (facets?.at(y, z) ?? 0) - (form.flatten ? straight(form.flatten.height, y) * straight(form.flatten.across, Math.abs(z)) : 0),
    /** How far (y, z) is inside what's hollowed out, and how far in it's cut along it: where it slopes down. */
    hollowed: (y: number, z: number) => half(y) - Math.abs(z) - 3 * Math.max(0, y - deepTo, deepFrom - y),
    edges: hollow && hollow.ease < 0.1 ? [0, 0.15, 0.3, 0.5, 0.7, 0.85, 1].map((t) => t * hollow.ease) : [],
    lowest: Math.min(lo, art.heights.bottom),
    /** How far back from the centre line the front is, as a fraction of Q, at u across from it, at a height. */
    plan: at,
    /** The inverse: how far across a point is that stands `f` of Q back. */
    across,
    /** Where its plan bends. */
    planBends: plan?.bends ?? null,
  };
}

/** A table read straight from entry to entry, and held past its ends. */
function straight(table: readonly (readonly [number, number])[], x: number): number {
  let i = 0;
  while (i < table.length && !(table[i][0] >= x)) i++;
  if (i === 0) return table[0][1];
  if (i === table.length) return table[i - 1][1];
  const [[a, p], [b, q]] = [table[i - 1], table[i]];
  return p + ((q - p) * (x - a)) / Math.max(1e-9, b - a);
}

/** How far under its lowest crease a faceted front runs back to the profile. */
const TUCK = 0.04;

/** A front of flat faces that meet at creases (Form.facets): how far each place stands from the front's profile, and the lines the mesh is cut along so that its creases are crisp. */
function facetsOf(form: Form, P: (y: number) => number) {
  if (!form.facets) return null;
  const { creases, edge, round, tab } = form.facets;
  const lines = creases.map((c) => ({ h: c.map(([z, h]) => [z, h] as const), x: c.map(([z, , x]) => [z, x] as const) }));
  const at = (y: number, z: number) => {
    const across = Math.abs(z);
    const inside = eased((straight(edge, y) - across) / round);
    if (!inside) return 0;
    const pts = lines.map((l) => [straight(l.h, across), straight(l.x, across)] as const);
    const [first, last] = [pts[0], pts[pts.length - 1]];
    /** x on the faces, or on the tab's where (y, z) is on it. */
    const faces = (at: number, plain: number) => {
      if (!tab || at < tab.x[0][0]) return plain;
      return plain + (straight(tab.x, at) - plain) * eased((straight(tab.half, at) - across) / round);
    };
    if (y <= first[0]) return (first[1] - P(first[0])) * eased(1 - (first[0] - y) / TUCK) * inside;
    if (y >= last[0]) return (faces(last[0], last[1]) - P(last[0])) * eased(1 - (y - last[0]) / round) * inside;
    return (faces(y, straight(pts, y)) - P(y)) * inside;
  };
  const cuts = [
    ...lines.map((l, i) => ({ measure: (y: number, z: number) => y - straight(l.h, Math.abs(z)), levels: i === 0 ? [-TUCK, -TUCK / 2, 0, round] : [-round, 0, round] })),
    ...(tab ? [{ measure: (y: number, z: number) => Math.abs(z) - straight(tab.half, y), levels: [-round, -round / 2, 0] }] : []),
    { measure: (y: number, z: number) => Math.abs(z) - straight(edge, y), levels: [-round, -round / 2, 0, round] },
  ];
  return { at, cuts };
}

/** A front's plan as drawn (Form.plan), both ways; and where it bends, as some levels of a measure of it. */
type Plan = { at: (u: number, y: number) => number; across: (f: number, y: number) => number; bends: { measure: (u: number, y: number) => number; levels: number[] } };

/** A column of a table: an array, or one whose entries are worked out as they're read. */
type Column = { length: number; at: (i: number) => number | undefined };

/** A table's value for keys that go up, and the number of the entry that's just before it. */
function readOff(keys: Column, values: Column, key: number): { value: number; entry: number } {
  let [a, b] = [0, keys.length - 1];
  while (b - a > 1) {
    const mid = (a + b) >> 1;
    if (keys.at(mid)! < key) a = mid;
    else b = mid;
  }
  const [from, to, low, high] = [keys.at(a)!, keys.at(b)!, values.at(a)!, values.at(b)!];
  const t = Math.min(1, Math.max(0, (key - from) / (to - from || 1)));
  return { value: low + (high - low) * t, entry: a + t };
}

/** A front's plans at heights (Form.plans): each point of one runs straight to the same point of the next, if that has as many; `width` is the car's, and `setback` how far back its corners are. */
function plansOf(drawn: { y: number; plan: Pt[] }[], width: number, setback: (y: number) => number): Plan {
  const EACH = 24;
  const read = drawn.map(({ y, plan }) => {
    const pts = sample(plan, EACH);
    return { y, u: pts.map((p) => p[0]), v: pts.map((p) => p[1]) };
  });
  const same = read.findIndex((p) => p.u.length !== read[0].u.length);
  // Asked of one height after another, many times each.
  let here: { y: number; u: Column; v: Column } = { ...read[0], y: Number.NaN };
  const rowAt = (y: number): { u: Column; v: Column } => {
    if (y === here.y) return here;
    const k = read.findIndex((p) => p.y >= y);
    const [lo, hi] = k < 0 ? [read[read.length - 1], read[read.length - 1]] : [read[Math.max(0, k - 1)], read[k]];
    // One plan, or past the first or last of them: there's nothing to mix.
    if (lo === hi) return lo;
    const t = Math.min(1, Math.max(0, (y - lo.y) / (hi.y - lo.y || 1)));
    // Only a few of a row's entries are read at a height, so none is mixed until it is.
    const mix = (p: number[], q: (i: number) => number): Column => ({ length: p.length, at: (i) => p[i] + (q(i) - p[i]) * t });
    const paired = lo.u.length === hi.u.length;
    const u = paired ? mix(lo.u, (i) => hi.u[i]) : lo.u;
    here = { y, u, v: mix(lo.v, paired ? (i) => hi.v[i] : (i) => readOff(hi.u, hi.v, lo.u[i]).value) };
    return here;
  };
  const clamped = (f: number) => Math.min(1, Math.max(0, f));
  // Where each bends, as how far out the same point of the middle one is.
  const alike = read.slice(0, same < 0 ? undefined : same);
  const middle = alike[alike.length >> 1].u.map((u) => (u * width) / 2);
  const measure = ({ u, v }: { u: Column; v: Column }, at: number) => {
    const { entry } = readOff(u, v, clamped(at));
    const k = Math.min(middle.length - 2, Math.floor(entry));
    return middle[k] + (middle[k + 1] - middle[k]) * (entry - k);
  };
  const turns = alike.flatMap((row) => bendsOf((z) => readOff(row.u, row.v, (2 * z) / width).value * setback(row.y), row.u.map((u) => (u * width) / 2), PLAN_BEND).map((z) => measure(row, (2 * z) / width)));
  const levels = turns.sort((p, q) => p - q).reduce<number[]>((kept, e) => (kept.length && e - kept[kept.length - 1] < 0.004 ? kept : [...kept, e]), []);
  return {
    at: (u, y) => readOff(rowAt(y).u, rowAt(y).v, clamped(u)).value,
    across: (f, y) => readOff(rowAt(y).v, rowAt(y).u, clamped(f)).value,
    bends: { measure: (u, y) => measure(rowAt(Math.min(y, alike[alike.length - 1].y)), u), levels },
  };
}

/** How wide the step is from a raised face down to the doorway in it (m). */
const DOOR_STEP = 0.003;

/**
 * A broad rise in a front (Face.swell): how far it brings the surface forward
 * at (y, z), given the surface without it, and the lines it creases along.
 */
function swellOf(swell: NonNullable<Face['swell']>, base: (y: number, z: number) => number) {
  const { sides, dies, blend, door } = swell;
  const [[y0, x0], [y1, x1]] = swell.face;
  const [[cy, cx], [y2, x2]] = swell.top;
  const [sag, corner, radius] = swell.arc;
  const crown = sides.map(([y, a]) => [y, a] as const);
  const foot = sides.map(([y, , b]) => [y, b] as const);
  const widest = sides[sides.length - 1][1];
  const clamped = (v: number) => Math.min(1, Math.max(0, v));
  const drop = (z: number) => sag * Math.min(Math.abs(z) / widest, 1) ** 2 + corner * clamped((Math.abs(z) - widest + radius) / radius) ** 2;
  const edge = (z: number) => y1 - drop(z);
  const top = Array.from({ length: 101 }, (_, i) => {
    const u = i / 100;
    const [p, q, r] = [(1 - u) ** 2, 2 * u * (1 - u), u ** 2];
    return [p * y1 + q * cy + r * y2, p * x1 + q * cx + r * x2] as const;
  });
  const line = (y: number) => x0 + ((x1 - x0) * (y - y0)) / (y1 - y0);
  const lead = base(y0, 0) - x0;
  const raised = (y: number, z: number): number => {
    if (y <= dies || y >= y2) return 0;
    const [a, b] = [straight(crown, y), straight(foot, y)];
    const t = 1 - clamped((Math.abs(z) - a) / (b - a));
    if (t === 0) return 0;
    let proud: number;
    if (y < y0) proud = (lead * (y - dies)) / (y0 - dies);
    else {
      const inner = Math.min(a, Math.abs(z));
      const crest = edge(inner);
      const wanted = y <= crest ? line(y) : straight(top, y + drop(inner)) + line(crest) - x1;
      proud = base(y, inner) - wanted;
      // Rounded into the roof where its top comes down to it.
      if (y > crest && Math.abs(proud) < blend) proud = (proud + blend) ** 2 / (4 * blend);
      proud = Math.max(proud, 0);
    }
    if (door) proud *= Math.max(clamped((Math.abs(z) - door[0]) / DOOR_STEP), clamped((y - door[1]) / DOOR_STEP + 1));
    // A narrow side is flat across: curved, it'd have nothing but the mesh's odd points to be curved through.
    return proud * t ** (1 + clamped((b - a - 0.03) / 0.03));
  };
  // Closed lines in [across, y] on one side, running over the centre line where they cross it.
  const across = -0.5;
  const up = Array.from({ length: 60 }, (_, i) => dies + ((edge(widest) - dies) * i) / 59);
  const over = Array.from({ length: 40 }, (_, i) => (straight(crown, edge(widest)) * (39 - i)) / 39);
  const lines: [number, number][][] = [[[across, dies], ...up.map((y): [number, number] => [straight(crown, y), y]), ...over.map((z): [number, number] => [z, edge(z)]), [across, y1]]];
  // And the foot of its sides where they're steep, or the mesh's own rows would cross them raggedly; higher up they're broad, and a line there folds the roof.
  const bend = sides[sides.length - 2][0];
  const flank = Array.from({ length: 30 }, (_, i) => dies + ((bend - dies) * i) / 29);
  lines.push([[across, dies], ...flank.map((y): [number, number] => [straight(foot, y), y]), [across, bend]]);
  if (door) {
    const [half, high] = door;
    for (const [w, h] of [[half, high - DOOR_STEP], [half + DOOR_STEP, high]]) lines.push([[across, dies - 0.05], [w, dies - 0.05], [w, h], [across, h]]);
  }
  return { raised, lines };
}

/** The lines seen from ahead that a front's surface creases along, to be shaded sharp. */
export const creasesOf = (art: ClassArt) => (art.nose.face?.swell ? swellOf(art.nose.face.swell, () => 0).lines : []);

/**
 * The leading car's nose as a field: for a point (y, z) on the front, how
 * far back from the nose tip the surface is there, or null outside the
 * body. The same surface `shell` builds, for placing things on it.
 */
export function noseField(art: ClassArt, form: Form): (y: number, z: number) => number | null {
  const n = noseOf(art, form);
  const [halfWidth, footIn] = [noseHalfWidth(art, form), footOf(form)];
  const base = (y: number, z: number) => {
    const hw = halfWidth(y) * (1 - footIn(y));
    return n.P(y) + n.Q(y) * n.plan(Math.abs(z) / Math.max(1e-4, hw), y) + n.hollow(y, z);
  };
  const swell = art.nose.face?.swell ? swellOf(art.nose.face.swell, base) : null;
  return (y, z) => {
    if (y < n.lowest || y > art.heights.roof) return null;
    const hw = halfWidth(y) * (1 - footIn(y));
    if (Math.abs(z) > hw) return null;
    return base(y, z) - (swell?.raised(y, z) ?? 0);
  };
}

/** A hollow front that's cut (Form.hollow) at heights a little apart, from its foot to where it dies out: half its width there, and how far back it's set. */
export function hollowRows(form: Form): { y: number; half: number; depth: number }[] {
  if (!form.hollow?.cut) return [];
  const { depth, half } = form.hollow;
  const [d, w] = [smoothTable(depth), smoothTable(half)];
  const [from, to] = [depth[0][0], depth[depth.length - 1][0]];
  const rows = Array.from({ length: Math.ceil((to - from) / 0.025) + 1 }, (_, i) => Math.min(to, from + i * 0.025)).map((y) => ({ y, half: w(y), depth: d(y) }));
  return rows.filter((r) => r.depth > 0.015);
}

/**
 * Half the leading car's width at a height on its nose, but for how its foot
 * comes in (noseSlim). The shell
 * stretches heights near the bottom down to the nose's lowest point, so a
 * height there is first taken back to the section height it came from.
 */
export function noseHalfWidth(art: ClassArt, form: Form): (y: number) => number {
  const sec = noseSection(art, form);
  const h = art.heights;
  // noseOf's `lowest`, without building the rest of the nose: the classes call this as they load.
  const lowest = Math.min(h.bottom, ...climb(art.nose.profile, 64).map((p) => p[1]));
  const { down } = footStretch(h, form, lowest);
  return (y) => sec.halfWidth(down(y));
}

/** How much of its width a nose's side comes in by at a height (Form.foot). */
function footOf(form: Form): (y: number) => number {
  if (!form.foot) return () => 0;
  const depth = smoothTable(form.foot.in);
  return (y) => depth(y) / (form.width / 2);
}

/** How much of its width a leading nose has at (x back from the tip, y), where its foot comes in (Form.foot): the shell and what's laid on it both narrow by this. */
export function noseSlim(art: ClassArt, form: Form): (x: number, y: number) => number {
  if (!form.foot) return () => 1;
  const [n, footIn, to] = [noseOf(art, form), footOf(form), form.foot.to];
  return (x, y) => 1 - footIn(y) * (1 - eased((x - n.Q(y)) / (to - n.Q(y))));
}

type Vec = [number, number, number];
const minus = (p: Vec, q: Vec): Vec => [p[0] - q[0], p[1] - q[1], p[2] - q[2]];
const cross = (p: Vec, q: Vec): Vec => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];

/** From 0 to 1 as t goes from 0 to 1, and slowly at both ends. */
const eased = (t: number) => {
  const k = Math.min(1, Math.max(0, t));
  return k * k * (3 - 2 * k);
};

/** A mesh's thinnest face: how wide it is (its area over its longest edge) and where, in the 32 bits Blender gets it in. */
export function thinnestFace({ vertices, quads, tris }: Mesh): { width: number; at: Vec } {
  const points = new Float32Array(vertices);
  const point = (i: number): Vec => [points[3 * i], points[3 * i + 1], points[3 * i + 2]];
  let thinnest = { width: Infinity, at: point(0) };
  const measure = (a: Vec, b: Vec, c: Vec, d: Vec) => {
    const [p, q] = [minus(c, a), minus(d, b)];
    const area = Math.hypot(...cross(p, q)) / 2;
    const longest = Math.max(...[minus(b, a), minus(c, b), minus(d, c), minus(a, d)].map((e) => Math.hypot(...e)));
    const width = longest > 0 ? area / longest : 0;
    if (width < thinnest.width) thinnest = { width, at: a };
  };
  for (let i = 0; i < quads.length; i += 4) measure(point(quads[i]), point(quads[i + 1]), point(quads[i + 2]), point(quads[i + 3]));
  // A triangle is a quad whose last two corners are one.
  for (let i = 0; i < tris.length; i += 3) measure(point(tris[i]), point(tris[i + 1]), point(tris[i + 2]), point(tris[i + 2]));
  return thinnest;
}

/** A car whose cab is at its rear as it would be the other way round. */
function turnedCar({ wells, crown, ...car }: ShellCar): ShellCar {
  const flip = (spans: readonly (readonly [number, number])[]) => spans.map(([a, b]) => [car.length - b, car.length - a] as const).reverse();
  return { ...car, nose: true, tail: false, ...(wells ? { wells: flip(wells) } : {}), ...(crown ? { crown: crown.map(([x, y]) => [car.length - x, y] as const).reverse() } : {}) };
}

/** A car's mesh turned round where it stands. */
function turned({ vertices, quads, tris }: Mesh, car: ShellCar): Mesh {
  return {
    vertices: vertices.map((v, i) => (i % 3 === 0 ? 2 * car.x0 + car.length - v : v)),
    quads: inGroups(quads, 4).flatMap((q) => q.reverse()),
    tris: inGroups(tris, 3).flatMap((t) => t.reverse()),
  };
}

/** A corner of a car's end: which of the lines out from its middle it's on, how far it may be moved, where it is on the end before that's shaped, and where it ends up. */
type Corner = { line: number; give: number; y: number; z: number; place: (y: number, z: number) => Vec };
/** A corner's moved to where the end's cut if that's this close, or this much of the way to the next corner; and one this close is as good as there. */
const SNAP = { most: 0.002, share: 0.3, touch: 0.0002 };

/** A mesh whose end's faces are cut along some levels of a measure of it: of its height, where the nose bends, say. An edge there would be a saw's otherwise, along one face and then another. */
function levelled({ vertices, quads, tris }: Mesh, corners: Map<number, Corner>, measure: (y: number, z: number) => number, levels: number[]): Mesh {
  const out = [...vertices];
  const set = (v: number, c: Corner) => {
    corners.set(v, c);
    [out[3 * v], out[3 * v + 1], out[3 * v + 2]] = c.place(c.y, c.z);
  };
  /** The place between two that's at a level. */
  const between = (a: Corner, b: Corner, level: number): Corner => {
    const at = (t: number): [number, number] => [a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t];
    const up = measure(a.y, a.z) < level;
    let [lo, hi] = [0, 1];
    for (let k = 0; k < 40; k++) {
      const mid = (lo + hi) / 2;
      if (measure(...at(mid)) < level === up) lo = mid;
      else hi = mid;
    }
    const [y, z] = at((lo + hi) / 2);
    return { ...a, line: -1, y, z };
  };
  let faces = [...inGroups(quads, 4), ...inGroups(tris, 3)];
  const split = new Set<number[]>();
  for (const level of levels) {
    const above = new Map([...corners].map(([v, c]) => [v, measure(c.y, c.z) - level]));
    // The nearest to it on each line out from the middle is put on it.
    const nearest = new Map<number, number>();
    for (const [v, c] of corners) {
      const d = Math.abs(above.get(v)!);
      const other = nearest.get(c.line);
      if (c.line >= 0 && d < c.give && (other === undefined || d < Math.abs(above.get(other)!))) nearest.set(c.line, v);
    }
    for (const [v, c] of corners) if (Math.abs(above.get(v)!) < SNAP.touch && c.give > SNAP.touch) nearest.set(-1 - v, v);
    for (const v of new Set(nearest.values())) {
      const c = corners.get(v)!;
      // Up or across, whichever way the measure changes more.
      const [down, up, near, far] = [[-1, 0], [1, 0], [0, -1], [0, 1]].map(([y, z]) => ({ ...c, y: c.y + y * 5 * c.give, z: c.z + z * 5 * c.give }));
      const at = (q: Corner) => measure(q.y, q.z) - level;
      const [lo, hi] = Math.abs(at(up) - at(down)) >= Math.abs(at(far) - at(near)) ? [down, up] : [near, far];
      if (at(lo) * at(hi) >= 0) continue;
      set(v, { ...between(lo, hi, level), line: c.line });
      above.set(v, 0);
    }
    const cuts = new Map<string, number>();
    const key = (a: number, b: number) => (a < b ? `${a} ${b}` : `${b} ${a}`);
    const cut = (a: number, b: number) => {
      const k = key(a, b);
      const had = cuts.get(k);
      if (had !== undefined) return had;
      const v = out.length / 3;
      out.push(0, 0, 0);
      set(v, between(corners.get(a)!, corners.get(b)!, level));
      cuts.set(k, v);
      return v;
    };
    const next: number[][] = [];
    for (const f of faces) {
      const hs = f.map((v) => above.get(v));
      if (hs.includes(undefined) || !hs.some((h) => h! > SNAP.touch) || !hs.some((h) => h! < -SNAP.touch)) {
        next.push(f);
        continue;
      }
      const [over, under]: [number[], number[]] = [[], []];
      f.forEach((v, i) => {
        const [h, w] = [hs[i]!, (i + 1) % f.length];
        if (h >= -SNAP.touch) over.push(v);
        if (h <= SNAP.touch) under.push(v);
        if (Math.min(Math.abs(h), Math.abs(hs[w]!)) > SNAP.touch && h * hs[w]! < 0) [over, under].forEach((side) => side.push(cut(v, f[w])));
      });
      for (const side of [over, under]) {
        next.push(side);
        split.add(side);
      }
      split.delete(f);
    }
    // What's beside a face that was cut has the new corner too.
    faces = next.map((f) => {
      const g = f.flatMap((v, i) => {
        const m = cuts.get(key(v, f[(i + 1) % f.length]));
        return m === undefined ? [v] : [v, m];
      });
      if (g.length === f.length) return f;
      split.delete(f);
      split.add(g);
      return g;
    });
  }
  const point = (v: number): Vec => [out[3 * v], out[3 * v + 1], out[3 * v + 2]];
  /** How wide the thinnest is of some triangles. */
  const thinnest = (some: number[][]) => Math.min(...some.map(([a, b, c]) => {
    const [p, q, r] = [point(a), point(b), point(c)];
    const [d, e] = [minus(q, p), minus(r, p)];
    return Math.hypot(...cross(d, e)) / Math.max(Math.hypot(...d), Math.hypot(...e), Math.hypot(...minus(r, q)), 1e-12);
  }));
  /** A face as triangles, from whichever of its corners makes the least thin ones. */
  const fan = (f: number[]) => {
    const ways = f.map((_, k) => Array.from({ length: f.length - 2 }, (_, i) => [f[k], f[(k + i + 1) % f.length], f[(k + i + 2) % f.length]]));
    let [best, width] = [ways[0], thinnest(ways[0])];
    for (const way of ways.slice(1)) {
      const other = thinnest(way);
      if (other > width) [best, width] = [way, other];
    }
    return best;
  };
  const done = faces.flatMap((f) => (split.has(f) && f.length > 3 ? fan(f) : [f]));
  return { vertices: out, quads: done.filter((f) => f.length === 4).flat(), tris: done.filter((f) => f.length === 3).flat() };
}

/**
 * One car's shell. Its front is the class's nose when `nose` is set, else
 * a flat end like its rear, the corners rounded by the class's end radius.
 */
export function shell(art: ClassArt, form: Form, car: ShellCar, firstWheel: number): Mesh {
  if (car.tail && !car.nose) return turned(shell(art, form, turnedCar(car), firstWheel), car);
  const sec = section(art, form);
  const h = art.heights;
  // The front cap's section: the cab's own, where its mask is wider than the
  // car behind it, or at a plain end the moulding round it; and the rear cap's.
  const rim = form.rim ? { ...sectionOf(art, form, form.rim.section), to: form.rim.length } : null;
  const mask = form.mask ? { ...noseSection(art, form), to: form.mask.to, rearByTo: form.mask.rearByTo, rear: form.mask.rear ? sectionOf(art, form, form.mask.rear).outline : null } : null;
  const own = car.nose ? mask : rim;
  const cap = own ?? sec;
  const tail = rim ?? sec;
  // A hollow with walls too steep to mesh is cut into the shell afterwards (blender/body.py `hollow_cutter`).
  const n = noseOf(art, form.hollow?.cut ? { ...form, hollow: undefined } : form);
  // Cars end square: the roof's edge barely eased, the sides' corner tight.
  const endR = art.endRadius ?? 0.06;
  const outline = sec.outline;
  // The middle that the caps' rings shrink to is clear of where a nose bends.
  const clear = (y: number) => Math.min(0.06, ...n.bends.map((b) => Math.abs(b - y)));
  const centre = Array.from({ length: 41 }, (_, k) => (h.bottom + h.roof) / 2 + (k % 2 ? 0.01 : -0.01) * Math.ceil(k / 2)).reduce((a, b) => (clear(b) > clear(a) + 1e-9 ? b : a));

  // A flat end: the roof edge rounded by the end radius, the sides by a
  // tight corner. x is measured back from the end.
  const endP = (y: number) => {
    const top = h.roof - endR;
    if (y <= top) return 0;
    const d = y - top;
    return endR - Math.sqrt(Math.max(0, endR * endR - d * d));
  };
  const endF = (u: number) => 1 - Math.sqrt(Math.max(0, 1 - Math.min(1, u) ** 8));
  const end = (y: number, z: number, at: Section) => endP(y) + 0.06 * endF(Math.abs(z) / Math.max(1e-4, at.halfWidth(y)));

  // Where the car ends lean in, no point stands further out than the facet there: its whole row is drawn in with the outermost. The edge it makes up the side is eased a little.
  const leant = (z: number, x: number, y: number) => {
    if (!art.ends) return z;
    const { from, in: depth, corner, top } = art.ends;
    const away = Math.min(car.nose ? Infinity : x, car.tail ? Infinity : car.length - x);
    const reach = top === undefined ? 1 : Math.min(1, (top - y) / (top - h.bottom));
    const d = depth * Math.max(0, reach - Math.max(0, away) / from);
    const half = form.width / 2;
    if (corner || top !== undefined || y < h.window[0]) return z * (1 - d / half);
    const [side, facet] = [Math.max(1e-4, sec.halfWidth(y)), half - d];
    const near = d > 0 ? Math.max(0, FACET - Math.abs(side - facet)) / FACET : 0;
    return (z * (Math.min(side, facet) - (near * near * FACET) / 4)) / side;
  };

  // Under the nose the shell can come lower than the skirt (a fairing or
  // the valance over the coupler); it rises back to the skirt before the
  // first wheel. Heights near the bottom are stretched down to meet it.
  const remapBottom = (y: number, bottom: number) => footStretch(h, form, bottom).up(y);
  /** The height that's drawn down to this one on a nose. */
  const unmapBottom = footStretch(h, form, n.lowest).down;
  // Over a well the roof comes down, and over a hump up: heights from just under the cantrail up are pressed or drawn out to meet it.
  const inBand = (y: number) => y > h.cantrail - WELL_BAND;
  let noseEnd: number | null = null;
  const topAt = car.crown
    ? smoothTable(car.crown)
    : (x: number) => {
        noseEnd ??= car.nose ? Math.max(...cap.outline.filter(([y]) => inBand(y)).map(([y, z]) => front(y, z))) : -Infinity;
        // A nose that goes on past the start of a well goes down into it.
        return roofAt(h, car.wells ?? [], x, undefined, car.wells?.some(([a]) => a < noseEnd! + 0.1) ? -Infinity : noseEnd);
      };
  if (car.crownFrom !== undefined && !car.crown) throw new Error('crownFrom: the car has no crown for it to start');
  const remapTop = (y: number, top: number) => {
    const from = car.crownFrom ?? h.cantrail - WELL_BAND;
    if (top === h.roof || y <= from) return y;
    return from + ((y - from) * (top - from)) / (h.roof - from);
  };
  /** How far across its front a place is. The middle of the crown is at its edge, as those beside it are. */
  const acrossAt = (y: number, z: number) => {
    const half = cap.halfWidth(y);
    return half < 1e-6 ? 1 : Math.abs(z) / Math.max(1e-4, half);
  };
  const front = (y: number, z: number) => {
    if (!car.nose) return end(y, z, cap);
    const yy = remapBottom(y, n.lowest);
    return n.P(yy) + n.Q(yy) * n.plan(acrossAt(y, z), yy) + n.hollow(yy, z) - (swell?.raised(yy, z) ?? 0);
  };
  const swell = car.nose && art.nose.face?.swell ? swellOf(art.nose.face.swell, (y, z) => n.P(y) + n.Q(y) * n.plan(acrossAt(y, z), y) + n.hollow(y, z)) : null;
  const lowerFront = Math.max(...cap.outline.filter(([y]) => y < h.bottom + FOOT_BAND).map(([y, z]) => front(y, z)));
  const flat = !!art.nose.face;
  const chinLine = form.chin?.line;
  const chinEnd = chinLine?.[chinLine.length - 1][0] ?? form.chin?.to ?? Math.max(lowerFront + 0.3, Math.min(lowerFront + (flat ? 0.8 : 1.5), firstWheel));
  // A long nose's valance ends under the nose itself, ahead of the lower front's corners, and so does a face's whose corners are deep.
  const corners = flat && !!form.chin && form.chin.to < lowerFront + 0.2;
  const chinX = (flat && !corners) || !form.chin ? lowerFront : 0;
  const chinStart = chinLine?.[0][0] ?? Math.max(chinX, chinEnd - (form.chin?.ramp ?? (flat ? 0.3 : Infinity)));
  const drawn = chinLine && smoothTable(chinLine);
  // Or one whose underside is all but level as far as that.
  const level = !flat && !!form.chin && n.P(n.lowest) > chinStart - 0.01 && n.P(n.lowest) - n.P(n.lowest + 0.1) > 0.6;
  const deep = !!car.nose && (corners || level || !!form.chin?.deep);
  // A mask comes down to its own foot, and ends there.
  const maskEnd = mask && car.nose ? Math.max(mask.to, ...cap.outline.map(([y, z]) => front(y, z))) + 1e-3 : null;
  const bottomAt = (x: number) => {
    if (maskEnd !== null) return x <= maskEnd ? n.lowest : h.bottom;
    if (!car.nose || n.lowest >= h.bottom || x <= chinStart) return car.nose ? n.lowest : h.bottom;
    if (drawn) return Math.max(n.lowest, Math.min(h.bottom, drawn(Math.min(x, chinEnd))));
    const t = Math.min(1, (x - chinStart) / (chinEnd - chinStart));
    return n.lowest + (h.bottom - n.lowest) * t * t * (3 - 2 * t);
  };

  // A long nose's valance rises steeply just behind the nose's own lower
  // corners. The rows it lifts leave the front cap where the rise starts,
  // all at one place along, and widen with the nose on from there: a grid
  // that shears up the edge and never folds. Above them the rows ease back
  // to leaving it where the nose ends.
  const swept = !!car.nose && !flat && !!form.chin && !deep;
  const lifted = (y: number) => (swept ? Math.max(0, Math.min(1, (h.bottom + 0.75 - y) / 0.35)) : 0);
  /** How much of its width the nose has come to at x, on the row that starts at this height. */
  const come = (x: number, y: number) => {
    const yy = remapBottom(y, bottomAt(x));
    return n.across((x - n.P(yy)) / Math.max(1e-4, n.Q(yy)), yy);
  };
  const leaves = (y: number, z: number) => {
    const x = capAt(y, z)[0];
    return x > chinStart || lifted(y) > 0 ? x + (chinStart - x) * lifted(y) : x;
  };
  // The floor's points are drawn in with its edges, not stopped at them: those would land on one another, and the faces between them have no area.
  const narrowed = (y: number, z: number, x: number) => (lifted(y) > 0 ? z * come(x, y) : z);
  // Across a deep-cornered face the foot already rises: at each place, to
  // the height the valance's end has that far back, or a little further
  // where that's all but upright.
  const further = chinEnd - chinStart < 0.1 ? 0.03 : 0;
  const footAcross = (y: number, z: number) => {
    if (!deep) return n.lowest;
    const u = Math.abs(z) / Math.max(1e-4, cap.halfWidth(y));
    const under = (foot: number) => bottomAt(n.P(foot) + n.Q(foot) * n.plan(u, foot) + n.hollow(foot, z) + further) > foot;
    let [lo, hi] = [n.lowest, n.lowest];
    while (hi < h.bottom && under(hi)) [lo, hi] = [hi, Math.min(h.bottom, hi + 0.005)];
    for (let k = 0; k < 24; k++) {
      const mid = (lo + hi) / 2;
      if (under(mid)) lo = mid;
      else hi = mid;
    }
    return hi;
  };
  // Cutting along levels asks after the same corners at every level. Where one is rests only on what's fixed above, so it can be kept.
  const placed = new Map<number, Map<number, readonly [number, number]>>();
  const capAt = (y: number, z: number) => {
    let row = placed.get(y);
    if (!row) placed.set(y, (row = new Map()));
    let at = row.get(z);
    if (!at) row.set(z, (at = placeAt(y, z)));
    return at;
  };
  const placeAt = (y: number, z: number): [number, number] => {
    if (!deep) return [front(y, z), car.nose ? remapBottom(y, n.lowest) : y];
    const at = remapBottom(y, footAcross(y, z));
    return [n.P(at) + n.Q(at) * n.plan(acrossAt(y, z), at) + n.hollow(at, z), at];
  };
  const capOutline = cap.outline.map(([y, z]) => [y, narrowed(y, z, leaves(y, z))] as const);

  const vertices: number[] = [];
  const add = (x: number, y: number, z: number) => {
    vertices.push(car.x0 + x, y, z);
    return vertices.length / 3 - 1;
  };
  const quads: number[] = [];
  const tris: number[] = [];
  const P = outline.length;
  const ring = (indices: number[], prev: number[]) => {
    for (let i = 0; i < P; i++) quads.push(prev[i], prev[(i + 1) % P], indices[(i + 1) % P], indices[i]);
  };

  const rings = form.hollow?.fine || form.facets ? RINGS * 2 : RINGS;
  // Front cap: rings shrinking to a pole at the section's middle, each
  // point pushed forward or back by the nose function.
  const frontRings: number[][] = [];
  const settled = (x: number, y: number) => (car.nose && !flat ? n.settled(x, y) : 1);
  const noseSlimmed = noseSlim(art, form);
  /** How much of its width there is of it at its foot. */
  const slim = (x: number, y: number) => (car.nose ? noseSlimmed(car.tail ? Math.min(x, car.length - x) : x, y) : 1);
  const onFront = (y: number, z: number): Vec => {
    const [x, at] = capAt(y, z);
    return [x, remapTop(at, topAt(x)), leant(z * settled(x, at) * slim(x, at), x, at)];
  };
  /** The corners of its two ends. */
  const ends = [new Map<number, Corner>(), new Map<number, Corner>()] as const;
  /** A cap's k-th ring of so many: the first is small, round its middle, and the last its edge. Where its corners would be all but in one place, they're one. */
  const capRing = (round: readonly (readonly [number, number])[], k: number, of: number, place: (y: number, z: number) => Vec, corners: Map<number, Corner>) => {
    const size = (j: number) => 1 - (1 - j / of) ** (of > END_RINGS ? 1.6 : 2);
    const r = size(k);
    const out: number[] = [];
    // A nose's shrink as they are on it, where its foot is drawn down: as they are before that, they'd be all aslant there.
    const [from, to] = place === onFront && car.nose && !deep ? [(y: number) => remapBottom(y, n.lowest), unmapBottom] : [(y: number) => y, (y: number) => y];
    round.forEach(([y, z], i) => {
      const [yy, zz] = [to(centre + (from(y) - centre) * r), z * r];
      const at = place(yy, zz);
      const same = k < of && [out[i - 1], i === round.length - 1 ? out[0] : undefined].find((v) => v !== undefined && Math.hypot(vertices[3 * v] - car.x0 - at[0], vertices[3 * v + 1] - at[1], vertices[3 * v + 2] - at[2]) < ONE_PLACE);
      if (same) {
        out.push(same);
        return;
      }
      const v = add(...at);
      out.push(v);
      const next = round[(i + 1) % round.length];
      const gap = Math.min(r * Math.hypot(next[0] - y, next[1] - z), (r - size(k - 1)) * Math.hypot(y - centre, z));
      const there = (a: number, b: number): Vec => {
        const p = place(a, b);
        return [car.x0 + p[0], p[1], p[2]];
      };
      corners.set(v, { line: i, give: Math.min(SNAP.most, SNAP.share * gap), y: yy, z: zz, place: there });
    });
    return out;
  };
  const pole = add(front(centre, 0), remapBottom(centre, bottomAt(0)), 0);
  for (let k = 1; k <= rings; k++) frontRings.push(capRing(capOutline, k, rings, onFront, ends[0]));
  for (let i = 0; i < P; i++) tris.push(pole, frontRings[0][(i + 1) % P], frontRings[0][i]);
  for (let k = 1; k < rings; k++) ring(frontRings[k], frontRings[k - 1]);

  // Along the car: stations spaced finely near the front, where the nose
  // still curves, then evenly. Each outline point runs from where the
  // front cap left it to where the rear cap takes it.
  const left = cap.outline.map(([y, z]) => leaves(y, z));
  const startX = [...left];
  const rear = (y: number, z: number): [number, number] => {
    if (!car.tail) return [car.length - end(y, z, tail), y];
    const [x, at] = capAt(y, z);
    return [car.length - x, at];
  };
  const endX = tail.outline.map(([y, z]) => rear(y, z)[0]);
  // How low the body comes at a place along it: a tail's as its nose's.
  const footAt = (x: number) => bottomAt(car.tail ? Math.min(x, car.length - x) : x);
  if (car.wells?.length || car.crown) {
    // Over a well the roof drops along the car, so each row across the band it
    // presses down must be level: the nose (or end) reaches the crown's centre
    // ahead of the points beside it, and a row starting there would twist. The
    // band's rows start behind the last of them and end ahead of the first.
    const band = outline.map(([y]) => inBand(y));
    const s0 = Math.max(...startX.filter((_, i) => band[i]));
    const s1 = Math.min(...endX.filter((_, i) => band[i]));
    band.forEach((b, i) => {
      if (b) [startX[i], endX[i]] = [s0, s1];
    });
  }
  // Behind a deep face each row stays as low as it left the face till the foot has come up to it, or eases up to the foot if that was higher already.
  const foot = cap.outline.map(([y, z]) => footAcross(y, z));
  const rowFoot = (i: number, x: number) => {
    if (!deep) return footAt(x);
    const low = Math.min(0, foot[i] - bottomAt(left[i]));
    return Math.max(foot[i], footAt(x) + low * (1 - eased(Math.min(x - left[i], car.tail ? endX[i] - x : Infinity) / 0.2)));
  };
  // How far behind a nose the rows are level in the roof's band, and over its floor, and how many more there are on the way.
  const behind = Math.max(...startX.map((x, i) => x - left[i]));
  const low = left.filter((_, i) => outline[i][0] < h.bottom + FOOT_BAND);
  const under = !car.nose || swept || n.lowest >= h.bottom ? 0 : Math.max(...low) - Math.min(...low);
  const extra = car.nose && !own && Math.max(behind, under) > 0.02 ? Math.ceil(Math.max(behind, under) / 0.05) : 0;
  const floorFrom = Math.max(...low) + CREEP * extra;
  /** Where a row gets to by the last of those. */
  const roofward = (y: number) => (behind ? eased((y - (h.cantrail - WELL_BAND)) / 0.6 + 1) : 0);
  const onFrom = (i: number) => left[i] + extra * (0.025 + (CREEP - 0.025) * Math.max(lifted(outline[i][0]), roofward(outline[i][0])));
  // A short section (a tram's middle one) is fine all along.
  const short = Math.min(1, car.length / 2);
  const fineTo = car.nose ? Math.max(...startX) + 2 : short;
  const rearFine = car.tail ? fineTo : short;
  const steep = (!flat || deep) && form.chin;
  const run = (from: number, to: number, by: (x: number) => number) => {
    const out: number[] = [];
    for (let x = from; x < to; x += by(x)) out.push(x);
    return out;
  };
  // Each run stops a little short of where the next starts, or rounding can put a row on top of another.
  const even = [
    ...run(0, fineTo - 1e-3, (x) => (steep ? 0.03 : car.nose && (x < (flat ? 0 : 2 * SETTLE.reach) || x < chinEnd - lowerFront + 0.15) ? 0.025 : 0.08)),
    ...run(fineTo, car.length - rearFine - 1e-3, () => (car.crown ? 0.1 : 0.4)),
    ...run(car.length - rearFine, car.length - (rim ? 1e-3 : -1e-9), () => 0.08),
    // One right up to where a moulding round its end starts.
    ...(rim ? [car.length] : []),
  ];
  // Where the floor rises behind a chin there's one just as it starts to, and one more each time it's turned a little, so that it's round.
  const floor = cap.outline.findIndex(([y], i) => y > h.bottom + 1e-6 && i > 0);
  const floorX = extra && under ? floorFrom : onFrom(floor);
  const turning: number[] = swept ? [0.003] : [];
  if (car.nose && !car.tail && maskEnd === null && n.lowest < h.bottom) {
    let way = 0;
    for (let x = chinStart; x < chinEnd; x += 0.0005) {
      const now = Math.atan2(bottomAt(x + 0.0005) - bottomAt(x), 0.0005);
      const along = ((x - floorX) * car.length) / (endX[floor] - floorX);
      if (Math.abs(now - way) < RISE || along < (turning.at(-1) ?? 0.003) + 0.003) continue;
      turning.push(along);
      way = now;
    }
  }
  // And down into a well, and up out of it.
  const [bandStart, bandEnd] = [Math.max(...startX) + CREEP * extra, Math.min(...endX)];
  for (const [a, b] of car.wells ?? []) {
    for (const x of [...run(a - WELL_RAMP, a + 0.05, () => 0.04), ...run(b - 0.05, b + WELL_RAMP + 0.05, () => 0.04)]) {
      const along = ((x - bandStart) * car.length) / (bandEnd - bandStart);
      if (along > 0.02 && along < car.length - 0.02) turning.push(along);
    }
  }
  // And close ones over a near-upright step in the car's own roof line, or it comes out ragged.
  const crown = car.crown ?? [];
  for (let k = 1; k < crown.length; k++) {
    const [[a, p], [b, q]] = [crown[k - 1], crown[k]];
    if (Math.abs(q - p) <= 3 * (b - a)) continue;
    for (const x of run(a - 0.01, b + 0.01, () => 0.004)) {
      const along = ((x - bandStart) * car.length) / (bandEnd - bandStart);
      if (along > 0.003) turning.push(along);
    }
  }
  const clearOf = (all: number[], x: number) => all.every((e) => Math.abs(e - x) > 0.0025);
  const stations = turning.reduce((all, x) => (clearOf(all, x) ? [...all, x] : all), even).sort((p, q) => p - q);
  const span = car.length;
  let prev = frontRings[rings - 1];
  if (own) {
    // The mask runs back to its end, then steps in to the car's own section.
    const ends = Math.max(own.to, ...startX) + 1e-3;
    const last = (car.nose && mask?.rear) || own.outline;
    const step = (at: (i: number) => [x: number, y: number, z: number]) => {
      const row = last.map((_, i) => {
        const [x, y, z] = at(i);
        return add(x, remapTop(remapBottom(y, bottomAt(x)), topAt(x)), z);
      });
      ring(row, prev);
      prev = row;
    };
    // Rows just short of the step and just past it, so that its edges shade within a few millimetres.
    for (const t of [0.2, 0.4, 0.6, 0.8, 1])
      step((i) => {
        const reached = car.nose && mask?.rearByTo ? Math.min(ends, Math.max(mask.to, startX[i] + 0.05)) : ends;
        const f = t * Math.max(0.8, 1 - STEP_EDGE / (reached - startX[i]));
        const x = startX[i] + (reached - startX[i]) * f;
        const [a, b] = [cap.outline[i], last[i]];
        return [x, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
      });
    for (const [x, from] of [[ends, last], [ends + 1e-3, outline], [ends + 1e-3 + STEP_EDGE, outline]] as const) step((i) => [x, ...from[i]]);
    startX.fill(ends + 1e-3 + STEP_EDGE);
  }
  // Where the rear moulding starts, the car's own section stops short of it.
  const stop = rim ? car.length - rim.to : null;
  const lay = (at: (i: number) => number) => {
    const row = outline.map(([y, z], i) => {
      const x = at(i);
      const up = remapBottom(y, rowFoot(i, x));
      return add(x, remapTop(up, topAt(x)), leant(narrowed(y, z, x) * settled(x, up) * slim(x, up), x, y));
    });
    ring(row, prev);
    prev = row;
  };
  if (extra) {
    // Rows on the way from a nose to where they're level, under the roof that a well presses down and over the floor that rises behind a chin, or they'd fold there. Those between them keep up.
    const roof = Math.max(...startX) + CREEP * extra;
    startX.forEach((_, i) => {
      const y = outline[i][0];
      const on = onFrom(i);
      const up = Math.max(0, roof - on) * roofward(y);
      const down = under ? (floorFrom - on) * eased((h.bottom + FOOT_BAND - y) / 0.6 + 1) : 0;
      startX[i] = Math.max(left[i] + CREEP * extra, on + up + down);
    });
    for (let k = 1; k <= extra; k++) lay((i) => left[i] + ((startX[i] - left[i]) * k) / extra);
  }
  for (let j = 1; j < stations.length; j++) {
    // Points keep their place in the fine front region, then spread to reach the rear cap.
    lay((i) => startX[i] + (((stop === null ? endX[i] : stop - 1e-3) - startX[i]) * stations[j]) / span);
  }
  if (stop !== null) {
    for (const at of [tail.outline.map(() => stop), endX]) {
      const row = tail.outline.map(([y, z], i) => add(at[i], remapTop(y, topAt(at[i])), z));
      ring(row, prev);
      prev = row;
    }
  }

  const onRear = (y: number, z: number): Vec => {
    const [x, at] = rear(y, z);
    return [x, remapTop(at, topAt(car.length)), leant(z * (car.tail ? slim(x, at) : 1), x, at)];
  };
  // Rear cap, mirrored: rings shrinking to a pole.
  const endRings = car.tail ? rings : END_RINGS;
  for (let k = endRings - 1; k >= 1; k--) {
    const row = capRing(tail.outline, k, endRings, onRear, ends[1]);
    ring(row, prev);
    prev = row;
  }
  const back = add(rear(centre, 0)[0], centre, 0);
  for (let i = 0; i < P; i++) tris.push(back, prev[i], prev[(i + 1) % P]);

  /** Where a place on the front cap is seen from ahead, as [across, up]. */
  const inFrontView = (y: number, z: number): [number, number] => {
    const [x, at] = capAt(y, z);
    return [Math.abs(z) * settled(x, at) * slim(x, at), remapTop(at, topAt(x))];
  };
  // A nose is cut level where it bends, and either end where its section has a corner, which runs on over the corner of the end; and a nose along the edge of what's hollowed out of it.
  const cutEnd = (mesh: Mesh, corners: Map<number, Corner>, nose: boolean | undefined, at: Section) => {
    const levels = [...(nose ? n.bends : []), ...at.corners.map((y) => (nose ? remapBottom(y, n.lowest) : y))].sort((p, q) => p - q);
    let level = levelled(mesh, corners, (y, z) => (nose ? capAt(y, z)[1] : y), levels);
    if (nose && n.planBends) {
      const { measure, levels: across } = n.planBends;
      // Just under its crown they run out to its edge.
      level = levelled(level, corners, (y, z) => measure(acrossAt(y, z), capAt(y, z)[1]) - 2 * Math.max(0, y - (h.roof - 0.045)), across);
    }
    if (nose) for (const smooth of swell?.lines ?? []) {
      const measure = (y: number, z: number) => inside(smooth, ...inFrontView(y, z));
      level = followed(levelled(level, corners, measure, [0]), corners, measure);
    }
    if (nose) for (const { measure, levels: at } of n.facets?.cuts ?? []) level = levelled(level, corners, (y, z) => measure(capAt(y, z)[1], z), at);
    return nose && n.edges.length ? levelled(level, corners, (y, z) => n.hollowed(capAt(y, z)[1], z), n.edges) : level;
  };
  return withoutSlivers(tidied(cutEnd(cutEnd(tidied({ vertices, quads, tris }), ends[0], car.nose, cap), ends[1], car.tail, tail)));
}

/** How far a mesh's edges along a line may cut across its curve (m), and how near a corner is to count as on it. */
const FOLLOW = { off: 0.0001, on: 2e-4 };

/** Halves the edges along where `measure` is 0 until they lie on the curve, however tightly it turns. */
function followed({ vertices, quads, tris }: Mesh, corners: Map<number, Corner>, measure: (y: number, z: number) => number): Mesh {
  const out = [...vertices];
  let faces = [...inGroups(quads, 4), ...inGroups(tris, 3)];
  const on = new Set([...corners].filter(([, c]) => Math.abs(measure(c.y, c.z)) < FOLLOW.on).map(([v]) => v));
  const key = (a: number, b: number) => (a < b ? `${a} ${b}` : `${b} ${a}`);
  for (let pass = 0; pass < 6; pass++) {
    const added = new Map<string, number | null>();
    const middle = (a: number, b: number): number | null => {
      const [p, q] = [corners.get(a)!, corners.get(b)!];
      let [y, z] = [(p.y + q.y) / 2, (p.z + q.z) / 2];
      // Not a piece of the line, just an edge from one side of a bend in it to the other.
      if (Math.abs(measure(y, z)) > 0.004) return null;
      for (let k = 0; k < 6; k++) {
        const [d, e] = [measure(y, z), 1e-5];
        const [gy, gz] = [(measure(y + e, z) - d) / e, (measure(y, z + e) - d) / e];
        const g = gy * gy + gz * gz || 1;
        [y, z] = [y - (d * gy) / g, z - (d * gz) / g];
      }
      if (Math.abs(measure(y, z)) > FOLLOW.on || Math.hypot(y - (p.y + q.y) / 2, z - (p.z + q.z) / 2) < FOLLOW.off) return null;
      const c: Corner = { ...p, line: -1, y, z };
      const v = out.length / 3;
      out.push(...c.place(y, z));
      corners.set(v, c);
      on.add(v);
      return v;
    };
    faces = faces.flatMap((f) => {
      const g = f.flatMap((v, i) => {
        const w = f[(i + 1) % f.length];
        if (!on.has(v) || !on.has(w)) return [v];
        const k = key(v, w);
        if (!added.has(k)) added.set(k, middle(v, w));
        const m = added.get(k)!;
        return m === null ? [v] : [v, m];
      });
      if (g.length === f.length) return [f];
      // Fanned from a new corner, which is the one out of line with the rest.
      const from = g.findIndex((v) => !f.includes(v));
      return Array.from({ length: g.length - 2 }, (_, i) => [g[from], g[(from + i + 1) % g.length], g[(from + i + 2) % g.length]]);
    });
    if (![...added.values()].some((v) => v !== null)) break;
  }
  return { vertices: out, quads: faces.filter((f) => f.length === 4).flat(), tris: faces.filter((f) => f.length === 3).flat() };
}

/** How far (z, y) is inside a closed line: negative outside it. */
function inside(line: readonly (readonly [number, number])[], z: number, y: number): number {
  let nearest = Infinity;
  let within = false;
  line.forEach(([az, ay], i) => {
    const [bz, by] = line[(i + 1) % line.length];
    const [dz, dy] = [bz - az, by - ay];
    const t = Math.min(1, Math.max(0, ((z - az) * dz + (y - ay) * dy) / (dz * dz + dy * dy || 1)));
    nearest = Math.min(nearest, Math.hypot(z - az - t * dz, y - ay - t * dy));
    if (ay > y !== by > y && z < az + ((y - ay) / dy) * dz) within = !within;
  });
  return within ? nearest : -nearest;
}

/** How high a triangle is that's as good as flat. */
const SLIVER = 0.00005;

/** A mesh without triangles that are all but flat: each is joined to the face along its longest side, which is cut again from its other corner, if that makes none as flat. */
function withoutSlivers({ vertices, quads, tris }: Mesh): Mesh {
  const point = (v: number): Vec => [vertices[3 * v], vertices[3 * v + 1], vertices[3 * v + 2]];
  const height = (f: number[]) => {
    const [p, q, r] = f.map(point);
    const [d, e] = [minus(q, p), minus(r, p)];
    return Math.hypot(...cross(d, e)) / Math.max(Math.hypot(...d), Math.hypot(...e), Math.hypot(...minus(r, q)), 1e-12);
  };
  const keep = new Set([...inGroups(quads, 4), ...inGroups(tris, 3)]);
  const joined = joinNear(keep, point);
  const flat = [...keep].filter((f) => f.length === 3 && height(f) < SLIVER);
  if (!flat.length && !joined) return { vertices, quads, tris };
  const along = new Map<string, number[]>();
  const put = (f: number[]) => f.forEach((v, i) => along.set(`${v} ${f[(i + 1) % f.length]}`, f));
  keep.forEach(put);
  const there = (a: number, b: number) => [`${a} ${b}`, `${b} ${a}`].some((e) => keep.has(along.get(e) ?? []));
  for (const f of flat) {
    if (!keep.has(f)) continue;
    const long = [0, 1, 2].map((i) => Math.hypot(...minus(point(f[(i + 1) % 3]), point(f[i]))));
    const k = long.indexOf(Math.max(...long));
    const [a, b, c] = [f[k], f[(k + 1) % 3], f[(k + 2) % 3]];
    const other = along.get(`${b} ${a}`);
    if (!other || !keep.has(other)) continue;
    const from = other.indexOf(a);
    const round = other.map((_, i) => other[(from + i) % other.length]);
    const made = round.slice(1).map((v, i) => [c, round[i], v]);
    if (round.slice(1, -1).some((v) => there(c, v))) continue;
    if (Math.min(...made.map(height)) <= Math.max(height(f), other.length === 3 ? Math.min(SLIVER, height(other)) : 0)) continue;
    keep.delete(f);
    keep.delete(other);
    for (const t of made) {
      keep.add(t);
      put(t);
    }
  }
  const left = [...keep];
  return { vertices, quads: left.filter((f) => f.length === 4).flat(), tris: left.filter((f) => f.length === 3).flat() };
}

/** Makes one corner of each two of some faces' that all but touch, unless that'd put three faces along an edge. Says whether there were any. */
function joinNear(faces: Set<number[]>, point: (v: number) => Vec): boolean {
  const short = [...faces].flatMap((f) => f.map((v, i) => [v, f[(i + 1) % f.length]])).filter(([v, w]) => v < w && Math.hypot(...minus(point(w), point(v))) < 2 * SLIVER);
  if (!short.length) return false;
  const around = new Map<number, number[][]>();
  for (const f of faces) for (const v of f) around.set(v, [...(around.get(v) ?? []), f]);
  const one = new Map<number, number>();
  const root = (v: number): number => (one.has(v) ? root(one.get(v)!) : v);
  for (const pair of short) {
    const [p, q] = pair.map(root);
    const [atP, atQ] = [p, q].map((v) => around.get(v)!.filter((f) => faces.has(f)));
    const [nextP, nextQ] = ([[atP, p], [atQ, q]] as const).map(([some, v]) => new Set(some.flatMap((f) => [1, f.length - 1].map((k) => f[(f.indexOf(v) + k) % f.length]))));
    const both = atP.filter((f) => f.includes(q));
    const across = both.filter((f) => f.length === 3).flat();
    if (p === q || both.length !== 2 || [...nextP].some((v) => nextQ.has(v) && !across.includes(v))) continue;
    for (const f of atQ) {
      faces.delete(f);
      const g = f.map((v) => (v === q ? p : v)).filter((v, i, all) => v !== all[(i + 1) % all.length]);
      if (g.length < 3) continue;
      faces.add(g);
      for (const v of g) around.get(v)!.push(g);
    }
    one.set(q, p);
  }
  return true;
}

/** A mesh whose corners that are in the same place are one, whose faces with a corner twice over have it once, and those with fewer than three corners left are gone. */
function tidied({ vertices, quads, tris }: Mesh): Mesh {
  const first = new Map<string, number>();
  const same = Array.from({ length: vertices.length / 3 }, (_, v) => {
    const key = vertices.slice(3 * v, 3 * v + 3).map((q) => Math.round(q * 5e4)).join();
    const had = first.get(key);
    if (had === undefined) first.set(key, v);
    return had ?? v;
  });
  const faces = [...inGroups(quads, 4), ...inGroups(tris, 3)].map((f) => f.map((v) => same[v])).map((f) => f.filter((v, i) => v !== f[(i + 1) % f.length]));
  return { vertices, quads: faces.filter((f) => f.length === 4).flat(), tris: faces.filter((f) => f.length === 3).flat() };
}

const inGroups = <T>(list: T[], n: number) => Array.from({ length: list.length / n }, (_, k) => list.slice(k * n, (k + 1) * n));
