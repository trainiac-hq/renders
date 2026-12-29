# Trainiac renders

![Trains from every railway we render, lined up side by side](docs/banner.jpg)

- These are 3D renders of passenger trains in Great Britain, Denmark, the San Francisco Bay Area, New York and Boston, for the [Trainiac](https://traini.ac) app.
- Each train is built from data and rendered in Blender, so a new class or livery is new data, not hand modelling.
- You can use them for noncommercial work only. LICENSES.md has the details.

## Render a train

- You need [Bun](https://bun.sh), [Blender](https://www.blender.org) 5.2 or later, and `cwebp` to publish.
- Run `bun install` first.
- `bun scripts/render-all.ts --only 390-VT` renders one train, and `bun scripts/render-all.ts` renders every train that isn't rendered yet.
- A train's name is its class and operator, like `390-VT` or `R160-NYCT`. A train whose class we don't know is `generic-<operator>`.
- `--views hero,plate` picks the views. `hero` and `plate` are the ones the app shows, and `close`, `corner`, `side`, `face` and `top` are for checking.
- `--threads N` or `BLENDER_THREADS` caps Blender's CPU threads, `--track` stands the train on track, `--grey` renders its shape in one grey to `out/grey/`, and `--stripes` its body in reflection stripes to `out/stripes/`.
- `--quick` keeps a built scene and draws only what you've changed into it, for trying things in about a minute (CONTRIBUTING.md).
- `--scale 3` renders every view that many times larger to `out/large/`, and cuts each into crops in `out/large/<train>-<view>-crops/`, for looking closely.
- `TRAIN_SAMPLES` (64 by default) and `TRAIN_SUPERSAMPLE` (2 by default) set the quality, and `TRAIN_QUICK=1` skips the slower checks.
- `bun scripts/publish.ts` turns `out/renders/*.png` into WebP files in `out/publish/`.
- `bun scripts/contact-sheet.ts` puts every hero on one page in `out/contact-sheet-hero.png`.
- `bun scripts/banner.ts` renders the picture at the top of this page, `docs/banner.jpg`, from the trains listed at the top of the script.

## Check a train

- `bun run validate` checks the shapes of every class without Blender.
- A render runs its own checks and writes them to `<name>-validate.json`. A failed check stops the render, unless you set `TRAIN_STRICT=0`.
- The tools in `scripts/accuracy` measure a class from its photos and check a render against them. They need Python 3 with Pillow and NumPy.
- `python scripts/score.py <train>` scores a train's renders against its photos.
- CONTRIBUTING.md says how to measure a class, score it and add a class or a livery.

## Where things are

- `classes/<code>/` holds a class's `spec.json`, its reference photos in `refs/` and their sources in `SOURCES.md`.
- `classes/*.ts` builds trains from their specs, and `classes/fleet.ts` says which operators run each class.
- `liveries/` has a file for each British and Danish operator, and `america.ts` for American ones.
- `logos/` has the operators' logos as SVGs.
- `model/` has the data's types, and `resolve.ts` picks a class's shape and livery for each operator.
- `pipeline/` turns the data into a Blender scene and renders it.
- `validate/` has the checks, and `scripts/` has the tools above.
- `out/` holds everything generated, and git ignores it.
- `rendered/` keeps the last full render of every train.
- FLEET.md lists which operators run which classes, and MANIFEST.md describes the published manifest.
