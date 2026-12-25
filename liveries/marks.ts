// The marks a livery's `branding` names: a file in logos/, or one made here
// of an operator's own file: its shapes in the colours a train wears, some of
// them alone, or set on one line as a side carries them. They are made as a
// train is built, so logos/ holds each operator's artwork once, as it was
// published, and no copies out of it.

import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const LOGOS = join(import.meta.dir, '..', 'logos');

/** One of a mark's pieces, drawn in order. */
type Piece =
  /** A path of the file, by its place in it. */
  | { path: number; fill: string; rule?: 'evenodd'; scale?: number; at?: [number, number] }
  /** Some of the file's outlines (its paths' closed runs, counted through the file), filled together; scaled, then moved. */
  | { outlines: number[]; fill: string; scale?: number; at?: [number, number] }
  /** A shape of our own beside them. */
  | { d: string; fill: string };

type Made = { from: string; view: string; pieces: Piece[] };

const run = (first: number, last: number) => Array.from({ length: last - first + 1 }, (_, k) => first + k);
/** The file's paths in order, each in its colour. */
const recoloured = (...fills: string[]): Piece[] => fills.map((fill, path) => ({ path, fill }));
const times = (n: number, fill: string) => Array.from({ length: n }, () => fill);

const SCOTRAIL = ['#23273A', '#9A9DB0'];
const [INK, PALE] = SCOTRAIL;
const star = (...fills: string[]): Piece[] => fills.map((fill, k) => ({ outlines: [22 + k], fill, at: [-218.5, -993.3] }));
/** Northern's n in its disc, on the train's own three colours. */
const disc = (fill: string): Made => ({
  from: 'NT-n',
  view: '0 0 171.2 171.2',
  pieces: [{ outlines: [0], fill }, { outlines: [1], fill: '#F0F0F0' }],
});
// The Chiltern C's four strokes in the colours of the 2026 trains.
const chilternC = ['#79D6E4', '#17BEDC', '#EEF0F2', '#17BEDC'];

const MADE: Record<string, Made> = {
  // DSB's hexagon with the white edge it has on the S-tog's red sides: the white one is the
  // same outline 1.14 times as big, moved back so both share a centre.
  'DSB-ringed': {
    from: 'DSB',
    view: '37.9 232.9 255.5 229.1',
    pieces: [{ path: 0, fill: '#F4F4F2', scale: 1.14, at: [-23.19, -48.64] }, { path: 0, fill: '#C2122B' }, { path: 1, fill: '#F4F4F2' }],
  },
  // The T in its ring, as the 231s and 756s carry it behind the cab door.
  'AW-T': { from: 'AW', view: '0 0 49 48', pieces: [{ path: 0, fill: 'red', rule: 'evenodd' }] },
  'CH-C': { from: 'CH', view: '0.8 4.1 24 31.6', pieces: recoloured(...chilternC) },
  'CH-white': { from: 'CH', view: '0 0 300 44', pieces: recoloured(...chilternC, '#22A9D4', '#F2F4F6', ...times(4, '#22A9D4'), '#F2F4F6') },
  'CS-stag': { from: 'CS', view: '129.1 0 134.8 252.1', pieces: [{ outlines: run(0, 9), fill: '#f2e9d8' }] },
  // White with its shadow, as on the 222's cab.
  'EM-white': { from: 'EM', view: '0 0 159 38', pieces: recoloured('#947A8A', '#F0F0F0', '#947A8A', '#F0F0F0', '#947A8A') },
  // The four letters, white, as on the Azuma.
  'GR-letters': { from: 'GR', view: '0 0 461.3 182.2', pieces: [{ outlines: run(0, 4), fill: '#F2F3F3' }] },
  'HT-side': { from: 'HT', view: '0 8 144 28.3', pieces: recoloured('#F2F4F6', '#e50071', '#e50071') },
  // The diamonds alone, and the diamonds and the name on one line, as the 730/0's side carries them.
  'LM-mark': { from: 'LM', view: '0 0 285.4 284.4', pieces: [{ outlines: run(0, 6), fill: '#F2F2F2' }] },
  'LM-oneline': {
    from: 'LM',
    view: '0 -21 1312 126',
    pieces: [
      { outlines: [0, 1, 2, 4, 5, 6], fill: '#F2F2F2', scale: 0.424, at: [0, -20] },
      { outlines: [3], fill: '#F5953A', scale: 0.424, at: [0, -20] },
      { outlines: run(7, 11), fill: '#F2F2F2', at: [-179.5, 0] },
      { outlines: run(12, 23), fill: '#F2F2F2', at: [104.2, -101] },
      { outlines: run(24, 34), fill: '#F5953A', at: [604.3, -202] },
    ],
  },
  // The M and METRO, as the 777's front carries them.
  'ME-777-front': {
    from: 'ME',
    view: '0 0 51.3 16',
    pieces: [
      { d: 'M8 0a8 8 0 1 1-8 8a8 8 0 0 1 8-8z', fill: '#E4E6E7' },
      { path: 4, fill: '#16181B', scale: 0.41026, at: [-8.9026, 0] },
      {
        d: 'M19 11.7V4.3h1.86l1.34 4.2 1.34-4.2h1.86v7.4h-1.55V7.1l-1.25 4h-.8l-1.25-4v4.6zM26.4 11.7V4.3H31v1.55h-3.05v1.37h2.55v1.56h-2.55v1.37H31v1.55zM31.7 4.3h5.2v1.55h-1.83v5.85h-1.55V5.85H31.7z',
        fill: '#E4E6E7',
      },
      { d: 'M37.8 11.7V4.3H41a2.3 2.3 0 0 1 .6 4.5l1.6 2.9h-1.8l-1.5-2.8h-.55v2.8zM39.35 5.7v1.8h1.6a.9.9 0 0 0 0-1.8z', fill: '#E4E6E7' },
      { d: 'M43.7 8a3.8 3.8 0 1 0 7.6 0a3.8 3.8 0 1 0-7.6 0zM45.25 8a2.25 2.25 0 1 0 4.5 0a2.25 2.25 0 1 0-4.5 0z', fill: '#E4E6E7' },
    ],
  },
  // The M on a pale disc, as the 777's car ends carry it.
  'ME-roundel-pale': { from: 'ME', view: '21.7 0 39 39', pieces: [{ path: 1, fill: '#D3D5D6' }, { path: 4, fill: '#F2C31A' }] },
  // The lettering 1.4 times as large beside its roundel as in the file, as every Northern train has it (158787, 195126, 195015, 195107).
  NT: {
    from: 'NT',
    view: '0 0 697.5 171.2',
    pieces: [
      { outlines: [0, 1], fill: '#223261' },
      { outlines: run(2, 12), fill: '#223261', scale: 1.4, at: [-109.2, -34.24] },
    ],
  },
  'NT-n-orange': disc('#FBBE50'),
  'NT-n-teal': disc('#22B4E2'),
  'NT-n-purple': disc('#93509A'),
  // The name in the older colours and the square after it, as the 465s and 466s carry it.
  'SE-networker': {
    from: 'SE',
    view: '0 0 400 44.4',
    pieces: [{ path: 0, fill: '#1A1C2A' }, { path: 1, fill: '#8E9EDA' }, { d: 'M390.5 35.4h8.2v8.2h-8.2z', fill: '#8E9EDA' }],
  },
  'SR-white': { from: 'SR', view: '0 0 472.3 163.3', pieces: recoloured(...times(14, '#F0F3F5')) },
  // All dark, as the Inter7City's coaches carry it on silver.
  'SR-dark': {
    from: 'SR',
    view: '0 0 472.3 163.3',
    pieces: recoloured(INK, INK, INK, PALE, INK, INK, PALE, PALE, ...times(6, INK)),
  },
  // Letters navy, as the 444's second car carries it on white.
  'SW-roundel-navy': { from: 'SW-roundel', view: '0 0 576 610', pieces: recoloured('#4EC1FF', ...times(3, '#1B2840')) },
  // The star alone, as the 185's and 397's fronts carry it.
  'TP-star': { from: 'TP', view: '0 0 89 100', pieces: star('#00a6e6', '#8f83bd', '#00a6e6', '#80cff4', '#1e234f', '#943f90') },
  'TP-star-white': { from: 'TP', view: '0 0 89 100', pieces: star(...times(6, '#E8E9E9')) },
  // The name and the triangle at the sizes the 390's side has them, the name on one line, and the words alone.
  'VT-side': {
    from: 'VT',
    view: '0 0 206 135',
    pieces: [
      { outlines: [...run(0, 7), ...run(9, 19)], fill: '#F2F2F2', scale: 0.35, at: [0, 47.41] },
      { outlines: [20, 21], fill: '#E94B27', scale: 0.73, at: [-192.981, 0] },
    ],
  },
  // The front's: the wordmark with the triangle as tall as it, raised by half of that, at its right (390141 and 390008, head on).
  'VT-front': {
    from: 'VT',
    view: '0 0 192 86',
    pieces: [
      { outlines: [...run(0, 7), ...run(9, 19)], fill: '#F2F2F2', scale: 0.35, at: [0, -2.59] },
      { outlines: [20, 21], fill: '#F2F2F2', scale: 0.333, at: [7.6, 5] },
    ],
  },
  'VT-text': {
    from: 'VT',
    view: '0 0 910 56',
    pieces: [{ outlines: run(0, 7), fill: '#F2F2F2', at: [0, -106.5] }, { outlines: run(9, 19), fill: '#F2F2F2', at: [370, -188.2] }],
  },
  'VT-words': { from: 'VT', view: '0 106.5 543.3 137.3', pieces: [{ path: 0, fill: '#EEF0EE' }] },
  // In red and white, as the 221's silver sides carry it.
  'XC-duo': {
    from: 'XC',
    view: '0 0 278.2 48',
    pieces: [
      { outlines: [0, 1, 2, 3, 4, 13, 15], fill: '#C4163C' },
      { outlines: [...run(5, 12), 14, 16], fill: '#EAE8E3' },
    ],
  },
  // The roundel with the white edge the 345 carries it with.
  'XR-side': {
    from: 'XR',
    view: '-17 -17 546 450',
    pieces: [
      { d: 'M373.3 208a117.3 117.3 0 1 1-234.6 0 117.3 117.3 0 0 1 234.6 0M256 -17a225 225 0 1 0 0 450 225 225 0 0 0 0-450', fill: '#ffffff' },
      { path: 0, fill: '#773dbd' },
      { d: 'M-17 148.9h546v118.2H-17z', fill: '#ffffff' },
      { path: 1, fill: '#000f9f' },
      { path: 2, fill: '#fff' },
    ],
  },
};

type Step = [command: string, args: number[]];
const ARGS: Record<string, number> = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7, Z: 0 };

/** A path's commands as written, the runs of numbers after one command taken apart. */
function commands(d: string): Step[] {
  const out: Step[] = [];
  const [letter, number, flag] = [/[\s,]*([MmLlHhVvCcSsQqTtAaZz])/y, /[\s,]*([-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?)/y, /[\s,]*([01])/y];
  let at = 0;
  let command = '';
  const take = (re: RegExp) => {
    re.lastIndex = at;
    const found = re.exec(d);
    if (found) at = re.lastIndex;
    return found?.[1] ?? null;
  };
  while (at < d.length && /\S/.test(d.slice(at))) {
    command = take(letter) ?? command;
    const args = Array.from({ length: ARGS[command.toUpperCase()] }, (_, k) => {
      const found = take(command.toUpperCase() === 'A' && (k === 3 || k === 4) ? flag : number);
      if (found === null) throw new Error(`marks: can't read a path at ${d.slice(at, at + 20)}`);
      return Number(found);
    });
    out.push([command, args]);
    // More numbers after a move are lines.
    if (command === 'M') command = 'L';
    if (command === 'm') command = 'l';
  }
  return out;
}

/** An arc as cubics: each its two control points and its end. */
function arc(x0: number, y0: number, [rx0, ry0, turn, large, sweep, x, y]: number[]): number[][] {
  if (!rx0 || !ry0) return [[x0, y0, x, y, x, y]];
  const [cos, sin] = [Math.cos((turn * Math.PI) / 180), Math.sin((turn * Math.PI) / 180)];
  const [dx, dy] = [(x0 - x) / 2, (y0 - y) / 2];
  const [px, py] = [cos * dx + sin * dy, cos * dy - sin * dx];
  const grow = Math.sqrt(Math.max(1, (px / rx0) ** 2 + (py / ry0) ** 2));
  const [rx, ry] = [Math.abs(rx0) * grow, Math.abs(ry0) * grow];
  const under = (rx * ry) ** 2 - (rx * py) ** 2 - (ry * px) ** 2;
  const k = (large === sweep ? -1 : 1) * Math.sqrt(Math.max(0, under / ((rx * py) ** 2 + (ry * px) ** 2 || 1)));
  const [cxp, cyp] = [(k * rx * py) / ry, (-k * ry * px) / rx];
  const [cx, cy] = [cos * cxp - sin * cyp + (x0 + x) / 2, sin * cxp + cos * cyp + (y0 + y) / 2];
  const from = Math.atan2((py - cyp) / ry, (px - cxp) / rx);
  const raw = Math.atan2((-py - cyp) / ry, (-px - cxp) / rx) - from;
  const angle = sweep ? (raw < 0 ? raw + 2 * Math.PI : raw) : raw > 0 ? raw - 2 * Math.PI : raw;
  const parts = Math.max(1, Math.ceil(Math.abs(angle) / (Math.PI / 2) - 1e-6));
  const step = angle / parts;
  const t = (4 / 3) * Math.tan(step / 4);
  const on = (a: number, r: number): [number, number] => {
    const [u, v] = [rx * (Math.cos(a) - r * Math.sin(a)), ry * (Math.sin(a) + r * Math.cos(a))];
    return [cos * u - sin * v + cx, sin * u + cos * v + cy];
  };
  return Array.from({ length: parts }, (_, i) => {
    const [a, b] = [from + i * step, from + (i + 1) * step];
    return [...on(a, t), ...on(b, -t), ...(i === parts - 1 ? [x, y] : on(b, 0))];
  });
}

/** A path's closed runs, each in absolute moves, lines and curves. */
function outlinesOf(d: string): Step[][] {
  const out: Step[][] = [];
  let [x, y, startX, startY] = [0, 0, 0, 0];
  let current: Step[] = [];
  const begin = () => out.push((current = [['M', [x, y]]]));
  for (const [command, args] of commands(d)) {
    const kind = command.toUpperCase();
    const off = (v: number, k: number) => (command === kind ? v : v + (k % 2 ? y : x));
    if (kind === 'M') {
      [x, y] = args.map(off);
      [startX, startY] = [x, y];
      begin();
      continue;
    }
    if (kind === 'Z') {
      current.push(['Z', []]);
      [x, y] = [startX, startY];
      continue;
    }
    if (current.at(-1)?.[0] === 'Z') begin();
    if (kind === 'A') {
      const [ex, ey] = args.slice(5).map(off);
      for (const c of arc(x, y, [...args.slice(0, 5), ex, ey])) current.push(['C', c]);
      [x, y] = [ex, ey];
      continue;
    }
    const to = kind === 'H' ? [off(args[0], 0), y] : kind === 'V' ? [x, off(args[0], 1)] : args.map(off);
    current.push([kind === 'H' || kind === 'V' ? 'L' : kind, to]);
    [x, y] = to.slice(-2);
  }
  return out;
}

/** An outline with every curve of it a cubic. */
function cubics(outline: Step[]): Step[] {
  let [x, y, handleX, handleY, last] = [0, 0, 0, 0, ''];
  return outline.map(([kind, args]): Step => {
    // A smooth curve's first handle: the last one's, turned about where they meet.
    const turned = (kind === 'S' ? 'CS' : 'QT').split('').includes(last) ? [2 * x - handleX, 2 * y - handleY] : [x, y];
    const given = kind === 'S' || kind === 'T' ? [...turned, ...args] : args;
    const [fromX, fromY] = [x, y];
    if (args.length) [x, y] = args.slice(-2);
    if (given.length > 2) [handleX, handleY] = given.slice(-4);
    last = kind;
    if (given.length !== 4) return [given.length === 6 ? 'C' : kind, given];
    const towards = (px: number, py: number) => [px + ((handleX - px) * 2) / 3, py + ((handleY - py) * 2) / 3];
    return ['C', [...towards(fromX, fromY), ...towards(x, y), x, y]];
  });
}

const short = (v: number) => String(Math.round(v * 1000) / 1000);
const written = (steps: Step[], scale: number, [dx, dy]: [number, number]) => steps.map(([c, a]) => c + a.map((v, k) => short(v * scale + (k % 2 ? dy : dx))).join(' ')).join('');

/** A file's paths, as drawn: what it clips with is not one. */
const pathsOf = (svg: string) => [...svg.replace(/<(clipPath|defs)[\s\S]*?<\/\1>/g, '').matchAll(/<path\b[^>]*?\sd="([^"]+)"/g)].map((m) => m[1]);

/** A mark's SVG: what's made here, or its file in logos/; null when there's neither. */
export function mark(name: string): string | null {
  const read = (file: string) => (existsSync(join(LOGOS, `${file}.svg`)) ? readFileSync(join(LOGOS, `${file}.svg`), 'utf8') : null);
  const made = MADE[name];
  if (!made) return read(name);
  const paths = pathsOf(read(made.from) ?? '');
  const outlines = paths.flatMap(outlinesOf);
  const drawn = made.pieces.map((p) => {
    if ('d' in p) return `<path fill="${p.fill}" fill-rule="evenodd" d="${p.d}"/>`;
    if ('path' in p) return `<path fill="${p.fill}"${p.rule ? ` fill-rule="${p.rule}"` : ''}${p.at || p.scale ? ` transform="translate(${(p.at ?? [0, 0]).join(' ')}) scale(${p.scale ?? 1})"` : ''} d="${paths[p.path]}"/>`;
    return `<path fill="${p.fill}" fill-rule="evenodd" d="${p.outlines.map((k) => written(outlines[k], p.scale ?? 1, p.at ?? [0, 0])).join('')}"/>`;
  });
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${made.view}">${drawn.join('')}</svg>\n`;
}

/**
 * A mark's SVG as Blender can read it: it draws what a file hides and what one
 * clips away, so those are left out, and it misreads any curve that isn't a cubic.
 */
export function forBlender(svg: string): string {
  const [x, y, w, h] = (svg.match(/viewBox="([^"]+)"/)?.[1] ?? '').split(/[\s,]+/).map(Number);
  const inView = (outline: Step[]) => outline.some(([, a]) => a.some((v, k) => k % 2 === 0 && v >= x && v <= x + w && a[k + 1] >= y && a[k + 1] <= y + h));
  const clipped = svg.includes('<clipPath');
  return svg
    .replace(/<clipPath[\s\S]*?<\/clipPath>/g, '')
    .replace(/<path\b[^>]*\bvisibility="hidden"[^>]*>/g, '')
    .replace(/(<path\b[^>]*?\sd=")([^"]+)/g, (_, tag: string, d: string) => {
      const outlines = outlinesOf(d).filter((o) => !clipped || inView(o));
      return tag + outlines.map((o) => written(cubics(o), 1, [0, 0])).join('');
    });
}

/** Every mark made here, and the file in logos/ it is made of. */
export const madeOf = (): [mark: string, file: string][] => Object.entries(MADE).map(([name, { from }]) => [name, from]);
