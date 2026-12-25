import { readFileSync } from 'node:fs';

import { decodePng } from '../pipeline/png';

// What a finished hero must show, whatever the train: its whites keep
// their shading, its outline can be seen on a black screen as well as on a
// light one, and it stands clear of the frame's top and foot.

type Finding = { check: string; name: string; ok: boolean; detail: string };

/** At most this much of a train burnt out to plain white. */
const WHITE = 0.08;
/** The roofline's median brightness (0 to 255) for a train to show against black. */
const ROOFLINE = 40;
/** Pixels of a 1110 px hero left over and under the train. */
const MARGIN = 10;

const luminance = (r: number, g: number, b: number) => 0.2126 * r + 0.7152 * g + 0.0722 * b;

export function look(path: string): Finding[] {
  const { width, height, rgba } = decodePng(readFileSync(path));
  const alpha = (x: number, y: number) => rgba[(y * width + x) * 4 + 3];
  const seen = { body: 0, white: 0, top: height, foot: 0 };
  const roofline: number[] = [];
  for (let x = 0; x < width; x++) {
    // Only the top of each column is the roofline: lower down, a shadow on the floor is as opaque, and black.
    let topped = false;
    for (let y = 0; y < height; y++) {
      const a = alpha(x, y);
      if (a > 250) {
        const at = (y * width + x) * 4;
        const [r, g, b] = [rgba[at], rgba[at + 1], rgba[at + 2]];
        seen.body++;
        if (Math.min(r, g, b) >= 253) seen.white++;
        if (!topped) roofline.push(luminance(r, g, b));
        topped = true;
        seen.top = Math.min(seen.top, y);
        seen.foot = Math.max(seen.foot, y);
      }
    }
  }
  const white = seen.white / Math.max(1, seen.body);
  const median = roofline.sort((a, b) => a - b)[roofline.length >> 1] ?? 0;
  const [over, under] = [seen.top, height - 1 - seen.foot];
  const margin = (MARGIN * width) / 1110;
  return [
    { check: 'look', name: 'whites keep their shading', ok: white <= WHITE, detail: `${(white * 100).toFixed(1)}% of the train is plain white (limit ${WHITE * 100}%)` },
    { check: 'look', name: 'the outline shows on black', ok: median >= ROOFLINE, detail: `the roofline's median brightness is ${median.toFixed(0)} of 255 (at least ${ROOFLINE})` },
    { check: 'look', name: 'the train is clear of the frame', ok: over >= margin && under >= margin, detail: `${over} px over it, ${under} px under it (at least ${margin.toFixed(0)})` },
  ];
}
