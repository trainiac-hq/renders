"""A class's components (model.cab.components): each a named group of its own parts, built as they're written, none cut to fit, so a group can be drawn again alone."""

import parts
from common import SCENE

SIDES = {"both": (-1, 1), "near": (-1,), "far": (1,), "across": (0,)}


def build(p):
    """Builds them, and gives them back."""
    return [parts.fitting(p, f"component {name} {k}", part, s) for name, group in (SCENE.get("components") or {}).items() for k, part in enumerate(group) for s in SIDES[part.get("sides", "both")]]
