// The shapes on a train's front that its scene only paints, as [across, y]
// outlines, for bundle.py check: bun scripts/accuracy/outlines.ts <train> <out.json>

import { writeFileSync } from 'node:fs';

import { frontShape, RADIUS } from '../../pipeline/outline';
import { defaultForm, noseHalfWidth } from '../../pipeline/shell';
import { artFor, combinations } from '../../resolve';

const [key, out] = process.argv.slice(2);
const train = combinations().find((c) => c.key === key);
if (!train || !out) {
  console.error(`usage: bun scripts/accuracy/outlines.ts <train> <out.json> (no train ${key})`);
  process.exit(2);
}
const { art } = artFor(train.classCode, train.operator);
const halfWidth = noseHalfWidth(art, art.form ?? defaultForm);
const across = (y: number) => halfWidth(Math.min(y, art.heights.cantrail));
const face = art.nose.face;
writeFileSync(out, JSON.stringify({
  dark: (face?.dark ?? []).map((p) => frontShape(p, across, RADIUS.window, 'face dark', true)),
  paint: (face?.shapes ?? []).map((s) => frontShape(s.pts, across, s.radius ?? RADIUS.window, 'painted area', true)),
}));
