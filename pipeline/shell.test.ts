import { expect, test } from 'bun:test';

import { roofAt } from './shell';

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
