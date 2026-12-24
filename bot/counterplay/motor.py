"""Physical button commitments. Only start follow-ups after the matching game state is observed."""

from collections import Counter
import numpy as np
from dataclasses import dataclass
from .mario_combo import pad

from .signals import mode


def sign(x):
    return 1 if x >= 0 else -1


def limit(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, float(x)))


def guard(a):
    return (a.get("status_name") or "") in ("guard", "guard_on", "guard_damage")


def snap(x):
    return round(limit(x) * 4) * 0.25


def valid(m, term):
    return term in (m.get("enabled_named_transition_terms") or ())


def live_motion(m):
    return mode(m.get("status_name") or "", m.get("motion_name") or "")


PULSE = {
    "s4": ("A", 1.0, 0.0),
    "hi4": ("A", 0.0, 1.0),
    "lw4": ("A", 0.0, -1.0),
    "grab": ("L", 0.0, 0.0),
    "dash": ("A", 1.0, 0.0),
    "air_n": ("A", 0.0, 0.0),
    "air_b": ("A", 1.0, 0.0),
    "air_f": ("A", 1.0, 0.0),
    "air_lw": ("A", 0.0, -1.0),
    "air_hi": ("A", 0.0, 1.0),
    "11": ("A", 0.0, 0.0),
    "hi3": ("A", 0.0, 0.52),
    "lw3": ("A", 0.0, -0.52),
    "s3": ("A", 0.53, 0.0),
    "fire": ("B", 0.0, 0.0),
    "upb": ("B", 0.28, 1.0),
    "jump": ("X", 1.0, 0.0),
    "air_jump": ("X", 1.0, 0.0),
    "dodge": ("ZR", 0.0, 0.0),
    "cape": ("B", 1.0, 0.0),
    "shield": ("ZR", 0.0, 0.0),
}
MASK = {"A": 1, "B": 2, "X": 4, "ZR": 8, "L": 16}
ACTIVE = ("attack", "catch", "special", "throw")


@dataclass(slots=True)
class Commit:
    name: str
    start: int
    side: int
    origin: str
    ground: bool
    release: int = 0
    pressed: int = 0
    waited: int = 0
    need_jump: bool = False
    carry: float = 0.0

    def cmd(self, m, t):
        key, x, y = PULSE[self.name]
        held = (m.get("control") or {}).get("held", 0)
        if self.release:
            if held & MASK[key] and self.waited < 4:
                self.waited += 1
                return pad(), False
            self.release = 0
        self.pressed += 1
        cmd = [key]
        if self.need_jump:
            cmd.append("X")
        if self.name == "grab" and self.origin in ("dash", "turn_dash", "run"):
            x = 0.66
        # A neutral guard is vulnerable to grabs. Commit down only for
        # a grounded evade request. Air dodges keep their neutral axes.
        if self.name == "dodge" and self.ground:
            y = -1.0
        if self.name == "air_b":
            x = 1
        if self.name in ("jump", "air_jump"):
            x = 0.9
        if self.name == "air_n" and not self.ground:
            x = 0.18
        if self.name == "air_hi" and self.need_jump:
            x = self.carry
        seen = bool(held & MASK[key])
        motion = m["motion_name"] or ""
        status = m["status_name"] or ""
        actual = (
            (status != self.origin and status.startswith(ACTIVE))
            or self.name in ("jump", "air_jump")
            and status in ("jump_squat", "jump_aerial")
        )
        low, high = (
            (3, 6)
            if self.name in ("grab", "fire", "11", "upb", "hi3", "s3", "lw3")
            else (2, 5)
        )
        # During a grounded short hop the attack button can be visible two
        # frames before the game samples the aerial direction. Hold through
        # jump squat, then release on the first observed attack animation.
        if self.need_jump:
            low, high = 3, 7
            if status != "attack_air" and self.pressed <= high:
                return pad(self.side * x, y, cmd), False
        if self.name == "dodge" and self.ground:
            low, high = 3, 5
        if self.name in ("jump", "air_jump"):
            low, high = 4, 7
        if self.name in ("s4", "hi4", "lw4"):
            low, high = 2, 4
        if self.pressed > high or (self.pressed > low and (seen or actual)):
            return pad(), True
        return pad(self.side * x, y, cmd), False


class Motor:
    def __init__(self, routes=True):
        self.routes = routes
        self.commit = None
        self.last = -100
        self.last_name = None
        self.recovery_t = None
        self.ledge_t = None
        self.jump_t = -100
        self.special_t = -100
        self.throw_t = None
        self.throw_cmd = None
        self.shield_until = -1
        self.shield_start = -1
        self.blocked = -100
        self.block_hit = -100
        self.throw_route = False
        self.count = Counter()
        self.log = []
        self.close_move = None
        self.jab_t = -100

    def start(self, name, t, m, side, reason, score=0.0, carry=0.0):
        key, _, _ = PULSE[name]
        ground = m["situation_name"] == "ground"
        release = bool(m["control"]["held"] & MASK[key])
        self.commit = Commit(
            name,
            t,
            side,
            m["status_name"] or "",
            ground,
            int(release),
            need_jump=name.startswith("air_") and name != "air_jump" and ground,
            carry=carry,
        )
        self.count["intent." + name] += 1
        self.log.append((t, name, reason, round(float(score), 3), side))
        self.last = t
        self.last_name = name
        self.shield_until = -1
        return self.continue_cmd(t, m)

    def continue_cmd(self, t, m):
        action, done = self.commit.cmd(m, t)
        if done:
            self.count["pulse_frames"] += self.commit.pressed - 1
            self.count["pulse_complete"] += 1
            self.commit = None
        return action

    def handle_capture(self, t, m, k):
        ms = m["status_name"] or ""
        mm = m["motion_name"] or ""
        dx = k["position"][0] - m["position"][0]
        x = m["position"][0]
        face = m["facing"]
        if ms.startswith("catch"):
            self.commit = None
            self.shield_until = -1
            if ms in ("catch", "catch_dash", "catch_turn"):
                self.throw_cmd = None
                return pad()
            if ms in ("catch_pull", "catch_dash_pull", "catch_attack", "catch_wait"):
                if self.throw_cmd is None:
                    # Low damage starts a juggle. With a corner or high damage, throw offstage.
                    if k["damage"] < 65 and (abs(x) < 61 or face * x < 0):
                        self.throw_cmd = pad(0, -1.0)
                    elif abs(x) > 36:
                        self.throw_cmd = pad(sign(x))
                    else:
                        self.throw_cmd = pad(-face)
                    self.count["linked"] += 1
                return self.throw_cmd
        if ms == "throw" and mm.startswith("throw_"):
            self.throw_cmd = None
            if self.throw_t is None:
                self.commit = None
                self.throw_t = t
                self.throw_route = mm == "throw_lw"
                self.count[mm] += 1
            if self.commit is not None:
                return self.continue_cmd(t, m)
            if (
                self.routes
                and self.throw_route
                and m["animation"] >= 35
                and (abs(x) < 65 or x * dx < 0)
            ):
                height = k["position"][1] - m["position"][1]
                remain = k.get("damage_reaction_frame") or 0
                # The fastest finishers in the saved demonstrations start on
                # the first unfrozen frame after a low down throw.
                if (
                    1 < height < 14
                    and 6 <= remain < 13
                    and abs(dx) < 15.7
                    and face * dx > 0
                ):
                    self.throw_route = False
                    option = (
                        "upb"
                        if abs(x) < 43 and (height > 11.8 or abs(dx) > 14.0)
                        else "s3"
                    )
                    return self.start(option, t, m, sign(dx), "low down throw")
                if (
                    height > 10
                    and 9 <= remain <= 17
                    and abs(dx) < 19
                    and k["damage"] < 63
                ):
                    self.throw_route = False
                    return self.start(
                        "air_hi",
                        t,
                        m,
                        sign(dx),
                        "rising down throw",
                        carry=0.54 if abs(dx) > 11 else 0.24,
                    )
            if (
                self.throw_route
                and m["animation"] >= 35
                and abs(dx) < 19
                and (abs(x) < 65 or x * dx < 0)
                and k["damage"] < 53
            ):
                # A short buffer reduces the two or three free ticks seen
                # between a low-percent down throw and an unbuffered aerial.
                self.throw_route = False
                return self.start("air_hi", t, m, sign(dx), "buffered down throw")
            if (
                self.throw_route
                and m["animation"] >= 35
                and abs(dx) > 8
                and (abs(x) < 65 or x * dx < 0)
            ):
                return pad(sign(dx))
            return pad()
        if self.throw_t is not None:
            age = t - self.throw_t
            ready = not m["stopped"] and (m["damage_reaction_frame"] or 0) <= 0
            if (
                self.throw_route
                and age < 52
                and ready
                and not ms.startswith(("damage", "cliff", "captur"))
            ):
                if abs(dx) > 13 and age < 40 and (abs(x) < 66 or x * dx < 0):
                    return pad(sign(dx))
                if (
                    abs(dx) < 28
                    and -1 < k["position"][1] - m["position"][1] < 48
                    and m["situation_name"] == "ground"
                ):
                    self.throw_t = None
                    return self.start("air_hi", t, m, sign(dx), "down throw juggle")
            self.throw_t = None
        return None

    def return_control(self, t, m, k):
        """Re-use the incumbent's inward and up-special commands, with an actual jump window."""
        x, y = m["position"][:2]
        inward = -sign(x)
        vx, vy = m["speed"]
        ms = m["status_name"] or ""
        mm = m["motion_name"] or ""
        if ms.startswith("cliff"):
            self.commit = None
            self.recovery_t = None
            if self.ledge_t is None:
                self.ledge_t = t
            if ms == "cliff_wait":
                dx = k["position"][0] - x
                if (
                    abs(dx) < 18
                    and k["position"][1] < 10
                    and not guard(k)
                    and t - self.ledge_t < 38
                ):
                    return pad(buttons=["A"])
                return landing_route(7, 0, m, k)
            if ms.startswith("cliff_jump"):
                return pad(inward)
            return pad()
        self.ledge_t = None
        off = m["situation_name"] == "air" and (abs(x) > 79 or y < -3)
        if not off:
            self.recovery_t = None
            return None
        self.commit = None
        self.shield_until = -1
        if self.recovery_t is None:
            self.recovery_t = t
            self.count["recoveries"] += 1
        age = t - self.recovery_t
        default = landing_route(8, age % 10, m, k)
        terms = m["enabled_named_transition_terms"] or []
        if m["stopped"] or (m["damage_reaction_frame"] or 0) > 0:
            return pad(inward)
        if (
            ms.startswith("special_hi")
            or mm.startswith(("special_hi", "special_air_hi"))
            or ms == "fall_special"
        ):
            return pad(inward)
        jump = bool(m["jumps_remaining"]) and any(
            a.startswith("cont_jump_aerial") for a in terms
        )
        up = "cont_special_hi" in terms
        if t - self.special_t < 6:
            return pad(inward * 0.45, 1, ["B"])
        if t - self.jump_t < 6:
            return pad(inward, buttons=["X"])
        if (
            jump
            and (y < 5 or (y < 18 and abs(x) > 108))
            and vy < 0.6
            and t - self.jump_t >= 9
        ):
            self.jump_t = t
            self.count["recovery_jump"] += 1
            return pad(inward, buttons=["X"])
        if (
            up
            and y < -15
            and vy <= 0
            and (not jump or y < -38)
            and (abs(x) < 112 or y < -30)
        ):
            if t - self.special_t >= 10:
                self.special_t = t
                self.count["recovery_upb"] += 1
            if t - self.special_t < 6:
                return pad(inward * 0.45, 1, ["B"])
        if default["buttons"] and not up and not jump:
            return default
        return pad(inward)


class RouteMotor(Motor):
    def __init__(self, routes=True):
        super().__init__(routes)
        self.lift = -500
        self.fall = -500
        self.approach = -500
        self.cool = -500

    def handle_capture(self, t, m, k):
        act = super().handle_capture(t, m, k)
        ms = m["status_name"] or ""
        mm = m["motion_name"] or ""
        x, y = m["position"][:2]
        dx = k["position"][0] - x
        dy = k["position"][1] - y
        # Use the fitted up-throw window only on the supported matchup.
        if ms in ("catch_pull", "catch_dash_pull", "catch_wait", "catch_attack"):
            self.lift = -500
            if k["damage"] < getattr(self, "lift_limit", 23.0) and abs(x) < 59:
                self.throw_cmd = pad(0, 1.0)
                return self.throw_cmd
        if ms == "throw" and mm == "throw_hi" and m["animation"] >= 34 and abs(x) < 63:
            # Full hop first. Pressing A together with X shortens the jump.
            if (
                abs(dx) < 16
                and 17 < dy < 55
                and (k.get("damage_reaction_frame") or 0) > 5
            ):
                if t - self.lift > 14:
                    self.lift = t
                    self.count["setup.up_throw"] += 1
                return pad(sign(dx) * 0.36 if abs(dx) > 7 else 0, 0, ["X"])
        if t - self.lift < 14 and ms != "throw":
            if ms in ("jump_squat", "wait") and abs(x) < 64:
                return pad(sign(dx) * 0.36 if abs(dx) > 7 else 0, 0, ["X"])
            self.lift = -500
            remain = k.get("damage_reaction_frame") or 0
            if (
                ms == "jump"
                and m["situation_name"] == "air"
                and (m["speed"][1] or 0) > 0
                and 4 < dy < 46
                and abs(dx) < 15
                and remain > 3
                and abs(x) < 65
            ):
                name = "air_lw" if dy < 35 and abs(dx) < 11.5 else "air_hi"
                return self.start(name, t, m, sign(dx), "after up throw")
        return act

    def descend(self, t, m, a, b, side, d, dy, last):
        # A brief downward input during recovery after contact. Restrict this
        # to the main floor to avoid dropping through a platform.
        if t - self.fall < 3:
            return pad(0.22 * side if d > 6 else 0, -1.0)
        # The first few ticks of the hit often have almost no displacement
        # despite a downward velocity. Let hitlag pass and leave nearly
        # completed landings alone.
        if (
            not 6 <= t - last <= 21
            or t - self.fall < 35
            or abs(a["x"]) > 62
            or not 7.5 < a["y"] < 23
            or not -1.7 < a["vy"] < -0.22
            or b["stun"] < 9
            or dy < 0
            or d > 24
        ):
            return None
        if (m.get("control") or {}).get("held", 0) & 1:
            return None
        if not any(
            -0.1 <= f["y"] <= 1 and f["distance"] < 24
            for f in m.get("floors_below") or ()
        ):
            return None
        self.fall = t
        self.count["setup.fast_fall"] += 1
        return pad(0.22 * side if d > 6 else 0, -1.0)

    def setup_route(
        self,
        t,
        m,
        a,
        b,
        side,
        d,
        dy,
        dx8,
        dy8,
        flags,
        opp,
        punish,
        danger,
        imminent,
        landing,
    ):
        if (
            b["dmg"] >= 65
            or abs(a["x"]) > 62
            or a["final"]
            or b["final"]
            or danger > 0.135
        ):
            return None
        ground = a["sit"] == 0
        if ground:
            if (
                a["face"] != side
                or b["sit"] != 0
                or b["intangible"]
                or abs(dy) > 5.6
                or abs(dy8) > 6.2
                or not 1.4 < dx8 < 23
                or d >= 24
                or (imminent and not punish)
            ):
                return None
            # Choose a reachable low-percent catch, or step in briefly against
            # an opponent recovering on the ground. Recheck danger every tick.
            if (
                flags & (8 | 16384)
                and d < 13
                and dx8 < 13
                and t - self.last > 8
                and (self.last_name != "grab" or t - self.last >= 61)
                and (punish or danger < 0.085)
            ):
                self.cool = t
                return self.start("grab", t, m, side, "throw setup")
            if (
                t - self.cool >= 22
                and (t - self.approach >= 26 or t - self.approach <= 5)
                and 12.3 < d < 24
                and (
                    punish
                    or opp in ("guard", "guard_on", "guard_off", "land")
                    or b["stun"] > 5
                    or (
                        d < 18
                        and dx8 < 16
                        and danger < 0.06
                        and not imminent
                        and opp not in ("roll", "air_dodge")
                    )
                )
            ):
                if t - self.approach > 5:
                    self.approach = t
                    self.count["setup.close"] += 1
                return pad(side if d > 17 else side * 0.68)
        elif (
            landing is not None
            and 7 <= landing[0] <= 11
            and flags & 2
            and b["sit"] == 2
            and not b["intangible"]
            and not imminent
            and d < 19
            and a["vy"] < -0.36
            and 7 < dy8 - min(0.0, a["vy"] * 7.0 - 2.0) < 25
            and abs(dx8 - a["vx"] * side * 6) < 12
            and (self.last_name != "air_hi" or t - self.last > 34)
        ):
            return self.start("air_hi", t, m, side, "landing setup")
        return None


def landing_route(op, age, m, k):
    """The hold-edge and recovery routes used by pass21."""
    x, y = m["position"][:2]
    u, v = k["position"][:2]
    side = 1 if u > x else -1
    if m["status_name"] == "cliff_wait":
        return pad(-np.sign(x), buttons=["X"])
    if op == 7 and v - y > 24 and abs(u - x) < 30:
        away = -side if abs(x) < 57 or side * x > 0 else -np.sign(x)
        return pad(float(away) * 0.74)
    if m["status_name"] in (
        "catch_pull",
        "catch_wait",
        "catch_attack",
        "catch_dash_pull",
    ):
        return pad(float(np.sign(x)) if abs(x) > 35 else -m["facing"])
    if op == 7:
        target = 60 if x >= 0 else -60
        return pad(float(np.sign(target - x)) * 0.8 if abs(target - x) > 4 else 0)
    if op == 8:
        inward = -1 if x >= 0 else 1
        if y < -20 and (not m["jumps_remaining"] or y < -38):
            return pad(0.45 * inward, 1, ["B"])
        return pad(inward, buttons=["X"] if (y < 6 and age in (1, 2, 3)) else [])
