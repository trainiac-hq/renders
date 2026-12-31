// One train's front drawing, side paint and lettering as flat outlines in
// metres, with no render. drift.ts copies this file into each version it
// compares and runs it there, so it may only use what long-standing code
// exports.
//
//   bun scripts/drift/dump.ts <train> <out.json>

import { writeFileSync } from 'node:fs';

import { Resvg } from '@resvg/resvg-js';

import { mark } from '../../liveries/marks';
import type { Pt } from '../../model/types';
import { aspect } from '../../pipeline/branding';
import { atlas, decals } from '../../pipeline/decals';
import { curvePolyline } from '../../pipeline/layout';
import { defaultForm, noseHalfWidth, noseOf } from '../../pipeline/shell';
import { artFor, combinations } from '../../resolve';

type P = [number, number];

const [key, out] = process.argv.slice(2);
const train = combinations().find((c) => c.key === key);
if (!train || !out) {
  console.error(`usage: bun scripts/drift/dump.ts <train> <out.json> (no train ${key})`);
  process.exit(2);
}
const { art, livery } = artFor(train.classCode, train.operator);
const form = art.form ?? defaultForm;
const { heights } = art;
const hw = noseHalfWidth(art, form);
const half = (y: number) => hw(Math.min(y, heights.cantrail));

const lines: { view: 'front' | 'side'; group: string; closed: boolean; pts: P[] }[] = [];
const areas: { view: 'front' | 'side'; paint: string; outer: P[]; inner?: P[] }[] = [];
const add = (view: 'front' | 'side', group: string, pts: P[], closed = true) => {
  if (pts.length > 1) lines.push({ view, group, closed, pts });
};
const curve = (pts: readonly Pt[], to: (p: P) => P): P[] => curvePolyline(pts as Pt[], 16, 'chordal').map((p) => to([p[0], p[1]]));

const nose = art.form?.front ? atlas(art, form) : null;
/** A point drawn head-on, [u across 0..1, y], on the flat view of the front. */
const fromFront = nose ? nose.fromFront : ([u, y]: P): P => [(u - 0.5) * 2 * half(y), y];

if (nose) {
  const laid = decals(art, form, livery)!;
  for (const a of laid.areas) {
    areas.push({ view: 'front', paint: a.material, outer: a.outer, inner: a.inner });
    // A seal's edge is the seal drawn twice.
    if (a.material !== 'sealedge') add('front', a.material.startsWith('paint:') ? 'paint' : a.material.split(':')[0], a.outer);
  }
  for (const hole of laid.holes) add('front', 'lamp recess', hole);
  for (const j of laid.joints) add('front', 'gap', j.line, j.closed);
  for (const lamp of art.form!.front!.lights ?? []) add('front', 'lamp', curve(lamp, fromFront));
} else if (art.nose.face) {
  const face = art.nose.face;
  const painted = (paint: string, group: string, pts: readonly Pt[]) => {
    const outline = curve(pts, fromFront);
    areas.push({ view: 'front', paint, outer: outline });
    add('front', group, outline);
  };
  if (face.panel) painted('panel', 'panel', face.panel);
  for (const s of face.shapes ?? []) painted(`paint:${s.color}`, 'paint', s.pts);
  for (const d of face.dark ?? []) painted('dark', 'dark', d);
  for (const s of face.screens) painted('glass', 'glass', s);
  for (const l of face.lines ?? []) add('front', 'gap', curve(l, fromFront), false);
}

const up = (f: number) => heights.bottom + f * (heights.cantrail - heights.bottom);
for (const s of livery.swooshes ?? []) {
  if (s.car && s.car !== 'cab') continue;
  const outline = curve(s.points, ([x, f]) => [x, up(f)]);
  areas.push({ view: 'side', paint: s.color, outer: outline });
  add('side', 'side paint', outline);
}
add('side', 'nose profile', art.nose.profile.map((p): P => [p[0], p[1]]), false);
for (const l of art.nose.lines ?? []) add('side', 'side seam', curve(l, (p) => p), false);

// Lettering, as points spread over its ink where it lies on each view.
const ink = (svg: string): P[] => {
  const { width, height, pixels } = new Resvg(svg, { fitTo: { mode: 'width', value: 240 } }).render();
  const found: P[] = [];
  for (let y = 0; y < height; y += 2) {
    for (let x = 0; x < width; x += 2) if (pixels[(y * width + x) * 4 + 3] > 128) found.push([x / width - 0.5, 0.5 - y / height]);
  }
  return found;
};
const solid: P[] = Array.from({ length: 400 }, (_, i): P => [(i % 40) / 39 - 0.5, Math.floor(i / 40) / 9 - 0.5]);
const lettering: { view: 'front' | 'side'; name: string; pts: P[] }[] = [];
for (const item of [...(livery.branding ?? []), ...(livery.numbers ?? [])]) {
  const b = item as { logo?: string; text?: string; on?: string; car?: unknown; at: P; height: number; rotate?: number; glass?: number; sign?: number };
  const view = b.on === 'front' ? 'front' : !b.on || b.on === 'side' ? 'side' : null;
  if (!view || (view === 'side' && ((b.car && b.car !== 'cab') || b.glass !== undefined || b.sign !== undefined))) continue;
  const svg = b.logo ? mark(b.logo) : null;
  if (b.logo && svg === null) continue;
  const w = svg ? b.height * aspect(svg) : b.text!.length * 0.87 * b.height;
  const turn = ((b.rotate ?? 0) * Math.PI) / 180;
  const centre: P = view === 'front' ? fromFront(b.at) : b.at;
  // On a raked front the artwork's height runs along the surface, which is longer than the rise.
  let slope = 1;
  if (view === 'front' && nose) {
    const n = noseOf(art, form);
    const front = (y: number) => n.P(y) + n.Q(y) * n.plan(0, y);
    slope = Math.hypot(1, (front(b.at[1] + 0.05) - front(b.at[1] - 0.05)) / 0.1);
  }
  const pts = (svg ? ink(svg) : solid).map(([u, v]): P => {
    const [x, y] = [u * w, v * b.height];
    return [centre[0] + x * Math.cos(turn) - y * Math.sin(turn), centre[1] + (x * Math.sin(turn) + y * Math.cos(turn)) / slope];
  });
  lettering.push({ view, name: b.logo ?? `"${b.text}"`, pts });
}

const colours = Object.fromEntries(Object.entries(livery).filter((e): e is [string, string] => typeof e[1] === 'string' && e[1].startsWith('#')));
writeFileSync(out, JSON.stringify({ lines, areas, lettering, colours }));
