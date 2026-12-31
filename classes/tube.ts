import type { Car, ClassArt, Door, Face, Form, LampSpot, Linkage, Part, Pt, RoofItem, Windows } from '../model/types';
import { existsSync, readFileSync } from 'node:fs';
import { sample } from '../model/curve';
import { peanut, rrect } from '../model/shapes';
import { besides, mirror } from '../model/spec';
import { curvePolyline } from '../pipeline/layout';
import { densify } from '../pipeline/outline';
import { noseHalfWidth, smoothTable } from '../pipeline/shell';
import spec1972 from './1972/spec.json';
import spec1973 from './1973/spec.json';
import spec1992 from './1992/spec.json';
import spec1992wc from './1992WC/spec.json';
import spec1995 from './1995/spec.json';
import spec1996 from './1996/spec.json';
import spec2009 from './2009/spec.json';
import spec2024 from './2024/spec.json';
import specB07 from './B07/spec.json';
import specB23 from './B23/spec.json';
import specB92 from './B92/spec.json';
import specCR4000 from './CR4000/spec.json';
import specVario from './VARIO/spec.json';
import specS7 from './S7/spec.json';

// London's trains that aren't on the National Rail network: the Tube, the
// DLR and the trams. Each is built from its measured spec
// (classes/<code>/spec.json, every number's source in its `trace`).
//
// A spec's face is in metres: m across from the centre line, positive to
// the right as seen head-on (the near side, the one the hero view sees),
// and y up from the rail.

/** A stretch of a shape's `poly`, [side, from, to]: along one side (1 or -1) of the face's `edge` curve, between two heights, `inset` inside it. */
type Run = { edge: number[]; inset: number };
/** A shape on a face: a polygon (a third element of 1 is a sharp corner), a rounded rectangle, a circle or two circles joined; on both sides with `mirror`. */
type Shape = {
  poly?: (number[] | Run)[];
  /** [m0, lo, m1, hi, radius] or one radius a corner: bottom-left, top-left, top-right, bottom-right. */
  box?: [number, number, number, number, (number | number[])?];
  /** A box's corners as true arcs. */
  round?: boolean;
  circle?: [number, number, number];
  /** Two circles joined, [m, y, r] each, pinched in between them by `waist`. */
  joined?: { a: [number, number, number]; b: [number, number, number]; waist: number };
  mirror?: boolean;
  /** How wide the panel gap round it is, as a groove or an exposed pane, where that isn't the face's `gap`. */
  gap?: number;
};
type Painted = Shape & { color: string; radius?: number; wraps?: boolean };
/** An exposed pane: its edge, and how wide the black inside it is along each side; `inner`, towards the centre line, is `outer` unless given. */
type Pane = Shape & { black: { top: number; bottom: number; outer: number; inner?: number } };
type Lamp = { kind: 'head' | 'tail' | 'marker'; m: number; y: number; r: number; lit?: boolean; /** A small lamp in a reflector box: how far from it the box's straight edge is, towards the cluster's middle. */ dish?: number; square?: boolean; color?: string; /** How far behind the front it stands. */ deep?: number };

type FaceSpec = {
  /** Black and dark parts: windscreen surrounds, bezels, the destination display. */
  dark?: Shape[];
  screens: Shape[];
  screenPanes?: Pane[];
  /** How wide the face's panel gaps are, grooves and exposed panes alike, where they aren't the usual 12 mm. */
  gap?: number;
  /** Where its black ends and the body's paint starts: half the width, [height, metres], that a shape's runs follow. */
  edge?: [number, number][];
  /** A colour the panel gaps are all through, unlit, where they aren't rubber. */
  gapColor?: string;
  shapes?: Painted[];
  panels?: Shape[];
  lamps: { housing: Shape; units: Lamp[]; mirror?: boolean }[];
  grooves?: Shape[];
  hairlines?: Shape[];
  lines?: number[][][];
  bands?: { line: number[][]; width: number; proud: number }[];
  lenses?: { at: number[]; r: number; deep: number; plate?: number; dim?: boolean; leds: [number, number, number][]; mirror?: boolean }[];
  grilles?: Shape[];
  pockets?: (Shape & { depth: number; color?: string })[];
  blocks?: (Shape & { depth: number; ribs?: number })[];
  lips?: (Shape & { width: number; rise: number; color: string })[];
  raised?: (Shape & { depth: number; color?: string; lift?: number })[];
  screws?: { at: number[]; r?: number; color?: string; flat?: boolean }[];
  pillar?: { outline: Shape; front: [number, number][] };
  swell?: Face['swell'];
  recess?: Face['recess'];
  valance?: Face['valance'];
  wipers?: { pivot: number[]; tip: number[]; blade?: number[][]; linkage?: Linkage<number[]>; mirror?: boolean }[];
  number?: { text: string; m: number; y: number; height: number; color?: string; weight?: 'regular' | 'light' | 'bold' };
  lampStyle?: Face['lampStyle'];
  lampRim?: Face['lampRim'];
  lampRake?: Face['lampRake'];
  lampLip?: Face['lampLip'];
  lampBack?: string;
  cabLining?: Face['cabLining'];
  screenMirror?: Face['screenMirror'];
  screenThrough?: Face['screenThrough'];
  lampMargin?: number;
  lampLipWidth?: number;
  lampBand?: Face['lampBand'];
  lampGlow?: number;
  headLens?: Face['headLens'];
  screenDepth?: number;
  grooveSize?: readonly [number, number];
  glassDirt?: number;
  panelGaps?: boolean;
  cabin?: Face['cabin'];
  tailLens?: Face['tailLens'];
  tailLit?: boolean;
  glazedTail?: Face['glazedTail'];
  headlamps?: Face['headlamps'];
};

type CarSpec = Pick<Car, 'gap' | 'cabAt' | 'cutaways' | 'slots' | 'hoppers' | 'pockets' | 'cabWindows' | 'fittings' | 'buttons' | 'handrails' | 'blisters' | 'bare' | 'open' | 'hung' | 'wells' | 'crown' | 'crownFrom' | 'corners' | 'crownJoint' | 'crisp' | 'folds' | 'components'> & {
  length: number;
  doors: (Omit<Door, 'x'> & { x: number })[];
  /** Window glass, [from, to] along the car, or with heights of its own. */
  windows: number[][];
  bogies: number[];
  shoegear?: boolean;
  roof?: RoofItem[];
  under?: number[][];
  parts?: Part[];
  /** The cab's own side windows, in metres. */
  glazing?: number[][][];
};

export type TubeSpec = {
  heights: { bottom: number; cantrail: number; roof: number; window: number[] };
  wheel: number;
  wheelbase: number;
  windowRadius?: number;
  endRadius?: number;
  gap: number;
  heroReach?: number;
  between: ClassArt['between'];
  blackParts?: ClassArt['blackParts'];
  roadSpecks?: ClassArt['roadSpecks'];
  /** Its two halves share a bogie at the joint. */
  articulated?: boolean;
  /** Only its leading car is drawn, its rear end like its front. */
  single?: boolean;
  floor?: number;
  flutes?: ClassArt['flutes'];
  joints?: number[];
  closure?: ClassArt['closure'];
  ends?: ClassArt['ends'];
  gear?: ClassArt['gear'];
  cab: CarSpec;
  next: CarSpec;
  more?: CarSpec[];
  nose: { profile: Pt[]; coupler?: { x: number; y: number }; /** The cab's side windows lie on the nose, which draws in as far back as they reach. */ glazingOnNose?: true };
  form: Form;
  face: FaceSpec;
};

const toPt = (p: number[]): Pt => (p[2] === 1 ? [p[0], p[1], 1] : [p[0], p[1]]);

/** A face's shapes with each run along its `edge` written out as points, its two ends corners. */
function alongEdge(f: FaceSpec): FaceSpec {
  const at = f.edge && smoothTable(f.edge);
  const point = (p: number[] | Run): number[][] => {
    if (Array.isArray(p)) return [p];
    const [side, from, to] = p.edge;
    const n = Math.ceil(Math.abs(to - from) / 0.1);
    return Array.from({ length: n + 1 }, (_, i) => {
      const y = from + ((to - from) * i) / n;
      return [side * (at!(y) - p.inset), y, ...(i === 0 || i === n ? [1] : [])];
    });
  };
  const shape = <T extends Shape>(s: T): T => (s.poly ? { ...s, poly: s.poly.flatMap(point) } : s);
  return { ...f, ...(f.dark ? { dark: f.dark.map(shape) } : {}), ...(f.screenPanes ? { screenPanes: f.screenPanes.map(shape) } : {}), ...(f.grooves ? { grooves: f.grooves.map(shape) } : {}), ...(f.pockets ? { pockets: f.pockets.map(shape) } : {}) };
}

/** A face shape as outlines in metres, one a side it's on. */
function outlines(s: Shape): Pt[][] {
  const one = (): Pt[] => {
    if (s.poly) return (s.poly as number[][]).map(toPt);
    if (s.box) {
      const [m0, lo, m1, hi, r = 0] = s.box;
      const [bl, tl, tr, br] = Array.isArray(r) ? r : [r, r, r, r];
      if (!s.round) return rrect(m0, lo, m1, hi, [bl, tl, tr, br]);
      // Every point a corner, so an even radius isn't read as a chamfer.
      const arc = (cm: number, cy: number, r: number, from: number): Pt[] => Array.from({ length: 10 }, (_, k): Pt => [cm + r * Math.cos(from + (k / 18) * Math.PI), cy + r * Math.sin(from + (k / 18) * Math.PI), 1]);
      return [...arc(m0 + bl, lo + bl, bl, Math.PI), ...arc(m1 - br, lo + br, br, 1.5 * Math.PI), ...arc(m1 - tr, hi - tr, tr, 0), ...arc(m0 + tl, hi - tl, tl, 0.5 * Math.PI)];
    }
    if (s.circle) {
      const [m, y, r] = s.circle;
      return Array.from({ length: 40 }, (_, k): Pt => [m + r * Math.cos((k / 40) * 2 * Math.PI), y + r * Math.sin((k / 40) * 2 * Math.PI)]);
    }
    if (s.joined) return peanut(s.joined.a, s.joined.b, s.joined.waist, 16);
    throw new Error('a face shape needs a poly, box, circle or two joined circles');
  };
  const pts = one();
  return s.mirror ? [pts, mirror(pts)] : [pts];
}

/** What's clear through a pane: each edge of the pane moved in by the black's width on that side. */
function clearOf(edge: Pt[], black: Pane['black']): Pt[] {
  const middle = [0, 1].map((k) => (Math.min(...edge.map((p) => p[k] as number)) + Math.max(...edge.map((p) => p[k] as number))) / 2);
  const turn = Math.sign(edge.reduce((area, [x, y], i) => area + x * edge[(i + 1) % edge.length][1] - edge[(i + 1) % edge.length][0] * y, 0));
  const sides = edge.map(([x, y], i) => {
    const [x1, y1] = edge[(i + 1) % edge.length];
    const [dx, dy] = [x1 - x, y1 - y];
    const width = Math.abs(dx) > Math.abs(dy) ? ((y + y1) / 2 > middle[1] ? black.top : black.bottom) : Math.abs(x + x1) / 2 > Math.abs(middle[0]) ? black.outer : black.inner ?? black.outer;
    const long = Math.hypot(dx, dy);
    const [nx, ny] = [(-dy / long) * turn, (dx / long) * turn];
    return { x: x + nx * width, y: y + ny * width, dx, dy, nx, ny, width };
  });
  return edge.map((p, i): Pt => {
    const a = sides[(i + sides.length - 1) % sides.length];
    const b = sides[i];
    const cross = a.dx * b.dy - a.dy * b.dx;
    const k = ((b.x - a.x) * b.dy - (b.y - a.y) * b.dx) / cross;
    // Two pieces of one straight side have no crossing to take.
    const [x, y] = Math.abs(cross) < 1e-6 ? [p[0] + b.nx * b.width, p[1] + b.ny * b.width] : [a.x + k * a.dx, a.y + k * a.dy];
    return p.length === 3 ? [x, y, 1] : [x, y];
  });
}

/** How finely a face's outlines are cut, in metres. */
const FINE = 0.02;

/** An outline as straight pieces no longer than FINE: its curves are drawn in metres, not in u. */
const cutFine = (pts: Pt[], closed: boolean): Pt[] => densify(closed ? curvePolyline(pts, 16, 'chordal') : sample(pts, 16), FINE, closed).map(([x, y]): Pt => [x, y, 1]);

/**
 * Metres across a face as u across it: u is taken over the body's width at
 * each height, held at the cantrail above it, as the pipeline places it, so
 * a point measured m metres from the centre line lands m metres out. The
 * width changes between the points an outline is given by, so it is cut
 * fine first.
 */
function acrossFace(art: ClassArt, form: Form): { point: (p: readonly number[]) => Pt; outline: (pts: Pt[]) => Pt[]; line: (pts: Pt[]) => Pt[] } {
  const hw = noseHalfWidth(art, form);
  const point = (p: readonly number[]): Pt => {
    const u = Math.min(1, Math.max(0, 0.5 - p[0] / (2 * hw(Math.min(p[1], art.heights.cantrail)))));
    return p.length === 3 ? [u, p[1], 1] : [u, p[1]];
  };
  return { point, outline: (pts) => cutFine(pts, true).map(point), line: (pts) => cutFine(pts, false).map(point) };
}

/** A wiper's linkage with its places put through `f`. */
const linkageOn = <Q>({ bends, hose, ...rest }: Linkage<number[]>, f: (p: number[]) => Q): Linkage<Q> => ({ ...rest, bends: bends.map(f), ...(hose ? { hose: [f(hose[0]), f(hose[1]), f(hose[2])] as const } : {}) });

function faceOf(f: FaceSpec, across: ReturnType<typeof acrossFace>): Face {
  const u = across.outline;
  const all = (shapes: Shape[] | undefined) => (shapes ?? []).flatMap(outlines).map(u);
  const at = (p: number[]) => {
    const q = across.point([p[0], p[1]]);
    return [q[0], q[1]] as const;
  };
  const sides = <T>(mirrored: boolean | undefined, make: (s: 1 | -1) => T): T[] => (mirrored ? [make(1), make(-1)] : [make(1)]);
  const lights: Pt[][] = [];
  const lampUnits: LampSpot[][] = [];
  for (const l of f.lamps) {
    for (const s of sides(l.mirror, (side) => side)) {
      const [housing] = outlines({ ...l.housing, mirror: false });
      lights.push(u(s > 0 ? housing : mirror(housing)));
      lampUnits.push(l.units.map((x) => ({ kind: x.kind, at: at([s * x.m, x.y]), r: x.r, ...(x.lit ? { lit: true } : {}), ...(x.dish ? { dish: x.dish } : {}), ...(x.deep ? { deep: x.deep } : {}), ...(x.square ? { square: true, color: x.color } : {}) })));
    }
  }
  const gaps = (shapes: Shape[] | undefined) => (shapes ?? []).flatMap((s) => outlines(s).map(() => s.gap ?? f.gap!));
  const panes = (f.screenPanes ?? []).flatMap((pane) => {
    const [edge] = outlines({ ...pane, mirror: false });
    const clear = clearOf(edge, pane.black);
    return sides(pane.mirror, (s) => ({ edge: u(s > 0 ? edge : mirror(edge)), clear: u(s > 0 ? clear : mirror(clear)) }));
  });
  // Dropped as on main, where nothing reads them: passing them on would change the VARIO's build.
  void [f.screenDepth, f.grooveSize];
  return {
    depth: 1.5,
    bottom: 0.4,
    panels: all(f.panels),
    dark: all(f.dark),
    screens: [...all(f.screens), ...panes.map((p) => p.clear)],
    ...(panes.length ? { screenPanes: panes.map((p) => p.edge) } : {}),
    ...(f.gapColor ? { gapColor: f.gapColor } : {}),
    ...(f.gap ? { grooveWidths: gaps(f.grooves), ...(panes.length ? { paneGaps: gaps(f.screenPanes) } : {}) } : {}),
    lights,
    lampUnits,
    shapes: (f.shapes ?? []).flatMap((s) => outlines(s).map((pts) => ({ pts: u(pts), color: s.color, ...(s.radius !== undefined ? { radius: s.radius } : {}), ...(s.wraps ? { wraps: true } : {}) }))),
    grooves: all(f.grooves),
    ...(f.hairlines ? { hairlines: all(f.hairlines) } : {}),
    grilles: all(f.grilles),
    lines: (f.lines ?? []).map((l) => across.line(l.map(toPt))),
    ...(f.lenses ? { lenses: f.lenses.flatMap((l) => sides(l.mirror, (s) => ({ at: at([s * l.at[0], l.at[1]]), r: l.r, deep: l.deep, ...(l.plate ? { plate: l.plate } : {}), ...(l.dim ? { dim: true } : {}), leds: l.leds.map(([m, y, r]): [number, number, number] => [s * m, y, r]) }))) } : {}),
    ...(f.bands ? { bands: f.bands.map((b) => ({ line: across.line(b.line.map(toPt)), width: b.width, proud: b.proud })) } : {}),
    pockets: (f.pockets ?? []).flatMap((k) => outlines(k).map((pts) => ({ outline: u(pts), depth: k.depth, ...(k.color ? { color: k.color } : {}) }))),
    raised: (f.raised ?? []).flatMap((k) => outlines(k).map((pts) => ({ outline: u(pts), depth: k.depth, ...(k.color ? { color: k.color } : {}), ...(k.lift ? { lift: k.lift } : {}) }))),
    screws: (f.screws ?? []).map((s) => ({ at: at(s.at), ...(s.r !== undefined ? { r: s.r } : {}), ...(s.color ? { color: s.color } : {}), ...(s.flat ? { flat: true } : {}) })),
    lips: (f.lips ?? []).flatMap((l) => outlines(l).map((pts) => ({ outline: u(pts), width: l.width, rise: l.rise, color: l.color }))),
    blocks: (f.blocks ?? []).flatMap((b) => outlines(b).map((pts) => ({ outline: u(pts), depth: b.depth, ...(b.ribs ? { ribs: b.ribs } : {}) }))),
    ...(f.pillar ? { pillar: { outline: u(outlines(f.pillar.outline)[0]), front: f.pillar.front } } : {}),
    ...(f.valance ? { valance: f.valance } : {}),
    ...(f.swell ? { swell: f.swell } : {}),
    ...(f.recess ? { recess: f.recess } : {}),
    wipers: (f.wipers ?? []).flatMap((w) =>
      sides(w.mirror, (s) => {
        const over = (p: number[]) => at([s * p[0], p[1]]);
        return { pivot: over(w.pivot), tip: over(w.tip), ...(w.blade ? { blade: [over(w.blade[0]), over(w.blade[1])] as const } : {}), ...(w.linkage ? { linkage: linkageOn(w.linkage, over) } : {}) };
      }),
    ),
    ...(f.number ? { number: { text: f.number.text, at: at([f.number.m, f.number.y]), height: f.number.height, ...(f.number.color ? { color: f.number.color } : {}), ...(f.number.weight ? { weight: f.number.weight } : {}) } } : {}),
    ...(f.cabLining ? { cabLining: f.cabLining } : {}),
    ...(f.screenMirror !== undefined ? { screenMirror: f.screenMirror } : {}),
    ...(f.screenThrough !== undefined ? { screenThrough: f.screenThrough } : {}),
    ...(f.lampStyle ? { lampStyle: f.lampStyle } : {}),
    ...(f.lampRim ? { lampRim: f.lampRim } : {}),
    ...(f.lampRake ? { lampRake: true } : {}),
    ...(f.lampLip !== undefined ? { lampLip: f.lampLip } : {}),
    ...(f.lampBack ? { lampBack: f.lampBack } : {}),
    ...(f.headLens ? { headLens: f.headLens } : {}),
    ...(f.lampMargin !== undefined ? { lampMargin: f.lampMargin } : {}),
    ...(f.lampLipWidth ? { lampLipWidth: f.lampLipWidth } : {}),
    ...(f.lampBand ? { lampBand: f.lampBand } : {}),
    ...(f.lampGlow !== undefined ? { lampGlow: f.lampGlow } : {}),
    ...(f.glassDirt !== undefined ? { glassDirt: f.glassDirt } : {}),
    ...(f.cabin ? { cabin: f.cabin } : {}),
    ...(f.panelGaps ? { panelGaps: f.panelGaps } : {}),
    ...(f.tailLens ? { tailLens: f.tailLens } : {}),
    ...(f.tailLit ? { tailLit: true } : {}),
    ...(f.glazedTail ? { glazedTail: f.glazedTail } : {}),
    ...(f.headlamps ? { headlamps: f.headlamps } : {}),
  };
}

const carOf = ({ windows, under, glazing: _glazing, ...car }: CarSpec): Car => ({
  ...car,
  windows: windows.map(([a, b, lo, hi]): Windows => (lo === undefined ? [a, b, 1] : [a, b, 1, [lo, hi]])),
  ...(under ? { under: under.map(([a, b]) => [a, b] as const) } : {}),
});

/** `spec` as given to `build`, which is an error if there's anything in it that's never read: a setting it doesn't know is otherwise dropped without a word. */
function allRead<R>(spec: TubeSpec, build: (spec: TubeSpec) => R): R {
  const reads: { where: string; of: object; got: Set<string | symbol> }[] = [];
  const noting = <T extends object>(of: T, where: string): T => {
    const got = new Set<string | symbol>();
    reads.push({ where, of, got });
    return new Proxy(of, { get: (t, k) => (got.add(k), Reflect.get(t, k)) });
  };
  const { face } = spec;
  const lamps = face.lamps.map((l) => noting({ ...l, units: l.units.map((u) => noting(u, 'face.lamps.units.')) }, 'face.lamps.'));
  const wipers = face.wipers?.map((w) => noting(w, 'face.wipers.'));
  const built = build(noting({ ...spec, face: noting({ ...face, lamps, ...(wipers ? { wipers } : {}) }, 'face.') }, ''));
  const unread = reads.flatMap(({ where, of, got }) => Object.keys(of).filter((k) => !got.has(k)).map((k) => where + k));
  if (unread.length) throw new Error(`class spec settings that nothing reads: ${[...new Set(unread)].join(', ')}`);
  return built;
}

/** A class's spec, with the components it keeps in a file of its own beside it, where it has one. */
function kept(name: string, model: unknown): TubeSpec {
  const spec = model as TubeSpec;
  const file = `${import.meta.dir}/${name}/components.json`;
  return existsSync(file) ? { ...spec, cab: { ...spec.cab, components: JSON.parse(readFileSync(file, 'utf8')) } } : spec;
}

/** A train built from its measured spec. */
export function tube(spec: TubeSpec, family: ClassArt['family']): ClassArt {
  return allRead(spec, (m) => assembled(m, family));
}

function assembled(m: TubeSpec, family: ClassArt['family']): ClassArt {
  const body: ClassArt = {
    family,
    nose: {
      profile: m.nose.profile,
      ...(m.nose.coupler ? { coupler: m.nose.coupler } : {}),
      ...(m.cab.glazing ? { glazing: m.cab.glazing.map((g) => g.map(toPt)) } : {}),
      ...(m.nose.glazingOnNose ? { glazingOnNose: true } : {}),
    },
    heights: { ...m.heights, window: [m.heights.window[0], m.heights.window[1]] },
    ...(m.windowRadius !== undefined ? { windowRadius: m.windowRadius } : {}),
    ...(m.endRadius !== undefined ? { endRadius: m.endRadius } : {}),
    wheel: m.wheel,
    wheelbase: m.wheelbase,
    gap: m.gap,
    between: m.between,
    ...(m.blackParts ? { blackParts: m.blackParts } : {}),
    ...(m.roadSpecks !== undefined ? { roadSpecks: m.roadSpecks } : {}),
    ...(m.articulated ? { articulated: true } : {}),
    ...(m.single ? { single: true } : {}),
    ...(m.floor !== undefined ? { floor: m.floor } : {}),
    ...(m.flutes ? { flutes: m.flutes } : {}),
    ...besides(m),
    ...(m.heroReach ? { heroReach: m.heroReach } : {}),
    ...(m.gear ? { gear: m.gear } : {}),
    cab: carOf(m.cab),
    next: carOf(m.next),
    ...(m.more ? { more: m.more.map(carOf) } : {}),
    form: m.form,
  };
  return { ...body, nose: { ...body.nose, face: faceOf(alongEdge(m.face), acrossFace(body, m.form)) } };
}

/** The Bakerloo line's 1972 Stock (classes/1972/spec.json). */
export const class1972: ClassArt = tube(kept('1972', spec1972.model), 'tube');

/** The Piccadilly line's 1973 Stock (classes/1973/spec.json). */
export const class1973: ClassArt = tube(kept('1973', spec1973.model), 'tube');

/** The Central line's 1992 Stock (classes/1992/spec.json). */
export const class1992: ClassArt = tube(kept('1992', spec1992.model), 'tube');

/** The Waterloo & City line's 1992 Stock: the same cars, refurbished and painted apart (classes/1992WC/spec.json). */
export const class1992WC: ClassArt = tube(kept('1992WC', spec1992wc.model), 'tube');

/** The Northern line's 1995 Stock (classes/1995/spec.json) and the Jubilee's 1996 (classes/1996/spec.json): one shape. */
export const class1995: ClassArt = tube(kept('1995', spec1995.model), 'tube');
export const class1996: ClassArt = tube(kept('1996', spec1996.model), 'tube');

/** The Victoria line's 2009 Stock as measured (classes/2009/spec.json). */
export const class2009: ClassArt = tube(kept('2009', spec2009.model), 'tube');

/** The Piccadilly line's 2024 Stock (classes/2024/spec.json), not yet in passenger service. */
export const class2024: ClassArt = tube(kept('2024', spec2024.model), 'tube');

/** London Trams' CR4000 (classes/CR4000/spec.json). */
export const classCR4000: ClassArt = tube(kept('CR4000', specCR4000.model), 'other');

/** London Trams' Variobahn (classes/VARIO/spec.json). */
export const classVario: ClassArt = tube(kept('VARIO', specVario.model), 'other');

/** The Docklands Light Railway's B23 (classes/B23/spec.json). */
export const classB23: ClassArt = tube(kept('B23', specB23.model), 'other');

/** The Docklands Light Railway's B92, and the B90 and B2K (classes/B92/spec.json). */
export const classB92: ClassArt = tube(kept('B92', specB92.model), 'other');

/** The Docklands Light Railway's B07 (classes/B07/spec.json). */
export const classB07: ClassArt = tube(kept('B07', specB07.model), 'other');

/** The Circle, District and Hammersmith & City lines' S7 as measured (classes/S7/spec.json). */
export const classS7: ClassArt = tube(kept('S7', specS7.model), 'tube');

/** The Metropolitan line's S8 is the S7 outside, so it's built from the S7's model. */
export const classS8: ClassArt = tube(kept('S7', specS7.model), 'tube');
