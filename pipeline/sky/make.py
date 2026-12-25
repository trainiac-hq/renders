"""Makes overcast.hdr, the one sky that lights every train and that it mirrors, from Poly Haven's Overcast Soil (Pure Sky).

    python3 -I pipeline/sky/make.py <overcast_soil_puresky_4k.hdr>
    python3 -I pipeline/sky/make.py clear <kloppenheim_06_puresky_4k.hdr>
    python3 -I pipeline/sky/make.py tunnel

Its clouds are kept, but how bright it is by height is the standard overcast sky's (CIE): three times as bright overhead
as at the horizon. Below the horizon is ground that sends back an eighth of the light it gets, as ballast and dark ground do. It's scaled so that an
upright side facing the horizon gets as much light as a white card would need to look its own colour: a paint's albedo
is then what the camera sees of it, before exposure."""

import math
import os
import sys

import numpy as np

GROUND = 0.12
# How much of a clear sky is cloud, 0 to 1.
CLOUD = float(__import__("os").environ.get("CLOUD", "0.45"))
W, H = 2048, 1024


def read_hdr(path):
    data = open(path, "rb").read()
    head, _, rest = data.partition(b"\n\n")
    line, _, body = rest.partition(b"\n")
    _, h, _, w = line.split()
    h, w = int(h), int(w)
    out = np.zeros((h, w, 4), np.uint8)
    at = 0
    for y in range(h):
        assert body[at] == 2 and body[at + 1] == 2, "only RLE scanlines"
        at += 4
        for c in range(4):
            x = 0
            row = out[y, :, c]
            while x < w:
                n = body[at]
                at += 1
                if n > 128:
                    n -= 128
                    row[x:x + n] = body[at]
                    at += 1
                else:
                    row[x:x + n] = np.frombuffer(body, np.uint8, n, at)
                    at += n
                x += n
    e = out[..., 3].astype(np.float32)
    scale = np.where(e > 0, np.ldexp(1.0, (e - 136).astype(int)), 0.0)
    return out[..., :3].astype(np.float32) * scale[..., None]


def write_hdr(path, px):
    h, w = px.shape[:2]
    top = px.max(axis=2)
    m, e = np.frexp(top)
    scale = np.where(top > 1e-32, m * 256.0 / np.maximum(top, 1e-32), 0.0)
    rgbe = np.zeros((h, w, 4), np.uint8)
    rgbe[..., :3] = np.clip(px * scale[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(top > 1e-32, e + 128, 0).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n" + f"-Y {h} +X {w}\n".encode())
        f.write(rgbe.tobytes())


def main():
    src = read_hdr(sys.argv[1])
    sh, sw = src.shape[:2]
    # Down to 2k by averaging 2 by 2.
    px = src.reshape(sh // 2, 2, sw // 2, 2, 3).mean(axis=(1, 3)) if sh == 2 * H else src
    assert px.shape[:2] == (H, W)
    up = (0.5 - (np.arange(H) + 0.5) / H) * math.pi
    lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    sky = up > 0
    # Each row's clouds kept, at the CIE overcast brightness for its height.
    want = (1 + 2 * np.sin(np.maximum(up, 0))) / 3
    row = lum.mean(axis=1)
    px[sky] *= (want[sky] / np.maximum(row[sky], 1e-6))[:, None, None]
    # How much light lands on the ground, per unit of the sky overhead, and what it sends back up, the same all round, a little warm.
    d_up = math.pi / H
    weight = np.cos(up) * d_up * (2 * math.pi / W)
    lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    on_ground = float((lum[sky] * (np.sin(up[sky]) * weight[sky])[:, None]).sum())
    px[~sky] = np.array([1.04, 1.0, 0.94], np.float32) * GROUND * on_ground / math.pi
    # How much an upright card facing the horizon gets, facing each way round, and the mean of that.
    lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    turn = (np.arange(W) + 0.5) / W * 2 * math.pi
    got = []
    for face in np.linspace(0, 2 * math.pi, 16, endpoint=False):
        c = np.maximum(np.cos(turn - face), 0)[None, :] * np.cos(up)[:, None]
        got.append(float((lum * c * weight[:, None]).sum()))
    upright = sum(got) / len(got)
    px *= math.pi / upright
    print(f"upright card gets {upright:.3f} before scaling, spread round {min(got) / upright:.3f}..{max(got) / upright:.3f}; horizon {want[H // 2 - 1] * math.pi / upright:.3f}, overhead {math.pi / upright:.3f}")
    write_hdr(sys.argv[2] if len(sys.argv) > 2 else __file__.replace("make.py", "overcast.hdr"), px.astype(np.float32))


def clear():
    """clear.hdr, for a sunny day (studio.LIGHT "sun"), from Poly Haven's Kloppenheim 06 (Pure Sky): its blue and its
    clouds overhead, which a windscreen mirrors, without its own low sun (a lamp is the sun) and with a pale haze low
    down instead of its sunset. Scaled so that a white floor under it alone gives back its albedo."""
    src = read_hdr(sys.argv[2])
    sh, sw = src.shape[:2]
    px = src.reshape(sh // 2, 2, sw // 2, 2, 3).mean(axis=(1, 3)) if sh == 2 * H else src
    up = np.degrees((0.5 - (np.arange(H) + 0.5) / H) * math.pi)
    lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    med = np.median(lum, axis=1, keepdims=True)
    hot = lum > med * 3
    px[hot] *= (med * 3 / lum)[hot][:, None]
    lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    level = float(lum[(up > 14) & (up < 18)].mean())
    haze = np.array([0.80, 0.86, 0.94], np.float32) * level / 0.85
    t = np.clip((up - 2) / 14, 0, 1)
    t = (t * t * (3 - 2 * t))[:, None, None]
    sky = up > 0
    px[sky] = (px * t + haze * (1 - t))[sky]
    if CLOUD:
        # Broken white cumulus overhead, as on the day of the 345's photo, with hard edges (the train cards' photo.overhead):
        # it's what a raked windscreen mirrors. Laid on a flat ceiling, so it thins out towards the horizon.
        rng = np.random.default_rng(5)
        n = 1024
        f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None, :] * n)
        amp = np.where(f >= 2, np.maximum(f, 1) ** -1.7, 0)
        field = np.fft.irfft2(amp * np.exp(1j * rng.uniform(0, 2 * math.pi, f.shape)), s=(n, n))
        field = (field - field.mean()) / field.std()
        turn = (np.arange(W) + 0.5) / W * 2 * math.pi
        el = np.radians(np.maximum(up, 3.0))[:, None]
        cu, cv = np.cos(turn)[None, :] / np.tan(el), np.sin(turn)[None, :] / np.tan(el)
        i = (np.mod(cu * 0.18, 1.0) * n).astype(int) % n
        j = (np.mod(cv * 0.18, 1.0) * n).astype(int) % n
        v = field[j, i]
        edge = np.clip((v - np.quantile(field, 1 - CLOUD)) / 0.35, 0, 1)
        edge = edge * edge * (3 - 2 * edge)
        fade = np.clip((up - 6) / 20, 0, 1)[:, None]
        much = (edge * fade)[..., None]
        lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        white = np.array([1.0, 1.0, 1.02], np.float32) * (np.quantile(lum[up > 20], 0.97) * 1.1)
        px[:] = px * (1 - much) + white * much
    weight = np.cos(np.radians(up)) * (math.pi / H) * (2 * math.pi / W)
    lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    on_ground = float((lum[sky] * (np.sin(np.radians(up[sky])) * weight[sky])[:, None]).sum())
    px[~sky] = np.array([1.04, 1.0, 0.94], np.float32) * GROUND * on_ground / math.pi
    px *= math.pi / on_ground
    print(f"white floor gets {on_ground:.3f} before scaling")
    write_hdr(__file__.replace("make.py", os.environ.get("OUT", "clear.hdr")), px.astype(np.float32))


def tunnel():
    """tunnel.hdr, for a train at an underground platform (TRAIN_LIGHT=sky TRAIN_OVERCAST=tunnel.hdr TRAIN_SKY_TURN=0),
    as 700142 is at City Thameslink: rows of strip lamps along the near platform's ceiling (+Y), a dark roof over the
    track, the near platform's pale floor, and the far platform's lamps beyond (-Y). It's the same all along the
    train, so it depends only on the angle round the train's length. Unturned, u 0.5 looks along -X, ahead of the cab.
    Scaled so that the cab's front, facing ahead, gets what a white card needs to look its own colour."""
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    turn, up = np.meshgrid((u - 0.5) * 2 * math.pi, (0.5 - v) * math.pi)
    x, y, z = -np.cos(up) * np.cos(turn), np.cos(up) * np.sin(turn), np.sin(up)
    # Round the train's length: 0 is level on the near side, 90 overhead, 180 level on the far side.
    a = np.degrees(np.arctan2(z, y))
    lum = np.full((H, W), 0.012, np.float32)
    lum[(a > 8) & (a < 62)] = 0.12  # the near platform's ceiling, metal panels lit by the lamps
    lum[(a > 125) & (a < 172)] = 0.06  # the far platform's
    # Lamps 2.1 m over the cab's middle, every 1.25 m out from it; the far side's lower and fewer. They're behind
    # diffusers 30 cm wide, brightest down their middle, so paint mirrors them as soft bands, not hard lines.
    def lamp(centre, half, peak):
        off = np.abs(a - centre) / half
        np.maximum(lum, np.where(off < 1, peak * (0.5 + 0.5 * np.cos(math.pi * off)), 0), out=lum)
    for d in np.arange(2.4, 14, 1.25):
        lamp(math.degrees(math.atan2(2.1, d)), math.degrees(0.3 / math.hypot(2.1, d)), 3.0)
    for d in np.arange(4.0, 12, 1.4):
        lamp(180 - math.degrees(math.atan2(1.6, d)), math.degrees(0.4 / math.hypot(1.6, d)), 2.1)
    lum[(a < 0) & (a > -24)] = 0.12  # the near platform's grey floor, far off
    lum[(a <= -24) & (a > -150)] = 0.025  # its edge and the track bed
    lum[(a <= -150) | (a > 172)] = 0.04  # across the tracks, the far platform's face
    weight = np.cos(up) * (math.pi / H) * (2 * math.pi / W)
    front = float((lum * np.clip(-x, 0, None) * weight).sum())
    # A little under a white card's light: the photo's white reads light grey, and the near side, nearer the
    # lamps than the front is, mustn't burn out.
    lum *= 0.75 * math.pi / front
    print(f"the front gets {front:.3f} before scaling; the near side {float((lum * np.clip(y, 0, None) * weight).sum()) / math.pi:.2f} of that")
    write_hdr(__file__.replace("make.py", "tunnel.hdr"), (lum[..., None] * np.array([1.0, 0.98, 0.93], np.float32)).astype(np.float32))


if len(sys.argv) > 2 and sys.argv[1] == "clear":
    clear()
elif len(sys.argv) > 1 and sys.argv[1] == "tunnel":
    tunnel()
else:
    main()
