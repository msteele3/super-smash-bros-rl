"""Optional CPU-informed patience in neutral, plus two short situational commitments."""

from .tempo import Tempo, MID
from .closer import Closer
from .motor import pad, valid, limit


class Cadence:
    def __init__(self):
        self.net = Tempo()
        self.finisher = Closer()
        self.begin()

    def begin(self):
        self.water = -1000
        self.shoot = -1000
        self.pummel = -1000
        self.until = -1
        self.veto = -200
        self.pace_dir = 0.0
        self.started = False
        self.wet = False
        self.aim = 0.0

    def follow(self, t, m, k, e):
        s = m["status_name"] or ""
        if t - self.water < 103:
            age = t - self.water
            if age < 3 and not s.startswith(("damage", "catch", "special", "guard")):
                return pad(0, -1, ["B"])
            if s == "special_lw_shoot":
                if not self.wet:
                    self.wet = True
                    e.count["water_release"] += 1
                dx = k["position"][0] - m["position"][0]
                dy = (
                    k["position"][1]
                    - m["position"][1]
                    + limit(k["speed"][1] * 4, -8, 8)
                )
                desired = limit((dy - 5.0) / max(12, abs(dx) * 0.43))
                self.aim += limit(desired - self.aim, -0.21, 0.21)
                return pad(0, self.aim)
            if s in ("special_lw", "special_lw_charge"):
                if not self.started:
                    e.count["water_start"] += 1
                    self.started = True
                if self.shoot < self.water and (
                    s == "special_lw_charge" or m["animation"] >= 17
                ):
                    self.shoot = t
                if (
                    0 <= t - self.shoot <= 5
                    or s == "special_lw_charge"
                    and 10 <= t - self.shoot < 14
                ):
                    return pad(0, 0, ["B"])
                if age > 40:
                    return pad(0, 0, ["ZR"])
                return pad()
        if (
            s in ("catch_pull", "catch_dash_pull", "catch_wait")
            and 67 <= k["damage"] <= 130
            and t - self.pummel > 80
            and not m["stopped"]
            and e.throw_cmd is None
            and not (m["control"]["held"] & 1)
        ):
            self.pummel = t
            e.count["intent.pummel"] += 1
            e.log.append(
                (t, "pummel", "one before throw", round(k["damage"], 1), m["facing"])
            )
        if t - self.pummel < 3 and s in ("catch_pull", "catch_dash_pull", "catch_wait"):
            e.commit = None
            return pad(0, 0, ["A"])

    def edge(self, t, m, k, a, b, fcast, side, e):
        if t - self.water < 420 or a["final"] or not valid(m, "cont_special_lw"):
            return
        if (
            a["y"] > 3
            or not 43 < abs(a["x"]) < 72
            or a["face"] != side
            or a["x"] * b["x"] <= 0
        ):
            return
        if not (
            94 < abs(b["x"]) < 144
            and -5 < b["y"] < 50
            and b["sit"] == 2
            and b["dmg"] > 47
        ):
            return
        if (k["status_name"] or "").startswith(("cliff", "final", "dead")):
            return
        dx = abs(b["x"]) + float(fcast[8]) * 48.8
        dy = b["y"] + float(fcast[9]) * 48.8
        if float(fcast[14]) >= 0.09 or not 91 < dx < 146 or not -8 < dy < 37:
            return
        if (
            m["control"]["held"] & 2
            or t - e.last < 9
            or "special" in (m["status_name"] or "")
        ):
            return
        e.commit = None
        e.last = t
        e.last_name = "water"
        e.shield_until = -1
        self.water = t
        self.started = False
        self.wet = False
        self.aim = 0.0
        e.count["intent.water"] += 1
        e.log.append((t, "water", "recovery pressure", round(dx, 2), side))
        return pad(0, -1, ["B"])

    def quiet(self, t, danger, emergency):
        if t >= self.until:
            return None
        if emergency or danger > 0.12:
            self.until = -1
            return None
        return pad(self.pace_dir)

    def prefer(self, q, name, high):
        if q is None:
            return 0.0
        pressure = float(q[5:].sum())
        quick = float(q[MID["quick"]])
        # Prioritize a tilt where the demonstrations opt for a fast action.
        bonus = 0.0
        if name in ("hi3", "s3", "lw3", "11"):
            bonus += min(0.31, quick * 1.1 + 0.055) * (1 if not high else 0.62)
        if name == "grab":
            bonus += min(0.10, 0.55 * quick)
        if name == "air_n":
            bonus += 0.065
        if name in ("s4", "hi4") and not high:
            bonus -= 0.17 * min(1.0, quick * 4.0)
        if name in ("air_hi", "air_lw", "air_f", "hi4"):
            bonus -= max(0.0, 0.18 - pressure) * 1.25
        return bonus

    def wait(self, t, q, name, estimate, ground, x, side, d, dy8, e, repeat):
        # Keep pressure after a successful contact. Decline a low-confidence
        # attack only briefly, then reconsider with fresh movement.
        if q is None or t - self.veto < 13:
            return
        pressure = float(q[5:].sum())
        threshold = {
            "air_f": 0.15,
            "air_hi": 0.14,
            "air_lw": 0.12,
            "hi4": 0.095,
            "grab": 0.16,
        }.get(name, 0.0)
        if repeat and name == "air_hi":
            threshold = 0.32
        if not threshold or pressure > threshold or estimate > 0.79:
            return
        if name == "hi4" and d < 12 and abs(dy8) < 13:
            return
        direction = 0.0
        if float(q[MID["retreat"]]) > 0.42 and abs(x) < 52:
            direction = -side * 0.64
        elif float(q[MID["close"]]) > 0.42 and d > 12 and (abs(x) < 55 or x * side < 0):
            direction = side * 0.71
        self.pace_dir = direction
        self.until = t + (4 if ground else 3)
        self.veto = t
        e.count["wait." + name] += 1
        return pad(direction)
