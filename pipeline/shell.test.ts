import { expect, test } from 'bun:test';

import { artFor } from '../resolve';
import { defaultForm, roofAt, shell, thinnestFace } from './shell';

test('roofAt: full height away from wells, the well height in them, eased between', () => {
  const h = { bottom: 0.75, cantrail: 4.45, roof: 4.8, well: 4.52, window: [1.42, 2.2] as const };
  const wells = [[3.9, 6.3]] as const;
  expect(roofAt(h, wells, 2.0)).toBe(4.8);
  expect(roofAt(h, wells, 3.4)).toBe(4.8);
  expect(roofAt(h, wells, 5.0)).toBe(4.52);
  expect(roofAt(h, wells, 3.65)).toBeCloseTo(4.66, 6);
  expect(roofAt(h, wells, 6.55)).toBeCloseTo(4.66, 6);
  expect(roofAt({ ...h, well: undefined }, wells, 5.0)).toBe(4.8);
});

test('roofAt: a car with a line of its own follows it, smoothly and never past its points', () => {
  const h = { bottom: 1.05, cantrail: 3.06, roof: 3.5, window: [1.9, 2.5] as const };
  const crown = [[0, 3.5], [3, 3.5], [4, 3.64], [5, 3.64], [7, 3.27], [8, 3.64]] as const;
  expect(roofAt(h, [], 2, crown)).toBe(3.5);
  expect(roofAt(h, [], 4, crown)).toBeCloseTo(3.64, 6);
  expect(roofAt(h, [], 4.5, crown)).toBeCloseTo(3.64, 6);
  expect(roofAt(h, [], 7, crown)).toBeCloseTo(3.27, 6);
  expect(roofAt(h, [], 6.5, crown)).toBeGreaterThan(3.27);
});

test('thinnestFace: a face as wide as it looks, and nothing for one whose corners meet', () => {
  const square = [0, 0, 0, 2, 0, 0, 2, 1, 0, 0, 1, 0];
  expect(thinnestFace({ vertices: square, quads: [0, 1, 2, 3], tris: [] }).width).toBeCloseTo(1, 6);
  expect(thinnestFace({ vertices: square, quads: [], tris: [0, 1, 2] }).width).toBeCloseTo(1 / Math.hypot(2, 1), 6);
  expect(thinnestFace({ vertices: [...square, 2, 0, 0, 0, 0, 0], quads: [0, 1, 2, 3, 0, 1, 4, 5], tris: [] }).width).toBe(0);
});

test.each([['800', 'GW'], ['43', 'GW'], ['380', 'SR'], ['185', 'TP'], ['195', 'NT']])('shell: every face of a %s has an area', (code, operator) => {
  const { art } = artFor(code, operator);
  for (const [car, nose] of [[art.cab, true], [art.next, false]] as const) {
    const mesh = shell(art, art.form ?? defaultForm, { x0: 0, length: car.length, nose, wells: car.wells, crown: car.crown }, art.cab.bogies[0] - 2);
    expect(thinnestFace(mesh).width).toBeGreaterThan(2e-5);
  }
});
