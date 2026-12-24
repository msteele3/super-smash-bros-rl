"""Opponent-aware branch for Combined. No second-player pad data or match identifiers."""

from pathlib import Path
import json
import numpy as np
from .motor import pad, sign, guard, valid
from .rival_reach import Reaction, snapshot, forecast_risk
from .rival_habits import Habits


class Rival:
    def __init__(self):
        home = Path(__file__).parent
        params = json.loads((home / "rival_tactics.json").read_text("utf8"))
        self.weights = params["llr"]
        self.guide = params["guide"]
        self.finish = params["finish"]
        self.reaction = Reaction(home)
        self.drop = json.loads((home / "rival_thresholds.json").read_text("utf8"))[
            "descent"
        ]

    def begin(self, engine):
        self.trend = Habits(self.weights)
        self.likely = 0.5
        self.last = -500
        self.move = ""
        self.last_k = ""
        self.slide = -500
        self.avoid = -500
        self.evade = 0
        self.block = -500
        self.wind = -500
        self.log = []
        self.heavy = False
        self.allow_fire = True
        engine.lift_limit = 23.0

    def observe(self, t, a, b, m, k, e):
        self.heavy = k["kind_name"] == "koopa"
        self.move = k["motion_name"] or ""
        self.allow_fire = True
        if not self.heavy:
            return
        self.likely = self.trend.update(t, self.move, b["anim"])
        e.lift_limit = self.guide["lift_ceiling"]
        if self.move.startswith(("attack_hi4", "attack_hi3")):
            self.wind = t
        if m["status_name"] == "guard_damage":
            self.block = t
        dx = b["x"] - a["x"]
        side = sign(dx)
        closing = side * (a["vx"] - b["vx"])
        # Leave room for drift during a grounded cast.
        # On the first turn-dash frame speed can still read zero even
        # though the next ten frames will carry Mario toward the opponent.
        if (
            (m["status_name"] or "") in ("turn_dash", "dash")
            and a["anim"] < 6
            and a["face"] == side
        ):
            closing = max(closing, 1.9 - 0.12 * a["anim"])
        margin = abs(dx) - min(20.0, max(0.0, closing * 10.0))
        if (
            a["sit"] == 0
            and not a["final"]
            and b["stun"] < 12
            and abs(b["y"] - a["y"]) < 22
        ):
            if margin < 31.0 + 9.0 * self.likely * self.guide["zone"] or (
                self.move.startswith(("attack_s4", "attack_dash")) and abs(dx) < 74.0
            ):
                self.allow_fire = False

    def mark(self, t, e, what, d, dy):
        if self.last < t - 7 or self.last_k != what:
            e.count["rival." + what] += 1
            self.log.append(
                [
                    t,
                    what,
                    self.move,
                    round(d, 1),
                    round(dy, 1),
                    round(float(self.likely), 3),
                ]
            )
        self.last = t
        self.last_k = what

    def forecast(self, x, y, a, b, e):
        if not self.heavy and not self.reaction.share.any():
            return y
        if abs(a["x"] - b["x"]) > 66 or abs(a["y"] - b["y"]) > 80:
            return y
        q, arrival = self.reaction.predict(x, y, self.move, a, b, self.heavy)
        e.count["rival.forecasts"] += 1
        y = y.copy()
        # Bound changes to very strong warnings from Combined.
        y[10:15] = np.maximum(0.65 * y[10:15], q)
        return y

    def defense(self, t, m, k, a, b, e):
        stone = k["kind_name"] == "kirby" and self.move in (
            "special_air_lw",
            "special_lw_to_air",
        )
        if not self.heavy and not stone:
            return
        if (
            a["stop"]
            or a["stun"] > 0
            or a["y"] < -1
            or abs(a["x"]) >= 77
            or a["linked"]
        ):
            return
        ms = m["status_name"] or ""
        if ms.startswith(
            (
                "special",
                "cliff",
                "escape",
                "damage",
                "capture",
                "throw",
                "catch",
                "koopa_dived",
                "passive",
                "down",
                "dead",
            )
        ):
            return
        flags = a["terms"]
        ground = a["sit"] == 0
        x = a["x"]
        dx = b["x"] - x
        dy = b["y"] - a["y"]
        d = abs(dx)
        side = sign(dx)
        km = self.move
        toward = (a["vx"] - b["vx"]) * side
        if self.evade and t - self.avoid < 4:
            return pad(0.0, -1.0 if self.evade == 1 else 0.0, ["ZR"])
        self.evade = 0
        if a["final"] or b["stun"] > 0 or b["stop"] or b["intangible"]:
            return
        if e.commit is not None or b["y"] < -4 or abs(b["x"]) > 86:
            return
        guarding = guard(m)
        struck = ms == "guard_damage"
        ready = bool((flags & 4) or guarding)
        mobile = (
            bool(flags & 128) and not guarding and ms not in ("guard_off", "jump_squat")
        )
        if not (flags & 2047 or guarding):
            return

        def dodge(why):
            if t - self.avoid < 33:
                return
            if ground and not struck and flags & 8192:
                self.evade = 1
            elif not ground and a["y"] > 10 and abs(x) < 63 and flags & 512:
                self.evade = 2
            else:
                return
            self.avoid = t
            e.shield_until = -1
            self.mark(t, e, why, d, dy)
            return pad(0.0, -1.0 if ground else 0.0, ["ZR"])

        def shield(why, hold):
            if not ground or not ready or a["shield"] < 10:
                return
            if not guarding and t > e.shield_until:
                e.shield_start = t
            e.shield_until = max(e.shield_until, t + hold)
            self.mark(t, e, why, d, dy)
            return pad(buttons=["ZR"])

        def retreat(why, dirn):
            self.mark(t, e, why, d, dy)
            return pad(dirn)

        if stone:
            if not 0 < dy < 119 or abs(x) > 67 or d > 55:
                return
            wind = self.drop["frames"] - b["anim"] if km == "special_air_lw" else 0.0
            if wind > 10:
                return
            step = max(0.0, wind) + max(0.0, dy - 15.0) / 4.5
            closing = toward * min(11.0, step)
            width = self.drop["width"]
            near = abs(d - closing) < width or d < width
            if ground:
                if step <= 13 and near and not struck:
                    res = shield("drop_guard", 6)
                    if res is not None:
                        return res
                if step < 29 and mobile and (near or d < 36 and toward > 0.25):
                    if d > width and toward < 0.2:
                        return pad()
                    return retreat(
                        "drop_space", -side if abs(x) < 51 or side * x > 0 else 0.0
                    )
            elif flags & 2 and step < 21 and a["y"] > 4 and (near or d < width + 6):
                if flags & 512 and 3.0 <= step <= 10.5 and near:
                    res = dodge("drop_escape")
                    if res is not None:
                        return res
                return retreat(
                    "drop_drift", -side if abs(x) < 50 or side * x > 0 else 0.0
                )
            return
        if (
            km in ("special_s_catch", "special_s_air_catch")
            and d < 24
            and abs(dy) < 19
            and b["anim"] <= 6
        ):
            return dodge("side_step")
        # Side special and grabs should never use a fresh shield reaction.
        if km.startswith(("special_s_", "special_air_s_", "catch")):
            return
        # An up smash has a quick rising hit and a later impact as Bowser
        # comes down. Predict overlap with the recorded shapes for both.
        # Throwing out an attack on the way down can forfeit the air dodge.
        if km == "attack_hi4" and d < 32 and -51 < dy < 12 and not struck:
            _, impact = forecast_risk(self.reaction.zones, km, snapshot(a, b))
            if ground and abs(dy) < 9 and impact <= 9:
                res = shield("shell_cover", 4)
                if res is not None:
                    return res
            if (
                not ground
                and (dy >= -21 or b["anim"] >= 9)
                and b["anim"] < 18
                and 5 <= impact <= 10
                and a["vy"] < -0.25
                and a["y"] > 12
                and -49 < dy < -10
                and ms in ("pass", "fall", "fall_aerial")
            ):
                res = dodge("shell_evade")
                if res is not None:
                    return res
        # Up tilt reaches this platform on its first active sweep. A turn
        # can leave Mario standing there for the entire active window.
        if ground and a["through"] and b["sit"] == 0 and -32 < dy < -14:
            tilt = (
                km == "attack_hi3"
                and b["anim"] <= 15.5
                and min(d, abs(d - 4 * toward)) < 25
            )
            smash = (
                km.startswith("attack_hi4")
                and ("hold" in km or b["anim"] <= 24)
                and d < 18
            )
            if (tilt or smash) and a["shield"] > 14 and not struck:
                res = shield("platform_cover", 4 if tilt else 6)
                if res is not None:
                    return res
        if (
            ground
            and a["through"]
            and -39 < dy < -12
            and d < 23
            and t - self.wind < 9
            and b["sit"] == 0
        ):
            # Stay above the swing. Do not drop on the last frame of a whiff
            # if the other fighter has repeatedly opened with another up smash.
            if b["anim"] < 28 and km.startswith("attack_hi4") and d < 16:
                res = shield("platform_hold", 5)
                if res is not None:
                    return res
            if self.likely * self.guide["hold"] > 0.30 or b["anim"] < 32:
                if mobile:
                    away = -side if abs(x) < 47 or x * side > 0 else -sign(x)
                    if abs(x) > 45 and x * side < 0:
                        self.mark(t, e, "platform_jump", d, dy)
                        return pad(-0.66 * sign(x), 0, ["X"])
                    return retreat("platform_space", away * 0.78)
                return pad(buttons=["ZR"]) if guarding and b["anim"] < 25 else pad()
        # Do not commit another rising attack under a visible downward special.
        fall = km == "attack_air_lw" and 1 <= b["anim"] <= 49
        crush = km == "special_air_lw"
        if (fall or crush) and 0 <= dy <= 99 and d < 26 and abs(d - toward * 5) < 23:
            if crush:
                eta = max(0.0, 30.0 - b["anim"]) + max(0.0, dy - 16) / 9.0
            else:
                eta = max(0.0, 16.0 - b["anim"]) + max(0.0, dy - 18) / 3.86
            if ground:
                if crush and 11 < eta <= 37 and mobile:
                    away = -side if abs(x) < 48 or x * side > 0 else -sign(x)
                    return retreat("clear_drop", away)
                if crush and eta <= 9:
                    res = dodge("bomb_step")
                    if res is not None:
                        return res
                if fall and eta <= 17:
                    res = shield("cover_drop", 6)
                    if res is not None:
                        return res
                if eta < 35 and not struck and mobile:
                    return retreat(
                        "space_drop", -side if abs(x) < 55 or x * side > 0 else 0.0
                    )
            elif flags & 512 and 3 <= eta <= 11 and d < 17:
                res = dodge("drop_dodge")
                if res is not None:
                    return res
            if not ground and eta < 32 and a["vy"] < 0.45 and flags & 2 and abs(x) < 66:
                return retreat(
                    "drift_clear", -side if abs(x) < 48 or x * side > 0 else -sign(x)
                )
        if not ground:
            return
        if (
            km == "attack_air_n"
            and b["anim"] < 29
            and -3 < dy < 40
            and d < 27
            and abs(d - 5 * toward) < 22
            and b["vy"] < 0.2
            and (dy < 25 or b["vy"] < -1.4)
        ):
            return shield("block_spin", 5)
        if km == "special_hi" and b["anim"] < 37 and d < 24 and abs(dy) < 14:
            return shield("block_shell", 5)
        if (
            km.startswith("attack_s4")
            and abs(dy) < 13
            and b["face"] == -side
            and d < 66
            and ("hold" in km or b["anim"] < 25)
        ):
            if d < 39 or d - toward * 6 < 34:
                res = shield("forward_smash", 5)
                if res is not None:
                    return res
                if mobile and d > 24:
                    return retreat("clear_smash", -side if abs(x) < 50 else 0.0)
            elif d < 55 and toward > 0 and mobile:
                return retreat("brake_smash", 0.0)
        if (
            km.startswith(("attack_s3", "attack_11", "attack_12", "attack_dash"))
            and b["anim"] < 12
            and abs(dy) < 12
            and b["face"] == -side
        ):
            if d < 29 or d - toward * 6 < 26:
                res = shield("tilt_cover", 4)
                if res is not None:
                    return res
        if (
            ms == "guard_off"
            and flags & 4
            and d < 25
            and abs(dy) < 17
            and km in self.reaction.zones
        ):
            start = min(self.reaction.zones[km])
            end = max(self.reaction.zones[km])
            if start - 8 <= b["anim"] <= end:
                return shield("guard_again", 4)
        if (
            guarding
            and not struck
            and 1 <= t - self.block <= 17
            and 14 < d < 28
            and abs(dy) < 10
            and km.startswith(("attack_11", "attack_s3"))
            and a["shield"] > 21
            and self.likely > 0.4
        ):
            return shield("wait_repeat", 4)

    def edge(self, t, m, k, a, b, e, side, d, dy, danger):
        if (
            not self.heavy
            or not self.guide["slide"]
            or a["final"]
            or a["sit"] != 0
            or a["through"]
        ):
            return
        if (
            b["sit"] != 2
            or a["x"] * side <= 0
            or b["x"] * side < 78
            or not 48 < abs(a["x"]) < 75
            or not -32 < dy < 1
            or b["vy"] < 0.35
            or a["face"] != side
            or d > 41
            or danger > 0.14
            or t - e.last < 8
            or t - self.slide < 65
            or b["intangible"]
            or b["stun"] > 2
        ):
            return
        if self.move != "special_air_hi":
            return
        predicted = abs(b["x"]) + side * b["vx"] * 7
        if not 73 < predicted < 92 or not -13 < dy + b["vy"] * 7 < 13:
            return
        if a["terms"] & 1024 and abs(a["x"]) > 52 and d < 32:
            self.mark(t, e, "slide", d, dy)
            self.slide = t
            return e.start("dash", t, m, side, "cover rising shell")
        if 53 < abs(a["x"]) < 66 and valid(m, "cont_dash"):
            self.mark(t, e, "close_ledge", d, dy)
            return pad(side)

    def value(self, name, a, b, d, dy, ph, ouch, chain, danger, wants_grab, imminent):
        if not self.heavy:
            return 0.0
        bonus = 0.0
        if (
            b["dmg"] >= 108
            and ph > 0.15
            and not wants_grab
            and not b["intangible"]
            and danger < 0.17
        ):
            key = {
                "s4": "attack_s4_s",
                "hi4": "attack_hi4",
                "air_hi": "attack_air_hi",
                "air_lw": "attack_air_lw",
                "air_f": "attack_air_f",
            }.get(name)
            row = self.finish.get(key)
            if row and row["tries"] >= 12:
                gain = min(1.0, (b["dmg"] - 98) / 36.0)
                bonus += (
                    max(-0.055, min(0.27, (row["estimate"] - 0.047) * 3.1))
                    * gain
                    * min(1.0, ph * 3.8)
                )
        if (
            name == "grab"
            and b["dmg"] < self.guide["lift_ceiling"]
            and b["sit"] == 0
            and d <= 13
            and abs(a["x"]) < 56
            and not imminent
            and ouch < 0.32
            and danger < 0.1
        ):
            bonus += 0.105 * self.guide["juggle"]
        if (
            name == "air_f"
            and chain
            and b["x"] * a["x"] > 0
            and 63 < abs(b["x"]) < 90
            and abs(a["x"]) < 72
            and ph > 0.17
        ):
            bonus += 0.135 * self.guide["finish_air"]
        if name == "air_b" and abs(b["x"]) > 64 and b["sit"] == 2 and d < 21:
            bonus += 0.095 * self.guide["punish"]
        if (
            name == "air_hi"
            and self.move in ("attack_air_lw", "special_air_lw", "attack_air_n")
            and dy > 5
        ):
            bonus -= 0.32
        return bonus
