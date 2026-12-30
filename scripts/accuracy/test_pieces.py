"""pieces.py finds the pieces of made-up outlines, through noise and stray dots.

    python3 scripts/accuracy/test_pieces.py
"""

import numpy as np

from pieces import describe, estimate_noise, fit

NOISE = 0.004


def line(a, b):
    a, b = np.array(a, float), np.array(b, float)
    return lambda t: a + (b - a) * t[:, None], np.linalg.norm(b - a)


def arc(centre, r, from_, to):
    a, b = np.radians([from_, to])
    return lambda t: np.array(centre) + r * np.stack([np.cos(a + (b - a) * t), np.sin(a + (b - a) * t)], 1), r * abs(b - a)


def dots(parts, seed, closed, spacing=0.03, strays=2, noise=NOISE):
    rng = np.random.default_rng(seed)
    total = sum(length for _, length in parts)
    # uneven spacing, from 0.4 to 1.6 times the usual
    at = [0.0]
    while at[-1] < total:
        at.append(at[-1] + spacing * rng.uniform(0.4, 1.6))
    at, out, gone = np.array(at[:-1]), [], 0.0
    for curve, length in parts:
        here = at[(at >= gone) & (at < gone + length)]
        out.append(curve((here - gone) / length))
        gone += length
    p = np.vstack(out) + rng.normal(0, noise, (len(at), 2))
    for i in rng.choice(np.arange(3, len(p) - 3), strays, replace=False):
        p[i] += rng.choice([-1, 1], 2) * 12 * noise
    return np.roll(p, rng.integers(len(p)), axis=0) if closed else p


def kinds(result, corners=False):
    return [p["type"] for p in result["pieces"] if corners or not p.get("rounds_a_corner")]


def joins(result):
    return sorted(j["kind"] for j in result["joins"])


def rounded_rectangle(seed):
    w, h, r = 1.2, 0.7, 0.12
    parts = [line((r, 0), (w - r, 0)), arc((w - r, r), r, -90, 0), line((w, r), (w, h - r)), arc((w - r, h - r), r, 0, 90),
             line((w - r, h), (r, h)), arc((r, h - r), r, 90, 180), line((0, h - r), (0, r)), arc((r, r), r, 180, 270)]
    got = fit(dots(parts, seed, True, spacing=0.02), closed=True)
    sides = [p for p in got["pieces"] if p["type"] == "line" and p["length"] > 0.4]
    rounded = [j for j in got["joins"] if j["kind"] == "rounded"]
    # A corner of a few dots can still come out as a short chord, so one of the four is let off.
    assert len(sides) == 4 and len(rounded) >= 3, describe(got)
    assert all(abs(j["radius"] - r) < 0.03 for j in rounded), describe(got)


def line_into_arc(seed):
    parts = [line((0, 0), (0.8, 0)), arc((0.8, 0.5), 0.5, -90, 0)]
    got = fit(dots(parts, seed, False))
    assert kinds(got) == ["line", "arc"] and joins(got) == ["smooth"], describe(got)
    assert abs(got["pieces"][1]["radius"] - 0.5) < 0.03, describe(got)


def cut_corner(seed):
    parts = [line((0, 0), (0.8, 0)), line((0.8, 0), (0.92, 0.12)), line((0.92, 0.12), (0.92, 0.8)),
             line((0.92, 0.8), (0, 0.8)), line((0, 0.8), (0, 0))]
    got = fit(dots(parts, seed, True, spacing=0.02), closed=True)
    assert kinds(got) == ["line"] * 5 and joins(got) == ["sharp"] * 5, describe(got)
    cut = min(got["pieces"], key=lambda p: p["length"])
    assert abs(cut["length"] - 0.17) < 0.03, describe(got)


def rounded_beside_a_curve(seed):
    """A straight side rounding into a gently hollow top comes out as one rounded corner, not a kinked arc."""
    bow, r = 2.0, 0.1
    side = 0.9
    # the circle of the top and the one that rounds the corner touch from outside each other
    cx = side - r
    cy = 0.7 + bow - np.sqrt((bow + r) ** 2 - cx**2)
    on_top = np.degrees(np.arctan2(cy - (0.7 + bow), cx))
    parts = [line((0, 0), (side, 0)), line((side, 0), (side, cy)), arc((cx, cy), r, 0, on_top + 180),
             arc((0, 0.7 + bow), bow, on_top, -90), line((0, 0.7), (0, 0))]
    got = fit(dots(parts, seed, True, spacing=0.02, strays=0), closed=True)
    at_top = [j for j in got["joins"] if j["kind"] == "rounded"]
    assert len(at_top) == 1 and abs(at_top[0]["radius"] - r) < 0.03, describe(got)
    assert sorted(kinds(got)) == ["arc", "line", "line", "line"] and joins(got) == ["rounded"] + ["sharp"] * 3, describe(got)


def gentle_curve(seed):
    parts = [arc((0, -4), 4, 105, 75)]
    got = fit(dots(parts, seed, False))
    assert kinds(got) == ["arc"], describe(got)
    assert abs(got["pieces"][0]["radius"] - 4) < 0.4, describe(got)


def straight_stays_straight(seed):
    got = fit(dots([line((0, 0), (2, 0.3))], seed, False))
    assert kinds(got) == ["line"], describe(got)


def start_does_not_matter(seed):
    parts = [line((0, 0), (1, 0)), arc((1, 0.3), 0.3, -90, 90), line((1, 0.6), (0, 0.6)), line((0, 0.6), (0, 0))]
    p = dots(parts, seed, True)
    a, b = (fit(q, closed=True, noise=NOISE) for q in (p, np.roll(p, 17, axis=0)))
    assert sorted(kinds(a, True)) == sorted(kinds(b, True)), describe(a) + "\n" + describe(b)
    assert np.allclose(sorted(x["length"] for x in a["pieces"]), sorted(x["length"] for x in b["pieces"]), atol=0.01)


def noise_is_estimated(seed):
    got = estimate_noise(dots([line((0, 0), (1, 0)), arc((1, 0.5), 0.5, -90, 0)], seed, False, strays=0))
    assert 0.6 * NOISE < got < 1.6 * NOISE, got


if __name__ == "__main__":
    cases = [rounded_rectangle, rounded_beside_a_curve, line_into_arc, cut_corner, gentle_curve, straight_stays_straight, start_does_not_matter,
             noise_is_estimated]
    failed = 0
    for case in cases:
        bad = []
        for seed in range(8):
            try:
                case(seed)
            except AssertionError as e:
                bad.append((seed, e))
        failed += len(bad)
        print(f"{case.__name__}: {8 - len(bad)}/8")
        if bad:
            print(f"  seed {bad[0][0]}:\n{bad[0][1]}")
    raise SystemExit(1 if failed else 0)
