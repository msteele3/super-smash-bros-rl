"""Build the same fighter features during live play and replay."""

TERMS = (
    "cont_attack",
    "cont_attack_air",
    "cont_guard_on",
    "cont_catch",
    "cont_attack_hi4_start",
    "cont_attack_lw4_start",
    "cont_attack_s4_start",
    "cont_jump_squat_button",
    "cont_special_hi",
    "cont_escape_air",
    "cont_attack_dash",
    "cont_attack_hi3",
    "cont_attack_lw3",
    "cont_escape",
    "cont_catch_dash",
    "cont_attack_s3",
)

from collections import deque
from functools import lru_cache

import numpy as np

LAGS = (4, 11, 22)
CLASSES = (
    "other",
    "idle",
    "dash",
    "air",
    "jump",
    "guard",
    "guard_off",
    "guard_damage",
    "roll",
    "air_dodge",
    "land",
    "hit",
    "knockdown",
    "cliff",
    "neutral_b",
    "up_b",
    "side_b",
    "down_b",
    "catch",
    "grabbed",
    "throw",
    "air_n",
    "air_hi",
    "air_lw",
    "air_f",
    "air_b",
    "jab",
    "s3",
    "hi3",
    "lw3",
    "dash_attack",
    "s4",
    "hi4",
    "lw4",
    "smash_hold",
    "special",
    "getup",
)
CODES = {v: i for i, v in enumerate(CLASSES)}


@lru_cache(maxsize=10000)
def mode(s, m):
    if s.startswith(("damage", "tread_damage", "wall_damage")):
        return "hit"
    if s.startswith(("capture", "thrown", "swallowed")):
        return "grabbed"
    if s.startswith(("landing", "passive")):
        return "land"
    if s.startswith(("catch", "throw")):
        return "throw" if s == "throw" else "catch"
    if s.startswith("cliff"):
        return "getup" if "attack" in s else "cliff"
    if s.startswith(("escape_air", "air_lasso")):
        return "air_dodge"
    if s.startswith("escape"):
        return "roll"
    if s.startswith("guard"):
        return s if s in ("guard_damage", "guard_off") else "guard"
    if s.startswith("down"):
        return "getup" if "attack" in s else "knockdown"
    if m.startswith("attack_air_") and m[7:] in CODES:
        return m[7:]
    if m.startswith("attack_"):
        if "hold" in m:
            return "smash_hold"
        for op in ("s4", "hi4", "lw4", "s3", "hi3", "lw3"):
            if m.startswith("attack_" + op):
                return op
        return "dash_attack" if "dash" in m else "jab"
    if m.startswith("special") or s.startswith("special"):
        feat = m.replace("special_air", "special") if m.startswith("special") else s
        for pref, op in [
            ("hi", "up_b"),
            ("n", "neutral_b"),
            ("s", "side_b"),
            ("lw", "down_b"),
        ]:
            if feat.startswith("special_" + pref):
                return op
        return "special"
    if s.startswith(("jump", "fly")):
        return "jump"
    if s.startswith(("dash", "run", "turn_dash", "turn_run")):
        return "dash"
    if s.startswith(("wait", "walk", "turn", "squat", "ottotto")):
        return "idle"
    if s.startswith(("fall", "pass")):
        return "air"
    return "other"


def oriented(a, b):
    dx = b["x"] - a["x"]
    if isinstance(dx, np.ndarray):
        return np.where(dx >= 0, 1.0, -1.0).astype("f")
    return 1.0 if dx >= 0 else -1.0


def values(a, b, mc, kc, hist):
    """Arrays offline, Python scalars online. No feature sees frames after the current tick."""
    side = oriented(a, b)
    dx = (b["x"] - a["x"]) * side
    dy = b["y"] - a["y"]
    rel = (b["vx"] - a["vx"]) * side
    v = [
        dx / 24,
        dx / 90,
        dy / 24,
        abs(dy) / 36,
        rel / 3,
        (b["vy"] - a["vy"]) / 3,
        (dx + rel * 5) / 30,
        (dy + (b["vy"] - a["vy"]) * 5) / 30,
        (dx + b["vx"] * side * 10) / 35,
        (dy + b["vy"] * 10) / 35,
        dx < 10,
        dx < 19,
        abs(dy) < 9,
        dy > 16,
        dy < -9,
    ]
    for p, q in ((a, b), (b, a)):
        terms = p["terms"]
        v.extend(
            [
                p["x"] * side / 80,
                p["y"] / 50,
                p["vx"] * side / 3,
                p["vy"] / 3,
                p["face"] * side,
                p["dmg"] / 130,
                p["anim"] / 25,
                p["rate"],
                p["shield"] / 50,
                p["jumps"] / 2,
                p["sit"] == 0,
                p["sit"] == 2,
                p["stop"],
                p["hitstop"] / 10,
                p["stun"] / 20,
                p["cancel"],
                p["through"],
                p["final"],
                p["sit"] == 1,
                p["boxes"] > 0,
                p["boxes"] / 5,
                abs(p["x"]) > 72,
                p["y"] < 0,
                p["stun"] > 0,
                (terms & 1) != 0,
                (terms & 2) != 0,
                (terms & 4) != 0,
                (terms & 8) != 0,
                (terms & 16) != 0,
                (terms & 128) != 0,
                (terms & 256) != 0,
                (terms & 512) != 0,
            ]
        )
        proj = (
            (p["projx"] != 0)
            | (p["projy"] != 0)
            | (p["projvx"] != 0)
            | (p["projvy"] != 0)
        )
        px = (p["projx"] - q["x"]) * side
        py = p["projy"] - q["y"]
        v.extend(
            [
                proj,
                proj * px / 28,
                proj * py / 25,
                proj * p["projvx"] * side / 3,
                proj * p["projvy"] / 3,
                proj * (px + p["projvx"] * side * 6) / 20,
                proj * (py + p["projvy"] * 6) / 20,
            ]
        )
    for lag, (u, w) in zip(LAGS, hist):
        for p, q in ((a, u), (b, w)):
            v.extend(
                [
                    (p["x"] - q["x"]) * side / (2 * lag),
                    (p["y"] - q["y"]) / (2 * lag),
                    (p["vx"] - q["vx"]) * side / 3,
                    (p["vy"] - q["vy"]) / 3,
                    (p["dmg"] - q["dmg"]) / 16,
                    p["motion"] == q["motion"],
                    p["status"] == q["status"],
                    q["boxes"] > 0,
                    q["stop"],
                    q["sit"] == 0,
                ]
            )
    v.extend(mc == i for i in range(len(CLASSES)))
    v.extend(kc == i for i in range(len(CLASSES)))
    return v


def live_body(p, q, articles):
    names = p.get("enabled_named_transition_terms") or ()
    bits = (
        0
        if p.get("transition_term_disagreements")
        else sum(1 << i for i, k in enumerate(TERMS) if k in names)
    )
    body = p["body_hit_state"] or {}
    proj = (0.0,) * 4
    dist = float("inf")
    for art in articles.values():
        if (
            art["category"] != 1
            or art.get("team_owner_raw") != p["id"]
            or not art.get("slots")
        ):
            continue
        u, v = art["position"][:2]
        d = (u - q["position"][0]) ** 2 + (v - q["position"][1]) ** 2
        if d < dist:
            dist = d
            proj = (u, v, *art["speed"])
    return {
        "x": p["position"][0],
        "y": p["position"][1],
        "vx": p["speed"][0],
        "vy": p["speed"][1],
        "face": 1 if p["facing"] >= 0 else -1,
        "dmg": p["damage"],
        "anim": p["animation"],
        "rate": p["animation_rate"],
        "shield": p["shield_health"] or 0,
        "jumps": p["jumps_remaining"] if p["jumps_remaining"] is not None else -1,
        "sit": p["situation"],
        "stop": p["stopped"],
        "hitstop": p.get("hit_stop_real_frame") or 0,
        "stun": p.get("damage_reaction_frame") or 0,
        "cancel": bool(p.get("cancel_enabled")),
        "through": bool(p.get("passable_ground")),
        "final": bool((p.get("final_smash") or {}).get("available")),
        "intangible": bool(
            body.get("total_status") in (1, 2)
            or body.get("xlu_flag")
            or body.get("invincible_flag")
        ),
        "boxes": len(p["slots"]),
        "linked": bool(p.get("capture_linked")),
        "terms": bits,
        "motion": p["motion"],
        "status": p["status"],
        "projx": proj[0],
        "projy": proj[1],
        "projvx": proj[2],
        "projvy": proj[3],
    }


class Window:
    def __init__(self):
        self.history = deque(maxlen=max(LAGS) + 1)

    def observe(self, m, k, articles):
        a = live_body(m, k, articles)
        b = live_body(k, m, articles)
        self.history.append((a, b))
        self.mc = CODES[mode(m["status_name"] or "", m["motion_name"] or "")]
        self.kc = CODES[mode(k["status_name"] or "", k["motion_name"] or "")]
        return a, b

    def feature(self):
        a, b = self.history[-1]
        hist = [self.history[max(0, len(self.history) - 1 - lag)] for lag in LAGS]
        return np.clip(
            np.asarray(values(a, b, self.mc, self.kc, hist), dtype="f"), -3.0, 3.0
        )
