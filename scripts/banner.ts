// Renders docs/banner.jpg, the picture at the top of the README: trains from every railway we render, side by side.
//
//   bun scripts/banner.ts [--out docs/banner.jpg] [--work out/banner] [--reuse] [--threads 4]
//
// Each train is built as train.py builds it for its own pictures, but saved as a .blend (TRAIN_BLEND) rather than
// rendered. scripts/banner.py then stands them all on one scene and renders that. --reuse keeps the .blend of a train
// that's already built, for another go at the scene alone. BANNER_SAMPLES and BANNER_SCALE set its quality and size.

import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';

import { combinations } from '../resolve';
import { prepareIsolated } from '../pipeline/isolated';

// Left to right. Picked so that each railway is there and no two look alike, from those whose renders look best. The
// first is seen nearly end on, so its side mirrors the sky: a silver one looks right there.
const TRAINS = ['M8-MNR', '345-XR', '43-GW', 'R211-NYCT', '390-VT', '710-LO', 'KISS-CT', '395-SE', '1973-LT', '800-GW', '802-TP', '700-TL', '800-GR', '195-NT'];

const BLENDER = process.env.BLENDER ?? '/Applications/Blender.app/Contents/MacOS/Blender';

function arg(name: string): string | undefined {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : undefined;
}

const root = join(import.meta.dir, '..');
const out = resolve(arg('out') ?? join(root, 'docs', 'banner.jpg'));
const work = resolve(arg('work') ?? join(root, 'out', 'banner'));
const reuse = process.argv.includes('--reuse');
const threads = arg('threads') ?? process.env.BLENDER_THREADS;

const known = new Set(combinations().map((c) => c.key));
const unknown = TRAINS.filter((t) => !known.has(t));
if (unknown.length) throw new Error(`no such trains: ${unknown.join(', ')}`);

/** Blender, headless, on a script of ours, with its output in <log>. */
function blender(script: string, args: string[], env: Record<string, string>, log: string): Promise<void> {
  return new Promise((done, fail) => {
    const child = spawn(BLENDER, ['-b', '--factory-startup', ...(threads ? ['-t', threads] : []), '--python-exit-code', '1', '--python', join(root, script), '--', ...args], {
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, ...env },
    });
    const file = Bun.file(log).writer();
    const take = (d: Buffer) => {
      file.write(d);
      for (const line of String(d).split('\n')) if (/^(train|banner): |FAILED|Error/.test(line)) console.log(line);
    };
    child.stdout.on('data', take);
    child.stderr.on('data', take);
    child.on('exit', async (code) => {
      await file.end();
      code === 0 ? done() : fail(new Error(`blender ${script} ${args[0]} exited with ${code}: see ${log}`));
    });
  });
}

mkdirSync(work, { recursive: true });
mkdirSync(join(out, '..'), { recursive: true });
const blends: string[] = [];
for (const name of TRAINS) {
  const blend = join(work, `${name}.blend`);
  blends.push(blend);
  if (reuse && existsSync(blend) && existsSync(`${blend}.json`)) continue;
  const dir = join(work, name);
  console.log(`${name}: building`);
  await prepareIsolated(name, dir);
  await blender('pipeline/train.py', [dir, join(work, name)], { TRAIN_BLEND: blend, TRAIN_QUICK: '1', TRAIN_TRACK: 'none', TRAIN_LIGHT: 'sun' }, join(work, `${name}.log`));
  rmSync(dir, { recursive: true, force: true });
}
await blender('scripts/banner.py', [out, ...blends], {}, join(work, 'banner.log'));
