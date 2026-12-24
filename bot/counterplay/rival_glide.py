"""Hysteresis on discretionary airborne steering. Never delays a button or recovery."""

from .motor import pad, sign


class Glide:
    def __init__(self, low=7.0, high=11.75):
        self.low = low
        self.high = high
        self.last = -200
        self.value = 0.0
        self.start = -200

    def coast(self, t, a, b, actor):
        if (
            a["stop"]
            or a["stun"] > 0
            or a["linked"]
            or a["final"]
            or actor.motor.commit is not None
            or actor.was_m
            not in ("attack_air", "jump", "jump_aerial", "fall", "fall_aerial")
        ):
            return
        x = abs(a["x"])
        s = sign(a["x"])
        speed = a["vx"] * s
        d = abs(a["x"] - b["x"])
        # Let momentum do the work. Do not chase past the old turn point.
        # Coast inward only if Mario is already moving in toward safety.
        if x <= 64.0:
            if d <= 9 or speed <= 0.14 or x + 6.25 * speed < 63.8:
                return
        else:
            if speed >= -0.22 or x + 5.0 * speed >= 66.0:
                return
        self.last = -200
        actor.motor.count["glide.coast"] += 1
        return pad()

    def pause(self, t, a, b, actor):
        if (
            self.value
            and 0 < t - self.last <= 10
            and actor.was_m == "attack_air"
            and 0 <= t - actor.last_hit <= 11
            and actor.last_taken < actor.last_hit
            and a["sit"] == 2
            and a["stun"] <= 0
            and b["stop"]
            and a["y"] > 5
            and abs(a["x"]) < 57
            and abs(b["x"]) < 71
        ):
            actor.motor.count["glide.hold"] += 1
            return pad(self.value)

    def steer(self, t, a, b, actor):
        d = abs(b["x"] - a["x"])
        side = sign(b["x"] - a["x"])
        normal = (1.0 if d > 22 else 0.75 if d > 9 else 0.0) * side
        if (
            abs(a["x"]) >= 57
            or abs(b["x"]) >= 71
            or a["y"] < 5
            or a["stun"] > 0
            or actor.was_m
            not in ("attack_air", "jump", "jump_aerial", "fall", "fall_aerial")
        ):
            self.last = -200
            return pad(normal)
        last = self.value if 0 < t - self.last <= 10 else 0.0
        same = last * side > 0
        near = self.low if same else self.high
        far = 19.0 if abs(last) == 1 and same else 25.0
        # A centered stick need not flick toward an opponent about to pass over Mario.
        closing = (a["vx"] - b["vx"]) * side
        if not same and closing > 1.0:
            near += min(2.0, closing - 1.0)
        if same and closing > 1.4:
            near += min(1.5, closing - 1.4)
        value = (1.0 if d > far else 0.75 if d > near else 0.0) * side
        if value != normal:
            actor.motor.count["glide.steer"] += 1
        if value != last:
            self.start = t
        self.last = t
        self.value = value
        return pad(value)
