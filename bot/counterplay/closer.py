"""Estimate the probability that a landed attack is the final move in a winning stock."""

from .paths import OUT
from .networks import sigmoid
import numpy as np


def position(bd, ad, bx, by, ax, ay, facing, ground):
    # Side has been reflected so that positive horizontal points to the target.
    return (
        bd * 0 + 1.0,
        (bd - 105.0) / 40.0,
        (ad - 80.0) / 65.0,
        bx / 55.0,
        abs(bx) / 65.0,
        by / 40.0,
        ay / 40.0,
        facing,
        ground * 1.0,
        (bx - ax) / 18.0,
        (by - ay) / 20.0,
    )


class Closer:
    def __init__(self, tag="k-finish"):
        with np.load(OUT / "models" / (tag + ".npz"), allow_pickle=False) as z:
            self.weights = z["weights"]
            self.count = z["support"]

    def predict(self, a, b, side):
        row = position(
            b["dmg"],
            a["dmg"],
            side * b["x"],
            b["y"],
            side * a["x"],
            a["y"],
            side * a["face"],
            a["sit"] == 0,
        )
        x = np.asarray(row, dtype="f").clip(-2.6, 2.6)
        return sigmoid(self.weights @ x)

    def influence(self, p, k, hit, dmg, charged):
        if p is None or dmg < 70:
            return 0.0
        # Treat this as a capped positive bonus, never a reason to ignore legality,
        # confidence or retaliation. A low prediction for an unseen option is neutral.
        certainty = min(1.0, float(self.count[k]) / 140.0)
        return min(
            0.39,
            (0.52 if charged else 0.40)
            * min(1.0, max(0.0, hit))
            * float(p[k])
            * certainty,
        )
