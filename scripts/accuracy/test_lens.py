"""Checks lens.py on made-up photos and cameras: a crop, a resize, no data,
and points on the front alone solved with the wrong lens.

    python3 scripts/accuracy/test_lens.py
"""

import json
import os
import sys
import tempfile

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lens  # noqa: E402
from bundle import Problem, front_and_back, held, read_lenses  # noqa: E402
import match  # noqa: E402
from match import camera_matrix, focal_sigma, pose, solve_camera  # noqa: E402

W, H = 6000, 4000
F35 = 70.0
F = F35 * np.hypot(W, H) / lens.FILM


def near(a, b, within=1e-3):
    assert abs(a / b - 1) < within, f"{a} is not {b}"


def records():
    base = {"size": [W, H], "camera": "Canon Canon EOS R50", "f35": F35}
    near(lens.focal(base)["f"], F)
    # A resized upload keeps the camera's 35 mm figure; a copy of it scales with its width
    small = lens.focal({**base, "size": [1600, 1067]})
    near(small["f"], F * 1600 / W)
    near(small["high"], small["f"])
    near(lens.for_copy(base, (1280, 853))["f"], F * 1280 / W)
    assert lens.for_copy(base, (1280, 720))["f"] is None, "a copy of another shape is cropped"
    # A crop keeps the whole frame's pixels, so the figure counts on the frame, not on what's left
    wide = lens.focal({**base, "size": [6000, 2500]})
    near(wide["f"], F)
    near(wide["high"], F)
    # A smaller crop of an odd size may also have been resized: a range
    odd = lens.focal({**base, "size": [1854, 1236]})
    near(odd["f"], F * 1854 / W, 2e-3)
    near(odd["high"], F, 2e-3)
    # The focal plane's resolution, on a resized upload
    plane = {"size": [1600, 1067], "camera": "Canon Canon EOS R50", "focalMm": 30, "planeRes": [6825.94, 25.4]}
    near(lens.focal(plane)["f"], 30 * 6825.94 / 25.4 * 1600 / W, 3e-3)
    for nothing in ({}, {"focalMm": 4.0, "camera": "Unheard Of"}):
        got = lens.focal({"size": [W, H], **nothing})
        assert got["f"] is None and got["how"], "no lens data must be said"
    print("records: resize, crop, focal plane and missing data ok")


def view(points, f, C, size=(W, H)):
    """The points' pixels from a camera at C looking at the middle of the train's front."""
    fw = np.array([0, 2.0, 0]) - C
    fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0, 1.0, 0])
    rt /= np.linalg.norm(rt)
    R = np.stack([rt, np.cross(fw, rt), fw])
    K = camera_matrix(f, *size)
    return cv2.projectPoints(points, cv2.Rodrigues(R)[0], -R @ C, K, None)[0].reshape(-1, 2)


def front_only():
    rng = np.random.default_rng(1)
    C = np.array([9.0, 2.2, 22.0])
    front = np.array([[x, y, z] for x in (-1.0, 0.0, 1.0) for y, z in ((1.0, 0.0), (2.2, -0.05), (3.2, -0.2))])
    long = np.vstack([front, [[1.3, y, -z] for y in (1.0, 3.0) for z in (6.0, 12.0, 20.0)]])
    for name, points in (("front", front), ("long", long)):
        uv = view(points, F, C) + rng.normal(0, 3, (len(points), 2))
        short = pose(points, uv, camera_matrix(0.82 * F, W, H))
        K, dist, rvec, tvec, rms = solve_camera(points, uv, W, H, (F * (1 - lens.ALLOWED), F * (1 + lens.ALLOWED)))
        free = solve_camera(points, uv, W, H)
        sigma = focal_sigma(points, free[4], *free[:4])
        print(f"{name}: rms {rms:.1f} px on the lens data, {short[2]:.1f} px at 18% short; focal known to {sigma:.0%} from the points")
        assert abs(K[0, 0] / F - 1) <= lens.ALLOWED + 1e-9
        if name == "front":
            assert short[2] < 2 * max(rms, 3), "the fit alone must not notice: that's why the lens data is held"
            assert sigma > lens.LIMIT
        else:
            assert short[2] > 3 * rms and sigma < lens.LIMIT


def stored():
    with tempfile.TemporaryDirectory() as root:
        base = os.path.join(root, "classes", "T")
        os.makedirs(base)
        size = [1600, 1067]
        views = {f"match-{n}": {"matrix": [], "lens": k * F35, "shift": [0, 0], "size": size} for n, k in (("right", 1.01), ("wrong", 0.82))}
        json.dump({"views": views}, open(os.path.join(base, "spec.json"), "w"))
        json.dump({"A photo.jpg": {"size": [W, H], "f35": F35, "cameras": list(views)}}, open(os.path.join(base, "lens.json"), "w"))
        rows = {r["camera"]: r for r in lens.compare("T", root)}
    near(rows["match-wrong"]["off"] + 1, 0.82, 2e-3)
    assert abs(rows["match-right"]["off"]) < lens.LIMIT < abs(rows["match-wrong"]["off"])
    print("stored cameras: the short one is caught")


def held_in_bundle():
    """bundle.py holds a camera to its lens data however the marks pull."""
    C = np.array([7.0, 2.2, 14.0])
    marks = [("a", "R", [1, 1.0, 0]), ("a", "L", [-1, 1.0, 0]), ("b", "R", [1, 3.0, -0.4]), ("b", "L", [-1, 3.0, -0.4]),
             ("e", "C", [0, 2.0, 0.1])]
    # Marks made with a lens 18% shorter than the data says
    uv = view(np.array([m[2] for m in marks], float), 0.82 * F, C * [0.82, 1, 0.82])
    data = {"front": {"reference": "p", "width": ["a", 2.0], "zero": "a"},
            "photos": {"p": {"file": "A-photo.jpg", "size": [W, H], "f35": F35, "from": 25}},
            "points": [["p", n, side, float(u), float(v), 3] for (n, side, _), (u, v) in zip(marks, uv)]}
    read_lenses(data, "no-such-class")
    prob = Problem(data)
    p = prob.solve().x
    f = prob.cam(p, "p")[6]
    low, high = held(data["photos"]["p"])
    assert low - 1 <= f <= high + 1, f"solved {f:.0f} px outside {low:.0f} to {high:.0f}"
    front, back = front_and_back(prob, p, "p")
    assert len(front) == len(marks) and not back, "marks all on the front must be told apart from ones along the train"
    print(f"bundle: held at {f / F:.2f} of the lens data's focal length")


def aimed_on_the_front():
    """A camera aimed on the front alone can be right there and wrong along the train, with the right lens."""
    C = np.array([7.0, 2.2, 14.0])
    where = {f"f{i}": np.array([x, y, 0.3 * (x != 0)]) for i, (x, y) in enumerate((x, y) for x in (-1, 0, 1) for y in (1, 3))}
    where |= {f"s{i}": np.array([1.3, y, -z]) for i, (y, z) in enumerate((y, z) for y in (1, 3) for z in (12, 20))}
    X = np.array(list(where.values()), float)
    uv = view(X, F, C)
    # The pose turned 2 degrees about a point on the front
    ok, rv, tv = cv2.solvePnP(X, uv, camera_matrix(F, W, H), None, flags=cv2.SOLVEPNP_SQPNP)
    R = cv2.Rodrigues(rv)[0]
    turned = R @ cv2.Rodrigues(np.array([0, np.radians(2), 0]))[0]
    pivot = np.array([0, 2.0, 0])
    errs = match.errors(list(where), X, uv, camera_matrix(F, W, H), np.zeros(5), cv2.Rodrigues(turned)[0],
                        R @ pivot + tv.ravel() - turned @ pivot)
    # match.py's frame has x back from the nose
    front, back = match.front_and_back(errs, {n: (-v[2], v[0], v[1]) for n, v in where.items()})
    print(f"aim: 2 degrees out is up to {max(front):.0f} cm on the front, {max(back):.0f} cm along the train")
    assert len(back) == 4 and max(back) > 3 * max(front)


def rails():
    """With no lens data and points on the front alone, rails traced far back give the focal length and the aim."""
    rng = np.random.default_rng(2)
    front = np.array([[back, across, up] for back, across in ((0.0, -1.0), (0.05, 0.0), (0.2, 1.0)) for up in (1.0, 2.2, 3.2)])
    back = np.array([[20.0, -1.35, 1.0], [20.0, -1.35, 3.0]])
    C = np.array([-18.0, -9.0, 2.6])
    fw = np.array([2.0, 0, 2.0]) - C
    fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0, 0, 1.0])
    rt /= np.linalg.norm(rt)
    R = np.stack([rt, np.cross(fw, rt), fw])
    rvec, tvec = cv2.Rodrigues(R)[0], -R @ C
    K = camera_matrix(F, W, H)
    see = lambda X: cv2.projectPoints(X, rvec, tvec, K, None)[0].reshape(-1, 2)
    traced = {side: see(np.array([[x, sign * match.RAIL_CENTRES / 2, 0] for x in np.linspace(0, 30, 20)])) + rng.normal(0, 2, (20, 2))
              for side, sign in (("near", -1), ("far", 1))}
    uv = see(front) + rng.normal(0, 3, (len(front), 2))
    free = solve_camera(front, uv, W, H)
    fit = match.with_rails(front, uv, traced, free[0], free[1], free[2], free[3], (0.3 * W, 10 * W))
    errs = []
    for k, rv, tv in ((free[0], free[2], free[3]), fit):
        miss = np.linalg.norm(cv2.projectPoints(back, rv, tv, k, None)[0].reshape(-1, 2) - see(back), axis=1)
        errs.append((abs(k[0, 0] / F - 1), miss.max()))
    sigmas = [focal_sigma(front, free[4], free[0], free[1], free[2], free[3], r) for r in (None, traced)]
    print(f"rails: focal off {errs[0][0]:.0%} without, {errs[1][0]:.0%} with; 20 m back off {errs[0][1]:.0f} px, then {errs[1][1]:.0f}; "
          f"sigma {sigmas[0]:.0%}, then {sigmas[1]:.0%}")
    assert errs[1][1] < errs[0][1] and sigmas[1] < sigmas[0] / 2
    assert max(match.rails_reach(traced, fit[0], np.zeros(5), fit[1], fit[2])) > lens.LONG_M


if __name__ == "__main__":
    records()
    front_only()
    stored()
    held_in_bundle()
    aimed_on_the_front()
    rails()
    print("ok")
