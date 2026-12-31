import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

import { sample } from '../model/curve';
import type { Car, ClassArt, Face, Form, Hung, LampSpot, Linkage, Livery, Part, Pt, Plough, RoofItem } from '../model/types';
import { bodyside, curvePolyline, type DoorPlace } from './layout';
import { check, checked, contain, densify, fillet, findings, fitLamps, frontShape, inside, type LampUnit, MAX_TURN, paintEdges, type Poly, RADIUS, roundRect, shape, WOBBLE } from './outline';
import { atlas, decals, type Decals } from './decals';
import { type BrandingPlace, placeBranding } from './branding';
import type { BogieShape } from '../model/bogies';
import { BOGIES, COUPLERS, type BogieType, type CouplerType, type UnderType } from '../model/gear';
import { headOf, type CouplerHead } from '../model/couplers';
import { checkBodyside } from './bodyside';
import { checkFrontFeatures, checkFrontLines, checkSeams } from './frontface';
import { carsOf, nextStartOf, otherCabs } from './layout';
import { colourOf } from './colour';
import { type Fitting, fittings } from './fittings';
import { type Domain, paint } from './paint';
import { creasesOf, defaultForm, hollowRows, noseField, noseHalfWidth, noseOf, roofAt, section, shell, thinnestFace, type Mesh } from './shell';

// Everything Blender needs to render one train, written to a directory:
// the shells as raw meshes, the textures, and scene.json describing the
// rest (running gear, roof equipment, colours) for train.py to build.

export type SceneFile = {
  heights: ClassArt['heights'];
  width: number;
  wheel: number;
  wheelbase: number;
  /** The bogies, those of one kind together: a locomotive's coach has its own. */
  bogieSets: { centres: number[]; wheel: number; wheelbase: number; bogie: BogieType; shape: BogieShape | null }[];
  cars: { x0: number; length: number; nose: boolean; tail: boolean; /** Its front has facets (Form.facets), shaded crisply. */ crisp?: boolean; /** Car.folds. */ folds?: Car['folds']; /** Car.cuts. */ cuts?: Car['cuts']; /** Car.pockets. */ pockets?: Car['pockets']; /** Car.corners. */ corners?: Car['corners']; /** Car.crownJoint. */ crownJoint?: Car['crownJoint']; /** Nothing is seen below its sides. */ bare: boolean; /** One sees through beside what hangs there. */ open: boolean; /** How much it's drawn in across once built (Car.width); 1 as a rule. */ squeeze: number; mesh: string; vertices: number; quads: number; tris: number }[];
  bogies: number[];
  /** How high the floor over the bogies is. */
  floor: number;
  /** The cabs behind the leading one whose fronts face the way it does: which car's each is, and where its tip is. */
  cabs: { car: number; x: number }[];
  /** The poles down its middle, where its seats stand along its sides. */
  along: 'yellow' | 'steel' | null;
  /** A car's second bogie is its first turned round: those that are. */
  turned: number[];
  /** Which of them carry collector shoes. */
  shoegear: boolean[];
  under: [number, number][];
  /** The skirts between the bogies where they're measured (Car.skirt), along the train: [x0, x1] is the car. */
  skirts: { x0: number; x1: number; joints: number[]; vents: [number, number, number, number][]; foot: number | null; notches: { at: number[]; w: number; h: number; color: string } | null }[];
  /** Cases under the floor (Car.cases), along the train. */
  cases: { x: number; w: number; h: number; color: string }[];
  /** What hangs under the floor where it's measured (Car.hung), along the train; a colour of its own, or null for the underframe's. */
  hung: (Omit<Hung, 'color' | 'what' | 'top'> & { top: number; color: string | null })[];
  /** Roof equipment, each with `top`, the roof's height beneath it. */
  roof: (RoofItem & { top: number })[];
  /** What closes the gaps between cars, where it isn't black bellows (ClassArt.closure). */
  closure: { kind: 'panel' | 'moulding' | 'bellows'; color: string | null; gap: number; notice: boolean; half: number; span: readonly [number, number] | null; clear: number; top: number; cables: boolean } | null;
  /** The car ends that lean in (ClassArt.ends): half the body's width, where each end is, and which way the car lies from it. */
  ends: { from: number; in: number; corner?: boolean; top?: number; half: number; at: [number, 1 | -1][] } | null;
  /** Gaps between cars, where the gangway bellows go, [from, to]. */
  gangways: [number, number][];
  /** What shows in them, where a class says (model/types.ts `between`). */
  between: NonNullable<ClassArt['between']> | null;
  roadSpecks?: number;
  /** How far back from the nose the hero view frames, where a class says. */
  heroReach: number | null;
  /** Coupler at the nose: the height of its centre, where the nose face is, and how far its shank runs behind it. */
  coupler: { y: number; x: number; back: number } | null;
  buffers: number | null;
  bufferHeads: { width: number; height: number } | null;
  /** How far forward of the nose tip the train starts, and how far back it ends. */
  extent: [number, number];
  /** Where the nose ends: behind this the front view never applies. */
  noseLength: number;
  textures: { side: Domain; sideNose: Domain; front: Domain };
  /** How light its side is, from 0 to 1. */
  lightness: number;
  /** How deep the ribs pressed into its bare steel are, where it has any. */
  steel: { ribs: number } | null;
  /** How rough its paint's clear coat is (Livery.coat), where that isn't the usual. */
  coat: number | null;
  roofMatt?: boolean;
  frameMatt?: boolean;
  blackCoat: number | null;
  /** The colour of the brake dust over its running gear (Livery.brakeDust), where it isn't the usual. */
  brakeDust: string | null;
  /** Its sides are long extrusions (Form.extruded). */
  extruded: boolean;
  /** How many pale spots dried rain has left on its nose (Livery.spots). */
  spots: number;
  colours: { face: string; panel: string; dark: string; gangway: string; under: string; roof: string; kit: string; glass: string };
  features: Features;
  /** An aerial on the nose's top, this far back from the tip. */
  antenna: { at: number; r: number; lamp: boolean } | null;
  /** A long nose's glazing, surrounds and panel, laid over its surface, which is in decals.bin. */
  decals: Omit<Decals, 'at'> | null;
  /** Logos and wordmarks, their SVGs beside scene.json (branding.ts). */
  branding: BrandingPlace[];
  /** Bogie, coupler and underframe types (model/gear.ts), how far out the bogie's axle-end covers stand, and third-rail shoes. */
  gear: { bogie: BogieType; coupler: CouplerType; axlebox: number; under: UnderType; shoes: boolean; skirts: boolean; unguarded: boolean; electrical: boolean; electricalAbove: boolean; coil: 'left' | 'right' | null; coilUpright: boolean; drawbar: boolean; caseColour: string | null; couplerColour: string | null; head: CouplerHead | null };
  /** Fittings (model/types.ts Part), x along the train. */
  parts: Part[];
  /** A snowplough (model/types.ts Plough), its x from the nose tip and colour resolved; null for none. */
  plough: (Omit<Plough, 'color'> & { x: number; color: string }) | null;
};

/**
 * What the renderer models rather than paints: the glazing, door edges and
 * lamps, as closed polylines in metres, plus the surfaces to set them on.
 * Bodyside shapes are [x, y]; front shapes are [z, y], z across from the
 * centre line.
 */
export type Features = {
  /** How far back the rubber moulding of the cab end runs (Form.moulding). */
  moulding?: number;
  /** How brightly the saloon's glass shows what's behind it and in it (Livery.saloon). */
  saloon?: number;
  /** How strongly the saloon's glass mirrors the day (Livery.mirror). */
  mirror?: number;
  glazing: 'gasket' | 'bonded';
  paneDepth?: number;
  /** Form.clearSaloon. */
  clearSaloon?: boolean;
  panes: [number, number][][];
  /** Bars across opening windows ([x0, x1, y0, y1]), and the windows' metal frames, if they have them. */
  bars: [number, number, number, number][];
  frame: { color: string; width: number } | null;
  /** The sides each pane is cut into, where any of them is on one only. */
  paneSides?: ('both' | 'near' | 'far')[];
  /** Each pane's black border, 0 for none, where any has one. */
  paneBorders?: number[];
  /** Which panes the frames go round. */
  framed: boolean[];
  /** Housings standing out of the sides (Car.blisters), along the train. */
  blisters: { x: number; y: number; w: number; h: number; out: number; color: string }[];
  /** Hand rails standing off the sides (Car.handrails), along the train. */
  handrails: { x: number; span: readonly [number, number]; w: number; out: number; color: string; slot?: number }[];
  /** Sides carried lower between the bogies (Car.sills), along the train. */
  sills: { x0: number; x1: number; foot: number; color: string }[];
  /** Gaps between the sides' panels (Car.slots), along the train. */
  slots?: { car: number; x: number; y0: number; y1: number }[];
  /** What's cut away of the cars (Car.cutaways), along the train. */
  cutaways: { car: number; outline: [number, number][]; radius: number; within: number | null; along: [number, number] | null; color: string }[];
  doors: DoorPlace[];
  /** Lamps and buttons on the sides (pipeline/fittings.ts). */
  fittings: Fitting[];
  face: {
    screens: [number, number][][];
    screenPanes?: [number, number][][];
    paneGaps?: number[];
    grooveWidths?: number[];
    gapColor?: string;
    lamps: [number, number][][];
    gangway: [number, number][] | null;
    /** Openings sunk into the face: each one's outline ([z, y]) and how deep it goes. */
    recesses: { outline: [number, number][]; depth: number }[];
    grilles: [number, number][][];
    grilleBoss: number;
    gangwayFrame: { outline: [number, number][]; depth: number; seams: number[]; color: string | null; lower?: { to: number; color: string }; bellows?: string; rake?: number; door?: number } | null;
    /** A unit number on the front: its text, where its middle is ([z, y]), its height. */
    number: { text: string; at: [number, number]; height: number; color?: string; both?: boolean; weight?: 'regular' | 'light' | 'bold' } | null;
    /** The lamps in each housing, fitted inside it. */
    lampUnits: LampUnit[][];
    /** Wipers as parked, pivot to tip, [z, y]. */
    wipers: { pivot: [number, number]; tip: [number, number]; blade?: [[number, number], [number, number]]; elbow?: [number, number]; pantograph?: boolean; heavy?: number; washer?: number; hose?: [number, number][]; linkage?: Linkage<readonly [number, number]> }[];
    handles: { from: [number, number]; to: [number, number]; out: number }[];
    screws: { at: [number, number]; r: number; color?: string; flat?: boolean; socket?: boolean }[];
    raised: { outline: [number, number][]; depth: number; color?: string; lift?: number }[];
    hairlines: [number, number][][];
    trims: { outline: [number, number][]; proud: number }[];
    bands?: { line: [number, number][]; width: number; proud: number }[];
    lenses?: { at: [number, number]; r: number; deep: number; plate?: number; dim?: boolean; leds: [number, number, number][] }[];
    lips: { outline: [number, number][]; width: number; rise: number; color: string }[];
    roofLamps: { at: [number, number]; r: number; lens?: readonly [number, number]; rim: number; housing?: readonly [number, number]; out: number; color?: string; square?: boolean }[];
    /** Whether the glass is laid on the nose (a long nose) rather than set into it. */
    laidOn: boolean;
    /** Whether the front is bowed more at some heights than at others (Form.plans), and its glass with it. */
    bowed: boolean;
    lampRim: 'chrome' | 'black';
    lampRake?: boolean;
    tailLens: 'red' | 'clear' | 'led';
    lampStyle: 'recessed' | 'flush' | 'glazed';
    lampBack: string | null;
    lampGlow: number;
    lampColour?: string;
    screenColour?: string;
    lampDim: boolean;
    tailLit: boolean;
    screenRoughness: number | null;
    screenMirror?: number;
    screenThrough?: number;
    glazedTail?: 'red';
    glazedLens?: 'frosted';
    ledPattern?: 'rings' | 'fine';
    headLens?: 'frosted' | 'clear' | 'domed' | 'ringed' | 'silver' | 'barred' | 'bowl';
    lampMargin?: number;
    lampBand?: { width: number; proud: number };
    lampLip?: boolean | string;
    cabLining: string;
    gangwayMount: 'surround' | 'flush';
    /** The front's middle set back between its sides, where that's cut (Form.hollow): half its width and its depth, row by row from its foot. */
    hollow: { rows: { y: number; half: number; depth: number }[]; ease: number } | null;
    /** Openings cut back into the face ([z, y] outlines), their depth and what colour they are inside. */
    pockets: { outline: [number, number][]; depth: number; color?: string }[];
    /** Blocks standing out ahead of the face ([z, y] outlines), how far, and their ribs. */
    blocks: { outline: [number, number][]; depth: number; ribs: number; follow: boolean; color: string | null }[];
    /** Fine grooves in the face ([z, y] outlines). */
    grooves: [number, number][][];
    /** A part of the face standing ahead of it: its outline ([z, y]) and its front, [y, x]. */
    pillar: { outline: [number, number][]; front: [number, number][] } | null;
    swell?: Face['swell'];
    valance: NonNullable<Face['valance']> | null;
  };
  /** The nose surface: x at (y, z) on a grid, null outside the body. */
  nose: { y0: number; z0: number; step: number; ny: number; nz: number; x: (number | null)[] };
  /** Half the body's width by height, from y0 in steps. */
  halfWidth: { y0: number; step: number; w: number[] };
  /** How far out the hung doors' outer faces are by height, where they've a section of their own; and whether the body's is drawn. */
  leaf: { y0: number; step: number; w: number[] } | null;
  drawn: boolean;
};

const FIELD_STEP = 0.02;

const area = (pts: Poly) => Math.abs(pts.reduce((t, p, i) => t + p[0] * pts[(i + 1) % pts.length][1] - pts[(i + 1) % pts.length][0] * p[1], 0) / 2);

/** The curve the floor of the face's recess (Face.recess) follows: the pane's own sweep (Form.sweep.glass), tabled by height for Blender. */
function recessFloor(art: ClassArt, form: Form) {
  const { from, foot, top, bend, power } = form.sweep!.glass;
  const { lowest } = noseOf(art, form);
  const [wide, deep] = foot.outer;
  const out = (deep - foot.door) / (wide - from) ** power;
  const rows = Array.from({ length: Math.round((art.heights.roof - lowest) / 0.02) + 1 }, (_, i) => {
    const y = lowest + i * 0.02;
    return [y, foot.door + (top.door - foot.door) * Math.max(0, (y - foot.y) / (top.y - foot.y)) ** bend, out];
  });
  return { rows, from, by: 1, power };
}

/**
 * Where the wipers park: as the class says, or one up the outer edge of
 * each screen big enough for one, or a single one leaning across a wide
 * single screen.
 */
function wipers(view: Face | undefined, halfWidth: (y: number) => number): Features['face']['wipers'] {
  if (!view) return [];
  const at = ([u, y]: readonly [number, number]): [number, number] => [(u - 0.5) * 2 * halfWidth(y), y];
  if (view.wipers) return view.wipers.map((w) => ({ pivot: at(w.pivot), tip: at(w.tip), ...(w.blade ? { blade: [at(w.blade[0]), at(w.blade[1])] as [[number, number], [number, number]] } : {}), ...(w.elbow ? { elbow: at(w.elbow) } : {}), ...(w.pantograph ? { pantograph: true } : {}), ...(w.heavy ? { heavy: w.heavy } : {}), ...(w.washer !== undefined ? { washer: w.washer } : {}), ...(w.hose ? { hose: w.hose.map(at) } : {}), ...(w.linkage ? { linkage: { ...w.linkage, bends: w.linkage.bends.map(at), ...(w.linkage.hose ? { hose: [at(w.linkage.hose[0]), at(w.linkage.hose[1]), at(w.linkage.hose[2])] as const } : {}) } } : {}) }));
  const out: Features['face']['wipers'] = [];
  for (const screen of view.screens) {
    const us = screen.map((p) => p[0]);
    const ys = screen.map((p) => p[1]);
    const [u0, u1, y0, y1] = [Math.min(...us), Math.max(...us), Math.min(...ys), Math.max(...ys)];
    const [z0, z1] = [at([u0, y0])[0], at([u1, y0])[0]];
    if (z1 - z0 < 0.3 || y1 - y0 < 0.4) continue;
    const side = (z0 + z1) / 2 > 0 ? 1 : -1;
    let pivot: [number, number];
    let length: number;
    let angle: number;
    if (z1 - z0 > 1.2) {
      pivot = [z0 + (z1 - z0) * 0.64, y0 + 0.08];
      length = Math.min((y1 - y0) * 0.95, (z1 - z0) * 0.45);
      angle = (125 * Math.PI) / 180;
    } else {
      pivot = [side > 0 ? z1 - 0.08 : z0 + 0.08, y0 + 0.07];
      length = (y1 - y0) * 0.8;
      angle = ((side > 0 ? 96 : 84) * Math.PI) / 180;
    }
    out.push({ pivot, tip: [pivot[0] + length * Math.cos(angle), pivot[1] + length * Math.sin(angle)] });
  }
  return out;
}

export function features(art: ClassArt, form: Form, livery: Livery): Features {
  const h = art.heights;
  const sec = section(art, form);
  const layout = bodyside(art);
  const field = noseField(art, form);
  const noseWidth = noseHalfWidth(art, form);
  // Across a face, u is taken over the body as it is at that height, or at
  // the cantrail above it: the roof curves in there, and shapes running up
  // past it should keep their width rather than pinch to a point.
  const faceWidth = (y: number) => noseWidth(Math.min(y, h.cantrail));
  const lowest = Math.min(h.bottom, ...art.nose.profile.map((p) => p[1]));
  const W = form.width / 2 + 0.05;
  const ny = Math.ceil((h.roof - lowest) / FIELD_STEP) + 1;
  const nz = Math.ceil((2 * W) / FIELD_STEP) + 1;
  const x: (number | null)[] = [];
  for (let j = 0; j < ny; j++) {
    for (let i = 0; i < nz; i++) {
      const v = field(lowest + j * FIELD_STEP, -W + i * FIELD_STEP);
      x.push(v === null ? null : Math.round(v * 10000) / 10000);
    }
  }
  const widths: number[] = [];
  for (let y = lowest; y <= h.roof + 1e-6; y += 0.01) widths.push(Math.round(sec.halfWidth(Math.max(h.bottom, y)) * 10000) / 10000);
  // A point of the face, [u across, y], placed across the body at its height.
  const across = (pts: [number, number][]): [number, number][] =>
    pts.map(([u, y]) => [(u - 0.5) * 2 * noseWidth(y), y]);
  // A flat front's face is modelled; a long nose's features are decals (decals.ts).
  const face = art.nose.face;

  // Parts inside parts: each windscreen inside the black frame that holds
  // it, each window in a door inside that door.
  const darkShapes = (face?.dark ?? []).map((p) => frontShape(p, faceWidth, RADIUS.window, 'face dark', true));
  for (const screen of face?.screens ?? []) {
    const glass = frontShape(screen, faceWidth, RADIUS.window, 'windscreen');
    const middle: [number, number] = [glass.reduce((t, p) => t + p[0], 0) / glass.length, glass.reduce((t, p) => t + p[1], 0) / glass.length];
    const parent = darkShapes.filter((d) => inside(d, middle)).sort((p, q) => area(p) - area(q))[0];
    if (parent) contain(glass, parent, 0.008, 'windscreen in its frame');
  }
  for (const door of layout.doors) {
    const leaf = roundRect(door.x - door.w / 2, door.lo, door.x + door.w / 2, door.hi, RADIUS.door, 'door');
    for (const p of layout.panes) {
      if (Array.isArray(p)) continue;
      const pane = roundRect(p.x0, p.y0, p.x1, p.y1, Math.max(p.r, 0.03), 'window');
      if (inside(leaf, [(p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2])) contain(pane, leaf, 0.04, 'door window in its door');
    }
  }

  // Lamp clusters are modelled, set into the body, on every front: drawn
  // head-on on the face, or along the flank for a long nose's slanted ones.
  // The lamps are fitted inside each housing as it lies on the surface,
  // unwrapped flat in true metres, so a housing curving round a corner
  // still gets lamps of its real size; then each is placed back on the
  // face by where it sits on the surface.
  const surface = atlas(art, form);
  const cars = carsOf(art);
  const lampShapes: Poly[] = [];
  const lampUnits: LampUnit[][] = [];
  // Unwrapped first, rounded in true metres, then checked: in the face's
  // own [z, y] too, once placed back.
  const place = (drawn: Pt[], unwrap: (p: [number, number]) => [number, number], order: 'outboard' | 'inboard' | 'below', name: string, given?: readonly LampSpot[]) => {
    const flat = check(densify(fillet(curvePolyline(drawn, 16).map(unwrap), RADIUS.fitting), 0.006), name);
    const ss = flat.map((p) => p[0]);
    const ys = flat.map((p) => p[1]);
    const across = Math.max(...ss) - Math.min(...ss) >= Math.max(...ys) - Math.min(...ys);
    // Measured lamps where the class gives them, each held inside its housing.
    const units: LampUnit[] = given?.length
      ? given.map((g) => {
          const [x, y] = unwrap([g.at[0], g.at[1]]);
          for (let k = 0; k < 16; k++) {
            const a = (k / 16) * 2 * Math.PI;
            const q: [number, number] = [x + g.r * Math.cos(a), y + g.r * Math.sin(a)];
            if (!inside(flat, q)) throw new Error(`${name}: its ${g.kind} lamp runs outside the housing`);
          }
          return { kind: g.kind, x, y, r: g.r, ...((g as LampSpot).lit ? { lit: true } : {}), ...((g as LampSpot).deep ? { deep: (g as LampSpot).deep } : {}), ...((g as LampSpot).box ? { box: true } : {}), ...((g as LampSpot).dish ? { dish: (g as LampSpot).dish } : {}), ...((g as LampSpot).square ? { square: true, color: (g as LampSpot).color } : {}) };
        })
      : fitLamps(flat, across, 0.012, name, order);
    lampShapes.push(
      check(
        flat.map((p) => {
          const [, y, z] = surface.toSurface(p);
          return [z, y] as [number, number];
        }),
        `${name} on the face`,
      ),
    );
    lampUnits.push(units.map((u) => {
      const [, y, z] = surface.toSurface([u.x, u.y]);
      return { ...u, x: z, y };
    }));
  };
  const front = face ?? form.front;
  for (const [i, l] of (front?.lights ?? []).entries()) {
    // Drawn head-on: u across the face. Measured lamps: per housing, or a
    // flat list placed in the housing that holds each lamp.
    const units = front?.lampUnits;
    const drawn = curvePolyline(l, 16) as Poly;
    const given = units && units.length && Array.isArray(units[0])
      ? (units as LampSpot[][])[i]
      : (units as LampSpot[] | undefined)?.filter((g) => inside(drawn, [g.at[0], g.at[1]]));
    place(l, (p) => surface.fromFront(p), front?.headlamps ?? 'outboard', 'lamp', given);
  }
  for (const l of form.side?.lights ?? []) {
    place(l, (p) => surface.fromSide(p), 'outboard', 'flank lamp', form.side?.lampUnits);
    place(l, (p) => {
      const [s0, y] = surface.fromSide(p);
      return [-s0, y];
    }, 'outboard', 'flank lamp', form.side?.lampUnits);
  }
  // Lamps that were fitted into a housing are in the same places in the one on the other side.
  const middle = (line: Poly) => [0, 1].map((k) => line.reduce((sum, p) => sum + p[k], 0) / line.length);
  lampShapes.forEach((line, k) => {
    const [z, y] = middle(line);
    const like = lampShapes.findIndex((other) => Math.hypot(middle(other)[0] + z, middle(other)[1] - y) < 0.01);
    if (like >= 0 && like < k) lampUnits[k] = lampUnits[like].map((u) => ({ ...u, x: -u.x }));
  });
  return {
    glazing: form.glazing ?? 'bonded',
    ...(form.paneDepth !== undefined ? { paneDepth: form.paneDepth } : {}),
    clearSaloon: form.clearSaloon,
    panes: layout.panes.map((p) =>
      Array.isArray(p) ? shape(p, RADIUS.window, 'cab window') : roundRect(p.x0, p.y0, p.x1, p.y1, Math.max(p.r, 0.03), 'window'),
    ),
    ...(layout.panes.some((p) => !Array.isArray(p) && p.sides) ? { paneSides: layout.panes.map((p) => (!Array.isArray(p) && p.sides) || 'both') } : {}),
    ...(layout.panes.some((p) => !Array.isArray(p) && p.border) ? { paneBorders: layout.panes.map((p) => (!Array.isArray(p) && p.border) || 0) } : {}),
    // The saloon's windows, which a class's frames go round: not the doors' or the cab's.
    framed: layout.panes.map((p) => !Array.isArray(p) && !p.cab && !layout.doors.some((d) => Math.abs((p.x0 + p.x1) / 2 - d.x) < d.w / 2)),
    bars: layout.bars,
    frame: form.frame ?? null,
    blisters: cars.flatMap(([car, x0]) => (car.blisters ?? []).map((b) => ({ ...b, x: x0 + b.x, color: `paint:${colourOf(livery, b.color)}` }))),
    handrails: cars.flatMap(([car, x0]) => (car.handrails ?? []).map((r) => ({ ...r, x: x0 + r.x, color: `paint:${colourOf(livery, r.color)}` }))),
    sills: cars.flatMap(([car, x0]) => (car.sills ?? []).map((l) => ({ x0: x0 + l.from, x1: x0 + l.to, foot: l.foot, color: `paint:${colourOf(livery, l.color)}` }))),
    ...(cars.some(([car]) => car.slots) ? { slots: cars.flatMap(([car, x0], i) => (car.slots ?? []).map(([x, y0, y1]) => ({ car: i, x: x0 + x, y0, y1 }))) } : {}),
    cutaways: cars.flatMap(([car, x0], i) =>
      (car.cutaways ?? []).map((c) => ({
        car: i,
        outline: c.outline.map(([x, y]) => [c.along ? x : x0 + x, y] as [number, number]),
        radius: c.radius ?? 0.01,
        within: c.within ?? null,
        along: c.along ? [x0 + c.along[0], x0 + c.along[1]] as [number, number] : null,
        color: c.color === 'body' ? 'body' : `paint:${colourOf(livery, c.color ?? 'under')}`,
      })),
    ),
    doors: layout.doors,
    fittings: fittings(livery, cars, layout),
    face: {
      screens: (face?.screens ?? form.front?.screens.slice(0, form.front.clearScreens ?? 0) ?? []).map((p) => frontShape(p, faceWidth, RADIUS.window, 'windscreen')),
      ...(face?.screenPanes ? { screenPanes: face.screenPanes.map((p) => frontShape(p, faceWidth, RADIUS.fitting, 'windscreen pane')) } : {}),
      ...(face?.paneGaps ? { paneGaps: face.paneGaps } : {}),
      ...(face?.grooveWidths ? { grooveWidths: face.grooveWidths } : {}),
      ...(face?.gapColor ? { gapColor: face.gapColor } : {}),
      lamps: lampShapes,
      lampUnits,
      number: (face ?? form.front)?.number ? { ...(face ?? form.front)!.number!, ...(livery.frontNumber ? { text: livery.frontNumber } : {}), at: across([[(face ?? form.front)!.number!.at[0], (face ?? form.front)!.number!.at[1]]])[0] } : null,
      gangway: face?.gangway ? frontShape(face.gangway, faceWidth, RADIUS.door, 'gangway door') : null,
      // A flat face's grilles (a long nose lays its own as decals).
      grilles: (face?.grilles ?? []).map((g) => frontShape(g, faceWidth, RADIUS.fitting, 'face grille')),
      grilleBoss: face?.grilleBoss ?? 0,
      recesses: (face?.recesses ?? []).map((r) => ({ outline: frontShape(r.outline, faceWidth, RADIUS.door, 'front recess'), depth: r.depth })),
      gangwayFrame: face?.gangwayFrame
        ? { outline: frontShape(face.gangwayFrame.outline, faceWidth, RADIUS.door, 'gangway frame'), depth: face.gangwayFrame.depth, seams: face.gangwayFrame.seams ?? [], color: face.gangwayFrame.color ?? null, ...(face.gangwayFrame.lower ? { lower: face.gangwayFrame.lower } : {}), ...(face.gangwayFrame.bellows ? { bellows: face.gangwayFrame.bellows } : {}), ...(face.gangwayFrame.rake ? { rake: face.gangwayFrame.rake } : {}), ...(face.gangwayFrame.door ? { door: face.gangwayFrame.door } : {}) }
        : null,
      wipers: wipers(face ?? form.front, faceWidth),
      lips: (face?.lips ?? []).map((l) => ({ outline: frontShape(l.outline, faceWidth, RADIUS.fitting, 'plate edge'), width: l.width, rise: l.rise, color: l.color })),
      trims: (face?.trims ?? []).map((r) => ({ outline: frontShape(r.outline, faceWidth, RADIUS.fitting, 'trim'), proud: r.proud })),
      ...(face?.lenses ? { lenses: face.lenses.map((l) => ({ ...l, at: [(l.at[0] - 0.5) * 2 * faceWidth(l.at[1]), l.at[1]] as [number, number], leds: [...l.leds] as [number, number, number][] })) } : {}),
      ...(face?.bands ? { bands: face.bands.map((b) => ({ line: b.line.map(([u, y]): [number, number] => [(u - 0.5) * 2 * faceWidth(y), y]), width: b.width, proud: b.proud })) } : {}),
      raised: (face?.raised ?? []).map((r) => ({ outline: frontShape(r.outline, faceWidth, RADIUS.fitting, 'raised panel'), depth: r.depth, ...(r.color ? { color: r.color } : {}), ...(r.lift ? { lift: r.lift } : {}) })),
      screws: ((face ?? form.front)?.screws ?? []).map((s) => ({ at: [(s.at[0] - 0.5) * 2 * faceWidth(s.at[1]), s.at[1]] as [number, number], r: s.r ?? 0.012, ...(s.color ? { color: s.color } : {}), ...(s.flat ? { flat: true } : {}), ...(s.socket ? { socket: true } : {}) })),
      roofLamps: ((face ?? form.front)?.roofLamps ?? []).map((l) => ({ at: [(l.at[0] - 0.5) * 2 * faceWidth(l.at[1]), l.at[1]] as [number, number], r: l.r, rim: l.rim ?? 0.03, out: l.out ?? 0.045, ...(l.lens ? { lens: l.lens } : {}), ...(l.housing ? { housing: l.housing } : {}), ...(l.color ? { color: l.color } : {}), ...(l.square ? { square: true } : {}) })),
      handles: ((face ?? form.front)?.handles ?? []).map((h) => {
        const at = ([u, y]: readonly [number, number]): [number, number] => [(u - 0.5) * 2 * faceWidth(y), y];
        return { from: at(h.from), to: at(h.to), out: h.out ?? 0.06 };
      }),
      laidOn: !face && !!form.front,
      bowed: !!form.plans,
      lampRim: (face ?? form.front)?.lampRim ?? 'chrome',
      ...(face?.lampRake ? { lampRake: true } : {}),
      tailLens: (face ?? form.front)?.tailLens ?? 'red',
      lampStyle: (face ?? form.front)?.lampStyle ?? 'recessed',
      lampBack: (face ?? form.front)?.lampBack ?? null,
      lampGlow: (face ?? form.front)?.lampGlow ?? 1,
      lampColour: (face ?? form.front)?.lampColour,
      screenColour: (face ?? form.front)?.screenColour,
      lampDim: (face ?? form.front)?.lampDim ?? false,
      tailLit: (face ?? form.front)?.tailLit ?? false,
      screenRoughness: (face ?? form.front)?.screenRoughness ?? null,
      ...((face ?? form.front)?.screenMirror !== undefined ? { screenMirror: (face ?? form.front)?.screenMirror } : {}),
      ...((face ?? form.front)?.screenThrough !== undefined ? { screenThrough: (face ?? form.front)?.screenThrough } : {}),
      ...((face ?? form.front)?.glazedTail ? { glazedTail: (face ?? form.front)?.glazedTail } : {}),
      ...((face ?? form.front)?.glazedLens ? { glazedLens: (face ?? form.front)?.glazedLens } : {}),
      ...((face ?? form.front)?.glassDirt !== undefined ? { glassDirt: (face ?? form.front)?.glassDirt } : {}),
      ...((face ?? form.front)?.glassFlat ? { glassFlat: true } : {}),
      ...((face ?? form.front)?.cabin ? { cabin: (face ?? form.front)?.cabin } : {}),
      ...((face ?? form.front)?.panelGaps ? { panelGaps: true } : {}),
      ...(face?.screenDepth !== undefined ? { screenDepth: face.screenDepth } : {}),
      ...(face?.grooveSize ? { grooveSize: face.grooveSize } : {}),
      ...(face?.recess ? { recess: { ...face.recess, floor: recessFloor(art, form) } } : {}),
      ...((face ?? form.front)?.ledPattern ? { ledPattern: (face ?? form.front)?.ledPattern } : {}),
      ...((face ?? form.front)?.headLens ? { headLens: (face ?? form.front)?.headLens } : {}),
      ...((face ?? form.front)?.lampMargin !== undefined ? { lampMargin: (face ?? form.front)?.lampMargin } : {}),
      ...((face ?? form.front)?.lampBand ? { lampBand: (face ?? form.front)?.lampBand } : {}),
      ...((face ?? form.front)?.lampLip === false || typeof (face ?? form.front)?.lampLip === 'string' ? { lampLip: (face ?? form.front)?.lampLip } : {}),
      cabLining: (face ?? form.front)?.cabLining ?? '#5E6163',
      gangwayMount: face?.gangwayMount ?? 'surround',
      ...(art.blackParts ? { blackParts: art.blackParts } : {}),
      hollow: form.hollow?.cut ? { rows: hollowRows(form), ease: form.hollow.ease } : null,
      pockets: ((face ?? form.front)?.pockets ?? []).map((k) => ({ outline: frontShape(k.outline, faceWidth, RADIUS.door, 'face pocket'), depth: k.depth, ...(k.color ? { color: k.color } : {}) })),
      blocks: ((face ?? form.front)?.blocks ?? []).map((b) => ({ outline: frontShape(b.outline, faceWidth, RADIUS.door, 'face block'), depth: b.depth, ribs: b.ribs ?? 0, follow: b.follow ?? false, color: b.color ?? null })),
      grooves: (face?.grooves ?? []).map((g) => frontShape(g, faceWidth, RADIUS.door, 'face groove')),
      hairlines: (face?.hairlines ?? []).map((g) => frontShape(g, faceWidth, RADIUS.door, 'face hairline')),
      ...(face?.swell ? { swell: face.swell } : {}),
      pillar: face?.pillar ? { outline: frontShape(face.pillar.outline, faceWidth, RADIUS.livery, 'face pillar'), front: face.pillar.front.map(([y, x]) => [y, x] as [number, number]) } : null,
      valance: face?.valance ?? null,
    },
    nose: { y0: lowest, z0: -W, step: FIELD_STEP, ny, nz, x },
    halfWidth: { y0: lowest, step: 0.01, w: widths },
    ...(form.moulding ? { moulding: form.moulding } : {}),
    ...(form.uneven ? { uneven: form.uneven } : {}),
    ...(form.sheetWaves !== undefined ? { sheetWaves: form.sheetWaves } : {}),
    ...(form.unevenPanels ? { unevenPanels: form.unevenPanels } : {}),
    ...(livery.saloon !== undefined ? { saloon: livery.saloon } : {}),
    ...(livery.mirror !== undefined ? { mirror: livery.mirror } : {}),
    leaf: form.leaf ? leafWidths(form.leaf) : null,
    drawn: !!form.section,
  };
}

/** How far out a hung door's outer face is, by height. */
function leafWidths(drawn: Pt[]): { y0: number; step: number; w: number[] } {
  const pts = sample(drawn, 64);
  const [y0, y1] = [pts[0][1], pts[pts.length - 1][1]];
  const step = 0.004;
  const w: number[] = [];
  for (let y = y0, j = 0; y <= y1 + 1e-9; y += step) {
    while (j < pts.length - 2 && pts[j + 1][1] < y) j++;
    const [a, b] = [pts[j], pts[j + 1]];
    w.push(Math.round((a[0] + ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1] || 1)) * 10000) / 10000);
  }
  return { y0, step, w };
}

/** A fitting moved along the train. */
function along(part: Part, dx: number): Part {
  if ('box' in part) {
    const [x0, x1, ...rest] = part.box;
    return { ...part, box: [x0 + dx, x1 + dx, ...rest] };
  }
  if ('sheet' in part) return { ...part, sheet: part.sheet.map(([x, y]) => [x + dx, y] as const) };
  if ('rod' in part) return { ...part, rod: part.rod.map(([x, y, z]) => [x + dx, y, z] as const) };
  if ('loft' in part) return { ...part, loft: part.loft.map((s) => s.map(([x, y, z]) => [x + dx, y, z] as const)) };
  if ('hull' in part) return { ...part, hull: part.hull.map(([x, y, z]) => [x + dx, y, z] as const) };
  if ('prism' in part) return part.axis === 'x' ? { ...part, from: part.from + dx, to: part.to + dx } : { ...part, prism: part.prism.map(([x, v]) => [x + dx, v] as const) };
  if ('text' in part) return { ...part, at: [part.at[0] + dx, part.at[1], part.at[2]] };
  return { ...part, disc: [part.disc[0] + dx, part.disc[1], part.disc[2]] };
}

/** The coupler, its shank short where the valance ends close behind the face and would not hide it. */
function couplerOf(art: ClassArt, tip: Pt): SceneFile['coupler'] {
  const above = headOf(art.gear)?.above;
  const at = art.nose.couplerHeight !== undefined ? inPocket(art, art.nose.couplerHeight) : art.nose.coupler ?? inPocket(art, above) ?? (art.nose.face && !art.nose.buffers ? { y: above ?? Math.max(0.55, tip[1] - 0.15), x: tip[0] } : null);
  const chin = art.nose.face ? art.form?.chin : undefined;
  return at && { ...at, back: chin && chin.to <= 1.25 ? 0.25 : 0.6 };
}

/**
 * Where a coupler stands that a class hasn't measured, when its face has a
 * pocket under it for one (Face.recesses): in the pocket, low enough for its
 * heads to clear the pocket's foot, its face flush with the front at that
 * height, as on 345 042 and 700 129 in their photos. Below the pocket and well ahead
 * of the face, as it had been, it stood on nothing.
 */
function inPocket(art: ClassArt, at?: number): { x: number; y: number } | null {
  const pocket = art.nose.face?.recesses?.[0];
  const kind = art.gear?.coupler ?? 'generic';
  if (!pocket || kind === 'none' || art.nose.buffers) return null;
  const { face } = COUPLERS[kind] as { face?: number };
  const electrical = art.gear?.electrical ?? (COUPLERS[kind] as { electrical?: boolean }).electrical;
  const lo = Math.min(...pocket.outline.map((p) => p[1]));
  // The electrical head hangs 0.17 m under the coupler's head (blender/ends.py typed), unless it rides over it.
  const y = at ?? lo + (electrical && !art.gear?.electricalAbove ? (face ?? 0.3) / 2 + 0.17 : (face ?? 0.3) / 2) + 0.01;
  // The front at that height, from the side profile's lower part.
  const profile = art.nose.profile;
  let front = profile[0][0];
  for (let i = 0; i + 1 < profile.length; i++) {
    const [[x0, y0], [x1, y1]] = [profile[i], profile[i + 1]];
    if ((y0 - y) * (y1 - y) <= 0 && y0 !== y1) {
      front = x0 + ((x1 - x0) * (y - y0)) / (y1 - y0);
      break;
    }
  }
  // The head's face is 0.385 m ahead of where its coupler is said to meet the face.
  return { x: front + 0.385, y };
}

function writeMesh(path: string, mesh: Mesh) {
  writeFileSync(`${path}.v.bin`, new Float32Array(mesh.vertices));
  writeFileSync(`${path}.q.bin`, new Uint32Array(mesh.quads));
  writeFileSync(`${path}.t.bin`, new Uint32Array(mesh.tris));
}

/** No face of a body is thinner than this (metres). */
const THINNEST_FACE = 2e-5;

/** A face with no area faces no way at all: Blender says up, and shades the paint beside it so, in a chain of blotches. */
function checkFaces(mesh: Mesh, name: string) {
  const { width, at } = thinnestFace(mesh);
  const ok = width >= THINNEST_FACE;
  const detail = `the thinnest is ${(width * 1e6).toFixed(0)} µm wide (at least ${THINNEST_FACE * 1e6}), at (${at.map((c) => c.toFixed(2)).join(', ')})`;
  findings.push({ check: 'shell', name: `every face of ${name} has an area`, ok, detail });
  if (!ok && process.env.TRAIN_STRICT !== '0') throw new Error(`shell: ${name} has faces with no area: ${detail}`);
}

export function prepare(art: ClassArt, livery: Livery, dir: string): SceneFile {
  mkdirSync(dir, { recursive: true });
  findings.length = 0;
  checked.outlines = 0;
  checked.points = 0;
  Object.assign(paintEdges, { count: 0, worst: 0, name: '', at: [0, 0] });
  const form = art.form ?? defaultForm;
  const nextStart = nextStartOf(art);
  const firstWheel = art.cab.bogies[0] - art.wheelbase / 2 - art.wheel / 2 - 0.1;
  const all = carsOf(art);
  const behind = all.slice(1);
  const more = all.slice(2);
  const cars = all.map(([c, x0], i) => ({ x0, length: c.length, nose: i === 0 || c.cabAt === 'front', tail: !!art.single || c.cabAt === 'rear', wells: c.wells, crown: c.crown, crownFrom: c.crownFrom, bare: !!c.bare, open: !!c.open })).map((car, i) => {
    const mesh = shell(art, form, car, firstWheel);
    const name = `car${i}`;
    checkFaces(mesh, name);
    writeMesh(join(dir, name), mesh);
    const { width } = all[i][0];
    return { ...car, ...((form.facets && form.facets.crisp !== false && (car.nose || car.tail)) || all[i][0].crisp ? { crisp: true } : {}), ...(car.nose && creasesOf(art).length ? { creases: creasesOf(art) } : {}), ...(all[i][0].folds ? { folds: all[i][0].folds } : {}), ...(all[i][0].cuts ? { cuts: all[i][0].cuts } : {}), ...(all[i][0].pockets ? { pockets: all[i][0].pockets } : {}), ...(all[i][0].corners ? { corners: all[i][0].corners } : {}), ...(all[i][0].crownJoint ? { crownJoint: all[i][0].crownJoint } : {}), squeeze: width ? width / form.width : 1, mesh: name, vertices: mesh.vertices.length / 3, quads: mesh.quads.length / 4, tris: mesh.tris.length / 3 };
  });

  checkBodyside(art, form);
  const feats = features(art, form, livery);
  {
    const hw = noseHalfWidth(art, form);
    const across = (pts: Pt[]): Poly => pts.map(([u, y]) => [(u - 0.5) * 2 * hw(Math.min(y, art.heights.cantrail)), y] as [number, number]);
    // A long nose's windscreens are laid on, not in the face's features: take them from its drawing.
    const screens = feats.face.screens.length && !feats.face.laidOn ? feats.face.screens : (form.front?.screens ?? []).map(across);
    checkFrontFeatures({ ...feats.face, screens });
    checkFrontLines(art, form, across);
    checkSeams(form.front ?? art.nose.face, { ...feats.face, screens }, across, (y) => hw(Math.min(y, art.heights.cantrail)), art.heights.roof, !form.front);
  }
  const nose = decals(art, form, livery);
  if (nose) writeFileSync(join(dir, 'decals.bin'), nose.at);

  const textures = paint(art, form, livery);
  for (const [name, bytes] of Object.entries(textures.files)) writeFileSync(join(dir, name), bytes);

  const shared = new Set(art.articulated ? [0] : []);
  // The bogie the two cars of an articulated train share, under the middle of their gap.
  const middle = art.articulated ? art.cab.length + (nextStart - art.cab.length) / 2 : null;
  const nextBogies = art.single ? [] : art.next.bogies.filter((b) => !shared.has(b)).map((b) => nextStart + b);
  const bogies = [
    ...art.cab.bogies,
    ...nextBogies,
    ...(middle === null ? [] : [middle]),
    ...more.flatMap(([c, x0]) => c.bogies.map((b) => x0 + b)),
  ];
  const turned = carsOf(art).flatMap(([car, x0]) => (car.bogies.length > 1 ? [x0 + car.bogies[1]] : []));
  const shoegear = [
    ...art.cab.bogies.map(() => !!art.cab.shoegear),
    ...nextBogies.map(() => !!art.next.shoegear),
    ...(art.articulated ? [false] : []),
    ...more.flatMap(([c]) => c.bogies.map(() => !!c.shoegear)),
  ];
  const own = { wheel: art.wheel, wheelbase: art.wheelbase, bogie: art.gear?.bogie ?? 'generic', shape: art.gear?.shape ?? null };
  const { running } = art.next;
  const sharedAt = art.sharedWheelbase ? middle : null;
  const others = bogies.filter((b) => b !== sharedAt);
  const sets = running
    ? [
        { ...own, centres: others.filter((b) => !nextBogies.includes(b)) },
        { ...own, bogie: 'generic' as const, shape: null, ...running, centres: nextBogies } as SceneFile['bogieSets'][number],
      ]
    : [{ ...own, centres: others }];
  const bogieSets = sharedAt === null ? sets : [...sets, { ...own, wheelbase: art.sharedWheelbase!, centres: [sharedAt] }];
  const under = [
    ...(art.cab.hung ? [] : (art.cab.under ?? [])).map(([a, b]) => [a, b] as [number, number]),
    ...behind.flatMap(([c, x0]) => (c.hung ? [] : (c.under ?? [])).map(([a, b]) => [x0 + a, x0 + b] as [number, number])),
  ];
  // Each item stands on the roof beneath it, down in a well where there is one.
  const on = (car: Car, r: RoofItem) => roofAt(art.heights, car.wells ?? [], r.x + ('w' in r ? r.w / 2 : 0), car.crown);
  const spansAt = (x0: number, spans: (readonly [number, number])[] = []) => spans.map(([a, b]) => [x0 + a, x0 + b] as const);
  const placed = (r: RoofItem, x0: number): RoofItem => {
    if (r.kind === 'cover') return { ...r, x: x0 + r.x, slots: spansAt(x0, r.slots), grilles: spansAt(x0, r.grilles) };
    return 'color' in r && r.color ? { ...r, x: x0 + r.x, color: colourOf(livery, r.color) } : { ...r, x: x0 + r.x };
  };
  const roof = carsOf(art).flatMap(([car, x0]) => (car.roof ?? []).map((r) => ({ ...placed(r, x0), top: on(car, r) })));
  const tip = art.nose.profile[0];
  const coach: Livery = { ...livery, ...livery.coach };
  const panel = livery.panel ?? '#F7D117';
  const sec = section(art, form);
  // A face painted across its whole width shows that colour wherever the
  // face's other features leave it, round its corners included.
  const facePanel = art.nose.face?.panel ?? [];
  const fullPanel = facePanel.length > 0 && Math.min(...facePanel.map((p) => p[0])) <= 0.01 && Math.max(...facePanel.map((p) => p[0])) >= 0.99;
  const scene: SceneFile = {
    heights: art.heights,
    width: 2 * sec.halfWidth((art.heights.bottom + art.heights.cantrail) / 2),
    wheel: art.wheel,
    wheelbase: art.wheelbase,
    bogieSets,
    cars,
    bogies,
    floor: art.floor ?? art.heights.bottom,
    cabs: otherCabs(art).flatMap(({ car, x, way }) => (way > 0 ? [{ car, x }] : [])),
    along: art.along ?? null,
    turned,
    shoegear,
    under,
    skirts: carsOf(art).flatMap(([car, x0]) =>
      car.skirt
        ? [{ x0, x1: x0 + car.length, joints: car.skirt.joints.map((x) => x0 + x), vents: car.skirt.vents.map(([a, b, lo, hi]) => [x0 + a, x0 + b, lo, hi] as [number, number, number, number]), foot: car.skirt.foot ?? null, notches: car.skirt.notches ? { ...car.skirt.notches, at: car.skirt.notches.at.map((x) => x0 + x) } : null }]
        : [],
    ),
    cases: carsOf(art).flatMap(([car, x0]) => (car.hung ? [] : (car.cases ?? [])).map((c) => ({ ...c, x: x0 + c.x, color: colourOf(livery, c.color ?? livery.under ?? '#2B2E33') }))),
    hung: carsOf(art).flatMap(([car, x0]) =>
      (car.hung ?? []).map(({ what: _what, color, top, ...h }) => ({
        ...h,
        x: x0 + h.x,
        top: top ?? art.heights.bottom + 0.03,
        color: color ? colourOf(livery, color) : null,
        ...(h.joints ? { joints: h.joints.map((x) => x0 + x) } : {}),
        ...(h.vents ? { vents: h.vents.map(([a, b, lo, hi]) => [x0 + a, x0 + b, lo, hi] as const) } : {}),
        ...(h.notches ? { notches: { ...h.notches, at: h.notches.at.map((x) => x0 + x) } } : {}),
        ...(h.mesh ? { mesh: h.mesh.map(([a, b, lo, hi]) => [x0 + a, x0 + b, lo, hi] as const) } : {}),
      })),
    ),
    roof,
    // None between two trams, coupled cab to cab.
    gangways: behind.flatMap(([car, x0], i) => (car.cabAt === 'front' ? [] : [[all[i][1] + all[i][0].length, x0] as [number, number]])),
    between: art.between ?? null,
    ...(art.roadSpecks !== undefined ? { roadSpecks: art.roadSpecks } : {}),
    heroReach: art.heroReach ?? null,
    closure: art.closure
      ? {
          kind: art.closure.kind,
          color: art.closure.color === 'paint' ? null : colourOf(livery, art.closure.color),
          gap: art.closure.gap ?? 0.15,
          notice: art.closure.notice ?? false,
          half: art.closure.half ?? 0.72,
          span: art.closure.span ?? null,
          clear: art.closure.clear ?? 0,
          cables: art.closure.cables ?? true,
          // The roof there, which may have dropped into a well.
          top: Math.min(roofAt(art.heights, art.cab.wells ?? [], art.cab.length, art.cab.crown), roofAt(art.heights, art.next.wells ?? [], 0, art.next.crown)),
        }
      : null,
    ends: art.ends && !art.single ? { ...art.ends, half: form.width / 2, at: [[art.cab.length, -1], [nextStart, 1], [nextStart + art.next.length, -1]] } : null,
    coupler: couplerOf(art, tip),
    buffers: art.nose.buffers ?? null,
    bufferHeads: art.nose.bufferHeads ?? null,
    extent: [Math.min(0, tip[0]), all[all.length - 1][1] + all[all.length - 1][0].length],
    noseLength: art.nose.profile[art.nose.profile.length - 1][0] + Math.max(...form.setback.map(([, q]) => q)) + 0.3,
    textures: { side: textures.side, sideNose: textures.sideNose, front: textures.front },
    lightness: textures.lightness,
    steel: livery.steel ? { ribs: Math.max(0, ...(art.flutes ?? []).map((f) => f.depth ?? 0.006)) } : null,
    coat: livery.coat ?? null,
    ...(livery.roofMatt ? { roofMatt: true } : {}),
    ...(livery.frameMatt ? { frameMatt: true } : {}),
    blackCoat: livery.blackCoat ?? null,
    brakeDust: livery.brakeDust ?? null,
    extruded: form?.extruded ?? false,
    spots: livery.spots ?? 0,
    colours: {
      face: livery.face ?? (fullPanel && panel !== 'none' ? panel : livery.body),
      panel: panel === 'none' ? livery.body : panel,
      dark: livery.surround ?? '#15181C',
      gangway: livery.gangway ?? (panel === 'none' ? livery.body : panel),
      under: livery.under ?? '#2B2E33',
      roof: coach.roof,
      kit: coach.roofKit ?? coach.roof,
      glass: livery.glass ?? '#1B232C',
    },
    features: feats,
    decals: nose && { areas: nose.areas, holes: nose.holes, joints: nose.joints, joint: nose.joint, rise: nose.rise, surface: nose.surface },
    branding: placeBranding(art, form, livery, dir),
    ...(art.cab.components ? { components: art.cab.components } : {}),
    parts: [...(art.cab.parts ?? []), ...behind.flatMap(([c, x0]) => (c.parts ?? []).map((part) => along(part, x0)))],
    plough: art.plough
      ? {
          ...art.plough,
          x: tip[0],
          color: (() => {
            const c = art.plough!.color ?? 'panel';
            if (c.startsWith('#')) return c;
            if (c === 'panel') return panel === 'none' ? livery.body : panel;
            return ((livery as Record<string, unknown>)[c] as string | undefined) ?? livery.under ?? '#2B2E33';
          })(),
        }
      : null,
    gear: {
      bogie: art.gear?.bogie ?? 'generic',
      coupler: art.gear?.coupler ?? 'generic',
      couplerColour: livery.coupler ?? art.gear?.couplerColour ?? null,
      axlebox: art.gear?.shape?.axlebox?.coverZ ?? BOGIES[art.gear?.bogie ?? 'generic'].axlebox,
      under: art.gear?.under ?? 'electric',
      shoes: art.gear?.shoes ?? false,
      skirts: art.gear?.skirts ?? false,
      unguarded: art.gear?.unguarded ?? false,
      electrical: art.gear?.electrical ?? (COUPLERS[art.gear?.coupler ?? 'generic'] as { electrical?: boolean } | undefined)?.electrical ?? false,
      electricalAbove: art.gear?.electricalAbove ?? false,
      coil: art.gear?.coil ?? null,
      coilUpright: art.gear?.coilUpright ?? false,
      drawbar: art.gear?.drawbar ?? false,
      caseColour: art.gear?.caseColour ?? null,
      head: headOf(art.gear),
    },
    ...(form.joints ? { joints: form.joints } : {}),
    ...(form.roofWell ? { roofWell: form.roofWell } : {}),
    antenna: form.antenna === undefined ? null : typeof form.antenna === 'number' ? { at: form.antenna, r: 0.09, lamp: false } : { at: form.antenna.at, r: form.antenna.r ?? 0.09, lamp: !!form.antenna.lamp },
  };
  writeFileSync(join(dir, 'scene.json'), JSON.stringify(scene, null, 1));
  // What the geometry checks here found; any failure has already thrown.
  const report = [
    { check: 'corners', name: 'every outline', ok: true, detail: `${checked.outlines} outlines, ${checked.points} points, none turning more than ${MAX_TURN}° at a point` },
    {
      check: 'smooth edges',
      name: 'every paint edge',
      ok: paintEdges.worst <= WOBBLE.limit,
      detail: `${paintEdges.count} paint edges faired; the worst wobble ${(paintEdges.worst * 1000).toFixed(2)} mm (limit ${(WOBBLE.limit * 1000).toFixed(1)})${paintEdges.name ? `, ${paintEdges.name} at (${paintEdges.at.map((c) => c.toFixed(2)).join(', ')})` : ''}`,
    },
    ...findings,
  ];
  writeFileSync(join(dir, 'validate.json'), JSON.stringify(report, null, 1));
  return scene;
}
