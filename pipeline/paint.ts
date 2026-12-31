import { Resvg } from '@resvg/resvg-js';

import type { Car, ClassArt, Form, Livery, Pt, Swoosh } from '../model/types';
import { colourOf } from './colour';
import { bodyside, cantrailBand, carIndex, carsOf, type DoorPlace } from './layout';
import { check, fillet, findings, frontShape, line, paintShape, type Poly, RADIUS, roundRect, shape } from './outline';
import { encodePng } from './png';
import { noseHalfWidth, noseOf } from './shell';

// The livery and the shapes on the body, painted flat as textures that the
// renderer projects onto the shell: the side view across both flanks, the
// front view along the train onto the nose. Colour goes in one image; the
// rest are masks saying where glass, seams, the warning panel and so on
// lie, so the renderer can give each its own material.
//
// A nose feature (panel, surround, windscreen, lamps) is drawn twice, as
// the side sees it and as the front does, and the renderer takes each
// point of the nose from whichever view faces it more squarely. The side
// views are the class's `nose`; the front view is `nose.face` on a flat
// front, `form.front` on a long nose.

/** Pixels per metre. */
const SIDE_PPM = 280;
/** The nose's features from the side, finer: their edges sit on the corners where views meet. */
const NOSE_PPM = 800;
const FRONT_PPM = 640;
const SIDE_X0 = -1.5;
const FRONT_HALF = 1.6;

export type Domain = { x0: number; x1: number; y0: number; y1: number; width: number; height: number };

export type Textures = {
  side: Domain;
  sideNose: Domain;
  front: Domain;
  /** File name to PNG bytes. */
  files: Record<string, Uint8Array>;
  lightness: number;
};


/** The rubber round a door. */
const SEAL = '#17191B';

type Shape = { d: string; color?: string; opacity?: number; stroke?: number; raw?: string };

/**
 * Shapes rasterised to RGBA. They are drawn in `from`'s pixels; when the
 * image is another domain over the same metres, they're mapped across.
 */
function rasterise(domain: Domain, shapes: Shape[], background: string, from: Domain = domain): Uint8Array {
  const k = domain.width / (domain.x1 - domain.x0) / (from.width / (from.x1 - from.x0));
  const dx = (from.x0 - domain.x0) * (domain.width / (domain.x1 - domain.x0));
  const dy = (domain.y1 - from.y1) * (domain.height / (domain.y1 - domain.y0));
  const body = shapes
    .map((s) =>
      s.raw
        ? s.raw
        : s.stroke
        ? `<path d="${s.d}" fill="none" stroke="${s.color ?? '#fff'}" stroke-width="${s.stroke}" stroke-linejoin="round"${s.opacity !== undefined ? ` opacity="${s.opacity}"` : ''}/>`
        : `<path d="${s.d}" fill="${s.color ?? '#fff'}"${s.opacity !== undefined ? ` opacity="${s.opacity}"` : ''}/>`,
    )
    .join('');
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${domain.width}" height="${domain.height}" viewBox="0 0 ${domain.width} ${domain.height}">` +
    `<rect width="100%" height="100%" fill="${background}"/><g transform="matrix(${k} 0 0 ${k} ${dx} ${dy})">${body}</g></svg>`;
  const image = new Resvg(svg, { fitTo: { mode: 'original' } }).render();
  return new Uint8Array(image.pixels);
}

/** A rendered white-on-black layer as one byte per pixel. */
function grey(rgba: Uint8Array): Uint8Array {
  const out = new Uint8Array(rgba.length / 4);
  for (let i = 0; i < out.length; i++) out[i] = rgba[i * 4];
  return out;
}

/** Packs greyscale layers into one image's channels. */
function pack(domain: Domain, layers: Uint8Array[]): Uint8Array {
  const n = domain.width * domain.height;
  const channels = layers.length as 1 | 3 | 4;
  const out = new Uint8Array(n * channels);
  for (let i = 0; i < n; i++) for (let c = 0; c < channels; c++) out[i * channels + c] = layers[c][i];
  return encodePng(domain.width, domain.height, channels, out);
}

function rgb(rgba: Uint8Array): Uint8Array {
  const n = rgba.length / 4;
  const out = new Uint8Array(n * 3);
  for (let i = 0; i < n; i++) {
    out[i * 3] = rgba[i * 4];
    out[i * 3 + 1] = rgba[i * 4 + 1];
    out[i * 3 + 2] = rgba[i * 4 + 2];
  }
  return out;
}

export function paint(art: ClassArt, form: Form, livery: Livery): Textures {
  const h = art.heights;
  const cars = carsOf(art);
  const [last, lastStart] = cars[cars.length - 1];
  /** Where the car ahead of one ends. */
  const ahead = (i: number) => cars[i - 1][1] + cars[i - 1][0].length;
  const nose = noseOf(art, form);
  const noseWidth = noseHalfWidth(art, form);
  // Across a face, u is taken over the body as it is at that height, or at
  // the cantrail above it: the roof curves in there, and shapes running up
  // past it should keep their width rather than pinch to a point.
  const faceWidth = (y: number) => noseWidth(Math.min(y, h.cantrail));
  const y0 = Math.min(0, nose.lowest - 0.2);
  const y1 = h.roof + 0.05;
  const sideX1 = lastStart + last.length + 0.5;
  const side: Domain = {
    x0: SIDE_X0,
    x1: sideX1,
    y0,
    y1,
    width: Math.round((sideX1 - SIDE_X0) * SIDE_PPM),
    height: Math.round((y1 - y0) * SIDE_PPM),
  };
  const noseX1 = Math.min(sideX1, art.nose.profile[art.nose.profile.length - 1][0] + Math.max(...form.setback.map(([, q]) => q)) + 1.5);
  const noseDomain: Domain = {
    x0: SIDE_X0,
    x1: noseX1,
    y0,
    y1,
    width: Math.round((noseX1 - SIDE_X0) * NOSE_PPM),
    height: Math.round((y1 - y0) * NOSE_PPM),
  };
  const front: Domain = {
    x0: -FRONT_HALF,
    x1: FRONT_HALF,
    y0,
    y1,
    width: Math.round(2 * FRONT_HALF * FRONT_PPM),
    height: Math.round((y1 - y0) * FRONT_PPM),
  };

  // --- The side view --------------------------------------------------------
  const X = (x: number) => ((x - side.x0) * SIDE_PPM).toFixed(1);
  const Y = (y: number) => ((side.y1 - y) * SIDE_PPM).toFixed(1);
  // Every shape is an outline from outline.ts: corners filleted, checked.
  const path = (poly: Poly, closed = true) => 'M' + poly.map(([x, y]) => `${X(x)} ${Y(y)}`).join('L') + (closed ? 'Z' : '');
  const rect = (x0: number, yy0: number, x1: number, yy1: number, name: string, r: number = RADIUS.edge) =>
    path(roundRect(x0, yy0, x1, yy1, r, name));
  const curve = (pts: Pt[], radius: number, name: string) => path(shape(pts, radius, name));
  // Paint boundaries: faired, and failing on any wobble.
  const painted = (pts: Pt[], radius: number, name: string) => path(paintShape(pts, radius, name));
  const frac = (f: number) => h.bottom + f * (h.cantrail - h.bottom);
  const under = livery.under ?? '#2B2E33';
  const coach: Livery = { ...livery, ...livery.coach };

  // Colour: the bodies' paint, bands and shapes, like the drawn art's.
  const albedo: Shape[] = [{ d: rect(side.x0, side.y0, side.x1, side.y1, 'ground'), color: under }];
  const paintCar = (lv: Livery, car: Car, i: number, x0: number, from: number, to: number) => {
    const lead = i === 0;
    albedo.push({ d: rect(from, h.bottom - 0.02, to, h.roof + 0.1, 'body'), color: lv.body });
    // The nose may come down below the skirt; it wears the body colour there.
    if (lead && nose.lowest < h.bottom) albedo.push({ d: rect(from, nose.lowest - 0.05, Math.min(to, 4), h.bottom, 'chin'), color: lv.chin ?? lv.body });
    // The livery's bands: broad ones first, lines over the shapes painted
    // under the windows, and those above the cantrail, or lines across it,
    // on the roof's paint.
    const bands = (which: 'broad' | 'line' | 'roof') => {
      for (const band of lv.bands ?? []) {
        if (band.car !== undefined && (band.car === 'next' ? lead : carIndex(band.car) !== i)) continue;
        const [lo, hi] = [frac(band.lo), frac(band.hi)];
        const thin = hi - lo <= LINE;
        const over = lo >= h.cantrail - 1e-6 || (thin && hi > h.cantrail + 1e-6);
        if ((over ? 'roof' : thin ? 'line' : 'broad') !== which) continue;
        // A band of the next car's own starts and ends where it says, from that car's front.
        const own = !lead && band.car === 'next';
        const [a0, b, slant] = lead
          ? [band.from ?? from, band.to ?? to, band.slant ?? 0]
          : [own && band.from !== undefined ? Math.max(from, x0 + band.from) : from, own && band.to !== undefined ? Math.min(to, x0 + band.to) : to, 0];
        // A long nose carries the cantrail line over its top as a decal; on
        // the bodyside it starts where the nose's cap ends, under the decal's end.
        const line = cantrailBand(art, lv);
        const decal = lead && form.front?.cantrailLine && line && lo === line.lo;
        const y = line ? (line.lo + line.hi) / 2 : 0;
        const a = decal ? Math.max(a0, nose.P(y) + nose.Q(y) - 0.005) : a0;
        const corners: Poly = [[a, lo], [b, lo], [b, hi], [a + slant, hi]];
        albedo.push({ d: path(check(fillet(corners, Math.min(RADIUS.edge, (hi - lo) / 2.5)), 'band')), color: band.color });
      }
    };
    bands('broad');
    const swooshes = (layer: 'under' | 'doors' | undefined) => {
      for (const swoosh of lv.swooshes ?? []) {
        if (carIndex(swoosh.car) !== i || swoosh.layer !== layer) continue;
        // What reaches the front of the car behind goes on over its moulding: its own front edge moves, whatever slants stays.
        const front = Math.min(...swoosh.points.map((p) => p[0]));
        const carried = !lead && art.closure?.color === 'paint' && front < 0.05;
        const along = (x: number) => (carried && x <= front + 0.01 ? Math.max(x0 + front - 1, ahead(i) + 0.02) : x0 + x);
        const pts = swoosh.points.map((p) => [along(p[0]), frac(p[1]), ...(p.length === 3 ? [1] : [])] as unknown as Pt);
        if (swoosh.discs) albedo.push(discs(swoosh.discs.map(([x, y, r]) => [x0 + x, frac(y), r] as const), swoosh.color));
        else if (swoosh.dotFade) albedo.push(...dotField(pts, swoosh.dotFade, swoosh.color));
        else if (swoosh.dots) albedo.push(...dots(pts, swoosh.dots, swoosh.color));
        else albedo.push({ d: painted(pts, swoosh.radius ?? RADIUS.livery, 'livery shape'), color: swoosh.color });
      }
    };
    swooshes('under');
    bands('line');
    if (lv.windowBand) {
      const [lo, hi] = car.window ?? h.window;
      const first = Math.min(...car.windows.map((w) => w[0]), ...car.doors.filter((d) => !d.cab).map((d) => d.x - d.w / 2));
      const start = lead ? (lv.windowBandFrom ?? first - 0.3) : from;
      albedo.push({ d: rect(start, lo - 0.1, to, hi + 0.1, 'window band', RADIUS.window), color: lv.windowBand });
    }
    swooshes(undefined);
    if (lv.ribbon) {
      const [lo, hi] = car.window ?? h.window;
      const { margin, radius } = lv.ribbonEdge ?? { margin: 0.09, radius: RADIUS.door };
      for (const [a, b] of bays(car)) albedo.push({ d: rect(x0 + a, lo - margin, x0 + b, hi + margin, 'ribbon', radius), color: lv.ribbon });
    }
    if (car.seal) albedo.push({ d: rect(x0 + car.seal[0], h.bottom, x0 + car.seal[1], h.cantrail, 'seal', 0.005), color: SEAL });
    // The roof colour starts where the nose meets the roof, or where that drops into a well just behind it.
    const roofFrom = lead ? art.nose.profile[art.nose.profile.length - 1][0] : from;
    albedo.push({ d: rect(roofFrom, h.cantrail, to, h.roof + 0.2, 'roof'), color: lv.roof });
    const domeTo = car.wells?.find(([a]) => a > roofFrom && a < roofFrom + 0.6)?.[0] ?? roofFrom + 0.05;
    if (lead && lv.dome) albedo.push({ d: rect(from, h.cantrail, domeTo, h.roof + 0.2, 'dome', 0.005), color: lv.dome });
    bands('roof');
    // Logos and wordmarks, over the paint and the doors' colour.
    const marks = () => {
      for (const mk of lv.marks ?? []) {
        if (carIndex(mk.car) !== i) continue;
        const [a, b] = mk.x;
        const [lo, hi] = mk.y;
        const w = ((b - a) * SIDE_PPM).toFixed(1);
        const ht = ((hi - lo) * SIDE_PPM).toFixed(1);
        albedo.push({ d: '', raw: `<svg x="${X(x0 + a)}" y="${Y(hi)}" width="${w}" height="${ht}" viewBox="0 0 ${mk.viewBox[0]} ${mk.viewBox[1]}" preserveAspectRatio="xMidYMid meet">${mk.svg}</svg>` });
      }
    };
    for (const door of layout.doors) {
      if (door.cab || door.x < x0 || door.x > x0 + car.length) continue;
      if (lv.doors) albedo.push({ d: doorPath(door), color: lv.doors });
      for (const st of lv.doorStripes ?? []) {
        for (const side of door.leaves === 2 ? [-1, 1] : [1]) {
          const [a, b] = [door.x + side * st.from, door.x + side * st.to].sort((p, q) => p - q);
          albedo.push({ d: rect(a, st.lo, b, st.hi, 'door stripe', RADIUS.fitting), color: st.color });
          if (st.teeth) {
            const { pitch, color } = st.teeth;
            const [base, tip] = [door.x + side * st.from, door.x + side * st.to];
            const start = st.lo + (side > 0 ? pitch / 2 : 0) - pitch;
            const teeth: string[] = [];
            for (let y = start; y < st.hi; y += pitch) {
              const [y0, y1] = [Math.max(y, st.lo), Math.min(y + pitch, st.hi)];
              if (y1 <= y0) continue;
              // A triangle cut to the stripe's ends: its base on the seam, its tip halfway up the pitch.
              const at = (yy: number) => tip + (base - tip) * Math.min(1, Math.abs(yy - (y + pitch / 2)) / (pitch / 2));
              const pts: [number, number][] = [[base, y0], ...[y0, y + pitch / 2, y1].filter((yy) => yy >= y0 && yy <= y1).map((yy) => [at(yy), yy] as [number, number]), [base, y1]];
              teeth.push(path(pts));
            }
            albedo.push({ d: teeth.join(''), color });
          }
        }
      }
    }
    swooshes('doors');
    marks();
    if (art.doorSeal) {
      for (const door of layout.doors) {
        if (!door.cab && door.lead === lead) albedo.push({ d: doorPath(door), stroke: art.doorSeal * SIDE_PPM, color: SEAL });
      }
    }
  };
  /** A field of discs given one by one, in metres. */
  const discs = (all: (readonly [number, number, number])[], color: string): Shape => ({
    d: all
      .map(([x, y, r]) => {
        const k = (r * SIDE_PPM).toFixed(2);
        return `M${X(x - r)} ${Y(y)}a${k} ${k} 0 1 0 ${(2 * +k).toFixed(2)} 0a${k} ${k} 0 1 0 ${(-2 * +k).toFixed(2)} 0Z`;
      })
      .join(''),
    color,
  });
  const dots = (pts: Pt[], size: number, color: string): Shape[] => {
    const inside = (x: number, y: number) => {
      let hit = false;
      for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
        const [xi, yi] = pts[i];
        const [xj, yj] = pts[j];
        if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
      }
      return hit;
    };
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    const step = size * 2.6;
    const k = (size * SIDE_PPM).toFixed(1);
    let d = '';
    for (let y = Math.min(...ys); y <= Math.max(...ys); y += step) {
      for (let x = Math.min(...xs); x <= Math.max(...xs); x += step) {
        if (inside(x, y)) d += `M${X(x - size)} ${Y(y)}a${k} ${k} 0 1 0 ${2 * +k} 0a${k} ${k} 0 1 0 ${-2 * +k} 0Z`;
      }
    }
    return d ? [{ d, color }] : [];
  };
  // A graded dot field: a staggered grid whose dots shrink (or grow) along the car.
  const dotField = (pts: Pt[], f: NonNullable<Swoosh['dotFade']>, color: string): Shape[] => {
    const inside = (x: number, y: number) => {
      let hit = false;
      for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
        const [xi, yi] = pts[i];
        const [xj, yj] = pts[j];
        if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
      }
      return hit;
    };
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
    let d = '';
    let row = 0;
    for (let y = Math.min(...ys) + f.rowPitch / 2; y <= Math.max(...ys); y += f.rowPitch, row++) {
      for (let x = x0 + (row % 2 && f.stagger !== false ? f.pitch / 2 : 0); x <= x1; x += f.pitch) {
        if (!inside(x, y)) continue;
        const r = f.from + ((f.to - f.from) * (x - x0)) / Math.max(1e-6, x1 - x0);
        if (r < 0.006) continue;
        const k = (r * SIDE_PPM).toFixed(2);
        d += `M${X(x - r)} ${Y(y)}a${k} ${k} 0 1 0 ${(2 * +k).toFixed(2)} 0a${k} ${k} 0 1 0 ${(-2 * +k).toFixed(2)} 0Z`;
      }
    }
    return d ? [{ d, color }] : [];
  };
  const layout = bodyside(art);
  // A hung door's leaves are solids: the paint runs a pixel past them, so it covers their edges too.
  const PAST = 1 / SIDE_PPM;
  const doorPath = (door: DoorPlace) =>
    door.hung
      ? rect(door.x - door.w / 2 - PAST, door.lo - PAST, door.x + door.w / 2 + PAST, door.hi + PAST, 'door', (door.leafRadius ?? 0.03) + PAST)
      : rect(door.x - door.w / 2, door.lo, door.x + door.w / 2, door.hi, 'door', door.set ? (door.leafRadius ?? RADIUS.door) : RADIUS.door);
  for (const [i, [car, x0]] of cars.entries()) {
    if (i === 0) paintCar(livery, car, i, x0, side.x0, car.length + 0.01);
    // A moulding between the cars is the car behind's, so its paint starts at the one ahead.
    else paintCar(coach, car, i, x0, art.closure?.color === 'paint' ? ahead(i) + 0.02 : x0 - 0.01, side.x1);
  }

  // Glass, seams and louvres on the bodysides.
  const glass: Shape[] = [];
  const seams: Shape[] = [];
  const louvres: Shape[] = [];
  // A window: its glass, and a seam round it where the rubber sits.
  const pane = (d: string) => {
    glass.push({ d });
    seams.push({ d, stroke: 0.03 * SIDE_PPM, opacity: 0.6 });
  };
  for (const door of layout.doors) {
    // A hung door's edges and joint are modelled, and a set-in one's.
    if (door.hung || door.set) continue;
    seams.push({ d: doorPath(door), stroke: 0.035 * SIDE_PPM });
    if (door.leaves === 2) seams.push({ d: rect(door.x - 0.012, door.lo, door.x + 0.012, door.hi, 'door joint', 0.012) });
    // A cab door's handle, recessed into the leaf near its trailing edge.
    if (door.cab) {
      const hx = door.x + door.w / 2 - 0.12;
      const hy = (door.lo + door.hi) / 2 - 0.05;
      seams.push({ d: rect(hx - 0.035, hy - 0.09, hx + 0.035, hy + 0.09, 'door handle', 0.03) });
    }
  }
  for (const p of layout.panes) {
    // The two sides share this paint, and a window on one of them is all cut.
    if (!Array.isArray(p) && p.sides) continue;
    pane(Array.isArray(p) ? curve(p, RADIUS.window, 'cab window') : rect(p.x0, p.y0, p.x1, p.y1, 'window', Math.max(p.r, 0.03)));
  }
  for (const [car, x0] of cars) {
    const doors = layout.doors.filter((d) => d.x > x0 && d.x < x0 + car.length).sort((a, b) => a.x - b.x);
    // On the leading car they start behind the cab: at its door, or where the nose ends.
    const start = x0 ? x0 + 0.1 : doors[0]?.cab ? doors[0].x - doors[0].w / 2 : art.nose.profile[art.nose.profile.length - 1][0];
    const ends = [start, ...doors.flatMap((d) => [d.x - d.w / 2, d.x + d.w / 2]), x0 + car.length - 0.1];
    for (const y of art.joints ?? []) {
      for (let k = 0; k < ends.length; k += 2) {
        if (ends[k + 1] - ends[k] > 0.05) seams.push({ d: rect(ends[k], y - 0.006, ends[k + 1], y + 0.006, 'panel joint', 0.004), opacity: 0.55 });
      }
    }
    for (const f of car.fittings ?? []) {
      // A round one is a cover's fine edge; a square one, a window plated over.
      if (f.kind === 'outline') seams.push({ d: rect(x0 + f.x - f.w / 2, f.y - f.h / 2, x0 + f.x + f.w / 2, f.y + f.h / 2, 'plated window', f.round ? Math.min(f.w, f.h) / 2 : 0.06), stroke: (f.round ? 0.006 : 0.02) * SIDE_PPM, opacity: 0.7 });
    }
    if (art.ribs) {
      const from = x0 ? x0 + 0.1 : art.ribs.from;
      for (const y of art.ribs.at) seams.push({ d: rect(from, y - 0.008, x0 + car.length - 0.1, y + 0.008, 'roof rib', 0.004), opacity: 0.4 });
    }
    for (const [from, to] of car.louvres ?? []) {
      for (let x = from; x < to - 0.05; x += 0.16) louvres.push({ d: rect(x0 + x, h.window[0] - 0.1, x0 + x + 0.07, h.window[1], 'louvre', RADIUS.fitting) });
    }
  }
  for (const l of art.nose.lines ?? []) seams.push({ d: path(line(l, 'panel joint'), false), stroke: 0.03 * SIDE_PPM });

  // The nose's side view.
  const face = art.nose.face;
  const panelColour = livery.panel ?? '#F7D117';
  const sideNose = {
    panel: art.nose.panel && panelColour !== 'none' ? [{ d: painted(art.nose.panel, RADIUS.livery, 'warning panel') }] : [],
    dark: art.nose.surround ? [{ d: painted(art.nose.surround, RADIUS.window, 'windscreen surround') }] : [],
    screen: art.nose.windscreen ? [{ d: curve(art.nose.windscreen, RADIUS.window, 'windscreen') }] : [],
    lamp: (art.nose.lights ?? []).map((l) => ({ d: curve(l, RADIUS.fitting, 'lamp') })),
  };

  // --- The front view ---------------------------------------------------------
  const FX = (z: number) => ((z - front.x0) * FRONT_PPM).toFixed(1);
  const FY = (y: number) => ((front.y1 - y) * FRONT_PPM).toFixed(1);
  const fpath = (poly: Poly, closed = true) => 'M' + poly.map(([z, y]) => `${FX(z)} ${FY(y)}`).join('L') + (closed ? 'Z' : '');
  // u across the body at that height, 0 one side and 1 the other.
  const onFront = (pts: Pt[], radius: number, name: string, paint = false) => fpath(frontShape(pts, faceWidth, radius, name, paint));
  const frontLine = (pts: Pt[], name: string) =>
    fpath(line(pts.map(([u, y, corner]) => (corner ? [(u - 0.5) * 2 * faceWidth(y), y, 1] : [(u - 0.5) * 2 * faceWidth(y), y]) as Pt), name), false);
  const view = form.front ?? face;
  const frontLayers = {
    panel:
      panelColour === 'none'
        ? []
        : [view?.panel, ...(view?.panels ?? [])].filter((p): p is Pt[] => !!p).map((p) => ({ d: onFront(p, RADIUS.livery, 'front panel', !form.front) })),
    dark: (view?.dark ?? []).map((p) => ({ d: onFront(p, RADIUS.window, 'front dark', !form.front) })),
    screen: (view?.screens ?? []).map((p) => ({ d: onFront(p, RADIUS.window, 'front screen') })),
    lamp: (view?.lights ?? []).map((p) => ({ d: onFront(p, RADIUS.fitting, 'front lamp') })),
    gangway: view?.gangway ? [{ d: onFront(view.gangway, RADIUS.door, 'gangway door') }] : [],
    // A joint's a hairline: 6 mm painted, the darkening and the bump in it a little wider (345042).
    lines: (view?.lines ?? []).map((p) => ({ d: frontLine(p, 'front joint'), stroke: 0.006 * FRONT_PPM })),
  };
  // Painted areas in colours of their own: a line of the livery across a
  // face, say. A long nose's are laid on as decals too, and this is what shows
  // where they stop, just short of its sides and of the crown of its dome.
  const shapes = (form.front ?? face)?.shapes ?? [];
  const crown = livery.domeFrom ?? h.roof - 0.12;
  const frontPaint: Shape[] = [
    ...(form.front && livery.dome ? [{ d: fpath([[-2, crown], [2, crown], [2, h.roof + 0.3], [-2, h.roof + 0.3]]), color: livery.dome }] : []),
    ...shapes.map((sh) => ({
      d: form.front ? fpath(frontShape(sh.pts, noseWidth, sh.radius ?? RADIUS.livery, 'front shape')) : onFront(sh.pts, sh.radius ?? RADIUS.livery, 'front shape', true),
      color: colourOf(livery, sh.color),
    })),
  ];

  const s = (shapes: Shape[]) => grey(rasterise(side, shapes, '#000'));
  const f = (shapes: Shape[]) => grey(rasterise(front, shapes, '#000'));

  // Each view's nose features carried through the nose's surface into the
  // other view, so the two views agree wherever the renderer blends them.
  // A flat front's face is the whole truth about its front, so only it is
  // carried round onto the corners; a side drawing's windscreen running
  // out ahead of the face would otherwise glaze all of it.
  // A long nose drawn head-on in `form.front` takes its features from that
  // drawing alone: the side drawings are made to read at the drawn art's
  // size, and two independent drawings never meet cleanly on a curved nose.
  const layers = ['panel', 'dark', 'screen', 'lamp'] as const;
  const n = (shapes: Shape[]) => grey(rasterise(noseDomain, shapes, '#000', side));
  const sideMasks = layers.map((k) => n(form.front ? [] : sideNose[k]));
  // A long nose's features are modelled as decals, so leave its paint plain.
  const frontMasks = layers.map((k) => f(form.front ? [] : frontLayers[k]));
  // A face's shapes marked `over` are painted over its mask and panel: they come out of those masks.
  const over = form.front ? [] : (face?.shapes ?? []).filter((sh) => sh.over);
  if (over.length) {
    const cut = f(over.map((sh) => ({ d: onFront(sh.pts, sh.radius ?? RADIUS.livery, 'front shape', true) })));
    for (const m of frontMasks.slice(0, 2)) for (let i = 0; i < m.length; i++) m[i] = Math.round((m[i] * (255 - cut[i])) / 255);
  }
  const toSide = (mask: Uint8Array, into: Uint8Array) => {
    for (let j = 0; j < noseDomain.height; j++) {
      const y = noseDomain.y1 - (j + 0.5) / NOSE_PPM;
      const [p, q, hw] = [nose.P(y), nose.Q(y), noseWidth(y)];
      if (q <= 0) continue;
      const i0 = Math.max(0, Math.floor((p - noseDomain.x0) * NOSE_PPM));
      // A flat front's paint wraps a few centimetres past its corner onto
      // the side, as it's applied, so the edge falls on the flat bodyside
      // rather than along the curve where the views hand over.
      const wrap = face ? 0.05 : 0;
      const i1 = Math.min(noseDomain.width, Math.ceil((p + q + wrap - noseDomain.x0) * NOSE_PPM));
      for (let i = i0; i < i1; i++) {
        const x = noseDomain.x0 + (i + 0.5) / NOSE_PPM;
        const z = Math.min(nose.across((x - p) / q, y) * hw, hw - 0.01);
        const v = sampleMask(mask, front, z, y, FRONT_PPM);
        if (v > into[j * noseDomain.width + i]) into[j * noseDomain.width + i] = v;
      }
    }
  };
  const toFront = (mask: Uint8Array, into: Uint8Array) => {
    for (let j = 0; j < front.height; j++) {
      const y = front.y1 - (j + 0.5) / FRONT_PPM;
      const hw = noseWidth(y);
      const [p, q] = [nose.P(y), nose.Q(y)];
      for (let i = 0; i < front.width; i++) {
        const z = front.x0 + (i + 0.5) / FRONT_PPM;
        if (Math.abs(z) > hw) continue;
        const x = p + q * nose.plan(Math.abs(z) / hw, y);
        const v = sampleMask(mask, noseDomain, x, y, NOSE_PPM);
        if (v > into[j * front.width + i]) into[j * front.width + i] = v;
      }
    }
  };
  const sideOut = sideMasks.map((m) => m.slice());
  const frontOut = frontMasks.map((m) => m.slice());
  // A blank mask carries nothing over, and most are blank, on a long nose all of the front's.
  const drawn = (mask: Uint8Array) => mask.some((v) => v > 0);
  layers.forEach((_, k) => {
    if (drawn(frontMasks[k])) toSide(frontMasks[k], sideOut[k]);
    if (!face && drawn(sideMasks[k])) toFront(sideMasks[k], frontOut[k]);
  });

  // Where the front view may apply at all: the nose's cap and a flat
  // front's few centimetres of wrap, edged to the pixel. Behind it the
  // surface may still lean forward (a chin sweeping back to the skirt),
  // but it carries the side's paint.
  function zone(): Uint8Array {
    const out = new Uint8Array(noseDomain.width * noseDomain.height);
    const wrap = face ? 0.05 : 0;
    for (let j = 0; j < noseDomain.height; j++) {
      const y = noseDomain.y1 - (j + 0.5) / NOSE_PPM;
      // A painted hollow's floor is that much further back, and is still the front.
      const edge = (nose.P(y) + nose.Q(y) + (form.hollow?.painted ? nose.hollow(y, 0) : 0) + wrap - noseDomain.x0) * NOSE_PPM;
      for (let i = 0; i < noseDomain.width; i++) {
        const cover = Math.max(0, Math.min(1, edge - i));
        out[j * noseDomain.width + i] = Math.round(cover * 255);
      }
    }
    return out;
  }

  const sideAlbedo = rasterise(side, albedo, under);
  /** What's painted on the front, and on the crown of a long nose that has no dome what the side has there. */
  function frontAlbedo(): Uint8Array {
    const out = rasterise(front, frontPaint, 'none');
    if (!form.front || livery.dome) return out;
    for (let j = 0; j < (front.y1 - crown) * FRONT_PPM; j++) {
      const y = front.y1 - (j + 0.5) / FRONT_PPM;
      for (let i = 0; i < front.width; i++) {
        const to = (j * front.width + i) * 4;
        if (out[to + 3]) continue;
        const z = Math.abs(front.x0 + (i + 0.5) / FRONT_PPM);
        const x = nose.P(y) + nose.Q(y) * nose.plan(Math.min(1, z / Math.max(1e-4, noseWidth(y))), y);
        const from = (Math.floor(Math.max(0, side.y1 - y) * SIDE_PPM) * side.width + Math.floor((x - side.x0) * SIDE_PPM)) * 4;
        out.set([...sideAlbedo.subarray(from, from + 3), 255], to);
      }
    }
    return out;
  }
  // A face shape marked `wraps` (it reaches the face's corner and carries on
  // round it as the side's paint) must find the side wearing the same colour there,
  // its edge at the same height, or the two paints meet in a step at the
  // corner (the 345's bumper). Checked just behind the
  // corner on the side drawing, at the shape's top where it meets the edge.
  if (!form.front) {
    const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
    const at = (x: number, y: number) => {
      const i = Math.round((x - side.x0) * SIDE_PPM), j = Math.round((side.y1 - y) * SIDE_PPM);
      const k = (j * side.width + i) * 4;
      return [sideAlbedo[k], sideAlbedo[k + 1], sideAlbedo[k + 2]];
    };
    const near = (a: number[], b: number[]) => Math.max(...a.map((v, i) => Math.abs(v - b[i]))) < 12;
    const bad: string[] = [];
    for (const sh of (face?.shapes ?? []).filter((x) => x.wraps)) {
      const colour = colourOf(livery, sh.color);
      if (!colour.startsWith('#') || colour.length !== 7) continue;
      const pts = sh.pts.map(([u, y]) => [(u - 0.5) * 2 * faceWidth(y), y] as [number, number]);
      const edge = pts.filter(([z]) => Math.abs(z) >= faceWidth(h.bottom) - 0.03);
      if (edge.length < 2) continue;
      const top = Math.max(...edge.map((p) => p[1]));
      if (top <= h.bottom + 0.05) continue;
      const lo = Math.max(h.bottom + 0.01, Math.min(...edge.map((p) => p[1])));
      // Inside the shape's band where it meets the edge, and 1.5 cm above its
      // top, over the first 20 cm behind the corner (where a livery may then turn its own way): the side's edge must run
      // on at the face's height (a curve through the side's points can bulge).
      const want = hex(colour);
      for (let d = 0.05; d <= 0.2; d += 0.05) {
        const x = nose.P(top) + nose.Q(top) + d;
        const below = at(x, Math.max(lo, top - 0.03)), above = at(x, top + 0.015);
        if (!near(below, want) || near(above, want)) {
          bad.push(`a ${colour} face shape reaches the corner at ${top.toFixed(2)} m but ${d.toFixed(2)} m behind it the side is ${near(below, want) ? 'the same colour above that height' : 'another colour'}`);
          break;
        }
      }
    }
    findings.push({ check: 'corner paint', name: 'face paint meets the side paint at the corner', ok: bad.length === 0, detail: bad.length ? bad.join('; ') : 'continuous' });
    if (bad.length && process.env.TRAIN_STRICT !== '0') throw new Error(`corner paint: ${bad.join('; ')}`);
  }

  // Bare steel, wherever what's painted is its colour; and in the side's other channel how far out its ribs stand.
  const steel = livery.steel;
  const steelFiles: Record<string, Uint8Array> = steel
    ? {
        'side-steel.png': pack(side, [bare(sideAlbedo, steel), ribs(), s([])]),
        'front-steel.png': pack(front, [bare(rasterise(front, frontPaint, livery.face ?? livery.body), steel)]),
      }
    : {};
  function ribs(): Uint8Array {
    const out = new Uint8Array(side.width * side.height);
    for (const [car, x0] of cars) {
      for (const { lo, hi, pitch, doors, short: [front, others] = [art.nose.profile[art.nose.profile.length - 1][0], 0] } of art.flutes ?? []) {
        const across = doors ? [] : layout.doors.filter((d) => d.x > x0 && d.x < x0 + car.length).sort((a, b) => a.x - b.x);
        const ends = [x0 + (x0 ? others : front), ...across.flatMap((d) => [d.x - d.w / 2 - 0.06, d.x + d.w / 2 + 0.06]), x0 + car.length - others];
        for (let j = Math.ceil((side.y1 - hi) * SIDE_PPM); j < (side.y1 - lo) * SIDE_PPM; j++) {
          const v = Math.round(127.5 * (1 - Math.cos((2 * Math.PI * (side.y1 - (j + 0.5) / SIDE_PPM - lo)) / pitch)));
          for (let k = 0; k < ends.length; k += 2) out.fill(v, j * side.width + Math.round((ends[k] - side.x0) * SIDE_PPM), j * side.width + Math.round((ends[k + 1] - side.x0) * SIDE_PPM));
        }
      }
    }
    return out;
  }

  const files: Record<string, Uint8Array> = {
    ...steelFiles,
    'side-albedo.png': encodePng(side.width, side.height, 3, rgb(sideAlbedo)),
    'side-mat.png': pack(side, [s(glass), s(seams), s(louvres)]),
    'side-nose.png': pack(noseDomain, sideOut),
    'side-zone.png': pack(noseDomain, [zone()]),
    'front-nose.png': pack(front, frontOut),
    'front-mat.png': pack(front, [f(frontLayers.gangway), f(frontLayers.lines), f([])]),
    'front-albedo.png': encodePng(front.width, front.height, 4, frontAlbedo()),
  };
  return { side, sideNose: noseDomain, front, files, lightness: lightness(sideAlbedo, side, h, art.cab.length) };
}

/** Where an image is one of some colours, 255, down to 0 where it's another. */
function bare(rgba: Uint8Array, colours: readonly string[]): Uint8Array {
  const want = colours.map((hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)));
  const out = new Uint8Array(rgba.length / 4);
  for (let i = 0; i < out.length; i++) {
    let off = 255;
    for (const [r, g, b] of want) off = Math.min(off, Math.max(Math.abs(rgba[i * 4] - r), Math.abs(rgba[i * 4 + 1] - g), Math.abs(rgba[i * 4 + 2] - b)));
    out[i] = Math.round(255 * Math.min(1, Math.max(0, 1 - (off - 2) / 12)));
  }
  return out;
}

/** How light the leading car's side is, 0 for black and 1 for white: the studio lights a dark train more (blender/studio.py `exposure`). */
function lightness(rgba: Uint8Array, side: Domain, h: ClassArt['heights'], length: number): number {
  const linear = Float64Array.from({ length: 256 }, (_, v) => (v <= 10 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  let [sum, count] = [0, 0];
  for (let y = h.bottom; y < h.cantrail; y += 0.02) {
    for (let x = 1; x < length; x += 0.02) {
      const at = (Math.round((side.y1 - y) * SIDE_PPM) * side.width + Math.round((x - side.x0) * SIDE_PPM)) * 4;
      sum += 0.2126 * linear[rgba[at]] + 0.7152 * linear[rgba[at + 1]] + 0.0722 * linear[rgba[at + 2]];
      count++;
    }
  }
  return sum / Math.max(1, count);
}

/**
 * A car's bays, where a ribbon of glazing runs: between its doors, each from
 * the first window to the last, on to the door where that's near by.
 */
function bays(car: Car): [number, number][] {
  const [PAD, GAP_TO_DOOR, REACH] = [0.1, 0.14, 0.6];
  const doors = car.doors.map((d) => [d.x - d.w / 2, d.x + d.w / 2] as const).sort((p, q) => p[0] - q[0]);
  const windows = car.windows.filter((w) => !w[3]).map(([a, b]) => [a, b] as const).sort((p, q) => p[0] - q[0]);
  const starts = [-Infinity, ...doors.map((d) => d[1])];
  const ends = [...doors.map((d) => d[0]), Infinity];
  return starts.flatMap((from, i): [number, number][] => {
    const own = windows.filter(([a, b]) => a >= from && b <= ends[i]);
    if (!own.length) return [];
    const [first, last] = [own[0][0], own[own.length - 1][1]];
    return [[first - from < REACH ? from + GAP_TO_DOOR : first - PAD, ends[i] - last < REACH ? ends[i] - GAP_TO_DOOR : last + PAD]];
  });
}

/** A band no higher than this (metres) is a line, over the shapes painted under the windows. */
const LINE = 0.09;

/** One layer of a mask, nearest pixel to a point in metres. */
function sampleMask(mask: Uint8Array, domain: Domain, x: number, y: number, ppm: number): number {
  // Bilinear, so an edge carried onto a steep part of the nose stays smooth.
  const fi = (x - domain.x0) * ppm - 0.5;
  const fj = (domain.y1 - y) * ppm - 0.5;
  const i = Math.floor(fi);
  const j = Math.floor(fj);
  const at = (a: number, b: number) =>
    a < 0 || b < 0 || a >= domain.width || b >= domain.height ? 0 : mask[b * domain.width + a];
  const [ti, tj] = [fi - i, fj - j];
  return Math.round(
    (at(i, j) * (1 - ti) + at(i + 1, j) * ti) * (1 - tj) + (at(i, j + 1) * (1 - ti) + at(i + 1, j + 1) * ti) * tj,
  );
}
