"""Keep a requested in-place tech neutral until ground contact, interruptible by danger."""

from .landing import Landing as Original
from .motor import pad, sign


class Landing(Original):
    def __init__(self):
        super().__init__()
        self.deadline = -1000
        self.climb = -1000
        self.drift = 0.0

    def respond(self, t, m, k, motor, previous):
        ms = m.get("status_name") or ""
        x, y = m["position"][:2]
        if m["situation_name"] != "air" or abs(x) > 75.5 or y < 0 or m["stopped"]:
            return super().respond(t, m, k, motor, previous)
        if 0 < t - self.climb < 4 and ms in ("damage_fall", "jump_aerial"):
            return pad(self.drift, 0.0, ["X"])
        # Do not direct a tumble into the opponent's up smash while still
        # free to change height. Use the game's available jump flag.
        if (
            k["kind_name"] == "koopa"
            and ms == "damage_fall"
            and abs(x) < 56
            and 22 < y < 52
            and m["jumps_remaining"]
            and (m["speed"][1] or 0) < 0
            and t - self.climb > 55
            and t - self.last > 25
            and not (m.get("control") or {}).get("held", 0) & 4
            and motor.commit is None
            and (k.get("motion_name") or "").startswith("attack_hi4")
            and ("hold" in k["motion_name"] or k["animation"] < 17)
            and any(
                s.startswith("cont_jump_aerial")
                for s in m.get("enabled_named_transition_terms") or ()
            )
        ):
            dx = k["position"][0] - x
            if (
                abs(dx) < 21
                and 15 < y - k["position"][1] < 47
                and k["situation_name"] == "ground"
            ):
                self.drift = (
                    -sign(dx) * 0.85 if abs(x) < 38 or x * dx > 0 else -0.38 * sign(x)
                )
                self.climb = t
                motor.count["poise.climb"] += 1
                motor.log.append(
                    (t, "air_jump", "avoid up smash", round(float(dx), 2), self.drift)
                )
                return pad(self.drift, 0.0, ["X"])
        if (
            t <= self.deadline
            and self.direction == 0
            and ms
            in (
                "damage_fall",
                "damage_fly",
                "damage_fly_roll",
                "damage_fly_top",
                "escape_air",
            )
        ):
            motor.count["poise.centered"] += 1
            return pad(buttons=["ZR"] if t - self.last < 3 else [])
        action = super().respond(t, m, k, motor, previous)
        if action is not None and self.last == t and self.direction == 0:
            arrival = int(motor.log[-1][3])
            self.deadline = t + min(9, arrival + 1)
            motor.count["poise.in_place"] += 1
        return action
