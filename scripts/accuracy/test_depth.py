"""Checks depth.py and lines.py on cameras made up, then solved by match.py
from noisy points, as hand-picked ones are:

    python3 scripts/accuracy/test_depth.py
"""

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from depth import depths  # noqa: E402
from lines import differences  # noqa: E402
from match import blender_camera, camera_matrix, solve_camera  # noqa: E402

W, H = 4000, 3000
rng = np.random.default_rng(5)


def camera(eye):
    """A camera at `eye` looking at the nose: what it sees, and it as match.py would solve it from 14 points."""
    fwd = np.array([0.0, 0.0, 1.5]) - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    R = np.array([right, np.cross(fwd, right), fwd])
    rvec, tvec, K = cv2.Rodrigues(R)[0], -R @ eye, camera_matrix(3500.0, W, H)

    def seen(points):
        uv = cv2.projectPoints(np.float64(points), rvec, tvec, K, None)[0].reshape(-1, 2)
        return uv + rng.normal(0, 0.5, uv.shape)

    marks = rng.uniform([0, -1.3, 0.3], [2, 1.3, 3.2], (14, 3))
    K2, _, r2, t2, _ = solve_camera(marks, seen(marks), W, H)
    matrix, _, _ = blender_camera(K2, r2, t2, W, H)
    return seen, {"size": [W, H], "focalPx": K2[0, 0], "principal": [K2[0, 2], K2[1, 2]], "camera": {"matrix": matrix, "k1": 0.0}}


def main():
    seen_a, a = camera(np.array([-6.0, -1.0, 1.7]))
    seen_b, b = camera(np.array([-5.5, 0.8, 1.6]))
    # A plate 25 mm proud of a flat front, and a lamp 5 mm behind that front.
    true = {"c1": (0, -0.5, 0.9), "c2": (0, 0.5, 0.9), "c3": (0, 0.5, 1.3), "c4": (0, -0.5, 1.3),
            "plate": (-0.025, 0.2, 1.1), "lamp": (0.005, 0.3, 1.1)}
    pa, pb = seen_a(list(true.values())), seen_b(list(true.values()))
    spec = {"points": {n: [pa[i], pb[i]] for i, n in enumerate(true)}, "plane": ["c1", "c2", "c3", "c4"]}
    apart, found = depths(spec, [a, b])
    print(f"cameras {apart:.2f} of their distance apart")
    for n in ("plate", "lamp"):
        print(f"  {n}: {found[n][0] * 1000:+.1f} mm (true {-true[n][0] * 1000:+.0f})")
        assert abs(found[n][0] + true[n][0]) < 0.01, "depth not recovered"

    # An edge 4 cm below where the photo has it.
    edge = lambda z: seen_a([(0, -0.5, z), (0, 0.5, z)]).tolist()
    ours = (np.array(edge(0.96)) / 2).tolist()
    ((cm, _),) = differences([{"name": "edge", "points": edge(1.0), "ours": ours}], a, W / 2)
    print(f"  edge 4 cm low: listed as {cm:.1f} cm")
    assert abs(cm - 4) < 0.5, "difference in cm wrong"
    print("ok")


if __name__ == "__main__":
    main()
