import { afterAll, expect, test } from 'bun:test';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { artFor } from '../resolve';
import { placeBranding } from './branding';
import { builtFrom, changed, redrawn } from './redraw';
import { defaultForm } from './shell';

const root = mkdtempSync(join(tmpdir(), 'redraw-'));
afterAll(() => rmSync(root, { recursive: true, force: true }));

const { art, livery } = structuredClone(artFor('VARIO', 'TM'));
const form = art.form ?? defaultForm;
const face = art.nose.face ?? form.front!;
const from = (a = art, l = livery) => builtFrom(a, l, process.execPath, {});

test('the cab and the branding are drawn again', () => {
  const kept = join(root, 'kept');
  redrawn(sceneOf(), kept, art, livery);
  expect(redrawn(kept, join(root, 'same'), art, livery)).toEqual([]);

  const cab = structuredClone(art);
  (cab.nose.face ?? cab.form!.front)!.cabin = face.cabin!.slice(1);
  expect(changed(from(), from(cab))).toEqual([]);
  expect(redrawn(kept, join(root, 'cab'), cab, livery)).toEqual(['cab']);

  const bare = { ...livery, branding: [], numbers: [] };
  expect(changed(from(), from(art, bare))).toEqual([]);
  expect(redrawn(kept, join(root, 'bare'), art, bare)).toEqual(['branding']);
});

test('anything else needs a full build', () => {
  const other = structuredClone(art);
  other.cab.length += 0.1;
  expect(changed(from(), from(other))).toEqual(['art.cab.length']);
  expect(changed(from(), from(art, { ...livery, body: '#123456' }))).toEqual(['livery.body']);
});

test('a value JSON would lose is not taken for unchanged', () => {
  const at = (body: unknown) => from(art, { ...livery, body } as typeof livery);
  expect(changed(at(Infinity), at(-Infinity))).toEqual(['livery.body']);
  expect(() => at(() => '#123456')).toThrow('`body`');
});

/** A kept scene's directory, as far as `redrawn` reads it. */
function sceneOf() {
  const dir = mkdtempSync(join(root, 'scene-'));
  writeFileSync(join(dir, 'scene.json'), JSON.stringify({ features: { face: { cabin: face.cabin } }, branding: placeBranding(art, form, livery, dir) }));
  return dir;
}
