"""Empirical swing trajectories from fit games. Evaluate near-future overlap with a returning Mario."""

from .paths import OUT, read
from .signals import CLASSES
from functools import lru_cache


class Reach:
    def __init__(self, path=None):
        self.table = {
            key: {int(tick): vals for tick, vals in by_frame.items()}
            for key, by_frame in read(path or OUT / "models/reach.json")[
                "templates"
            ].items()
        }

    @lru_cache(maxsize=4096)
    def lookup(self, op, move, cat):
        rows = self.table.get(op + "/" + move) or self.table.get(op + "/" + cat)
        if rows:
            return rows
        if cat.startswith("air_") or cat in (
            "hi3",
            "s3",
            "lw3",
            "jab",
            "dash_attack",
            "s4",
            "hi4",
            "lw4",
            "getup",
        ):
            return self.table.get(cat)
        return None

    def incoming(
        self,
        op,
        move,
        cat,
        anim,
        rate,
        kface,
        x,
        y,
        vx,
        vy,
        ground,
        kx,
        ky,
        kvx,
        kvy,
        kground,
        forecast=None,
        lead=12,
        pad=1.5,
    ):
        """First plausible contact time or 99. No future records are consulted."""
        if abs(kx - x) > 65 or abs(ky - y) > 60:
            return 99
        data = self.lookup(op, move, cat)
        if not data or not 0.01 < rate < 4.0:
            return 99
        side = 1.0 if kx >= x else -1.0
        # Conservative body capsule. The goal is to recognize space that will become occupied.
        for tick in range(1, lead + 1):
            k = int(anim + rate * tick + 0.15)
            hit = data.get(k)
            if hit is None:
                continue
            support, left, low, right, high = hit
            if support < 8:
                continue
            px = x + vx * min(tick, 3 if ground else 15)
            py = (
                y
                if ground
                else y + max(-1.5 * tick, vy * tick - 0.041 * tick * (tick - 1))
            )
            if y > 0 and abs(px) < 78 and py < 0:
                py = 0.0
            ex = kx + kvx * tick
            ey = (
                ky
                if kground
                else ky + max(-1.65 * tick, kvy * tick - 0.045 * tick * (tick - 1))
            )
            if forecast is not None and tick <= 12:
                q = (tick - 1) // 4
                ratio = (tick - q * 4) / 4.0
                scale = 9.2 + q * 7.2
                offx = ratio * float(forecast[2 * q]) * scale
                offy = ratio * float(forecast[2 * q + 1]) * scale
                if q:
                    offx += (1 - ratio) * float(forecast[2 * q - 2]) * (scale - 7.2)
                    offy += (1 - ratio) * float(forecast[2 * q - 1]) * (scale - 7.2)
                ex = ex * 0.22 + 0.78 * (kx + side * offx)
                ey = ey * 0.22 + 0.78 * (ky + offy)
            dx = (px - ex) * kface
            dy = py - ey
            if (
                left - 3.2 - pad <= dx <= right + 3.2 + pad
                and low - 12.5 - pad <= dy <= high + 0.2 + pad
            ):
                return tick
        return 99

    def now(self, a, b, k, kc, p):
        return self.incoming(
            k["kind_name"],
            k["motion_name"] or "",
            CLASSES[kc],
            b["anim"],
            b["rate"],
            b["face"],
            a["x"],
            a["y"],
            a["vx"],
            a["vy"],
            a["sit"] == 0,
            b["x"],
            b["y"],
            b["vx"],
            b["vy"],
            b["sit"] == 0,
            p,
        )


def observed_contact(row, m, k, h=4):
    """Project visible active hitboxes, including fighter articles, at short range."""
    if not row["hitboxes"]:
        return 99
    ids = {k["id"]: k}
    for j, obj in row["article_owners"].items():
        if obj.get("owner_entry") == 1 and obj["category"] == 1:
            ids[j] = obj
    earliest = 99
    for box in row["hitboxes"]:
        f = ids.get(box["owner"])
        if f is None or box["power"] <= 0:
            continue
        ax, ay = box["world_a"][:2]
        bx, by = box["world_b"][:2]
        radius = box["radius"]
        l = min(ax, bx) - radius - 3
        r = max(ax, bx) + radius + 3
        lo = min(ay, by) - radius - 12
        hi = max(ay, by) + radius
        vx = m["speed"][0] - f["speed"][0]
        vy = m["speed"][1] - f["speed"][1]
        x, y = m["position"][:2]
        for t in range(1, min(h + 1, earliest)):
            if l <= x + vx * t <= r and lo <= y + vy * t <= hi:
                earliest = t
                break
    return earliest
