/**
 * The cone-and-cup head: a face plate with one cone and one cup beside it,
 * the hook showing inside each. One shape, sized by contour, since the face
 * profile is what decides which couplers mate and so what they look like.
 * pipeline/blender/couplerhead.py builds it. Metres.
 */
export type CouplerHead = {
  /** The face plate, its corners rounded to `corner`. */
  width: number;
  height: number;
  corner: number;
  /** Between the cone's centre and the cup's. */
  spacing: number;
  cone: number;
  /** How far the cone stands out of the face. */
  coneLength: number;
  /** The radius left at its nose before it's rounded off; 0 is a dome. */
  coneTip: number;
  cup: number;
  cupDepth: number;
  coneColour: string;
  /** Low for a polished cone. */
  coneRoughness?: number;
  /** The mouth a rounded square, not a circle. */
  squareCup?: boolean;
  /** The face plate's own grey. */
  plate?: string;
  /** A white fitting standing off the cone's side of the plate. */
  fitting?: boolean;
  /** A bolt at each corner of the plate. */
  bolts?: boolean;
  pinColour: string;
  /** The centre's height above the rail, for a class that doesn't say where its coupler is. */
  above?: number;
  /**
   * An electrical box carried on top of the plate, `lift` clear of it on
   * brackets; `flat` where its front is square, not sloped back with a lug.
   */
  box?: { width: number; height: number; colour: string; base?: string; lift?: number; flat?: boolean };
  /** How far a lug reaches down under the air port. */
  tab?: number;
  /** The hook's pivot and arm on the far side from the cone, the arm's end bare metal or dark. */
  lever?: 'bare' | 'dark';
  /** Cables looping down the side from behind the box. */
  cables?: boolean;
  /** A handle angled down from a cast lug under the plate. */
  handle?: boolean;
  /** Square tabs standing out of the plate's sides at its upper corners. */
  ears?: { width: number; height: number };
  /** The face plate where it isn't a rectangle, round its edge: [across, up] as shares of half its width and height. */
  outline?: [number, number][];
  /** A painted casting for the plate, where it isn't the mainline's paler paint; a head with one is drawn clean. */
  cast?: {
    colour: string;
    /** Inside the cup and the cone's slots, and the ring round the cup's mouth, where they aren't the usual pale paint and bare metal. */
    bore?: string;
    lip?: string;
    roughness?: number;
    metallic?: number;
  };
  /** The cone's slot stepped round a thick roller, and a cast bar in the cup. */
  stepped?: boolean;
};

/**
 * Heavy rail, both makes. No free drawing of the face (EN 16019 is paid for),
 * so all of it is judged from photographs: the width is what was drawn before
 * it, read against the wheels and track; the proportions are from head-on
 * shots of 222015 (classes/222/refs) and 701042 (classes/701/refs); the cone's
 * length from 345049 (classes/345/refs).
 */
const mainline: CouplerHead = {
  width: 0.41,
  height: 0.28,
  corner: 0.055,
  spacing: 0.19,
  cone: 0.17,
  coneLength: 0.095,
  coneTip: 0.038,
  cup: 0.176,
  cupDepth: 0.14,
  coneColour: '#74787B',
  pinColour: '#BEC2C6',
  lever: 'dark',
};

/**
 * Dellner's face: a rounded-square mouth, black inside, beside a dark glossy
 * cone. As on 701042, 720535, 710267 and 385018 (their refs). Side fittings
 * and a lug under the port differ from class to class, so a class adds what
 * its own photographs show (model/gear.ts).
 */
const dellner: CouplerHead = { ...mainline, coneColour: '#1E2023', coneRoughness: 0.22, squareCup: true };

/**
 * Scharfenberg's: a round mouth, a grey cone and a squarer plate bolted at its
 * corners. As on 185121, 334015, 334006 and 175006 (their refs).
 */
const scharfenberg: CouplerHead = { ...mainline, corner: 0.022, coneColour: '#77818A', coneRoughness: 0.42, bolts: true, lever: 'bare', tab: 0.035 };

/**
 * Light rail, as the DLR's. The plate (480 x 330 mm), the centres 227 mm
 * apart and 657 mm above the rail, and the box's top at 977 are from TfL's
 * "DLR B92 general layout" drawing (FOI-1738-1920), to about 10 mm.
 *
 * The drawing also has two 155 mm circles, unlabelled, which aren't the
 * mouths: B92 52 at Limehouse (Tom Page, CC BY-SA 2.0), B92 49 at Stratford
 * (SmoIchopper, CC BY 2.0) and B07 123 at Shadwell (Tom Page, CC BY-SA 2.0)
 * all have each mouth 0.97 to 1.01 of the centres' spacing and 0.43 to 0.44
 * of the plate's width, about 210 mm (`cone` and `cup` are 12 mm less, for
 * the lip). They also have a plate that's all but square cornered, not the
 * drawing's octagon. The cone's length, the cup's depth and the box's width are judged
 * from those photographs.
 *
 * The metal is judged from the same three, balanced to their whites: a mid
 * grey plate over blue-grey paint. It's drawn clean, as the stains on a
 * head in photos differ from unit to unit.
 */
const lightRail: CouplerHead = {
  width: 0.48,
  height: 0.33,
  corner: 0.022,
  spacing: 0.227,
  cone: 0.2,
  coneLength: 0.09,
  coneTip: 0,
  cup: 0.2,
  cupDepth: 0.12,
  coneColour: '#7D878E',
  pinColour: '#A88B30',
  above: 0.657,
  box: { width: 0.48, height: 0.155, colour: '#D2A01C', base: '#474C55' },
  tab: 0.035,
  handle: true,
  cast: { colour: '#8A8A86' },
  cables: true,
  stepped: true,
};

/** Which coupler types are this shape, and at what size. */
export const HEADS: Partial<Record<string, CouplerHead>> = {
  dellner,
  scharfenberg,
  'light-rail': lightRail,
};

/** A class's head: its type's preset with whatever it sizes for itself. */
export function headOf(gear: { coupler?: string; head?: Partial<CouplerHead> } | undefined): CouplerHead | null {
  const preset = HEADS[gear?.coupler ?? ''];
  return preset ? { ...preset, ...gear?.head } : null;
}
