import type { ClassArt, Form, Pt } from '../model/types';
import { densify, distanceToEdge, findings, inside, type Poly } from './outline';
import type { Features } from './scene';

// Checks on the front as it's built, seen head-on ([z, y], metres):
//
// - things set into the face (windscreens, lamp housings, a gangway door
//   or frame, the unit number) must not overlap one another, with a
//   centimetre between them: a lamp cutting into a windscreen's edge is
//   a model error, not a design;
// - the lines drawn on a front (panel seams) must be physical joints:
//   one that runs along the edge of a painted area, or strays outside
//   every painted area, is a paint edge drawn as a seam;
// - a seam is the gap between two parts, so it can't cross a lamp, a
//   windscreen, a grille or the number (Ali, of a Pendolino: "this black
//   horizontal line goes OVER the lights"), and one that doesn't go all
//   the way round must end where something else does: at another seam,
//   at the edge of a painted area or a part, at an opening, or at the
//   edge of the face. One that stops in the middle of a panel is drawn.

const CLEARANCE = 0.01;
const EDGE = 0.015;
// How far into an opening a seam may come before it's said to cross it, and how near an end must be to what it ends at (m).
const INTO = 0.006;
const REACH = 0.02;

type Named = { name: string; pts: Poly };

/** The smallest gap between two outlines, negative when they overlap (by about that much). */
function gap(a: Poly, b: Poly): number {
  const da = densify(a, 0.01);
  const db = densify(b, 0.01);
  let overlap = 0;
  for (const p of da) if (inside(b, p)) overlap = Math.max(overlap, distanceToEdge(b, p));
  for (const p of db) if (inside(a, p)) overlap = Math.max(overlap, distanceToEdge(a, p));
  if (overlap > 0) return -overlap;
  let best = Infinity;
  for (const p of da) best = Math.min(best, distanceToEdge(b, p));
  return best;
}

export function checkFrontFeatures(f: Features['face']) {
  // A gangway door's own window is set in the door, by design.
  const inDoor = (pts: Poly) => !!f.gangway && pts.every((p) => inside(f.gangway!, p));
  const items: Named[] = [
    ...f.screens.filter((pts) => !inDoor(pts)).map((pts, i) => ({ name: `windscreen ${i}`, pts })),
    ...f.lamps.map((pts, i) => ({ name: `lamp housing ${i}`, pts })),
    ...(f.gangway ? [{ name: 'gangway door', pts: f.gangway }] : []),
    ...(f.number
      ? [-1, ...(f.number.both ? [1] : [])].map((s) => {
          const [z, y] = f.number!.at;
          const zz = s < 0 ? z : -z;
          const w = f.number!.height * 0.45 * f.number!.text.length;
          const h = f.number!.height * 0.7;
          return { name: `unit number${s > 0 ? ' (far side)' : ''}`, pts: [[zz - w / 2, y - h], [zz + w / 2, y - h], [zz + w / 2, y + h], [zz - w / 2, y + h]] as Poly };
        })
      : []),
  ];
  const bad: string[] = [];
  for (let i = 0; i < items.length; i++) {
    for (let j = i + 1; j < items.length; j++) {
      const g = gap(items[i].pts, items[j].pts);
      if (g < CLEARANCE) bad.push(`${items[i].name} and ${items[j].name} ${g < 0 ? `overlap by ${(-g * 1000).toFixed(0)} mm` : `are ${(g * 1000).toFixed(0)} mm apart`}`);
    }
  }
  findings.push({
    check: 'front features',
    name: 'nothing set into the front overlaps',
    ok: bad.length === 0,
    detail: bad.length ? bad.join('; ') : `${items.length} features, at least ${CLEARANCE * 1000} mm apart`,
  });
  if (bad.length && process.env.TRAIN_STRICT !== '0') throw new Error(`front features: ${bad.join('; ')}`);
}

/**
 * The seams drawn on a front: none may run along a painted area's edge
 * for more than a fifth of its length, and on a long nose none may leave
 * the painted areas (on a flat face, a seam off the paint is a gangway
 * door in body colour). `u`
 * maps a drawing's [u, y] into metres across.
 */
export function checkFrontLines(art: ClassArt, form: Form, u: (pts: Pt[]) => Poly) {
  checkSideLines(art);
  const view = form.front ?? art.nose.face;
  if (!view?.lines?.length) return;
  const painted = [view.panel, ...(view.panels ?? [])].filter((p): p is Pt[] => !!p).map(u);
  if (!painted.length) return;
  // A gangway door and the dark mouldings are physical parts: seams on
  // them, and along the door's edge, are real joints.
  const parts = [...(view.gangway ? [view.gangway] : []), ...(view.dark ?? [])].map(u);
  const bad: string[] = [];
  view.lines.forEach((line, i) => {
    const pts = densify(u(line), 0.01, false);
    let onEdge = 0;
    let outside = 0;
    for (const p of pts) {
      if (parts.some((q) => inside(q, p) || distanceToEdge(q, p) < 2 * EDGE)) continue;
      const near = Math.min(...painted.map((q) => distanceToEdge(q, p)));
      const within = painted.some((q) => inside(q, p));
      if (near < EDGE) onEdge++;
      else if (!within) outside++;
    }
    if (onEdge > pts.length / 5) bad.push(`line ${i} runs along a paint edge for ${Math.round((100 * onEdge) / pts.length)}% of its length`);
    // On a flat face a seam off the paint is a door in body colour; on a
    // long nose every seam is a joint in a painted cover.
    if (form.front && outside > 2) bad.push(`line ${i} runs ${(outside * 10).toFixed(0)} mm outside every painted area`);
  });
  findings.push({
    check: 'front lines',
    name: 'seams are joints, not paint edges',
    ok: bad.length === 0,
    detail: bad.length ? bad.join('; ') : `${view.lines.length} lines inside painted areas, clear of their edges`,
  });
  if (bad.length && process.env.TRAIN_STRICT !== '0') throw new Error(`front lines: ${bad.join('; ')}`);
}

/** The same for the nose's lines as the side sees them: none may trace the warning panel's edge. */
function checkSideLines(art: ClassArt) {
  const lines = art.nose.lines ?? [];
  const panel = art.nose.panel;
  if (!lines.length || !panel) return;
  const poly = panel.map((p) => [p[0], p[1]] as [number, number]);
  const bad: string[] = [];
  lines.forEach((line, i) => {
    const pts = densify(line.map((p) => [p[0], p[1]] as [number, number]), 0.01, false);
    const onEdge = pts.filter((p) => distanceToEdge(poly, p) < EDGE).length;
    if (onEdge > pts.length / 5) bad.push(`side line ${i} runs along the warning panel's edge for ${Math.round((100 * onEdge) / pts.length)}% of its length`);
  });
  findings.push({
    check: 'side lines',
    name: "the nose's side seams are joints, not paint edges",
    ok: bad.length === 0,
    detail: bad.length ? bad.join('; ') : `${lines.length} lines clear of the panel's edge`,
  });
  if (bad.length && process.env.TRAIN_STRICT !== '0') throw new Error(`side lines: ${bad.join('; ')}`);
}

/** Distance from a point to an open polyline. */
function toPolyline(line: Poly, [x, y]: [number, number]): number {
  let best = Infinity;
  for (let i = 0; i + 1 < line.length; i++) {
    const [a, b] = [line[i], line[i + 1]];
    const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
    const t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy));
  }
  return best;
}

/**
 * Whether the seams drawn on a flat face are joints between parts: none
 * crosses an opening, and each that doesn't go all the way round ends at
 * something. `u` maps a drawing's [u, y] into metres across, and `half`
 * is the face's half width at a height, so its edges are known. A long
 * nose's seams are only looked at for what they cross: decals.ts takes
 * their ends to the paint's edges (checkJointEnds).
 */
export function checkSeams(view: { lines?: Pt[][]; panel?: Pt[]; panels?: Pt[][]; dark?: Pt[][]; gangway?: Pt[]; shapes?: { pts: Pt[] }[]; lights?: Pt[][]; blocks?: { outline: Pt[] }[]; pockets?: { outline: Pt[] }[]; bottom?: number } | undefined, f: Pick<Features['face'], 'screens' | 'lamps' | 'grilles' | 'gangway' | 'number' | 'recesses'>, u: (pts: Pt[]) => Poly, half: (y: number) => number, top: number, ends = true) {
  const lines = (view?.lines ?? []).map(u);
  if (!lines.length) return;
  const openings: Named[] = [
    ...f.screens.map((pts, i) => ({ name: `windscreen ${i}`, pts })),
    // A long nose's lamps are its drawing's, laid on with its skin.
    ...(f.lamps.length ? f.lamps : (view?.lights ?? []).map(u)).map((pts, i) => ({ name: `lamp housing ${i}`, pts })),
    ...f.grilles.map((pts, i) => ({ name: `grille ${i}`, pts })),
    // The number's figures, each where it stands in the text: a seam may run in a gap between them.
    ...(f.number
      ? [-1, ...(f.number.both ? [1] : [])].flatMap((s) => {
          const [z, y] = f.number!.at;
          const zz = s < 0 ? z : -z;
          // Blender's font is set 1.35 times the figures' height (blender/body.py number), and a figure takes 0.6 of that across and is 0.5 wide.
          const step = f.number!.height * 1.35 * 0.6;
          const w = f.number!.height * 1.35 * 0.5;
          const h = f.number!.height * 0.5;
          const text = f.number!.text;
          return [...text]
            .map((c, i) => ({ c, at: zz + (i + 0.5 - text.length / 2) * step }))
            .filter(({ c }) => c.trim())
            .map(({ at }) => ({ name: 'unit number', pts: [[at - w / 2, y - h], [at + w / 2, y - h], [at + w / 2, y + h], [at - w / 2, y + h]] as Poly }));
        })
      : []),
  ];
  // What a seam may end at.
  const edges: Poly[] = [
    ...[view?.panel, ...(view?.panels ?? []), ...(view?.dark ?? []), ...(view?.shapes ?? []).map((q) => q.pts), ...(view?.blocks ?? []).map((q) => q.outline), ...(view?.pockets ?? []).map((q) => q.outline), view?.gangway].filter((p): p is Pt[] => !!p).map(u),
    ...openings.map((o) => o.pts),
    ...(f.gangway ? [f.gangway] : []),
    ...f.recesses.map((r) => r.outline),
  ];
  const bottom = view?.bottom ?? -Infinity;
  const bad: string[] = [];
  lines.forEach((line, i) => {
    const pts = densify(line, 0.005, false);
    for (const o of openings) {
      const into = pts.filter((p) => inside(o.pts, p) && distanceToEdge(o.pts, p) > INTO);
      if (into.length) bad.push(`line ${i} crosses ${o.name}, at ${into[0][0].toFixed(2)}, ${into[0][1].toFixed(2)} m`);
    }
    const [first, last] = [line[0], line[line.length - 1]];
    if (!ends || Math.hypot(first[0] - last[0], first[1] - last[1]) < 1e-6) return;
    for (const end of [first, last]) {
      const met =
        edges.some((q) => distanceToEdge(q, end) < REACH) ||
        lines.some((other, j) => j !== i && toPolyline(other, end) < REACH) ||
        Math.abs(end[0]) > half(end[1]) - REACH ||
        end[1] < bottom + REACH ||
        end[1] > top - REACH;
      if (!met) bad.push(`line ${i} ends at ${end[0].toFixed(2)}, ${end[1].toFixed(2)} m, where nothing else does`);
    }
  });
  findings.push({
    check: 'front seams',
    name: 'seams cross no opening and end where something else does',
    ok: bad.length === 0,
    detail: bad.length ? bad.join('; ') : `${lines.length} lines, clear of ${openings.length} openings, each end at something`,
  });
  if (bad.length && process.env.TRAIN_STRICT !== '0') throw new Error(`front seams: ${bad.join('; ')}`);
}
