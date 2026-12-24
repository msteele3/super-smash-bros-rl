"""Contextual move prior from Mario CPU demonstrations, with no pad labels at inference."""

from .paths import OUT
import numpy as np
from .networks import Runtime


def softmax(z):
    t = np.exp(z - z.max(-1, keepdims=True))
    return t / t.sum(-1, keepdims=True)


class Prior:
    def __init__(self, model="p-style"):
        path = OUT / "models" / (model + ".npz")
        self.net = Runtime(path)
        with np.load(path, allow_pickle=False) as data:
            self.prob = data["prob"]

    def predict(self, x):
        return softmax(self.net.logits(x))

    def bonus(self, x):
        # A small vote for things CPU Mario does in similar states. Attenuate rare-move extrapolation.
        p = self.predict(x)
        return np.clip(
            0.58 * np.log((p + 0.025) / (0.5 * self.prob + 0.055)), -1.0, 1.5
        )
