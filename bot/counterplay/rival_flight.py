"""Predict a launched opponent's path from the three most recent observed positions."""

from pathlib import Path

import numpy as np

TIME = (4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24)


def measured(b, u, v):
    return (
        b["x"],
        b["y"],
        b["vx"],
        b["vy"],
        b["stun"],
        b["dmg"],
        b["x"] - u["x"],
        b["y"] - u["y"],
        u["x"] - v["x"],
        u["y"] - v["y"],
        u["stop"],
        v["stop"],
        b["rate"],
    )


def basis(x, y, vx, vy, stun, pct, dx, dy, px, py, freeze, prior, rate):
    # Orient toward the horizontal displacement. Kinetic speed alone omits knockback.
    flip = np.where(dx >= 0, 1.0, -1.0)
    dx = dx * flip
    px = px * flip
    vx = vx * flip
    accel = np.clip(dy - py, -1.75, 1.75)
    ax = np.clip(dx - px, -1.75, 1.75)
    lx = dx - vx
    ly = dy - vy
    weight = np.minimum(1.0, stun / 42.0)
    lift = np.minimum(1.0, y / 55.0)
    low = np.maximum(0.0, 1 - y / 25.0)
    down = np.minimum(dy, 0.0)
    k = np.maximum(0.0, np.minimum(1.0, (vy + 1.85) / 1.85))
    one = x * 0 + 1.0
    rush = np.maximum(0.0, np.minimum(1.0, (dy - 2.0) / 2.0))
    back = np.maximum(0.0, np.minimum(1.0, (dx - 2.0) / 2.0))
    first = freeze * 1.0
    second = prior * 1.0
    values = [
        one,
        dx,
        dy,
        vx,
        vy,
        lx,
        ly,
        px,
        py,
        ax,
        accel,
        np.minimum(ax, 0.0),
        np.minimum(accel, 0.0),
        np.abs(ly),
        np.abs(lx),
        np.abs(vy),
        np.minimum(vy, 0.0),
        down,
        np.minimum(0.0, dy + 1.8),
        np.minimum(0.0, vy + 1.55),
        np.minimum(0.0, vy + 0.8),
        np.minimum(0.0, dy + 0.7),
        k,
        k * k,
        weight,
        stun / 38.0,
        pct / 120.0,
        lift,
        low,
        x * flip / 85.0,
        rate,
        first,
        second,
        rush,
        back,
        dx * dx,
        dx * dy,
        dy * dy,
        vy * vy,
        vx * vx,
        vy * dy,
        dx * vx,
        dy * vx,
        dx * vy,
        dy * weight,
        dx * weight,
        lx * weight,
        ly * weight,
        vy * weight,
        vx * weight,
        low * dy,
        low * down,
        low * vy,
        k * ly,
        k * lx,
        k * dy,
        first * lx,
        first * ly,
        second * dx,
        second * dy,
        dx * accel,
        dy * accel,
        ax * dx,
        ax * dy,
        rush * lx,
        rush * ly,
        back * lx,
        back * ly,
    ]
    return np.stack(values, axis=-1).astype("f"), flip


class Flight:
    def __init__(self, folder=None):
        with np.load(
            (folder or Path(__file__).parent) / "rival_path.npz", allow_pickle=False
        ) as p:
            self.coef = p["coef"]
            self.rise = p["rise"]
            self.box = p["box"]

    def project(self, b, u, v):
        q, sign = basis(*measured(b, u, v))
        forecast = (q @ self.coef).reshape(-1, 2)
        forecast[:, 0] *= float(sign)
        return forecast
