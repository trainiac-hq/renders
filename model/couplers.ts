/**
 * The cone-and-cup head: a face plate with one cone and one cup beside it,
 * the hook showing inside each. One shape, sized by contour, since the face
 * profile is what decides which couplers mate and so what they look like.
 * pipeline/blender/couplerhead.py builds it. Metres.
 */
export type CouplerHead = {
  /** The face plate, its corners rounded to `corner`, or cut off where `clipped`. */
  width: number;
  height: number;
  corner: number;
  clipped?: boolean;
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
  /** A bent handle hanging under the plate. */
  handle?: boolean;
};

/**
 * Heavy rail. No free drawing of the face (EN 16019 is paid for), so all of
 * it is judged from photographs: the width is what was drawn before it, read
 * against the wheels and track; the proportions are from head-on shots of
 * 222015 (classes/222/refs) and 701042 (classes/701/refs); the cone's length
 * from 345049 (classes/345/refs).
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
  pinColour: '#5C6063',
  tab: 0.035,
};

/**
 * Light rail, as the DLR's. Plate, spacing, height above the rail and the
 * box's top (0.977) are measured from TfL's "DLR B92 general layout" drawing
 * (FOI-1738-1920), to about 10 mm. The drawing's circles are 155 mm across,
 * but close photographs of a B92 (Beckton Park, CC0, TheFrog001) and a B07
 * (Shadwell, CC BY-SA 2.0, Tom Page) have the cone and cup nearly as wide as
 * they're spaced, as classes/B07's own drawing does, so those are 200 mm. The
 * cone's length, the cup's depth and the box's width are judged from the
 * photographs.
 */
const lightRail: CouplerHead = {
  width: 0.48,
  height: 0.33,
  corner: 0.045,
  clipped: true,
  spacing: 0.227,
  cone: 0.2,
  coneLength: 0.09,
  coneTip: 0,
  cup: 0.2,
  cupDepth: 0.12,
  coneColour: '#8F979E',
  pinColour: '#A88B30',
  above: 0.657,
  box: { width: 0.5, height: 0.155, colour: '#D2A01C' },
  handle: true,
};

/** Which coupler types are this shape, and at what size. */
export const HEADS: Partial<Record<string, CouplerHead>> = {
  dellner: mainline,
  scharfenberg: mainline,
  'light-rail': lightRail,
};

/** A class's head: its type's preset with whatever it sizes for itself. */
export function headOf(gear: { coupler?: string; head?: Partial<CouplerHead> } | undefined): CouplerHead | null {
  const preset = HEADS[gear?.coupler ?? ''];
  return preset ? { ...preset, ...gear?.head } : null;
}
