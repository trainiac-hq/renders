"""Evens out a photo's brightness, to see into dark fronts and washed-out
roofs while marking and comparing. Lightness only, so hues stay. Never sample
or judge paint colours from the result: those come from the original.
"""

import cv2
import numpy as np
from PIL import Image

PERCENTILES = (0.5, 99.5)
# How hard the local evening pushes, and how much of it is mixed into the plain stretch
CLIP_LIMIT, LOCAL = 2.0, 0.5


def evened(image):
    lab = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2LAB)
    lo, hi = np.percentile(lab[..., 0], PERCENTILES)
    flat = np.clip((lab[..., 0] - lo) * 255 / max(hi - lo, 1), 0, 255).astype(np.uint8)
    near = cv2.createCLAHE(clipLimit=CLIP_LIMIT, tileGridSize=(8, 8)).apply(flat)
    lab[..., 0] = cv2.addWeighted(flat, 1 - LOCAL, near, LOCAL, 0)
    return Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))


def clipped(image, within=None):
    """The share of the pixels (those `within`, if given) that are pure white or black, which nothing brings back."""
    a = np.asarray(image.convert("RGB"))
    gone = (a.min(axis=2) >= 250) | (a.max(axis=2) <= 5)
    if within is not None:
        gone = gone[within]
    return float(gone.mean()) if gone.size else 0.0


def open_photo(path, raw=False):
    """A JPEG is a photo and is evened unless `raw`; renders and drawings are PNGs and are left alone."""
    image = Image.open(path).convert("RGB")
    return image if raw or not str(path).lower().endswith((".jpg", ".jpeg")) else evened(image)
