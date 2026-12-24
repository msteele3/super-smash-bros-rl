"""Read active projectiles, estimate swing timing and defer attacks during evasions."""

from .paths import OUT, read
from .networks import Runtime, sigmoid
from .reach import Reach
import numpy as np


class Windows:
    def __init__(self, tag="e-window"):
        self.model = Runtime(OUT / "models" / (tag + ".npz"))
        self.x = np.empty(228, "f")

    def observe(self, x, b):
        self.x[:-1] = x
        self.x[-1] = float(b["intangible"])
        return sigmoid(self.model.logits(self.x)).reshape(4, 5)


class Swings(Reach):
    """Use the matched animation, falling back to the fit pool if the matchup was held out."""

    def __init__(self):
        super().__init__()
        self.extra = {
            key: {int(tick): v for tick, v in times.items()}
            for key, times in read(OUT / "models/drill-reach.json")["templates"].items()
        }

    def now(self, a, b, k, kc, p):
        op = k["kind_name"]
        motion = k["motion_name"] or "#" + str(k["motion"])
        key = op + "/" + motion
        data = self.extra.get(key)
        if not data or key in self.table:
            return super().now(a, b, k, kc, p)
        if b["stop"] or b["stun"] > 0 or not 0.01 < b["rate"] < 4.0:
            return 99
        side = 1.0 if b["x"] >= a["x"] else -1.0
        for dt in range(1, 13):
            env = data.get(int(b["anim"] + b["rate"] * dt + 0.15))
            if not env:
                continue
            _, left, low, right, high = env
            # Linear interpolation between the network's 4, 8 and 12 frame offsets.
            q = (dt - 1) // 4
            weight = (dt - q * 4) / 4.0
            scale = 9.2 + q * 7.2
            dx = weight * float(p[2 * q]) * scale
            dy = weight * float(p[2 * q + 1]) * scale
            if q:
                dx += (1 - weight) * float(p[2 * q - 2]) * (scale - 7.2)
                dy += (1 - weight) * float(p[2 * q - 1]) * (scale - 7.2)
            x = a["x"] + a["vx"] * min(dt, 4 if a["sit"] == 0 else 12)
            y = (
                a["y"]
                if a["sit"] == 0
                else a["y"] + max(-1.5 * dt, a["vy"] * dt - 0.04 * dt * (dt - 1))
            )
            if a["y"] > 0 and abs(x) < 78 and y < 0:
                y = 0.0
            x = (x - (b["x"] + side * dx)) * b["face"]
            y -= b["y"] + dy
            if left - 4 <= x <= right + 4 and low - 13 <= y <= high + 1:
                return dt
        return 99


def missile(row, m, k):
    """Return the earliest inbound opponent article in Mario's vertical band and its reflection flag."""
    x, y = m["position"][:2]
    face = m["facing"]
    best = 99.0
    mirror = False
    ident = None
    for box in row["hitboxes"]:
        own = box["owner"]
        p = row["article_owners"].get(own)
        if (
            p is None
            or p["category"] != 1
            or p["team_owner_raw"] != k["id"]
            or p.get("stopped")
        ):
            continue
        if box["power"] < 0.2:
            continue
        rules = box.get("attack_rules") or {}
        if not rules.get("targets_fighters", True):
            continue
        px, py = p["position"][:2]
        vx, vy = p["speed"]
        dx = px - x
        if dx * vx >= 0 or abs(vx) < 0.6 or abs(dx) > 68:
            continue
        frames = abs(dx / vx)
        if frames >= best or frames > 26:
            continue
        elevation = py - y
        reach = box["radius"]
        if not -reach - 4 < elevation < 17 + reach:
            continue
        hit_y = elevation + vy * min(5.0, frames)
        if hit_y > 19 + reach or hit_y < -9 - reach:
            continue
        best = frames
        ident = own
        mirror = (
            "reflector" in rules.get("flags", ())
            and dx * face > 0
            and 17 < abs(dx) < 38
            and 8.7 <= frames <= 20.5
            and -1 <= elevation <= 14
            and not p.get("terrain_attached")
        )
    return best, mirror, ident
