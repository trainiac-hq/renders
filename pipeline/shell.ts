import { climb, frontOf, sample } from '../model/curve';
import type { ClassArt, Form, Heights, Pt } from '../model/types';

// The body shells as meshes. A car is one closed surface: a cross-section
// (the loading gauge's flat sides, tumblehome and roof curve) carried
// along the car, its ends shaped by a nose function x = P(y) + Q(y)·f(u).
// P is the side view's centre line, Q how far the sides of the front
// stand behind it (Form.setback), u how far across the body a point is,
// and f the plan shape between them. A flat front is the same surface
// with a small Q and a square f, so every class is built the same way.

/** Where a car's shell starts and ends, along the train. */
/** `tail`: its rear end is its nose turned round. */
export type ShellCar = { x0: number; length: number; nose: boolean; tail?: boolean; wells?: readonly (readonly [number, number])[]; crown?: readonly (readonly [number, number])[] };

const WELL_RAMP = 0.5;
/** How far under the cantrail a well starts pressing the section down. */
const WELL_BAND = 0.15;
/** The roof's height x along a car: `roof`, or lower over a well, eased down over WELL_RAMP either side of it, or the car's own line (Car.crown). */
export function roofAt(h: Heights, wells: readonly (readonly [number, number])[], x: number, crown?: readonly (readonly [number, number])[]): number {
  if (crown) return smoothTable(crown)(x);
  let top = h.roof;
  for (const [a, b] of wells) {
    const t = Math.min(1, Math.max(0, (Math.min(x - a, b - x) + WELL_RAMP) / WELL_RAMP));
    top = Math.min(top, h.roof - (h.roof - (h.well ?? h.roof)) * t * t * (3 - 2 * t));
  }
  return top;
}

export type Mesh = { vertices: number[]; quads: number[]; tris: number[] };

/** Defaults for classes whose form hasn't been measured: a flat front with rounded corners. */
export const defaultForm: Form = { width: 2.75, tumblehome: 0.1, setback: [[0, 0.22]], squareness: 6 };

/** Points round a car's section. */
const PERIMETER = 344;
/** A drawn section has corners of its own (a moulding standing out over the doors), so it's cut finer. */
const DRAWN_PERIMETER = 480;
/** Points round the section of a car whose nose has a ledge. */
const LEDGE_PERIMETER = 480;
/** Where the outline turns by a radian there are as many of them as on this much of it that's straight (metres), so that it's round; and under the floor, where nobody looks, only so much of what there'd be. */
const [TURN_WEIGHT, FLOOR_WEIGHT] = [1.2, 0.3];
const RINGS = 72;
const END_RINGS = 14;
/** How close to a step in the body its edges' rows lie. */
const STEP_EDGE = 0.004;
const CORNER = 0.1;

export type Section = {
  /** Half width at a height, for a section whose bottom is at the body's skirt. */
  halfWidth: (y: number) => number;
  /** The closed outline, [y, z] from the bottom centre round the right side, roof and left side. */
  outline: [number, number][];
  bottom: number;
  roof: number;
};

export function section(art: ClassArt, form: Form): Section {
  // The higher of the car's crown and its cab's.
  const crown = form.section && Math.max(form.section[form.section.length - 1][1], form.mask?.section.at(-1)?.[1] ?? 0);
  if (crown !== undefined && Math.abs(crown - art.heights.roof) > 1e-6) throw new Error(`section: its crown is at ${crown} m and the roof at ${art.heights.roof}`);
  return sectionOf(art.heights, form, form.section, ledgeOf(art.nose.profile));
}

/** The leading car's section at its nose: its mask's, where it has one. */
export function noseSection(art: ClassArt, form: Form): Section {
  return sectionOf(art.heights, form, form.mask?.section ?? form.section, ledgeOf(art.nose.profile));
}

function sectionOf(h: Heights, form: Form, curve: Pt[] | undefined, step: [number, number] | null = null): Section {
  const W = form.width / 2;
  const waist = Math.min(h.window[0], h.cantrail - 0.3);
  const cant = W - form.tumblehome;
  const drawn = curve ? sectionCurve(curve, h) : null;
  // A mask's crown may be lower than the roof behind it.
  const crown = curve ? curve[curve.length - 1][1] : h.roof;
  // How far in the sides stand below the waist, where they curve under (Form.tuck).
  const tuck = form.tuck ? smoothTable(form.tuck) : () => 0;
  const halfWidth = (y: number) => {
    if (drawn) return drawn(y);
    if (y >= h.cantrail) {
      const t = Math.min(1, (y - h.cantrail) / (h.roof - h.cantrail));
      const p = form.roofSquareness ?? 2;
      return cant * Math.max(0, 1 - t ** p) ** (1 / p);
    }
    if (y >= waist) return W - form.tumblehome * ((y - waist) / (h.cantrail - waist)) ** 1.5;
    if (y < h.bottom + CORNER) {
      const d = h.bottom + CORNER - y;
      return W - CORNER + Math.sqrt(Math.max(0, CORNER * CORNER - d * d)) - tuck(y);
    }
    return W - tuck(y);
  };
  const foot = drawn ? drawn(h.bottom) : W - CORNER - tuck(h.bottom);

  // The right half, bottom centre to roof centre, finely, then resampled
  // evenly by length so the mesh's rows are evenly spaced round it.
  const fine: [number, number][] = [];
  for (let i = 0; i <= 40; i++) fine.push([h.bottom, (foot * i) / 40]);
  // Round the corner at its foot, whose heights are close together at first.
  if (!drawn) {
    for (let i = 1; i < 40; i++) {
      const y = h.bottom + CORNER * (1 - Math.cos((i / 40) * (Math.PI / 2)));
      fine.push([y, halfWidth(y)]);
    }
  }
  const from = fine[fine.length - 1][0];
  for (let i = 1; i <= 600; i++) {
    // Heights crowd towards the roof, where the outline turns fastest.
    const t = i / 600;
    const y = h.bottom + (crown - h.bottom) * (t < 0.85 ? t / 0.85 * 0.8 : 0.8 + 0.2 * Math.sin(((t - 0.85) / 0.15) * (Math.PI / 2)));
    if (y > from) fine.push([y, halfWidth(y)]);
  }
  fine.push([crown, 0]);
  // Round a nose's corner each ring of the front cap meets a ledge at
  // another height: more points, most of them at the ledge, or it's toothed.
  const ledge = drawn ? null : step;
  const weight = ([y, z]: [number, number]) => (ledge && y > ledge[0] - 0.3 && y < ledge[1] + 0.35 ? 4 : y <= h.bottom && z < foot ? FLOOR_WEIGHT : 1);
  const half = resample(fine, (ledge ? LEDGE_PERIMETER : drawn ? DRAWN_PERIMETER : PERIMETER) / 2, weight, TURN_WEIGHT);
  const outline = [...half, ...half.slice(1, -1).reverse().map(([y, z]) => [y, -z] as [number, number])];
  return { halfWidth, outline, bottom: h.bottom, roof: h.roof };
}

/**
 * Half a body's width by height, read off its section drawn as a curve from
 * the skirt's foot up to the crown. The curve must climb all the way: a
 * height it passes twice would have two widths.
 */
function sectionCurve(drawn: Pt[], h: Heights): (y: number) => number {
  const pts = sample(drawn, 64);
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

/** Where a nose steps back over a bumper, nearly level and more than 0.17 m deep: the step's foot and top. */
function ledgeOf(profile: ClassArt['nose']['profile']): [number, number] | null {
  for (let i = 1; i < profile.length; i++) {
    const [x0, y0] = profile[i - 1];
    const [x1, y1] = profile[i];
    if (y0 > 0.6 && y1 > y0 && y1 < 1.6 && x1 - x0 > 0.17 && x1 - x0 > 1.9 * (y1 - y0)) return [y0, y1];
  }
  return null;
}

/** How much closer together than elsewhere a line's points can come where it turns. */
const CLOSEST = 5;
/** Where a line turns by more than this at once, it has a corner. */
const CORNER_TURN = (2.5 * Math.PI) / 180;

/** A line cut into so many pieces, as long as each other, or shorter the more `weight` says and the more it turns. Its corners stay where they are. */
function resample(line: [number, number][], segments: number, weight: (p: [number, number]) => number, turnWeight: number): [number, number][] {
  const length = (a: [number, number], b: [number, number]) => Math.hypot(b[0] - a[0], b[1] - a[1]);
  const pts = line.filter((p, i) => i === 0 || length(line[i - 1], p) > 1e-9);
  const way = (i: number) => Math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0]);
  /** How far it turns at a point. */
  const turn = (i: number) => {
    if (i < 1 || i > pts.length - 2) return 0;
    const d = Math.abs(way(i + 1) - way(i));
    return Math.min(d, 2 * Math.PI - d);
  };
  const turns = pts.map((_, i) => turn(i));
  const bends = turns.map((t) => (t > CORNER_TURN ? 0 : t));
  const lengths = [0];
  for (let i = 1; i < pts.length; i++) {
    const d = length(pts[i - 1], pts[i]);
    lengths.push(lengths[i - 1] + Math.min(CLOSEST * d, d * weight(pts[i]) + (turnWeight * (bends[i - 1] + bends[i])) / 2));
  }
  // Each stretch between corners gets its share of the pieces.
  const ends = [0, ...turns.flatMap((t, i) => (t > CORNER_TURN ? [i] : [])), pts.length - 1];
  const total = lengths[lengths.length - 1];
  const shares = ends.slice(1).map((e, k) => Math.max(1, Math.round((segments * (lengths[e] - lengths[ends[k]])) / total)));
  for (let over = shares.reduce((a, b) => a + b, 0) - segments; over !== 0; over -= Math.sign(over)) shares[shares.indexOf(Math.max(...shares))] -= Math.sign(over);
  const out: [number, number][] = [pts[0]];
  shares.forEach((pieces, k) => {
    const [from, to] = [ends[k], ends[k + 1]];
    let j = from;
    for (let i = 1; i <= pieces; i++) {
      const d = lengths[from] + ((lengths[to] - lengths[from]) * i) / pieces;
      while (j < to - 1 && lengths[j + 1] < d) j++;
      const t = (d - lengths[j]) / (lengths[j + 1] - lengths[j]);
      out.push([pts[j][0] + (pts[j + 1][0] - pts[j][0]) * t, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * t]);
    }
  });
  return out;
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

/** A nose bends where it turns by as much as this within so many metres; and it's cut level each time it has turned so much more, but no closer together than this. */
const BEND = { turn: 0.2, within: 0.03, each: 0.1, apart: 0.004 };

/** The heights a nose's line bends at, of those it's known at. */
function bendsOf(front: (y: number) => number, known: number[]): number[] {
  const ys = [...new Set(known)].sort((a, b) => a - b).filter((y, i, all) => i === 0 || y - all[i - 1] > 1e-6);
  const way = ys.slice(1).map((y, i) => Math.atan2(front(y - 1e-7) - front(ys[i] + 1e-7), y - ys[i]));
  const turns = ys.map((_, i) => (i > 0 && i < way.length ? Math.abs(way[i] - way[i - 1]) : 0));
  const out: number[] = [];
  let turned = 0;
  ys.forEach((y, i) => {
    if (y < ys[0] + BEND.within / 2 || y > ys[ys.length - 1] - BEND.within / 2) return;
    const near = turns.filter((_, j) => Math.abs(ys[j] - y) < BEND.within / 2).reduce((a, b) => a + b, 0);
    turned = near > BEND.turn ? turned + turns[i] : 0;
    if (turned < BEND.each || y - (out.at(-1) ?? -1) < BEND.apart) return;
    out.push(y);
    turned = 0;
  });
  return out;
}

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
  const m = form.squareness;
  const plan = form.plans ? plansOf(form.plans) : form.plan ? drawnPlan(form.plan) : null;
  const { hollow } = form;
  const depth = hollow ? smoothTable(hollow.depth) : () => 0;
  const half = hollow ? smoothTable(hollow.half) : () => 0;
  return {
    P,
    Q,
    bends: bendsOf(P, ys),
    /** How far the front's middle is set back at (y, z) (Form.hollow). */
    hollow: (y: number, z: number) => {
      if (!hollow) return 0;
      const t = Math.min(1, Math.max(0, (half(y) - Math.abs(z)) / hollow.ease));
      return depth(y) * t * t * (3 - 2 * t);
    },
    lowest: Math.min(lo, art.heights.bottom),
    /** How far back from the centre line the front is, as a fraction of Q, at u across from it, at a height. */
    plan: plan?.at ?? ((u: number, _y: number) => 1 - Math.sqrt(Math.max(0, 1 - Math.min(1, u) ** m))),
    /** The inverse: how far across a point is that stands `f` of Q back. */
    across: plan?.across ?? ((f: number, _y: number) => Math.max(0, 1 - (1 - Math.min(1, Math.max(0, f))) ** 2) ** (1 / m)),
  };
}

/** A front's plan as drawn (Form.plan), both ways. */
type Plan = { at: (u: number, y: number) => number; across: (f: number, y: number) => number };

function drawnPlan(drawn: Pt[]): Plan {
  const pts = sample(drawn, 64);
  const along = (from: 0 | 1, to: 0 | 1) => (v: number) => {
    if (v <= pts[0][from]) return pts[0][to];
    let i = 1;
    while (i < pts.length - 1 && pts[i][from] < v) i++;
    const [a, b] = [pts[i - 1], pts[i]];
    return a[to] + (b[to] - a[to]) * Math.min(1, (v - a[from]) / (b[from] - a[from] || 1));
  };
  const at = along(0, 1);
  const across = along(1, 0);
  return { at: (u) => at(Math.min(1, Math.max(0, u))), across: (f) => across(Math.min(1, Math.max(0, f))) };
}

/** A front's plans at heights (Form.plans), each read at the same steps across and eased into the next. */
function plansOf(drawn: NonNullable<Form['plans']>): Plan {
  const STEPS = 400;
  const plans = drawn.map(({ y, plan }) => ({ y, row: Array.from({ length: STEPS + 1 }, (_, k) => drawnPlan(plan).at(k / STEPS, y)) }));
  // Asked of one height after another, many times each.
  let here = { y: Number.NaN, row: plans[0].row };
  const rowAt = (y: number) => {
    if (y === here.y) return here.row;
    const k = plans.findIndex((p) => p.y >= y);
    const [lo, hi] = k < 0 ? [plans[plans.length - 1], plans[plans.length - 1]] : [plans[Math.max(0, k - 1)], plans[k]];
    const t = Math.min(1, Math.max(0, (y - lo.y) / (hi.y - lo.y || 1)));
    here = { y, row: lo.row.map((v, i) => v + (hi.row[i] - v) * t) };
    return here.row;
  };
  return {
    at: (u, y) => {
      const row = rowAt(y);
      const v = Math.min(1, Math.max(0, u)) * STEPS;
      const k = Math.min(STEPS - 1, Math.floor(v));
      return row[k] + (row[k + 1] - row[k]) * (v - k);
    },
    across: (f, y) => {
      const row = rowAt(y);
      let [a, b] = [0, STEPS];
      while (b - a > 1) {
        const mid = (a + b) >> 1;
        if (row[mid] < f) a = mid;
        else b = mid;
      }
      return (a + Math.min(1, Math.max(0, (f - row[a]) / (row[b] - row[a] || 1)))) / STEPS;
    },
  };
}

/**
 * The leading car's nose as a field: for a point (y, z) on the front, how
 * far back from the nose tip the surface is there, or null outside the
 * body. The same surface `shell` builds, for placing things on it.
 */
export function noseField(art: ClassArt, form: Form): (y: number, z: number) => number | null {
  const n = noseOf(art, form);
  const halfWidth = noseHalfWidth(art, form);
  return (y, z) => {
    if (y < n.lowest || y > art.heights.roof) return null;
    const hw = halfWidth(y);
    if (Math.abs(z) > hw) return null;
    return n.P(y) + n.Q(y) * n.plan(Math.abs(z) / Math.max(1e-4, hw), y) + n.hollow(y, z);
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
 * Half the leading car's width at a height on its nose. The shell
 * stretches heights near the bottom down to the nose's lowest point, so a
 * height there is first taken back to the section height it came from.
 */
export function noseHalfWidth(art: ClassArt, form: Form): (y: number) => number {
  const sec = noseSection(art, form);
  const h = art.heights;
  const lowest = noseOf(art, form).lowest;
  const band = 0.4;
  return (y) =>
    sec.halfWidth(y >= h.bottom + band || lowest >= h.bottom ? y : h.bottom + ((y - lowest) * band) / (h.bottom + band - lowest));
}

type Vec = [number, number, number];
const minus = (p: Vec, q: Vec): Vec => [p[0] - q[0], p[1] - q[1], p[2] - q[2]];
const cross = (p: Vec, q: Vec): Vec => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];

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
  const by = <T>(list: T[], n: number) => Array.from({ length: list.length / n }, (_, k) => list.slice(k * n, (k + 1) * n));
  return {
    vertices: vertices.map((v, i) => (i % 3 === 0 ? 2 * car.x0 + car.length - v : v)),
    quads: by(quads, 4).flatMap((q) => q.reverse()),
    tris: by(tris, 3).flatMap((t) => t.reverse()),
  };
}

/** A corner of a nose's front: which of the lines out from its middle it's on, where it is on the front before that's shaped, how high that puts it on the nose, and where it ends up. */
type Corner = { line: number; y: number; z: number; height: (y: number, z: number) => number; place: (y: number, z: number) => Vec };
/** A corner this close to a height that the front's cut at is moved to it. */
const SNAP = 0.002;

/** A mesh whose front's faces are cut level where the nose bends. An edge there would be a saw's otherwise, along one face and then another. */
function levelled({ vertices, quads, tris }: Mesh, corners: Map<number, Corner>, levels: number[]): Mesh {
  const out = [...vertices];
  const groups = (list: number[], n: number) => Array.from({ length: list.length / n }, (_, k) => list.slice(k * n, (k + 1) * n));
  const set = (v: number, c: Corner) => {
    corners.set(v, c);
    [out[3 * v], out[3 * v + 1], out[3 * v + 2]] = c.place(c.y, c.z);
  };
  /** The place between two where the front's at a height. */
  const between = (a: Corner, b: Corner, level: number): Corner => {
    const at = (t: number): [number, number] => [a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t];
    const up = a.height(a.y, a.z) < level;
    let [lo, hi] = [0, 1];
    for (let k = 0; k < 40; k++) {
      const mid = (lo + hi) / 2;
      if (a.height(...at(mid)) < level === up) lo = mid;
      else hi = mid;
    }
    const [y, z] = at((lo + hi) / 2);
    return { ...a, line: -1, y, z };
  };
  let faces = [...groups(quads, 4), ...groups(tris, 3)];
  const split = new Set<number[]>();
  for (const level of levels) {
    const above = new Map([...corners].map(([v, c]) => [v, c.height(c.y, c.z) - level]));
    // The nearest to it on each line out from the middle is put on it.
    const nearest = new Map<number, number>();
    for (const [v, c] of corners) {
      const d = Math.abs(above.get(v)!);
      const other = nearest.get(c.line);
      if (c.line >= 0 && d < SNAP && (other === undefined || d < Math.abs(above.get(other)!))) nearest.set(c.line, v);
    }
    for (const v of nearest.values()) {
      const c = corners.get(v)!;
      const [lo, hi] = [c.y - 5 * SNAP, c.y + 5 * SNAP].map((y) => ({ ...c, y }));
      if ((c.height(lo.y, c.z) - level) * (c.height(hi.y, c.z) - level) >= 0) continue;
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
      if (hs.includes(undefined) || !hs.some((h) => h! > 1e-9) || !hs.some((h) => h! < -1e-9)) {
        next.push(f);
        continue;
      }
      const [over, under]: [number[], number[]] = [[], []];
      f.forEach((v, i) => {
        const [h, w] = [hs[i]!, (i + 1) % f.length];
        if (h >= -1e-9) over.push(v);
        if (h <= 1e-9) under.push(v);
        if (Math.abs(h) > 1e-9 && Math.abs(hs[w]!) > 1e-9 && h * hs[w]! < 0) [over, under].forEach((side) => side.push(cut(v, f[w])));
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
    return ways.reduce((a, b) => (thinnest(b) > thinnest(a) ? b : a));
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
  const rim = form.rim ? { ...sectionOf(h, form, form.rim.section), to: form.rim.length } : null;
  const mask = form.mask ? { ...noseSection(art, form), to: form.mask.to, rear: form.mask.rear ? sectionOf(h, form, form.mask.rear).outline : null } : null;
  const own = car.nose ? mask : rim;
  const cap = own ?? sec;
  const tail = rim ?? sec;
  // A hollow with walls too steep to mesh is cut into the shell afterwards (blender/body.py `hollow_cutter`).
  const n = noseOf(art, form.hollow?.cut ? { ...form, hollow: undefined } : form);
  // Cars end square: the roof's edge barely eased, the sides' corner tight.
  const endR = art.endRadius ?? 0.06;
  const outline = sec.outline;
  const centre = (h.bottom + h.roof) / 2;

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

  // Where the car ends lean in, no point stands further out than the facet there: its whole row is drawn in with the outermost.
  const leant = (z: number, x: number, y: number) => {
    if (!art.ends) return z;
    const { from, in: depth, corner, top } = art.ends;
    const away = Math.min(car.nose ? Infinity : x, car.tail ? Infinity : car.length - x);
    const reach = top === undefined ? 1 : Math.min(1, (top - y) / (top - h.bottom));
    const d = depth * Math.max(0, reach - Math.max(0, away) / from);
    const half = form.width / 2;
    return z * (corner || top !== undefined ? 1 - d / half : Math.min(1, (half - d) / Math.max(1e-4, sec.halfWidth(y))));
  };

  // Under the nose the shell can come lower than the skirt (a fairing or
  // the valance over the coupler); it rises back to the skirt before the
  // first wheel. Heights near the bottom are stretched down to meet it.
  const remapBottom = (y: number, bottom: number) => {
    const band = 0.4;
    if (y >= h.bottom + band || bottom >= h.bottom) return y;
    return bottom + ((y - h.bottom) / band) * (h.bottom + band - bottom);
  };
  // Over a well the roof comes down, and over a hump up: heights from just under the cantrail up are pressed or drawn out to meet it.
  const topAt = car.crown ? smoothTable(car.crown) : (x: number) => roofAt(h, car.wells ?? [], x);
  const remapTop = (y: number, top: number) => {
    const from = h.cantrail - WELL_BAND;
    if (top === h.roof || y <= from) return y;
    return from + ((y - from) * (top - from)) / (h.roof - from);
  };
  const front = (y: number, z: number) => {
    if (!car.nose) return end(y, z, cap);
    const yy = remapBottom(y, n.lowest);
    return n.P(yy) + n.Q(yy) * n.plan(Math.abs(z) / Math.max(1e-4, cap.halfWidth(y)), yy) + n.hollow(yy, z);
  };
  const lowerFront = Math.max(...cap.outline.filter(([y]) => y < h.bottom + 0.4).map(([y, z]) => front(y, z)));
  const flat = !!art.nose.face;
  const chinEnd = form.chin?.to ?? Math.max(lowerFront + 0.3, Math.min(lowerFront + (flat ? 0.8 : 1.5), firstWheel));
  // A long nose's valance ends under the nose itself, ahead of the lower front's corners, and so does a face's whose corners are deep.
  const deep = flat && !!car.nose && !!form.chin && form.chin.to < lowerFront + 0.2;
  const chinX = (flat && !deep) || !form.chin ? lowerFront : 0;
  const chinStart = Math.max(chinX, chinEnd - (form.chin?.ramp ?? (flat ? 0.3 : Infinity)));
  // A mask comes down to its own foot, and ends there.
  const maskEnd = mask && car.nose ? Math.max(mask.to, ...cap.outline.map(([y, z]) => front(y, z))) + 1e-3 : null;
  const bottomAt = (x: number) => {
    if (maskEnd !== null) return x <= maskEnd ? n.lowest : h.bottom;
    if (!car.nose || n.lowest >= h.bottom || x <= chinStart) return car.nose ? n.lowest : h.bottom;
    const t = Math.min(1, (x - chinStart) / (chinEnd - chinStart));
    return n.lowest + (h.bottom - n.lowest) * t * t * (3 - 2 * t);
  };

  // A long nose's valance rises steeply just behind the nose's own lower
  // corners. The rows it lifts leave the front cap where the rise starts,
  // all at one place along, and widen with the nose on from there: a grid
  // that shears up the edge and never folds. Above them the rows ease back
  // to leaving it where the nose ends.
  const swept = !!car.nose && !flat && !!form.chin;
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
  // the height the valance's end has that far back.
  const footAcross = (y: number, z: number) => {
    if (!deep) return n.lowest;
    const u = Math.abs(z) / Math.max(1e-4, cap.halfWidth(y));
    const under = (foot: number) => bottomAt(n.P(foot) + n.Q(foot) * n.plan(u, foot) + n.hollow(foot, z)) > foot;
    let [lo, hi] = [n.lowest, n.lowest];
    while (hi < h.bottom && under(hi)) [lo, hi] = [hi, Math.min(h.bottom, hi + 0.005)];
    for (let k = 0; k < 24; k++) {
      const mid = (lo + hi) / 2;
      if (under(mid)) lo = mid;
      else hi = mid;
    }
    return hi;
  };
  const capAt = (y: number, z: number): [number, number] => {
    if (!deep) return [front(y, z), car.nose ? remapBottom(y, n.lowest) : y];
    const at = remapBottom(y, footAcross(y, z));
    return [n.P(at) + n.Q(at) * n.plan(Math.abs(z) / Math.max(1e-4, cap.halfWidth(y)), at) + n.hollow(at, z), at];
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

  const rings = form.hollow?.fine ? RINGS * 2 : RINGS;
  // Front cap: rings shrinking to a pole at the section's middle, each
  // point pushed forward or back by the nose function.
  const frontRings: number[][] = [];
  const onFront = (y: number, z: number): Vec => {
    const [x, at] = capAt(y, z);
    return [x, remapTop(at, topAt(x)), leant(z, x, at)];
  };
  /** The noses' corners, at both ends of it. */
  const corners = new Map<number, Corner>();
  const corner = (line: number, y: number, z: number, place: (y: number, z: number) => Vec, nose: boolean | undefined) => {
    const v = add(...place(y, z));
    if (nose) {
      const there = (yy: number, zz: number): Vec => {
        const [a, b, c] = place(yy, zz);
        return [car.x0 + a, b, c];
      };
      corners.set(v, { line, y, z, height: (yy, zz) => capAt(yy, zz)[1], place: there });
    }
    return v;
  };
  const pole = add(front(centre, 0), remapBottom(centre, bottomAt(0)), 0);
  for (let k = 1; k <= rings; k++) {
    const r = 1 - (1 - k / rings) ** 2;
    frontRings.push(capOutline.map(([y, z], i) => corner(i, centre + (y - centre) * r, z * r, onFront, car.nose)));
  }
  for (let i = 0; i < P; i++) tris.push(pole, frontRings[0][(i + 1) % P], frontRings[0][i]);
  for (let k = 1; k < rings; k++) ring(frontRings[k], frontRings[k - 1]);

  // Along the car: stations spaced finely near the front, where the nose
  // still curves, then evenly. Each outline point runs from where the
  // front cap left it to where the rear cap takes it.
  const startX = cap.outline.map(([y, z]) => leaves(y, z));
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
    const band = outline.map(([y]) => y > h.cantrail - WELL_BAND);
    const s0 = Math.max(...startX.filter((_, i) => band[i]));
    const s1 = Math.min(...endX.filter((_, i) => band[i]));
    band.forEach((b, i) => {
      if (b) [startX[i], endX[i]] = [s0, s1];
    });
  }
  // Behind a deep face's corner each row eases from the foot it left the face with.
  const left = cap.outline.map(([y, z]) => footAcross(y, z));
  const footOf = (i: number, x: number) => {
    const t = Math.max(0, Math.min(1, Math.min(x - startX[i], car.tail ? endX[i] - x : Infinity) / 0.2));
    return deep ? left[i] + (footAt(x) - left[i]) * t * t * (3 - 2 * t) : footAt(x);
  };
  // A short section (a tram's middle one) is fine all along.
  const short = Math.min(1, car.length / 2);
  const fineTo = car.nose ? Math.max(...startX) + 2 : short;
  const rearFine = car.tail ? fineTo : short;
  const stations: number[] = [];
  // Each run stops a little short of where the next starts, or rounding can put a row on top of another.
  for (let x = 0; x < fineTo - 1e-3; x += (!flat || deep) && form.chin ? 0.03 : 0.08) stations.push(x);
  for (let x = fineTo; x < car.length - rearFine - 1e-3; x += car.crown ? 0.1 : 0.4) stations.push(x);
  for (let x = car.length - rearFine; x <= car.length; x += 0.08) stations.push(x);
  const span = car.length;
  let prev = frontRings[rings - 1];
  if (own) {
    // The mask runs back to its end, then steps in to the car's own section.
    const ends = Math.max(own.to, ...startX) + 1e-3;
    const last = (car.nose && mask?.rear) || own.outline;
    const lay = (at: (i: number) => [x: number, y: number, z: number]) => {
      const row = last.map((_, i) => {
        const [x, y, z] = at(i);
        return add(x, remapTop(remapBottom(y, bottomAt(x)), topAt(x)), z);
      });
      ring(row, prev);
      prev = row;
    };
    // Rows just short of the step and just past it, so that its edges shade within a few millimetres.
    for (const t of [0.2, 0.4, 0.6, 0.8, 1])
      lay((i) => {
        const f = t * Math.max(0.8, 1 - STEP_EDGE / (ends - startX[i]));
        const x = startX[i] + (ends - startX[i]) * f;
        const [a, b] = [cap.outline[i], last[i]];
        return [x, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
      });
    for (const [x, from] of [[ends, last], [ends + 1e-3, outline], [ends + 1e-3 + STEP_EDGE, outline]] as const) lay((i) => [x, ...from[i]]);
    startX.fill(ends + 1e-3 + STEP_EDGE);
  }
  // Where the rear moulding starts, the car's own section stops short of it.
  const stop = rim ? car.length - rim.to : null;
  for (let j = 1; j < stations.length; j++) {
    const t = stations[j] / span;
    const row = outline.map(([y, z], i) => {
      // Points keep their place in the fine front region, then spread to
      // reach the rear cap.
      const x = startX[i] + ((stop === null ? endX[i] : stop - 1e-3) - startX[i]) * t;
      return add(x, remapTop(remapBottom(y, footOf(i, x)), topAt(x)), leant(narrowed(y, z, x), x, y));
    });
    ring(row, prev);
    prev = row;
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
    return [x, remapTop(at, topAt(car.length)), leant(z, x, at)];
  };
  // Rear cap, mirrored: rings shrinking to a pole.
  const endRings = car.tail ? rings : END_RINGS;
  for (let k = endRings - 1; k >= 1; k--) {
    const r = 1 - (1 - k / endRings) ** 2;
    const row = tail.outline.map(([y, z], i) => corner(P + i, centre + (y - centre) * r, z * r, onRear, car.tail));
    ring(row, prev);
    prev = row;
  }
  const back = add(rear(centre, 0)[0], centre, 0);
  for (let i = 0; i < P; i++) tris.push(back, prev[i], prev[(i + 1) % P]);

  return corners.size ? levelled({ vertices, quads, tris }, corners, n.bends) : { vertices, quads, tris };
}
