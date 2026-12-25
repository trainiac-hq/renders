import { expect, test } from 'bun:test';

import type { Pt } from '../model/types';
import { checkSeams } from './frontface';
import { findings, type Poly } from './outline';

// A flat face 2.6 m across, drawn in metres (u is z here), from 0.4 to 3.6 m up: a windscreen, a lamp
// each side, a grille, and a seam down the middle from the screen to the face's foot, and one across.
const half = () => 1.3;
const box = (z0: number, y0: number, z1: number, y1: number): [number, number][] => [[z0, y0], [z1, y0], [z1, y1], [z0, y1]];
const face = {
  screens: [box(-1.0, 2.2, 1.0, 3.2)],
  lamps: [box(-1.1, 1.3, -0.7, 1.6), box(0.7, 1.3, 1.1, 1.6)],
  grilles: [box(-0.3, 1.8, 0.3, 2.0)],
  gangway: null,
  number: null,
  recesses: [],
};
const view = (lines: Pt[][]) => ({ lines, panel: box(-1.3, 0.4, 1.3, 2.1), bottom: 0.4 });
const middle: Pt[] = [[0, 1.8], [0, 0.4]];
const across: Pt[] = [[-1.3, 1.0], [1.3, 1.0]];

function look(lines: Pt[][]) {
  findings.length = 0;
  process.env.TRAIN_STRICT = '0';
  checkSeams(view(lines), face, (pts) => pts as unknown as Poly, half, 3.6);
  return findings.find((f) => f.check === 'front seams')!;
}

test('seams: good ones pass', () => {
  expect(look([middle, across]).ok).toBe(true);
  // One that goes all the way round, as a hatch's.
  expect(look([[[-0.2, 0.6], [0.2, 0.6], [0.2, 0.9], [-0.2, 0.9], [-0.2, 0.6]]]).ok).toBe(true);
});

test('seams: a line over the lights is caught (Ali: "this black horizontal line goes OVER the lights")', () => {
  const r = look([[[-1.3, 1.45], [1.3, 1.45]]]);
  expect(r.ok).toBe(false);
  expect(r.detail).toContain('crosses lamp housing');
});

test('seams: a line through a windscreen or a grille is caught', () => {
  expect(look([[[0.5, 2.1], [0.5, 3.4]]]).detail).toContain('crosses windscreen');
  expect(look([[[0, 1.7], [0, 2.1]]]).detail).toContain('crosses grille');
});

test('seams: a line that stops in the middle of a panel is caught', () => {
  const r = look([[[0, 1.8], [0, 0.9]]]);
  expect(r.ok).toBe(false);
  expect(r.detail).toContain('ends at 0.00, 0.90 m');
  // Stopping 1.5 cm short of the line it should meet is close enough, and 5 cm is not.
  expect(look([middle, [[-1.3, 1.0], [-0.015, 1.0]]]).ok).toBe(true);
  expect(look([middle, [[-1.3, 1.0], [-0.05, 1.0]]]).ok).toBe(false);
});

test('seams: a line that ends at the edge of a lamp, or of the face, passes', () => {
  expect(look([[[-0.7, 1.45], [0.7, 1.45]]]).ok).toBe(true);
  expect(look([[[1.1, 1.45], [1.3, 1.45]]]).ok).toBe(true);
});
