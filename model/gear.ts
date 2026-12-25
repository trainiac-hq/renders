import { SHAPES, type BogieShape } from './bogies';
import type { CouplerHead } from './couplers';

/**
 * Running gear and couplers by type, and which classes carry which: one
 * table every family adds its classes to as it measures them. A class not
 * in the table keeps the generic bogie and coupler it has always had.
 *
 * The types are the kinds of hardware that look different from a platform,
 * not every manufacturer's variant: what a reader of a render can tell
 * apart. Their dimensions are nominal, read off photographs against the
 * wheels and the track gauge; the first family to measure one against a
 * drawing refines it here (or adds a type) and says so in its spec.json.
 * pipeline/blender/gear.py builds the bogies, blender/body.py the couplers.
 */

export type BogieType = keyof typeof BOGIES;
export type CouplerType = keyof typeof COUPLERS;

export const BOGIES = {
  /**
   * Outside frame over coil-sprung axleboxes, an air spring each side: the
   * shape most UK multiple units share (and the only one until this table).
   */
  generic: { axlebox: 1.13 },
  /**
   * Inside frame: the side frames run between the wheels, so from the side
   * the wheels' outer faces and the axle-end covers are what shows, with
   * the frame and air springs behind them. Bombardier FLEXX Eco (Aventra),
   * Siemens SF7000 (Desiro City). The axle-end cover stands 0.86 m out,
   * on the wheel's hub.
   */
  'inside-frame': { axlebox: 0.86 },
  /**
   * A London Underground motor bogie: a plated outside frame with an
   * opening at each axlebox, rubber chevrons either side of it, and on
   * cars that collect current (`Car.shoegear`) the beam along the bogie
   * that carries the shoe over the outside rail.
   */
  underground: { axlebox: 1.12 },
  /** A locomotive's with three axles in a long outside frame, coil springs at every axlebox and rubber stacks to the body. */
  'three-axle': { axlebox: 1.13 },
} as const;

export const COUPLERS = {
  /** A plain block head with air pipes: what every class had until this table. */
  generic: {},
  /**
   * Automatic coupler with a square face: a cone beside a funnel for
   * alignment, the air ports between, and an electrical head on a slide
   * below the mechanical one. Dellner (Electrostar, Pendolino, Voyager)
   * and Scharfenberg (Siemens, many Hitachi) differ at this scale only in
   * the face's size: Dellner 0.30 m, Scharfenberg 0.34 m.
   */
  dellner: { face: 0.3, electrical: true },
  scharfenberg: { face: 0.34, electrical: true },
  /** The DLR's: the same cone and cup at a light railway's size, its electrical box on top (model/couplers.ts). */
  'light-rail': { face: 0.33, electrical: true },
  // DSB's on the IC3 and IR4: a wide carrier with a box at each side of the head.
  gf: { face: 0.34, electrical: false },
  /**
   * BSI (BR Sprinter/Turbostar family): a round head about 0.32 m across
   * with a flat face, the hook and buffer ring proud of it, no separate
   * electrical head (contacts sit in the face).
   */
  bsi: { face: 0.32, electrical: false },
  /**
   * Tightlock (AAR type H): a knuckle coupler, the knuckle standing upright
   * on one side of the head and a guard arm on the other, as on loco-hauled
   * stock and some DMUs.
   */
  tightlock: { face: 0.28, electrical: false },
  /**
   * London Underground's Wedgelock: a wide head with rounded ends, a wedge
   * standing out of one half and the pocket another's wedge goes into in
   * the other.
   */
  wedgelock: { face: 0.56, electrical: false },
  /**
   * BART's on its Fleet of the Future: a pale square head, a round disc on one side and the opening another's goes
   * into on the other, and an orange electrical head below.
   */
  tomlinson: { face: 0.29, electrical: true },
  /** None: a class draws its own as fittings (`Car.parts`). */
  none: { face: 0, electrical: false },
} as const;

/** What hangs under the floor: engines, radiators and fuel tanks, or a traction unit's cases. */
export type UnderType = 'electric' | 'diesel';

export type Gear = {
  bogie?: BogieType;
  /** Its bogies as measured (model/bogies.ts), for the classes whose have been. */
  shape?: BogieShape;
  coupler?: CouplerType;
  /** What of its cone-and-cup head is this class's own size (model/couplers.ts). */
  head?: Partial<CouplerHead>;
  /** The coupler head's colour, where it isn't bare metal. */
  couplerColour?: string;
  under?: UnderType;
  /** Third-rail collector shoes, on a beam outside the bogies' wheels. */
  shoes?: boolean;
  /** Panels carried down the sides between the bogies, hiding what hangs there. */
  skirts?: boolean;
  /** No bars hang ahead of its leading wheels to push things off the rails. */
  unguarded?: boolean;
  /** Whether an electrical head rides under its automatic coupler, where it isn't as its type usually has. */
  electrical?: boolean;
  /** The electrical head rides over the mechanical one, not under it, as on Siemens' Desiro City (700121, 700142). */
  electricalAbove?: boolean;
  /** A coiled spring across one side of the recess, from its wall to the coupler's head (a Desiro City's): on the viewer's left or right, facing the front. */
  coil?: 'left' | 'right';
  /** The coil hanging from the recess's roof down to the head's side rather than across at its height (717023). */
  coilUpright?: boolean;
  /** The electrical head's case where it isn't dull grey (#505254): bare aluminium on 717023. */
  caseColour?: string;
};

// A silver electrical box over the head, as on 331003 and 385018.
const boxOnTop: Gear = { electricalAbove: true, head: { ribbed: true } };
// Voyagers and Meridians carry theirs on top under a yellow cover: 222015 and 222104 (classes/222/refs), 220023, 221142.
// 222015's mouth is round and its cone grey, unlike other Dellners'.
const voyager: Gear = {
  coupler: 'dellner',
  electricalAbove: true,
  head: { squareCup: false, coneColour: '#5A5E64', coneRoughness: 0.4, box: { width: 0.4, height: 0.12, colour: '#D9A21C', base: '#B98A18' } },
};

const each = (codes: string, gear: Gear): Record<string, Gear> => Object.fromEntries(codes.split(' ').map((code) => [code, gear]));

/**
 * Which classes run on which type. Inside frames: Bombardier's FLEXX Eco
 * (172, the Voyager's B5005 before it, every Aventra) and Siemens' SF7000;
 * the 221 tilted, on outside frames. Couplers as each class carries on its
 * cab end; a long nose shows none. Diesels have their engines under the
 * floor, as the bi-mode Hitachis do (a FLIRT's are in a car of their own); third-rail units their shoes.
 */
const TYPES: Record<string, Gear> = {
  ...each('150 153 155 156 158 159 165 166 168 170', { coupler: 'bsi', under: 'diesel' }),
  ...each('171', { coupler: 'dellner', under: 'diesel' }),
  ...each('MF IC2', { coupler: 'gf', couplerColour: '#3A3B3D', under: 'diesel', unguarded: true }),
  ...each('EB', {}),
  ...each('ER', { coupler: 'gf', couplerColour: '#3A3B3D', unguarded: true }),
  ...each('X31K', { coupler: 'gf', couplerColour: '#3A3B3D', unguarded: true }),
  // SA's coupler is flat plates, drawn as face blocks in classes/SA/spec.json.
  ...each('SA SE', { coupler: 'none', unguarded: true }),
  // The coupler's cover is a darker red than the body's paint.
  ...each('LINT41', { coupler: 'scharfenberg', couplerColour: '#A5121E', under: 'diesel' }),
  ...each('MQ', { coupler: 'scharfenberg', couplerColour: '#2E2F31', under: 'diesel' }),
  ...each('172', { bogie: 'inside-frame', coupler: 'bsi', under: 'diesel' }),
  ...each('175 180 185 196 197', { coupler: 'scharfenberg', under: 'diesel' }),
  // Dellner's rounded-square mouth, as 195001 has, with the box on top as on 195016.
  ...each('195', { coupler: 'dellner', under: 'diesel', ...boxOnTop }),
  ...each('220 222', { ...voyager, bogie: 'inside-frame', under: 'diesel', skirts: true }),
  ...each('221', { ...voyager, under: 'diesel', skirts: true }),
  ...each('800 801 802 803 805 807 810', { skirts: true }),
  ...each('390', { skirts: true }),
  ...each('43 67 68 73', { under: 'diesel' }),
  ...each('57', { bogie: 'three-axle', under: 'diesel' }),
  ...each('92', { bogie: 'three-axle' }),
  ...each('318 319 320', { coupler: 'tightlock' }),
  ...each('455 456 465 466 507 508', { coupler: 'tightlock', shoes: true }),
  ...each('769', { coupler: 'tightlock', under: 'diesel' }),
  ...each('323', { coupler: 'tightlock' }),
  ...each('333', { coupler: 'scharfenberg', skirts: true }),
  ...each('334', { coupler: 'scharfenberg' }),
  ...each('350 360 379 380', { coupler: 'dellner' }),
  ...each('385', { coupler: 'dellner', ...boxOnTop }),
  // A knuckle, not the Electrostars' cone and cup: 357012 at Barking and 357024 at Fenchurch Street (classes/357/refs).
  ...each('357', { coupler: 'tightlock' }),
  ...each('375 376 377 378 387', { coupler: 'dellner', shoes: true }),
  ...each('444 450 458', { coupler: 'dellner', shoes: true }),
  // 331003's electrical box carries Dellner's mark.
  ...each('331', { coupler: 'dellner', ...boxOnTop }),
  ...each('397', { coupler: 'scharfenberg' }),
  // The 345's photos (345041, 345042, 345049) show no electrical head under the coupler.
  ...each('345', { bogie: 'inside-frame', coupler: 'dellner', electrical: false }),
  ...each('710 720 730', { bogie: 'inside-frame', coupler: 'dellner' }),
  // The only class whose photographs (701042) show a Dellner plate's side fittings and lower lug.
  ...each('701', { bogie: 'inside-frame', coupler: 'dellner', shoes: true, head: { fitting: true, tab: 0.035, lever: 'bare' } }),
  ...each('700', { bogie: 'inside-frame', coupler: 'dellner', shoes: true, electricalAbove: true, coil: 'left', couplerColour: '#3C3C3A' }),
  ...each('707', { bogie: 'inside-frame', coupler: 'dellner', shoes: true }),
  ...each('717', { bogie: 'inside-frame', coupler: 'dellner', shoes: true, electricalAbove: true, coil: 'right', coilUpright: true, caseColour: '#A9ABA6', couplerColour: '#5A5650' }),
  ...each('484', { shoes: true }),
  ...each('230', { under: 'diesel' }),
  ...each('395', { skirts: true, shoes: true }),
  ...each('231 745 755 756', { coupler: 'scharfenberg' }),
  ...each('777', { coupler: 'scharfenberg', shoes: true }),
};

export const GEAR: Record<string, Gear> = Object.fromEntries(
  [...new Set([...Object.keys(TYPES), ...Object.keys(SHAPES)])].map((code) => [code, { ...TYPES[code], ...(SHAPES[code] ? { shape: SHAPES[code] } : {}) }]),
);
