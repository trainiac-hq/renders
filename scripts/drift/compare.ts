// What changed between two versions of a train's flat outlines (dump.ts), in
// metres, and the faults either may carry. Nothing here says which version is
// right: photos do.

export type P = [number, number];
export type View = 'front' | 'side';
export type Line = { view: View; group: string; closed: boolean; pts: P[] };
export type Area = { view: View; paint: string; outer: P[]; inner?: P[] };
export type Lettering = { view: View; name: string; pts: P[] };
export type Dump = { lines: Line[]; areas: Area[]; lettering: Lettering[]; colours?: Record<string, string> };

/** `standing`: the reference has it too, so it's no change, but it may still be wrong. */
export type Finding = { view: View; check: string; group: string; at: P; size: number; text: string; standing?: boolean };

const STEP = 0.005;
/** A line shorter than this is a screw or a lamp's dot: too small to judge. */
const SMALL = 0.15;
const MOVED = 0.015;
/** A corner is judged over this much line either side of it. */
const ARM = 0.08;
/** The turn that makes a corner: a gap easing round beside a lamp is as little as this. */
const CORNER = 13;
const BENT = 0.009;
const UNEVEN = 0.012;

const dist = (a: P, b: P) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const cm = (m: number) => `${(m * 100).toFixed(1)} cm`;

type Path = { line: Line; p: P[]; stripe?: boolean };

/** The line as points every 5 mm, so two drawings of one shape compare however many points drew them. */
export function even(pts: P[], closed: boolean): P[] {
  const ring = closed ? [...pts, pts[0]] : pts;
  const out: P[] = [];
  let left = 0;
  for (let i = 0; i + 1 < ring.length; i++) {
    const [a, b] = [ring[i], ring[i + 1]];
    const l = dist(a, b);
    for (; left < l; left += STEP) out.push([a[0] + ((b[0] - a[0]) * left) / l, a[1] + ((b[1] - a[1]) * left) / l]);
    left -= l;
  }
  if (!closed) out.push(pts[pts.length - 1]);
  return out;
}

/** Past this far back the side is the car's long straight stripes, which the nose's work doesn't move. */
const NOSE = 9;

const paths = (d: Dump): Path[] =>
  d.lines
    .flatMap((line): Path[] => {
      const p = even(line.pts, line.closed);
      if (line.view !== 'side' || p.every(([x]) => x <= NOSE)) return [{ line, p }];
      const start = line.closed ? p.findIndex(([x]) => x > NOSE) : 0;
      const runs: P[][] = [[]];
      for (const q of [...p.slice(start), ...p.slice(0, start)]) {
        if (q[0] <= NOSE) runs[runs.length - 1].push(q);
        else if (runs[runs.length - 1].length) runs.push([]);
      }
      return runs.filter((r) => r.length).map((r) => ({ line: { ...line, closed: false }, p: r, stripe: thin(line) }));
    })
    .filter((q) => q.p.length * STEP >= SMALL);

function nearest(p: P[], to: P): { i: number; d: number } {
  let [i, best] = [0, Infinity];
  for (let k = 0; k < p.length; k++) {
    const d = (p[k][0] - to[0]) ** 2 + (p[k][1] - to[1]) ** 2;
    if (d < best) [i, best] = [k, d];
  }
  return { i, d: Math.sqrt(best) };
}

/** The line of the same kind that lies most along this one, if any lies near. */
function counterpart(q: Path, among: Path[]): Path | null {
  let [found, best]: [Path | null, number] = [null, 0.25];
  for (const other of among) {
    if (other.line.view !== q.line.view || other.line.group !== q.line.group) continue;
    let [sum, n] = [0, 0];
    for (let k = 0; k < q.p.length; k += 8, n++) sum += nearest(other.p, q.p[k]).d;
    // A much longer or shorter line isn't the same one, however close part of it runs.
    const score = sum / n + 0.02 * Math.abs(Math.log(other.p.length / q.p.length));
    if (score < best) [found, best] = [other, score];
  }
  return found;
}

/** The nearest point of the same kind within 30 cm, by cell for speed. */
function index(all: Path[]) {
  const cells = new Map<string, P[]>();
  const size = 0.05;
  for (const q of all) {
    for (const p of q.p) {
      const k = `${q.line.view} ${q.line.group} ${Math.floor(p[0] / size)} ${Math.floor(p[1] / size)}`;
      if (!cells.has(k)) cells.set(k, []);
      cells.get(k)!.push(p);
    }
  }
  return (line: Line, p: P): { d: number; to: P | null } => {
    const [cx, cy] = [Math.floor(p[0] / size), Math.floor(p[1] / size)];
    let [best, to]: [number, P | null] = [Infinity, null];
    for (let ring = 0; ring <= 6 && best > (ring - 1) * size; ring++) {
      for (let i = -ring; i <= ring; i++) {
        for (let j = -ring; j <= ring; j++) {
          if (Math.max(Math.abs(i), Math.abs(j)) !== ring) continue;
          for (const q of cells.get(`${line.view} ${line.group} ${cx + i} ${cy + j}`) ?? []) {
            const d = dist(p, q);
            if (d < best) [best, to] = [d, q];
          }
        }
      }
    }
    return { d: best, to };
  };
}

/** Stretches of `from` that have nothing of their kind near in `against`. */
function moved(from: Path[], against: Path[], word: 'moved' | 'new'): Finding[] {
  const near = index(against);
  const out: Finding[] = [];
  for (const q of from) {
    let [worst, at, n, dx, dy]: [number, P, number, number, number] = [0, q.p[0], 0, 0, 0];
    for (const p of q.p) {
      const { d, to } = near(q.line, p);
      if (d <= MOVED) continue;
      n++;
      if (to) [dx, dy] = [dx + to[0] - p[0], dy + to[1] - p[1]];
      if (Math.min(d, 0.3) > worst) [worst, at] = [Math.min(d, 0.3), p];
    }
    if (n * STEP < 0.05) continue;
    const way = [Math.abs(dy) / n > 0.007 ? `${dy > 0 ? 'up' : 'down'} ${cm(Math.abs(dy) / n)}` : '', Math.abs(dx) / n > 0.007 ? `${cm(Math.abs(dx) / n)} ${dx > 0 ? 'towards +x' : 'towards -x'}` : ''].filter(Boolean).join(', ');
    const far = worst >= 0.3 ? 'over 30 cm' : cm(worst);
    out.push({ view: q.line.view, check: word, group: q.line.group, at, size: worst, text: word === 'moved' ? `${cm(n * STEP)} of it moved, at most ${far}${way ? ` (on average ${way})` : ''}` : `${cm(n * STEP)} of line where there was none within ${far}` });
  }
  return out;
}

/** How far the line turns at point k, in degrees, between the 8 cm before and after. */
function turn(q: Path, k: number): number {
  const m = Math.round(ARM / STEP);
  const n = q.p.length;
  if (!q.line.closed && (k < m || k >= n - m)) return 0;
  const [a, b, c] = [q.p[(k - m + n) % n], q.p[k], q.p[(k + m) % n]];
  const t = Math.atan2(c[1] - b[1], c[0] - b[0]) - Math.atan2(b[1] - a[1], b[0] - a[0]);
  return Math.abs(((((t * 180) / Math.PI + 540) % 360) - 180));
}

/** Where a line turns markedly more than it does a little way off on either side. */
export function corners(q: Path): { k: number; turn: number }[] {
  const n = q.p.length;
  const all = q.p.map((_, k) => turn(q, k));
  const at = (k: number) => (q.line.closed ? all[((k % n) + n) % n] : (all[k] ?? 0));
  const [close, away] = [Math.round(0.05 / STEP), Math.round(0.18 / STEP)];
  const out: { k: number; turn: number }[] = [];
  for (let k = 0; k < n; k++) {
    if (all[k] < CORNER) continue;
    let top = true;
    for (let j = 1; j <= close; j++) if (at(k - j) >= all[k] || at(k + j) > all[k]) top = false;
    if (top && all[k] > 1.8 * ((at(k - away) + at(k + away)) / 2)) out.push({ k, turn: all[k] });
  }
  return out;
}

/** A stripe or seal's two sides are a couple of centimetres apart: its tips aren't corners of anything. */
function thin({ closed, pts }: Line): boolean {
  if (!closed) return false;
  let [twice, round] = [0, 0];
  pts.forEach(([x, y], i) => {
    const [u, v] = pts[(i + 1) % pts.length];
    twice += x * v - u * y;
    round += dist(pts[i], [u, v]);
  });
  return Math.abs(twice) / round < 0.03;
}

/** Corners one version has and the other turns gently past. */
function cornerChanges(from: Path[], against: Path[], word: 'corner gone' | 'corner added'): Finding[] {
  const out: Finding[] = [];
  for (const q of from) {
    const other = counterpart(q, against);
    if (!other) continue;
    for (const c of corners(q)) {
      const { i, d } = nearest(other.p, q.p[c.k]);
      if (d > 0.2) continue;
      const reach = Math.round(0.12 / STEP);
      let most = 0;
      for (let j = -reach; j <= reach; j++) {
        const k = other.line.closed ? (i + j + other.p.length) % other.p.length : i + j;
        if (k >= 0 && k < other.p.length) most = Math.max(most, turn(other, k));
      }
      if (most > 0.65 * c.turn || c.turn - most < 8) continue;
      const [was, is] = word === 'corner gone' ? [c.turn, most] : [most, c.turn];
      out.push({ view: q.line.view, check: word, group: q.line.group, at: q.p[c.k], size: (c.turn - most) / 180, text: `it turned ${was.toFixed(0)}° within 16 cm, now ${is.toFixed(0)}°` });
    }
  }
  return out;
}

/** The furthest any point is from the straight line between the ends. */
function bow(p: P[]): number {
  const [a, b] = [p[0], p[p.length - 1]];
  const l = dist(a, b) || 1;
  return p.reduce((most, [x, y]) => Math.max(most, Math.abs((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / l), 0);
}

/** The straight stretches of a line, 20 cm or longer. */
export function straights(q: Path): P[][] {
  const out: P[][] = [];
  const min = Math.round(0.2 / STEP);
  for (let i = 0; i + min < q.p.length; ) {
    if (bow(q.p.slice(i, i + min)) > 0.003) {
      i += 2;
      continue;
    }
    let j = i + min;
    while (j < q.p.length && bow(q.p.slice(i, j + 1)) <= 0.003) j++;
    out.push(q.p.slice(i, j));
    i = j;
  }
  return out;
}

/** The part of a line that runs between the two points nearest the ends of `run`. */
function along(q: Path, run: P[]): P[] | null {
  const [a, b] = [nearest(q.p, run[0]), nearest(q.p, run[run.length - 1])];
  if (a.d > 0.12 || b.d > 0.12) return null;
  const slice = (from: number, to: number) => (from <= to ? q.p.slice(from, to + 1) : [...q.p.slice(from), ...q.p.slice(0, to + 1)]);
  const ways = q.line.closed ? [slice(a.i, b.i), slice(b.i, a.i).reverse()] : [slice(Math.min(a.i, b.i), Math.max(a.i, b.i))];
  const way = ways.sort((x, y) => Math.abs(x.length - run.length) - Math.abs(y.length - run.length))[0];
  return way.length > 0.6 * run.length && way.length < 1.5 * run.length ? way : null;
}

function bent(was: Path[], now: Path[]): Finding[] {
  const out: Finding[] = [];
  for (const q of was) {
    const other = counterpart(q, now);
    if (!other) continue;
    for (const run of straights(q)) {
      const there = along(other, run);
      if (!there) continue;
      const off = bow(there);
      // Far more than that is another line altogether, which `moved` says.
      if (off > BENT && off < 0.08) out.push({ view: q.line.view, check: 'straight bent', group: q.line.group, at: run[run.length >> 1], size: off, text: `a straight ${cm(run.length * STEP)} now bows ${cm(off)}` });
    }
  }
  return out;
}

/** Stretches of two lines that ran side by side at an even distance, and no longer do. */
function uneven(was: Path[], now: Path[]): Finding[] {
  const out: Finding[] = [];
  const box = (p: P[]) => [Math.min(...p.map((q) => q[0])), Math.max(...p.map((q) => q[0])), Math.min(...p.map((q) => q[1])), Math.max(...p.map((q) => q[1]))];
  const boxes = new Map(was.map((q) => [q, box(q.p)]));
  const min = Math.round(0.2 / STEP);
  was.forEach((a, i) => {
    was.forEach((b, j) => {
      const [x, y] = [boxes.get(a)!, boxes.get(b)!];
      if (j <= i || a.line.view !== b.line.view || x[0] > y[1] + 0.08 || y[0] > x[1] + 0.08 || x[2] > y[3] + 0.08 || y[2] > x[3] + 0.08) return;
      const gaps = a.p.map((p) => nearest(b.p, p).d);
      for (let from = 0; from + min <= gaps.length; ) {
        let [lo, hi, to] = [gaps[from], gaps[from], from + 1];
        while (to < gaps.length && Math.max(hi, gaps[to]) - Math.min(lo, gaps[to]) <= 0.006) {
          lo = Math.min(lo, gaps[to]);
          hi = Math.max(hi, gaps[to]);
          to++;
        }
        if (to - from < min || lo < 0.005 || hi > 0.08) {
          from += 4;
          continue;
        }
        const [a2, b2] = [counterpart(a, now), counterpart(b, now)];
        const run = a.p.slice(from, to);
        from = to;
        const there = a2 && b2 && a2 !== b2 ? along(a2, run) : null;
        if (!there) continue;
        const after = there.map((p) => nearest(b2!.p, p).d).sort((m, n) => m - n);
        const [low, high] = [after[Math.floor(after.length * 0.03)], after[Math.floor(after.length * 0.97)]];
        if (high - low <= UNEVEN || Math.abs(after[after.length >> 1] - (lo + hi) / 2) > 0.04) continue;
        out.push({ view: a.line.view, check: 'border uneven', group: `${a.line.group} beside ${b.line.group}`, at: run[run.length >> 1], size: high - low, text: `ran ${cm((lo + hi) / 2)} apart for ${cm(run.length * STEP)}, now ${cm(low)} to ${cm(high)}` });
      }
    });
  });
  return out;
}

/** A line cut where it turns sharply, so each piece is one edge. */
function edges(q: Path): P[][] {
  const cuts = corners(q).filter((c) => c.turn > 40).map((c) => c.k);
  if (!cuts.length) return [q.p];
  const ring = q.line.closed ? [...q.p.slice(cuts[0]), ...q.p.slice(0, cuts[0] + 1)] : q.p;
  const at = q.line.closed ? [...cuts.map((k) => k - cuts[0]), ring.length - 1] : [0, ...cuts, ring.length - 1];
  return at.slice(1).map((end, i) => ring.slice(at[i], end + 1));
}

/** Where an edge goes down and then a little way back up, or the reverse. */
export function dips(q: Path): { at: P; depth: number }[] {
  const out: { at: P; depth: number }[] = [];
  const HOLD = 0.006;
  for (const e of edges(q)) {
    // The turning points of its height, ignoring anything under 6 mm.
    const turns = [0];
    let [way, far] = [0, 0];
    for (let k = 1; k < e.length; k++) {
      const d = e[k][1] - e[far][1];
      if (way === 0 && Math.abs(d) > HOLD) [way, far] = [Math.sign(d), k];
      else if (way !== 0 && d * way > 0) far = k;
      else if (way !== 0 && -d * way > HOLD) {
        turns.push(far);
        [way, far] = [-way, k];
      }
    }
    turns.push(far);
    for (let i = 1; i + 1 < turns.length; i++) {
      const before = Math.abs(e[turns[i]][1] - e[turns[i - 1]][1]);
      const after = Math.abs(e[turns[i + 1]][1] - e[turns[i]][1]);
      const depth = Math.min(before, after);
      if (depth > 0.008 && depth < 0.06) out.push({ at: e[turns[i]], depth });
    }
  }
  return out;
}

/** Small turn-backs in painted edges: new or grown ones are changes, the rest stand. */
function turnBacks(was: Path[], now: Path[]): Finding[] {
  const painted = (q: Path) => q.line.group.includes('paint') || q.line.group === 'panel';
  const before = was.filter(painted).flatMap((q) => dips(q).map((d) => ({ ...d, view: q.line.view })));
  return now.filter(painted).flatMap((q) =>
    dips(q).map((d): Finding => {
      // The nearest one, or a dip is measured against its smaller neighbour.
      const old = before.filter((o) => o.view === q.line.view && dist(o.at, d.at) < 0.4).sort((m, n) => dist(m.at, d.at) - dist(n.at, d.at))[0];
      const standing = !!old && d.depth < old.depth + 0.005;
      return { view: q.line.view, check: !old ? 'new dip' : standing ? 'dip' : 'dip grew', group: q.line.group, at: d.at, size: d.depth, standing, text: `the edge turns back ${cm(d.depth)}${old ? `, ${cm(old.depth)} in the reference` : ''}` };
    }),
  );
}

function inside(poly: P[], [x, y]: P): boolean {
  let odd = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [a, b] = [poly[i], poly[j]];
    if (a[1] > y !== b[1] > y && x < a[0] + ((y - a[1]) / (b[1] - a[1])) * (b[0] - a[0])) odd = !odd;
  }
  return odd;
}

/** The share of a piece of lettering's ink on each paint, the most first. */
export function paintsUnder(item: Lettering, areas: Area[]): [string, number][] {
  const on = areas.filter((a) => a.view === item.view);
  const count = new Map<string, number>();
  for (const p of item.pts) {
    let paint = 'body';
    for (const a of on) if (inside(a.outer, p) && !(a.inner && inside(a.inner, p))) paint = a.paint;
    count.set(paint, (count.get(paint) ?? 0) + 1);
  }
  return [...count].map(([k, n]): [string, number] => [k, n / item.pts.length]).sort((a, b) => b[1] - a[1]);
}

/** Lettering that lies across two paints. */
function straddling(was: Dump, now: Dump): Finding[] {
  const off = (d: Dump, item: Lettering) => 1 - paintsUnder(item, d.areas)[0][1];
  return now.lettering.flatMap((item): Finding[] => {
    const share = off(now, item);
    if (share < 0.01) return [];
    const old = was.lettering.filter((o) => o.name === item.name && o.view === item.view);
    const before = old.length ? Math.min(...old.map((o) => off(was, o))) : null;
    const standing = before !== null && share < before + 0.01;
    const paints = paintsUnder(item, now.areas).map(([k, n]) => `${(n * 100).toFixed(0)}% on ${k}`).join(', ');
    const mid = item.pts.reduce((t, p) => [t[0] + p[0] / item.pts.length, t[1] + p[1] / item.pts.length], [0, 0]) as P;
    return [{ view: item.view, check: 'lettering across paints', group: item.name, at: mid, size: share, standing, text: `${paints}${before === null ? '' : `; ${(before * 100).toFixed(0)}% off its main paint in the reference`}` }];
  });
}

const CELL = 0.01;
const GRID = { x0: -3, y0: 0, w: 1200, h: 400 };

/** What's on top at each centimetre of a view, filled a row at a time. */
function painting(areas: Area[], view: View, names: string[]): Uint8Array {
  const grid = new Uint8Array(GRID.w * GRID.h);
  for (const a of areas) {
    if (a.view !== view) continue;
    if (!names.includes(a.paint)) names.push(a.paint);
    const value = names.indexOf(a.paint);
    const rings = a.inner ? [a.outer, a.inner] : [a.outer];
    for (let row = 0; row < GRID.h; row++) {
      const y = GRID.y0 + (row + 0.5) * CELL;
      const cuts: number[] = [];
      for (const ring of rings) {
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
          const [p, q] = [ring[i], ring[j]];
          if (p[1] > y !== q[1] > y) cuts.push(p[0] + ((y - p[1]) / (q[1] - p[1])) * (q[0] - p[0]));
        }
      }
      cuts.sort((m, n) => m - n);
      for (let k = 0; k + 1 < cuts.length; k += 2) {
        const from = Math.max(0, Math.round((cuts[k] - GRID.x0) / CELL));
        const to = Math.min(GRID.w, Math.round((cuts[k + 1] - GRID.x0) / CELL));
        if (to > from) grid.fill(value, row * GRID.w + from, row * GRID.w + to);
      }
    }
  }
  return grid;
}

/** Places that are another paint or material than they were, edges that only shifted a little aside. */
function repainted(was: Dump, now: Dump): Finding[] {
  return (['front', 'side'] as const).flatMap((view) => {
    const names = ['bare'];
    const [a, b] = [painting(was.areas, view, names), painting(now.areas, view, names)];
    const cells = new Map<number, number[]>();
    for (let row = 1; row < GRID.h - 1; row++) {
      for (let col = 1; col < GRID.w - 1; col++) {
        const i = row * GRID.w + col;
        if (a[i] === b[i]) continue;
        // Only where the whole 3 cm square round it went from the one to the other.
        const solid = [-GRID.w, 0, GRID.w].every((dy) => [-1, 0, 1].every((dx) => a[i + dy + dx] === a[i] && b[i + dy + dx] === b[i]));
        if (!solid) continue;
        const k = a[i] * 256 + b[i];
        if (!cells.has(k)) cells.set(k, []);
        cells.get(k)!.push(i);
      }
    }
    return [...cells].flatMap(([k, all]): Finding[] => {
      const area = all.length * CELL * CELL;
      if (area < 0.01) return [];
      const i = all[all.length >> 1];
      const at: P = [GRID.x0 + ((i % GRID.w) + 0.5) * CELL, GRID.y0 + (Math.floor(i / GRID.w) + 0.5) * CELL];
      const [from, to] = [names[k >> 8], names[k & 255]];
      return [{ view, check: 'repainted', group: `${from} is now ${to}`, at, size: area, text: `over ${(area * 1e4).toFixed(0)} cm² in all` }];
    });
  });
}

/** The livery's own colours that are no longer the same. */
function recoloured(was: Dump, now: Dump): Finding[] {
  return Object.entries(now.colours ?? {}).flatMap(([name, colour]): Finding[] => {
    const old = was.colours?.[name];
    return old && old !== colour ? [{ view: 'side', check: 'recoloured', group: name, at: [0, 0], size: 1, text: `${old} is now ${colour}` }] : [];
  });
}

/** A front is mostly mirrored: one finding for the pair, or for a border. */
function mirrored(found: Finding[]): Finding[] {
  const out: Finding[] = [];
  for (const f of found.sort((a, b) => b.size - a.size)) {
    const twin = out.find((o) => {
      if (o.check !== f.check || o.view !== f.view) return false;
      // Several kinds of line run along one border, and each says it's uneven.
      if (f.check === 'border uneven' && dist(o.at, f.at) < 0.08) return true;
      return o.group === f.group && Math.abs(o.size - f.size) < 0.01 && dist(o.at, f.view === 'front' ? [-f.at[0], f.at[1]] : f.at) < 0.08;
    });
    if (!twin) out.push(f);
  }
  return out;
}

export function compare(was: Dump, now: Dump): Finding[] {
  const [a, b] = [paths(was), paths(now)];
  const [solidA, solidB] = [a.filter((q) => !(q.stripe ?? thin(q.line))), b.filter((q) => !(q.stripe ?? thin(q.line)))];
  return mirrored([
    ...straddling(was, now),
    ...repainted(was, now),
    ...recoloured(was, now),
    ...cornerChanges(solidA, solidB, 'corner gone'),
    ...cornerChanges(solidB, solidA, 'corner added'),
    ...bent(solidA, solidB),
    ...uneven(solidA, solidB),
    ...turnBacks(solidA, solidB),
    ...moved(a, b, 'moved'),
    ...moved(b, a, 'new'),
  ]);
}

/** Moves as one line for each kind of thing: after a reshape there are dozens. */
export function summarised(found: Finding[]): Finding[] {
  const moves = new Map<string, Finding[]>();
  const rest = found.filter((f) => {
    if (f.check !== 'moved' && f.check !== 'new') return true;
    const k = `${f.view} ${f.check} ${f.group}`;
    moves.set(k, [...(moves.get(k) ?? []), f]);
    return false;
  });
  return [...rest, ...[...moves.values()].map((all) => ({ ...all[0], text: all.length > 1 ? `${all.length} places, the largest: ${all[0].text}` : all[0].text }))];
}

/** Points within 0.3 mm of the line through the ones kept are dropped, and the rest rounded, so a reference is small. */
function simpler(pts: P[]): P[] {
  const keep = new Set([0, pts.length - 1]);
  const todo: [number, number][] = [[0, pts.length - 1]];
  while (todo.length) {
    const [i, j] = todo.pop()!;
    const [a, b] = [pts[i], pts[j]];
    const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
    let [worst, at] = [0.0003, -1];
    for (let k = i + 1; k < j; k++) {
      const t = Math.max(0, Math.min(1, ((pts[k][0] - a[0]) * dx + (pts[k][1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
      const off = Math.hypot(pts[k][0] - a[0] - t * dx, pts[k][1] - a[1] - t * dy);
      if (off > worst) [worst, at] = [off, k];
    }
    if (at < 0) continue;
    keep.add(at);
    todo.push([i, at], [at, j]);
  }
  return [...keep].sort((i, j) => i - j).map((k) => round(pts[k]));
}

const round = ([x, y]: P): P => [Math.round(x * 1e4) / 1e4, Math.round(y * 1e4) / 1e4];

/** Both versions go through this, so a kept reference compares exactly as its commit would. */
export function compact(d: Dump): Dump {
  return {
    lines: d.lines.map((l) => ({ ...l, pts: simpler(l.pts) })),
    areas: d.areas.map((a) => ({ ...a, outer: simpler(a.outer), ...(a.inner ? { inner: simpler(a.inner) } : {}) })),
    lettering: d.lettering.map((l) => ({ ...l, pts: l.pts.map(round) })),
    colours: d.colours,
  };
}
