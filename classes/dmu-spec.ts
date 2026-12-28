import type { Band, Car, ClassArt, Door, Face, Family, Form, Livery, Nose, Pt, Swoosh } from '../model/types';
import { corners, peanut, rounded, rrect } from '../model/shapes';
import { besides, carOf, faceU, fracOf, mirror, type CarSpec } from '../model/spec';
import { inside } from '../pipeline/outline';
import { noseHalfWidth } from '../pipeline/shell';

// The Turbostar and Sprinter families, and others since (the Danish trains among
// them), are built from their measured specs
// (classes/<code>/spec.json, the method in CONTRIBUTING.md): the
// geometry in metres, the face in metres from its centre line, and each
// operator's livery in metres under `liveries.<ATOC>`, so one spec serves
// every operator running the class.

type Num4 = readonly [number, number, number, number];
type Coords = readonly (readonly number[])[];

/** A face item: a rounded rectangle or an outline, in metres from the centre line. */
export type FaceItem = {
  m?: readonly [number, number];
  y?: readonly [number, number];
  r?: number | Num4;
  pts?: Coords;
  /** A round one: across, up and its radius. Drawn as 32 points, since a radius on so small a square comes out eight-sided. */
  dot?: readonly [number, number, number];
  mirror?: boolean;
  color?: string;
};

type LampSpec = { m: number; y: number; r: number };

export type FaceSpec = {
  halfWidth: number;
  depth: number;
  bottom?: number;
  panel?: FaceItem[];
  dark?: FaceItem[];
  screens?: FaceItem[];
  lights?: FaceItem[];
  lamps?: {
    head?: LampSpec;
    tail?: LampSpec;
    /** Every lamp in the near cluster, where there are more than a head and a tail. */
    units?: (LampSpec & { kind: 'head' | 'tail' | 'marker'; deep?: number })[];
    order?: string;
    /** The black ring round each lamp, when the cluster is drawn round its lamps. */
    rim?: number;
  };
  gangway?: FaceItem;
  gangwayFrame?: Omit<NonNullable<Face['gangwayFrame']>, 'outline'> & { outline: FaceItem };
  lines?: FaceItem[];
  /** A long nose's gaps between panels (`Face.gaps`). */
  gaps?: { pts: Coords; flank?: Coords; tail?: Coords; width: number; swell?: number; depth?: number; bead?: string }[];
  /** Small openings with walls (`Face.pockets`). */
  pockets?: (FaceItem & { depth: number; color?: string; flush?: boolean })[];
  /** Blocks standing out ahead of the face (an anticlimber). */
  blocks?: (FaceItem & { depth: number; ribs?: number; follow?: boolean; color?: string })[];
  grilles?: FaceItem[];
  /** Openings cut back into the face (the one the coupler stands in). */
  recesses?: (FaceItem & { depth: number })[];
  shapes?: FaceItem[];
  /** The livery's line at the cantrail over a long nose, [m, y] from one side to the other (`Face.cantrailLine`). */
  cantrailLine?: Coords;
  cantrailBreaks?: Coords;
  grillesInPaint?: Face['grillesInPaint'];
  number?: { text: string; m: number; y: number; height: number; color?: string; both?: boolean; weight?: 'regular' | 'light' | 'bold' };
  wipers?: { pivot: readonly [number, number]; tip: readonly [number, number]; blade?: readonly [readonly [number, number], readonly [number, number]]; elbow?: readonly [number, number]; pantograph?: boolean; heavy?: number; mirror?: boolean }[];
  /** Marker lamps standing proud of the dome, [m, y] (`Face.roofLamps`). */
  roofLamps?: { m: number; y: number; r: number; color?: string }[];
  /** Screw heads on the face, [m, y] (`Face.screws`). */
  screws?: { m: number; y: number; r?: number; color?: string; flat?: boolean; socket?: boolean }[];
  /** Grab handles across the face, [m, y] at each end, and the other side's the same mirrored with `mirror`. */
  handles?: { from: readonly [number, number]; to: readonly [number, number]; mirror?: boolean; out?: number }[];
  lampRim?: Face['lampRim'];
  lampMargin?: Face['lampMargin'];
  lampLip?: Face['lampLip'];
  lampStyle?: Face['lampStyle'];
  lampBack?: Face['lampBack'];
  headLens?: Face['headLens'];
  ledPattern?: Face['ledPattern'];
  tailLens?: Face['tailLens'];
  /** A solid moulding under the face each side of the coupler, in metres (`Face.valance`). */
  valance?: Face['valance'];
  lampGlow?: Face['lampGlow'];
  lampColour?: Face['lampColour'];
  screenColour?: Face['screenColour'];
  screenTint?: string;
  glassDirt?: number;
  glassFlat?: boolean;
  cabLining?: Face['cabLining'];
  lampDim?: boolean;
  screenRoughness?: number;
  screenBands?: FaceItem[];
};

type CarSpecIn = Omit<CarSpec, 'doors' | 'hoppers'> & {
  doors: (Door & { kind?: string })[];
  /** Opening windows (`Car.hoppers`): the bar's height and which windows have one. */
  opening?: Car['hoppers'];
};

export type ModelSpec = {
  heights: { bottom: number; cantrail: number; roof: number; well?: number; window: readonly [number, number] };
  wheel: number;
  wheelbase: number;
  windowRadius?: number;
  endRadius?: number;
  roadSpecks?: ClassArt['roadSpecks'];
  cab: CarSpecIn;
  next: CarSpecIn;
  /** `long`: the face is seen head-on and laid over a long nose (`Form.front`) instead of standing flat. */
  nose: { long?: boolean; buffers?: number; bufferHeads?: Nose['bufferHeads']; /** Where the coupler is (`Nose.coupler`), where it isn't under the nose's foot. */ coupler?: Nose['coupler']; profile: Coords; windscreen?: Coords; surround?: Coords; glazing?: Coords[]; panel?: Coords; lines?: Coords[]; glazingOnNose?: boolean };
  form?: Form;
  face: FaceSpec;
  plough?: ClassArt['plough'];
  /** Steel pressed into ribs, as `ClassArt.flutes`: a loco's stainless coach. */
  flutes?: ClassArt['flutes'];
  variants?: Record<string, Partial<ModelSpec>>;
};

export type LiverySpec = {
  body: string;
  roof: string;
  roofKit?: string;
  coupler?: string;
  doors?: string;
  windowBand?: string;
  windowBandFrom?: number;
  ribbon?: string;
  panel?: string;
  face?: string;
  gangway?: string;
  surround?: string;
  under?: string;
  dome?: string;
  domeFrom?: number;
  chin?: string;
  sill?: string;
  glass?: string;
  saloon?: number;
  mirror?: number;
  bands?: { y: readonly [number, number]; color: string; from?: number; to?: number; car?: 'cab' | 'next'; slant?: number }[];
  shapes?: { car?: 'cab' | 'next'; pts: Coords; color: string; layer?: 'under' | 'doors'; dots?: number; dotFade?: Swoosh['dotFade']; radius?: number }[];
  doorStripes?: Livery['doorStripes'];
  faceShapes?: FaceItem[];
  facePanel?: FaceItem[];
  /** Logos and wordmarks, as `Livery.branding` (metres along the car and up). */
  branding?: Livery['branding'];
  /** The unit's number where the sides carry it. */
  numbers?: Livery['numbers'];
  /** As `Livery.coat`, `Livery.brakeDust` and `Livery.spots`. */
  coat?: number;
  blackCoat?: Livery['blackCoat'];
  brakeDust?: string;
  spots?: number;
  /** The unit number where this operator puts it, over the face's (text, place or colour). */
  number?: Partial<NonNullable<FaceSpec['number']>>;
  /** The colours that are bare stainless steel, as `Livery.steel`. */
  steel?: Livery['steel'];
};

export type DmuSpec = { class: string; model: ModelSpec; liveries: Record<string, LiverySpec> };

const pt = (p: readonly number[]): Pt => (p[2] ? [p[0], p[1], 1] : [p[0], p[1]]);
const pts = (c: Coords): Pt[] => c.map(pt);

/** A face item's outlines in metres: one, or two where it's mirrored. An outline's corners are rounded by `r`, or a little. */
function outlines(item: FaceItem): Pt[][] {
  let shape: Pt[];
  if (item.dot) {
    const [m, y, r] = item.dot;
    shape = Array.from({ length: 32 }, (_, k) => [m + r * Math.cos((k * Math.PI) / 16), y + r * Math.sin((k * Math.PI) / 16), 1] as Pt);
  }
  // A half drawn to the centre line meets its mirror there, with no corner to round.
  else if (item.pts) shape = rounded(item.mirror ? item.pts.map((p) => (p[0] === 0 ? [p[0], p[1], 1] : p)) : item.pts, typeof item.r === 'number' ? item.r : 0.06);
  else {
    const [a, b] = item.m!;
    const [lo, hi] = item.y!;
    const r = item.r ?? 0;
    shape = rrect(Math.min(a, b), lo, Math.max(a, b), hi, typeof r === 'number' ? [r, r, r, r] : r);
  }
  return item.mirror ? [shape, mirror(shape)] : [shape];
}

/** Merges a variant over the model: objects key by key, anything else replaced. */
function merge<T>(base: T, over: Partial<T> | undefined): T {
  if (!over) return base;
  const out: Record<string, unknown> = { ...(base as Record<string, unknown>) };
  for (const [k, v] of Object.entries(over)) {
    const b = out[k];
    out[k] = v && typeof v === 'object' && !Array.isArray(v) && b && typeof b === 'object' && !Array.isArray(b) ? merge(b, v as Partial<typeof b>) : v;
  }
  return out as T;
}

const car = ({ opening, doors, ...rest }: CarSpecIn): Car =>
  carOf({ ...rest, doors: doors.map(({ kind: _kind, ...d }) => d), ...(opening ? { hoppers: opening } : {}) });

/**
 * The flat front from its spec, in u across the face. A livery's own
 * paint on the front (`faceShapes`, `facePanel`) comes in through `livery`,
 * and a shape whose colour names a livery field takes that operator's.
 */
function faceOf(f: FaceSpec, livery?: LiverySpec): Face {
  const u = faceU(f.halfWidth);
  const all = (items: FaceItem[] | undefined) => (items ?? []).flatMap(outlines).map(u);
  const colour = (c: string) => (c.startsWith('#') || c === 'under' ? c : ((livery as Record<string, unknown> | undefined)?.[c] as string | undefined) ?? c);
  const panels = all(livery?.facePanel ?? f.panel);
  const lights = (f.lights ?? []).flatMap(outlines);
  // The near cluster's lamps, measured; the far one's mirror them.
  const units = f.lamps?.units ?? [
    ...(f.lamps?.head ? [{ kind: 'head' as const, ...f.lamps.head }] : []),
    ...(f.lamps?.tail ? [{ kind: 'tail' as const, ...f.lamps.tail }] : []),
  ];
  // Without a drawn housing, each cluster is drawn round its own lamps.
  const housings =
    lights.length || units.length < 2
      ? lights
      : [1, -1].map((s) => {
          const [a, b] = units.map((l) => [s * l.m, l.y, l.r + (f.lamps?.rim ?? 0.02)] as const);
          return peanut(a, b, 0.03);
        });
  const centre = (p: Pt[]) => p.reduce((t, q) => t + q[0], 0) / p.length;
  // Each housing holds the lamps inside it, where the housings are drawn and some are; else all of its side's.
  const lampUnits = units.length
    ? housings.map((h) => {
        const s = Math.sign(centre(h)) || 1;
        const all = units.map((l) => ({ ...l, m: s * l.m }));
        const own = all.filter((l) => inside(h as [number, number][], [l.m, l.y]));
        return (own.length ? own : all).map((l) => ({ kind: l.kind, at: u([[l.m, l.y]])[0] as [number, number], r: l.r, ...(l.deep ? { deep: l.deep } : {}) }));
      })
    : undefined;
  const closed = (p: Pt[]) => [...p, p[0]];
  // A livery may carry the whole number where the face has none of its own (the 333's).
  const own = livery?.number;
  const whole = own?.text !== undefined && own.m !== undefined && own.y !== undefined && own.height !== undefined ? { ...own, text: own.text, m: own.m, y: own.y, height: own.height } : undefined;
  const number = f.number ? { ...f.number, ...own } : whole;
  const wipers = (f.wipers ?? []).flatMap((w) => {
    const at = (s: number, q: readonly [number, number]) => u([[s * q[0], q[1]]])[0] as [number, number];
    const one = (s: number) => ({
      pivot: at(s, w.pivot),
      tip: at(s, w.tip),
      ...(w.blade ? { blade: [at(s, w.blade[0]), at(s, w.blade[1])] as const } : {}),
      ...(w.elbow ? { elbow: at(s, w.elbow) } : {}),
      ...(w.pantograph ? { pantograph: true } : {}),
      ...(w.heavy ? { heavy: w.heavy } : {}),
    });
    return w.mirror ? [one(1), one(-1)] : [one(1)];
  });
  const roofLamps = (f.roofLamps ?? []).map((l) => ({ at: u([[l.m, l.y]])[0] as [number, number], r: l.r, ...(l.color ? { color: l.color } : {}) }));
  const screws = (f.screws ?? []).map((l) => ({ at: u([[l.m, l.y]])[0] as [number, number], ...(l.r ? { r: l.r } : {}), ...(l.color ? { color: colour(l.color) } : {}), ...(l.flat ? { flat: true } : {}), ...(l.socket ? { socket: true } : {}) }));
  const handles = (f.handles ?? []).flatMap((h) => {
    const one = (s: number) => ({ from: u([[s * h.from[0], h.from[1]]])[0] as [number, number], to: u([[s * h.to[0], h.to[1]]])[0] as [number, number], ...(h.out ? { out: h.out } : {}) });
    return h.mirror ? [one(1), one(-1)] : [one(1)];
  });
  const shapes = [...(f.shapes ?? []), ...(livery?.faceShapes ?? [])].flatMap((s) => outlines(s).map((p) => ({ pts: u(p), color: colour(s.color ?? 'under') })));
  return {
    depth: f.depth,
    ...(f.bottom !== undefined ? { bottom: f.bottom } : {}),
    ...(panels.length ? { panel: panels[0], panels: panels.slice(1) } : {}),
    dark: all(f.dark),
    screens: all(f.screens),
    lights: housings.map(u),
    ...(lampUnits ? { lampUnits } : {}),
    ...(f.lamps?.order === 'head inboard' ? { headlamps: 'inboard' as const } : {}),
    ...(f.gangway ? { gangway: u(outlines(f.gangway)[0]) } : {}),
    ...(f.gangwayFrame
      ? { gangwayFrame: { ...f.gangwayFrame, outline: u(outlines(f.gangwayFrame.outline)[0]) } }
      : {}),
    lines: (f.lines ?? []).flatMap((l) => (l.pts ? (l.mirror ? [pts(l.pts), mirror(pts(l.pts))] : [pts(l.pts)]).map(u) : outlines(l).map((p) => u(closed(p))))),
    ...(f.gaps ? { gaps: f.gaps.map(({ pts: head, flank, tail, ...g }) => ({ ...g, pts: u(pts(head)), ...(flank ? { flank: pts(flank) } : {}), ...(tail ? { tail: u(pts(tail)) } : {}) })) } : {}),
    ...(f.pockets ? { pockets: f.pockets.flatMap((k) => outlines(k).map((p) => ({ outline: u(p), depth: k.depth, ...(k.color ? { color: k.color } : {}), ...(k.flush ? { flush: true } : {}) }))) } : {}),
    ...(f.blocks ? { blocks: f.blocks.flatMap((b) => outlines(b).map((p) => ({ outline: u(p), depth: b.depth, ...(b.ribs !== undefined ? { ribs: b.ribs } : {}), ...(b.follow ? { follow: true } : {}), ...(b.color ? { color: b.color } : {}) }))) } : {}),
    ...(f.grilles ? { grilles: all(f.grilles) } : {}),
    ...(f.grillesInPaint ? { grillesInPaint: f.grillesInPaint } : {}),
    ...(f.recesses ? { recesses: f.recesses.flatMap((r) => outlines(r).map((p) => ({ outline: u(p), depth: r.depth }))) } : {}),
    ...(shapes.length ? { shapes } : {}),
    ...(f.cantrailLine ? { cantrailLine: u(pts(f.cantrailLine)) } : {}),
    ...(f.cantrailBreaks ? { cantrailBreaks: u(pts(f.cantrailBreaks)) } : {}),
    ...(wipers.length ? { wipers } : {}),
    ...(handles.length ? { handles } : {}),
    ...(roofLamps.length ? { roofLamps } : {}),
    ...(screws.length ? { screws } : {}),
    ...(number ? { number: { text: number.text, at: u([[number.m, number.y]])[0] as [number, number], height: number.height, color: number.color, both: number.both, ...(number.weight ? { weight: number.weight } : {}) } } : {}),
    ...(f.lampRim ? { lampRim: f.lampRim } : {}),
    ...(f.lampMargin ? { lampMargin: f.lampMargin } : {}),
    ...(f.lampLip === false ? { lampLip: false } : {}),
    ...(f.lampStyle ? { lampStyle: f.lampStyle } : {}),
    ...(f.headLens ? { headLens: f.headLens } : {}),
    ...(f.ledPattern ? { ledPattern: f.ledPattern } : {}),
    ...(f.lampBack ? { lampBack: colour(f.lampBack) } : {}),
    ...(f.tailLens ? { tailLens: f.tailLens } : {}),
    ...(f.valance ? { valance: f.valance } : {}),
    ...(f.lampGlow !== undefined ? { lampGlow: f.lampGlow } : {}),
    ...(f.lampColour ? { lampColour: f.lampColour } : {}),
    ...(f.screenColour ? { screenColour: f.screenColour } : {}),
    ...(f.cabLining ? { cabLining: f.cabLining } : {}),
    ...(f.lampDim ? { lampDim: true } : {}),
    ...(f.screenRoughness ? { screenRoughness: f.screenRoughness } : {}),
    ...(f.screenBands ? { screenBands: all(f.screenBands) } : {}),
    ...(f.screenTint ? { screenTint: f.screenTint } : {}),
    ...(f.glassDirt !== undefined ? { glassDirt: f.glassDirt } : {}),
    ...(f.glassFlat ? { glassFlat: true } : {}),
  };
}

/** A face drawn in metres either side of its centre line, as `Form.front` wants it: u across the body's own width at each height. */
function headOn(face: Face, halfWidth: number, art: ClassArt, form: Form): Face {
  const width = noseHalfWidth(art, form);
  const at = (v: unknown): unknown => {
    if (Array.isArray(v)) {
      if (v.length >= 2 && v.length <= 3 && v.every((n) => typeof n === 'number')) {
        const [u, y, ...corner] = v as number[];
        return [0.5 + ((u - 0.5) * halfWidth) / width(y), y, ...corner];
      }
      return v.map(at);
    }
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, w]) => [k, at(w)]));
    return v;
  };
  const { bottom: _bottom, ...rest } = face;
  return { ...(at(rest) as Face), depth: 0 };
}

function artOf(m: ModelSpec, family: Family, livery?: LiverySpec): Omit<ClassArt, 'byOperator'> {
  const n = m.nose;
  const face = faceOf(m.face, livery);
  const nose: Nose = {
    profile: pts(n.profile),
    ...(n.windscreen ? { windscreen: pts(n.windscreen) } : {}),
    ...(n.surround ? { surround: pts(n.surround) } : {}),
    ...(n.glazing ? { glazing: n.glazing.map(pts) } : {}),
    ...(n.glazingOnNose ? { glazingOnNose: true } : {}),
    ...(n.panel ? { panel: pts(n.panel) } : {}),
    ...(n.lines ? { lines: n.lines.map(pts) } : {}),
    ...(n.buffers !== undefined ? { buffers: n.buffers } : {}),
    ...(n.bufferHeads ? { bufferHeads: n.bufferHeads } : {}),
    ...(n.coupler ? { coupler: n.coupler } : {}),
    ...(n.long ? {} : { face }),
  };
  const art: Omit<ClassArt, 'byOperator'> = {
    family,
    nose,
    heights: { ...m.heights, window: [m.heights.window[0], m.heights.window[1]] },
    wheel: m.wheel,
    wheelbase: m.wheelbase,
    ...besides(m),
    ...(m.windowRadius !== undefined ? { windowRadius: m.windowRadius } : {}),
    ...(m.endRadius !== undefined ? { endRadius: m.endRadius } : {}),
    ...(m.roadSpecks !== undefined ? { roadSpecks: m.roadSpecks } : {}),
    ...(m.flutes ? { flutes: m.flutes } : {}),
    cab: car(m.cab),
    next: car(m.next),
    ...(m.form ? { form: m.form } : {}),
  };
  return n.long && m.form ? { ...art, form: { ...m.form, front: headOn(face, m.face.halfWidth, art, m.form) } } : art;
}

/**
 * A class from its spec. The base is drawn with the first operator's
 * livery-specific front paint; an operator whose front paint or sub-class
 * differs gets its own `byOperator` entry.
 */
export function artFromSpec(spec: DmuSpec, family: Family, first: string): ClassArt {
  const base = artOf(spec.model, family, spec.liveries[first]);
  const byOperator: NonNullable<ClassArt['byOperator']> = {};
  for (const op of Object.keys(spec.liveries)) {
    if (op === first && !spec.model.variants?.[op]) continue;
    const own = artOf(merge(spec.model, spec.model.variants?.[op]), family, spec.liveries[op]);
    const diff = Object.fromEntries(Object.entries(own).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify((base as Record<string, unknown>)[k])));
    if (Object.keys(diff).length) byOperator[op] = diff;
  }
  return { ...base, ...(Object.keys(byOperator).length ? { byOperator } : {}) };
}

/** An operator's livery on a class, from the spec's metres: heights become fractions of the bodyside. */
export function liveryFromSpec(spec: DmuSpec, op: string): Livery {
  const l = spec.liveries[op];
  const h = merge(spec.model, spec.model.variants?.[op]).heights;
  const f = fracOf(h.bottom, h.cantrail);
  const bands: Band[] = (l.bands ?? []).map((b) => ({
    lo: f(b.y[0]),
    hi: f(b.y[1]),
    color: b.color,
    ...(b.from !== undefined ? { from: b.from } : {}),
    ...(b.to !== undefined ? { to: b.to } : {}),
    ...(b.car ? { car: b.car } : {}),
    ...(b.slant !== undefined ? { slant: b.slant } : {}),
  }));
  const swooshes: Swoosh[] = (l.shapes ?? []).map((s) => ({
    points: corners(s.pts).map(([x, y, c]) => (c ? [x, f(y), 1] : [x, f(y)]) as Pt),
    color: s.color,
    ...(s.car ? { car: s.car } : {}),
    ...(s.layer ? { layer: s.layer } : {}),
    ...(s.dots ? { dots: s.dots } : {}),
    ...(s.dotFade ? { dotFade: s.dotFade } : {}),
    ...(s.radius !== undefined ? { radius: s.radius } : {}),
  }));
  const keys = ['roofKit', 'coupler', 'doors', 'windowBand', 'windowBandFrom', 'ribbon', 'panel', 'face', 'gangway', 'surround', 'under', 'dome', 'domeFrom', 'chin', 'sill', 'glass', 'saloon', 'mirror', 'doorStripes', 'branding', 'numbers', 'coat', 'blackCoat', 'brakeDust', 'spots', 'steel'] as const;
  return {
    body: l.body,
    roof: l.roof,
    ...Object.fromEntries(keys.filter((k) => l[k] !== undefined).map((k) => [k, l[k]])),
    ...(bands.length ? { bands } : {}),
    ...(swooshes.length ? { swooshes } : {}),
  };
}
