"""Follow a hit with a double jump while Mario can still reach the opponent."""

import numpy as np

from .motor import pad, sign
from .rival_flight import TIME, Flight


def trajectories(net, b, history, base, side):
    u = history[-2][1]
    v = history[-3][1]
    special = net.project(b, u, v)
    world = base[:10].reshape(5, 2) * np.asarray(
        [[9.2], [16.4], [23.6], [34.4], [48.8]], "f"
    )
    times = (4, 8, 12, 18, 26)
    mixed = 0.45 * special
    mixed[:, 0] += 0.55 * side * np.interp(TIME, times, world[:, 0])
    mixed[:, 1] += 0.55 * np.interp(TIME, times, world[:, 1])
    return mixed


class Rise:
    def __init__(self):
        self.net = Flight()
        self.reset()

    def reset(self):
        self.at = -500
        self.active = False
        self.air = None
        self.log = []

    def cancel(self, t, e, why):
        self.active = False
        e.count["rise.end." + why] += 1

    def target(self, a, b, path):
        dx = b["x"] - a["x"]
        dy = b["y"] - a["y"]
        # Allow for pad delivery and the last two frames of falling before takeoff.
        drift = min(1.6, max(-1.6, a["vy"])) * 2.0
        left = b["stun"]
        choice = None
        radius = min(15.0, self.net.box[3, 0] + 1.0)
        for i, h in enumerate(TIME):
            if h < 10 or h > left + 0.7 or h > 22:
                continue
            tx, ty = map(float, path[i])
            if abs(b["x"] + tx) > 66:
                continue
            gap = abs(dx + tx)
            vertical = dy + ty - self.net.rise[h - 2] - drift
            if 7.5 < vertical < 22.5 and gap < radius + 1.12 * (h - 2):
                penalty = (
                    abs(vertical - 16.0)
                    + 0.5 * max(0.0, gap - (h - 2) * 1.07)
                    + 0.33 * h
                )
                if not choice or penalty < choice[0]:
                    choice = (penalty, h, dx + tx, vertical)
        return choice

    def follow(self, t, m, k, a, b, player, world):
        e = player.motor
        # No pursuit during a return, in a risky corner, or before a hit is confirmed.
        if (
            a["stop"]
            or b["stop"]
            or a["stun"] > 0
            or a["sit"] != 2
            or b["sit"] != 2
            or a["final"]
            or b["final"]
            or b["stun"] < 3
            or b["intangible"]
            or abs(a["x"]) > 58
            or abs(b["x"]) > 70
            or a["y"] < 6
            or a["y"] > 92
            or len(player.w.history) < 3
            or e.commit is not None
        ):
            if self.active:
                self.cancel(t, e, "state")
            return
        x = a["x"]
        dx = b["x"] - x
        dy = b["y"] - a["y"]
        side = sign(dx)
        mm = m.get("motion_name") or ""
        ms = m.get("status_name") or ""
        if self.active:
            age = t - self.at
            if (
                age > 20
                or abs(dx) > 32
                or dy < 1
                or dy > 75
                or t - player.last_taken < age
            ):
                return self.cancel(t, e, "stopped")
            if self.air is None:
                if ms == "jump_aerial" or mm.startswith("jump_aerial"):
                    self.air = t
                    e.count["rise.jumped"] += 1
                elif age < 5:
                    return pad(side if abs(dx) > 7 else 0.0, 0.0, ["X"])
                else:
                    return self.cancel(t, e, "missed_jump")
            if ms not in ("jump_aerial", "fall", "fall_aerial") or not a["terms"] & 2:
                return self.cancel(t, e, "interrupt")
            path = trajectories(self.net, b, player.w.history, world(), side)
            jump = t - self.air
            # Aim for the next active frame of up air. Check every tick so a
            # changed route never forces an attack into a freely acting rival.
            h = 6 if b["stun"] >= 5 else 4
            tx, ty = map(float, path[TIME.index(h)])
            height = self.net.rise[min(21, jump + h)] - self.net.rise[min(21, jump)]
            yp = dy + ty - height
            xp = dx + tx - min(1.35, max(-1.35, a["vx"])) * h
            if (7 <= yp <= 20.4 and abs(xp) < 13.2) or (
                b["stun"] <= 8 and 6 <= yp <= 22.5 and abs(xp) < 15.5
            ):
                self.active = False
                e.count["rise.swing"] += 1
                return e.start("air_hi", t, m, side, "rising pursuit", yp)
            if yp < 4 or b["stun"] <= 4:
                return self.cancel(t, e, "missed_window")
            diff = dx + tx
            return pad(sign(diff) if abs(diff) > 7 else 0.0)
        if (
            t - self.at < 66
            or t - player.last_hit > 43
            or player.last_taken >= player.last_hit
            or player.last_type
            not in (
                "attack_air_lw",
                "attack_air_hi",
                "attack_air_n",
                "attack_hi3",
                "throw_hi",
            )
            or mm
            not in (
                "attack_air_lw",
                "attack_air_hi",
                "attack_air_n",
                "fall",
                "fall_aerial",
            )
            or not (a["terms"] & 2)
            or a["jumps"] < 1
            or a["y"] > 73
            or a["y"] < 9
            or abs(x) > 53
            or abs(dx) > 27
            or not 27 < dy < 63
            or b["stun"] < 12
            or abs(b["x"]) > 63
            or a["vy"] > 0.48
            or (m.get("control") or {}).get("held", 0) & 4
        ):
            return
        if not any(
            q.startswith("cont_jump_aerial")
            for q in m.get("enabled_named_transition_terms") or ()
        ):
            return
        path = trajectories(self.net, b, player.w.history, world(), side)
        aim = self.target(a, b, path)
        if aim is None:
            return
        _, h, horizontal, vertical = aim
        self.at = t
        self.active = True
        self.air = None
        e.count["rise.attempt"] += 1
        e.log.append((t, "air_jump", "rising pursuit", h, side))
        self.log.append(
            [
                t,
                mm,
                round(dx, 2),
                round(dy, 2),
                round(b["stun"], 2),
                h,
                round(horizontal, 2),
                round(float(vertical), 2),
            ]
        )
        return pad(sign(horizontal) if abs(horizontal) > 7 else 0.0, 0.0, ["X"])
