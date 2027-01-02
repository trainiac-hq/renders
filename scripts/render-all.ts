// Renders the trains in 3D with Blender:
//
//   bun scripts/render-all.ts [--only 800-GW,390-VT] [--out out/renders] [--views hero,plate] [--track] [--force] [--threads 4] [--scale 3] [--grey [--body]] [--stripes] [--checker 1] [--quick [--without bellows,gear]] [--crop 0,0,0.5,1]
//
// Views: hero, plate, close, corner, side, face, top, plan, elevation (the flat
// side the accuracy checks measure) and any a class's spec.json adds.
//
// --scale 3 renders every view larger, in out/large, and cuts each into crops
// that can be looked at whole, for going over every join.
//
// --quick is for trying changes (CONTRIBUTING.md): it builds each --only train
// once, keeps the scene, then draws only what has changed into it, at low
// quality, in out/quick. --without leaves whole parts off a quick build, to get
// to the body or the cab sooner, and says so in each file's name. --grey --body builds the body alone and draws it in
// grey, in out/body. With either, --crop x0,y0,x1,y1 renders that part of each view.
// --stripes draws the body's surfaces alone in reflection stripes, to judge how
// smooth and symmetrical they are, head-on, from straight above (plan), side on
// and three-quarter (close), in out/stripes; it says how far left and right
// differ, and --only then takes class codes too.
// --checker draws the train in a 3D checkerboard of cubes that many cm a side,
// joints left dark, in out/checker: the squares' edges are contour lines along
// all three axes.
//
// For each class and operator it writes the scene (shells, textures,
// scene.json) to a work directory, then runs Blender headless on it.
// Trains whose renders are already there are skipped unless --force.

import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { appendFileSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { availableParallelism } from 'node:os';
import { basename, join, resolve } from 'node:path';

import { artFor, combinations } from '../resolve';
import { mark } from '../liveries/marks';
import { prepareIsolated } from '../pipeline/isolated';
import { firstOwn, ownInputs, ownTrain } from '../pipeline/own';
import { decodePng, encodePng } from '../pipeline/png';
import { builtFrom, changed, redrawn } from '../pipeline/redraw';
import { exposure } from '../validate/exposure';
import { look } from '../validate/look';

const BLENDER = process.env.BLENDER ?? '/Applications/Blender.app/Contents/MacOS/Blender';
// A spawn that never starts has no 'exit' to wait for.
if (!Bun.which(BLENDER)) {
  console.error(`No Blender at ${BLENDER}: set BLENDER to the path of its executable.`);
  process.exit(1);
}

function arg(name: string): string | undefined {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : undefined;
}

// Every view this many times its usual size, for looking at closely: not the app's files, so in a folder of their own.
const scale = arg('scale') ?? '1';
process.env.TRAIN_SCALE = scale;
// Reflection stripes are of the body alone, as --grey --body is.
const stripes = process.argv.includes('--stripes');
if (stripes) process.env.TRAIN_STRIPES = '1';
const checker = arg('checker');
if (checker) {
  if (!(Number(checker) > 0)) throw new Error('--checker takes the side of a cube in cm');
  process.env.TRAIN_CHECKER = checker;
}
// The shape alone, in one grey: in a folder of its own, so it's never taken for a render.
const grey = stripes || !!checker || process.argv.includes('--grey');
if (grey) Object.assign(process.env, { TRAIN_GREY: '1', TRAIN_QUICK: '1' });
// The body without what's put on it, to try its shape.
const body = stripes || process.argv.includes('--body');
if (body) {
  if (!grey) throw new Error('--body needs --grey');
  process.env.TRAIN_BODY = '1';
  // A shape half tried fails checks, and is still to be looked at.
  process.env.TRAIN_STRICT ??= '0';
}
const quick = process.argv.includes('--quick');
const crop = arg('crop');
if (quick) {
  // A folder of its own, so a quick picture is never taken for a render.
  if (!arg('only') || arg('out') || grey || scale !== '1') throw new Error('--quick needs --only, and takes no --out, --grey or --scale');
  process.env.TRAIN_QUICK ??= '1';
  process.env.TRAIN_SAMPLES ??= '24';
  process.env.TRAIN_SUPERSAMPLE ??= '1';
} else if (crop && !body) throw new Error('--crop needs --quick or --body');
if (crop) process.env.TRAIN_CROP = crop;
// Parts a build can leave off: what's joined between the cars, and the running gear with what's under the floor and on the roof.
const PARTS = ['bellows', 'gear'];
const without = arg('without')?.split(',').sort();
// Only the flag sets it, so that a file's name always says what was left off.
delete process.env.TRAIN_WITHOUT;
if (without || process.argv.includes('--without')) {
  if (!quick) throw new Error('--without needs --quick: a picture with parts left off is only for trying things');
  if (!without || without.some((part) => !PARTS.includes(part))) throw new Error(`--without takes ${PARTS.join(', ')}`);
  if (process.env.TRAIN_STRICT === '1' || !process.env.TRAIN_QUICK) throw new Error("--without can't be a strict or checked build");
  process.env.TRAIN_WITHOUT = without.join(',');
  // The checks expect a whole train.
  process.env.TRAIN_STRICT = '0';
}
const suffix = without ? `-without-${without.join('-')}` : '';
const out = resolve(arg('out') ?? join(import.meta.dir, '..', 'out', quick ? 'quick' : stripes ? 'stripes' : checker ? 'checker' : body ? 'body' : grey ? 'grey' : scale === '1' ? 'renders' : 'large'));
const force = process.argv.includes('--force');
// A class code alone means its first train, for stripes: liveries don't come into them.
const only = arg('only')
  ?.split(',')
  .map((name) => (stripes && !name.includes('-') ? (combinations().find((c) => c.classCode === name)?.key ?? firstOwn(name) ?? name) : name));
const views = (arg('views') ?? (stripes ? 'face,plan,side,close' : 'hero,plate')).split(',');
// Stand the trains on a short length of track rather than on their shadow alone.
const track = process.argv.includes('--track');
const jobs = Number(arg('jobs') ?? Math.max(1, Math.floor(availableParallelism() / 6)));
// CPU threads per Blender (its -t): --threads, else BLENDER_THREADS, else all cores.
const threads = arg('threads') ?? process.env.BLENDER_THREADS;

/** Everything a render is made with, whatever the train: the pipeline's own code and the samples. */
const machinery = (() => {
  const root = join(import.meta.dir, '..');
  const hash = createHash('sha256').update(`${process.env.TRAIN_SAMPLES ?? ''} ${process.env.TRAIN_SCALE}${grey ? ' grey' : ''}${body ? ' body' : ''}${checker ? ` checker ${checker}` : ''}`);
  for (const pattern of ['pipeline/**/*.ts', 'pipeline/**/*.py', 'model/*.ts']) {
    for (const file of [...new Bun.Glob(pattern).scanSync(root)].filter((f) => !f.endsWith('.test.ts')).sort()) hash.update(file).update(readFileSync(join(root, file)));
  }
  return hash.digest('hex');
})();

const own = (only ?? []).map(ownTrain).filter((c) => c !== undefined);
const todo = [...combinations(), ...own]
  .map(({ classCode, operator, key }) => ({ classCode, operator, name: key }))
  .filter((c) => !only || only.includes(c.name))
  .filter((c) => quick || body || force || !views.every((v) => existsSync(join(out, `${c.name}-${v}.png`))) || stale(c));

/**
 * Whether anything a train is made from has changed since it was rendered:
 * each render leaves a hash of its class, its livery, its artwork and the
 * pipeline beside it.
 */
function stale(c: { classCode: string | null; operator: string | null; name: string }) {
  const path = join(out, `${c.name}.inputs`);
  return !existsSync(path) || readFileSync(path, 'utf8') !== inputsOf(c);
}
function inputsOf(c: { classCode: string | null; operator: string | null }) {
  const mine = ownTrain(`${c.classCode}-${c.operator}`);
  if (mine) return createHash('sha256').update(JSON.stringify({ own: ownInputs(mine), track, machinery })).digest('hex');
  const { art, livery } = artFor(c.classCode, c.operator);
  const artwork = (livery.branding ?? []).map((b) => mark(b.logo) ?? '');
  return createHash('sha256').update(JSON.stringify({ art, livery, track, artwork, machinery })).digest('hex');
}

type Finding = { check: string; name: string; ok: boolean; detail: string };

// Cameras solved from photos (scripts/accuracy/bundle.py), as views of their own for this run.
const cameras = arg('cameras');
const solved = cameras ? (JSON.parse(readFileSync(cameras, 'utf8')) as Record<string, unknown>) : {};

/** The views a class's spec adds, matching the cameras of its reference photos. */
function specViews(classCode: string | null): Record<string, unknown> {
  const path = join(import.meta.dir, '..', 'classes', classCode ?? '', 'spec.json');
  if (!classCode || !existsSync(path)) return solved;
  return { ...(JSON.parse(readFileSync(path, 'utf8')) as { views?: Record<string, unknown> }).views, ...solved };
}

const BUILT_IN = new Set(['hero', 'plate', 'close', 'corner', 'side', 'face', 'top', 'plan', 'elevation']);
// A spec's `match-…` views are written by scripts/accuracy/match.py from the solved camera of a photo.

/**
 * One line for the terminal: the train, the stage train.py says it's on, and
 * while Cycles renders, a bar of its samples and the time it says is left.
 * shortcut: with --jobs above 1 the trains' lines overwrite each other; read each <train>.log then.
 */
let last = '';
function progress(name: string, stage: string, text: string): string {
  const sample = [...text.matchAll(/Sample (\d+)\/(\d+)/g)].at(-1);
  const left = [...text.matchAll(/Remaining: ?([\d:.]+)/g)].at(-1)?.[1];
  if (!sample) return (last = last.startsWith(`${name} ${stage} `) ? last : `${name} ${stage}`);
  const [done, total] = [Number(sample[1]), Number(sample[2])];
  const filled = Math.round((done / total) * 30);
  return (last = `${name} ${stage} [${'#'.repeat(filled)}${'-'.repeat(30 - filled)}] ${Math.round((done / total) * 100)}%${left ? ` ${left} left` : ''}`);
}

async function blender(dir: string, prefix: string, { classCode, operator }: { classCode: string | null; operator: string | null }): Promise<void> {
  // A view another class's spec defines is skipped for this one.
  const own = specViews(classCode);
  const these = views.filter((v) => BUILT_IN.has(v) || v in own);
  // A view matched to a photo whose head lamps were lit says `lamps: "on"`: those are lit at build time
  // (body.py), so they're rendered in a run of their own with them on.
  const lit = (v: string) => (own[v] as { lamps?: string } | undefined)?.lamps === 'on';
  const off = these.filter((v) => !lit(v));
  const on = these.filter(lit);
  const redraws = quick && !ownTrain(basename(prefix));
  const render = (these: string[], extra: Record<string, string>) => (redraws ? runKept(`${classCode}-${operator}`, prefix, these, own, extra, artFor(classCode, operator)) : run(dir, prefix, these, own, extra));
  if (off.length || !on.length) await render(off, {});
  if (on.length) await render(on, { TRAIN_HEADLAMPS: 'on' });
}

/** A --quick run: in the scene kept for this train, once there is one, drawing again only what has changed. */
async function runKept(train: string, prefix: string, these: string[], own: Record<string, unknown>, extra: Record<string, string>, { art, livery }: ReturnType<typeof artFor>): Promise<void> {
  const name = basename(prefix);
  // Head lamps are lit as a train is built, so lit ones are a scene of their own.
  const kept = join(out, 'scenes', extra.TRAIN_HEADLAMPS ? `${name}-lamps` : name);
  const [work, blend, record] = [join(kept, 'work'), join(kept, 'scene.blend'), join(kept, 'built-from.json')];
  for (const view of these) rmSync(`${prefix}-${view}${crop ? '-crop' : ''}.png`, { force: true });
  const now = builtFrom(art, livery, BLENDER, { ...process.env, TRAIN_TRACK: track ? 'track' : 'none', ...extra });
  if (!force && existsSync(record)) {
    const full = changed(JSON.parse(readFileSync(record, 'utf8')), now);
    if (full.length) throw new Error(`Error: ${name} needs a full build (add --force): ${full.join(', ')} changed`);
    const dir = join(kept, 'now');
    rmSync(dir, { recursive: true, force: true });
    const parts = redrawn(work, dir, art, livery);
    console.log(`${name}: drawing again ${parts.join(' and ') || 'nothing'}`);
    return run(dir, prefix, these, own, extra, { blend, env: { TRAIN_REDRAW: parts.join(',') || 'none' } });
  }
  console.log(`${name}: no scene kept, so building it in full`);
  rmSync(kept, { recursive: true, force: true });
  // The scene reads its textures from here when it's opened again.
  await prepareIsolated(train, work);
  await run(work, prefix, these, own, extra, { env: { TRAIN_KEEP: blend } });
  writeFileSync(record, JSON.stringify(now));
}

type Scene = { blend?: string; env?: Record<string, string> };

// Cycles only logs a failure, such as the card running out of memory: Blender carries on, exits 0 and saves a black picture.
async function run(dir: string, prefix: string, these: string[], own: Record<string, unknown>, extra: Record<string, string>, scene: Scene = {}): Promise<void> {
  const error = await attempt(dir, prefix, these, own, extra, scene);
  if (!error) return;
  console.log(`${basename(prefix)}: ${error}\n${basename(prefix)}: drawing again with the denoiser on the CPU`);
  const again = await attempt(dir, prefix, these, own, extra, { ...scene, env: { ...scene.env, TRAIN_DENOISE: 'cpu' } });
  if (!again) return;
  for (const view of these) for (const end of ['', '-crop', '-train']) rmSync(`${prefix}-${view}${end}.png`, { force: true });
  throw new Error(`Error: ${basename(prefix)}: ${again}`);
}

/** One Blender run, and the first error Cycles logged in it. */
function attempt(dir: string, prefix: string, these: string[], own: Record<string, unknown>, extra: Record<string, string>, scene: Scene): Promise<string | undefined> {
  return new Promise((done, fail) => {
    const script = join(import.meta.dir, '..', 'pipeline', 'train.py');
    const child = spawn(BLENDER, ['-b', '--factory-startup', ...(scene.blend ? [scene.blend] : []), '--log', 'render', '--log-level', 'info', ...(threads ? ['-t', threads] : []), '--python-exit-code', '1', '--python', script, '--', dir, prefix, ...these], {
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, TRAIN_TRACK: track ? 'track' : 'none', TRAIN_VIEWS: JSON.stringify(own), ...extra, ...scene.env },
    });
    let log = '';
    // Blender's output, as it comes, in <prefix>.log: `tail -f` it to follow a render. A second run (lit lamps) adds to it.
    if (!Object.keys(extra).length && !scene.env?.TRAIN_DENOISE) writeFileSync(`${prefix}.log`, '');
    let stage = 'starting';
    const take = (d: Buffer) => {
      log += d;
      appendFileSync(`${prefix}.log`, d);
      const text = String(d);
      stage = [...text.matchAll(/^train: (.+)$/gm)].at(-1)?.[1] ?? stage;
      if (process.stderr.isTTY) process.stderr.write(`\r\x1b[K${progress(basename(prefix), stage, text)}`);
    };
    child.stdout.on('data', take);
    child.stderr.on('data', take);
    child.on('exit', (code) => {
      if (process.stderr.isTTY) process.stderr.write('\r\x1b[K');
      // blender/redraw.py's own refusal, of what only the scene shows.
      const refused = log.match(/^needs a full build.*$/m)?.[0];
      const note = log.match(/^stripes: (.*)$/m)?.[1];
      if (note) console.log(`${basename(prefix)}: ${note}`);
      const warning = log.match(/^warning: .*$/m)?.[0];
      if (warning) console.log(`${basename(prefix)}: ${warning}`);
      const error = log.match(/cycles +\| ERROR .*$/m)?.[0];
      code === 0 || error ? done(error) : fail(new Error(refused ? `Error: ${basename(prefix)} ${refused}` : `blender failed for ${prefix}:\n${log.slice(-4000)}`));
    });
  });
}

/** A large view cut into pieces, but for those with next to no train in them. */
function cut(path: string) {
  const SIZE = 800;
  const { width, height, rgba } = decodePng(readFileSync(path));
  const dir = path.replace(/\.png$/, '-crops');
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir);
  // Overlapping, so a join on one crop's edge is whole in the next.
  const from = (length: number) => Array.from({ length: Math.ceil(Math.max(0, length - SIZE) / (SIZE * 0.85)) + 1 }, (_, i) => Math.max(0, Math.min(length - SIZE, Math.round(i * SIZE * 0.85))));
  for (const [j, y] of from(height).entries()) {
    for (const [i, x] of from(width).entries()) {
      const [w, h] = [Math.min(SIZE, width), Math.min(SIZE, height)];
      const piece = new Uint8Array(w * h * 4);
      for (let row = 0; row < h; row++) piece.set(rgba.subarray(((y + row) * width + x) * 4, ((y + row) * width + x + w) * 4), row * w * 4);
      let solid = 0;
      for (let p = 3; p < piece.length; p += 4) if (piece[p] > 250) solid++;
      if (solid > 0.05 * w * h) writeFileSync(join(dir, `${j}-${i}.png`), encodePng(w, h, 4, piece));
    }
  }
}

// The work directories (meshes, textures) are large: kept only with --keep.
const keep = process.argv.includes('--keep');
const failures: string[] = [];
const queue = [...todo];
async function worker() {
  for (let job = queue.shift(); job; job = queue.shift()) {
    const dir = join(out, 'work', job.name);
    const started = performance.now();
    const prefix = join(out, job.name + suffix);
    rmSync(`${prefix}-validate.json`, { force: true });
    try {
      // In a child process: resvg's memory is only handed back when it exits.
      if (without && ownTrain(job.name)) throw new Error('Error: --without has nothing to leave off a class with a builder of its own');
      if (!quick || ownTrain(job.name)) await prepareIsolated(job.name, dir);
      await blender(dir, prefix, job);
      if (Number(scale) > 1) for (const view of views) if (existsSync(`${prefix}-${view}.png`)) cut(`${prefix}-${view}.png`);
      if (!quick) writeFileSync(`${prefix}.inputs`, inputsOf(job));
    } catch (e) {
      failures.push(job.name);
      console.log(`${job.name} FAILED: ${(e as Error).message.split('\n').filter((l) => /FAILED|Error/.test(l)).slice(0, 3).join(' / ')}`);
    } finally {
      // One validation report per train: the checks made here and in Blender.
      const read = (path: string) => (existsSync(path) ? (JSON.parse(readFileSync(path, 'utf8')) as Finding[]) : []);
      const hero = `${prefix}-hero.png`;
      const finished = !failures.includes(job.name) && !grey && !quick && process.env.TRAIN_SCALE === '1';
      const shown = finished ? (['hero', 'plate'] as const).filter((view) => views.includes(view) && existsSync(`${prefix}-${view}.png`)) : [];
      const report = [
        ...read(join(dir, 'validate.json')),
        ...read(`${prefix}-validate.json`),
        ...(shown.includes('hero') ? look(hero) : []),
        ...shown.flatMap((view) => exposure(`${prefix}-${view}.png`).map((f) => ({ ...f, name: `${view}: ${f.name}` }))),
      ];
      if (report.length) writeFileSync(`${prefix}-validate.json`, JSON.stringify(report, null, 1));
      const failed = report.filter((r) => !r.ok);
      // A --quick run that drew nothing again has no checks to report.
      if (report.length || !quick) console.log(`${job.name} validation: ${report.length - failed.length}/${report.length} passed${failed.map((f) => `
  FAILED ${f.check}: ${f.name}: ${f.detail}`).join('')}`);
      if (!keep && !failures.includes(job.name)) rmSync(dir, { recursive: true, force: true });
    }
    console.log(`${job.name} ${((performance.now() - started) / 1000).toFixed(1)}s (${todo.length - queue.length}/${todo.length})`);
  }
}
await Promise.all(Array.from({ length: Math.min(jobs, todo.length) }, worker));
if (failures.length) {
  console.log(`failed: ${failures.join(', ')}`);
  process.exit(1);
}
