// The measured bogies: 48.
import b323 from './bogies/323.json';
import b333 from './bogies/333.json';
import b57 from './bogies/57.json';
import b67 from './bogies/67.json';
import b68 from './bogies/68.json';
import b73 from './bogies/73.json';
import b91 from './bogies/91.json';
import b92 from './bogies/92.json';
import at200 from './bogies/at200.json';
import at300 from './bogies/at300.json';
import bart from './bogies/bart.json';
import b5005 from './bogies/b5005.json';
import bp10 from './bogies/bp10.json';
import bt10Sleeper from './bogies/bt10-sleeper.json';
import bt10 from './bogies/bt10.json';
import bt13NoShoes from './bogies/bt13-no-shoes.json';
import bt13 from './bogies/bt13.json';
import bt38 from './bogies/bt38.json';
import bt41 from './bogies/bt41.json';
import cable from './bogies/cable.json';
import caf from './bogies/caf.json';
import calcar from './bogies/calcar.json';
import superliner from './bogies/superliner.json';
import civity from './bogies/civity.json';
import coradia from './bogies/coradia.json';
import d78484 from './bogies/d78-484.json';
import d78 from './bogies/d78.json';
import flexxEco701 from './bogies/flexx-eco-701.json';
import flexxEco from './bogies/flexx-eco.json';
import flexx from './bogies/flexx.json';
import flirtWales from './bogies/flirt-wales.json';
import flirt from './bogies/flirt.json';
import juniper458 from './bogies/juniper-458.json';
import juniper from './bogies/juniper.json';
import kiss from './bogies/kiss.json';
import lrv4 from './bogies/lrv4.json';
import networker from './bogies/networker.json';
import nyctChevron from './bogies/nyct-chevron.json';
import nyctEqualizer from './bogies/nyct-equalizer.json';
import nyct from './bogies/nyct.json';
import p323 from './bogies/p3-23.json';
import p325378 from './bogies/p3-25-378.json';
import p325NoYaw from './bogies/p3-25-no-yaw.json';
import p325 from './bogies/p3-25.json';
import p4 from './bogies/p4.json';
import pendolino from './bogies/pendolino.json';
import sf5000 from './bogies/sf5000.json';
import sf7000 from './bogies/sf7000.json';
import turbo from './bogies/turbo.json';
import voyagerTilt from './bogies/voyager-tilt.json';
// (end)

/**
 * Bogies with outside frames, as measured on photographs: x from the
 * bogie's middle (towards the train's rear), y up from the rail, z out from
 * the centre line. Each is for the wheelbase and wheels it was measured on;
 * a class with others has it drawn out to them.
 * pipeline/blender/gear.py (`measured`) builds them.
 */
export type BogieShape = {
  wheelbase: number;
  wheel: number;
  /** Where its axles are, where they aren't one at either end of the wheelbase. */
  axles?: number[];
  /** How far apart its rails are, where that isn't 1.435 m. */
  gauge?: number;
  /** The side frame's outer face: the half behind the middle, from the middle of its top round its end to the middle of its foot; or all of it, where `whole`. */
  frame: (readonly [number, number])[];
  whole?: boolean;
  frameZ?: readonly [number, number];
  /** Round each axle, x from the axle's own middle; `cover` is the radius of its round cover, which stands out to `coverZ`. */
  axlebox?: { outline: (readonly [number, number])[]; z?: readonly [number, number]; cover?: number; coverZ?: number; color?: string };
  /** Given behind the middle, the one ahead of it mirrored: coil springs, blocks of rubber, layers of rubber and steel, the air springs under the body. */
  springs?: { kind: 'coil' | 'rubber' | 'chevron' | 'air'; x: number; lo: number; hi: number; r: number; z?: number; color?: string }[];
  /** Rods, one in a thicker sleeve: `both` mirrors one to the other half. */
  dampers?: { from: readonly [number, number]; to: readonly [number, number]; r: number; z: number; both?: boolean; color?: string }[];
  boxes?: { x0: number; x1: number; y0: number; y1: number; z0: number; z1: number; both?: boolean; color?: string }[];
  /** Painted spots on the frame's face, the same at both ends. */
  spots?: { x: number; y: number; r: number; z: number; color: string }[];
  /** The beam that carries the third rail's shoes, on the classes that have them: how far it runs each way, how high it is, how far out, where the shoe stands on it. */
  beam?: { to: number; lo: number; hi: number; z: number; shoe: number; color?: string };
  /** Its collector shoes are among its boxes: no beam is drawn for them. */
  ownShoes?: boolean;
  /** A brake disc on each wheel's outer face, a ring between two radii, and what covers the hub inside it. */
  disc?: { inner: number; outer: number; color: string; hub?: string };
  /** The frame's colour as it looks, and how much more brake dust lies on it. */
  color?: string;
  dirt?: number;
};

/** Each with the classes that run on it and what it was measured from. */
const MEASURED = [b323, b333, b57, b67, b68, b73, b91, b92, at200, at300, bart, b5005, bp10, bt10Sleeper, bt10, bt13NoShoes, bt13, bt38, bt41, cable, caf, calcar, civity, coradia, d78484, d78, flexxEco701, flexxEco, flexx, flirtWales, flirt, juniper458, juniper, kiss, lrv4, networker, nyctChevron, nyctEqualizer, nyct, p323, p325378, p325NoYaw, p325, p4, pendolino, sf5000, sf7000, superliner, turbo, voyagerTilt] as unknown as (BogieShape & { classes: string[]; trace: string })[];

const byClass = (pick: (code: string) => string | null): Record<string, BogieShape> =>
  Object.fromEntries(
    MEASURED.flatMap(({ classes, trace: _trace, ...shape }) =>
      classes.flatMap((of): [string, BogieShape][] => {
        const code = pick(of);
        return code ? [[code, shape]] : [];
      }),
    ),
  );

/** A class's bogie as measured, for those that have one. */
export const SHAPES = byClass((of) => (of.endsWith(' next') ? null : of));

/** The bogie of the coach behind a locomotive, by the locomotive's class ("43 next"). */
export const COACH_SHAPES = byClass((of) => (of.endsWith(' next') ? of.slice(0, -' next'.length) : null));
