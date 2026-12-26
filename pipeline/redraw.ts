import { createHash } from 'node:crypto';
import { copyFileSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { isDeepStrictEqual } from 'node:util';

import type { ClassArt, Livery } from '../model/types';
import { placeBranding } from './branding';
import { defaultForm } from './shell';

// Whether a kept scene (render-all --quick) can stand in for a full build, and
// what blender/redraw.py draws again in it. What prepare (scene.ts) makes a
// scene from is compared, not what it writes: painting the textures again
// would take most of the time the kept scene saves. blender/redraw.py refuses
// what only the scene can show.

export type Part = 'cab' | 'branding' | 'components';

type Json = Record<string, any>;

/** What a scene is built from, but for what's drawn again: a change to any of it needs a full build. */
export function builtFrom(art: ClassArt, livery: Livery, blender: string, env: Record<string, string | undefined>): Json {
  const code = createHash('sha256');
  const root = join(import.meta.dir, '..');
  // bun.lock for the version of resvg, which paints the textures.
  for (const pattern of ['pipeline/**/*', 'model/**/*', 'bun.lock']) {
    for (const file of [...new Bun.Glob(pattern).scanSync(root)].filter((f) => !f.endsWith('.test.ts') && !f.includes('__pycache__')).sort()) code.update(file).update(readFileSync(join(root, file)));
  }
  // How a picture is taken, not what's built.
  const render = ['TRAIN_SAMPLES', 'TRAIN_SUPERSAMPLE', 'TRAIN_VIEWS', 'TRAIN_CROP', 'TRAIN_KEEP', 'TRAIN_REDRAW', 'TRAIN_DEBUG'];
  const settings = Object.fromEntries(Object.entries(env).filter(([k, v]) => k.startsWith('TRAIN_') && !render.includes(k) && v !== undefined));
  const binary = statSync(blender);
  const copy = JSON.parse(JSON.stringify({ art, livery }, exact)) as { art: Json; livery: Json };
  delete copy.art.nose.face?.cabin;
  delete copy.art.cab?.components;
  delete copy.art.form?.front?.cabin;
  delete copy.livery.branding;
  delete copy.livery.numbers;
  return { code: code.digest('hex'), Blender: `${blender} ${binary.size} ${binary.mtimeMs}`, settings, ...copy };
}

// JSON drops a function and writes Infinity as null, so a change to either would go unseen.
function exact(key: string, value: unknown) {
  if (typeof value === 'function' || value instanceof Map || value instanceof Set || value instanceof RegExp) {
    throw new Error(`--quick can't tell whether \`${key}\` has changed: render this train without it`);
  }
  return typeof value === 'number' && !Number.isFinite(value) ? String(value) : value;
}

/** Where two of those differ, named a few keys deep. */
export function changed(was: Json, now: Json, depth = 3): string[] {
  return [...new Set([...Object.keys(was), ...Object.keys(now)])]
    .filter((k) => !isDeepStrictEqual(was[k], now[k]))
    .flatMap((k) => (depth > 1 && was[k]?.constructor === Object && now[k]?.constructor === Object ? changed(was[k], now[k], depth - 1).map((below) => `${k}.${below}`) : [k]));
}

const logos = (dir: string) => readdirSync(dir).filter((f) => f.startsWith('logo-')).sort().map((f) => [f, readFileSync(join(dir, f), 'utf8')]);

/** Writes into `dir` the kept scene.json with its cab and branding as they are now, and says which of them that changes. */
export function redrawn(kept: string, dir: string, art: ClassArt, livery: Livery): Part[] {
  mkdirSync(dir, { recursive: true });
  // The materials of a component drawn again are made from the textures, as in a build.
  for (const png of readdirSync(kept).filter((f) => f.endsWith('.png'))) copyFileSync(join(kept, png), join(dir, png));
  const scene = JSON.parse(readFileSync(join(kept, 'scene.json'), 'utf8')) as Json;
  const was = { components: scene.components, cab: scene.features.face.cabin, branding: [scene.branding, logos(kept)] };
  const cabin = (art.nose.face ?? art.form?.front)?.cabin;
  if (cabin) scene.features.face.cabin = cabin;
  else delete scene.features.face.cabin;
  if (art.cab.components) scene.components = art.cab.components;
  else delete scene.components;
  scene.branding = placeBranding(art, art.form ?? defaultForm, livery, dir);
  writeFileSync(join(dir, 'scene.json'), JSON.stringify(scene, null, 1));
  const now = JSON.parse(JSON.stringify({ components: art.cab.components, cab: cabin, branding: [scene.branding, logos(dir)] }));
  return (['cab', 'branding', 'components'] as const).filter((part) => !isDeepStrictEqual(was[part], now[part]));
}
