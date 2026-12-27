// A class whose shape the car pipeline can't draw, a steam locomotive say, brings a builder of its own:
// classes/<code>/own.json names it and gives the few numbers the studio needs. Its trains are rendered only
// when asked for by --only, so nothing fleet-wide sees them.

import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const root = join(import.meta.dir, '..', 'classes');

export type Own = { classCode: string; operator: string; key: string };

export function ownTrain(key: string): Own | undefined {
  const [classCode, operator] = key.split('-');
  const path = join(root, classCode ?? '', 'own.json');
  if (!operator || !existsSync(path)) return;
  const { operators } = JSON.parse(readFileSync(path, 'utf8')) as { operators: string[] };
  return operators.includes(operator) ? { classCode, operator, key } : undefined;
}

export function prepareOwn({ classCode }: Own, dir: string): void {
  const own = JSON.parse(readFileSync(join(root, classCode, 'own.json'), 'utf8')) as {
    builder: string;
    length: number;
    width: number;
    heights: Record<string, number | number[]>;
    lightness: number;
    body?: string[];
  };
  // What the studio and the materials read of a car train, where there's none.
  const scene = {
    builder: join(root, classCode, own.builder),
    heights: own.heights,
    width: own.width,
    lightness: own.lightness,
    body: own.body ?? ['body'],
    extent: [0, own.length],
    cars: [{ x0: 0, length: own.length, squeeze: 1, mesh: 'body' }],
    noseLength: 0,
    colours: { under: '#2A2A2A', glass: '#141A1E' },
    textures: {},
    bogieSets: [],
    features: { halfWidth: [], nose: { y0: 0, ny: 2, step: 1 }, face: {}, glazing: '' },
  };
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'scene.json'), JSON.stringify(scene, null, 1));
}

/** A class's first train, if it brings a builder of its own. */
export function firstOwn(classCode: string): string | undefined {
  const path = join(root, classCode, 'own.json');
  if (!existsSync(path)) return;
  const { operators } = JSON.parse(readFileSync(path, 'utf8')) as { operators: string[] };
  return `${classCode}-${operators[0]}`;
}

/** What an own train's renders are made from, to tell when they're stale. */
export function ownInputs({ classCode }: Own): string {
  const hash = createHash('sha256');
  const dir = join(root, classCode);
  for (const file of [...new Bun.Glob('*.{py,json}').scanSync(dir)].sort()) hash.update(file).update(readFileSync(join(dir, file)));
  return hash.digest('hex');
}
