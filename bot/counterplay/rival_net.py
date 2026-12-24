"""Small residual correction of Combined's forecast with a shared CPU representation."""

from pathlib import Path
import numpy as np
from .signals import CODES


def design(x, base, heavy):
    # x encodes current spacing, velocity, action state and lags of 4, 11 and 22 frames.
    # No opponent command, fighter identity vector, player identifier or absolute clock.
    h = x[..., 0] * 24.0
    y = x[..., 2] * 24.0
    vx = x[..., 4] * 3.0
    vy = x[..., 5] * 3.0
    kc = x[..., 153 + len(CODES) :]
    large = x[..., 0] * 0.0 + heavy
    custom = [
        large,
        np.abs(h + vx * 6.0) / 25.0,
        np.abs(y + vy * 6.0) / 25.0,
        np.abs(h + vx * 12.0) / 30.0,
        np.abs(y + vy * 12.0) / 30.0,
        np.abs(h + vx * 4.0) < 24,
        np.abs(y + vy * 4.0) < 16,
        (h < 31) & (y > 15),
        (h < 22) & (y < -12),
        (h < 37) & (np.abs(y) < 10),
        (h < 26) & (vy < -1.0),
        (h < 27) & (y > 5) & (y < 50),
        (h + vx * 5.0 < 26) & (h > 30),
        (h < 18) & (np.abs(y) < 10),
        np.abs(h - 20.0) / 25.0,
        np.abs(y - 20.0) / 25.0,
    ]
    for k in (
        "air_n",
        "air_lw",
        "hi4",
        "s4",
        "side_b",
        "up_b",
        "down_b",
        "smash_hold",
        "catch",
        "s3",
        "air_f",
        "dash_attack",
    ):
        q = kc[..., CODES[k]]
        custom.extend((large * q, q * x[..., 60], q * large * (h < 30)))
    custom = np.stack(custom, axis=-1)
    return np.concatenate(
        [
            x[..., :44],
            x[..., 54:83],
            x[..., 93:113],
            x[..., 133:],
            base[..., 10:15] * 3.0,
            base[..., 15:25] * 2.0,
            base[..., 25:30],
            base[..., 45:50],
            np.clip(custom, -3, 3),
        ],
        axis=-1,
    ).astype("f", copy=False)


def priorlog(forecast):
    p = np.clip(forecast[..., 10:15], 0.002, 0.998)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -22.0, 22.0)))


class Caution:
    def __init__(self, path=None):
        with np.load(
            path or Path(__file__).with_name("rival_fit.npz"), allow_pickle=False
        ) as f:
            self.n = int(f["count"])
            self.layers = [
                [(f[f"w{i}_{j}"].copy(), f[f"b{i}_{j}"].copy()) for j in range(3)]
                for i in range(self.n)
            ]
            self.blend = f["blend"].copy()

    def predict(self, x, base, heavy, raw=False):
        v = design(x, base, heavy)
        correct = 0.0
        for layers in self.layers:
            q = v
            for j, (w, b) in enumerate(layers):
                q = q @ w + b
                if j < 2:
                    np.maximum(q, 0, out=q)
            correct += q
        blend = 1.0 if raw else self.blend[1 if heavy else 0]
        return sigmoid(priorlog(base) + np.clip(correct / self.n, -3.0, 3.0) * blend)
