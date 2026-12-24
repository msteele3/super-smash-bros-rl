"""Press shield just before Mario hits the floor to break a fall."""

from .motor import pad, sign


class Landing:
    def __init__(self):
        self.last = -100
        self.direction = 0.0

    @staticmethod
    def estimate(m, previous):
        """Project contact with the main floor or a pass-through platform underneath Mario."""
        if previous is None:
            return
        x, y = m["position"][:2]
        # Knockback displacement is separate from the recorded kinetic speed.
        # The observed position change includes both.
        vx, vy = x - previous["x"], y - previous["y"]
        if y < 0.6 or abs(x) >= 76 or vy > -0.28 or abs(vx) > 4.0:
            return
        for floor in m.get("floors_below") or ():
            height = floor["y"]
            dy = floor["distance"]
            if height < -0.05 or dy < 0.65 or dy > 46:
                continue
            # The native collision diamond is a better height reference than the pose origin.
            speed = max(0.0, -vy)
            for dt in range(1, 12):
                if speed < 1.55:
                    speed = min(1.55, speed + 0.071)
                dy -= speed
                if dy > 0.25:
                    continue
                pos = x + vx * dt
                if (
                    (height < 2 and abs(pos) < 75.5)
                    or (20 < height < 28 and 21.5 < abs(pos) < 56.3)
                    or (42 < height < 51 and abs(pos) < 16)
                ):
                    return dt, pos, height
                break

    def respond(self, t, m, k, motor, previous):
        ms = m["status_name"] or ""
        if m["situation_name"] != "air" or m["stopped"]:
            return
        if not ms.startswith(("damage_fly", "damage_fall")):
            return
        if 0 <= t - self.last < 3:
            return pad(self.direction, 0, ["ZR"])
        if t - self.last < 30:
            return
        terms = m.get("enabled_named_transition_terms") or ()
        if "passive" not in terms:
            return
        info = m.get("tech_input") or {}
        age = info.get("guard_trigger_count")
        if (
            age is None
            or info.get("exclusion_flag")
            or age < (info.get("no_rapid_frames") or 28)
        ):
            return
        if (
            previous is None
            or m["control"]["held"] & 8
            or abs(m["position"][1] - previous["y"])
            >= (info.get("invalid_speed") or 6.0)
        ):
            return
        prediction = self.estimate(m, previous)
        if not prediction:
            return
        dt, x, y = prediction
        if dt < 2 or dt > min(8, (info.get("trigger_frames") or 12) - 1):
            return
        if "cont_escape_air" in terms and dt > 6:
            return
        if motor.commit is not None:
            return
        # In free tumble, a directional dodge can move Mario past the platform.
        # Keep neutral until collision. For locked reactions use a safe roll away
        # from a nearby opponent when there is enough room on the surface.
        self.direction = 0.0
        lock = (
            "cont_escape_air" not in terms and (m.get("damage_reaction_frame") or 0) > 2
        )
        dx = k["position"][0] - x
        if lock and abs(dx) < 24 and abs(k["position"][1] - y) < 21:
            dr = -sign(dx)
            if (y < 2 and abs(x + dr * 32) < 68) or (
                20 < y < 28 and 24 < abs(x + dr * 25) < 54 and dr * x < 0
            ):
                self.direction = 0.82 * dr
        self.last = t
        motor.shield_until = -1
        motor.count["intent.tech"] += 1
        motor.log.append(
            (t, "tech", "tumble" if lock else "free fall", dt, self.direction)
        )
        return pad(self.direction, 0, ["ZR"])
