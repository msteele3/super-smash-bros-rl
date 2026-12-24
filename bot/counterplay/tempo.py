"""Conditional spacing and attack-initiation model learned from CPU-controlled Mario."""

from .paths import OUT
from .networks import Runtime
from .prior import softmax

MODES = (
    "wait",
    "close",
    "retreat",
    "jump",
    "defend",
    "quick",
    "smash",
    "aerial",
    "special",
)
MID = {m: i for i, m in enumerate(MODES)}


class Tempo:
    def __init__(self):
        self.model = Runtime(OUT / "models" / "t-tempo.npz")

    def predict(self, x):
        return softmax(self.model.logits(x))


def group(action):
    if action in ("hi4", "lw4", "s4"):
        return "smash"
    if action in ("fire", "cape", "upb", "water"):
        return "special"
    if action.startswith("air_"):
        return "aerial"
    if action.startswith("throw") or action in ("getup", "12", "13"):
        return None
    return "quick"
