import type { Car, ClassArt, Face, Family, Form, Nose, Pt } from '../model/types';
import { besides, carOf, type CarSpec } from '../model/spec';

// A long nose from its measured spec (classes/<code>/spec.json): the nose's
// centre line and plan, its front drawn head-on (`form.front`) and its
// flanks (`form.side`), the sides as in DmuSpec, a variant an operator.

type Pts = readonly (readonly number[])[];
const pts = (c: Pts): Pt[] => c.map((p) => (p[2] ? [p[0], p[1], 1] : [p[0], p[1]]) as Pt);

type CarIn = Omit<CarSpec, 'doors'> & { doors: Car['doors'] };
type LongModel = {
  heights: ClassArt['heights'];
  wheel: number;
  wheelbase: number;
  windowRadius?: number;
  endRadius?: number;
  cab: CarIn;
  next: CarIn;
  nose: { profile: Pts; glazing?: Pts[]; glazingOnNose?: boolean; lines?: Pts[] };
  form: Form;
  variants?: Record<string, unknown>;
};

function merge<T>(base: T, over: unknown): T {
  if (!over) return base;
  const out: Record<string, unknown> = { ...(base as Record<string, unknown>) };
  for (const [k, v] of Object.entries(over as Record<string, unknown>)) {
    const b = out[k];
    out[k] = v && typeof v === 'object' && !Array.isArray(v) && b && typeof b === 'object' && !Array.isArray(b) ? merge(b, v) : v;
  }
  return out as T;
}

const face = (f: Face): Face => ({
  ...f,
  ...(f.panel ? { panel: pts(f.panel as Pts) } : {}),
  ...(f.dark ? { dark: (f.dark as Pts[]).map(pts) } : {}),
  screens: (f.screens as Pts[]).map(pts),
  ...(f.lines ? { lines: (f.lines as Pts[]).map(pts) } : {}),
  ...(f.edgeLines ? { edgeLines: (f.edgeLines as Pts[]).map(pts) } : {}),
  ...(f.shapes ? { shapes: f.shapes.map((s) => ({ ...s, pts: pts(s.pts as Pts) })) } : {}),
});

function artOf(m: LongModel, family: Family): Omit<ClassArt, 'byOperator'> {
  const n: Nose = {
    profile: pts(m.nose.profile),
    ...(m.nose.glazing ? { glazing: m.nose.glazing.map(pts) } : {}),
    ...(m.nose.glazingOnNose ? { glazingOnNose: true } : {}),
    ...(m.nose.lines ? { lines: m.nose.lines.map(pts) } : {}),
  };
  const side = m.form.side;
  const form: Form = {
    ...m.form,
    ...(m.form.front ? { front: face(m.form.front) } : {}),
    ...(side
      ? { side: { ...side, ...(side.dark ? { dark: (side.dark as Pts[]).map(pts) } : {}), ...(side.lights ? { lights: (side.lights as Pts[]).map(pts) } : {}), ...(side.lines ? { lines: (side.lines as Pts[]).map(pts) } : {}) } }
      : {}),
  };
  return {
    family,
    nose: n,
    heights: m.heights,
    wheel: m.wheel,
    wheelbase: m.wheelbase,
    ...besides(m),
    ...(m.windowRadius !== undefined ? { windowRadius: m.windowRadius } : {}),
    ...(m.endRadius !== undefined ? { endRadius: m.endRadius } : {}),
    cab: carOf(m.cab as CarSpec),
    next: carOf(m.next as CarSpec),
    form,
  };
}

/** A long-nosed class from its spec, drawn for `first`, with what differs for each other operator. */
export function longNose(model: unknown, family: Family, ops: string[], first: string): ClassArt {
  const m = model as LongModel;
  const base = artOf(merge(m, m.variants?.[first]), family);
  const byOperator: NonNullable<ClassArt['byOperator']> = {};
  for (const op of ops) {
    if (op === first) continue;
    const own = artOf(merge(m, m.variants?.[op]), family);
    const diff = Object.fromEntries(Object.entries(own).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify((base as Record<string, unknown>)[k])));
    if (Object.keys(diff).length) byOperator[op] = diff;
  }
  return { ...base, ...(Object.keys(byOperator).length ? { byOperator } : {}) };
}
