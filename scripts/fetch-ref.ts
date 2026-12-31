// Fetches a reference photo of a class from Wikimedia Commons and records
// where it came from:
//
//   bun scripts/fetch-ref.ts [--width 2400] [--original] <class> "File:Some photo.jpg" [more files...]
//   bun scripts/fetch-ref.ts --lens <class> "File:Some photo.jpg" [more files...]
//
// Saves a copy (1280px wide unless --width says otherwise) to
// classes/<class>/refs/ when its licence allows redistribution (CC0, CC BY,
// CC BY-SA, public domain), and adds a row to classes/<class>/SOURCES.md
// either way: URL, author, licence. A PNG (a side diagram) is kept whole,
// at its own size, since it's measured pixel by pixel.
//
// --original fetches a photo at full size with its EXIF, to measure from
// (bundle.py), into out/photos/<class>/, which stays out of the repository.
//
// Each photo's lens data goes into classes/<class>/lens.json, which the camera
// fits read (scripts/accuracy/lens.py); --lens records that and nothing else.

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const UA = { 'User-Agent': 'trainiac-renders/1.0 (https://traini.ac)' };
const args = process.argv.slice(2);
const o = args.indexOf('--original');
const original = o >= 0 && args.splice(o, 1).length > 0;
const l = args.indexOf('--lens');
const lensOnly = l >= 0 && args.splice(l, 1).length > 0;
const w = args.indexOf('--width');
const width = w >= 0 ? Number(args.splice(w, 2)[1]) : 1280;
const [code, ...titles] = args;
if (!code || !titles.length) {
  console.error('usage: bun scripts/fetch-ref.ts <class> "File:..." [...]');
  process.exit(1);
}

const dir = join(import.meta.dir, '..', 'classes', code);
const refs = original ? join(import.meta.dir, '..', 'out', 'photos', code) : join(dir, 'refs');
const sources = join(dir, 'SOURCES.md');
mkdirSync(dir, { recursive: true });
if (!lensOnly) mkdirSync(refs, { recursive: true });
if (!lensOnly && !existsSync(sources)) {
  writeFileSync(
    sources,
    `# Class ${code}: reference photos\n\nFrom Wikimedia Commons. Files kept in refs/ are those whose licence allows\nredistribution; the rest are listed for reference only.\n\n| File | Author | Licence | Kept |\n|------|--------|---------|------|\n`,
  );
}

const plain = (html: string) => html.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
const free = (licence: string) => /^(CC0|CC BY(-SA)? [0-9.]+|Public domain|PD)/i.test(licence);

type Info = {
  url: string;
  thumburl: string;
  descriptionurl: string;
  width: number;
  height: number;
  extmetadata: Record<string, { value: string }>;
  metadata: { name: string; value: unknown }[] | null;
};

// Only these are kept: a file's metadata also holds positions, serial numbers and names.
function lensData(info: Info) {
  const exif = new Map((info.metadata ?? []).map((m) => [m.name, String(m.value)]));
  const num = (name: string) => {
    const [a, b] = (exif.get(name) ?? '').split('/');
    const v = Number(a) / Number(b ?? 1);
    return a && Number.isFinite(v) && v > 0 ? v : undefined;
  };
  const unit = { 2: 25.4, 3: 10, 4: 1 }[num('FocalPlaneResolutionUnit') ?? 2] ?? 25.4;
  const res = num('FocalPlaneXResolution');
  const [ew, eh] = [num('PixelXDimension'), num('PixelYDimension')];
  return {
    source: `Wikimedia Commons file metadata, read ${new Date().toISOString().slice(0, 10)}`,
    size: [info.width, info.height],
    camera: [exif.get('Make'), exif.get('Model')].filter(Boolean).join(' ').trim() || undefined,
    f35: num('FocalLengthIn35mmFilm'),
    focalMm: num('FocalLength'),
    planeRes: res ? [res, unit] : undefined,
    exifSize: ew && eh ? [ew, eh] : undefined,
    zoom: (num('DigitalZoomRatio') ?? 0) > 1 ? num('DigitalZoomRatio') : undefined,
  };
}

const lensFile = join(dir, 'lens.json');
const lenses: Record<string, Record<string, unknown>> = existsSync(lensFile) ? JSON.parse(readFileSync(lensFile, 'utf8')) : {};

// The API takes 50 titles a request, so a class costs one.
const found = new Map<string, Info>();
for (let i = 0; i < titles.length; i += 50) {
  const batch = titles.slice(i, i + 50);
  const api =
    `https://commons.wikimedia.org/w/api.php?action=query&prop=imageinfo&iiprop=url|size|extmetadata|metadata&iiurlwidth=${width}&format=json&titles=` +
    encodeURIComponent(batch.join('|'));
  const { query } = (await (await fetch(api, { headers: UA })).json()) as {
    query: { normalized?: { from: string; to: string }[]; pages: Record<string, { title: string; imageinfo?: Info[] }> };
  };
  for (const title of batch) {
    const to = query.normalized?.find((n) => n.from === title)?.to ?? title;
    const info = Object.values(query.pages).find((p) => p.title === to)?.imageinfo?.[0];
    if (info) found.set(title, info);
  }
}

for (const title of titles) {
  const info = found.get(title);
  if (!info) {
    console.log(`${title}: not found`);
    continue;
  }
  const bare = title.replace(/^File:/, '').replace(/_/g, ' ');
  const lens = lensData(info);
  const { cameras, frame, cropped } = lenses[bare] ?? {};
  lenses[bare] = { ...lens, cameras, frame, cropped };
  writeFileSync(lensFile, JSON.stringify(lenses, null, 1) + '\n');
  if (lensOnly) {
    console.log(`${title}: ${lens.f35 ? `${lens.f35} mm (35 mm equivalent)` : lens.focalMm ? `${lens.focalMm} mm` : 'NO LENS DATA'}`);
    continue;
  }
  const meta = info.extmetadata;
  const author = plain(meta.Artist?.value ?? 'unknown');
  const licence = plain(meta.LicenseShortName?.value ?? 'unknown');
  const name = title.replace(/^File:/, '').replace(/[^A-Za-z0-9.]+/g, '-').replace(/-+/g, '-');
  const keep = free(licence);
  const png = /\.png$/i.test(title);
  if (keep) {
    const body = new Uint8Array(await (await fetch(png || original ? info.url : info.thumburl, { headers: UA })).arrayBuffer());
    writeFileSync(join(refs, name.replace(/\.(jpe?g|png)$/i, '') + (png ? '.png' : '.jpg')), body);
  }
  const table = readFileSync(sources, 'utf8');
  if (!table.includes(info.descriptionurl)) {
    writeFileSync(sources, table + `| [${title.replace(/^File:/, '')}](${info.descriptionurl}) | ${author} | ${licence} | ${!keep ? 'no, URL only' : original ? 'no, measured from' : 'yes'} |\n`);
  }
  console.log(`${title}: ${licence}, ${!keep ? 'URL only' : original ? `saved to out/photos/${code}` : 'kept'}`);
}
