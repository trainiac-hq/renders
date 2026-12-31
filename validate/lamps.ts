// Which way each front's lamps face, off straight ahead, worst first. The glass over them follows the skin, so isn't judged.
//
//   bun validate/lamps.ts [--only 800,390] [--limit 10]
//
// Worked from the drawing and body.py's rules, not measured on a render or a photo. A round shape painted at
// a lamp's height, with no lamp modelled in it, is listed too, as a lamp that may be only paint on the skin.

import type { ClassArt, Form, Livery } from '../model/types';
import { features } from '../pipeline/scene';
import { defaultForm, noseField, noseHalfWidth } from '../pipeline/shell';
import { artFor, combinations } from '../resolve';

export const LIMIT = 10;
const WAYS = ['lampRake', 'lens', 'painted'] as const;

export type Lamp = { way: 'lampRake' | 'lens' | 'painted'; angle: number; y: number; z: number };

export function lampAngles(art: ClassArt, livery: Livery): { clusters: number; lamps: Lamp[] } {
  const form = art.form ?? defaultForm;
  const field = noseField(art, form);
  // How far the skin's square is from straight ahead, its slope taken over `e` either side.
  const lean = (y: number, z: number, e: number) => {
    const slope = (dy: number, dz: number) => {
      const [a, b, here] = [field(y - dy, z - dz), field(y + dy, z + dz), field(y, z)];
      if (a !== null && b !== null) return (b - a) / (2 * e);
      if (here !== null && a !== null) return (here - a) / e;
      return here !== null && b !== null ? (b - here) / e : 0;
    };
    return (Math.atan(Math.hypot(slope(e, 0), slope(0, e))) * 180) / Math.PI;
  };
  const { face } = features(art, form, livery);
  // Every lamp is built facing straight ahead (body.lamp) unless lampRake leans it.
  const lamps: Lamp[] = face.lampRake ? face.lampUnits.flat().map((u) => ({ way: 'lampRake', angle: lean(u.y, u.x, 0.7 * u.r), y: u.y, z: u.x })) : [];
  // body.lens_lamp turns what's behind each window square to the skin.
  for (const l of face.lenses ?? []) lamps.push({ way: 'lens', angle: lean(l.at[1], l.at[0], 0.01), y: l.at[1], z: l.at[0] });
  for (const { y, z } of paintedRounds(art, form)) {
    const near = face.lampUnits.flat();
    if (near.some((u) => Math.abs(u.y - y) < 0.08) && !near.some((u) => Math.hypot(u.x - z, u.y - y) < 0.06)) lamps.push({ way: 'painted', angle: lean(y, z, 0.01), y, z });
  }
  return { clusters: face.lamps.length, lamps };
}

/** Round shapes of a lamp's size painted out to the side of the front. */
function paintedRounds(art: ClassArt, form: Form): { y: number; z: number }[] {
  const halfWidth = noseHalfWidth(art, form);
  return ((art.nose.face ?? form.front)?.shapes ?? []).flatMap(({ pts }) => {
    // Drawn on the front, u across it and y up.
    if (pts.length < 8 || pts.some(([u]) => u < -0.1 || u > 1.1)) return [];
    const at = pts.map(([u, y]) => [(u - 0.5) * 2 * halfWidth(Math.min(y, art.heights.cantrail)), y] as const);
    const [zs, ys] = [at.map((p) => p[0]), at.map((p) => p[1])];
    const [w, h] = [Math.max(...zs) - Math.min(...zs), Math.max(...ys) - Math.min(...ys)];
    const [z, y] = [zs.reduce((a, b) => a + b, 0) / at.length, ys.reduce((a, b) => a + b, 0) / at.length];
    const radii = at.map((p) => Math.hypot(p[0] - z, p[1] - y));
    const lampSized = Math.min(w, h) >= 0.08 && Math.max(w, h) <= 0.3 && Math.abs(z) >= 0.3;
    return lampSized && Math.min(...radii) >= 0.8 * Math.max(...radii) ? [{ y, z }] : [];
  });
}

export function worst(lamps: Lamp[], way: Lamp['way']): Lamp | undefined {
  return lamps.filter((l) => l.way === way).sort((a, b) => b.angle - a.angle)[0];
}

/** What a class sets itself that turns its lamps with the skin: warnings for validate, which fail nothing. */
export function lampNotes(art: ClassArt, livery: Livery): { ok: true; check: string; name: string; detail: string }[] {
  const front = art.nose.face ?? (art.form ?? defaultForm).front;
  // Working the features out again takes a second a train, so only where there's something to find.
  if (!front?.lampRake && !front?.lenses && !paintedRounds(art, art.form ?? defaultForm).length) return [];
  const { lamps } = lampAngles(art, livery);
  return WAYS.flatMap((way) => {
    const l = worst(lamps, way);
    if (!l || l.angle <= LIMIT) return [];
    const says = {
      lampRake: 'Face.lampRake lays it along the skin: right only if photos show it lean',
      lens: 'Face.lenses turns it square to the skin: right only if photos show it lean',
      painted: 'a round painted shape with no lamp in it: if it is a lamp, model it facing ahead',
    }[way];
    return [{ ok: true as const, check: 'lamps face forward', name: `lamp at ${l.y.toFixed(2)} m up, ${Math.abs(l.z).toFixed(2)} m out`, detail: `${l.angle.toFixed(0)}° off straight ahead (${says})` }];
  });
}

if (import.meta.main) {
  const flag = (name: string) => (process.argv.includes(`--${name}`) ? process.argv[process.argv.indexOf(`--${name}`) + 1] : undefined);
  const only = flag('only')?.split(',');
  const limit = Number(flag('limit') ?? LIMIT);
  // One line per distinct answer: most of a class's operators share a front.
  const found = new Map<string, { angle: number; keys: string[] }>();
  const none: string[] = [];
  for (const { classCode, operator, key } of combinations()) {
    if (only && !(classCode && only.includes(classCode))) continue;
    try {
      const { art, livery } = artFor(classCode, operator);
      const { clusters, lamps } = lampAngles(art, livery);
      if (!clusters && !lamps.length) none.push(key);
      for (const way of WAYS) {
        const l = worst(lamps, way);
        if (!l || l.angle <= limit) continue;
        const what = `${classCode ?? 'generic'}\t${way}\t${l.angle.toFixed(0)}`;
        const entry = found.get(what) ?? { angle: l.angle, keys: [] };
        entry.keys.push(key);
        found.set(what, entry);
      }
    } catch (e) {
      console.error(`${key}: ${(e as Error).message}`);
    }
  }
  for (const [what, { keys }] of [...found].sort((a, b) => b[1].angle - a[1].angle)) console.log(`${what}\t${keys.join(' ')}`);
  console.log(`no modelled lamps (can't tell): ${none.join(' ') || 'none'}`);
}
