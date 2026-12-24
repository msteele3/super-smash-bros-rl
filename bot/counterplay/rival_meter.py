"""Defensive action against the Giga Bowser phase seen in the stock ruleset."""

from .motor import pad, sign


class Meter:
    def __init__(self):
        self.alarm = -500
        self.wait = None
        self.avoid = -500
        self.aim = 0

    def step(self, row, m, k, engine):
        if k["kind_name"] != "koopa" or (k.get("motion_name") or "") not in (
            "final_start",
            "final_air_start",
        ):
            return
        t = row["frame"]
        x = m["position"][0]
        y = m["position"][1]
        if t - self.alarm > 2:
            self.wait = None
            self.aim = 0
            engine.count["giant.seen"] += 1
        self.alarm = t
        # Continue the regular return if Mario is still getting back to safety.
        if (
            abs(x) > 79
            or y < -1
            or (m["status_name"] or "").startswith(
                ("cliff", "damage", "capture", "fall_special", "dead", "special_hi")
            )
        ):
            return
        if m.get("damage_reaction_frame") or m["stopped"]:
            return
        q = next(
            (
                a
                for a in row["article_owners"].values()
                if a.get("kind_name") == "koopa_koopag"
            ),
            None,
        )
        phase = q.get("motion_name") if q else ""
        if phase == "attack_wait" and self.wait is None:
            self.wait = t
        elapsed = t - self.wait if self.wait is not None else -1
        if phase == "attack" and q["animation"] > 14 or phase in ("attack_end", "end"):
            return
        engine.commit = None
        engine.shield_until = -1
        air = m["situation_name"] == "air"
        # The damaging frames span attack animations 5 through 12.
        # Center the intangible frames of a spot dodge over the entire window.
        # In grounded reference cases the wait phase lasted 121 ticks.
        if (
            phase == "attack" or phase == "attack_wait" and elapsed >= 118
        ) and t - self.avoid > 85:
            self.avoid = t
            engine.count["giant.air" if air else "giant.step"] += 1
            engine.log.append((t, "dodge", "giant", elapsed, 0))
        if t - self.avoid < 4:
            return pad(0, 0 if air else -1, ["ZR"])
        if t - self.avoid < 24:
            return pad()
        # Aim for space on the floor while the opponent is out of reach.
        if air:
            return pad(-0.83 * sign(x) if abs(x) > 12 else 0.0)
        if y > 2 and m.get("passable_ground") and elapsed < 65:
            return pad(0, -1.0)
        if not self.aim and abs(x) > 21 and elapsed < 62:
            self.aim = -sign(x)
        if self.aim and (self.aim * x >= -9 or elapsed > 76):
            self.aim = 0
        if self.aim:
            return pad(self.aim * 0.82)
        return pad()
