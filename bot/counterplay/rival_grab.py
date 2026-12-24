"""A probability model for a legal short catch after a visible opening."""

from pathlib import Path
import numpy as np
from .samples import AID
import json


def logit(x):
    p = np.clip(x, 0.015, 0.985)
    return np.log(p / (1 - p))


def features(x, f, move):
    d = x[..., 0] * 24
    dy = x[..., 2] * 24
    dx4 = d + f[..., 0] * 9.2
    dx8 = d + f[..., 2] * 16.4
    dx12 = d + f[..., 4] * 23.6
    dy8 = dy + f[..., 3] * 16.4
    dy12 = dy + f[..., 5] * 23.6
    dx = x[..., 17] * 3
    facing = x[..., 19]
    foe = x[..., 54:]
    hit, clean, hurt = move[..., 0], move[..., 1], move[..., 2]
    guard = f[..., 31]
    free = f[..., 47]
    ground = f[..., 41]
    heat = f[..., 11]
    return np.clip(
        np.stack(
            [
                1.0 + 0.0 * d,
                d / 15.0,
                d > 16,
                d < 5,
                dy / 8.0,
                abs(dy) / 8.0,
                x[..., 25],
                dx,
                facing,
                dx4 / 16.0,
                dx8 / 16.0,
                dx12 / 16.0,
                dy8 / 10.0,
                dy12 / 10.0,
                abs(dy8) / 8.0,
                abs(dy12) / 8.0,
                abs(dx8 - 8) / 8.0,
                abs(dx8 - 5 * dx - 8) / 8.0,
                (dx8 < 1) | (dx8 > 15),
                abs(dy8) < 8,
                abs(dx12 - 8) / 8.0,
                abs(dx8 - 8) < 6,
                dx8 > 16,
                dx8 < 0,
                abs(dx8 - dx4) / 6.0,
                foe[..., 3],
                foe[..., 4],
                foe[..., 10],
                foe[..., 14],
                foe[..., 19],
                foe[..., 24],
                x[..., 27],
                x[..., 41],
                x[..., 42],
                x[..., 44],
                ground,
                guard,
                free,
                heat,
                f[..., 16],
                f[..., 32],
                f[..., 37],
                f[..., 42],
                hit,
                clean,
                hurt,
                logit(hit),
                hit * guard,
                hit * heat,
                hit * ground,
                hit * facing,
                hit * free,
                ground * (abs(dy8) < 6),
                abs(dx8 - 8) / 8.0 * ground,
                (x[..., 25] > 0)
                & (facing > 0)
                & (dx8 < 14)
                & (dx8 > 0)
                & (abs(dy8) < 7),
            ],
            axis=-1,
        ),
        -3.5,
        3.5,
    ).astype("f")


class Catch:
    def __init__(self):
        with np.load(
            Path(__file__).with_name("rival_grab.npz"), allow_pickle=False
        ) as p:
            self.coef = p["coefficient"]
            self.alpha = float(p["alpha"])
        self.guide = json.loads(
            Path(__file__).with_name("rival_thresholds.json").read_text("utf8")
        )
        shots = self.guide["pummel"]
        self.bands = [(s["damage"] - 1.5, s["damage"] + 9.0) for s in shots]

    def single(self, t, m, k, e, cadence):
        from .motor import pad

        if (
            k["kind_name"] != "koopa"
            or m["status_name"] not in ("catch_pull", "catch_dash_pull", "catch_wait")
            or m["stopped"]
            or e.throw_cmd is not None
            or m["control"]["held"] & 1
            or t - cadence.pummel <= 80
            or abs(m["position"][0]) > 65
        ):
            return
        pct = k["damage"]
        if e.lift_limit - 2.4 < pct < e.lift_limit or not any(
            lo <= pct <= hi for lo, hi in self.bands
        ):
            return
        cadence.pummel = t
        e.commit = None
        e.count["intent.pummel"] += 1
        e.count["catch.pummel"] += 1
        e.log.append((t, "pummel", "early pummel", round(pct, 1), m["facing"]))
        return pad(buttons=["A"])

    def estimate(self, x, f, score):
        p = float(score[0])
        q = 1.0 / (1.0 + np.exp(-np.clip(features(x, f, score) @ self.coef, -8.0, 8.0)))
        return p + self.alpha * (float(q) - p)

    def prefer(
        self,
        t,
        a,
        b,
        m,
        e,
        side,
        d,
        dy,
        dx8,
        dy8,
        opp,
        ground,
        imminent,
        chain,
        punish,
        danger,
        front,
        recovering,
        inbound,
        wants_grab,
        features,
        forecast,
        scores,
    ):
        if (
            not ground
            or not front
            or recovering
            or inbound
            or not a["terms"] & (8 | 16384)
            or not 3.5 < d < 20
            or abs(dy) > 18
            or abs(dy8) > 8.3
            or b["intangible"]
            or a["final"]
            or b["final"]
            or abs(a["x"]) > 62
            or b["dmg"] >= 82
            or danger > 0.135
            or t - e.last < 8
            or (e.last_name == "grab" and t - e.last < 52)
            or not 0.0 < dx8 < 17.5
            or opp in ("roll", "air_dodge", "cliff", "throw", "grabbed")
        ):
            return
        falling = b["sit"] == 2 and b["vy"] < -0.26
        about_to_land = (
            self.guide["landing"]
            and falling
            and 0 < dy < 17
            and forecast[41] > 0.57
            and abs(dy8) < 5.0
        )
        exposed = opp in ("land", "guard_off", "knockdown") or (
            imminent
            and not b["boxes"]
            and b["anim"] > 17
            and forecast[46] < 0.34
            and b["sit"] == 0
        )
        if not (about_to_land or exposed or wants_grab or punish or chain):
            return
        if b["sit"] != 0 and not about_to_land:
            return
        if b["boxes"] and not wants_grab:
            return
        if imminent and not exposed and not (about_to_land or b["stun"] > 7):
            return
        if (d > 14 or dx8 > 14.7) and not a["terms"] & 16384:
            return
        confidence = self.estimate(features, forecast, scores[AID["grab"]])
        threshold = self.guide["min_confidence"] + 0.08 * (b["dmg"] >= 64)
        if confidence < threshold:
            return
        e.count["catch.read"] += 1
        why = (
            "catch landing"
            if about_to_land or opp == "land"
            else "catch lag"
            if exposed
            else "catch opening"
        )
        return e.start("grab", t, m, side, why, confidence)
