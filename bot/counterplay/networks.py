"""Small temporal predictors with flattened causal taps, exported to NumPy for CPU inference."""

from .samples import ACTIONS
import numpy as np


def normalized(v, limit=3):
    return np.clip(v, -limit, limit)


def sigmoid(t):
    return 1.0 / (1.0 + np.exp(-np.clip(t, -25.0, 25.0)))


def inputs(x, variant):
    if variant == "current":
        x = x.copy()
        x[..., 93:153] = 0
    if variant == "geometry":
        x = x.copy()
        x[..., 93:] = 0
    return x


class Runtime:
    """A single model. State encoding is shared between the action and trajectory networks."""

    def __init__(self, p):
        with np.load(p, allow_pickle=False) as z:
            self.variant = "current" if p.name.startswith("a-") else "temporal"
            self.task = {"a": "a", "w": "w", "p": "prior", "t": "tempo", "e": "window"}[
                p.name[0]
            ]
            self.layers = [
                (z[f"w{i}"].copy(), z[f"b{i}"].copy()) for i in range(int(z["depth"]))
            ]

    def logits(self, x):
        h = inputs(x, self.variant)
        for i, (w, b) in enumerate(self.layers):
            h = h @ w + b
            if i + 1 < len(self.layers):
                np.maximum(h, 0, out=h)
        return h

    def predict(self, x):
        y = self.logits(x)
        if self.task == "w":
            y[..., 10:] = sigmoid(y[..., 10:])
        else:
            y = y.reshape(y.shape[:-1] + (len(ACTIONS), 6))
            y[..., :5] = sigmoid(y[..., :5])
        return y
