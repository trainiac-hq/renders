import type { Branding, CarName, Livery, Pt, Swoosh } from '../model/types';
import { fracOf } from '../model/spec';
import spec1972 from '../classes/1972/spec.json';
import spec1973 from '../classes/1973/spec.json';
import spec1992 from '../classes/1992/spec.json';
import spec1992wc from '../classes/1992WC/spec.json';
import spec1995 from '../classes/1995/spec.json';
import spec1996 from '../classes/1996/spec.json';
import spec2009 from '../classes/2009/spec.json';
import spec2024 from '../classes/2024/spec.json';
import specS7 from '../classes/S7/spec.json';
import specS8 from '../classes/S8/spec.json';
import { marks } from './tfl';

// London Underground: white, red doors and cab ends, a blue band along the
// foot of the side. Colours are measured off photographs (each class's
// spec.json, livery).

/** A rectangle on the leading car (or the next), in metres. */
const patch = (f: (y: number) => number, x0: number, x1: number, y0: number, y1: number, color: string, car?: CarName, layer?: 'under' | 'doors', radius = 0.006): Swoosh => ({
  points: [[x0, f(y0), 1], [x0, f(y1), 1], [x1, f(y1), 1], [x1, f(y0), 1]] as Pt[],
  color,
  radius,
  ...(car ? { car } : {}),
  ...(layer ? { layer } : {}),
});

/** The S7 and S8 as measured (classes/S7/spec.json, S8 the same but for its numbers and display). */
function sStock(l: typeof specS7.livery | typeof specS8.livery): Livery {
  const m = specS7.model;
  const f = fracOf(m.heights.bottom, m.heights.cantrail);
  const low = m.heights.bottom - 0.1;
  // The blue stops a hand short of the doors behind it, and starts at the edge of the one ahead.
  const blue = (doors: { x: number; w: number; cab?: boolean }[], length: number, car?: 'next'): Swoosh[] => {
    const passenger = doors.filter((d) => !d.cab);
    const cab = doors.find((d) => d.cab);
    const starts = [...(cab ? [cab.x + cab.w / 2] : [0.35]), ...passenger.map((d) => d.x + d.w / 2)];
    const ends = [...passenger.map((d) => d.x - d.w / 2 - l.blueGap), length - 0.33];
    return [...(cab ? [patch(f, cab.x - cab.w / 2, cab.x + cab.w / 2, low, l.blueTop, l.blue, car)] : []), ...starts.map((a, i) => patch(f, a, ends[i], low, l.blueTop, l.blue, car))];
  };
  const roofEdge = (length: number, hatches: number[][], car?: 'next'): Swoosh[] => [
    patch(f, -0.05, length + 0.05, 3.174, 3.183, l.gutter, car, 'doors'),
    patch(f, -0.05, length + 0.05, 3.183, 3.24, l.gutterBand, car, 'doors'),
    patch(f, -0.05, length + 0.05, 3.24, 3.32, l.roofLine, car, 'doors'),
    ...hatches.flat().map((x) => patch(f, x - 0.01, x + 0.01, 3.4, 3.9, l.roofLine, car, 'doors')),
  ];
  return {
    body: l.white,
    roof: l.roof,
    under: l.under,
    doors: l.red,
    face: l.red,
    panel: 'none',
    surround: l.dark,
    mirror: 0.5,
    ...('saloon' in l ? { saloon: l.saloon } : {}),
    bands: [],
    swooshes: [
      ...blue(m.cab.doors, m.cab.length),
      ...blue(m.next.doors, m.next.length, 'next'),
      // Along the roof's edge: the panel's joint, a light strip, the grey of the gutter; and the joints of the roof's equipment.
      ...roofEdge(m.cab.length, l.hatches),
      ...roofEdge(m.next.length, l.nextHatches, 'next'),
      // The cab's red, from the face back to where the car's white starts, over its roof too.
      patch(f, -1, l.maskTo, 0.5, 3.9, l.red, undefined, 'doors'),
    ],
    branding: [
      // The destination display (dots drawn here).
      { logo: l.display, on: 'front', at: [0.5, 3.291], height: 0.358 },
      ...marks(l.marks as unknown as Branding[]),
    ],
  };
}

type Doors = { x: number; w: number; cab?: boolean }[];
type HungLivery = Record<'white' | 'red' | 'blue' | 'blueJoint' | 'roof' | 'roofLine' | 'under' | 'dark' | 'display', string> &
  Record<'blueTop' | 'blueGap' | 'roofJoint' | 'maskTo' | 'displayAt' | 'displayHeight', number> & {
    roofMatt?: boolean;
    frameMatt?: boolean;
    /** A hairline along the blue, and whether the cab's panel has it too. */
    blueLine?: number;
    cabLine?: boolean;
    /** The windscreens' frames, where they aren't the other dark parts' colour. */
    surround?: string;
    /** The face's panel where it carries on round the corner: its outline on the side, [x, y]. */
    wrap?: { color: string; points: number[][] };
    /** Mouldings at the cars' ends, white over the roof and without the blue: how long they are. */
    ends?: number;
    shadow: number[];
    /** The cab red's rear edge, [x, y] from its foot to above the crown, where it isn't upright at `maskTo`. */
    maskEdge?: number[][];
    /** The windows' dark frames, [from, to] along each car, and their heights. */
    frame?: string;
    frames?: number[][];
    nextFrames?: number[][];
    moreFrames?: number[][][];
    frameHeights?: number[];
    /** The set's number, where it has a display of its own. */
    set?: string;
    setAt?: number;
    setHeight?: number;
    /** Stripes on the doors' leaves: the black between the glass and the meeting edges. */
    doorStripes?: Livery['doorStripes'];
    /** A display lying flat behind the front's glass, not standing on it. */
    displayFlat?: boolean;
    /** False where the line's trains don't yet wear the toothed strips under the door cautions. */
    doorTeeth?: boolean;
    /** The roundels, numbers and names it wears (Branding). */
    marks: unknown[];
  };
type HungSpec = { model: { heights: { bottom: number; cantrail: number; roof: number }; cab: { length: number; doors: Doors }; next: { length: number; doors: Doors }; more?: { length: number; doors: Doors }[] }; livery: HungLivery };

/** A deep-level train with doors hung on the outside: its roof stands over them, and the blue runs along the foot of each bay between them. */
function hungDoors({ model: m, livery: l }: HungSpec): Livery {
  const f = fracOf(m.heights.bottom, m.heights.cantrail);
  const low = m.heights.bottom - 0.1;
  const car = (doors: Doors, length: number, frames: number[][] = [], which?: CarName): Swoosh[] => {
    const cab = doors.find((d) => d.cab);
    const passenger = doors.filter((d) => !d.cab);
    const starts = [cab ? cab.x + cab.w / 2 - 0.02 : 0.02, ...passenger.map((d) => d.x + d.w / 2 + l.blueGap)];
    const ends = [...passenger.map((d) => d.x - d.w / 2 - l.blueGap), length - 0.02];
    const moulded = l.ends ?? 0;
    const bays = starts.map((a, i) => [a, ends[i]]).filter(([a, b]) => !moulded || ((!which || b > moulded + 0.1) && a < length - moulded - 0.1));
    const panel = cab ? [[cab.x - cab.w / 2, cab.x + cab.w / 2]] : [];
    const blue = [...panel, ...bays];
    const lined = l.cabLine === false ? bays : blue;
    return [
      ...blue.map(([a, b]) => patch(f, a, b, low, l.blueTop, l.blue, which)),
      ...(l.blueLine ? lined.map(([a, b]) => patch(f, a, b, l.blueLine! - 0.003, l.blueLine! + 0.003, l.blueJoint, which)) : []),
      ...(moulded ? [patch(f, length - moulded, length + 0.1, m.heights.cantrail - 0.1, m.heights.roof + 0.2, l.white, which, 'doors'), ...(which ? [patch(f, -0.1, moulded, m.heights.cantrail - 0.1, m.heights.roof + 0.2, l.white, which, 'doors')] : [])] : []),
      ...frames.map(([a, b]) => patch(f, a, b, l.frameHeights![0], l.frameHeights![1], l.frame ?? l.dark, which, undefined, 0.06)),
      // The shadow the roof's lip throws on the side under it, and the joint along the roof's panels.
      patch(f, which ? moulded - 0.05 : -0.05, length - moulded + 0.05, l.shadow[0], l.shadow[1], l.dark, which),
      patch(f, -0.05, length + 0.05, l.roofJoint, l.roofJoint + 0.006, l.roofLine, which, 'doors'),
    ];
  };
  return {
    body: l.white,
    roof: l.roof,
    ...(l.roofMatt ? { roofMatt: true } : {}),
    ...(l.frameMatt ? { frameMatt: true } : {}),
    under: l.under,
    doors: l.red,
    face: l.red,
    panel: 'none',
    surround: l.surround ?? l.dark,
    bands: [],
    ...(l.doorStripes ? { doorStripes: l.doorStripes } : {}),
    swooshes: [
      ...car(m.cab.doors, m.cab.length, l.frames),
      ...car(m.next.doors, m.next.length, l.nextFrames, 'next'),
      ...(m.more ?? []).flatMap((c, i) => car(c.doors, c.length, l.moreFrames?.[i], i + 2)),
      l.maskEdge
        ? { points: [[-1, l.maskEdge[0][1]], [-1, l.maskEdge.at(-1)![1]], ...l.maskEdge.toReversed()].map(([x, y]): Pt => [x, f(y), 1]), color: l.red, radius: 0.02, layer: 'doors' as const }
        : patch(f, -1, l.maskTo, 0.3, m.heights.roof + 0.2, l.red, undefined, 'doors'),
      ...(l.wrap ? [{ points: l.wrap.points.map(([x, y]): Pt => [x, f(y)]), color: l.wrap.color, radius: 0.01, layer: 'doors' as const }] : []),
    ],
    branding: [
      // The destination and the set's number (dots drawn here).
      { logo: l.display, on: 'front', at: [0.5, l.displayAt], height: l.displayHeight, ...(l.displayFlat ? { flat: true } : {}) },
      ...(l.set ? [{ logo: l.set, on: 'front' as const, at: [0.5, l.setAt!] as const, height: l.setHeight! }] : []),
      ...marks((l.marks as unknown as Branding[]).filter((m) => l.doorTeeth !== false || !m.logo.startsWith('sticker-door-teeth'))),
    ],
  };
}

const s7 = sStock(specS7.livery);

export const LT: Record<string, Livery> = {
  1972: hungDoors(spec1972),
  1973: hungDoors(spec1973),
  1992: hungDoors(spec1992),
  '1992WC': hungDoors(spec1992wc),
  1995: hungDoors(spec1995),
  1996: hungDoors(spec1996),
  2009: hungDoors(spec2009),
  2024: hungDoors(spec2024),
  S7: s7,
  S8: sStock(specS8.livery),
  // The generic unit's flat sides catch more light than a Tube train's: a white a little darker keeps its shading.
  default: { body: '#E2E3E3', roof: s7.roof, under: s7.under, doors: s7.doors, panel: 'none', face: s7.face, surround: s7.surround, bands: [{ lo: 0, hi: 0.13, color: specS7.livery.blue }] },
};
