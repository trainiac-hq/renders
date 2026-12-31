import { writeFileSync } from 'node:fs';
import { join } from 'node:path';

import { forBlender, mark } from '../liveries/marks';
import type { Branding, ClassArt, Form, Lettering, Livery } from '../model/types';
import { flatStart, sideFeatures } from './bodyside';
import { bodyside, carIndex, carsOf } from './layout';
import { findings } from './outline';
import { noseHalfWidth } from './shell';

// Logos and wordmarks: vector artwork (logos/*.svg, and the marks
// liveries/marks.ts makes of them) laid on the train where the real one carries it, at its measured size.
// Blender builds each from the SVG's curves (blender/branding.py), so it
// is as sharp in a close-up as in a thumbnail. Here they are placed in
// the train's coordinates and checked: the artwork exists, and on a side
// it lies on the flat of the bodyside, clear of the nose's corner, the car
// ends, and every door and window (paint can't go over glass or a door's
// gap).

/** Where Blender lays one piece of branding. */
export type BrandingPlace = {
  /** The SVG, in the scene's directory; or lettering to set instead. */
  file: string | null;
  text?: string;
  slant?: number;
  on: 'side' | 'front' | 'flank';
  /** Its centre: [x along the train, y up] on a side; [z across, y up] on the front. */
  at: [number, number];
  height: number;
  rotate: number;
  color: string | null;
  sides: ('near' | 'far')[];
  far: 'reads' | 'mirrored';
  /** How far in from the bodyside it's laid: a label on a window's glass. */
  sink?: number;
  /** On a door's leaf, how far in from the side that stands. */
  inset?: number;
  leaf?: boolean;
  /** On a sign of its own, how far out from the centre line its face is. */
  sign?: number;
  /** On the front, how far behind the glass or skin it stands. */
  behind?: number;
  views?: string[];
  notViews?: string[];
};

/** The artwork's width over its height, from its viewBox (or width and height). */
export function aspect(svg: string): number {
  const box = svg.match(/viewBox="\s*([-\d.e]+)[\s,]+([-\d.e]+)[\s,]+([-\d.e]+)[\s,]+([-\d.e]+)\s*"/);
  if (box) return Number(box[3]) / Number(box[4]);
  const w = svg.match(/<svg[^>]*\swidth="([\d.]+)/);
  const h = svg.match(/<svg[^>]*\sheight="([\d.]+)/);
  if (w && h) return Number(w[1]) / Number(h[1]);
  throw new Error('branding: the artwork has neither a viewBox nor a width and height');
}

/** The corners of a piece of branding's box as placed, turned by its rotation. */
function corners(cx: number, cy: number, w: number, h: number, degrees: number): [number, number][] {
  const t = (degrees * Math.PI) / 180;
  const [c, s] = [Math.cos(t), Math.sin(t)];
  return [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]].map(([x, y]) => [cx + x * c - y * s, cy + x * s + y * c]);
}

/** How wide lettering comes out, for its height: figures, and the space between two groups of them. */
const letteringWidth = (text: string, height: number) => [...text].reduce((w, c) => w + (c === ' ' ? 0.4 : 0.87), 0) * height;

/** One piece's artwork: its SVG written into `dir`, or the lettering to set; null where there is none of its name. */
function artworkOf(item: Branding | Lettering, k: number, dir: string): { name: string; w: number; what: Pick<BrandingPlace, 'file' | 'text' | 'slant'> } | null {
  if ('text' in item) return { name: `"${item.text}"`, w: letteringWidth(item.text, item.height), what: { file: null, text: item.text, slant: item.slant ?? 0 } };
  const svg = mark(item.logo);
  if (svg === null) return null;
  const file = `logo-${k}-${item.logo}.svg`;
  writeFileSync(join(dir, file), forBlender(svg));
  return { name: `${item.logo} (${k})`, w: item.height * aspect(svg), what: { file } };
}

/**
 * The livery's branding placed on this class, its SVGs written into `dir`.
 * Throws (and records a finding) for a missing artwork or one that leaves
 * the flat bodyside or overlaps a door or window.
 */
export function placeBranding(art: ClassArt, form: Form, livery: Livery, dir: string): BrandingPlace[] {
  const items: (Branding | Lettering)[] = [...(livery.branding ?? []), ...(livery.numbers ?? [])];
  if (!items.length) return [];
  const cars = carsOf(art);
  const start = flatStart(art, form);
  const features = sideFeatures(art);
  const layout = bodyside(art);
  const halfWidth = noseHalfWidth(art, form);
  const h = art.heights;
  const bad: string[] = [];
  const out: BrandingPlace[] = [];
  items.forEach((item, k) => {
    const found = artworkOf(item, k, dir);
    if (!found) {
      bad.push(`${(item as Branding).logo} (${k}): no logos/${(item as Branding).logo}.svg`);
      return;
    }
    const b: Omit<Branding, 'logo'> = item;
    const { name, w } = found;
    const what = { ...found.what, views: b.views, notViews: b.notViews };
    const on = b.on ?? 'side';
    const rotate = b.rotate ?? 0;
    if (on !== 'front' && !cars[carIndex(b.car)]) {
      bad.push(`${name}: there's no car ${b.car}`);
      return;
    }
    if (on === 'flank') {
      // On the nose's curve, ahead of the flat side: between skirt and cantrail.
      const [, x0] = cars[carIndex(b.car)];
      const [cx, cy] = [x0 + b.at[0], b.at[1]];
      const box = corners(cx, cy, w, b.height, rotate);
      const ys = box.map((p) => p[1]);
      if (Math.min(...ys) < h.bottom - 0.3 || Math.max(...ys) > h.cantrail) bad.push(`${name} runs off the nose's flank`);
      const sides = b.sides === 'near' ? ['near'] : b.sides === 'far' ? ['far'] : ['near', 'far'];
      out.push({ ...what, on, at: [cx, cy], height: b.height, rotate, color: b.color ?? null, sides: sides as ('near' | 'far')[], far: b.far ?? 'reads' });
    } else if (on === 'door') {
      // On a passenger door: inside one leaf, clear of its window, as far in as the leaf stands.
      const [, x0] = cars[carIndex(b.car)];
      const box = corners(x0 + b.at[0], b.at[1], w, b.height, rotate);
      const [bx0, bx1] = [Math.min(...box.map((p) => p[0])), Math.max(...box.map((p) => p[0]))];
      const [by0, by1] = [Math.min(...box.map((p) => p[1])), Math.max(...box.map((p) => p[1]))];
      const door = layout.doors.find((d) => !d.cab && bx0 > d.x - d.w / 2 && bx1 < d.x + d.w / 2 && by0 > d.lo && by1 < d.hi && (d.leaves === 1 || bx1 < d.x || bx0 > d.x));
      if (!door) bad.push(`${name} isn't inside a door's leaf`);
      for (const f of features) {
        if (f.name.startsWith('window') && f.x0 < bx1 && f.x1 > bx0 && f.y0 < by1 && f.y1 > by0) bad.push(`${name} overlaps the ${f.name}`);
      }
      const sides = b.sides === 'near' ? ['near'] : b.sides === 'far' ? ['far'] : ['near', 'far'];
      out.push({ ...what, on: 'side', inset: door?.recess ?? 0, ...(door?.hung ? { leaf: true } : {}), at: [x0 + b.at[0], b.at[1]], height: b.height, rotate, color: b.color ?? null, sides: sides as ('near' | 'far')[], far: b.far ?? 'reads' });
    } else if (on === 'side' && b.sign !== undefined) {
      const [, x0] = cars[carIndex(b.car)];
      const sides = b.sides === 'near' ? ['near'] : b.sides === 'far' ? ['far'] : ['near', 'far'];
      out.push({ ...what, on, sign: b.sign, at: [x0 + b.at[0], b.at[1]], height: b.height, rotate, color: b.color ?? null, sides: sides as ('near' | 'far')[], far: b.far ?? 'reads' });
    } else if (on === 'side') {
      const lead = carIndex(b.car) === 0;
      const [{ length }, x0] = cars[carIndex(b.car)];
      const [cx, cy] = [x0 + b.at[0], b.at[1]];
      const box = corners(cx, cy, w, b.height, rotate);
      const xs = box.map((p) => p[0]);
      const ys = box.map((p) => p[1]);
      const [bx0, bx1, by0, by1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
      // On the flat: behind the nose's corner, before the ends' corners, between skirt and cantrail.
      if (lead) for (let i = 0; i <= 10; i++) {
        const y = by0 + ((by1 - by0) * i) / 10;
        if (bx0 < start(y)) bad.push(`${name} reaches ${((start(y) - bx0) * 1000).toFixed(0)} mm onto the nose's corner at ${y.toFixed(2)} m up`);
      }
      if (!lead && bx0 < x0 + 0.12) bad.push(`${name} reaches onto the next car's front corner`);
      if (bx1 > x0 + length - 0.12) bad.push(`${name} reaches onto the car's rear corner`);
      if (by0 < h.bottom || by1 > h.cantrail) bad.push(`${name} runs off the bodyside (${by0.toFixed(2)} to ${by1.toFixed(2)} m up; the side runs ${h.bottom} to ${h.cantrail})`);
      for (const f of features) {
        // A label on a window's glass, or on a door's.
        if (b.glass !== undefined && /^(window|door)/.test(f.name)) continue;
        if (f.x0 < bx1 && f.x1 > bx0 && f.y0 < by1 && f.y1 > by0) bad.push(`${name} overlaps the ${f.name}`);
      }
      const sides = b.sides === 'near' ? ['near'] : b.sides === 'far' ? ['far'] : ['near', 'far'];
      out.push({ ...what, on, at: [cx, cy], height: b.height, rotate, color: b.color ?? null, sides: sides as ('near' | 'far')[], far: b.far ?? 'reads', ...('glass' in b && b.glass !== undefined ? { sink: b.glass } : {}) });
    } else {
      const [u, y] = b.at;
      const hw = halfWidth(Math.min(y, h.cantrail));
      const z = (u - 0.5) * 2 * hw;
      const box = corners(z, y, w, b.height, rotate);
      if (box.some(([zz, yy]) => Math.abs(zz) > halfWidth(Math.min(yy, h.cantrail)) - 0.02)) bad.push(`${name} runs off the front's edge`);
      out.push({ ...what, on, at: [z, y], height: b.height, rotate, color: b.color ?? null, sides: ['near'], far: 'reads', ...(b.behind ? { behind: b.behind } : {}), ...(b.flat ? { flat: true } : {}) });
    }
  });
  findings.push({
    check: 'branding',
    name: 'logos and wordmarks placed',
    ok: bad.length === 0,
    detail: bad.length ? bad.join('; ') : `${out.length} placed, each on the flat bodyside clear of doors and windows, or on the front`,
  });
  if (bad.length && process.env.TRAIN_STRICT !== '0') throw new Error(`branding: ${bad.join('; ')}`);
  return out;
}
