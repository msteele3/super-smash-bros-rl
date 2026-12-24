"""Only the opponent's executed, visible motion contributes to the running estimate."""

import math


def event(m):
    if m.startswith("attack_") and "hold" not in m:
        if m in (
            "attack_air_n",
            "attack_air_lw",
            "attack_hi4",
            "attack_s4_s",
            "attack_hi3",
        ):
            return m[7:]
        if m.startswith("attack_s3_"):
            return "s3"
        return "air" if m.startswith("attack_air") else "ground"
    if m.startswith(("special_s_air_catch", "special_s_catch")):
        return "side_b"
    if m in ("special_air_lw", "special_lw"):
        return "drop"
    if m.startswith("escape"):
        return "evade"
    if m == "guard_on":
        return "shield"
    if m in ("special_n_start", "special_air_n_start"):
        return "breath"
    if m in ("catch", "catch_turn", "catch_dash"):
        return "grab"


class Habits:
    def __init__(self, weights):
        self.weights = weights
        self.last = -100
        self.action = None
        self.age = -100.0
        self.tendency = 0.0

    def update(self, t, m, age):
        changed = self.action != m or self.age > age + 1
        self.age = age
        self.action = m
        if changed and t - self.last >= 6 and (code := event(m)):
            self.last = t
            self.tendency = max(
                -3.0,
                min(3.0, 0.91 * self.tendency + 0.41 * self.weights.get(code, 0.0)),
            )
        return 1.0 / (1.0 + math.exp(-self.tendency))
