// The geometry checks alone, without rendering:
//
//   bun validate/validate.ts [--only 800-GW,390-VT] [--jobs 3]
//
// Builds each train's scene into a scratch directory, which runs every
// check made before Blender (corners, containment, slivers, lines
// meeting, decals on the body), and prints the findings. The checks that
// need the model itself (decals on the shell, the ID pass) run in
// Blender as part of every render. What differs from what is published of
// a class (facts.ts), and lamps turned with the skin (lamps.ts), are said
// too, but fail nothing. Last, the renders kept in rendered/ are checked for
// overexposure (exposure.ts), those of the trains asked for with --only.

import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { availableParallelism, tmpdir } from 'node:os';
import { join } from 'node:path';

import { artFor, combinations } from '../resolve';
import { prepareIsolated } from '../pipeline/isolated';
import { exposure } from './exposure';
import { carLengths } from './facts';
import { lampNotes } from './lamps';

const i = process.argv.indexOf('--only');
const only = i >= 0 ? process.argv[i + 1].split(',') : null;
// Each train is built in its own process (see pipeline/isolated.ts), a few
// at once; one peaks around 3 GB.
const j = process.argv.indexOf('--jobs');
const jobs = j >= 0 ? Number(process.argv[j + 1]) : Math.max(1, Math.min(4, availableParallelism() - 1));
// Over a gigabyte once every train is built in it: taken away when the run ends, however it ends.
const dir = mkdtempSync(join(tmpdir(), 'trains-'));
const tidy = () => rmSync(dir, { recursive: true, force: true });
for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP'] as const) {
  process.on(signal, () => {
    tidy();
    process.exit(130);
  });
}
const todo = combinations().filter((c) => !only || only.includes(c.key));

type Finding = { ok: boolean; check: string; name: string; detail: string };
const results = new Map<string, string>();
let failed = 0;
let next = 0;
let printed = 0;

// Reports print in the usual order, whichever train finishes first.
function flush() {
  while (printed < todo.length && results.has(todo[printed].key)) console.log(results.get(todo[printed++].key));
}

async function worker() {
  for (let n = next++; n < todo.length; n = next++) {
    const { key } = todo[n];
    let text: string;
    try {
      await prepareIsolated(key, join(dir, key));
      const report = JSON.parse(readFileSync(join(dir, key, 'validate.json'), 'utf8')) as Finding[];
      const bad = report.filter((r) => !r.ok);
      failed += bad.length;
      const { classCode, operator } = todo[n];
      const { art, livery } = artFor(classCode, operator);
      const notes = [...(classCode ? carLengths(classCode, art) : []), ...lampNotes(art, livery)];
      text = [
        `${key}: ${report.length - bad.length}/${report.length} passed`,
        ...bad.map((r) => `  FAILED ${r.check}: ${r.name}: ${r.detail}`),
        ...notes.map((r) => `  look at ${r.check}: ${r.name}: ${r.detail}`),
      ].join('\n');
    } catch (e) {
      failed++;
      text = `${key}: FAILED ${(e as Error).message}`;
    } finally {
      // A train's scene is only needed for its report.
      rmSync(join(dir, key), { recursive: true, force: true });
    }
    results.set(key, text);
    flush();
  }
}

try {
  await Promise.all(Array.from({ length: Math.min(jobs, todo.length) }, worker));
} finally {
  tidy();
}
// Stored photo cameras off their photo's lens only warn: each stays until its class is refitted.
const lens = join(import.meta.dir, '..', 'scripts', 'accuracy', 'lens.py');
const codes = [...new Set(todo.flatMap((c) => c.classCode ?? []))];
if (Bun.which('python3')) Bun.spawnSync(['python3', lens, 'check', ...codes], { stdout: 'inherit', stderr: 'inherit' });

const rendered = join(import.meta.dir, '..', 'rendered');
for (const { key } of todo) {
  for (const view of ['hero', 'plate']) {
    const png = join(rendered, `${key}-${view}.png`);
    if (!existsSync(png)) continue;
    for (const f of exposure(png).filter((f) => !f.ok)) {
      failed++;
      console.log(`${key} ${view}: FAILED ${f.check}: ${f.name}: ${f.detail}`);
    }
  }
}

process.exit(failed ? 1 : 0);
