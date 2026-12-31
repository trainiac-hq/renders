"""The real focal length of each photo, and whether the stored cameras agree with it.

    python3 scripts/accuracy/lens.py check [code ...] [--strict] [--all]

`classes/<code>/lens.json` keeps each photo's lens data by its Commons file
name (`bun scripts/fetch-ref.ts --lens <code> "File:..."` writes it):
`f35`, or `focalMm` with `planeRes` or a sensor listed in SENSORS; `size`,
the upload's pixels; and `cameras`, the views in spec.json solved from it
that no match file or score scene already ties to it. Added by hand where an
upload is cropped in a way its shape doesn't show: `frame` ([w, h], the camera's
whole frame at the upload's scale), with `cropped` when that is only its least.

`check` lists each stored camera more than LIMIT off its photo (--all: every
camera), worst first; --strict exits 1 on any.
"""

import glob
import json
import math
import os
import re
import sys
import urllib.parse

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FILM = math.hypot(36, 24)
# A stored camera further than this from its photo's lens is wrong
LIMIT = 0.05
# What a fit may move off the lens data: a rounded 35 mm figure, or a little digital zoom
ALLOWED = 0.03
# Marks this far back from the front aim a camera along the train; without lens data they must reach as far
LONG_M = 8.0
# Sensor width and height in mm, and its width in pixels
SENSORS = {
    **{f"Canon EOS {m}": (22.3, 14.9, px) for px, models in (
        (3456, "350D DIGITAL"), (3888, "400D DIGITAL"), (4752, "500D"), (5184, "550D 700D 1300D 4000D 7D"),
        (6000, "200D 250D 800D M5 R10 R50"), (6960, "90D")) for m in re.split(r" (?!DIGITAL)", models)},
    "Canon EOS R5": (36.0, 24.0, 8192), "Canon EOS R6": (36.0, 24.0, 5472), "Canon EOS 5D Mark IV": (36.0, 24.0, 6720),
    "Canon PowerShot S120": (7.44, 5.58, 4000),
    "PENTAX K-x": (23.6, 15.8, 4288), "PENTAX K-50": (23.7, 15.7, 4928),
    "SONY ILCE-7RM3": (35.9, 24.0, 7952), "SONY DSC-HX60": (6.17, 4.55, 5184), "SONY DSC-HX60V": (6.17, 4.55, 5184),
    "SONY DSC-N2": (7.2, 5.4, 3648), "Panasonic DMC-TZ40": (6.17, 4.55, 4896),
    "FUJIFILM X100VI": (23.5, 15.7, 7728), "FUJIFILM FinePix F31fd": (7.6, 5.7, 2848),
}
# Long sides an upload is commonly resized to; any other smaller than the camera's may be a crop
RESIZED = {640, 800, 1024, 1200, 1280, 1600, 1920, 2000, 2048, 2400, 2500, 2560, 3000, 3200, 3600, 4000}


def sensor(camera):
    # Files say the make twice over ("Canon Canon EOS R50") or pad it with spaces
    words = (camera or "").split()
    if len(words) > 1 and words[0] == words[1]:
        words = words[1:]
    return SENSORS.get(" ".join(words))


def same_shape(a, b):
    return abs(a[0] / a[1] / (b[0] / b[1]) - 1) < 0.015


def focal(rec):
    """The focal length in the upload's pixels: {f, high, how, frame, guessed}. It is at least f and at
    most `high` (None: no telling), which differ where the upload may be a crop; `frame` is what f was
    worked out on. f is None where there's no lens data, and `how` says why."""
    w, h = rec["size"]
    chip = sensor(rec.get("camera"))
    shape = None
    if chip:
        shape = (chip[1], chip[0]) if h > w else (chip[0], chip[1])
    elif any(same_shape((w, h), s) for s in ((3, 2), (4, 3), (2, 3), (3, 4))):
        shape = (w, h)
    frame = rec.get("frame")
    cropped = not frame and not (shape and same_shape((w, h), shape))
    if not frame:
        if not shape:
            slr = re.search("Canon EOS|NIKON D|NIKON Z|PENTAX|ILCE", rec.get("camera") or "")
            shape = (3, 2) if slr else (4, 3)
            if h > w:
                shape = shape[::-1]
        frame = (w, h) if not cropped else (max(w, h * shape[0] / shape[1]), max(h, w * shape[1] / shape[0]))
    none = lambda why: {"f": None, "high": None, "how": why, "frame": None, "guessed": False}
    per_mm = rec["planeRes"][0] / rec["planeRes"][1] if rec.get("planeRes") else None
    # The camera's own long side, in its pixels
    full = chip[2] if chip else max(rec.get("exifSize") or [0])
    if per_mm and chip:
        full = chip[0] * per_mm
    mm = rec.get("focalMm")
    if rec.get("f35"):
        f = rec["f35"] * math.hypot(*frame) / FILM
        how = f"{rec['f35']:g} mm (35 mm equivalent)"
        # An iPhone's 35 mm figure already counts its digital zoom
        if (rec.get("zoom") or 1) > 1 and "Apple" not in (rec.get("camera") or ""):
            f *= rec["zoom"]
            how += f" x {rec['zoom']:g} digital zoom"
    elif mm and per_mm:
        f = mm * per_mm * (max(frame) / full if full else 1)
        how = f"{mm:g} mm on {per_mm:.0f} px/mm"
        if not full and w / per_mm < 10:
            return none(f"{how}, but the upload's scale is unknown")
    elif mm and chip:
        f = mm / chip[0] * max(frame)
        how = f"{mm:g} mm on a {chip[0]:g} mm wide sensor"
    else:
        return none(f"{mm:g} mm on a sensor of unknown size" if mm else "no focal length in the file")
    high = f
    if rec.get("cropped"):
        high = None
        how += "; cropped from an unknown size"
    elif not rec.get("frame"):
        small = full and max(frame) < 0.97 * full
        if small and (cropped or max(w, h) not in RESIZED):
            high = f * full / max(frame)
            how += "; resized or cropped"
        elif cropped and not full:
            high = None
            how += "; cropped from an unknown size"
    return {"f": f, "high": high, "how": how, "frame": tuple(frame), "guessed": bool(rec.get("cropped")) or cropped or high != f}


def equivalent(f, frame):
    return f * FILM / math.hypot(*frame)


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def plain(name):
    """A Commons title or local file name, as fetch-ref.ts names the file it saves."""
    name = urllib.parse.unquote(str(name)).split("File:")[-1].split("/")[-1]
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\.(jpe?g|png)$", "", name, flags=re.I).lower())


def records(code, root=ROOT):
    return load(os.path.join(root, "classes", code, "lens.json"))


def record(code, *names, root=ROOT):
    """(title, record) of the photo any of these names (title, URL or file) stands for, or (None, None)."""
    want = {plain(n) for n in names if n}
    return next(((t, r) for t, r in records(code, root).items() if plain(t) in want), (None, None))


def for_copy(rec, size):
    """focal() for a copy of the upload `size` pixels."""
    got = focal(rec)
    if got["f"] is None:
        return got
    if not same_shape(size, rec["size"]):
        return {"f": None, "high": None, "frame": None, "guessed": False,
                "how": f"the copy ({size[0]}x{size[1]}) has other proportions than the upload ({rec['size'][0]}x{rec['size'][1]})"}
    k = size[0] / rec["size"][0]
    return {**got, "f": got["f"] * k, "high": got["high"] and got["high"] * k,
            "how": f"{got['how']}, upload {rec['size'][0]}x{rec['size'][1]}"}


def miss(px, got):
    """How far a focal length is outside what the lens data allows, as a fraction (0 inside it)."""
    if px < got["f"]:
        return px / got["f"] - 1
    return max(px / got["high"] - 1, 0) if got["high"] else 0


def stored(code, root=ROOT):
    """Every camera a class keeps: (name, focal length in pixels, the width and height they're pixels of, photo names)."""
    base = os.path.join(root, "classes", code)
    spec = load(os.path.join(base, "spec.json"))
    refs = load(os.path.join(base, "evidence.json")).get("refs", {})
    scenes = {os.path.basename(p)[:-5]: load(p) for p in glob.glob(os.path.join(base, "score", "*.json"))}
    listed = {view: title for title, r in records(code, root).items() for view in r.get("cameras") or []}
    # A close-up is framed from a whole photo's camera, which is checked itself
    close = {s.get("view", f"match-{n}") for n, s in scenes.items() if "crop" in s or "of" in s}

    def photo(view):
        if view in listed:
            return [listed[view]]
        name = view.removeprefix("match-")
        ref = load(os.path.join(base, "match", f"{name}.json")).get("ref") \
            or next((s["ref"] for s in scenes.values() if s.get("view") == view and "ref" in s), name)
        r = refs.get(ref) or refs.get(f"p{ref}") or {}
        return [r.get("commons"), r.get("file")]

    out = []
    for view, v in spec.get("views", {}).items():
        if "matrix" in v and not view.endswith("-flat") and view not in close and max(map(abs, v.get("shift", [0]))) < 0.5:
            out.append((view, v["lens"] / 36 * v["size"][0], v["size"], photo(view)))
    for path in glob.glob(os.path.join(base, "match", "*.solved.json")):
        view = "match-" + os.path.basename(path)[:-len(".solved.json")]
        s = load(path)
        if "size" in s and not any(o[0] == view and abs(o[1] / o[2][0] / (s["focalPx"] / s["size"][0]) - 1) < 0.01 for o in out):
            out.append((f"{view} (solved.json)", s["focalPx"], s["size"], photo(view)))
    points = load(os.path.join(base, "points.json")).get("photos", {})
    solved = load(os.path.join(root, "out", "photo", f"{code}.json")).get("cameras", {})
    for k, ph in points.items():
        if k in solved:
            out.append((f"points.json {k}", solved[k][6], ph["size"], [ph.get("commons"), ph.get("title"), ph.get("file")]))
    return out


def compare(code, root=ROOT):
    """A row for each stored camera: {code, camera, photo, fitted, real, high, off, note}, the three
    figures 35 mm equivalents; `off` is None where it can't be told."""
    rows = []
    for name, px, size, names in stored(code, root):
        title, rec = record(code, *names, root=root)
        row = {"code": code, "camera": name, "photo": title, "fitted": None, "real": None, "high": None, "off": None}
        rows.append(row)
        if rec is None:
            row["note"] = "no lens data recorded for its photo"
            continue
        got = focal(rec)
        if got["f"] is None:
            row["note"] = f"NO LENS DATA: {got['how']}"
        elif not same_shape(size, rec["size"]):
            row["note"] = f"framed {size[0]}x{size[1]}, not the photo's shape: not checked"
        else:
            fitted = px * rec["size"][0] / size[0]
            eq = lambda f: f and equivalent(f, got["frame"])
            off = miss(fitted, got)
            row.update(fitted=eq(fitted), real=eq(got["f"]), high=eq(got["high"]), off=off, note=got["how"])
            if got["high"] is None and fitted > got["f"] * (1 + LIMIT):
                row.update(off=None, note=f"fitted {eq(fitted):.1f}, at least {eq(got['f']):.1f}: {got['how']}")
    return rows


def classes(root=ROOT):
    return sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(root, "classes", "*", "spec.json")))


def check(codes, everything=False):
    rows = [r for c in codes or classes() for r in compare(c)]
    wrong = sorted((r for r in rows if r["off"] is not None and abs(r["off"]) > LIMIT), key=lambda r: -abs(r["off"]))
    unknown = [r for r in rows if r["off"] is None]
    if wrong:
        print(f"WARNING: {len(wrong)} stored cameras are more than {LIMIT:.0%} off their photo's lens "
              "(focal lengths as 35 mm equivalents). Refit them before shaping or measuring from them:")
    listed = wrong + ([r for r in rows if r not in wrong] if everything else [])
    for r in listed:
        figures = r["note"]
        if r["off"] is not None:
            real = f"{r['real']:.0f}" if r["high"] is None or r["high"] < r["real"] * 1.01 else f"{r['real']:.0f}-{r['high']:.0f}"
            figures = f"fitted {r['fitted']:6.1f}  real {real:>8s}  {r['off']:+6.0%}"
        print(f"  {r['code']:7s} {r['camera']:28s} {figures}  {r['photo'] or ''}")
    if rows:
        print(f"lens: {len(rows) - len(wrong) - len(unknown)} cameras agree, {len(wrong)} off, {len(unknown)} can't be checked"
              + ("" if everything else " (lens.py check --all lists them)"))
    return bool(wrong)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] != "check":
        raise SystemExit(__doc__)
    bad = check([a for a in args[1:] if not a.startswith("--")], everything="--all" in args)
    sys.exit(1 if bad and "--strict" in args else 0)
