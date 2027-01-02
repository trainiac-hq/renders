// Whether a finished hero or plate is overexposed: how much of the train has
// gone to white, and whether any white paint has burnt out in one flat patch,
// like a white nose that has lost its shading. Rendering checks every view it
// makes; on its own it checks the PNGs in a folder, rendered/ by default:
//
//   bun validate/exposure.ts [dir]

import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { decodePng } from '../pipeline/png';

type Finding = { check: string; name: string; ok: boolean; detail: string };

/** A pixel at or over this in all three channels has gone to white. */
const WHITE = 250;
/** At most this share of the train's pixels gone to white. Of the renders live on 2 January 2027 nearly all were under
 * 0.1% and one 387 was 0.9%, while the 139, whose white roof had burnt out flat, was 3%. */
const CLIPPED = 0.01;
/** At most this share of the train's pixels in one joined patch of white. Of the same renders nearly all were under
 * 0.03%, the 387's white doors were 0.7% and the 139's roof 2.6%. */
const PATCH = 0.003;

export function exposure(path: string): Finding[] {
  const { width, height, rgba } = decodePng(readFileSync(path));
  const white = new Uint8Array(width * height);
  let [train, clipped] = [0, 0];
  for (let i = 0; i < width * height; i++) {
    const a = rgba[i * 4 + 3];
    if (a === 0) continue;
    train++;
    if (Math.min(rgba[i * 4], rgba[i * 4 + 1], rgba[i * 4 + 2]) < WHITE) continue;
    clipped++;
    // A patch is of solid pixels only: a white edge against the background is not paint that has lost its shading.
    if (a > 250) white[i] = 1;
  }
  let patch = 0;
  const stack: number[] = [];
  for (let start = 0; start < white.length; start++) {
    if (white[start] !== 1) continue;
    let size = 0;
    white[start] = 2;
    stack.push(start);
    for (let p = stack.pop(); p !== undefined; p = stack.pop()) {
      size++;
      const x = p % width;
      for (const q of [x > 0 ? p - 1 : -1, x < width - 1 ? p + 1 : -1, p - width, p + width]) {
        if (q >= 0 && q < white.length && white[q] === 1) {
          white[q] = 2;
          stack.push(q);
        }
      }
    }
    patch = Math.max(patch, size);
  }
  const share = clipped / Math.max(1, train);
  const flat = patch / Math.max(1, train);
  const percent = (v: number) => `${(v * 100).toFixed(2)}%`;
  return [
    { check: 'exposure', name: 'nothing burns out', ok: share <= CLIPPED, detail: `${percent(share)} of the train is white (limit ${percent(CLIPPED)})` },
    { check: 'exposure', name: 'white paint keeps its shading', ok: flat <= PATCH, detail: `its largest patch of white is ${percent(flat)} of the train, ${patch} px (limit ${percent(PATCH)})` },
  ];
}

if (import.meta.main) {
  const dir = process.argv[2] ?? join(import.meta.dir, '..', 'rendered');
  const views = readdirSync(dir)
    .filter((f) => /-(hero|plate)\.png$/.test(f))
    .sort();
  let failed = 0;
  for (const file of views) {
    const bad = exposure(join(dir, file)).filter((f) => !f.ok);
    failed += bad.length;
    for (const f of bad) console.log(`${file}: FAILED ${f.check}: ${f.name}: ${f.detail}`);
  }
  console.log(`exposure: ${views.length} views, ${failed} failed`);
  process.exit(failed ? 1 : 0);
}
