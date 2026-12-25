// Whether each train's model could be a real thing, part by part (validate/assembly.py):
//
//   bun validate/assembly.ts --only 390-VT,800-GW [--look close] [--threads 2]
//
// Builds each train's scene, then the model in Blender, one train at a time, and
// prints what's wrong with its parts: what goes through what, what nothing holds,
// pipes that end in the air. Writes out/assembly/<train>-assembly.json, and with
// --look a grey render of that view with a red ball at each fault.
// ASSEMBLY_ONLY and ASSEMBLY_WITHIN are passed on (validate/assembly_run.py).

import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

import { combinations } from '../resolve';
import { prepareIsolated } from '../pipeline/isolated';

const BLENDER = process.env.BLENDER ?? '/Applications/Blender.app/Contents/MacOS/Blender';

function arg(name: string): string | undefined {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : undefined;
}

const only = arg('only')?.split(',');
const look = arg('look');
const threads = arg('threads') ?? process.env.BLENDER_THREADS;
const out = resolve(arg('out') ?? join(import.meta.dir, '..', 'out', 'assembly'));
mkdirSync(out, { recursive: true });
const todo = combinations().filter((c) => !only || only.includes(c.key));

/** The views a class's spec adds, matching the cameras of its reference photos. */
function specViews(classCode: string | null): Record<string, unknown> {
  const path = join(import.meta.dir, '..', 'classes', classCode ?? '', 'spec.json');
  if (!classCode || !existsSync(path)) return {};
  return (JSON.parse(readFileSync(path, 'utf8')) as { views?: Record<string, unknown> }).views ?? {};
}

function blender(dir: string, prefix: string, classCode: string | null): Promise<number> {
  const script = join(import.meta.dir, 'assembly_run.py');
  return new Promise((done) => {
    const child = spawn(BLENDER, ['-b', '--factory-startup', ...(threads ? ['-t', threads] : []), '--python-exit-code', '1', '--python', script, '--', dir, prefix], {
      stdio: ['ignore', 'pipe', 'inherit'],
      env: { ...process.env, TRAIN_VIEWS: JSON.stringify(specViews(classCode)), ...(look ? { ASSEMBLY_LOOK: look } : {}) },
    });
    child.stdout.on('data', (d: Buffer) => {
      for (const line of String(d).split('\n')) if (/^(FAIL|assembly:)/.test(line)) console.log(`  ${line}`);
    });
    child.on('exit', (code) => done(code ?? 1));
  });
}

type Fault = { check: string; detail: string; parts: string[] };
let faults = 0;
for (const { key, classCode } of todo) {
  const dir = join(out, 'work', key);
  const prefix = join(out, key);
  console.log(key);
  await prepareIsolated(key, dir);
  const code = await blender(dir, prefix, classCode);
  const path = `${prefix}-assembly.json`;
  if (code !== 0 || !existsSync(path)) {
    console.log(`  FAILED: Blender exited with ${code}`);
    faults++;
    continue;
  }
  const found = JSON.parse(readFileSync(path, 'utf8')) as Fault[];
  faults += found.length;
  console.log(`  ${found.length} faults`);
}
process.exit(faults ? 1 : 0);
