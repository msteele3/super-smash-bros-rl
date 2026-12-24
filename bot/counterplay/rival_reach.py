"""Estimate Bowser’s attack range from his animation and position."""

import json
from pathlib import Path

import numpy as np

from .rival_net import Caution, priorlog, sigmoid

TIMES = (4, 8, 12, 18, 26)


def load_zones(path):
    return {
        key: {int(i): v for i, v in phases.items()}
        for key, phases in json.loads(path.read_text("utf8")).items()
    }


def forecast_risk(zones, action, avatar):
    # Minimum separation from a projected body, at each forecast horizon.
    (
        x,
        y,
        dx,
        dy,
        vx,
        vy,
        ax,
        ay,
        face,
        mair,
        kair,
        anim,
        rate,
        stopped,
        stun,
        _platform,
    ) = avatar
    future = zones.get(action)
    far = (80.0,) * 5
    if not future or abs(dx) > 76 or abs(dy) > 106 or stopped or stun > 0 or rate <= 0:
        return far, 99
    closest = 80.0
    arrive = 99
    out = []
    highdrop = action == "special_air_lw"
    plunge = action == "attack_air_lw"
    spring = action == "attack_s4_s"
    kx = x + dx
    ky = y + dy
    for t in range(1, 27):
        phase = int(anim + rate * t + 0.15)
        shape = future.get(min(30, phase) if highdrop else phase)
        if shape:
            _, west, bottom, east, top = shape
            # Short-time projections only. Do not project the same on-ground velocity forever.
            mx = x + vx * min(t, 10 if mair else 5)
            my = max(0.0, y + max(-2.5 * t, vy * t - 0.04 * t * (t - 1))) if mair else y
            ex = kx + ax * min(t, 9 if kair else 4)
            if spring:
                ex = kx + face * max(0.0, min(12.0, (21.0 - anim) * 0.87))
            ey = ky
            if kair:
                if highdrop:
                    ey = ky - 9.0 * max(0.0, phase - 29)
                elif plunge:
                    ey = ky - 3.85 * min(t, max(0.0, phase - 15))
                else:
                    ey = ky + max(-2.0 * t, ay * t - 0.047 * t * (t - 1))
                if ky >= 0 and abs(ex) < 77:
                    ey = max(0.0, ey)
            px = (mx - ex) * face
            py = my - ey
            margin = max(
                west - px - 4.5, px - east - 4.5, bottom - py - 12.4, py - top - 0.8
            )
            if margin <= 1.7 and arrive == 99:
                arrive = t
            closest = min(closest, margin)
        if t in TIMES:
            out.append(closest)
    return out, arrive


def snapshot(a, b):
    return (
        float(a["x"]),
        float(a["y"]),
        float(b["x"] - a["x"]),
        float(b["y"] - a["y"]),
        float(a["vx"]),
        float(a["vy"]),
        float(b["vx"]),
        float(b["vy"]),
        float(b["face"]),
        bool(a["sit"] == 2),
        bool(b["sit"] == 2),
        float(b["anim"]),
        float(b["rate"]),
        bool(b["stop"]),
        float(b["stun"]),
        bool(a["through"]),
    )


def features(zones, action, a, b):
    s = snapshot(a, b)
    sep, when = forecast_risk(zones, action, s)
    (
        x,
        _y,
        dx,
        dy,
        vx,
        _vy,
        ax,
        _ay,
        face,
        mair,
        kair,
        _anim,
        _rate,
        _stop,
        _stun,
        through,
    ) = s
    d = abs(dx)
    approach = (vx - ax) * (1 if dx > 0 else -1)
    side = action.startswith(("special_s_catch", "special_s_air_catch", "catch"))
    drop = action in ("attack_air_lw", "special_air_lw")
    smash = action.startswith(("attack_hi4", "attack_s4", "attack_lw4"))
    active = action in zones
    low = action.startswith(
        ("attack_11", "attack_12", "attack_s3", "attack_lw3", "attack_dash")
    )
    weight = [max(0.0, min(1.0, (11.0 - v) / 14.0)) for v in sep]
    return [
        1.0,
        active,
        mair,
        kair,
        d < 20,
        abs(dy) < 12,
        d > 36,
        through,
        face * dx < 0,
        b["boxes"] > 0,
        b["stun"] > 0,
        b["intangible"],
        abs(x) > 61,
        approach > 1.3,
        abs(dy) < 13 and d < 28 and approach > 1.3,
        side,
        side and d < 21 and abs(dy) < 18,
        drop,
        drop and d < 20 and dy > 5,
        action == "special_air_lw",
        smash,
        low,
        low and d < 28 and abs(dy) < 13,
        dy < -15 and d < 20 and through,
        (a["terms"] & 4) != 0,
        bool(b["cancel"]),
        bool(b["final"]),
        *weight,
        *[v < 0.8 for v in sep],
        *[v < 8 for v in sep],
    ], when


class Reaction:
    def __init__(self, root=None):
        root = root or Path(__file__).parent
        self.zones = load_zones(root / "rival_swing.json")
        self.model = Caution(root / "rival_fit.npz")
        with np.load(root / "rival_weights.npz", allow_pickle=False) as z:
            self.coef = z["coef"]
            self.mix = z["mix"]
            self.share = z["share"]

    def predict(self, x, base, action, a, b, heavy):
        if not heavy:
            if self.share.max() == 0:
                return base[10:15], 99
            pred = self.model.predict(x, base, False, True)
            return base[10:15] + self.share * (pred - base[10:15]), 99
        learned = self.model.predict(x, base, True, True)
        v, t = features(self.zones, action, a, b)
        logits = priorlog(base)
        geo = sigmoid(logits + np.clip(np.asarray(v, "f") @ self.coef, -3.0, 3.0))
        return base[10:15] + (geo - base[10:15]) * self.mix[0] + (
            learned - base[10:15]
        ) * self.mix[1], t
