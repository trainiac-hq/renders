// What a train's lines, paint edges and lettering have done since an older
// version of it, without rendering:
//
//   bun scripts/drift.ts 800-GR [--since <commit|worktree>] [--now <commit|worktree>]
//   bun scripts/drift.ts 800-GR --keep "<what it is>" [--since <commit|worktree>]
//
// --since is the outlines kept in classes/<code>/reference/<train>.json, or
// for a class with none, where the branch left origin/main; --now is this
// checkout. --keep writes those outlines, from --since or this checkout.
// Writes the list and a picture of each view to out/drift/<train>/. It only
// reports: photos decide.

import { $ } from 'bun';
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, statSync, symlinkSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

import { Resvg } from '@resvg/resvg-js';

import { combinations } from '../resolve';
import { compact, compare, summarised, type Dump, type Finding, type P, type View } from './drift/compare';

const ROOT = resolve(import.meta.dir, '..');
const SOURCE = ['classes', 'liveries', 'logos', 'model', 'pipeline', 'resolve.ts'];

const args = process.argv.slice(2);
const option = (name: string) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args.splice(i, 2)[1] : undefined;
};
const [since, now, keep] = [option('since'), option('now'), option('keep')];
const train = combinations().find((c) => c.key === args[0]);
if (!train) {
  console.error(`usage: bun scripts/drift.ts <train> [--since <commit|worktree>] [--now <commit|worktree>] (no train ${args[0]})`);
  process.exit(2);
}
const out = join(ROOT, 'out', 'drift', train.key);
mkdirSync(out, { recursive: true });

/** A version's source copied aside and dumped there, so each is drawn by its own code. */
async function dump(version: string, name: string): Promise<Dump> {
  const dir = join(out, name);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  if (existsSync(version) && statSync(version).isDirectory()) {
    for (const path of SOURCE) cpSync(join(version, path), join(dir, path), { recursive: true, filter: (p) => !/\/(refs|crops)$/.test(p) });
  } else {
    await $`git -C ${ROOT} archive ${version} -- ${SOURCE} ':(exclude)classes/*/refs' ':(exclude)classes/*/crops' | tar -x -C ${dir}`;
  }
  cpSync(join(ROOT, 'scripts', 'drift', 'dump.ts'), join(dir, 'scripts', 'drift', 'dump.ts'));
  symlinkSync(join(ROOT, 'node_modules'), join(dir, 'node_modules'));
  const json = join(out, `${name}.json`);
  const run = await $`${process.execPath} ${join(dir, 'scripts', 'drift', 'dump.ts')} ${train!.key} ${json}`.env({ ...process.env, TRAIN_STRICT: '0' }).nothrow().quiet();
  if (run.exitCode) {
    console.error(`${version} doesn't build, so it can't be compared:\n${run.stderr.toString().match(/^error: .*$/m)?.[0] ?? run.stderr}`);
    process.exit(1);
  }
  rmSync(dir, { recursive: true, force: true });
  return compact(JSON.parse(readFileSync(json, 'utf8')) as Dump);
}

/** The reference, the model now, and both together with each finding numbered. */
function picture(view: View, was: Dump, is: Dump, found: [number, Finding][]) {
  // The side is drawn only as far back as the nose's paint runs.
  const box = view === 'front' ? { x0: -1.7, x1: 1.7, y0: 0.2, y1: 3.9 } : { x0: -0.3, x1: 7.5, y0: 0.2, y1: 3.9 };
  const scale = view === 'front' ? 420 : 240;
  const [w, h] = [(box.x1 - box.x0) * scale, (box.y1 - box.y0) * scale];
  const xy = ([x, y]: P): P => [(x - box.x0) * scale, (box.y1 - y) * scale];
  const draw = (d: Dump, colour: string, width: number) =>
    d.lines.filter((l) => l.view === view).map((l) => `<${l.closed ? 'polygon' : 'polyline'} points="${l.pts.map((p) => xy(p).map((v) => v.toFixed(1)).join(',')).join(' ')}" fill="none" stroke="${colour}" stroke-width="${width}"/>`).join('') +
    d.lettering.filter((l) => l.view === view).flatMap((l) => l.pts.map((p) => `<circle cx="${xy(p)[0].toFixed(1)}" cy="${xy(p)[1].toFixed(1)}" r="1" fill="${colour}"/>`)).join('');
  const marks = found
    .filter(([, f]) => f.view === view)
    .map(([n, f]) => {
      const [x, y] = xy(f.at);
      const colour = f.standing ? '#06c' : '#c00';
      return `<circle cx="${x}" cy="${y}" r="10" fill="none" stroke="${colour}" stroke-width="2"/><text x="${x + 11}" y="${y - 6}" font-size="18" fill="${colour}" font-family="sans-serif">${n}</text>`;
    })
    .join('');
  const panels = [
    ['reference', draw(was, '#000', 1.2)],
    ['now', draw(is, '#000', 1.2)],
    ['reference (red) under now (black)', draw(was, '#e33', 2.4) + draw(is, '#000', 1) + marks],
  ];
  const svg = panels.map(([title, body], i) => `<svg x="${i * (w + 16)}" width="${w}" height="${h}"><text x="6" y="20" font-size="18" font-family="sans-serif">${title}</text>${body}</svg>`).join('');
  const image = new Resvg(`<svg xmlns="http://www.w3.org/2000/svg" width="${3 * w + 32}" height="${h}"><rect width="100%" height="100%" fill="#fff"/>${svg}</svg>`, { font: { loadSystemFonts: true } });
  writeFileSync(join(out, `${view}.png`), image.render().asPng());
}

const record = join(ROOT, 'classes', train.classCode ?? '', 'reference');
const file = join(record, `${train.key}.json`);
if (keep) {
  mkdirSync(record, { recursive: true });
  writeFileSync(file, `${JSON.stringify({ note: keep, ...(await dump(since ?? ROOT, 'reference')) })}\n`);
  console.log(`kept ${file}`);
  process.exit(0);
}

async function reference(): Promise<[Dump, string]> {
  if (!since && existsSync(file)) {
    const kept = JSON.parse(readFileSync(file, 'utf8')) as Dump & { note: string };
    return [kept, `the kept reference (${kept.note})`];
  }
  if (!since && train!.classCode && existsSync(record)) {
    console.log(`${train!.key}: no reference is kept for it in ${record}, so nothing is compared. --since compares with a commit or worktree.`);
    process.exit(0);
  }
  const base = since ?? (await $`git -C ${ROOT} merge-base HEAD origin/main`.text()).trim();
  return [await dump(base, 'reference'), base];
}

const [[was, base], is] = [await reference(), await dump(now ?? ROOT, 'current')];
const isMove = (f: Finding) => f.check === 'moved' || f.check === 'new';
// Faults of line first, then what merely moved, then what was already so.
const rank = (f: Finding) => (f.standing ? 2 : isMove(f) ? 1 : 0);
const found = summarised(compare(was, is))
  .sort((a, b) => rank(a) - rank(b) || a.view.localeCompare(b.view))
  .map((f, i): [number, Finding] => [i + 1, f]);
const row = ([n, f]: [number, Finding]) => `${String(n).padStart(3)}. ${f.view}, ${f.check}: ${f.group} at ${f.at[0].toFixed(2)}, ${f.at[1].toFixed(2)} m: ${f.text}`;
const section = (n: number, title: string) => {
  const rows = found.filter(([, f]) => rank(f) === n);
  return [`${rows.length} ${title}:`, ...rows.map(row)];
};
const report = [
  `${train.key} against ${base}`,
  ...section(0, 'changes to how a line runs'),
  ...section(1, 'kinds of thing moved or added'),
  ...section(2, 'faults in both, not changes (the reference can be wrong too)'),
].join('\n');
writeFileSync(join(out, 'report.txt'), `${report}\n`);
for (const view of ['front', 'side'] as const) picture(view, was, is, found);
console.log(`${report}\n${out}/front.png, side.png`);
