import { expect, test } from 'bun:test';

import { compare, type Dump, type P } from './compare';

const gap = (pts: P[]): Dump => ({ lines: [{ view: 'front', group: 'gap', closed: false, pts }], areas: [], lettering: [] });
const checks = (was: Dump, now: Dump) => new Set(compare(was, now).map((f) => f.check));

const arc = (cx: number, cy: number, r: number, from: number, to: number): P[] =>
  Array.from({ length: 21 }, (_, i) => {
    const t = ((from + ((to - from) * i) / 20) * Math.PI) / 180;
    return [cx + r * Math.cos(t), cy + r * Math.sin(t)];
  });

test('the same drawing with other points has not changed', () => {
  expect(compare(gap([[0, 1], [1, 1]]), gap([[0, 1], [0.3, 1], [1, 1]]))).toEqual([]);
});

test('a tight turn eased into a sweep has lost its corner', () => {
  const tight: P[] = [[0, 1], ...arc(0.55, 0.95, 0.05, 90, 0), [0.6, 0.4]];
  const sweep: P[] = [[0, 1], ...arc(0.2, 0.6, 0.4, 90, 0), [0.6, 0.4]];
  expect(checks(gap(tight), gap(sweep))).toContain('corner gone');
});

test('a straight that bows is reported', () => {
  expect(checks(gap([[0, 1], [0.5, 1]]), gap([[0, 1], [0.25, 1.02], [0.5, 1]]))).toContain('straight bent');
});

test('lettering over the edge of its paint is reported, even if it always was', () => {
  const lettering: Dump = {
    lines: [],
    areas: [{ view: 'front', paint: 'panel', outer: [[0, 0], [1, 0], [1, 1], [0, 1]] }],
    lettering: [{ view: 'front', name: 'word', pts: [[0.5, 0.9], [0.5, 1.1]] }],
  };
  expect(compare(lettering, lettering).map((f) => [f.check, f.standing])).toEqual([['lettering across paints', true]]);
});
