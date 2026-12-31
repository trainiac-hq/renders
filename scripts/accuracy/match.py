"""Solves the camera a reference photo was taken with, from points whose
place on the model is exactly known, so the model can be rendered from
that same camera and laid over the photo.

    python3 scripts/accuracy/match.py solve <code> <photo id> [--train 377-SN]
    python3 scripts/accuracy/match.py overlay <code> <photo id> <render prefix> <out dir> [--raw]
    python3 scripts/accuracy/match.py measure <code> <photo id> --train 377-SN
    python3 scripts/accuracy/match.py surface <code> <photo id> --train 800-GW   # picks in "surface" onto the shell

Needs OpenCV (`pip install opencv-python-headless`).

`classes/<code>/match/<photo id>.json` holds the correspondences:

    {"ref": "<ref id in evidence.json>", "side": "near" | "far",
     "points": {"<landmark>": [u, v], ...},       # pixels in the ref image
     "holdout": ["<landmark>", ...],              # kept out of the solve
     "model": {"<name>": [x, y], ...},           # extra bodyside points (spec numbers)
     "focalPx": 14419,                            # optional, only with no lens data: focal length taken on trust
     "exif": {"focal35mm": 600, "width": 5472, "height": 3648},  # optional: the original's EXIF, over the file's,
                                                  # from its Commons page when the copy has none
     "readings": {"<landmark>": "how it was found"},
     "centreLine": [[u, v], ...],                 # optional: pixels of things on the nose's centre line
     "rails": {"near": [[u, v], ...], "far": [...]}}  # optional: pixels along the middle of each rail head's top

`rails` are known lines: parallel to the train, at y 0, RAIL_CENTRES apart
(standard gauge, 1435 mm between inner edges), either side of its centre.
Trace them far back, and only where the track is straight and level: they aim
the camera along the train, and say most where there's no lens data.

`centreLine` pins a camera's turn, which bodyside points alone leave loose
(see Depth): each is a pixel of something on the centre line whose height
isn't known (a marker lamp on the dome, the middle of a seam). The pose is
then refined so each falls on the centre-line profile as well as the points
on their landmarks.

Landmarks are named by landmarks.py, from the scene the train builds.
`solve` takes the focal length from the lens data, or else searches it (square pixels, principal point at the
image centre, then let free if that helps the held-out points: Commons
photos are often cropped), solves the pose with every point but the held-out ones,
checks them with RANSAC, adds one radial distortion term if it helps the
held-out points, and reports each held-out point's error in pixels and in
centimetres on the train at that point's distance. It writes the camera
to spec.json `views` as `match-<photo>` (rendered) and `match-<photo>-flat`
(unlit paint colours, for edges), and to `classes/<code>/match/<photo>.solved.json`.
It fails if any held-out point is off by more than TOLERANCE_CM.

Depth: a camera solved from points on one plane (the bodyside's window
corners) fits that plane to centimetres and can still put the nose
anywhere along the line of sight. So every solve reports its conditioning:
how flat the fitted points are (the smallest singular value of the centred
point cloud over the largest), how many lie off the bodyside's plane, and,
from the solve's own covariance (the Jacobian of the reprojection in pose
and focal length, scaled by the fit's rms, at least half a pixel), the 1
sigma uncertainty in centimetres of where the face and nose points
(lamps, windscreens, gangway frame, nose tip) project. Held-out face
points are only scored when that is under FACE_SIGMA_CM; otherwise they
are reported as "not scored" and the solve asks for off-plane points
(axlebox covers, bogie frame ends, the far side, the face itself).

Lens data: the focal length is always the photo's own, held within
lens.ALLOWED of what classes/<code>/lens.json records for the ref's Commons
file (lens.py), or else of the file's EXIF with whatever the match file's
`exif` says over it (`focal35mm`, `width`, `height`, the original's: a
downscaled copy often says its own). A `"focalPx"` number more than
lens.LIMIT off it is ignored. With none, the solve says so, finds the focal
length itself (or takes `"focalPx"` on trust), reports how uncertain it is,
and fails unless the fitted points reach lens.LONG_M along the train and
pin it to lens.LIMIT.

`overlay` takes the two renders and writes, into the out dir:
<code>-<photo>-outline.png (the model's edges as thin lines on the photo),
-render.png (photo | render side by side) and -blend.png (half and half),
with the photo's brightness evened out unless --raw.
"""

import json
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import even  # noqa: E402
import lens  # noqa: E402
from landmarks import Scene, landmarks  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
# Held-out points must land within this on the train. A pixel on these
# photos is 1-3 cm at the cab; a feature placed 5 cm out reads as wrong
# beside the photo, and is still well clear of picking error (about a
# pixel) and of the model's own tolerance (the elevation check, 6 cm).
TOLERANCE_CM = 6.0
# A face point is scored only if the solve pins where it projects to this
# (1 sigma): a third of the tolerance, so a real 6 cm error stands out.
FACE_SIGMA_CM = TOLERANCE_CM / 3
FACE = ("lamp", "screen", "gangway", "nose")
RENDER_WIDTH = 1600
# Between the middles of the two rail heads: standard gauge plus one BS95R head (70 mm)
RAIL_CENTRES = 1.505
FLIP = np.diag([1.0, -1.0, -1.0])


def class_dir(code):
    return os.path.join(ROOT, "classes", code)


def scene_for(train, workdir):
    if not os.path.exists(os.path.join(workdir, "scene.json")):
        subprocess.run(["bun", os.path.join(ROOT, "pipeline", "isolated.ts"), train, workdir], check=True)
    return workdir


def camera_matrix(f, w, h):
    return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], dtype=np.float64)


def pose(obj, img, K, dist=None):
    ok, rvec, tvec = cv2.solvePnP(obj, img, K, dist, flags=cv2.SOLVEPNP_SQPNP)
    if not ok:
        return None
    rvec, tvec = cv2.solvePnPRefineLM(obj, img, K, dist, rvec, tvec)
    proj, _ = cv2.projectPoints(obj, rvec, tvec, K, dist)
    err = np.linalg.norm(proj.reshape(-1, 2) - img, axis=1)
    return rvec, tvec, float(np.sqrt((err ** 2).mean()))


def solve_camera(obj, img, w, h, within=None):
    """Focal length by search (between `within`'s two, when given), then pose; returns (K, dist, rvec, tvec, rms)."""
    low, high = within or (0.3 * w, 10 * w)
    best = None
    for f in np.geomspace(low, high, 160):
        r = pose(obj, img, camera_matrix(f, w, h))
        if r and (best is None or r[2] < best[1][2]):
            best = (f, r)
    lo, hi = max(best[0] / 1.05, low), min(best[0] * 1.05, high)
    for _ in range(40):
        a, b = lo + (hi - lo) * 0.382, lo + (hi - lo) * 0.618
        ra, rb = pose(obj, img, camera_matrix(a, w, h)), pose(obj, img, camera_matrix(b, w, h))
        if ra[2] < rb[2]:
            hi = b
        else:
            lo = a
    f = (lo + hi) / 2
    K = camera_matrix(f, w, h)
    rvec, tvec, rms = pose(obj, img, K)
    return K, np.zeros(5), rvec, tvec, rms


def free_principal(obj, img, K, w, h):
    """Principal point solved too, with the focal length and pose: a photo
    cropped off-centre (Commons uploads often are) has its optical centre
    elsewhere than the middle of the frame."""
    flags = (cv2.CALIB_USE_INTRINSIC_GUESS | cv2.CALIB_FIX_ASPECT_RATIO | cv2.CALIB_ZERO_TANGENT_DIST
             | cv2.CALIB_FIX_K1 | cv2.CALIB_FIX_K2 | cv2.CALIB_FIX_K3)
    rms, K2, dist, rvecs, tvecs = cv2.calibrateCamera([obj.astype(np.float32)], [img.astype(np.float32)], (w, h),
                                                     K.copy(), np.zeros(5), flags=flags)
    return K2, dist.reshape(-1), rvecs[0], tvecs[0], rms


def with_distortion(obj, img, K, w, h):
    """One radial term (k1), focal and pose refined together."""
    flags = (cv2.CALIB_USE_INTRINSIC_GUESS | cv2.CALIB_FIX_PRINCIPAL_POINT | cv2.CALIB_FIX_ASPECT_RATIO
             | cv2.CALIB_ZERO_TANGENT_DIST | cv2.CALIB_FIX_K2 | cv2.CALIB_FIX_K3)
    rms, K2, dist, rvecs, tvecs = cv2.calibrateCamera([obj.astype(np.float32)], [img.astype(np.float32)], (w, h),
                                                     K.copy(), np.zeros(5), flags=flags)
    return K2, dist.reshape(-1), rvecs[0], tvecs[0], rms


def errors(names, obj, img, K, dist, rvec, tvec):
    proj, _ = cv2.projectPoints(obj, rvec, tvec, K, dist)
    proj = proj.reshape(-1, 2)
    R, _ = cv2.Rodrigues(rvec)
    out = {}
    for n, o, i, p in zip(names, obj, img, proj):
        px = float(np.linalg.norm(p - i))
        depth = float((R @ o + tvec.reshape(3))[2])
        out[n] = {"px": round(px, 2), "cm": round(px * depth / K[0, 0] * 100, 2), "projected": [round(float(p[0]), 1), round(float(p[1]), 1)]}
    return out


def on_centre_line(scene_dir, picks, obj, img, K, dist, rvec, tvec):
    """The pose refined so that each pick also lies on the nose's centre-line
    profile: each round pairs a pick with the profile's point nearest it as
    now projected, and solves again with those pairs added, until they settle."""
    sc = Scene(scene_dir)
    prof = np.array([(x, 0.0, z) for z in np.arange(0.2, 4.0, 0.005) if (x := sc.nose_x(z, 0.0)) is not None])
    picks = np.array(picks, dtype=np.float64)
    for _ in range(30):
        uv, _ = cv2.projectPoints(prof, rvec, tvec, K, dist)
        uv = uv.reshape(-1, 2)
        near = [int(np.argmin(np.linalg.norm(uv - q, axis=1))) for q in picks]
        rvec, tvec = cv2.solvePnPRefineLM(np.vstack([obj, prof[near]]), np.vstack([img, picks]), K, dist, rvec, tvec)
    uv, _ = cv2.projectPoints(prof, rvec, tvec, K, dist)
    uv = uv.reshape(-1, 2)
    off = [round(float(np.min(np.linalg.norm(uv - q, axis=1))), 1) for q in picks]
    return rvec, tvec, off


def blender_camera(K, rvec, tvec, w, h):
    """The solved camera as Blender wants it: camera-to-world matrix, lens
    on a 36 mm sensor, and the lens shift that puts the principal point
    where it was (in units of the image width)."""
    R, _ = cv2.Rodrigues(rvec)
    world_to_cam = np.eye(4)
    world_to_cam[:3, :3] = FLIP @ R
    world_to_cam[:3, 3] = FLIP @ tvec.reshape(3)
    shift = [float((w / 2 - K[0, 2]) / w), float((K[1, 2] - h / 2) / w)]
    return np.linalg.inv(world_to_cam).tolist(), float(K[0, 0] / w * 36.0), shift


def exif_focal(path, w, h, given=None):
    """The focal length in this copy's pixels from its own EXIF: (px, note), or
    (None, why not). For a photo lens.json has no record of."""
    info = {}
    try:
        ex = Image.open(path).getexif()
        sub = ex.get_ifd(0x8769)
        info = {"camera": f"{ex.get(0x10F, '')} {ex.get(0x110, '')}".strip("\0 "), "zoom": sub.get(0xA404), "focal35mm": sub.get(0xA405),
                "focalMm": sub.get(0x920A), "width": sub.get(0xA002), "height": sub.get(0xA003),
                "planeRes": sub.get(0xA20E), "planeUnit": sub.get(0xA210)}
    except Exception:
        pass
    # What the match file says wins: a downscaled copy keeps the original's focal plane resolution, but its own
    # pixel size is often written over the original's, so only the match file's `exif` knows the original's width.
    info = {**{k: v for k, v in info.items() if v}, **(given or {})}
    if not info.get("focal35mm") and not (info.get("focalMm") and info.get("planeRes")):
        return None, "no EXIF in the file or the match file"
    W, H = info.get("width") or w, info.get("height") or h
    if not lens.same_shape((w, h), (W, H)):
        return None, f"the copy ({w}x{h}) has other proportions than the original ({W}x{H}): cropped"
    mm = {2: 25.4, 3: 10.0, 4: 1.0}.get(int(info.get("planeUnit") or 2), 25.4)
    number = lambda k: float(info[k]) if info.get(k) else None
    rec = {"size": [W, H], "camera": info.get("camera"), "f35": number("focal35mm"), "focalMm": number("focalMm"),
           "planeRes": [float(info["planeRes"]), mm] if info.get("planeRes") else None, "zoom": number("zoom")}
    if not rec["f35"] and W == w and not (given or {}).get("width"):
        # The plane resolution is the original's; with no original width it can't be scaled to this copy.
        sensor = w / rec["planeRes"][0] * mm
        if sensor < 10.0:
            return None, f"EXIF makes a {sensor:.1f} mm wide sensor at this copy's {w} px: a downscaled copy; give the original's width in the match file's exif"
    got = lens.focal(rec)
    if got["f"] is None:
        return None, got["how"]
    return got["f"] * w / W, f"EXIF {got['how']}, original {W}x{H}, scaled by {w / W:.4f}"


def lens_of(code, ref, m, path, w, h):
    """({f, high, how} from this photo's lens data in the copy's pixels, or None; why none)."""
    _, rec = lens.record(code, ref.get("commons"), ref.get("file"))
    why = None
    if rec:
        got = lens.for_copy(rec, (w, h))
        if got["f"]:
            return got, None
        why = got["how"]
    f, note = exif_focal(path, w, h, m.get("exif"))
    return ({"f": f, "high": f, "how": note}, None) if f else (None, why or note)


def rail_miss(rails, K, dist, rvec, tvec):
    """How far (px) each pick on a rail lies from that rail as the camera sees it."""
    out = []
    for side, picks in rails.items():
        across = RAIL_CENTRES / 2 * (-1 if side == "near" else 1)
        a, b = cv2.projectPoints(np.array([[1.0, across, 0], [3.0, across, 0]]), rvec, tvec, K, dist)[0].reshape(2, 2)
        d = (b - a) / np.linalg.norm(b - a)
        q = np.array(picks, float) - a
        out += list(d[0] * q[:, 1] - d[1] * q[:, 0])
    return np.array(out)


def rails_reach(rails, K, dist, rvec, tvec):
    """How far back from the nose tip (m) each rail pick's ray meets the rail head's height."""
    R = cv2.Rodrigues(rvec)[0]
    C = -R.T @ tvec.reshape(3)
    uv = np.array([p for picks in rails.values() for p in picks], float)
    rays = cv2.undistortPoints(uv.reshape(-1, 1, 2), K, dist).reshape(-1, 2)
    rays = np.c_[rays, np.ones(len(rays))] @ R
    return C[0] - C[2] / rays[:, 2] * rays[:, 0]


def with_rails(obj, img, rails, K, dist, rvec, tvec, within=None):
    """The pose refined on the points and the rails together, the focal length too where `within` gives it room."""
    from scipy.optimize import least_squares

    def camera(q):
        k = K.copy()
        if within:
            k[0, 0] = k[1, 1] = q[6]
        return k

    def miss(q):
        k = camera(q)
        uv = cv2.projectPoints(obj, q[:3], q[3:6], k, dist)[0].reshape(-1, 2)
        return np.r_[(uv - img).ravel(), rail_miss(rails, k, dist, q[:3], q[3:6])]

    start = np.r_[rvec.reshape(3), tvec.reshape(3)]
    low, high = np.full(6, -np.inf), np.full(6, np.inf)
    if within:
        start = np.r_[start, np.clip(K[0, 0], *within)]
        low, high = np.r_[low, within[0]], np.r_[high, within[1]]
    q = least_squares(miss, start, bounds=(low, high), loss="soft_l1", f_scale=3.0,
                      x_scale=[.05, .05, .05, .2, .2, 1, 100][:len(start)]).x
    return camera(q), q[:3].reshape(3, 1), q[3:6].reshape(3, 1)


def focal_sigma(obj, rms, K, dist, rvec, tvec, rails=None):
    """1 sigma of the focal length, as a fraction, from the fit's own covariance over pose and focal length."""
    p = np.concatenate([rvec.reshape(3), tvec.reshape(3), [K[0, 0], K[0, 2], K[1, 2]]])
    steps = [1e-6] * 3 + [1e-5] * 3 + [K[0, 0] * 1e-6]
    def seen(p):
        uv = project_params(obj, p, K, dist)
        if not rails:
            return uv
        k = K.copy()
        k[0, 0] = k[1, 1] = p[6]
        return np.r_[uv, rail_miss(rails, k, dist, p[:3], p[3:6])]

    J = np.array([(seen(p + d) - seen(p - d)) / (2 * d[i])
                  for i, d in ((i, np.eye(9)[i] * s) for i, s in enumerate(steps))]).T
    cov = max(float(rms), 0.5) ** 2 * np.linalg.pinv(J.T @ J)
    return float(np.sqrt(cov[6, 6]) / K[0, 0])


def project_params(obj, p, K, dist):
    """Projection with pose, focal and principal point taken from p:
    [rvec, tvec, f, cx, cy]."""
    k = K.copy()
    k[0, 0] = k[1, 1] = p[6]
    k[0, 2], k[1, 2] = p[7], p[8]
    proj, _ = cv2.projectPoints(obj, p[:3], p[3:6], k, dist)
    return proj.reshape(-1)


def front_and_back(errs, marks):
    """The errors (cm) of the points on the front, and of those lens.LONG_M or more back along the train."""
    back = [v["cm"] for n, v in errs.items() if marks[n][0] >= lens.LONG_M]
    front = [v["cm"] for n, v in errs.items() if marks[n][0] < lens.LONG_M]
    return front, back


def summary(cm):
    return f"{len(cm)} points, rms {np.sqrt(np.mean(np.square(cm))):.1f} cm, worst {max(cm):.1f} cm" if cm else "none"


def conditioning(fit_obj, rms, K, dist, rvec, tvec, probes, free, side_y):
    """How well the solve pins depth: the fitted points' flatness, how many
    lie off the bodyside's plane, and the 1 sigma (cm) of each probe point's
    projection from the solve's covariance over the parameters it solved
    (`free`: indices into [rvec, tvec, f, cx, cy])."""
    centred = fit_obj - fit_obj.mean(axis=0)
    sv = np.linalg.svd(centred, compute_uv=False)
    flat = float(sv[-1] / sv[0]) if sv[0] > 0 else 0.0
    off = int(sum(abs(abs(o[1]) - side_y) > 0.08 for o in fit_obj))
    p = np.concatenate([rvec.reshape(3), tvec.reshape(3), [K[0, 0], K[0, 2], K[1, 2]]])
    steps = np.array([1e-6] * 3 + [1e-5] * 3 + [K[0, 0] * 1e-6, 1e-3, 1e-3])

    def jac(obj):
        cols = []
        for i in free:
            d = np.zeros(9)
            d[i] = steps[i]
            cols.append((project_params(obj, p + d, K, dist) - project_params(obj, p - d, K, dist)) / (2 * steps[i]))
        return np.array(cols).T

    J = jac(fit_obj)
    sigma = max(float(rms), 0.5)
    cov = sigma ** 2 * np.linalg.pinv(J.T @ J)
    R, _ = cv2.Rodrigues(rvec)
    out = {}
    for name, o in probes.items():
        Jp = jac(np.array([o], dtype=np.float64))
        px = float(np.sqrt(max(np.linalg.eigvalsh(Jp @ cov @ Jp.T))))
        depth = float((R @ np.array(o) + tvec.reshape(3))[2])
        out[name] = round(px * depth / K[0, 0] * 100, 2)
    return {"flatness": round(flat, 4), "offPlane": off, "faceSigmaCm": out}


def solve(code, photo, train):
    base = class_dir(code)
    m = json.load(open(os.path.join(base, "match", f"{photo}.json")))
    ev = json.load(open(os.path.join(base, "evidence.json")))
    ref = ev["refs"][m["ref"]]
    image = Image.open(os.path.join(base, ref["file"]))
    w, h = image.size
    scene_dir = scene_for(train, os.path.join(ROOT, "out", "match", train))
    marks = landmarks(scene_dir, m.get("side", "near"), m.get("model"), m.get("modelFace"))
    missing = [n for n in m["points"] if n not in marks]
    if missing:
        raise SystemExit(f"no such landmarks: {missing}")
    names = list(m["points"])
    fit = [n for n in names if n not in m.get("holdout", [])]
    held = [n for n in names if n in m.get("holdout", [])]
    O = lambda ns: np.array([marks[n] for n in ns], dtype=np.float64)
    I = lambda ns: np.array([m["points"][n] for n in ns], dtype=np.float64)
    given = m.get("focalPx")
    given = None if given == "exif" else given
    real, why = lens_of(code, ref, m, os.path.join(base, ref["file"]), w, h)
    if real:
        high = real["high"] or real["f"] * 10
        print(f"  lens data: {real['f']:.0f}{f'-{high:.0f}' if high > real['f'] * 1.01 else ''} px ({real['how']})")
        if given and abs(lens.miss(given, real)) > lens.LIMIT:
            print(f'  WARNING: "focalPx": {given:.0f} is {lens.miss(given, real):+.0%} off the lens data: ignored')
        K, dist, rvec, tvec, rms = solve_camera(O(fit), I(fit), w, h, (real["f"] * (1 - lens.ALLOWED), high * (1 + lens.ALLOWED)))
        if not real["f"] * (1.002 - lens.ALLOWED) < K[0, 0] < high * (0.998 + lens.ALLOWED):
            print("  WARNING: held at the limit of the lens data, and the points pull past it: check the picks and the model")
    elif given:
        print(f'  WARNING: NO LENS DATA ({why}): "focalPx": {given:.0f} is taken on trust')
        K = camera_matrix(given, w, h)
        dist = np.zeros(5)
        rvec, tvec, rms = pose(O(fit), I(fit), K)
    else:
        print(f"  WARNING: NO LENS DATA ({why}): the focal length is worked out from the points alone")
        K, dist, rvec, tvec, rms = solve_camera(O(fit), I(fit), w, h)
    # Only a focal length found from the points may take the principal point and distortion with it
    searched = not real and not given
    rails = m.get("rails")
    # How far the focal length may move as the rails are fitted
    within = (real["f"] * (1 - lens.ALLOWED), (real["high"] or real["f"] * 10) * (1 + lens.ALLOWED)) if real \
        else None if given else (0.3 * w, 10 * w)
    result = {"photo": photo, "size": [w, h], "fit": fit, "holdout": held, "rmsFit": round(rms, 2)}
    # RANSAC on the fitted points: anything it calls an outlier is flagged.
    ok, _, _, inliers = cv2.solvePnPRansac(O(fit), I(fit), K, None, reprojectionError=max(4.0, 0.004 * w), iterationsCount=500)
    inl = set(int(i) for i in inliers.reshape(-1)) if ok and inliers is not None else set(range(len(fit)))
    result["outliers"] = [fit[i] for i in range(len(fit)) if i not in inl]
    # With enough points, let the principal point go free (a cropped photo),
    # kept if it helps the held-out points.
    Kp = None
    if len(fit) >= 9 and searched:
        try:
            Kp, distp, rvecp, tvecp, rmsp = free_principal(O(fit), I(fit), K, w, h)
        except cv2.error as e:
            # OpenCV refuses when the optimum leaves the image: keep it centred.
            print(f"  principal point left at the centre: {str(e).splitlines()[-1][:80]}")
            Kp = None
    if len(fit) >= 9 and searched and Kp is not None:
        e0 = errors(held, O(held), I(held), K, dist, rvec, tvec)
        ep = errors(held, O(held), I(held), Kp, distp, rvecp, tvecp)
        inside = 0 <= Kp[0, 2] < w and 0 <= Kp[1, 2] < h and Kp[0, 0] > 0
        # A principal point solved off the image is a degenerate fit, never a crop.
        if held and inside and max(v["cm"] for v in ep.values()) < max(v["cm"] for v in e0.values()):
            K, dist, rvec, tvec, rms = Kp, distp, rvecp, tvecp, rmsp
            result["principalPoint"] = "free: it improves the held-out points (the photo is likely cropped)"
    if len(fit) >= 8 and searched:
        try:
            K2, dist2, rvec2, tvec2, rms2 = with_distortion(O(fit), I(fit), K, w, h)
        except cv2.error as e:
            print(f"  no distortion term: {str(e).splitlines()[-1][:80]}")
            K2 = None
        e1 = errors(held, O(held), I(held), K, dist, rvec, tvec)
        e2 = errors(held, O(held), I(held), K2, dist2, rvec2, tvec2) if K2 is not None else None
        if K2 is not None and held and max(v["cm"] for v in e2.values()) < max(v["cm"] for v in e1.values()) and abs(dist2[0]) < 0.5:
            K, dist, rvec, tvec, rms = K2, dist2, rvec2, tvec2, rms2
            result["distortion"] = "k1 kept: it improves the held-out points"
    if rails:
        K, rvec, tvec = with_rails(O(fit), I(fit), rails, K, dist, rvec, tvec, within)
        proj, _ = cv2.projectPoints(O(fit), rvec, tvec, K, dist)
        rms = float(np.sqrt((np.linalg.norm(proj.reshape(-1, 2) - I(fit), axis=1) ** 2).mean()))
    if m.get("centreLine"):
        rvec, tvec, off = on_centre_line(scene_dir, m["centreLine"], O(fit), I(fit), K, dist, rvec, tvec)
        proj, _ = cv2.projectPoints(O(fit), rvec, tvec, K, dist)
        rms = float(np.sqrt((np.linalg.norm(proj.reshape(-1, 2) - I(fit), axis=1) ** 2).mean()))
        result["centreLineOff"] = off
        print(f"  on the centre line: {len(off)} picks, off by {off} px")
    back_rails = 0.0
    if rails:
        off = rail_miss(rails, K, dist, rvec, tvec)
        back_rails = float(rails_reach(rails, K, dist, rvec, tvec).max())
        result["railRms"] = round(float(np.sqrt((off ** 2).mean())), 2)
        print(f"  rails: {len(off)} picks, rms {result['railRms']} px, reaching {back_rails:.0f} m back")
    result["rmsFit"] = round(float(rms), 2)
    result["focalPx"] = round(float(K[0, 0]), 1)
    result["principal"] = [round(float(K[0, 2]), 1), round(float(K[1, 2]), 1)]
    result["k1"] = round(float(dist[0]), 4)
    result["fitErrors"] = errors(fit, O(fit), I(fit), K, dist, rvec, tvec)
    result["heldOut"] = errors(held, O(held), I(held), K, dist, rvec, tvec)
    # Depth: can this camera judge the face at all?
    side_y = abs(marks["door0-front-bottom"][1]) if "door0-front-bottom" in marks else 1.35
    probes = {n: v for n, v in marks.items() if n.startswith(FACE) or n in (m.get("modelFace") or {})}
    free = list(range(6)) + ([6] if searched else []) + ([7, 8] if "principalPoint" in result else [])
    cond = conditioning(O(fit), rms, K, dist, rvec, tvec, probes, free, side_y)
    worst_face = max(cond["faceSigmaCm"].values(), default=0.0)
    cond["faceScored"] = bool(probes) and bool(worst_face <= FACE_SIGMA_CM)
    result["conditioning"] = cond
    is_face = lambda n: n.startswith(FACE) or n in (m.get("modelFace") or {})
    scored = {n: v for n, v in result["heldOut"].items() if cond["faceScored"] or not is_face(n)}
    result["notScored"] = [n for n in result["heldOut"] if n not in scored]
    worst = max((v["cm"] for v in scored.values()), default=0.0)
    result["worstHeldOutCm"] = float(worst)
    result["lens"] = {"focalPx": round(real["f"], 1), "how": real["how"]} if real else None
    # A range too wide to hold the fit to is no better than none
    loose = not real or not real["high"] or real["high"] > real["f"] * (1 + 2 * lens.ALLOWED)
    short = False
    if loose:
        sigma = focal_sigma(O(fit), rms, K, dist, rvec, tvec, rails)
        reach = float(max(O(fit)[:, 0].max(), back_rails) - O(fit)[:, 0].min())
        result["focalSigma"] = round(sigma, 3)
        short = not real and (reach < lens.LONG_M or sigma > lens.LIMIT)
        print(f"  focal length known to {sigma:.0%} (1 sigma) from points reaching {reach:.1f} m along the train"
              + (f": NOT ENOUGH, add points {lens.LONG_M:.0f} m or more apart along it" if short else ""))
    result["ok"] = bool(worst <= TOLERANCE_CM and not short)
    matrix, lens_mm, shift = blender_camera(K, rvec, tvec, w, h)
    rw = min(RENDER_WIDTH, w)
    rh = round(h * rw / w)
    result["camera"] = {"matrix": matrix, "lens": lens_mm, "shift": shift, "size": [rw, rh], "k1": float(dist[0])}
    json.dump(result, open(os.path.join(base, "match", f"{photo}.solved.json"), "w"), indent=1)
    spec_path = os.path.join(base, "spec.json")
    spec = json.load(open(spec_path))
    views = spec.setdefault("views", {})
    # What else a view says of its photo (its sun, what stood round, a bank of cloud) is kept: only the camera is solved.
    views[f"match-{photo}"] = {**views.get(f"match-{photo}", {}), "matrix": matrix, "lens": lens_mm, "shift": shift, "size": [rw, rh]}
    views[f"match-{photo}-flat"] = {**views.get(f"match-{photo}-flat", {}), "matrix": matrix, "lens": lens_mm, "shift": shift, "size": [rw, rh], "flat": True}
    json.dump(spec, open(spec_path, "w"), indent=1)
    print(f"{code} {photo}: focal {result['focalPx']} px, k1 {result['k1']}, fit rms {result['rmsFit']} px over {len(fit)} points")
    if result["outliers"]:
        print(f"  RANSAC outliers: {', '.join(result['outliers'])}")
    c = result["conditioning"]
    print(f"  conditioning: flatness {c['flatness']} (0 = one plane), {c['offPlane']} of {len(fit)} fitted points off the bodyside's plane, "
          f"face 1 sigma up to {max(c['faceSigmaCm'].values(), default=0):.1f} cm (scored under {FACE_SIGMA_CM:.0f} cm): "
          f"{'face scored' if c['faceScored'] else 'face NOT scored: add points off the bodyside plane'}")
    front, back = front_and_back({**result["fitErrors"], **result["heldOut"]}, marks)
    print(f"  on the front: {summary(front)}")
    print(f"  along the train, {lens.LONG_M:.0f} m or more back: {summary(back)}")
    if not any(marks[n][0] >= lens.LONG_M for n in fit) and back_rails < lens.LONG_M:
        print(f"  WARNING: every fitted point is on the front, so nothing holds the camera's aim along the train, "
              f"whatever its lens: add points or trace rails {lens.LONG_M:.0f} m or more back")
    for n, v in result["heldOut"].items():
        tag = "  (not scored: depth unconstrained)" if n in result["notScored"] else ""
        print(f"  held out {n:26s} {v['px']:6.1f} px  {v['cm']:6.1f} cm{tag}")
    print(f"  {'ok' if result['ok'] else 'FAIL'}: worst held-out {worst} cm (tolerance {TOLERANCE_CM} cm)"
          + (", focal length not pinned" if short else ""))
    return result


def edges(flat):
    """Where a flat render's paint colour changes or the train ends, and where the train is."""
    rgb, alpha = flat[:, :, :3], flat[:, :, 3] > 128
    edge = np.zeros(alpha.shape, bool)
    for axis in (0, 1):
        d = np.abs(np.diff(rgb, axis=axis)).max(axis=2) > 14
        da = np.diff(alpha.astype(np.int8), axis=axis) != 0
        e = d | da
        if axis == 0:
            edge[1:, :] |= e
        else:
            edge[:, 1:] |= e
    return edge, alpha


def overlay(code, photo, prefix, outdir, raw=False):
    base = class_dir(code)
    m = json.load(open(os.path.join(base, "match", f"{photo}.json")))
    solved = json.load(open(os.path.join(base, "match", f"{photo}.solved.json")))
    ev = json.load(open(os.path.join(base, "evidence.json")))
    photo_img = Image.open(os.path.join(base, ev["refs"][m["ref"]]["file"])).convert("RGB")
    w, h = photo_img.size
    real, _ = lens_of(code, ev["refs"][m["ref"]], m, os.path.join(base, ev["refs"][m["ref"]]["file"]), w, h)
    off = lens.miss(solved["focalPx"] * w / solved.get("size", [w])[0], real) if real else 0
    if abs(off) > lens.LIMIT:
        print(f"WARNING: {photo}'s camera has a focal length {off:+.0%} off its photo's lens data: solve it again")
    k1 = solved["camera"]["k1"]
    if abs(k1) > 1e-6:
        a = np.asarray(photo_img)
        K = camera_matrix(solved["focalPx"], w, h)
        K[0, 2], K[1, 2] = solved["principal"]
        a = cv2.undistort(a, K, np.array([k1, 0, 0, 0, 0]))
        photo_img = Image.fromarray(a)
    rw, rh = solved["camera"]["size"]
    photo_img = photo_img.resize((rw, rh), Image.LANCZOS)
    if not raw:
        photo_img = even.evened(photo_img)
    render = Image.open(f"{prefix}-match-{photo}.png").convert("RGBA").resize((rw, rh), Image.LANCZOS)
    flat = np.asarray(Image.open(f"{prefix}-match-{photo}-flat.png").convert("RGBA").resize((rw, rh), Image.NEAREST)).astype(np.int32)
    edge, _ = edges(flat)
    outline = np.asarray(photo_img).copy()
    outline[edge] = (0, 255, 255)
    os.makedirs(outdir, exist_ok=True)
    out = Image.fromarray(outline)
    d = ImageDraw.Draw(out)
    marks = solved["fitErrors"] | solved["heldOut"]
    for n, (u, v) in m["points"].items():
        s = rw / w
        colour = (255, 60, 60) if n in solved["holdout"] else (255, 255, 0)
        d.ellipse([u * s - 4, v * s - 4, u * s + 4, v * s + 4], outline=colour, width=2)
        pu, pv = marks[n]["projected"]
        d.line([u * s, v * s, pu * s, pv * s], fill=colour, width=2)
    out.save(os.path.join(outdir, f"{code}-{photo}-outline.png"))
    bg = Image.new("RGBA", (rw, rh), (255, 255, 255, 255))
    bg.alpha_composite(render)
    pair = Image.new("RGB", (rw * 2 + 10, rh), "white")
    pair.paste(photo_img, (0, 0))
    pair.paste(bg.convert("RGB"), (rw + 10, 0))
    pair.save(os.path.join(outdir, f"{code}-{photo}-render.png"))
    over = photo_img.convert("RGBA").copy()
    half = render.copy()
    half.putalpha(Image.fromarray((np.asarray(render)[:, :, 3] * 0.5).astype(np.uint8)))
    over.alpha_composite(half)
    over.convert("RGB").save(os.path.join(outdir, f"{code}-{photo}-blend.png"))
    print(f"{code} {photo}: outline, render and blend -> {outdir}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "solve":
        code, photo = sys.argv[2], sys.argv[3]
        if "--train" not in sys.argv:
            raise SystemExit("solve needs --train <class>-<operator>, the train whose scene gives the landmarks")
        train = sys.argv[sys.argv.index("--train") + 1]
        r = solve(code, photo, train)
        sys.exit(0 if r["ok"] else 1)
    elif cmd == "overlay":
        overlay(*sys.argv[2:6], raw="--raw" in sys.argv)
    elif cmd not in ("measure", "surface"):
        raise SystemExit(__doc__)


def measure(code, photo, train):
    """With the solved camera, where each picked bodyside point really is:
    its ray from the camera met with the bodyside plane it lies on, read as
    [x, y] in metres, beside the spec's. This is how a photo measures the
    model back once its camera is known."""
    base = class_dir(code)
    m = json.load(open(os.path.join(base, "match", f"{photo}.json")))
    solved = json.load(open(os.path.join(base, "match", f"{photo}.solved.json")))
    marks = landmarks(scene_for(train, os.path.join(ROOT, "out", "match", train)), m.get("side", "near"), m.get("model"), m.get("modelFace"))
    K = camera_matrix(solved["focalPx"], *solved["size"])
    K[0, 2], K[1, 2] = solved["principal"]
    world_to_cam = np.linalg.inv(np.array(solved["camera"]["matrix"]))
    R = FLIP @ world_to_cam[:3, :3]
    t = FLIP @ world_to_cam[:3, 3]
    C = -R.T @ t
    out = {}
    for n, (u, v) in m["points"].items():
        X = np.array(marks[n])
        ray = R.T @ np.linalg.inv(K) @ np.array([u, v, 1.0])
        if n.startswith(("lamp", "screen", "gangway", "frame")):
            s = (X[0] - C[0]) / ray[0]  # on the face's plane: across and up
            P = C + s * ray
            out[n] = {"model": [round(X[1], 3), round(X[2], 3)], "photo": [round(P[1], 3), round(P[2], 3)], "axes": "z, y"}
        else:
            s = (X[1] - C[1]) / ray[1]  # on the bodyside's plane: along and up
            P = C + s * ray
            out[n] = {"model": [round(X[0], 3), round(X[2], 3)], "photo": [round(P[0], 3), round(P[2], 3)], "axes": "x, y"}
    for n, v in out.items():
        d = [round(b - a, 3) for a, b in zip(v["model"], v["photo"])]
        print(f"  {n:24s} {v['axes']}: model {v['model']} photo {v['photo']}  diff {d}")
    return out


if __name__ == "__main__" and sys.argv[1] == "measure":
    measure(sys.argv[2], sys.argv[3], sys.argv[sys.argv.index("--train") + 1])


def on_surface(code, photo, train, picks):
    """Where picked image points lie on the model's shell: for each, the
    point of the nose or bodyside surface, searched over (z, y), whose
    projection through the solved camera lands on the pick. Returns
    {name: {x, z, y, u, px}}: x back from the tip, z across, y up, u the
    fraction across the face, and px how close the best point projects (a
    large px means the shell itself is not where the photo has it)."""
    from landmarks import Scene

    base = class_dir(code)
    solved = json.load(open(os.path.join(base, "match", f"{photo}.solved.json")))
    if not solved.get("conditioning", {}).get("faceScored", False):
        print(f"  warning: {photo}'s camera does not pin depth at the face (match.py solve reports why); surface points are unreliable")
    sc = Scene(scene_for(train, os.path.join(ROOT, "out", "match", train)))
    K = camera_matrix(solved["focalPx"], *solved["size"])
    K[0, 2], K[1, 2] = solved["principal"]
    world_to_cam = np.linalg.inv(np.array(solved["camera"]["matrix"]))
    R = FLIP @ world_to_cam[:3, :3]
    t = FLIP @ world_to_cam[:3, 3]
    rvec, _ = cv2.Rodrigues(R)
    ys = np.arange(0.3, sc.s["heights"]["roof"], 0.005)
    pts, meta = [], []
    for y in ys:
        hw = sc.half_width(y)
        for z in np.arange(-hw, hw + 1e-9, 0.005):
            x = sc.nose_x(y, z)
            if x is None:
                continue
            pts.append((x, z, y))
            meta.append((y, z, hw))
    P = np.array(pts)
    proj, _ = cv2.projectPoints(P, rvec, t, K, None)
    proj = proj.reshape(-1, 2)
    # Only the surface facing the camera: points nearer it than the shell behind them.
    depth = (R @ P.T + t.reshape(3, 1))[2]
    out = {}
    for name, (u, v) in picks.items():
        d = np.hypot(proj[:, 0] - u, proj[:, 1] - v)
        near = d < max(3.0, d.min() + 1.0)
        i = int(np.argmin(np.where(near, depth, np.inf)))
        y, z, hw = meta[i]
        x = P[i][0]
        out[name] = {"x": round(float(x), 3), "z": round(float(z), 3), "y": round(float(y), 3),
                     "u": round(float(0.5 + z / (2 * sc.half_width(min(y, sc.s["heights"]["cantrail"])))), 3),
                     "px": round(float(d[i]), 1)}
    return out


if __name__ == "__main__" and sys.argv[1] == "surface":
    code, photo = sys.argv[2], sys.argv[3]
    m = json.load(open(os.path.join(class_dir(code), "match", f"{photo}.json")))
    res = on_surface(code, photo, sys.argv[sys.argv.index("--train") + 1], m.get("surface", {}))
    for n, v in res.items():
        print(f"  {n:22s} {v}")
