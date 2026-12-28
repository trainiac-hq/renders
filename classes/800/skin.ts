// The 800's nose as a few curves (model.nose.curves in spec.json), worked out into the lists the pipeline reads.
type Pt = [number, number];

export type Curves = {
  centreLine: { foot: Pt; lower: Pt[]; upper: Pt[] };
  plans: { height: number; fullWidthBack: number; roundM: number; roundK: number }[];
  side: { leanFrom: number; leanPerMetre: number; foot: number; tuckBelow: number; tuck: number; tuckPower: number; archFrom: number; archPull: number; archShoulder: Pt; roofFlat: number };
};

type Spec = { model: { heights: { roof: number }; nose: { curves: Curves }; form: { width: number } } };

const round = (v: number) => Number(v.toFixed(6));
const linspace = (a: number, b: number, n: number) => Array.from({ length: n }, (_, i) => a + ((b - a) * i) / (n - 1));

/** y at x along straight lines between points, x rising or level; held beyond the ends. */
function interp(x: number, xs: number[], ys: number[]): number {
  let [a, b] = [0, xs.length];
  while (a < b) {
    const mid = (a + b) >> 1;
    if (xs[mid] <= x) a = mid + 1;
    else b = mid;
  }
  if (a === 0) return ys[0];
  if (a === xs.length) return ys[a - 1];
  return ys[a - 1] + ((ys[a] - ys[a - 1]) * (x - xs[a - 1])) / (xs[a] - xs[a - 1]);
}

function bezier(c: Pt[], t: number[]): Pt[] {
  const n = c.length - 1;
  const choose = c.map((_, i) => Array.from({ length: i }, (_, k) => (n - k) / (k + 1)).reduce((p, q) => p * q, 1));
  return t.map((u) => c.reduce<Pt>(([x, y], p, i) => {
    const w = choose[i] * (1 - u) ** (n - i) * u ** i;
    return [x + w * p[0], y + w * p[1]];
  }, [0, 0]));
}

/** `count` points evenly spaced along a polyline. */
function evenly(line: Pt[], count: (length: number) => number): Pt[] {
  const along = [0];
  for (let i = 1; i < line.length; i++) along.push(along[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
  const length = along[along.length - 1];
  const [xs, ys] = [line.map((p) => p[0]), line.map((p) => p[1])];
  return linspace(0, length, count(length)).map((d) => [interp(d, along, xs), interp(d, along, ys)]);
}

/** A natural cubic through (x, v), held beyond the ends. */
function cubic(x: number[], v: number[]): (at: number) => number {
  const n = x.length;
  const d = x.slice(1).map((b, i) => b - x[i]);
  // Second derivatives, none at the ends, by the tridiagonal sweep.
  const [c, r, m] = [new Array(n).fill(0), new Array(n).fill(0), new Array(n).fill(0)];
  for (let i = 1; i < n - 1; i++) {
    const pivot = 2 * (d[i - 1] + d[i]) - d[i - 1] * c[i - 1];
    c[i] = d[i] / pivot;
    r[i] = (6 * ((v[i + 1] - v[i]) / d[i] - (v[i] - v[i - 1]) / d[i - 1]) - d[i - 1] * r[i - 1]) / pivot;
  }
  for (let i = n - 2; i > 0; i--) m[i] = r[i] - c[i] * m[i + 1];
  return (at) => {
    const h = Math.min(x[n - 1], Math.max(x[0], at));
    let i = 0;
    while (i < n - 2 && h >= x[i + 1]) i++;
    const [a, b, k] = [x[i + 1] - h, h - x[i], d[i]];
    return (m[i] * a ** 3) / (6 * k) + (m[i + 1] * b ** 3) / (6 * k) + (v[i] / k - (m[i] * k) / 6) * a + (v[i + 1] / k - (m[i + 1] * k) / 6) * b;
  };
}

/** The front's centre line, [metres back, height], from the chin's foot to the roof. */
function profile({ foot, lower, upper }: Curves['centreLine'], roof: number): Pt[] {
  const t = linspace(0, 1, 600);
  const low = bezier(lower, t);
  const lowest = low.reduce((best, p, i) => (p[1] < low[best][1] ? i : best), 0);
  const line = evenly([foot, ...low.slice(0, lowest + 1).reverse(), ...bezier(upper, t).slice(1)], () => 220);
  let top = -Infinity;
  const out = line.map(([x, y]): Pt => [x, Math.min((top = Math.max(top, y)), roof)]);
  out[out.length - 1][1] = roof;
  return out;
}

/** Half the bodyside's section, [half width, height]: a straight lean, a tuck below it and an arch over it. */
function section(s: Curves['side'], half: number, roof: number): Pt[] {
  const lean = (y: number) => half - s.leanPerMetre * (y - s.leanFrom);
  const low = linspace(s.foot, s.archFrom, 800).map((y): Pt => [lean(y) - s.tuck * Math.max(0, s.tuckBelow - y) ** s.tuckPower, y]);
  const from: Pt = [lean(s.archFrom), s.archFrom];
  const up = (k: number): Pt => [from[0] - (k * s.leanPerMetre) / Math.hypot(s.leanPerMetre, 1), from[1] + k / Math.hypot(s.leanPerMetre, 1)];
  const arch = bezier([from, up(s.archPull), up(2 * s.archPull), s.archShoulder, [s.roofFlat, roof], [0, roof]], linspace(0, 1, 800).slice(1));
  return evenly([...low, ...arch], (length) => Math.floor(length / 0.04) + 1).map(([x, y]) => [round(x), round(y)]);
}

export function withSkin<T>(spec: T): T {
  const { model } = spec as unknown as Spec;
  const { curves } = model.nose;
  const roof = model.heights.roof;
  const line = profile(curves.centreLine, roof);
  const [backs, heights] = [line.map((p) => p[0]), line.map((p) => p[1])];
  // At the centre line's own heights, or the two straight-line samplings ripple against each other.
  const at = [0.4];
  for (const y of heights) if (y > at[at.length - 1] + 0.004) at.push(y);
  at[at.length - 1] = roof;
  const through = (key: 'fullWidthBack' | 'roundM' | 'roundK') => cubic(curves.plans.map((p) => p.height), curves.plans.map((p) => p[key]));
  const [back, roundM, roundK] = [through('fullWidthBack'), through('roundM'), through('roundK')];
  const across = linspace(0, Math.PI / 2, 81).map(Math.sin);
  return {
    ...spec,
    model: {
      ...model,
      nose: { ...model.nose, profile: line.map(([x, y]) => [round(x), round(y)]) },
      form: {
        ...model.form,
        section: section(curves.side, model.form.width / 2, roof),
        setback: at.map((y) => [y, round(back(y) - interp(y, heights, backs))]),
        // Each plan runs from the centre line out, leaving the side with no step in its curve.
        plans: at.map((y) => {
          const [m, k] = [roundM(y), roundK(y)];
          return { y, plan: across.map((u) => [round(u), round(1 - Math.max(0, 1 - u ** m) ** (1 / k))]) };
        }),
      },
    },
  };
}
